"""CAM operations for the bridge (stage 13).

13a provides the runtime probe (``get_capabilities.cam_runtime``); 13b adds job, stock and tool controller handling
(create, inspect, edit). No machining operation, dressup or G-code export exists yet (13c/13d).
``import Path``/``CAM`` stays lazy so a FreeCAD without the CAM workbench still loads the bridge.
Units: lengths mm, feeds mm/min, spindle speed 1/min. Quantities are always set with a unit string.
G-code and toolpaths are observations about the modelled job, never machine-checked programs.
"""

from __future__ import annotations

import os

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _document, _object, _reference
from freecad_ai_bridge.cam_gcode import _analyze_text
from freecad_ai_bridge.cam_support import (
    GCODE_SUFFIXES,
    TARGET_POST,
    _DISCLAIMER,
    _DRESSUP_MODULES,
    _KIND_MODULES,
    _apply_operation_values,
    _apply_setup,
    _apply_stock,
    _bit_from_dict,
    _changes_tool_itself,
    _check_allowance,
    _check_dressup_values,
    _check_gouges,
    _check_operation_values,
    _check_post,
    _check_setup,
    _check_spindle,
    _check_tap,
    _check_tapping_export,
    _check_tool_values,
    _closure,
    _controller,
    _controller_summary,
    _controllers,
    _delete_plan,
    _discard,
    _dressup_kind,
    _dressup_summary,
    _feed,
    _helix_direction,
    _is_dressup,
    _is_job,
    _is_operation,
    _job,
    _job_of_controller,
    _job_of_operation,
    _job_post,
    _job_summary,
    _kind_of,
    _label,
    _model_objects,
    _number,
    _operation,
    _operation_summary,
    _output_path,
    _path,
    _post_text,
    _present_operation_modules,
    _resolve_base,
    _set_heights,
    _set_job_post,
    _settle,
    _shipped_postprocessors,
    _show_path,
    _simulate,
    _spindle,
    _stock_arguments,
    _stock_summary,
    _tool_numbers,
    _tool_runs,
    _toolbit_shapes,
    _verified_posts,
    _warnings,
)

STAGE = "13d"
STATUS = "check_export_analysis"
OPERATIONS = ("cam_create_job", "cam_inspect", "cam_edit_job", "cam_create_tool_controller", "cam_edit_tool_controller", "cam_delete",
              "cam_create_operation", "cam_edit_operation", "cam_add_dressup", "cam_edit_dressup",
              "cam_check", "cam_export_gcode", "cam_analyze_gcode")
TOOL_TYPES = ("endmill", "ballend", "bullnose", "drill", "chamfer", "v-bit", "thread-mill", "tap")   # shape id "vbit" fails on 1.1.4 (Flutes None); "v-bit" (90 deg) and "chamfer" (60 deg) work on both
MAX_JOBS = 16
MAX_CONTROLLERS = 64
MAX_OPERATIONS = 64
MAX_GCODE_BYTES = 8 * 1024 * 1024
OPERATION_KINDS = ("profile", "pocket", "face", "drilling", "engrave", "helix", "adaptive", "slot", "vcarve", "deburr", "thread_mill", "surface", "waterline", "tapping")
DRESSUP_KINDS = ("tags", "ramp_entry", "lead_in_out", "dogbone", "boundary")

_CACHE: dict | None = None


def _probe_runtime(refresh: bool = False) -> dict:
    """Structured availability report; missing parts are reported, never raised."""
    global _CACHE
    if _CACHE is not None and not refresh:
        return _CACHE
    problems: list[str] = []
    cam_module = path_module = False
    try:
        import Path  # noqa: F401

        path_module = True
    except ImportError as exc:
        problems.append(f"Path module not importable: {exc}")
    try:
        import CAM  # noqa: F401

        cam_module = True
    except ImportError as exc:
        problems.append(f"CAM module not importable: {exc}")
    importable = {}
    for module_name in ("Path.Main.Job", "Path.Op.Profile", "Path.Tool.toolbit", "Path.Post.Processor"):
        try:
            __import__(module_name)
            importable[module_name] = True
        except Exception as exc:   # noqa: BLE001
            importable[module_name] = False
            problems.append(f"{module_name} not importable: {type(exc).__name__}: {exc}")
    posts = _shipped_postprocessors()
    if TARGET_POST not in posts:
        problems.append(f"Postprocessor '{TARGET_POST}' not shipped with this FreeCAD")
    operations = _present_operation_modules()
    usable = cam_module and path_module and all(importable.values()) and TARGET_POST in posts and "Profile" in operations
    _CACHE = {
        "stage": STAGE,
        "status": STATUS,
        "host_toolset": "cam (opt-in: FREECAD_MCP_TOOLSETS=all,cam)",
        "operations": list(OPERATIONS),
        "usable": usable,
        "cam_module": cam_module,
        "path_module": path_module,
        "modules": importable,
        "operation_modules": operations,
        "toolbit_shapes": _toolbit_shapes(),
        "postprocessors": posts,
        "target_postprocessor": TARGET_POST,
        "target_postprocessor_available": TARGET_POST in posts,
        "verified_postprocessors": [name for name in _verified_posts() if name in posts],
        "problems": problems,
        "notice": "Toolpaths and G-code are observations about the modelled job, not machine-checked.",
    }
    return _CACHE


def create_job(doc_name: str, model_names: list, name: str = "Job", post: str = "grbl", stock_kind: str = "from_base",
               margin_mm: float = None, length_mm: float = None, width_mm: float = None, height_mm: float = None,
               radius_mm: float = None, origin_mm: list = None, clearance_height_offset_mm: float = None,
               safe_height_offset_mm: float = None, fixtures: list = None, order_output_by: str = None) -> dict:
    """Create a CAM job for one or more model objects with stock, postprocessor and the default tool controller.

    fixtures are the work offsets (setups) G54..G59 the program is output for, once each, in this order; order_output_by groups the
    output by Fixture, Tool or Operation."""
    job_module, _stock_module, _controller_module, _toolbit = _path()
    document = _document(doc_name)
    label = _label(name, "Job")
    post = _check_post(post)
    _check_setup(fixtures, order_output_by)
    values = _stock_arguments(stock_kind, margin_mm, length_mm, width_mm, height_mm, radius_mm, origin_mm)
    models = _model_objects(doc_name, model_names)
    if sum(1 for obj in document.Objects if _is_job(obj)) >= MAX_JOBS:
        raise BridgeError("limit_exceeded", f"At most {MAX_JOBS} jobs per document")
    job = job_module.Create("Job", models, None)
    job.Label = label
    _set_job_post(job, post)
    if stock_kind != "from_base" or values["margin_mm"] != 1.0:   # the job's default stock is from-base with 1 mm margin
        _apply_stock(job, stock_kind, values)
    _set_heights(job, clearance_height_offset_mm, safe_height_offset_mm)
    _apply_setup(job, fixtures, order_output_by)
    _settle(document)
    return {"reference": _reference(job), "job": _job_summary(job), "warnings": [_DISCLAIMER, *_warnings(job)]}


def inspect_job(doc_name: str, job_name: str) -> dict:
    """Read a job: models, stock, postprocessor, heights, tool controllers and operations (bounded, no recompute)."""
    job = _job(doc_name, job_name)
    return {"reference": _reference(job), "job": _job_summary(job), "warnings": [_DISCLAIMER, *_warnings(job)]}


def edit_job(doc_name: str, job_name: str, name: str = None, post: str = None, stock_kind: str = None, margin_mm: float = None,
             length_mm: float = None, width_mm: float = None, height_mm: float = None, radius_mm: float = None,
             origin_mm: list = None, clearance_height_offset_mm: float = None, safe_height_offset_mm: float = None,
             fixtures: list = None, order_output_by: str = None) -> dict:
    """Change label, postprocessor, stock, height offsets, work offsets (fixtures) or output order of a job; at least one field is required."""
    job = _job(doc_name, job_name)
    stock_fields = (margin_mm, length_mm, width_mm, height_mm, radius_mm, origin_mm)
    if stock_kind is None and any(value is not None for value in stock_fields):
        raise BridgeError("invalid_arguments", "stock_kind is required when stock values are given")
    if all(value is None for value in (name, post, stock_kind, clearance_height_offset_mm, safe_height_offset_mm, fixtures, order_output_by)):
        raise BridgeError("invalid_arguments", "Give at least one field to change")
    values = _stock_arguments(stock_kind, margin_mm, length_mm, width_mm, height_mm, radius_mm, origin_mm) if stock_kind is not None else None
    label = _label(name, None) if name is not None else None
    post = _check_post(post) if post is not None else None
    _check_setup(fixtures, order_output_by)
    if label is not None:
        job.Label = label
    if post is not None:
        _set_job_post(job, post)
    if stock_kind is not None:
        _apply_stock(job, stock_kind, values)
    _set_heights(job, clearance_height_offset_mm, safe_height_offset_mm)
    _apply_setup(job, fixtures, order_output_by)
    _settle(job.Document)
    return {"reference": _reference(job), "job": _job_summary(job), "warnings": [_DISCLAIMER, *_warnings(job)]}


def create_tool_controller(doc_name: str, job_name: str, tool_type: str = "endmill", diameter_mm: float = 6.0, flutes: int = None,
                           name: str = None, tool_number: int = None, spindle_speed_rpm: float = None,
                           spindle_direction: str = None, horizontal_feed_mm_min: float = None,
                           vertical_feed_mm_min: float = None, pitch_mm: float = None) -> dict:
    """Create a tool bit and a tool controller for it and add the controller to the job."""
    _job_module, _stock_module, controller_module, toolbit_module = _path()
    job = _job(doc_name, job_name)
    if tool_type not in TOOL_TYPES:
        raise BridgeError("invalid_arguments", f"tool_type must be one of {list(TOOL_TYPES)}")
    if len(_controllers(job)) >= MAX_CONTROLLERS:
        raise BridgeError("limit_exceeded", f"At most {MAX_CONTROLLERS} tool controllers per job")
    used = _tool_numbers(job)
    number = tool_number if tool_number is not None else max(used | {0}) + 1
    if type(number) is not int or not 1 <= number <= 9999:
        raise BridgeError("invalid_arguments", "tool_number must be an integer 1..9999")
    if number in used:
        raise BridgeError("invalid_arguments", f"tool_number {number} is already used in this job", [_reference(job)])
    horizontal = _feed(horizontal_feed_mm_min, "horizontal_feed_mm_min") if horizontal_feed_mm_min is not None else None
    vertical = _feed(vertical_feed_mm_min, "vertical_feed_mm_min") if vertical_feed_mm_min is not None else None
    _check_spindle(spindle_speed_rpm, spindle_direction)
    _check_tool_values(diameter_mm, flutes)
    if (tool_type == "tap") != (pitch_mm is not None):
        raise BridgeError("invalid_arguments", "pitch_mm is required for a tap and only used by it")
    if pitch_mm is not None:
        _number(pitch_mm, "pitch_mm", 0, 20)
    label = _label(name, None) if name is not None else None
    document = job.Document
    try:
        bit = toolbit_module.ToolBit.from_shape_id(tool_type)
    except Exception as error:   # noqa: BLE001 - shape ids differ between FreeCAD versions
        raise BridgeError("unsupported_feature", f"Tool type '{tool_type}' is not available in this FreeCAD: {error}") from error
    if diameter_mm is not None or flutes is not None:
        bit = _bit_from_dict(bit.to_dict(), diameter_mm, flutes)
    tool = bit.attach_to_doc(document)
    if pitch_mm is not None:
        tool.Pitch = pitch_mm
    label = label or (f"TC: {float(tool.Diameter.getValueAs('mm')):g}mm {tool_type}" if hasattr(tool, "Diameter") else f"TC: {tool_type}")
    controller = controller_module.Create(label, tool, number, False)
    _spindle(controller, spindle_speed_rpm, spindle_direction)
    if horizontal is not None:
        controller.HorizFeed = horizontal
    if vertical is not None:
        controller.VertFeed = vertical
    job.Proxy.addToolController(controller)
    _settle(document)
    return {"reference": _reference(controller), "controller": _controller_summary(controller), "job": _reference(job),
            "warnings": [_DISCLAIMER]}


def edit_tool_controller(doc_name: str, controller_name: str, name: str = None, tool_number: int = None,
                         spindle_speed_rpm: float = None, spindle_direction: str = None,
                         horizontal_feed_mm_min: float = None, vertical_feed_mm_min: float = None,
                         diameter_mm: float = None, flutes: int = None) -> dict:
    """Change label, tool number, spindle, feeds and the tool's diameter/flutes of a tool controller; at least one field is required.

    Diameter and flutes cannot be changed on the attached bit (FreeCAD rebuilds the bit body in a separate undo step). They are applied
    by building a replacement bit with the new values, pointing the controller at it and removing the old bit in the same transaction,
    so one undo restores the old tool. Operations using the controller are recomputed with the new tool."""
    controller = _controller(doc_name, controller_name)
    fields = (name, tool_number, spindle_speed_rpm, spindle_direction, horizontal_feed_mm_min, vertical_feed_mm_min, diameter_mm, flutes)
    if all(value is None for value in fields):
        raise BridgeError("invalid_arguments", "Give at least one field to change")
    horizontal = _feed(horizontal_feed_mm_min, "horizontal_feed_mm_min") if horizontal_feed_mm_min is not None else None
    vertical = _feed(vertical_feed_mm_min, "vertical_feed_mm_min") if vertical_feed_mm_min is not None else None
    label = _label(name, None) if name is not None else None
    _check_spindle(spindle_speed_rpm, spindle_direction)
    _check_tool_values(diameter_mm, flutes)
    replacement = None
    if diameter_mm is not None or flutes is not None:
        old_tool = controller.Tool
        try:
            replacement = _bit_from_dict(old_tool.Proxy.to_dict(), diameter_mm, flutes)   # built first: a failure changes nothing
        except BridgeError:
            raise
        except Exception as error:   # noqa: BLE001 - tool bit internals differ between FreeCAD versions
            raise BridgeError("operation_failed", f"The tool could not be rebuilt with the new values: {error}", [_reference(controller)]) from error
    if tool_number is not None:
        if type(tool_number) is not int or not 1 <= tool_number <= 9999:
            raise BridgeError("invalid_arguments", "tool_number must be an integer 1..9999")
        job = _job_of_controller(controller)
        if job is not None and tool_number in _tool_numbers(job, exclude=controller):
            raise BridgeError("invalid_arguments", f"tool_number {tool_number} is already used in this job", [_reference(controller)])
    if replacement is not None:   # old bit and the helper objects only it owns go first (same order as cam_delete), then the new bit
        document = controller.Document
        old_name = old_tool.Name
        names = [old_name] + sorted(item.Name for item in _closure([old_tool], set()) if item is not old_tool)
        controller.Tool = None
        for object_name in names:
            if document.getObject(object_name) is not None:
                document.removeObject(object_name)
        controller.Tool = replacement.attach_to_doc(document)
    if label is not None:
        controller.Label = label
    if tool_number is not None:
        controller.ToolNumber = tool_number
    _spindle(controller, spindle_speed_rpm, spindle_direction)
    if horizontal is not None:
        controller.HorizFeed = horizontal
    if vertical is not None:
        controller.VertFeed = vertical
    _settle(controller.Document)
    return {"reference": _reference(controller), "controller": _controller_summary(controller), "warnings": [_DISCLAIMER]}


def preview_delete(doc_name: str, obj_name: str) -> dict:
    """List what deleting a job or tool controller would remove (read-only); the user's model objects are never listed."""
    obj, kind, objects = _delete_plan(doc_name, obj_name)
    names = sorted(item.Name for item in objects)
    return {"reference": _reference(obj), "kind": kind, "would_delete": names, "count": len(names),
            "warnings": ["Nothing was deleted; call cam_delete again with confirmed_objects set to would_delete to delete this set."]}


def delete(doc_name: str, obj_name: str, confirmed_objects: list) -> dict:
    """Delete a job or tool controller with the objects it owns; confirmed_objects must equal the current preview set."""
    obj, kind, objects = _delete_plan(doc_name, obj_name)
    names = sorted(item.Name for item in objects)
    if not isinstance(confirmed_objects, list) or sorted(confirmed_objects) != names:
        raise BridgeError("confirmation_required", "confirmed_objects must equal the current would_delete set of cam_delete (call it without confirmed_objects)",
                          [{"document": doc_name, "object": name} for name in names])
    document = obj.Document
    job = _job_of_controller(obj) if kind == "controller" else None
    job_name = job.Name if kind == "controller" and job is not None else None
    for name in [obj.Name] + [item for item in names if item != obj.Name]:   # names first: removal invalidates object handles
        if document.getObject(name) is not None:
            document.removeObject(name)
    if job_name is not None and document.getObject(job_name) is not None:
        _settle(document)
    return {"reference": {"document": doc_name}, "kind": kind, "deleted": names, "count": len(names), "warnings": []}


def create_operation(doc_name: str, job_name: str, kind: str, base: list, controller_name: str = None, name: str = None,
                     side: str = None, direction: str = None, step_down_mm: float = None, start_depth_mm: float = None,
                     final_depth_mm: float = None, step_over_percent: float = None, peck_depth_mm: float = None,
                     operation_type: str = None, width_mm: float = None, pitch_mm: float = None, major_diameter_mm: float = None,
                     minor_diameter_mm: float = None, passes: int = None, sample_interval_mm: float = None,
                     allowance_mm: float = None) -> dict:
    """Create a milling operation (see OPERATION_KINDS) on faces/edges of the job's model and compute its toolpath (no G-code).

    thread_mill: internal thread in cylindrical hole faces; pitch_mm is required, minor_diameter_mm defaults to the hole diameter and
    major_diameter_mm to minor + 1.0825 * pitch (ISO 60 degree thread).

    surface: 3D finishing of freeform faces by planar raster scan (any face types; use a ball-end tool); sample_interval_mm is the point
    spacing along a scan line, step_over_percent the line spacing.

    waterline: 3D finishing along constant-Z contours of freeform faces (any face types; use a ball-end tool), one contour per
    step_down_mm layer between start_depth_mm and final_depth_mm; sample_interval_mm is the point spacing along a contour. Uses
    OpenCAMLib, which ships with the FreeCAD builds checked here (Windows and Linux AppImage, 1.1.4 and 26.3.0)."""
    import importlib

    job = _job(doc_name, job_name)
    if kind not in OPERATION_KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {list(OPERATION_KINDS)}")
    if len(job.Operations.Group) >= MAX_OPERATIONS:
        raise BridgeError("limit_exceeded", f"A job holds at most {MAX_OPERATIONS} operations")
    thread = {key: value for key, value in (("pitch_mm", pitch_mm), ("major_diameter_mm", major_diameter_mm),
                                            ("minor_diameter_mm", minor_diameter_mm), ("passes", passes)) if value is not None}
    if kind == "thread_mill" and "pitch_mm" not in thread:
        raise BridgeError("invalid_arguments", "thread_mill needs pitch_mm")
    _check_operation_values(kind, side, direction, step_down_mm, start_depth_mm, final_depth_mm, step_over_percent, peck_depth_mm, operation_type, width_mm,
                            thread, sample_interval_mm)
    label = _label(name, f"{kind.capitalize()}")
    controllers = _controllers(job)
    if controller_name is not None:
        controller = _controller(doc_name, controller_name)
        if controller not in controllers:
            raise BridgeError("invalid_reference", f"Tool controller '{controller_name}' belongs to another job", [_reference(controller)])
    elif controllers:
        controller = controllers[0]
    else:
        raise BridgeError("precondition_failed", "The job has no tool controller; create one first", [_reference(job)])
    if kind == "vcarve" and not hasattr(controller.Tool, "CuttingEdgeAngle"):
        raise BridgeError("precondition_failed", "vcarve needs a V-bit or chamfer tool (tool_type 'v-bit' or 'chamfer')", [_reference(controller)])
    resolved = _resolve_base(job, kind, base)
    _check_allowance(allowance_mm, kind, controller, resolved)
    if kind == "tapping":
        _check_tap(controller, resolved)
    if kind == "thread_mill":
        if not hasattr(controller.Tool, "Crest"):
            raise BridgeError("precondition_failed", "thread_mill needs a thread mill tool (tool_type 'thread-mill')", [_reference(controller)])
        clone, subs = resolved[0]
        hole = 2.0 * float(clone.Shape.Faces[int(subs[0][4:]) - 1].Surface.Radius)
        thread.setdefault("minor_diameter_mm", round(hole, 4))
        thread.setdefault("major_diameter_mm", round(thread["minor_diameter_mm"] + 1.0825 * thread["pitch_mm"], 4))
        if not thread["major_diameter_mm"] > thread["minor_diameter_mm"]:
            raise BridgeError("invalid_arguments", "major_diameter_mm must be larger than minor_diameter_mm")
        if float(controller.Tool.Diameter.getValueAs("mm")) >= thread["minor_diameter_mm"]:
            raise BridgeError("invalid_arguments", "the thread mill is not smaller than the thread's minor diameter; use a smaller tool",
                              [_reference(controller)])
    _path()
    document = job.Document
    module = importlib.import_module(_KIND_MODULES[kind])
    operation = None
    try:
        # With several controllers FreeCAD asks the user to choose one (or fails headless); only the wanted one is visible while it decides.
        tools = list(job.Tools.Group)
        try:
            if len(tools) > 1:
                job.Tools.Group = [controller]
            operation = module.Create(label, parentJob=job)   # without it FreeCAD finds no job as soon as the document holds several
        finally:
            if job.Tools.Group != tools:
                job.Tools.Group = tools
        operation.Base = [(clone, subs) for clone, subs in resolved]
        job.Proxy.addOperation(operation)
        operation.ToolController = controller
        if kind == "waterline":
            operation.LayerMode = "Multi-pass"   # the default single pass cuts only one contour at the final depth
        _apply_operation_values(operation, side, direction, step_down_mm, start_depth_mm, final_depth_mm, step_over_percent, peck_depth_mm,
                                operation_type, width_mm, thread, sample_interval_mm, allowance_mm)
        _settle(document)
        if direction is not None and kind == "helix":
            _helix_direction(operation, direction)
        empty = operation.Path is None or len(operation.Path.Commands) == 0 or not operation.isValid()
    except Exception as error:   # noqa: BLE001 - CAM operations raise arbitrary errors
        _discard(operation)
        raise BridgeError("operation_failed", f"The CAM {kind} operation could not be created: {error}", [_reference(job)]) from error
    if empty:
        _discard(operation)
        raise BridgeError("operation_failed", f"The {kind} operation produced no toolpath for the given faces and depths", [_reference(job)])
    _show_path(operation)
    return {"reference": _reference(operation), "operation": _operation_summary(operation), "warnings": [_DISCLAIMER]}


def edit_operation(doc_name: str, operation_name: str, name: str = None, controller_name: str = None, active: bool = None,
                   side: str = None, direction: str = None, step_down_mm: float = None, start_depth_mm: float = None,
                   final_depth_mm: float = None, step_over_percent: float = None, peck_depth_mm: float = None,
                   operation_type: str = None, width_mm: float = None, pitch_mm: float = None, major_diameter_mm: float = None,
                   minor_diameter_mm: float = None, passes: int = None, sample_interval_mm: float = None,
                   allowance_mm: float = None) -> dict:
    """Change label, tool controller, active flag, side/direction, depths, step-down/over or peck of an operation."""
    operation = _operation(doc_name, operation_name)
    kind = _kind_of(operation)
    fields = (name, controller_name, active, side, direction, step_down_mm, start_depth_mm, final_depth_mm, step_over_percent, peck_depth_mm,
              operation_type, width_mm, pitch_mm, major_diameter_mm, minor_diameter_mm, passes, sample_interval_mm, allowance_mm)
    if all(value is None for value in fields):
        raise BridgeError("invalid_arguments", "Give at least one field to change")
    thread = {key: value for key, value in (("pitch_mm", pitch_mm), ("major_diameter_mm", major_diameter_mm),
                                            ("minor_diameter_mm", minor_diameter_mm), ("passes", passes)) if value is not None}
    _check_operation_values(kind, side, direction, step_down_mm, start_depth_mm, final_depth_mm, step_over_percent, peck_depth_mm, operation_type, width_mm, thread, sample_interval_mm)
    has_depths = hasattr(operation, "StartDepth") and hasattr(operation, "FinalDepth")
    if (start_depth_mm is not None or final_depth_mm is not None) and not has_depths:
        raise BridgeError("invalid_arguments", f"{kind} operations have no depth range; their depth follows from the tool and width", [_reference(operation)])
    start = start_depth_mm if start_depth_mm is not None else (float(operation.StartDepth.getValueAs("mm")) if has_depths else 0.0)
    final = final_depth_mm if final_depth_mm is not None else (float(operation.FinalDepth.getValueAs("mm")) if has_depths else -1.0)
    if (start_depth_mm is not None or final_depth_mm is not None) and not start > final:
        raise BridgeError("invalid_arguments", "start depth must stay above final depth (absolute Z)", [_reference(operation)])
    if active is not None and type(active) is not bool:
        raise BridgeError("invalid_arguments", "active must be true or false")
    label = _label(name, None) if name is not None else None
    controller = None
    if controller_name is not None:
        controller = _controller(doc_name, controller_name)
        job = _job_of_operation(operation)
        if job is None or controller not in _controllers(job):
            raise BridgeError("invalid_reference", "The tool controller belongs to another job", [_reference(controller)])
    _check_allowance(allowance_mm, kind, controller or getattr(operation, "ToolController", None), getattr(operation, "Base", None) or [])
    if label is not None:
        operation.Label = label
    if controller is not None:
        operation.ToolController = controller
    if active is not None:
        operation.Active = active
    _apply_operation_values(operation, side, direction, step_down_mm, start_depth_mm, final_depth_mm, step_over_percent, peck_depth_mm,
                            operation_type, width_mm, thread, sample_interval_mm, allowance_mm)
    _settle(operation.Document)
    if direction is not None and kind == "helix":
        _helix_direction(operation, direction)
    return {"reference": _reference(operation), "operation": _operation_summary(operation), "warnings": [_DISCLAIMER]}


def add_dressup(doc_name: str, operation_name: str, kind: str, width_mm: float = None, height_mm: float = None, angle_deg: float = None,
                radius_mm: float = None, method: str = None, style_in: str = None, style_out: str = None, lead_in: bool = None,
                lead_out: bool = None, style: str = None, incision: str = None, region_mm: list = None, inside: bool = None) -> dict:
    """Wrap an operation (or another dressup) of a job into a dressup: tags, ramp_entry, lead_in_out, dogbone or boundary.

    boundary limits the toolpath to a rectangle region_mm = [x_min, y_min, x_max, y_max] (document coordinates, over the full Z range);
    inside=false keeps what lies outside the rectangle instead."""
    import importlib

    base = _object(doc_name, operation_name)
    if not (_is_operation(base) or _is_dressup(base)):
        raise BridgeError("invalid_arguments", f"'{operation_name}' is not a CAM operation or dressup", [_reference(base)])
    if kind not in DRESSUP_KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {list(DRESSUP_KINDS)}")
    _check_dressup_values(kind, width_mm, height_mm, angle_deg, radius_mm, method, style_in, style_out, lead_in, lead_out, style, incision,
                          region_mm, inside)
    job = _job_of_operation(base)
    if job is None:
        raise BridgeError("precondition_failed", "The operation does not belong to a job", [_reference(base)])
    if len(job.Operations.Group) >= MAX_OPERATIONS:
        raise BridgeError("limit_exceeded", f"A job holds at most {MAX_OPERATIONS} operations")
    root = base
    while _is_dressup(root):
        root = root.Base
    if kind == "tags" and _kind_of(root) != "profile":
        raise BridgeError("invalid_arguments", "tags apply to profile operations only", [_reference(base)])
    if kind == "dogbone" and _kind_of(root) not in ("profile", "pocket"):
        raise BridgeError("invalid_arguments", "dogbone applies to profile and pocket operations", [_reference(base)])
    if kind == "ramp_entry":
        controller = root.ToolController
        if controller is None or float(controller.HorizFeed.getValueAs("mm/min")) <= 0 or float(controller.VertFeed.getValueAs("mm/min")) <= 0:
            raise BridgeError("precondition_failed", "The ramp entry needs horizontal and vertical feeds above 0 on the operation's tool controller; "
                              "set them with cam_edit_tool_controller first", [_reference(controller)] if controller is not None else [])
    if not FreeCAD.GuiUp and kind in ("ramp_entry", "lead_in_out"):
        raise BridgeError("unsupported_feature", f"The {kind} dressup needs the FreeCAD GUI session")
    _path()
    document = job.Document
    quantity = FreeCAD.Units.Quantity
    dressup = None
    try:
        module = importlib.import_module(_DRESSUP_MODULES[kind])
        if kind == "tags":
            dressup = module.Create(base)
        elif kind == "dogbone":
            dressup = module.Create(base)
            job.Proxy.addOperation(dressup, base)
        elif kind == "boundary":
            import Path.Main.Stock as stock_module

            dressup = module.Create(base)   # also registers the dressup in the job; its default stock is the whole model
            bounds = job.Stock.Shape.BoundBox
            z_low, z_high = bounds.ZMin - 10.0, bounds.ZMax + 100.0   # a mask must reach past the cut depth, a cut exactly on its face counts as outside
            mask = stock_module.CreateBox(job, FreeCAD.Vector(region_mm[2] - region_mm[0], region_mm[3] - region_mm[1], z_high - z_low))
            mask.Placement.Base = FreeCAD.Vector(region_mm[0], region_mm[1], z_low)
            previous = dressup.Stock
            dressup.Stock = mask
            if previous is not None:
                document.removeObject(previous.Name)
            if inside is not None:
                dressup.Inside = inside
        else:
            dressup = document.addObject("Path::FeaturePython", "RampEntryDressup" if kind == "ramp_entry" else "LeadInOutDressup")
            import inspect

            takes_base = "base" in inspect.signature(module.ObjectDressup.__init__).parameters   # 26.x passes the base to the constructor
            handler = module.ObjectDressup(dressup, base) if takes_base else module.ObjectDressup(dressup)
            if getattr(dressup, "Base", None) is not base:
                dressup.Base = base
            job.Proxy.addOperation(dressup, base)
            if hasattr(handler, "setup") and (kind == "ramp_entry" or takes_base):
                handler.setup(dressup)
        if dressup is None:
            raise RuntimeError("FreeCAD refused to create the dressup")
        for prop, value, unit in (("Width", width_mm, "mm"), ("Height", height_mm, "mm"), ("Radius", radius_mm, "mm"), ("Angle", angle_deg, "deg")):
            if value is not None and not (kind == "lead_in_out" and prop == "Radius"):
                setattr(dressup, prop, quantity(f"{float(value)!r} {unit}"))
        if kind == "lead_in_out" and radius_mm is not None:
            dressup.RadiusIn = quantity(f"{float(radius_mm)!r} mm")
            dressup.RadiusOut = quantity(f"{float(radius_mm)!r} mm")
        for prop, value in (("Method", method), ("StyleIn", style_in), ("StyleOut", style_out), ("LeadIn", lead_in), ("LeadOut", lead_out),
                            ("Style", style), ("Incision", incision)):
            if value is not None:
                setattr(dressup, prop, value)
        if kind == "lead_in_out":
            dressup.LeadIn = True if lead_in is None else lead_in
            dressup.LeadOut = True if lead_out is None else lead_out
        _settle(document)
        empty = dressup.Path is None or len(dressup.Path.Commands) == 0 or not dressup.isValid()
    except BridgeError:
        _discard(dressup)
        raise
    except Exception as error:   # noqa: BLE001 - CAM dressups raise arbitrary errors
        _discard(dressup)
        raise BridgeError("operation_failed", f"The {kind} dressup could not be created: {error}", [_reference(base)]) from error
    if empty:
        _discard(dressup)
        raise BridgeError("operation_failed", f"The {kind} dressup produced no toolpath", [_reference(base)])
    _show_path(dressup)
    return {"reference": _reference(dressup), "dressup": _dressup_summary(dressup), "warnings": [_DISCLAIMER]}


def edit_dressup(doc_name: str, dressup_name: str, width_mm: float = None, height_mm: float = None, angle_deg: float = None,
                 radius_mm: float = None, method: str = None, style_in: str = None, style_out: str = None, lead_in: bool = None,
                 lead_out: bool = None, style: str = None, incision: str = None, region_mm: list = None, inside: bool = None) -> dict:
    """Change the options of an existing dressup (same fields and per-kind rules as add_dressup); at least one field is required.

    A boundary dressup gets a new mask when region_mm changes. If the new values leave an empty toolpath the dressup stays as edited
    and a warning says so; undo restores the previous state."""
    dressup = _object(doc_name, dressup_name)
    if not _is_dressup(dressup):
        raise BridgeError("invalid_arguments", f"'{dressup_name}' is not a CAM dressup", [_reference(dressup)])
    kind = _dressup_kind(dressup)
    if kind not in DRESSUP_KINDS:
        raise BridgeError("unsupported_feature", f"Dressups of type '{kind}' cannot be edited", [_reference(dressup)])
    fields = (width_mm, height_mm, angle_deg, radius_mm, method, style_in, style_out, lead_in, lead_out, style, incision, region_mm, inside)
    if all(value is None for value in fields):
        raise BridgeError("invalid_arguments", "Give at least one field to change")
    _check_dressup_values(kind, width_mm, height_mm, angle_deg, radius_mm, method, style_in, style_out, lead_in, lead_out, style, incision,
                          region_mm if region_mm is not None else [0, 0, 1, 1], inside) if kind == "boundary" else \
        _check_dressup_values(kind, width_mm, height_mm, angle_deg, radius_mm, method, style_in, style_out, lead_in, lead_out, style, incision,
                              region_mm, inside)
    _path()
    document = dressup.Document
    quantity = FreeCAD.Units.Quantity
    if kind == "boundary" and region_mm is not None:
        import Path.Main.Stock as stock_module

        job = _job_of_operation(dressup)
        bounds = job.Stock.Shape.BoundBox
        z_low, z_high = bounds.ZMin - 10.0, bounds.ZMax + 100.0
        mask = stock_module.CreateBox(job, FreeCAD.Vector(region_mm[2] - region_mm[0], region_mm[3] - region_mm[1], z_high - z_low))
        mask.Placement.Base = FreeCAD.Vector(region_mm[0], region_mm[1], z_low)
        previous = dressup.Stock
        dressup.Stock = mask
        if previous is not None:
            document.removeObject(previous.Name)
    for prop, value, unit in (("Width", width_mm, "mm"), ("Height", height_mm, "mm"), ("Radius", radius_mm, "mm"), ("Angle", angle_deg, "deg")):
        if value is not None and not (kind == "lead_in_out" and prop == "Radius"):
            setattr(dressup, prop, quantity(f"{float(value)!r} {unit}"))
    if kind == "lead_in_out" and radius_mm is not None:
        dressup.RadiusIn = quantity(f"{float(radius_mm)!r} mm")
        dressup.RadiusOut = quantity(f"{float(radius_mm)!r} mm")
    for prop, value in (("Method", method), ("StyleIn", style_in), ("StyleOut", style_out), ("LeadIn", lead_in), ("LeadOut", lead_out),
                        ("Style", style), ("Incision", incision), ("Inside", inside)):
        if value is not None:
            setattr(dressup, prop, value)
    _settle(document)
    warnings = [_DISCLAIMER]
    if dressup.Path is None or len(dressup.Path.Commands) == 0 or not dressup.isValid():
        warnings.append("The dressup now produces no toolpath; change the values again or undo.")
    return {"reference": _reference(dressup), "dressup": _dressup_summary(dressup), "warnings": warnings}


def check_job(doc_name: str, job_name: str, gouge: bool = False, simulate: bool = False, resolution_mm: float = None,
              operations: list = None) -> dict:
    """Check a job for problems before export (read-only): missing tools/feeds, empty or invalid toolpaths, depths outside the stock.

    simulate runs the height-field material removal simulation (cam_sim) on a grid of resolution_mm for all or the given operations."""
    job = _job(doc_name, job_name)
    if not simulate and (resolution_mm is not None or operations is not None):
        raise BridgeError("invalid_arguments", "resolution_mm and operations only apply with simulate=true")
    if resolution_mm is not None:
        _number(resolution_mm, "resolution_mm", 0.02, 10.0, inclusive_low=True)
    if operations is not None and (not isinstance(operations, list) or not 1 <= len(operations) <= MAX_OPERATIONS
                                   or not all(isinstance(item, str) for item in operations)):
        raise BridgeError("invalid_arguments", f"operations requires 1..{MAX_OPERATIONS} operation or dressup names")
    issues = []

    def add(severity, code, message, obj=None):
        issues.append({"severity": severity, "code": code, "message": message, **({"object": obj.Name} if obj is not None else {})})

    controllers = _controllers(job)
    if not controllers:
        add("error", "no_tool_controller", "The job has no tool controller", job)
    for controller in controllers:
        if float(controller.SpindleSpeed) <= 0:
            add("warning", "spindle_speed_zero", f"Tool controller '{controller.Label}' has spindle speed 0", controller)
        if float(controller.HorizFeed.getValueAs("mm/min")) <= 0 or float(controller.VertFeed.getValueAs("mm/min")) <= 0:
            add("warning", "feed_zero", f"Tool controller '{controller.Label}' has a feed of 0", controller)
    entries = list(job.Operations.Group)
    if not entries:
        add("error", "no_operations", "The job has no operations", job)
    stock = _stock_summary(job)
    z_low, z_high = (stock["bounding_box_mm"]["min"][2], stock["bounding_box_mm"]["max"][2]) if stock.get("bounding_box_mm") else (None, None)
    covered = {item.Base.Name for item in entries if _is_dressup(item)}
    active = 0
    for entry in entries:
        if not bool(getattr(entry, "Active", True)):
            add("info", "operation_inactive", f"'{entry.Label}' is inactive and not exported", entry)
            continue
        if entry.Name in covered:
            add("info", "operation_wrapped", f"'{entry.Label}' is wrapped by a dressup; check the dressup's toolpath", entry)
            continue
        active += 1
        if not entry.isValid() or entry.Path is None or len(entry.Path.Commands) == 0:
            add("error", "empty_toolpath", f"'{entry.Label}' has no valid toolpath; recompute or fix its depths/faces", entry)
            continue
        if _is_operation(entry) and z_low is not None and hasattr(entry, "FinalDepth") and hasattr(entry, "StartDepth"):
            final = float(entry.FinalDepth.getValueAs("mm"))
            start = float(entry.StartDepth.getValueAs("mm"))
            if final < z_low - 1e-6:
                add("warning", "depth_below_stock", f"'{entry.Label}' cuts to Z {final:g}, below the stock bottom {z_low:g}", entry)
            if start > z_high + 1e-6 + float(job.SetupSheet.SafeHeightOffset.getValueAs("mm")):
                add("warning", "start_above_stock", f"'{entry.Label}' starts at Z {start:g}, well above the stock top {z_high:g}", entry)
        controller = getattr(entry, "ToolController", None)
        if _is_operation(entry) and controller is None:
            add("error", "no_tool_controller", f"'{entry.Label}' has no tool controller", entry)
    if entries and active == 0:
        add("warning", "nothing_to_export", "No active operation would be exported")
    posts = _shipped_postprocessors()
    if _job_post(job) not in posts:
        add("error", "post_unavailable", f"Postprocessor '{_job_post(job)}' is not available in this FreeCAD", job)
    if gouge:
        _check_gouges(job, add)
    simulation = _simulate(job, add, resolution_mm, operations) if simulate else None
    errors = sum(1 for item in issues if item["severity"] == "error")
    return {"reference": _reference(job), "ok": errors == 0, "errors": errors,
            "warnings_count": sum(1 for item in issues if item["severity"] == "warning"), "issues": issues, "operations": len(entries),
            **({"simulation": simulation} if simulation is not None else {}),
            "warnings": [_DISCLAIMER, *(simulation["notes"] if simulation is not None else [])]}


def export_gcode(doc_name: str, job_name: str, path: str, overwrite: bool = False, post: str = None, split_tools: bool = None) -> dict:
    """Post-process the job to G-code and write it atomically to an absolute path; returns the analysis of the written code.

    split_tools writes one program per tool change (name_1_T1.nc, name_2_T2.nc, ...). None splits only if the post cannot change
    tools itself (GRBL writes M6 as a comment, so the machine would keep cutting with the old tool)."""
    import os
    import tempfile
    from pathlib import Path as FsPath

    job = _job(doc_name, job_name)
    post_name = _check_post(post if post is not None else _job_post(job))
    target = _output_path(path, overwrite)
    verdict = check_job(doc_name, job_name)
    if verdict["errors"]:
        raise BridgeError("precondition_failed", "The job has errors; run cam_check and fix them before exporting", [_reference(job)])
    _path()
    runs = _tool_runs(job)
    try:
        text, sections = _post_text(job, post_name)
        split = len(runs) > 1 and (split_tools if split_tools is not None else not _changes_tool_itself(text))
        texts = [_post_text(job, post_name, entries)[0] for _controller, entries in runs] if split else [text]
    except BridgeError:
        raise
    except Exception as error:   # noqa: BLE001 - postprocessor scripts raise arbitrary errors
        raise BridgeError("operation_failed", f"Postprocessor '{post_name}' failed: {error}", [_reference(job)]) from error
    _check_tapping_export(job, post_name, text)
    if not any(token in text for token in ("G1", "G01", "G2", "G3", "G81", "G83", "G84")):
        raise BridgeError("operation_failed", "The postprocessor produced no cutting moves", [_reference(job)])
    targets = [target]
    if split:
        text = "\n".join(texts)
        targets = [_output_path(str(target.with_name(f"{target.stem}_{index}_T{int(controller.ToolNumber)}{target.suffix}")), overwrite)
                   for index, (controller, _entries) in enumerate(runs, 1)]
    analysis = _analyze_text(text)
    try:
        with tempfile.TemporaryDirectory(prefix="freecad-gcode-", dir=target.parent) as directory:
            staged = []
            for index, content in enumerate(texts):
                staged.append(FsPath(directory) / f"out{index}.gcode")
                staged[-1].write_text(content if content.endswith("\n") else content + "\n", encoding="utf-8", newline="\n")
            written = []
            try:
                for source, destination in zip(staged, targets):
                    if overwrite:
                        os.replace(source, destination)
                    else:
                        os.link(source, destination)
                        written.append(destination)
            except FileExistsError as error:
                for destination in written:  # leave no partial set of programs behind
                    destination.unlink()
                raise BridgeError("file_exists", "Output appeared during export; not overwritten") from error
    except BridgeError:
        raise
    except Exception as error:   # noqa: BLE001
        failure = BridgeError("file_write_failed", f"G-code export failed at {target}: {error}", [_reference(job)])
        failure.bridge_state = "unknown"
        raise failure from error
    files = [{"path": str(item), "bytes": item.stat().st_size} for item in targets]
    extra = []
    if split:
        for entry, (controller, operations) in zip(files, runs):
            entry.update({"tool_number": int(controller.ToolNumber), "tool": controller.Label, "operations": [op.Label for op in operations]})
        extra = [f"{len(files)} programs, one per tool: run them in this order, change the tool before each one and set the Z zero again."]
    elif len(runs) > 1 and not _changes_tool_itself(text):
        extra = ["The program needs several tools but holds no tool change the control can act on: the machine will NOT stop. "
                 "Export with split_tools=true."]
    return {"reference": _reference(job), "path": str(targets[0]), "bytes": files[0]["bytes"], "files": files, "post": post_name,
            "sections": sections, "analysis": analysis, "check": {"errors": verdict["errors"], "warnings": verdict["warnings_count"]},
            "warnings": extra + ["File export is not undoable.", "G-code is not machine-checked; verify it in a simulator and with a dry run before cutting."]
            + ([] if post_name in _verified_posts() else [f"Postprocessor '{post_name}' is not verified by this server on this FreeCAD (verified: {list(_verified_posts())}); check the G-code dialect for your controller."])
            + [item["message"] for item in verdict["issues"] if item["severity"] == "warning"]}


def analyze_gcode(path: str, doc_name: str = None) -> dict:
    """Analyze an existing G-code file on the FreeCAD host (read-only): extents, depth range, feeds, speeds, cutting length, time estimate."""
    from pathlib import Path as FsPath

    if not isinstance(path, str) or not path:
        raise BridgeError("invalid_arguments", f"An absolute path ending in one of {list(GCODE_SUFFIXES)} is required")
    source = FsPath(path)
    if not source.is_absolute() or source.suffix.lower() not in GCODE_SUFFIXES:
        raise BridgeError("invalid_arguments", f"An absolute path ending in one of {list(GCODE_SUFFIXES)} is required")
    source = source.resolve()
    if not source.is_file():
        raise BridgeError("file_not_found", f"'{source}' is not a file")
    if source.stat().st_size > MAX_GCODE_BYTES:
        raise BridgeError("limit_exceeded", f"G-code files above {MAX_GCODE_BYTES} bytes are not analyzed")
    text = source.read_text(encoding="utf-8", errors="replace")
    analysis = _analyze_text(text)
    return {"path": str(source), "bytes": source.stat().st_size, "analysis": analysis,
            "warnings": ["The analysis reads G-code text; it is not a simulation and the time estimate ignores rapids, acceleration and dwell."]}
