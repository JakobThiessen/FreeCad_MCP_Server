"""Images the 3D view cannot give directly: capped sections, isolated objects and TechDraw pages.

Sections and isolated objects are rendered from shape copies in a temporary hidden-from-history document, so the
user's document, visibility and camera stay untouched.
"""

import base64
import math
import os
import tempfile

import FreeCAD
import FreeCADGui

from freecad_ai_bridge.contracts import BridgeError, has_shape

DIRECTIONS = {"isometric": (-1, 1, -1), "front": (0, 1, 0), "back": (0, -1, 0), "top": (0, 0, -1),
              "bottom": (0, 0, 1), "left": (1, 0, 0), "right": (-1, 0, 0)}
_CAP_COLOR = (0.9, 0.45, 0.1)
_DEFAULT_COLOR = (0.7, 0.72, 0.75)
_FEED_COLOR, _RAPID_COLOR = (0.0, 0.6, 0.15), (0.9, 0.1, 0.1)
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
    view = obj.ViewObject
    if view is not None and "OverrideMaterial" in view.PropertiesList and view.OverrideMaterial:  # a link with its own colour
        material = view.ShapeAppearance[0] if "ShapeAppearance" in view.PropertiesList else view.ShapeMaterial
        return tuple(material.DiffuseColor[:3])
    source = obj.getLinkedObject(True) if hasattr(obj, "getLinkedObject") else obj
    color = getattr(source.ViewObject, "ShapeColor", None)
    return tuple(color[:3]) if color else _DEFAULT_COLOR


def _toolpath_points(commands):
    """Moves of a CAM path as ({rapid: [polyline, ...]}); arcs are drawn as short chords."""
    moves = {False: [], True: []}
    position = {"X": None, "Y": None, "Z": None}
    for command in commands:
        name, words = command.Name, command.Parameters
        if name not in ("G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03", "G73", "G81", "G82", "G83", "G84", "G85"):
            continue
        start = dict(position)
        cycle = name in ("G73", "G81", "G82", "G83", "G84", "G85")
        end = {key: words.get(key, start[key]) for key in "XYZ"}
        position.update(end)
        if None in start.values() or None in end.values():
            continue
        a, b = [start[key] for key in "XYZ"], [end[key] for key in "XYZ"]
        if cycle:  # rapid above the hole, then down to the depth and back
            retract = words.get("R", start["Z"])
            above = [b[0], b[1], max(a[2], retract)]
            moves[True].append([a, above])
            moves[False].append([above, b])
            position["Z"] = above[2]
            continue
        points = [a, b]
        if name in ("G2", "G02", "G3", "G03"):
            centre = (a[0] + words.get("I", 0.0), a[1] + words.get("J", 0.0))
            first, last = (math.atan2(p[1] - centre[1], p[0] - centre[0]) for p in (a, b))
            turn = (last - first) % math.tau if name in ("G3", "G03") else -((first - last) % math.tau)
            turn = turn or (math.tau if name in ("G3", "G03") else -math.tau)
            radius = math.hypot(a[0] - centre[0], a[1] - centre[1])
            steps = max(2, int(abs(turn) / (math.pi / 36)) + 1)
            points = [[centre[0] + radius * math.cos(first + turn * i / steps), centre[1] + radius * math.sin(first + turn * i / steps),
                       a[2] + (b[2] - a[2]) * i / steps] for i in range(steps + 1)]
        moves[name in ("G0", "G00")].append(points)
    return moves


def _toolpaths(obj):
    """Line shapes of a CAM operation, dressup or job. Built from the path data, because FreeCAD's view does not redraw new paths."""
    import Part

    operations = list(obj.Operations.Group) if hasattr(obj, "Operations") else [obj]
    commands = [c for op in operations if hasattr(op, "Path") and getattr(op, "Active", True) for c in op.Path.Commands]
    parts = []
    for rapid, polylines in _toolpath_points(commands).items():
        edges = [Part.makeLine(FreeCAD.Vector(*a), FreeCAD.Vector(*b))
                 for points in polylines for a, b in zip(points, points[1:]) if math.dist(a, b) > 1e-6]
        if edges:
            parts.append((obj.Name, Part.makeCompound(edges), _RAPID_COLOR if rapid else _FEED_COLOR))
    return parts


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
        if object_names is not None and (hasattr(obj, "Operations") or obj.TypeId.startswith("Path::")):
            lines = _toolpaths(obj)
            parts.extend(lines)
            if not lines:
                skipped.append(obj.Name)
            continue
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


def look_rotation(direction):
    """Camera orientation for a viewing direction without roll: global +Z is up (top and bottom views: +Y and -Y)."""
    forward = FreeCAD.Vector(*[float(value) for value in direction]).normalize()
    up = FreeCAD.Vector(0, 0, 1) if abs(forward.z) < 0.999 else FreeCAD.Vector(0, 1 if forward.z < 0 else -1, 0)
    back = forward * -1
    up = (up - back * up.dot(back)).normalize()
    return FreeCAD.Rotation(up.cross(back), up, back, "ZXY")


def _face_colors(obj):
    """Per-face colours of the view if the object has them, else one colour for every face."""
    shape = getattr(obj, "Shape", None)
    view = obj.ViewObject
    if view is not None and "OverrideMaterial" in view.PropertiesList and view.OverrideMaterial:
        return None
    colors = getattr(view, "DiffuseColor", None) if view else None
    if shape is not None and colors and len(colors) == len(shape.Faces) and len(colors) > 1:
        return [tuple(color[:3]) for color in colors]
    return None


def render_grid(images, width, height):
    """Two columns of equally sized PNGs (base64) as one PNG (base64)."""
    try:
        from PySide import QtCore, QtGui
    except ImportError:
        from PySide2 import QtCore, QtGui

    columns, rows = 2, (len(images) + 1) // 2
    picture = QtGui.QImage(width, height, QtGui.QImage.Format_ARGB32)
    picture.fill(QtCore.Qt.white)
    painter = QtGui.QPainter(picture)
    for index, data in enumerate(images):
        tile = QtGui.QImage.fromData(base64.b64decode(data), "PNG")
        x, y = (index % columns) * (width // columns), (index // columns) * (height // rows)
        painter.drawImage(x, y, tile)
    painter.end()
    buffer = QtCore.QBuffer()
    buffer.open(QtCore.QIODevice.WriteOnly)
    picture.save(buffer, "PNG")
    return base64.b64encode(bytes(buffer.data())).decode("ascii")


def render_copy(doc, width, height, direction, object_names=None, section=None, perspective=False, edges=True, shading=None):
    """PNG of shape copies of the given or all visible objects, optionally sectioned."""
    parts, skipped = _parts(doc, object_names)
    warnings = [f"No displayable geometry: {', '.join(skipped)}"] if skipped else []
    report = None
    if section is None:
        drawn = []
        for name, shape, color in parts:
            obj = doc.getObject(name)
            colors = _face_colors(obj) if obj is not None else None
            if colors is None or len(colors) != len(shape.Faces):
                colors = [color] * max(1, len(shape.Faces))
            drawn.append((shape, colors))
    else:
        drawn, report, more = _cut(parts, section, direction)
        warnings += more
    previous = FreeCAD.ActiveDocument
    scratch = FreeCAD.newDocument("MCP_Render", "MCP_Render", False, True)
    path = None
    try:
        if shading is not None:
            from freecad_ai_bridge.surface_tools import shade

            report = shade(scratch, [shape for shape, _colors in drawn], shading, look_rotation(direction), edges)
            drawn = []
        for index, (shape, colors) in enumerate(drawn):
            item = scratch.addObject("Part::Feature", f"Part{index}")
            item.Shape = shape
            provider = item.ViewObject
            provider.Visibility = True
            provider.DisplayMode = ("Flat Lines" if edges else "Shaded") if shape.Faces else "Wireframe"
            if colors and shape.Faces:
                provider.DiffuseColor = colors
            elif colors:
                provider.LineColor, provider.LineWidth, provider.PointSize = colors[0], 2, 1
        view = FreeCADGui.getDocument(scratch.Name).activeView()
        view.setAnimationEnabled(False)
        if perspective:
            view.setCameraType("Perspective")
        view.setCameraOrientation(look_rotation(direction).Q)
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
