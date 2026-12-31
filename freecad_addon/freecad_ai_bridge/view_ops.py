"""View and export operations running inside FreeCAD."""

import base64
import math
import os
import re
import tempfile
from contextlib import contextmanager

import FreeCAD
import FreeCADGui

from freecad_ai_bridge.contracts import BridgeError, has_shape
from freecad_ai_bridge.transactions import (draft_wire_restore_guard, draft_wire_snapshot, object_identities, rebind_restored_expressions,
                                            repair_draft_wire_endpoints)

def _get_doc(doc_name=None):
    doc = FreeCAD.getDocument(doc_name) if doc_name else FreeCAD.ActiveDocument
    if not doc:
        raise ValueError("No active document")
    return doc


def _get_object(name, doc_name=None):
    doc = _get_doc(doc_name)
    obj = doc.getObject(name)
    if not obj:
        raise ValueError(f"Object '{name}' not found")
    return obj


# =============================================================================
# View Operations
# =============================================================================


MAX_IMAGE_SIZE = 4096
VIEW_METHODS = {"isometric": "viewIsometric", "front": "viewFront", "back": "viewRear", "top": "viewTop",
                "bottom": "viewBottom", "left": "viewLeft", "right": "viewRight"}


def _view(doc_name=None):
    """Active 3D view of an explicit or the active document."""
    if not FreeCAD.GuiUp:
        raise RuntimeError("GUI not available")
    doc = _get_doc(doc_name)
    gui_document = FreeCADGui.getDocument(doc.Name)
    active_view = gui_document.activeView() if gui_document else None
    if active_view is None or not hasattr(active_view, "viewIsometric"):
        raise ValueError(f"Document '{doc.Name}' has no 3D view")
    return doc, active_view


def _direction(direction):
    key = direction.lower() if isinstance(direction, str) else None
    if key not in VIEW_METHODS:
        raise ValueError(f"Unknown view direction '{direction}'; use one of {', '.join(VIEW_METHODS)}")
    return VIEW_METHODS[key]


def _apply_direction(active_view, method):
    """Switch the camera without navigation animation so the new orientation is final when this returns."""
    animated = hasattr(active_view, "isAnimationEnabled") and active_view.isAnimationEnabled()
    if animated:
        active_view.setAnimationEnabled(False)
    try:
        getattr(active_view, method)()
    finally:
        if animated:
            active_view.setAnimationEnabled(True)


@contextmanager
def _navigation_cube_hidden():
    """FreeCAD 26 renders the navigation cube into saved images; hide it so screenshots show only the model."""
    if int(FreeCAD.Version()[0]) < 26:
        yield
        return
    group = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/View")
    original = group.GetBool("ShowNaviCube", True)
    group.SetBool("ShowNaviCube", False)
    FreeCADGui.updateGui()
    try:
        yield
    finally:
        group.SetBool("ShowNaviCube", original)
        FreeCADGui.updateGui()


def get_screenshot(width: int = 800, height: int = 600,
                   view: str = None, doc_name: str = None) -> dict:
    """Capture a screenshot of the current 3D view.

    Args:
        width, height: Image size in pixels, 1..4096 each (larger offscreen buffers crash FreeCAD)
        view: Optional view preset - 'isometric', 'front', 'back', 'top', 'bottom', 'left', 'right'
    """
    for value in (width, height):
        if type(value) is not int or not 1 <= value <= MAX_IMAGE_SIZE:
            raise ValueError(f"Screenshot dimensions must be integers in 1..{MAX_IMAGE_SIZE}")
    method = _direction(view) if view else None
    doc, active_view = _view(doc_name)
    if method:
        _apply_direction(active_view, method)

    # Fit all objects in view
    doc.recompute()
    FreeCADGui.updateGui()
    active_view.fitAll()
    FreeCADGui.updateGui()

    # Save screenshot to temp file
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as image_file:
        tmp_file = image_file.name
    try:
        with _navigation_cube_hidden():
            active_view.saveImage(tmp_file, width, height, "Current")
        with open(tmp_file, "rb") as image_file:
            img_data = base64.b64encode(image_file.read()).decode("utf-8")
    finally:
        os.remove(tmp_file)

    return {
        "image_base64": img_data,
        "width": width,
        "height": height,
        "format": "png",
    }


def set_view(direction: str, doc_name: str = None) -> dict:
    """Set the 3D view direction of an explicit or the active document.

    Args:
        direction: 'isometric', 'front', 'back', 'top', 'bottom', 'left', 'right'
    """
    method = _direction(direction)
    doc, active_view = _view(doc_name)
    _apply_direction(active_view, method)
    FreeCADGui.updateGui()
    return {"view": direction.lower(), "document": doc.Name}


def fit_all(doc_name: str = None) -> dict:
    """Fit all objects in the view of an explicit or the active document."""
    doc, active_view = _view(doc_name)
    active_view.fitAll()
    FreeCADGui.updateGui()
    return {"status": "ok", "document": doc.Name}


def set_visibility(obj_name: str, visible: bool, doc_name: str = None) -> dict:
    """Set visibility of an object."""
    obj = _get_object(obj_name, doc_name)
    if obj.ViewObject:
        obj.ViewObject.Visibility = visible
    else:
        obj.Visibility = visible  # without a GUI only the document property exists
    FreeCADGui.updateGui()
    return {"name": obj_name, "visible": visible}


def _require_view_property(obj, prop, operation):
    """Reject objects whose view provider has no such appearance property (App::Link, spreadsheets, groups) with a clear message."""
    if not hasattr(obj.ViewObject, prop):
        raise ValueError(f"{operation}: object '{obj.Name}' ({obj.TypeId}) has no view property {prop}; "
                         "appearance can only be set on objects with their own shape view (for example Part/PartDesign features), "
                         "not on links, groups or spreadsheets - set it on the source object instead")


def _set_link_appearance(obj, color=None, transparency=None):
    """App::Link shows its own look only with a material override; False for objects with their own shape view.

    FreeCAD 26.3 keeps it in ShapeAppearance (one material per entry), 1.1 in ShapeMaterial.
    """
    view = obj.ViewObject
    # PropertiesList, not hasattr: a link answers for the properties of its source, and writing there colours every copy
    if "ShapeColor" in view.PropertiesList or "OverrideMaterial" not in view.PropertiesList:
        return False
    modern = "ShapeAppearance" in view.PropertiesList
    view.OverrideMaterial = True
    material = view.ShapeAppearance[0] if modern else view.ShapeMaterial
    if color is not None:
        material.DiffuseColor = color
    if transparency is not None:
        material.Transparency = transparency
    if modern:
        view.ShapeAppearance = (material,)
    else:
        view.ShapeMaterial = material
    return True


def _body_tips(doc):
    """{Body Name: Tip Name} and the object Names before a change, for _carry_body_looks (GUI only)."""
    if not getattr(FreeCAD, "GuiUp", False):
        return None
    return ({body.Name: body.Tip.Name for body in doc.Objects if body.TypeId == "PartDesign::Body" and body.Tip},
            {obj.Name for obj in doc.Objects})


def _carry_body_looks(doc, before):
    """A feature added to a Body starts in the default grey and hides the colour set before: give it the old Tip's look.

    Colours of single faces cannot follow (the faces are numbered anew); the most common one becomes the object colour.
    """
    if before is None:
        return
    tips, names = before
    for body_name, tip_name in tips.items():
        body, old = doc.getObject(body_name), doc.getObject(tip_name)
        tip = body.Tip if body else None
        if old is None or tip is None or tip.Name in names or not (old.ViewObject and tip.ViewObject):
            continue
        if "ShapeAppearance" not in old.ViewObject.PropertiesList:
            continue
        materials = list(old.ViewObject.ShapeAppearance)
        look = materials[0]
        if len(materials) > 1:
            colors = [tuple(material.DiffuseColor) for material in materials]
            look = materials[colors.index(max(set(colors), key=colors.count))]
        tip.ViewObject.ShapeAppearance = (look,)
        tip.ViewObject.Transparency = old.ViewObject.Transparency


def set_color(obj_name: str, r: float, g: float, b: float,
              doc_name: str = None, faces: list = None) -> dict:
    """Set color of an object (RGB values 0.0-1.0)."""
    if any(isinstance(channel, bool) or not isinstance(channel, (float, int)) or not math.isfinite(channel)
           or not 0 <= channel <= 1 for channel in (r, g, b)):
        raise ValueError("RGB channels must be finite numbers in 0..1")
    obj = _get_object(obj_name, doc_name)
    if faces is not None:
        import re

        shape = getattr(obj, "Shape", None)
        count = len(shape.Faces) if shape is not None else 0
        indices = [int(item[4:]) for item in faces if isinstance(item, str) and re.fullmatch(r"Face[1-9][0-9]*", item)]
        if not faces or len(indices) != len(faces) or max(indices, default=0) > count:
            raise ValueError(f"faces takes Face1..Face{count} of the object")
        _require_view_property(obj, "DiffuseColor", "set_color")
        colors = list(obj.ViewObject.DiffuseColor)
        if len(colors) != count:
            colors = [tuple(obj.ViewObject.ShapeColor)] * count
        for index in indices:
            colors[index - 1] = (float(r), float(g), float(b), colors[index - 1][3] if len(colors[index - 1]) > 3 else 1.0)
        obj.ViewObject.DiffuseColor = colors
    elif obj.ViewObject:
        color = (float(r), float(g), float(b))  # integers would be read as 0..255
        if not _set_link_appearance(obj, color=color):
            _require_view_property(obj, "ShapeColor", "set_color")
            obj.ViewObject.ShapeColor = color
    FreeCADGui.updateGui()
    return {"name": obj_name, "color": [r, g, b], **({"faces": faces} if faces is not None else {})}


def set_transparency(obj_name: str, transparency: int, doc_name: str = None) -> dict:
    """Set transparency of an object (0=opaque, 100=fully transparent)."""
    if type(transparency) is not int:
        raise ValueError("Transparency must be an integer percentage")
    transparency = max(0, min(100, transparency))
    obj = _get_object(obj_name, doc_name)
    if obj.ViewObject:
        if not _set_link_appearance(obj, transparency=transparency / 100.0):
            _require_view_property(obj, "Transparency", "set_transparency")
            obj.ViewObject.Transparency = transparency
    FreeCADGui.updateGui()
    return {"name": obj_name, "transparency": transparency}


# =============================================================================
# Export Operations
# =============================================================================


def _is_visible(obj):
    if FreeCAD.GuiUp:
        return bool(obj.ViewObject and obj.ViewObject.Visibility)
    return bool(obj.Visibility)


def _export_objects(doc_name, obj_names):
    doc = _get_doc(doc_name)
    if obj_names is not None:
        objects = [_get_object(name, doc.Name) for name in dict.fromkeys(obj_names)]
    else:
        objects = []
        for obj in doc.Objects:
            if not _is_visible(obj):
                continue
            parent = obj.getParentGeoFeatureGroup()
            skip = False
            while parent:
                if not _is_visible(parent) or hasattr(parent, "Shape"):
                    skip = True
                    break
                parent = parent.getParentGeoFeatureGroup()
            if not skip and (
                has_shape(obj)
                or (hasattr(obj, "Mesh") and obj.Mesh.CountFacets > 0)
            ):
                objects.append(obj)
    if not objects:
        raise ValueError("No exportable objects selected")
    return objects


def _export_mesh(path, objects):
    import Mesh
    import MeshPart

    combined = Mesh.Mesh()
    for obj in objects:
        if hasattr(obj, "Mesh"):
            mesh = obj.Mesh.copy()
        elif has_shape(obj):
            mesh = MeshPart.meshFromShape(
                Shape=obj.Shape, LinearDeflection=0.1, AngularDeflection=0.5, Relative=False
            )
        else:
            raise ValueError(f"Object '{obj.Name}' has no exportable shape or mesh")
        combined.addMesh(mesh)
    if combined.CountFacets == 0:
        raise ValueError("Selected objects contain no mesh faces")
    combined.write(path)
    return {"path": path, "objects_exported": len(objects), "facets": combined.CountFacets}


def export_step(path: str, obj_names: list = None, doc_name: str = None) -> dict:
    """Export objects to STEP format.

    Args:
        path: Output file path
        obj_names: List of object names to export (None = all visible)
    """
    import Import
    objects = _export_objects(doc_name, obj_names)
    for obj in objects:
        if not has_shape(obj):
            raise ValueError(f"Object '{obj.Name}' has no STEP-exportable shape")

    Import.export(objects, path)
    losses = ["FreeCAD feature history, constraints, and Assembly joints are not preserved in STEP."]
    return {"path": path, "objects_exported": len(objects), "format": "STEP",
            "losses": losses, "warnings": losses}


def export_stl(path: str, obj_names: list = None, doc_name: str = None) -> dict:
    """Export objects to STL format."""
    return _export_mesh(path, _export_objects(doc_name, obj_names))


def export_obj(path: str, obj_names: list = None, doc_name: str = None) -> dict:
    """Export objects to OBJ format."""
    return _export_mesh(path, _export_objects(doc_name, obj_names))


def import_step(path: str, doc_name: str = None) -> dict:
    """Import a STEP file."""
    import Import
    doc = _get_doc(doc_name)
    Import.insert(path, doc.Name)
    doc.recompute()
    return {"path": path, "document": doc.Name}


def import_stl(path: str, doc_name: str = None) -> dict:
    """Import an STL file."""
    import Mesh
    doc = _get_doc(doc_name)
    Mesh.insert(path, doc.Name)
    doc.recompute()
    return {"path": path, "document": doc.Name}


# =============================================================================
# Measurement
# =============================================================================


def measure_object(obj_name: str, doc_name: str = None) -> dict:
    """Get measurements of an object (volume, area, bounding box, center of mass)."""
    obj = _get_object(obj_name, doc_name)
    if not has_shape(obj):
        raise ValueError(f"Object '{obj_name}' has no shape")

    shape = obj.Shape
    bb = shape.BoundBox
    try:  # BRep-exact box: with a GUI triangulation present the default BoundBox follows the coarse mesh and undershoots (12b-5)
        bb = shape.optimalBoundingBox(False, False)
    except Exception:
        pass
    limits = [round(value, 9) + 0.0 for value in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)]
    result = {
        "name": obj_name,
        "volume": shape.Volume,
        "area": shape.Area,
        "bounding_box": {
            "x_length": limits[3] - limits[0],
            "y_length": limits[4] - limits[1],
            "z_length": limits[5] - limits[2],
            "min": {"x": limits[0], "y": limits[1], "z": limits[2]},
            "max": {"x": limits[3], "y": limits[4], "z": limits[5]},
        },
    }
    if hasattr(shape, "CenterOfMass"):
        com = shape.CenterOfMass
        result["center_of_mass"] = {"x": com.x, "y": com.y, "z": com.z}
    elif shape.Solids and abs(sum(solid.Volume for solid in shape.Solids)) > 1e-12:
        # Generic TopoShapes (e.g. PartDesign Pocket results) expose no CenterOfMass; use their solids.
        total = sum(solid.Volume for solid in shape.Solids)
        com = sum((solid.CenterOfMass * solid.Volume for solid in shape.Solids), FreeCAD.Vector()) * (1 / total)
        result["center_of_mass"] = {"x": com.x, "y": com.y, "z": com.z}
    return result


# checkpoint name -> (undo depth, undo names, state), per document; lives as long as this FreeCAD process
_CHECKPOINTS = {}


def _state(doc):
    """What a checkpoint must give back: objects with type, volume and placement."""
    state = []
    for obj in doc.Objects:
        shape = getattr(obj, "Shape", None)
        volume = round(float(shape.Volume), 6) if shape is not None and not shape.isNull() and shape.Solids else None
        state.append((obj.Name, obj.TypeId, volume, str(getattr(obj, "Placement", ""))))
    return sorted(state, key=lambda item: item[0])


def _to_checkpoint(doc, name):
    saved = _CHECKPOINTS.get(doc.Name, {}).get(name)
    if saved is None:
        raise BridgeError("object_not_found", f"No checkpoint '{name}' in {doc.Name}; set it with set_checkpoint",
                          [{"document": doc.Name}])
    depth, state = saved
    steps = doc.UndoCount - depth
    if steps < 0:
        raise BridgeError("invalid_state", f"The document is already before checkpoint '{name}'; nothing was changed",
                          [{"document": doc.Name}])
    for _ in range(steps):
        undo(doc.Name)
    if _state(doc) != state:
        for _ in range(steps):
            redo(doc.Name)
        raise BridgeError("invalid_state", f"Checkpoint '{name}' cannot be reached any more (the undo history changed or "
                          "was cut off); nothing was changed", [{"document": doc.Name}])
    return {"status": "ok", "checkpoint": name, "undone_steps": steps}


def undo(doc_name: str = None, set_checkpoint: str = None, to_checkpoint: str = None) -> dict:
    """Undo last operation, remember the present state under a name, or undo back to such a state."""
    doc = _get_doc(doc_name)
    if set_checkpoint and to_checkpoint:
        raise BridgeError("invalid_arguments", "Give set_checkpoint or to_checkpoint, not both")
    if set_checkpoint:
        _CHECKPOINTS.setdefault(doc.Name, {})[set_checkpoint] = (doc.UndoCount, _state(doc))
        return {"status": "ok", "checkpoint": set_checkpoint, "undo_depth": doc.UndoCount,
                "checkpoints": sorted(_CHECKPOINTS[doc.Name])}
    if to_checkpoint:
        return _to_checkpoint(doc, to_checkpoint)
    placements = draft_wire_snapshot(doc)
    identities = object_identities(doc)
    with draft_wire_restore_guard(doc):
        doc.undo()
    repaired = repair_draft_wire_endpoints(doc, placements)
    rebound = rebind_restored_expressions(doc, identities)
    doc.recompute()
    if FreeCAD.GuiUp:
        FreeCADGui.updateGui()
    return {"status": "ok", **({"draft_wire_endpoint_repairs": repaired} if repaired else {}),
            **({"rebound_expressions": rebound} if rebound else {})}


def get_selection(doc_name: str) -> dict:
    """What the user has selected in the FreeCAD window (empty without a window)."""
    doc = _get_doc(doc_name)
    if not FreeCAD.GuiUp:
        return {"selection": []}
    return {"selection": [{"object": entry.ObjectName, "subelements": list(entry.SubElementNames)[:50]}
                          for entry in FreeCADGui.Selection.getSelectionEx(doc.Name)[:50]]}


def redo(doc_name: str = None) -> dict:
    """Redo last undone operation."""
    doc = _get_doc(doc_name)
    placements = draft_wire_snapshot(doc)
    identities = object_identities(doc)
    with draft_wire_restore_guard(doc):
        doc.redo()
    repaired = repair_draft_wire_endpoints(doc, placements)
    rebound = rebind_restored_expressions(doc, identities)
    doc.recompute()
    if FreeCAD.GuiUp:
        FreeCADGui.updateGui()
    return {"status": "ok", **({"draft_wire_endpoint_repairs": repaired} if repaired else {}),
            **({"rebound_expressions": rebound} if rebound else {})}


_CONSOLE_TIME = re.compile(r"^(\d{2}):(\d{2}):(\d{2})  (.*)$")
_CONSOLE_ERROR = re.compile(r"\b(error|exception|traceback|critical|failed|fatal|cannot|can't|invalid)\b|^\w*Error\b", re.IGNORECASE)
_CONSOLE_WARNING = re.compile(r"\b(warning|deprecated|ignored|skipped)\b", re.IGNORECASE)
_CONSOLE_LEVELS = ("all", "error", "warning", "info")
_CONSOLE_MAX_ENTRY = 2000
_CONSOLE_MAX_TOTAL = 24000


def _console_entries(text):
    """Group Report view text into entries: a 'HH:MM:SS  text' line plus its continuation lines (tracebacks)."""
    entries = []
    for line in text.split("\n"):
        match = _CONSOLE_TIME.match(line)
        if match or not entries:
            entries.append({"time": f"{match.group(1)}:{match.group(2)}:{match.group(3)}" if match else None,
                            "lines": [match.group(4) if match else line]})
        else:
            entries[-1]["lines"].append(line)
    while entries and not "".join(entries[-1]["lines"]).strip():
        entries.pop()
    return entries


def _console_level(text):
    if _CONSOLE_ERROR.search(text):
        return "error"
    if _CONSOLE_WARNING.search(text):
        return "warning"
    return "info"


def get_console_log(max_entries: int = 50, level: str = "all", since_cursor: int = None, since_time: str = None,
                    contains: str = None) -> dict:
    """Read the tail of the FreeCAD Report view (read-only; nothing is typed into or executed by the console).

    The Report view keeps no message level, so level is inferred from the text (error/warning keywords); the Report view
    also omits debug log lines. An entry is one timestamped message with its continuation lines (for example a traceback).
    since_cursor: entries after this entry index (use next_cursor of the previous call); since_time: 'HH:MM:SS' local time of
    day, same day only. Returns the last max_entries matches in chronological order, each text bounded.
    """
    if not FreeCAD.GuiUp:
        raise BridgeError("console_unavailable", "The Report view needs the FreeCAD GUI")
    if type(max_entries) is not int or not 1 <= max_entries <= 500:
        raise BridgeError("invalid_arguments", "max_entries must be an integer in 1..500")
    if level not in _CONSOLE_LEVELS:
        raise BridgeError("invalid_arguments", f"level must be one of: {', '.join(_CONSOLE_LEVELS)}")
    if since_cursor is not None and (type(since_cursor) is not int or since_cursor < 0):
        raise BridgeError("invalid_arguments", "since_cursor must be a nonnegative integer")
    if since_time is not None and not (isinstance(since_time, str) and re.fullmatch(r"\d{2}:\d{2}:\d{2}", since_time)):
        raise BridgeError("invalid_arguments", "since_time must be HH:MM:SS")
    if contains is not None and (not isinstance(contains, str) or not contains or len(contains) > 256):
        raise BridgeError("invalid_arguments", "contains must be 1..256 characters")
    try:
        from PySide import QtWidgets
    except ImportError as error:
        raise BridgeError("console_unavailable", "Qt bindings are not available") from error
    window = FreeCADGui.getMainWindow()
    widget = None
    if window is not None:
        widget = next((item for item in window.findChildren(QtWidgets.QTextEdit) if item.objectName() == "Report view"), None)
    if widget is None:
        raise BridgeError("console_unavailable", "The Report view panel was not found in this FreeCAD session")
    entries = _console_entries(widget.toPlainText())
    total = len(entries)
    reset = since_cursor is not None and since_cursor > total  # view cleared or trimmed since the cursor was issued
    start = 0 if reset or since_cursor is None else since_cursor
    selected = []
    for index in range(start, total):
        entry = entries[index]
        text = "\n".join(entry["lines"]).rstrip()
        entry_level = _console_level(text)
        if level != "all" and entry_level != level:
            continue
        if since_time is not None and entry["time"] is not None and entry["time"] < since_time:
            continue
        if contains is not None and contains.lower() not in text.lower():
            continue
        selected.append({"index": index, "time": entry["time"], "level": entry_level, "text": text})
    matched = len(selected)
    selected = selected[-max_entries:]
    truncated = matched > len(selected)
    budget = _CONSOLE_MAX_TOTAL
    for item in reversed(selected):  # newest first keeps the most recent output when the byte budget runs out
        if len(item["text"]) > _CONSOLE_MAX_ENTRY:
            item["text"] = item["text"][:_CONSOLE_MAX_ENTRY] + " ...[truncated]"
            truncated = True
        budget -= len(item["text"])
        if budget < 0:
            selected = [kept for kept in selected if kept["index"] > item["index"]]
            truncated = True
            break
    return {"entries": selected, "matched": matched, "returned": len(selected), "truncated": truncated,
            "total_entries": total, "next_cursor": total, "cursor_reset": reset, "level_source": "text_heuristic",
            "warnings": ["Message levels are inferred from the text; the Report view stores no level."]}


class Animation:
    """Collects 3D view frames and writes them as an animated GIF. Needs the GUI and Pillow in FreeCAD's Python."""

    def __init__(self, doc_name: str, path: str):
        from pathlib import Path

        try:
            from PIL import Image
        except ImportError as error:
            raise BridgeError("unsupported_feature", "This FreeCAD has no Pillow module; GIF export is not available") from error
        target = Path(path) if isinstance(path, str) else None
        if target is None or not target.is_absolute() or target.suffix.lower() != ".gif" or not target.parent.is_dir():
            raise BridgeError("invalid_arguments", "gif_path must be an absolute .gif path in an existing directory")
        if target.exists():
            raise BridgeError("file_exists", "gif_path already exists; choose a new file name")
        self.path, self._image, self._frames = target, Image, []
        _doc, self._view = _view(doc_name)
        _apply_direction(self._view, _direction("isometric"))

    def frame(self):
        FreeCADGui.updateGui()
        if not self._frames:
            self._view.fitAll()
            FreeCADGui.updateGui()
        handle, name = tempfile.mkstemp(suffix=".png")
        os.close(handle)
        try:
            with _navigation_cube_hidden():
                self._view.saveImage(name, 640, 480, "Current")
            with self._image.open(name) as picture:
                self._frames.append(picture.convert("RGB"))
        finally:
            os.remove(name)

    def save(self) -> dict:
        self._frames[0].save(self.path, save_all=True, append_images=self._frames[1:], duration=100, loop=0)
        return {"path": str(self.path), "frames": len(self._frames), "bytes": self.path.stat().st_size}
