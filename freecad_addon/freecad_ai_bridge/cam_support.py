"""Internal helpers of cam_ops; the public operations stay there."""

from __future__ import annotations
import math
import os
import FreeCAD
from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _document, _object, _reference
from freecad_ai_bridge.cam_gcode import _strip_gcode


STOCK_KINDS = ("from_base", "box", "cylinder")


SPINDLE_DIRECTIONS = ("Forward", "Reverse", "None")


MAX_MODELS = 16


GCODE_SUFFIXES = (".nc", ".gcode", ".ngc", ".tap", ".cnc", ".txt")


MAX_BASE_ENTRIES = 16


MAX_SUBELEMENTS = 64


_HOLE_KINDS = ("drilling", "helix", "thread_mill", "tapping")


# posts whose G84 carries the correct feed (pitch x spindle speed); mach3_mach4 writes a wrong F, GRBL has no canned cycles
TAPPING_POSTS = ("linuxcnc", "fanuc")


_SIDE_KINDS = ("profile", "adaptive")


_DIRECTION_KINDS = ("profile", "pocket", "face", "helix", "deburr")


_STEP_OVER_KINDS = ("pocket", "face", "adaptive", "surface")


RAMP_METHODS = ("RampMethod1", "RampMethod2", "RampMethod3", "Helix")


LEAD_STYLES = ("Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical")


DOGBONE_STYLES = ("Dogbone", "T-bone horizontal", "T-bone vertical", "T-bone long edge", "T-bone short edge")


DOGBONE_INCISIONS = ("adaptive", "fixed", "custom")


PROFILE_SIDES = ("Outside", "Inside")


PROFILE_DIRECTIONS = ("CW", "CCW")


ADAPTIVE_TYPES = ("Clearing", "Profiling")


_DISCLAIMER = "Toolpath preview only, not G-code and not machine-checked; simulate and verify before cutting."


# Operation modules the contract may later wrap. The probe reports which of them exist in the running FreeCAD
# (the set differs between 1.1.x and 26.x), it does not import or execute them.
KNOWN_OPERATION_MODULES = (
    "Profile", "Pocket", "PocketShape", "MillFace", "MillFacing", "PlanarSurface", "Drilling", "Tapping", "Engrave",
    "Vcarve", "Helix", "Slot", "Deburr", "Adaptive", "ThreadMilling", "Flute", "Surface", "Waterline", "RotarySurface",
    "Custom", "Probe",
)


TARGET_POST = "grbl"   # user decision C2 (2026-12-10)


# Posts whose export was checked with tests/live_cam_posts.py (contour, pocket and four holes: cutting box, hole positions, mm, spindle speeds)
# on both FreeCAD 1.1.4 and 26.3.0 (2026-12-11). Other shipped posts export too, but the result carries a warning that they are unverified.
VERIFIED_POSTS = ("grbl", "linuxcnc", "mach3_mach4", "fanuc", "centroid", "smoothie")


# Passed the same gate on FreeCAD 26.x only: generic and marlin fail it on 1.1.x (no cutting moves / no spindle speed), haas and masso_g3 are not shipped there.
VERIFIED_POSTS_26 = ("generic", "marlin", "haas", "masso_g3")


def _verified_posts():
    major = int(FreeCAD.Version()[0])
    return VERIFIED_POSTS + (VERIFIED_POSTS_26 if major >= 26 else ())


def _module_dir(module_name: str) -> str | None:
    try:
        import importlib

        module = importlib.import_module(module_name)
    except Exception:   # noqa: BLE001 - the probe must never raise
        return None
    paths = list(getattr(module, "__path__", []) or [])
    if paths:
        return paths[0]
    file = getattr(module, "__file__", None)
    return os.path.dirname(file) if file else None


def _shipped_postprocessors() -> list[str]:
    """Names of postprocessors that ship with FreeCAD (``*_post.py``); user macro directories are not scanned."""
    directory = _module_dir("Path.Post.scripts")
    if not directory or not os.path.isdir(directory):
        return []
    names = {name[: -len("_post.py")] for name in os.listdir(directory) if name.endswith("_post.py")}
    return sorted(names)


def _present_operation_modules() -> list[str]:
    directory = _module_dir("Path.Op")
    if not directory or not os.path.isdir(directory):
        return []
    files = {name[:-3] for name in os.listdir(directory) if name.endswith(".py")}
    return [name for name in KNOWN_OPERATION_MODULES if name in files]


def _toolbit_shapes() -> list[str]:
    try:
        import Path.Tool.toolbit as toolbit
    except Exception:   # noqa: BLE001
        return []
    return sorted(name[len("ToolBit"):].lower() for name in dir(toolbit) if name.startswith("ToolBit") and name != "ToolBit")


# --- 13b: job, stock, tool controllers ---------------------------------------------------------------------------


def _path():
    try:
        import Path.Main.Job as job_module
        import Path.Main.Stock as stock_module
        import Path.Tool.Controller as controller_module
        import Path.Tool.toolbit as toolbit_module
    except ImportError as error:
        raise BridgeError("unsupported_feature", f"The CAM workbench is not available in this FreeCAD: {error}") from error
    return job_module, stock_module, controller_module, toolbit_module


def _number(value, label, low, high, inclusive_low=False):
    if type(value) not in (int, float) or not math.isfinite(value) or value > high or (value < low if inclusive_low else value <= low):
        raise BridgeError("invalid_arguments", f"{label} must be a finite number {'>=' if inclusive_low else '>'} {low:g} and <= {high:g}")
    return float(value)


def _label(value, default):
    if value is None:
        return default
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise BridgeError("invalid_arguments", "name requires 1..128 characters")
    return value


def _settle(document):
    """Recompute and let the GUI finish deferred tool-bit work inside the caller's transaction.

    Without the event pass FreeCAD removes a helper object after the transaction was committed and records it as a
    separate "Delete" undo step, so the first undo would revert that instead of the operation.
    """
    for _pass in range(2):
        document.recompute()
        if FreeCAD.GuiUp:
            import FreeCADGui

            FreeCADGui.updateGui()


def _mm(value):
    return FreeCAD.Units.Quantity(f"{value!r} mm")


def _is_job(obj):
    proxy = getattr(obj, "Proxy", None)
    return obj.TypeId == "Path::FeaturePython" and hasattr(proxy, "addToolController") and hasattr(obj, "Operations")


def _is_controller(obj):
    return obj.TypeId == "Path::FeaturePython" and hasattr(obj, "ToolNumber") and hasattr(obj, "SpindleSpeed")


def _job(doc_name, name):
    obj = _object(doc_name, name)
    if not _is_job(obj):
        raise BridgeError("invalid_arguments", f"'{name}' is not a CAM job", [_reference(obj)])
    return obj


def _controller(doc_name, name):
    obj = _object(doc_name, name)
    if not _is_controller(obj):
        raise BridgeError("invalid_arguments", f"'{name}' is not a CAM tool controller", [_reference(obj)])
    return obj


def _is_operation(obj):
    proxy = getattr(obj, "Proxy", None)
    return obj.TypeId == "Path::FeaturePython" and hasattr(obj, "ToolController") and proxy is not None \
        and type(proxy).__module__.startswith("Path.Op.")


def _operation(doc_name, name):
    obj = _object(doc_name, name)
    if not _is_operation(obj):
        raise BridgeError("invalid_arguments", f"'{name}' is not a CAM operation", [_reference(obj)])
    return obj


def _job_of_operation(operation):
    for obj in operation.Document.Objects:
        if _is_job(obj) and operation in _group_members(obj, "Operations"):
            return obj
    return None


def _job_of_controller(controller):
    for obj in controller.Document.Objects:
        if _is_job(obj) and controller in _controllers(obj):
            return obj
    return None


def _controllers(job):
    return [member for member in job.Tools.Group if _is_controller(member)]


def _model_objects(doc_name, names):
    document = _document(doc_name)
    if not isinstance(names, list) or not 1 <= len(names) <= MAX_MODELS or not all(isinstance(item, str) for item in names):
        raise BridgeError("invalid_arguments", f"model_names requires 1..{MAX_MODELS} object names")
    if len(set(names)) != len(names):
        raise BridgeError("invalid_arguments", "model_names must not contain duplicates")
    objects = []
    for name in names:
        obj = document.getObject(name)
        if obj is None:
            raise BridgeError("object_not_found", f"Object '{name}' is not in '{doc_name}'", [{"document": doc_name, "object": name}])
        shape = getattr(obj, "Shape", None)
        if shape is None or shape.isNull() or not (shape.Solids or shape.Faces):
            raise BridgeError("invalid_reference", f"'{name}' has no solid or face geometry to machine", [_reference(obj)])
        if _is_job(obj) or obj.TypeId.startswith("Path::"):
            raise BridgeError("invalid_reference", f"'{name}' is a CAM object, not a model", [_reference(obj)])
        objects.append(obj)
    return objects


def _stock_kind(stock):
    properties = stock.PropertiesList
    if "ExtXneg" in properties:
        return "from_base"
    if "Radius" in properties:
        return "cylinder"
    if "Length" in properties and "Width" in properties:
        return "box"
    return "unknown"


def _bbox(shape):
    try:
        box = shape.optimalBoundingBox(False, False)   # exact geometry; BoundBox follows the display triangulation in a GUI
    except Exception:   # noqa: BLE001 - older/limited shapes
        box = shape.BoundBox
    return {"min": [round(box.XMin, 6), round(box.YMin, 6), round(box.ZMin, 6)],
            "max": [round(box.XMax, 6), round(box.YMax, 6), round(box.ZMax, 6)]}


def _stock_summary(job):
    stock = job.Stock
    if stock is None:
        return None
    kind = _stock_kind(stock)
    summary = {"reference": _reference(stock), "kind": kind, "bounding_box_mm": _bbox(stock.Shape)}
    if kind == "from_base":
        summary["margin_mm"] = {side: float(getattr(stock, f"Ext{side}").getValueAs("mm"))
                                for side in ("Xneg", "Xpos", "Yneg", "Ypos", "Zneg", "Zpos")}
    elif kind == "box":
        summary["size_mm"] = [float(stock.Length.getValueAs("mm")), float(stock.Width.getValueAs("mm")), float(stock.Height.getValueAs("mm"))]
    elif kind == "cylinder":
        summary["radius_mm"] = float(stock.Radius.getValueAs("mm"))
        summary["height_mm"] = float(stock.Height.getValueAs("mm"))
    return summary


def _tool_summary(tool):
    if tool is None:
        return None
    summary = {"reference": _reference(tool), "label": tool.Label, "shape": str(getattr(tool, "ShapeID", "")),
               "type": str(getattr(tool, "ShapeType", ""))}
    for key, prop in (("diameter_mm", "Diameter"), ("length_mm", "Length")):
        if hasattr(tool, prop):
            summary[key] = float(getattr(tool, prop).getValueAs("mm"))
    if hasattr(tool, "Flutes"):
        summary["flutes"] = int(tool.Flutes)
    if hasattr(tool, "CuttingEdgeAngle"):
        summary["cutting_angle_deg"] = float(tool.CuttingEdgeAngle.getValueAs("deg"))
    return summary


def _controller_summary(controller):
    return {"reference": _reference(controller), "label": controller.Label, "tool_number": int(controller.ToolNumber),
            "spindle_speed_rpm": float(controller.SpindleSpeed), "spindle_direction": str(controller.SpindleDir),
            "horizontal_feed_mm_min": float(controller.HorizFeed.getValueAs("mm/min")),
            "vertical_feed_mm_min": float(controller.VertFeed.getValueAs("mm/min")),
            "tool": _tool_summary(controller.Tool)}


def _heights(job):
    sheet = job.SetupSheet
    result = {}
    for key, prop in (("clearance_height_offset_mm", "ClearanceHeightOffset"), ("safe_height_offset_mm", "SafeHeightOffset")):
        try:
            result[key] = float(FreeCAD.Units.Quantity(str(getattr(sheet, prop))).getValueAs("mm"))
        except Exception:   # noqa: BLE001 - report what is readable
            result[key] = None
    return result


def _warnings(job):
    warnings = []
    if not _controllers(job):
        warnings.append("The job has no tool controller; create one before adding operations.")
    if job.Stock is None:
        warnings.append("The job has no stock.")
    if not _job_post(job):
        warnings.append("No postprocessor is set; set one before exporting G-code (13d).")
    elif not str(job.PostProcessor):
        warnings.append(f"FreeCAD's job dialog cannot show postprocessor '{_job_post(job)}' in this version; it is stored for MCP export.")
    for controller in _controllers(job):
        if float(controller.SpindleSpeed) <= 0.0 or float(controller.HorizFeed.getValueAs("mm/min")) <= 0.0 \
                or float(controller.VertFeed.getValueAs("mm/min")) <= 0.0:
            warnings.append(f"Tool controller '{controller.Name}' has spindle speed or feed 0; set values with cam_edit_tool_controller.")
    return warnings


def _job_summary(job):
    models = [_reference(member) for member in job.Model.Group]
    return {"reference": _reference(job), "label": job.Label, "models": models, "stock": _stock_summary(job),
            "postprocessor": _job_post(job), "fixtures": [str(item) for item in job.Fixtures], "order_output_by": str(job.OrderOutputBy),
            "geometry_tolerance_mm": float(job.GeometryTolerance.getValueAs("mm")), **_heights(job),
            "tool_controllers": [_controller_summary(controller) for controller in _controllers(job)],
            "operations": [_entry_summary(op) for op in job.Operations.Group]}


def _check_post(name):
    posts = _shipped_postprocessors()
    if not isinstance(name, str) or name not in posts:
        raise BridgeError("invalid_arguments", f"post must be one of the postprocessors reported by get_capabilities.cam_runtime ({TARGET_POST} is the supported target)")
    return name


def _job_post(job):
    """Postprocessor of a job: FreeCAD's own field, else the one stored by this server (FreeCAD 26.x jobs only list legacy posts)."""
    return str(job.PostProcessor) or str(getattr(job, "BridgePostProcessor", ""))


def _set_job_post(job, post):
    native = post in job.getEnumerationsOfProperty("PostProcessor")
    if not native and not hasattr(job, "BridgePostProcessor"):
        job.addProperty("App::PropertyString", "BridgePostProcessor", "MCP", "Postprocessor that FreeCAD's PostProcessor field cannot hold")
    job.PostProcessor = post if native else ""
    if hasattr(job, "BridgePostProcessor"):
        job.BridgePostProcessor = "" if native else post


def _stock_arguments(kind, margin_mm, length_mm, width_mm, height_mm, radius_mm, origin_mm):
    """Validate stock parameters for a kind; returns normalized values (none are applied here)."""
    if kind not in STOCK_KINDS:
        raise BridgeError("invalid_arguments", f"stock_kind must be one of {list(STOCK_KINDS)}")
    unused = {"from_base": ("length_mm", "width_mm", "height_mm", "radius_mm", "origin_mm"),
              "box": ("margin_mm", "radius_mm"), "cylinder": ("margin_mm", "length_mm", "width_mm")}[kind]
    given = {"margin_mm": margin_mm, "length_mm": length_mm, "width_mm": width_mm, "height_mm": height_mm,
             "radius_mm": radius_mm, "origin_mm": origin_mm}
    for key in unused:
        if given[key] is not None:
            raise BridgeError("invalid_arguments", f"{key} does not apply to stock kind '{kind}'")
    values = {}
    if kind == "from_base":
        values["margin_mm"] = 1.0 if margin_mm is None else _number(margin_mm, "margin_mm", 0.0, 1000.0, inclusive_low=True)
    elif kind == "box":
        for key, value in (("length_mm", length_mm), ("width_mm", width_mm), ("height_mm", height_mm)):
            if value is None:
                raise BridgeError("invalid_arguments", f"{key} is required for a box stock")
            values[key] = _number(value, key, 0.0, 100000.0)
    else:
        for key, value in (("radius_mm", radius_mm), ("height_mm", height_mm)):
            if value is None:
                raise BridgeError("invalid_arguments", f"{key} is required for a cylinder stock")
            values[key] = _number(value, key, 0.0, 100000.0)
    if origin_mm is not None:
        if not isinstance(origin_mm, (list, tuple)) or len(origin_mm) != 3:
            raise BridgeError("invalid_arguments", "origin_mm must be [x, y, z] in mm")
        values["origin_mm"] = [_number(item, "origin_mm", -1e6, 1e6, inclusive_low=True) for item in origin_mm]
    return values


def _build_stock(job, kind, values):
    _job_module, stock_module, _controller_module, _toolbit = _path()
    if kind == "from_base":
        margin = FreeCAD.Vector(values["margin_mm"], values["margin_mm"], values["margin_mm"])
        return stock_module.CreateFromBase(job, margin, margin)
    box = job.Proxy.modelBoundBox(job) if hasattr(job.Proxy, "modelBoundBox") else None
    if kind == "box":
        origin = values.get("origin_mm")
        placement = FreeCAD.Placement(FreeCAD.Vector(*origin), FreeCAD.Rotation()) if origin else None
        if placement is None and box is not None:
            placement = FreeCAD.Placement(FreeCAD.Vector(box.XMin, box.YMin, box.ZMin), FreeCAD.Rotation())
        return stock_module.CreateBox(job, FreeCAD.Vector(values["length_mm"], values["width_mm"], values["height_mm"]), placement)
    origin = values.get("origin_mm")
    placement = None
    if origin:
        placement = FreeCAD.Placement(FreeCAD.Vector(*origin), FreeCAD.Rotation())
    elif box is not None:
        placement = FreeCAD.Placement(FreeCAD.Vector((box.XMin + box.XMax) / 2.0, (box.YMin + box.YMax) / 2.0, box.ZMin), FreeCAD.Rotation())
    return stock_module.CreateCylinder(job, values["radius_mm"], values["height_mm"], placement)


def _apply_stock(job, kind, values):
    """Replace the job stock by a new one of the requested kind (or update a from-base stock in place)."""
    document = job.Document
    current = job.Stock
    if current is not None and kind == "from_base" and _stock_kind(current) == "from_base":
        margin = _mm(values["margin_mm"])
        for side in ("Xneg", "Xpos", "Yneg", "Ypos", "Zneg", "Zpos"):
            setattr(current, f"Ext{side}", margin)
        return current
    new_stock = _build_stock(job, kind, values)
    job.Stock = new_stock
    if current is not None and current.Name != new_stock.Name:
        document.removeObject(current.Name)
    return new_stock


FIXTURES = ("G54", "G55", "G56", "G57", "G58", "G59")


OUTPUT_ORDERS = ("Fixture", "Tool", "Operation")


def _check_setup(fixtures, order_output_by):
    """Validate work offsets (setups) and output order before anything is created or changed."""
    if fixtures is not None:
        if not isinstance(fixtures, list) or not 1 <= len(fixtures) <= len(FIXTURES) or len(set(fixtures)) != len(fixtures) \
                or any(item not in FIXTURES for item in fixtures):
            raise BridgeError("invalid_arguments", f"fixtures must be 1..{len(FIXTURES)} different work offsets from {list(FIXTURES)}")
    if order_output_by is not None and order_output_by not in OUTPUT_ORDERS:
        raise BridgeError("invalid_arguments", f"order_output_by must be one of {list(OUTPUT_ORDERS)}")


def _apply_setup(job, fixtures, order_output_by):
    if fixtures is not None:
        job.Fixtures = list(fixtures)
    if order_output_by is not None:
        job.OrderOutputBy = order_output_by


def _set_heights(job, clearance, safe):
    sheet = job.SetupSheet
    if clearance is not None:
        sheet.ClearanceHeightOffset = f"{_number(clearance, 'clearance_height_offset_mm', 0.0, 10000.0, inclusive_low=True)!r} mm"
    if safe is not None:
        sheet.SafeHeightOffset = f"{_number(safe, 'safe_height_offset_mm', 0.0, 10000.0, inclusive_low=True)!r} mm"


def _tool_numbers(job, exclude=None):
    return {int(controller.ToolNumber) for controller in _controllers(job) if controller is not exclude}


def _feed(value, label):
    return FreeCAD.Units.Quantity(f"{_number(value, label, 0.0, 100000.0)!r} mm/min")


def _check_spindle(speed, direction):
    """Validate spindle values before anything is created or changed."""
    if speed is not None:
        _number(speed, "spindle_speed_rpm", 0.0, 1e6)
    if direction is not None and direction not in SPINDLE_DIRECTIONS:
        raise BridgeError("invalid_arguments", f"spindle_direction must be one of {list(SPINDLE_DIRECTIONS)}")


def _check_tool_values(diameter_mm, flutes):
    if diameter_mm is not None:
        _number(diameter_mm, "diameter_mm", 0.0, 500.0)
    if flutes is not None and (type(flutes) is not int or not 1 <= flutes <= 32):
        raise BridgeError("invalid_arguments", "flutes must be an integer 1..32")


def _spindle(controller, speed, direction):
    if speed is not None:
        controller.SpindleSpeed = float(speed)
    if direction is not None:
        controller.SpindleDir = direction


def _bit_from_dict(attrs, diameter_mm, flutes):
    """Tool bit with changed parameters built in one step; changing them on an attached bit makes FreeCAD rebuild the bit body in a
    separate "Delete" transaction, which would split the operation into two undo steps."""
    _job_module, _stock_module, _controller_module, toolbit_module = _path()
    parameter = attrs.setdefault("parameter", {})
    if diameter_mm is not None:
        if "Diameter" not in parameter:
            raise BridgeError("invalid_arguments", "This tool type has no diameter")
        parameter["Diameter"] = f"{float(diameter_mm)!r} mm"
    if flutes is not None:
        if "Flutes" not in parameter:
            raise BridgeError("invalid_arguments", "This tool type has no flutes")
        parameter["Flutes"] = int(flutes)
    return toolbit_module.ToolBit.from_dict(attrs)


# --- deletion: a job or tool controller together with the objects it owns ------------------------------------------


def _group_members(obj, prop):
    group = getattr(obj, prop, None)
    return [member for member in (group.Group if group is not None and hasattr(group, "Group") else [])]


def _closure(roots, protected):
    """Objects reachable from roots that nothing outside the set refers to (fixpoint), never including protected ones."""
    owned = set(roots)
    candidates = set()
    for root in roots:
        candidates.update(root.OutListRecursive)
    candidates -= protected | owned
    changed = True
    while changed:
        changed = False
        for obj in list(candidates):
            if any(parent not in owned and parent not in candidates for parent in obj.InList):
                candidates.discard(obj)
                changed = True
    return owned | candidates


def _job_roots(job):
    roots = [job]
    for prop in ("Model", "Operations", "Tools", "Workplanes", "SetupSheet", "Stock"):
        value = getattr(job, prop, None)
        if value is not None:
            roots.append(value)
    for prop in ("Model", "Operations", "Tools", "Workplanes"):
        roots.extend(_group_members(job, prop))
    return roots


def _delete_set(obj):
    """(kind, objects to delete, protected model objects) for a job or tool controller."""
    if _is_job(obj):
        roots = _job_roots(obj)
        protected = set()
        for clone in _group_members(obj, "Model"):
            protected.update(clone.OutListRecursive)
        return "job", _closure(roots, protected), protected
    if _is_operation(obj) or _is_dressup(obj):
        protected = set()
        job = _job_of_operation(obj)
        if job is not None:
            for clone in _group_members(job, "Model"):
                protected.add(clone)
                protected.update(clone.OutListRecursive)
            protected.update(_controllers(job))
            for controller in _controllers(job):
                protected.update(controller.OutListRecursive)
        roots = [obj]
        grew = True
        while grew:   # dressups that wrap anything being deleted go with it
            grew = False
            for item in obj.Document.Objects:
                if _is_dressup(item) and item.Base in roots and item not in roots:
                    roots.append(item)
                    grew = True
        return "dressup" if _is_dressup(obj) else "operation", _closure(roots, protected | ({obj.Base} if _is_dressup(obj) else set())), protected
    roots = [obj] + ([obj.Tool] if obj.Tool is not None else [])
    return "controller", _closure(roots, set()), set()


def _operations_using(controller):
    job = _job_of_controller(controller)
    if job is None:
        return []
    return [op for op in _group_members(job, "Operations") if getattr(op, "ToolController", None) is controller]


def _delete_plan(doc_name, obj_name):
    obj = _object(doc_name, obj_name)
    if not (_is_job(obj) or _is_controller(obj) or _is_operation(obj) or _is_dressup(obj)):
        raise BridgeError("invalid_arguments", f"'{obj_name}' is neither a CAM job, tool controller nor operation", [_reference(obj)])
    kind, objects, _protected = _delete_set(obj)
    if kind == "controller":
        users = _operations_using(obj)
        if users:
            raise BridgeError("precondition_failed", "The tool controller is used by operations: " + ", ".join(op.Name for op in users),
                              [_reference(op) for op in users])
    return obj, kind, objects


# --- operations (13c) ---------------------------------------------------------------------------------------------------------

_KIND_MODULES = {"profile": "Path.Op.Profile", "pocket": "Path.Op.Pocket", "face": "Path.Op.MillFace", "drilling": "Path.Op.Drilling", "engrave": "Path.Op.Engrave",
                 "helix": "Path.Op.Helix", "adaptive": "Path.Op.Adaptive", "slot": "Path.Op.Slot",
                 "vcarve": "Path.Op.Vcarve", "deburr": "Path.Op.Deburr", "thread_mill": "Path.Op.ThreadMilling", "surface": "Path.Op.Surface",
                 "waterline": "Path.Op.Waterline", "tapping": "Path.Op.Tapping"}


def _kind_of(operation):
    module = type(operation.Proxy).__module__
    for kind, name in _KIND_MODULES.items():
        if module == name:
            return kind
    return module.rsplit(".", 1)[-1].lower()


_CANNED_CYCLES = ("G81", "G82", "G83", "G73", "G84", "G85", "G86", "G89")


def _path_metrics(operation):
    """Cutting length and extent of the cutting moves (G1/G2/G3) of the computed toolpath; rapids count as commands only.

    Arcs use their true length. The extent covers start and end points of cutting moves, so approach moves and the unknown machine
    start position do not widen it."""
    import math

    position = {}
    length = 0.0
    low = {}
    high = {}
    commands = operation.Path.Commands
    for command in commands:
        name = command.Name.upper()
        parameters = command.Parameters
        if name in _CANNED_CYCLES and all(axis in parameters for axis in "XYZ"):
            retract = float(parameters.get("R", parameters["Z"]))
            bottom = float(parameters["Z"])
            length += abs(retract - bottom)
            for axis, value in (("X", float(parameters["X"])), ("Y", float(parameters["Y"])), ("Z", bottom)):
                low[axis] = value if axis not in low else min(low[axis], value)
                high[axis] = value if axis not in high else max(high[axis], value)
            high["Z"] = max(high["Z"], retract)
            position = {"X": float(parameters["X"]), "Y": float(parameters["Y"]), "Z": retract}
            continue
        if name not in ("G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03"):
            continue
        target = dict(position)
        for axis in ("X", "Y", "Z"):
            if axis in parameters:
                target[axis] = float(parameters[axis])
        cutting = name not in ("G0", "G00")
        if cutting and len(position) == 3 and len(target) == 3:
            extremes = []
            if name in ("G1", "G01"):
                length += math.dist([position[a] for a in "XYZ"], [target[a] for a in "XYZ"])
            else:
                centre = (position["X"] + float(parameters.get("I", 0.0)), position["Y"] + float(parameters.get("J", 0.0)))
                radius = math.hypot(position["X"] - centre[0], position["Y"] - centre[1])
                sweep = math.atan2(target["Y"] - centre[1], target["X"] - centre[0]) - math.atan2(position["Y"] - centre[1], position["X"] - centre[0])
                clockwise = name in ("G2", "G02")
                if clockwise and sweep >= 0:
                    sweep -= 2 * math.pi
                if not clockwise and sweep <= 0:
                    sweep += 2 * math.pi
                length += math.hypot(abs(sweep) * radius, target["Z"] - position["Z"])
                start_angle = math.atan2(position["Y"] - centre[1], position["X"] - centre[0])
                for quarter in range(4):          # axis extremes of the circle inside the swept angle (endpoints alone undershoot)
                    offset = (quarter * math.pi / 2 - start_angle) % (2 * math.pi)
                    if clockwise:
                        offset = (2 * math.pi - offset) % (2 * math.pi)
                    if 0 < offset < abs(sweep):
                        extremes.append({"X": centre[0] + radius * math.cos(quarter * math.pi / 2),
                                         "Y": centre[1] + radius * math.sin(quarter * math.pi / 2),
                                         "Z": position["Z"] + (target["Z"] - position["Z"]) * offset / abs(sweep)})
            for point in (position, target, *extremes):
                for axis, value in point.items():
                    low[axis] = value if axis not in low else min(low[axis], value)
                    high[axis] = value if axis not in high else max(high[axis], value)
        position = target
    result = {"commands": len(commands), "cutting_length_mm": round(length, 4)}
    if len(low) == 3:
        result["min_mm"] = [round(low[axis], 4) for axis in "XYZ"]
        result["max_mm"] = [round(high[axis], 4) for axis in "XYZ"]
    return result


def _operation_summary(operation):
    summary = {"reference": _reference(operation), "label": operation.Label, "kind": _kind_of(operation), "type": operation.TypeId,
               "active": bool(operation.Active), "valid": bool(operation.isValid()), "state": [str(item) for item in operation.State],
               "tool_controller": operation.ToolController.Name if operation.ToolController is not None else None,
               "start_depth_mm": float(operation.StartDepth.getValueAs("mm")) if hasattr(operation, "StartDepth") else None,
               "final_depth_mm": float(operation.FinalDepth.getValueAs("mm")) if hasattr(operation, "FinalDepth") else None,
               "base": [{"object": entry[0].Name, "subelements": list(entry[1])} for entry in operation.Base]
               if getattr(operation, "Base", None) else [],
               "toolpath": _path_metrics(operation)}
    for prop, key in (("StepDown", "step_down_mm"), (_step_over_property(operation), "step_over_percent"), ("PeckDepth", "peck_depth_mm"),
                      ("Width", "width_mm"), ("SampleInterval", "sample_interval_mm"), ("Pitch", "pitch_mm"), ("MajorDiameter", "major_diameter_mm"), ("MinorDiameter", "minor_diameter_mm")):
        if hasattr(operation, prop):
            value = getattr(operation, prop)
            summary[key] = float(value) if prop.startswith("StepOver") else float(value.getValueAs("mm"))
    if hasattr(operation, "Passes") and _kind_of(operation) == "thread_mill":
        summary["passes"] = int(operation.Passes)
    for prop in ("OffsetExtra", "RadialStockToLeaveOuter"):   # profile, and helix on 1.1 / 26.x
        if hasattr(operation, prop):
            summary["allowance_mm"] = float(getattr(operation, prop).getValueAs("mm"))
    for prop, key in (("Side", "side"), ("Direction", "direction"), ("OperationType", "operation_type")):
        if hasattr(operation, prop):
            summary[key] = str(getattr(operation, prop))
    return summary


def _resolve_base(job, kind, base):
    """Map [{"object": name, "subelements": ["Face3"]}] to [(job clone, [subelements])] and validate geometry for the kind."""
    import re

    if not isinstance(base, list) or not 1 <= len(base) <= MAX_BASE_ENTRIES:
        raise BridgeError("invalid_arguments", f"base requires 1..{MAX_BASE_ENTRIES} entries with object and subelements")
    clones = {}
    for clone in _group_members(job, "Model"):
        clones[clone.Name] = clone
        for source in getattr(clone, "Objects", []) or []:
            clones.setdefault(source.Name, clone)
    resolved = []
    total = 0
    for entry in base:
        if not isinstance(entry, dict) or not isinstance(entry.get("object"), str) or not isinstance(entry.get("subelements"), list):
            raise BridgeError("invalid_arguments", "each base entry needs 'object' (name) and 'subelements' (list of Face/Edge names)")
        clone = clones.get(entry["object"])
        if clone is None:
            raise BridgeError("invalid_reference", f"'{entry['object']}' is not a model of job '{job.Name}'; models: {sorted(set(clones))}",
                              [{"document": job.Document.Name, "object": entry["object"]}])
        subelements = entry["subelements"]
        if not 1 <= len(subelements) <= MAX_SUBELEMENTS or len(set(subelements)) != len(subelements):
            raise BridgeError("invalid_arguments", f"subelements requires 1..{MAX_SUBELEMENTS} unique names")
        total += len(subelements)
        shape = clone.Shape
        for sub in subelements:
            match = re.fullmatch(r"(Face|Edge)([1-9][0-9]*)", sub) if isinstance(sub, str) else None
            if match is None:
                raise BridgeError("invalid_arguments", f"'{sub}' is not a Face<n> or Edge<n> name")
            count = len(shape.Faces if match.group(1) == "Face" else shape.Edges)
            if int(match.group(2)) > count:
                raise BridgeError("invalid_reference", f"'{sub}' does not exist on '{entry['object']}' ({count} {match.group(1).lower()}s); "
                                  "list faces first, the topology may have changed", [_reference(clone)])
            if kind == "profile":
                continue
            if kind == "deburr":
                continue
            if kind == "engrave":
                if match.group(1) != "Edge":
                    raise BridgeError("invalid_reference", f"engrave follows edges; '{sub}' is a face", [_reference(clone)])
                continue
            if kind == "slot" and match.group(1) == "Edge":
                continue
            if match.group(1) != "Face":
                raise BridgeError("invalid_reference", f"{kind} operations need faces, not '{sub}'", [_reference(clone)])
            surface = shape.Faces[int(match.group(2)) - 1].Surface.__class__.__name__
            if kind in _HOLE_KINDS and surface != "Cylinder":
                raise BridgeError("invalid_reference", f"{kind} needs cylindrical hole faces; '{sub}' is a {surface}", [_reference(clone)])
            if kind in ("pocket", "face", "adaptive", "slot", "vcarve") and surface != "Plane":
                raise BridgeError("invalid_reference", f"{kind} needs planar faces; '{sub}' is a {surface}", [_reference(clone)])
        resolved.append((clone, list(subelements)))
    if total > MAX_SUBELEMENTS:
        raise BridgeError("invalid_arguments", f"at most {MAX_SUBELEMENTS} subelements in total")
    if kind == "slot" and total != 1:
        raise BridgeError("invalid_arguments", "slot takes exactly one planar face (cut along its longest direction) or one edge")
    return resolved


def _check_operation_values(kind, side, direction, step_down_mm, start_depth_mm, final_depth_mm, step_over_percent, peck_depth_mm,
                            operation_type=None, width_mm=None, thread=None, sample_interval_mm=None):
    if sample_interval_mm is not None:
        _number(sample_interval_mm, "sample_interval_mm", 0.05, 10)
        if kind not in ("surface", "waterline"):
            raise BridgeError("invalid_arguments", "sample_interval_mm applies to surface and waterline operations")
    if thread:
        if kind != "thread_mill":
            raise BridgeError("invalid_arguments", "pitch_mm, major_diameter_mm, minor_diameter_mm and passes apply to thread_mill operations")
        for key in ("pitch_mm", "major_diameter_mm", "minor_diameter_mm"):
            if key in thread:
                _number(thread[key], key, 0, 1000)
        if "passes" in thread and (type(thread["passes"]) is not int or not 1 <= thread["passes"] <= 20):
            raise BridgeError("invalid_arguments", "passes must be an integer 1..20")
        if "major_diameter_mm" in thread and "minor_diameter_mm" in thread and not thread["major_diameter_mm"] > thread["minor_diameter_mm"]:
            raise BridgeError("invalid_arguments", "major_diameter_mm must be larger than minor_diameter_mm")
    if kind == "deburr" and (start_depth_mm is not None or final_depth_mm is not None):
        raise BridgeError("invalid_arguments", "deburr has no depth range; its depth follows from the tool angle and width_mm")
    if width_mm is not None:
        _number(width_mm, "width_mm", 0, 1000)
        if kind != "deburr":
            raise BridgeError("invalid_arguments", "width_mm (chamfer width) applies to deburr operations")
    if operation_type is not None and (kind != "adaptive" or operation_type not in ADAPTIVE_TYPES):
        raise BridgeError("invalid_arguments", f"operation_type applies to adaptive operations only and must be one of {list(ADAPTIVE_TYPES)}")
    if side is not None and (kind not in _SIDE_KINDS or side not in PROFILE_SIDES):
        raise BridgeError("invalid_arguments", f"side is only valid for profile and adaptive operations and must be one of {list(PROFILE_SIDES)}")
    if direction is not None and (kind not in _DIRECTION_KINDS or direction not in PROFILE_DIRECTIONS):
        raise BridgeError("invalid_arguments", f"direction must be one of {list(PROFILE_DIRECTIONS)} (profile, pocket, face, helix)")
    if step_down_mm is not None:
        _number(step_down_mm, "step_down_mm", 0, 1000)
        if kind in ("drilling", "tapping"):
            raise BridgeError("invalid_arguments", "step_down_mm does not apply to drilling or tapping; use peck_depth_mm for drilling")
    for label, value in (("start_depth_mm", start_depth_mm), ("final_depth_mm", final_depth_mm)):
        if value is not None:
            _number(value, label, -100000, 100000, inclusive_low=True)
    if start_depth_mm is not None and final_depth_mm is not None and not start_depth_mm > final_depth_mm:
        raise BridgeError("invalid_arguments", "start_depth_mm must be above final_depth_mm (absolute Z)")
    if step_over_percent is not None:
        _number(step_over_percent, "step_over_percent", 0, 100)
        if kind not in _STEP_OVER_KINDS:
            raise BridgeError("invalid_arguments", "step_over_percent applies to pocket, face, adaptive and surface operations")
    if peck_depth_mm is not None:
        _number(peck_depth_mm, "peck_depth_mm", 0, 1000)
        if kind != "drilling":
            raise BridgeError("invalid_arguments", "peck_depth_mm applies to drilling operations")


def _check_allowance(allowance_mm, kind, controller, base):
    """Stock left on the wall. base: [(model object, [subelements])]."""
    if allowance_mm is None:
        return
    _number(allowance_mm, "allowance_mm", 0, 50, inclusive_low=True)
    if kind not in ("profile", "helix"):
        raise BridgeError("invalid_arguments", "allowance_mm applies to profile and helix operations")
    if kind == "helix" and allowance_mm > 0 and int(FreeCAD.Version()[0]) < 26:
        # FreeCAD 1.1 also adds the allowance to the inner radius: with more than one ring it leaves a pin in the middle.
        tool = float(controller.Tool.Diameter.getValueAs("mm"))
        largest = max(float(clone.Shape.Faces[int(sub[4:]) - 1].Surface.Radius) for clone, subs in base for sub in subs)
        if largest - allowance_mm > tool:
            raise BridgeError("unsupported_feature", f"On FreeCAD 1.1 a helix allowance needs a hole radius of at most the tool diameter "
                              f"plus the allowance ({tool + allowance_mm:g} mm here); use a larger tool, or a profile operation "
                              "with side Inside for the finishing pass", [_reference(controller)])


def _helix_direction(operation, direction):
    """A helix has no writable Direction: FreeCAD derives it from CutMode, so pick the mode that gives it."""
    for mode in ("Climb", "Conventional"):
        operation.CutMode = mode
        _settle(operation.Document)
        if str(operation.Direction) == direction:
            return
    raise BridgeError("operation_failed", f"FreeCAD gave the helix no {direction} direction", [_reference(operation)])


def _step_over_property(operation):
    """Adaptive calls it StepOverPercent on 26.x and StepOver on 1.1.x; the other operations use StepOver."""
    return "StepOverPercent" if hasattr(operation, "StepOverPercent") else "StepOver"


def _apply_operation_values(operation, side, direction, step_down_mm, start_depth_mm, final_depth_mm, step_over_percent, peck_depth_mm,
                            operation_type=None, width_mm=None, thread=None, sample_interval_mm=None, allowance_mm=None):
    """Depths and step-down are driven by expressions (stock/tool); a given value replaces the expression."""
    quantity = FreeCAD.Units.Quantity
    for prop, value in (("StartDepth", start_depth_mm), ("FinalDepth", final_depth_mm), ("StepDown", step_down_mm)):
        if value is not None:
            operation.setExpression(prop, None)
            setattr(operation, prop, quantity(f"{float(value)!r} mm"))
    if operation_type is not None:
        operation.OperationType = operation_type
    if width_mm is not None:
        operation.Width = quantity(f"{float(width_mm)!r} mm")
    if sample_interval_mm is not None:
        operation.SampleInterval = quantity(f"{float(sample_interval_mm)!r} mm")
    for key, prop in (("pitch_mm", "Pitch"), ("major_diameter_mm", "MajorDiameter"), ("minor_diameter_mm", "MinorDiameter")):
        if thread and key in thread:
            setattr(operation, prop, quantity(f"{float(thread[key])!r} mm"))
    if thread and "passes" in thread:
        operation.Passes = int(thread["passes"])
    if side is not None:
        operation.Side = side
    if allowance_mm is not None:
        prop = "RadialStockToLeaveOuter" if hasattr(operation, "RadialStockToLeaveOuter") else "OffsetExtra"
        operation.setExpression(prop, None)
        setattr(operation, prop, quantity(f"{float(allowance_mm)!r} mm"))
    if direction is not None and not hasattr(operation, "CutMode"):
        operation.Direction = direction
    if step_over_percent is not None:
        prop = _step_over_property(operation)
        setattr(operation, prop, int(round(step_over_percent)) if isinstance(getattr(operation, prop), int) else float(step_over_percent))
    if peck_depth_mm is not None:
        operation.PeckEnabled = True
        operation.setExpression("PeckDepth", None)
        operation.PeckDepth = quantity(f"{float(peck_depth_mm)!r} mm")


def _show_path(obj):
    """Operations built without the CAM GUI command have no view proxy, so FreeCAD draws their path only after reopening."""
    view = getattr(obj, "ViewObject", None)
    if view is not None and hasattr(view, "Proxy") and view.Proxy is None:
        view.Proxy = 0
        view.Visibility = True


def _check_tap(controller, resolved):
    if int(FreeCAD.Version()[0]) >= 26:   # 26.3.0 posts write F = 60 x pitch whatever the spindle speed
        raise BridgeError("unsupported_feature", "Tapping is not available on FreeCAD 26.x: its posts write a wrong G84 feed; "
                          "use FreeCAD 1.1 or a thread_mill operation", [_reference(controller)])
    tool = controller.Tool
    if str(getattr(tool, "ShapeType", "")).lower() != "tap" or float(tool.Pitch.getValueAs("mm")) <= 0:
        raise BridgeError("precondition_failed", "tapping needs a tap (tool_type 'tap' with pitch_mm)", [_reference(controller)])
    if float(controller.SpindleSpeed) <= 0 or str(controller.SpindleDir) != "Forward":
        raise BridgeError("precondition_failed", "tapping needs a spindle speed and direction Forward (right-hand threads)",
                          [_reference(controller)])
    size, pitch = float(tool.Diameter.getValueAs("mm")), float(tool.Pitch.getValueAs("mm"))
    for clone, subs in resolved:
        for sub in subs:
            hole = 2.0 * float(clone.Shape.Faces[int(sub[4:]) - 1].Surface.Radius)
            if not size - 2 * pitch <= hole < size:
                raise BridgeError("invalid_arguments", f"A {size:g} x {pitch:g} tap needs a core hole of about {size - pitch:g} mm, "
                                  f"the hole has {hole:g} mm", [_reference(controller)])


def _check_tapping_export(job, post_name, text):
    """A wrong tapping feed breaks the tool: only checked posts, and every G84 must carry pitch x spindle speed."""
    feeds = []
    for entry in job.Operations.Group:
        if _is_operation(entry) and bool(getattr(entry, "Active", True)) and _kind_of(entry) == "tapping":
            controller = entry.ToolController
            feeds.append(float(controller.Tool.Pitch.getValueAs("mm")) * float(controller.SpindleSpeed))
    if not feeds:
        return
    if post_name not in TAPPING_POSTS:
        raise BridgeError("unsupported_feature", f"Tapping can only be exported with the posts {list(TAPPING_POSTS)}; "
                          f"'{post_name}' has no correct G84 cycle", [_reference(job)])
    written = []
    for line in text.splitlines():
        words = line.split()
        if "G84" in words:
            written += [float(word[1:]) for word in words if word.startswith("F")] or [0.0]
    if not written or any(not any(abs(value - feed) <= 0.01 for feed in feeds) for value in written):
        raise BridgeError("operation_failed", f"The tapping feed in the G-code {written} does not match pitch x speed {feeds}; "
                          "nothing was written", [_reference(job)])


def _discard(operation):
    if operation is None:
        return
    try:
        operation.Document.removeObject(operation.Name)
    except Exception:   # noqa: BLE001 - best effort clean-up of a failed creation
        pass


# --- dressups (13c part 2) ----------------------------------------------------------------------------------------------------

_DRESSUP_MODULES = {"tags": "Path.Dressup.Tags", "ramp_entry": "Path.Dressup.Gui.RampEntry", "lead_in_out": "Path.Dressup.Gui.LeadInOut",
                    "dogbone": "Path.Dressup.DogboneII", "boundary": "Path.Dressup.Boundary"}


def _is_dressup(obj):
    proxy = getattr(obj, "Proxy", None)
    return obj.TypeId == "Path::FeaturePython" and proxy is not None and type(proxy).__module__.startswith("Path.Dressup") \
        and getattr(obj, "Base", None) is not None


def _dressup_kind(dressup):
    module = type(dressup.Proxy).__module__
    for kind, name in _DRESSUP_MODULES.items():
        if module == name:
            return kind
    return module.rsplit(".", 1)[-1].lower()


def _dressup_summary(dressup):
    summary = {"reference": _reference(dressup), "label": dressup.Label, "kind": "dressup", "dressup": _dressup_kind(dressup),
               "base": dressup.Base.Name, "valid": bool(dressup.isValid()), "state": [str(item) for item in dressup.State],
               "toolpath": _path_metrics(dressup)}
    for prop, key in (("Width", "width_mm"), ("Height", "height_mm"), ("Radius", "radius_mm"), ("RadiusIn", "radius_in_mm")):
        if hasattr(dressup, prop):
            summary[key] = float(getattr(dressup, prop).getValueAs("mm"))
    for prop, key in (("Angle", "angle_deg"),):
        if hasattr(dressup, prop):
            summary[key] = float(getattr(dressup, prop).getValueAs("deg"))
            if summary["dressup"] == "ramp_entry":   # FreeCAD measures it from the tool axis
                summary["ramp_slope_deg"] = round(90 - summary[key], 4)
    for prop, key in (("Method", "method"), ("StyleIn", "style_in"), ("StyleOut", "style_out"), ("Style", "style"), ("Incision", "incision"),
                      ("LeadIn", "lead_in"), ("LeadOut", "lead_out")):
        if hasattr(dressup, prop):
            value = getattr(dressup, prop)
            summary[key] = value if isinstance(value, bool) else str(value)
    if hasattr(dressup, "Positions"):
        summary["tag_count"] = len(dressup.Positions)
    if _dressup_kind(dressup) == "boundary":
        summary["inside"] = bool(dressup.Inside)
        if dressup.Stock is not None:
            box = dressup.Stock.Shape.BoundBox
            summary["region_mm"] = [round(box.XMin, 4), round(box.YMin, 4), round(box.XMax, 4), round(box.YMax, 4)]
    return summary


def _entry_summary(obj):
    if _is_dressup(obj):
        return _dressup_summary(obj)
    summary = _operation_summary(obj)
    superseded = [item.Name for item in obj.Document.Objects if _is_dressup(item) and item.Base is obj]
    if superseded:
        summary["dressed_by"] = superseded
    return summary


def _check_dressup_values(kind, width_mm, height_mm, angle_deg, radius_mm, method, style_in, style_out, lead_in, lead_out, style, incision,
                          region_mm=None, inside=None):
    allowed = {"tags": {"width_mm", "height_mm", "angle_deg", "radius_mm"}, "ramp_entry": {"angle_deg", "method"},
               "lead_in_out": {"radius_mm", "style_in", "style_out", "lead_in", "lead_out"}, "dogbone": {"style", "incision"},
               "boundary": {"region_mm", "inside"}}[kind]
    given = {"width_mm": width_mm, "height_mm": height_mm, "angle_deg": angle_deg, "radius_mm": radius_mm, "method": method,
             "style_in": style_in, "style_out": style_out, "lead_in": lead_in, "lead_out": lead_out, "style": style, "incision": incision,
             "region_mm": region_mm, "inside": inside}
    for key, value in given.items():
        if value is not None and key not in allowed:
            raise BridgeError("invalid_arguments", f"{key} does not apply to {kind} dressups; valid: {sorted(allowed)}")
    for key, low, high in (("width_mm", 0, 1000), ("height_mm", 0, 1000), ("angle_deg", 0, 90), ("radius_mm", 0, 1000)):
        if given[key] is not None:
            _number(given[key], key, low, high)
    for key, value, options in (("method", method, RAMP_METHODS), ("style_in", style_in, LEAD_STYLES), ("style_out", style_out, LEAD_STYLES),
                                ("style", style, DOGBONE_STYLES), ("incision", incision, DOGBONE_INCISIONS)):
        if value is not None and value not in options:
            raise BridgeError("invalid_arguments", f"{key} must be one of {list(options)}")
    if kind == "boundary":
        if not isinstance(region_mm, list) or len(region_mm) != 4:
            raise BridgeError("invalid_arguments", "boundary needs region_mm = [x_min, y_min, x_max, y_max] in document coordinates (mm)")
        for index, value in enumerate(region_mm):
            _number(value, "region_mm", -100000, 100000, inclusive_low=True)
        if not region_mm[2] > region_mm[0] or not region_mm[3] > region_mm[1]:
            raise BridgeError("invalid_arguments", "region_mm needs x_max > x_min and y_max > y_min")
    for key, value in (("lead_in", lead_in), ("lead_out", lead_out), ("inside", inside)):
        if value is not None and type(value) is not bool:
            raise BridgeError("invalid_arguments", f"{key} must be true or false")


# --- check, G-code export and analysis (13d) ----------------------------------------------------------------------------------

def _check_gouges(job, add):
    """Sweep every exported milling toolpath against the finished part."""
    import Part

    from freecad_ai_bridge import cam_gouge

    solids = [solid for clone in job.Model.Group for solid in clone.Shape.Solids]
    if not solids:
        add("warning", "gouge_not_checked", "The job model has no solid", job)
        return
    model = Part.makeCompound(solids)
    budget = cam_gouge.MAX_PIECES
    covered = {item.Base.Name for item in job.Operations.Group if _is_dressup(item)}
    for entry in job.Operations.Group:
        if entry.Name in covered or not getattr(entry, "Active", True) or entry.Path is None or not entry.Path.Commands:
            continue
        source = entry
        while _is_dressup(source):
            source = source.Base
        controller = getattr(source, "ToolController", None)
        tool = getattr(controller, "Tool", None)
        shape = str(getattr(tool, "ShapeType", getattr(tool, "ShapeName", ""))).lower()
        label = f"{type(getattr(source, 'Proxy', None)).__name__} {source.Name}".lower()
        if tool is None or any(word in label for word in ("engrave", "deburr", "vcarve", "tap")) or any(
                word in shape for word in ("vbit", "v-bit", "chamfer", "thread", "tap")):
            add("info", "gouge_not_checked", f"'{entry.Label}' cuts edges or threads on purpose and is not checked", entry)
            continue
        findings, used, stopped = cam_gouge.check_operation(entry.Path.Commands, model, float(tool.Diameter.getValueAs("mm")),
                                                            "ball" in shape, budget)
        budget -= used
        for found in findings:
            add("error", "gouge", f"'{entry.Label}' cuts {found['volume_mm3']} mm3 into the part near {found['point_mm']}"
                + (" in a rapid move" if found["rapid"] else ""), entry)
        if stopped or budget <= 0:
            add("warning", "gouge_check_incomplete", f"Toolpaths too long: checked up to '{entry.Label}' only", entry)
            return


def _sim_tool(tool):
    """Simulation cutter for a tool bit, or a text saying why it cannot be simulated."""
    from freecad_ai_bridge import cam_sim

    shape = str(getattr(tool, "ShapeID", "")).lower().replace(".fcstd", "")
    kind = str(getattr(tool, "ShapeType", "")).lower()
    name = next((item for item in cam_sim.SHAPES if item in (kind, shape)), None)
    name = {"vbit": "v-bit"}.get(kind, name)
    if name is None:
        return f"tool shape '{kind or shape}' is not simulated (supported: {', '.join(cam_sim.SHAPES)})"

    def value(prop, unit="mm"):
        item = getattr(tool, prop, None)
        return float(item.getValueAs(unit)) if item is not None else None

    angle = value("TipAngle", "deg") if name == "drill" else value("CuttingEdgeAngle", "deg")
    try:
        return cam_sim.Tool(name, value("Diameter"), corner_radius=value("CornerRadius") or value("FlatRadius") or 0.0,
                            angle_deg=angle, tip_diameter=value("TipDiameter") or 0.0,
                            cutting_height=value("CuttingEdgeHeight"), shank_diameter=value("ShankDiameter"))
    except (ValueError, TypeError) as error:
        return str(error)


def _simulate(job, add, resolution_mm, operations):
    """Height-field material removal over the exported toolpaths; adds issues and returns the report."""
    import time

    import Part

    from freecad_ai_bridge import cam_gouge
    try:
        from freecad_ai_bridge import cam_sim
    except ImportError as error:
        raise BridgeError("unsupported_feature", f"The simulation needs numpy inside FreeCAD: {error}") from error

    started = time.monotonic()
    if job.Stock is None or job.Stock.Shape.isNull():
        raise BridgeError("precondition_failed", "The job has no stock to simulate", [_reference(job)])
    solids = [solid for clone in job.Model.Group for solid in clone.Shape.Solids]
    covered = {item.Base.Name for item in job.Operations.Group if _is_dressup(item)}
    entries = [item for item in job.Operations.Group if item.Name not in covered]
    if operations is not None:
        known = {item.Name for item in entries}
        unknown = [name for name in operations if name not in known]
        if unknown:
            raise BridgeError("invalid_arguments", f"Not an exported operation or dressup of this job: {unknown}; a dressed "
                              "operation is simulated through its dressup", [_reference(job)])
        entries = [item for item in entries if item.Name in operations]
    names, moves, skipped, tools = [], [], [], {}
    position = {"X": None, "Y": None, "Z": None}
    for entry in entries:
        source = entry
        while _is_dressup(source):
            source = source.Base
        if not getattr(source, "Active", True) or not getattr(entry, "Active", True) or entry.Path is None or not entry.Path.Commands:
            continue
        controller = getattr(source, "ToolController", None)
        tool = getattr(controller, "Tool", None)
        cutter = "it has no tool" if tool is None else _sim_tool(tool)
        if "tapping" in type(getattr(source, "Proxy", None)).__module__.lower():
            cutter = "tapping is not simulated"
        if isinstance(cutter, str):
            if operations is not None:
                raise BridgeError("unsupported_feature", f"'{entry.Label}': {cutter}", [_reference(entry)])
            skipped.append({"operation": entry.Name, "reason": cutter})
            add("warning", "sim_operation_skipped", f"'{entry.Label}' is not simulated: {cutter}", entry)
            continue
        index = len(names)
        names.append(entry.Name)
        tools[tool.Name] = {"tool": tool.Label, "shape": cutter.shape, "diameter_mm": round(2 * cutter.radius, 4),
                            "shank_checked": cutter.cutting_height is not None and cutter.shank_radius is not None}
        for rapid, start, end in cam_gouge._moves(entry.Path.Commands, position, sagitta=0.003, cycle_rapids=True):
            moves.append((cutter, index, rapid, tuple(start), tuple(end)))
        if len(moves) > cam_sim.MAX_PIECES:
            raise BridgeError("limit_exceeded", f"More than {cam_sim.MAX_PIECES} toolpath moves; simulate fewer operations")
    if not moves:
        raise BridgeError("precondition_failed", "No toolpath to simulate", [_reference(job)])

    box = job.Stock.Shape.BoundBox
    width, depth = box.XLength, box.YLength
    resolution = resolution_mm if resolution_mm is not None else cam_sim.auto_resolution(
        width, depth, [(tool, rapid, start, end) for tool, _index, rapid, start, end in moves])
    nx, ny = max(1, math.ceil(width / resolution - 1e-9)), max(1, math.ceil(depth / resolution - 1e-9))
    if nx * ny > cam_sim.MAX_CELLS:
        raise BridgeError("limit_exceeded", f"{nx * ny} grid cells exceed {cam_sim.MAX_CELLS}; use resolution_mm >= "
                          f"{math.sqrt(width * depth / cam_sim.MAX_CELLS) * 1.01:.3f}")
    top, bottom = cam_sim.rasterize_shape(job.Stock.Shape, box.XMin, box.YMin, resolution, nx, ny)
    warnings = []
    model_volume = 0.0
    if solids:
        model = Part.makeCompound(solids)
        model_top, model_bottom = cam_sim.rasterize_shape(model, box.XMin, box.YMin, resolution, nx, ny)
        model_volume = sum(solid.Volume for solid in solids)
    else:
        model_top = model_bottom = top * float("nan")
        add("warning", "sim_no_model_solid", "The job model has no solid: nothing to compare the result with", job)
    simulation = cam_sim.Simulation(box.XMin, box.YMin, resolution, top, bottom, model_top)
    complete = simulation.run(moves)
    spacing = max(5.0, 4 * resolution)
    result = simulation.report(names, spacing)

    if solids:
        import numpy as np

        column = float(np.nansum(model_top - model_bottom)) * resolution * resolution
        if column - model_volume > max(0.01 * model_volume, 1.0):
            warnings.append(f"The model has about {column - model_volume:.0f} mm3 of voids under its top surface (undercuts, side or "
                            "inner holes): a height field cannot represent them; material there is neither checked nor reported.")
        if model.BoundBox.ZMax > box.ZMax + cam_sim.TOLERANCE or model.BoundBox.XMin < box.XMin - cam_sim.TOLERANCE \
                or model.BoundBox.XMax > box.XMax + cam_sim.TOLERANCE or model.BoundBox.YMin < box.YMin - cam_sim.TOLERANCE \
                or model.BoundBox.YMax > box.YMax + cam_sim.TOLERANCE:
            warnings.append("The model reaches outside the stock; those regions are not compared.")
    smallest = min(item["diameter_mm"] for item in tools.values())
    if resolution > smallest / 8:
        warnings.append(f"Resolution {resolution:g} mm is coarse for a {smallest:g} mm tool; give a smaller resolution_mm.")
    if not complete:
        add("warning", "sim_incomplete", "Simulation stopped at the time limit: the result covers only the first moves; use a "
            "coarser resolution_mm or fewer operations", job)

    for gouge in result["gouges"]["worst"]:
        add("error", "sim_gouge", f"Simulation: {gouge['depth_mm']} mm below the model near {gouge['point_mm']}"
            + (f" ({gouge['operation']})" if "operation" in gouge else ""), job)
    for found in result["rapid_through_material"]:
        add("error", "sim_rapid_in_material", f"Simulation: rapid move of '{found['operation']}' through {found['depth_mm']} mm "
            f"of material near {found['point_mm']}", job)
    for found in result["deeper_than_cutting_edge"]:
        add("warning", "sim_cutting_edge_exceeded", f"Simulation: '{found['operation']}' removes {found['depth_mm']} mm at once, "
            f"more than the cutting edge height, near {found['point_mm']}", job)
    for found in result["shank_collisions"]:
        add("error", "sim_shank_collision", f"Simulation: shank of '{found['operation']}' hits {found['depth_mm']} mm of "
            f"material near {found['point_mm']}", job)

    result.update({
        "resolution_mm": resolution, "grid": [nx, ny], "tolerance_mm": cam_sim.TOLERANCE, "complete": complete,
        "operations": names, "skipped": skipped, "tools": list(tools.values()), "moves": len(moves),
        "holder": "not checked (the tool bits carry no holder geometry)", "fixtures_and_clamps": "not checked",
        "runtime_s": round(time.monotonic() - started, 2),
        "accuracy": f"Heights are sampled at cell centres {resolution:g} mm apart: features narrower than that can be missed and "
                    f"areas and volumes are uncertain by about boundary length x {resolution / 2:g} mm x depth. Undercuts "
                    "cannot be represented; machine, deflection and runout are not modelled.",
        "notes": warnings})
    return result


def _output_path(path, overwrite):
    from pathlib import Path as FsPath

    if type(overwrite) is not bool:
        raise BridgeError("invalid_arguments", "overwrite must be boolean")
    if not isinstance(path, str) or not path:
        raise BridgeError("invalid_arguments", f"An absolute path ending in one of {list(GCODE_SUFFIXES)} is required")
    target = FsPath(path)
    if not target.is_absolute() or target.suffix.lower() not in GCODE_SUFFIXES:
        raise BridgeError("invalid_arguments", f"An absolute path ending in one of {list(GCODE_SUFFIXES)} is required")
    target = target.resolve()
    if not target.parent.is_dir() or (target.exists() and not target.is_file()):
        raise BridgeError("invalid_arguments", "Existing parent directory and regular output file required")
    if target.exists() and not overwrite:
        raise BridgeError("file_exists", "Existing output requires overwrite=true")
    return target


def _tool_runs(job):
    """Active operations of the job as [(tool controller, [entries])] in program order: one item per tool change."""
    group = list(job.Operations.Group)
    wrapped = [item.Base for item in group if _is_dressup(item)]
    runs = []
    for entry in group:
        source = entry
        while _is_dressup(source):
            source = source.Base
        if entry in wrapped or not getattr(source, "Active", True):
            continue
        controller = getattr(source, "ToolController", None)
        number = int(controller.ToolNumber) if controller is not None else None
        same = [run for run in (runs if str(job.OrderOutputBy) == "Tool" else runs[-1:]) if run[0] == number]
        if same:
            same[0][2].append(entry)
        else:
            runs.append((number, controller, [entry]))
    return [(controller, entries) for _number_, controller, entries in runs]


def _changes_tool_itself(text):
    """True if the program holds a tool change (M6) outside of comments, so the control or sender can act on it."""
    import re

    return any(re.search(r"(?<![A-Z0-9.])M0?6(?![0-9])", _strip_gcode(line)) for line in text.splitlines())


def _post_text(job, post_name, operations=None):
    """G-code of the job (or of the given operations) from a shipped postprocessor, without editor dialogs and without writing files."""
    from Path.Post.Processor import PostProcessorFactory

    if str(job.PostProcessorOutputFile).strip():
        raise BridgeError("precondition_failed", "The job has a PostProcessorOutputFile; clear it so the export cannot write elsewhere",
                          [_reference(job)])
    # FreeCAD keeps an operation in the job's list after a dressup wrapped it, and the postprocessor would export both: cut it twice.
    # Newer FreeCAD captures the list when the processor is created, so the list is reduced before that and restored afterwards.
    group = list(job.Operations.Group)
    wrapped = [item.Base for item in group if _is_dressup(item)]
    saved = job.PostProcessorArgs
    selected = [item for item in (group if operations is None else operations) if item not in wrapped]
    try:
        if selected != group:
            job.Operations.Group = selected
        processor = PostProcessorFactory.get_post_processor(job, post_name)
        if processor is None:
            raise BridgeError("unsupported_feature", f"Postprocessor '{post_name}' could not be loaded", [_reference(job)])
        module = getattr(processor, "script_module", None)
        has_editor = (module is not None and hasattr(module, "SHOW_EDITOR")) or "show-editor" in (getattr(processor, "argument_defaults", None) or {})
        if has_editor and "--no-show-editor" not in saved:
            job.PostProcessorArgs = (saved + " --no-show-editor").strip()   # posts open a modal G-code editor in the GUI otherwise
        sections = processor.export()
    finally:
        if selected != group:
            job.Operations.Group = group
        if job.PostProcessorArgs != saved:
            job.PostProcessorArgs = saved
    text = "\n".join(code for _name, code in (sections or []) if code)
    return text, len(sections or [])
