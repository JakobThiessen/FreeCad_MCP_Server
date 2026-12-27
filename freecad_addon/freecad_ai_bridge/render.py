"""Images the 3D view cannot give directly: capped sections, isolated objects and TechDraw pages.

Sections and isolated objects are rendered from shape copies in a temporary hidden-from-history document, so the
user's document, visibility and camera stay untouched.
"""

import base64
import os
import tempfile

import FreeCAD
import FreeCADGui

from freecad_ai_bridge.contracts import BridgeError, has_shape

DIRECTIONS = {"isometric": (-1, 1, -1), "front": (0, 1, 0), "back": (0, -1, 0), "top": (0, 0, -1),
              "bottom": (0, 0, 1), "left": (1, 0, 0), "right": (-1, 0, 0)}
_CAP_COLOR = (0.9, 0.45, 0.1)
_DEFAULT_COLOR = (0.7, 0.72, 0.75)
_AXES = {"x": 0, "y": 1, "z": 2}


def _global_shape(obj):
    import Part

    shape = Part.getShape(obj)
    if shape is None or shape.isNull():
        return None
    shape = shape.copy()
    parent = obj.getParentGeoFeatureGroup() if hasattr(obj, "getParentGeoFeatureGroup") else None
    if parent is not None:
        shape.Placement = parent.getGlobalPlacement().multiply(shape.Placement)
    return shape


def _is_container(obj):
    """App::Part (also assemblies) and document groups only hold other objects; a PartDesign body is a solid itself."""
    return obj.isDerivedFrom("App::Part") or obj.isDerivedFrom("App::DocumentObjectGroup")


def _visible_objects(doc):
    """Visible leaf geometry: containers are represented by their children, bodies by themselves."""
    for obj in doc.Objects:
        view = obj.ViewObject
        if view is None or not view.Visibility or _is_container(obj):
            continue
        if not (has_shape(obj) or obj.isDerivedFrom("App::Link")):
            continue
        parent = obj.getParentGeoFeatureGroup()
        while parent is not None and parent.ViewObject.Visibility and _is_container(parent):
            parent = parent.getParentGeoFeatureGroup()
        if parent is None:
            yield obj


def _color(obj):
    source = obj.getLinkedObject(True) if hasattr(obj, "getLinkedObject") else obj
    color = getattr(source.ViewObject, "ShapeColor", None)
    return tuple(color[:3]) if color else _DEFAULT_COLOR


def _parts(doc, object_names):
    """(name, global shape, color) of the objects to draw."""
    if object_names is None:
        objects = list(_visible_objects(doc))
    else:
        objects = []
        for name in dict.fromkeys(object_names):
            obj = doc.getObject(name)
            if obj is None:
                raise BridgeError("object_not_found", f"Object '{name}' does not exist", [{"document": doc.Name, "object": name}])
            objects.append(obj)
    parts, skipped = [], []
    for obj in objects:
        shape = _global_shape(obj)
        # Origin and datum planes are infinite helpers, never part of the model.
        if shape is None or (object_names is None and (not shape.Faces or shape.BoundBox.DiagonalLength > 1e9)):
            skipped.append(obj.Name)
            continue
        parts.append((obj.Name, shape, _color(obj)))
    if not parts:
        raise BridgeError("invalid_geometry", "No object with displayable BRep geometry to draw", [{"document": doc.Name}])
    return parts, skipped if object_names is not None else []


def _cut(parts, section, direction):
    """Keep one side of an axis plane and mark the cut faces. Returns [(shape, face colors)] and a report."""
    import Part

    axis = _AXES[section["axis"]]
    boxes = [shape.BoundBox for _, shape, _ in parts]
    low = [min(getattr(box, key) for box in boxes) for key in ("XMin", "YMin", "ZMin")]
    high = [max(getattr(box, key) for box in boxes) for key in ("XMax", "YMax", "ZMax")]
    offset = section.get("offset")
    if offset is None:
        offset = (low[axis] + high[axis]) / 2
    keep = section.get("keep") or ("below" if direction[axis] <= 0 else "above")
    reach = max(high[i] - low[i] for i in range(3)) * 2 + abs(offset) + max(abs(v) for v in low + high) + 1
    origin = [-reach, -reach, -reach]
    origin[axis] = offset - 2 * reach if keep == "below" else offset
    half = Part.makeBox(2 * reach, 2 * reach, 2 * reach, FreeCAD.Vector(*origin))
    result, area, faces, failed = [], 0.0, 0, []
    for name, shape, color in parts:
        try:
            piece = shape.common(half)
        except Exception:
            failed.append(name)
            continue
        if piece.isNull() or not piece.Faces:
            continue
        colors = []
        for face in piece.Faces:
            box = face.BoundBox
            span = ((box.XMin, box.XMax), (box.YMin, box.YMax), (box.ZMin, box.ZMax))[axis]
            cap = face.Surface.TypeId == "Part::GeomPlane" and all(abs(value - offset) < 1e-6 for value in span)
            colors.append(_CAP_COLOR if cap else color)
            if cap:
                area += face.Area
                faces += 1
        result.append((piece, colors))
    if not result:
        raise BridgeError("invalid_arguments", "The section plane leaves no geometry on the kept side; check offset and keep")
    report = {"axis": section["axis"], "offset": offset, "keep": keep, "cut_faces": faces, "cut_area_mm2": area}
    warnings = [f"Not sectioned (boolean failed): {', '.join(failed)}"] if failed else []
    if not direction[axis] * (1 if keep == "below" else -1) < 0:
        warnings.append("The cut face is not visible from this direction")
    return result, report, warnings


def render_copy(doc, width, height, direction, object_names=None, section=None):
    """PNG of shape copies of the given or all visible objects, optionally sectioned."""
    parts, skipped = _parts(doc, object_names)
    warnings = [f"No displayable geometry: {', '.join(skipped)}"] if skipped else []
    report = None
    if section is None:
        drawn = [(shape, [color] * len(shape.Faces)) for _, shape, color in parts]
    else:
        drawn, report, more = _cut(parts, section, direction)
        warnings += more
    previous = FreeCAD.ActiveDocument
    scratch = FreeCAD.newDocument("MCP_Render", "MCP_Render", False, True)
    path = None
    try:
        for index, (shape, colors) in enumerate(drawn):
            item = scratch.addObject("Part::Feature", f"Part{index}")
            item.Shape = shape
            provider = item.ViewObject
            provider.Visibility = True
            provider.DisplayMode = "Flat Lines" if shape.Faces else "Wireframe"
            if colors:
                provider.DiffuseColor = colors
        view = FreeCADGui.getDocument(scratch.Name).activeView()
        view.setAnimationEnabled(False)
        view.setViewDirection(tuple(float(value) for value in direction))
        FreeCADGui.updateGui()
        view.fitAll()
        FreeCADGui.updateGui()
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as image_file:
            path = image_file.name
        view.saveImage(path, width, height, "Current")
        with open(path, "rb") as image_file:
            image = base64.b64encode(image_file.read()).decode("ascii")
        quaternion = list(view.getCameraOrientation().Q)
    finally:
        if path is not None:
            os.remove(path)
        FreeCAD.closeDocument(scratch.Name)
        if previous is not None:
            FreeCAD.setActiveDocument(previous.Name)
            FreeCADGui.setActiveDocument(previous.Name)
        FreeCADGui.updateGui()
    return image, quaternion, report, warnings


def render_page(doc_name, page_name, width):
    """PNG of a TechDraw page with frame and title block, rendered from the native SVG export."""
    import TechDrawGui

    from freecad_ai_bridge import techdraw_ops

    try:
        from PySide import QtCore, QtGui, QtSvg
    except ImportError:
        from PySide import QtCore, QtGui
        from PySide6 import QtSvg

    page = techdraw_ops._typed(doc_name, page_name, "TechDraw::DrawPage")
    paper = techdraw_ops._paper(page)
    warnings = []
    try:
        techdraw_ops._validate_page(page)
    except BridgeError as error:
        warnings.append(f"Page has a problem: {error}")
    height = round(width * paper[1] / paper[0])
    if height > 2048:
        width, height = round(width * 2048 / height), 2048
    previous = FreeCAD.ActiveDocument
    try:
        with tempfile.TemporaryDirectory(prefix="freecad-page-") as directory, techdraw_ops._page_view_open(page, True):
            for _ in range(3):
                FreeCADGui.updateGui()
            svg = os.path.join(directory, "page.svg")
            TechDrawGui.exportPageAsSvg(page, svg)
            renderer = QtSvg.QSvgRenderer(svg)
            if not renderer.isValid():
                raise BridgeError("drawing_not_ready", "FreeCAD did not produce a readable drawing", [{"document": doc_name}])
            picture = QtGui.QImage(width, height, QtGui.QImage.Format_ARGB32)
            picture.fill(QtCore.Qt.white)
            painter = QtGui.QPainter(picture)
            renderer.render(painter)
            painter.end()
            png = os.path.join(directory, "page.png")
            picture.save(png)
            with open(png, "rb") as image_file:
                image = base64.b64encode(image_file.read()).decode("ascii")
    finally:
        if previous is not None:
            FreeCAD.setActiveDocument(previous.Name)
            FreeCADGui.setActiveDocument(previous.Name)
    return image, width, height, paper, warnings
