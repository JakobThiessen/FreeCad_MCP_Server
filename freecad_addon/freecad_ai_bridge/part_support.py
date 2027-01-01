"""Internal helpers of part_ops; the public operations stay there."""

import math
from types import SimpleNamespace
import re
import FreeCAD
import Part
from FreeCAD import Vector, Rotation, Placement


# A solid or surface smaller than this fraction of its bounding-box measure is a degenerate artifact.
_DEGENERATE_RELATIVE = 1e-9


_MAX_SCALE = 1e6


def _finite(label, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


def _positive(label, value):
    if _finite(label, value) <= 0:
        raise ValueError(f"{label} must be greater than 0")
    return float(value)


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


def _shape_result(obj, hint=None) -> dict:
    state = getattr(obj, "State", ())
    # A failed native recompute keeps the previous (default) shape, so the state must be checked too.
    recompute_failed = isinstance(state, (list, tuple)) and "Invalid" in state
    if recompute_failed or not hasattr(obj, "Shape") or obj.Shape.isNull() or not obj.Shape.isValid():
        reason = " (native recompute failed)" if recompute_failed else ""
        raise RuntimeError(f"Feature '{obj.Name}' produced an empty or invalid shape{reason}"
                           + (f"; {hint}" if hint else ""))
    result = {
        "name": obj.Name,
        "label": obj.Label,
        "type": obj.TypeId,
    }
    if hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull():
        result["shape_valid"] = obj.Shape.isValid()
        result["volume"] = obj.Shape.Volume
        result["num_faces"] = len(obj.Shape.Faces)
        result["num_edges"] = len(obj.Shape.Edges)
        result["num_vertices"] = len(obj.Shape.Vertexes)
        result["num_wires"] = len(obj.Shape.Wires)
        result["num_shells"] = len(obj.Shape.Shells)
        result["num_solids"] = len(obj.Shape.Solids)
        result["shape_type"] = obj.Shape.ShapeType
        result["closed"] = bool(obj.Shape.isClosed())
    return result


def _feature_from_shape(doc, name, shape, source_names=None):
    if shape is None or shape.isNull() or not shape.isValid():
        raise RuntimeError(f"Feature '{name}' produced an empty or invalid shape")
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    if source_names:
        obj.addProperty("App::PropertyStringList", "SourceNames", "Stage7")
        obj.SourceNames = list(source_names)
    doc.recompute()
    return obj


def _require_shape(obj, allowed_types=None):
    if not hasattr(obj, "Shape") or obj.Shape.isNull() or not obj.Shape.isValid():
        raise ValueError(f"Object '{obj.Name}' has no valid shape")
    if allowed_types and obj.Shape.ShapeType not in allowed_types:
        expected = ", ".join(sorted(allowed_types))
        raise ValueError(f"Object '{obj.Name}' must be one of: {expected}")
    return obj.Shape


def _shape_quality(shape):
    if shape is None or shape.isNull():
        return {"valid": False, "null": True, "shape_type": None}
    return {
        "valid": bool(shape.isValid()),
        "null": False,
        "shape_type": shape.ShapeType,
        "closed": bool(shape.isClosed()),
        "num_vertices": len(shape.Vertexes),
        "num_edges": len(shape.Edges),
        "num_wires": len(shape.Wires),
        "num_faces": len(shape.Faces),
        "num_shells": len(shape.Shells),
        "num_solids": len(shape.Solids),
        "area": float(shape.Area),
        "volume": float(shape.Volume),
    }


def _require_extent(shape, label, solid=True, hint=None):
    """Reject valid kernel results without volume (solids) or area (surfaces)."""
    diagonal = shape.BoundBox.DiagonalLength
    measure, scale, unit = ((abs(shape.Volume), diagonal ** 3, "volume") if solid
                            else (shape.Area, diagonal ** 2, "area"))
    if measure <= _DEGENERATE_RELATIVE * max(scale, 1e-12):
        raise ValueError(f"{label} is degenerate: the result has no {unit}" + (f"; {hint}" if hint else ""))


def _bounding_box(shape):
    box = shape.BoundBox
    return {"min": [box.XMin, box.YMin, box.ZMin], "max": [box.XMax, box.YMax, box.ZMax]}


_MAX_HELIX_TURNS = 1000


_MAX_HELIX_ANGLE = 80.0


_FONT_SUFFIXES = {".ttf", ".otf", ".ttc"}


_FONT_SIGNATURES = (b"\x00\x01\x00\x00", b"true", b"OTTO", b"ttcf")


_MAX_FONT_BYTES = 64 * 1024 * 1024


_MAX_TEXT = 200


_MAX_LINES = 20


_ALIGN_X = {"left": "Left", "center": "Center", "right": "Right"}


_ALIGN_Y = {"top": "Top", "middle": "Middle", "bottom": "Bottom"}


def _bundled_font():
    """The font FreeCAD ships with TechDraw (fixed relative path in the FreeCAD resource directory, no search)."""
    from pathlib import Path

    candidate = Path(FreeCAD.getResourceDir()) / "Mod" / "TechDraw" / "Resources" / "fonts" / "osifont-lgpl3fe.ttf"
    if not candidate.is_file():
        from freecad_ai_bridge.contracts import BridgeError
        raise BridgeError("unsupported_feature",
                          "The bundled FreeCAD font was not found; pass an explicit absolute font_file (.ttf, .otf, .ttc)")
    return candidate


def _explicit_font(font_file):
    from pathlib import Path

    from freecad_ai_bridge.contracts import BridgeError

    if not isinstance(font_file, str) or not font_file.strip():
        raise BridgeError("invalid_arguments", "font_file must be an absolute path string or null for the bundled font")
    path = Path(font_file)
    if not path.is_absolute() or path.suffix.lower() not in _FONT_SUFFIXES:
        raise BridgeError("invalid_arguments", "font_file must be an absolute path to a .ttf, .otf or .ttc file")
    if not path.is_file():
        raise BridgeError("invalid_arguments", "font_file does not exist or is not a regular file")
    size = path.stat().st_size
    if not 0 < size <= _MAX_FONT_BYTES:
        raise BridgeError("invalid_arguments", "font_file must be a nonempty file of at most 64 MiB")
    with path.open("rb") as handle:
        if handle.read(4) not in _FONT_SIGNATURES:
            raise BridgeError("invalid_arguments", "font_file is not a TrueType/OpenType font (signature mismatch)")
    return path.resolve()


def _text_lines(doc, lines, height, font, tracking, spacing, align_x, align_y):
    """One native ShapeString per non-blank line at the origin.

    Returns lines = [(object, y shift that puts it in the block around the anchor)] and box = [width, height] of the
    unrotated block. Horizontal alignment, and the vertical one of a single line, is the ShapeString's own
    Justification, so it stays when its String is edited.
    """
    from freecad_ai_bridge.contracts import BridgeError
    from freecad_ai_bridge.draft_ops import _active

    import Draft

    single = len(lines) == 1
    horizontal = _ALIGN_X[align_x or "left"]
    made = []
    for number, line in enumerate(lines):
        if not line.strip():
            continue
        with _active(doc):  # Draft creates the object in the active document
            obj = Draft.make_shapestring(String=line, FontFile=str(font), Size=height, Tracking=tracking)
        if obj is None or obj.Document is not doc:
            raise BridgeError("operation_failed", "Native Draft did not create a ShapeString in the requested document")
        if single and align_y:
            obj.Justification = f"{_ALIGN_Y[align_y]}-{horizontal}"
            obj.JustificationReference = "Shape Height"
        else:
            obj.Justification = f"Bottom-{horizontal}"
        doc.recompute()
        if obj.Shape.isNull() or not obj.Shape.Faces:
            doc.removeObject(obj.Name)
            raise BridgeError("operation_failed", "The font produced no outline for this text (missing glyphs?)")
        made.append((obj, -number * spacing, obj.Shape.BoundBox))
    bottom = min(base + box.YMin for _obj, base, box in made)
    top = max(base + box.YMax for _obj, base, box in made)
    for (_upper, upper_base, upper_box), (_lower, lower_base, lower_box) in zip(made, made[1:]):
        if upper_base + upper_box.YMin < lower_base + lower_box.YMax:
            raise BridgeError("invalid_arguments", "Lines of the text overlap; increase line_spacing")
    move = 0.0
    if align_y and not single:
        move = {"top": -top, "middle": -(top + bottom) / 2, "bottom": -bottom}[align_y]
    width = max(box.XMax for _obj, _base, box in made) - min(box.XMin for _obj, _base, box in made)
    return {"lines": [(obj, base + move) for obj, base, _box in made], "box": [width, top - bottom]}


def _text_profile(doc, lines, name):
    """The single ShapeString, or a Part::Compound over the line ShapeStrings."""
    if len(lines) == 1:
        return lines[0][0]
    compound = doc.addObject("Part::Compound", "TextBlock")
    compound.Links = [obj for obj, _shift in lines]
    for number, (obj, _shift) in enumerate(lines, 1):
        obj.Label = f"{name} line {number}"
        if obj.ViewObject:
            obj.ViewObject.Visibility = False
    doc.recompute()
    return compound


def _editable_target(target, depth):
    """Reject faces on which the native ShapeString chain cannot stay correct."""
    from freecad_ai_bridge.contracts import BridgeError

    owner, face = target
    surface = face.Surface
    if not isinstance(surface, (Part.Plane, Part.Cylinder)):
        raise BridgeError("unsupported_feature", "editable text needs a planar or cylindrical face; on a freeform face "
                          "use editable=false and change it with part_regenerate")
    if owner.getParentGeoFeatureGroup() is not None:
        raise BridgeError("unsupported_feature", "editable text needs a face of a top-level object: for a Body select the face "
                          "on the Body itself; parts inside a container are not supported")
    if isinstance(surface, Part.Cylinder) and depth < 0 and -depth >= surface.Radius:
        raise BridgeError("invalid_arguments", "The engraving is deeper than the radius")


def _cylinder_frame(face, along, around):
    """Anchor on the axis of the cylinder: X around it, Y along it, Z (the push direction) towards the face."""
    from freecad_ai_bridge.contracts import BridgeError

    surface = face.Surface
    u_min, u_max, v_min, v_max = face.ParameterRange
    angle, middle_v = (u_min + u_max) / 2 + math.radians(around), (v_min + v_max) / 2
    axis = Vector(surface.Axis)
    point = face.valueAt(angle, middle_v)
    middle = surface.Center + axis * (point - surface.Center).dot(axis)
    radial = point - middle
    radial.normalize()
    if face.normalAt(angle, middle_v).dot(radial) < 0:
        raise BridgeError("invalid_arguments", "Lettering goes on the outside of a cylinder, not into a bore")
    return Placement(middle + axis * along, Rotation(axis.cross(radial), axis, radial, "XYZ"))


def _editable_lettering(doc, target, subelement, lines, depth, along, around, turn, name):
    """Native features only, so a new String recomputes the part.

    Plane: ShapeStrings attached to the face -> Part::Extrusion -> Part::Fuse or Part::Cut with the part.
    Cylinder: ShapeStrings in a plane through the axis, attached to the part's placement -> Part::Extrusion radially
    outwards -> Part::Common with a thick shell of the face (SubShapeBinder -> Part::Offset, so the depth is radial and
    follows the radius) -> Part::Fuse or Part::Cut.
    """
    from freecad_ai_bridge import lettering_guard
    from freecad_ai_bridge.contracts import BridgeError
    from freecad_ai_bridge.face_forms import text_frame

    owner, face = target
    wrapped = isinstance(face.Surface, Part.Cylinder)
    frame = _cylinder_frame(face, along, around) if wrapped else text_frame(face, along, around)[0]
    frame = frame.multiply(Placement(Vector(0, 0, 0), turn))
    for obj, shift in lines:
        obj.AttachmentSupport = [(owner, "" if wrapped else subelement)]
        obj.MapMode = "ObjectXY" if wrapped else "FlatFace"
        doc.recompute()
        obj.AttachmentOffset = obj.Placement.inverse().multiply(frame.multiply(Placement(Vector(0, shift, 0), Rotation())))
        doc.recompute()
    profile = _text_profile(doc, lines, name)
    area = profile.Shape.Area
    prism = doc.addObject("Part::Extrusion", "TextPrism" if wrapped else "TextSolid")
    prism.Base = profile
    prism.DirMode = "Normal"
    # on a cylinder long enough to still reach the face after the radius has grown
    prism.LengthFwd = max(20 * face.Surface.Radius, 500.0) if wrapped else abs(float(depth))
    prism.Reversed = not wrapped and depth < 0
    prism.Solid = True
    prism.Label = f"{name} {'prism' if wrapped else 'solid'}"
    doc.recompute()
    tool, helpers = prism, [prism]
    if wrapped:
        import PartDesign  # noqa: F401  (registers PartDesign::SubShapeBinder)

        binder = doc.addObject("PartDesign::SubShapeBinder", "TextFace")
        binder.Support = [(owner, (subelement,))]
        binder.Label = f"{name} face"
        doc.recompute()
        shell = doc.addObject("Part::Offset", "TextShell")
        shell.Source = binder
        shell.Value = float(depth)
        shell.Fill = True
        shell.Label = f"{name} depth"
        doc.recompute()
        tool = doc.addObject("Part::Common", "TextSolid")
        tool.Base = prism
        tool.Tool = shell
        tool.Label = f"{name} solid"
        doc.recompute()
        helpers = [prism, binder, shell, tool]
    obj = doc.addObject("Part::Fuse" if depth > 0 else "Part::Cut", "Lettering")
    obj.Base = owner
    obj.Tool = tool
    obj.Refine = True
    obj.Label = name
    lettering_guard.mark(obj)
    doc.recompute()
    reason = lettering_guard.problem(obj)
    if reason:
        raise BridgeError("invalid_arguments", f"Lettering refused: {reason}")
    result = _shape_result(obj, "check offset, size and depth")
    for item in (owner, profile, *helpers, *(line for line, _shift in lines)):
        if item.ViewObject:
            item.ViewObject.Visibility = False
    result.update(base=owner.Name, volume_change=obj.Shape.Volume - owner.Shape.Volume, editable=True,
                  text_objects=[line.Name for line, _shift in lines],
                  warnings=["To change the text, set String (also Size or Tracking) of a text_objects entry with "
                            "set_properties: a text that leaves the face, overlaps another line or cannot be built is "
                            "refused. Changes made by hand in the FreeCAD GUI are not checked."])
    return obj, result, area


def _only_faces(shape):
    """A compound of faces, possibly nested."""
    return (not shape.isNull() and shape.ShapeType == "Compound" and bool(shape.SubShapes)
            and all(item.ShapeType == "Face" or _only_faces(item) for item in shape.SubShapes))


# OCC BRepBuilderAPI_TransitionMode values accepted by Shape.makePipeShell.
_SWEEP_TRANSITIONS = {"transformed": 0, "right_corner": 1, "round": 2}


def _tangent_continuous(path, tolerance=1e-7):
    """True when every joint between the path edges is G1 (no corner)."""
    ends = [(edge.valueAt(parameter), edge.tangentAt(parameter), index)
            for index, edge in enumerate(path.Edges) for parameter in (edge.FirstParameter, edge.LastParameter)]
    for first in range(len(ends)):
        for second in range(first + 1, len(ends)):
            point, tangent, owner = ends[first]
            other, other_tangent, other_owner = ends[second]
            if owner != other_owner and point.distanceToPoint(other) <= tolerance:
                if 1e-6 < tangent.getAngle(other_tangent) < math.pi - 1e-6:
                    return False
    return True


def _guided(doc, profile_obj, path_obj, guide_objs, solid, frenet, transition, mode, name):
    from freecad_ai_bridge import freeform_forms

    items = [profile_obj, path_obj] + list(guide_objs)
    if len({item.Name for item in items}) != len(items):
        raise ValueError("Profile, path and guides must all be different objects")
    if frenet or transition != "transformed":
        raise ValueError("A guide sets the orientation itself: leave frenet and transition at their defaults")
    path = _require_shape(path_obj, {"Wire"})
    if not _tangent_continuous(path):
        raise ValueError("A guided sweep needs a tangent-continuous path")
    shape, measured = freeform_forms.guided_sweep(_require_shape(profile_obj, {"Wire"}), path,
                                                  [_require_shape(item, {"Wire"}) for item in guide_objs], solid, mode)
    if solid and len(shape.Solids) != 1:
        raise ValueError("Sweep did not produce one solid")
    _require_extent(shape, "Sweep", solid, "the profile must not lie along the path")
    result = _feature_from_shape(doc, name, shape, [item.Name for item in items])
    for item in items:
        item.Visibility = False
    answer = _shape_result(result)
    answer.update(measured, guide_mode=mode)
    return answer


def _heal_axis_aligned_hexahedron(faces, tolerance):
    """Rebuild six near-rectangular axis-aligned faces when all gaps are bounded."""
    if len(faces) != 6:
        return None
    planes = {0: [], 1: [], 2: []}
    for face in faces:
        if type(face.Surface).__name__ != "Plane":
            return None
        normal = face.normalAt(0, 0)
        components = [abs(normal.x), abs(normal.y), abs(normal.z)]
        axis = components.index(max(components))
        if components[axis] < 1 - 1e-7 or any(components[index] > 1e-7 for index in range(3) if index != axis):
            return None
        coordinates = [vertex.Point[axis] for vertex in face.Vertexes]
        plane = sum(coordinates) / len(coordinates)
        if any(abs(coordinate - plane) > tolerance for coordinate in coordinates):
            return None
        planes[axis].append((plane, face))
    if any(len(entries) != 2 for entries in planes.values()):
        return None
    bounds = [[min(entry[0] for entry in planes[axis]), max(entry[0] for entry in planes[axis])]
              for axis in range(3)]
    if any(high - low <= tolerance for low, high in bounds):
        return None
    for axis, entries in planes.items():
        for _plane, face in entries:
            for vertex in face.Vertexes:
                for coordinate_axis in range(3):
                    if coordinate_axis == axis:
                        continue
                    coordinate = vertex.Point[coordinate_axis]
                    if min(abs(coordinate - bound) for bound in bounds[coordinate_axis]) > tolerance:
                        return None
    origin = Vector(bounds[0][0], bounds[1][0], bounds[2][0])
    return Part.makeBox(bounds[0][1] - bounds[0][0], bounds[1][1] - bounds[1][0],
                        bounds[2][1] - bounds[2][0], origin)


def _quality_changed(before, after):
    for key in ("valid", "closed", "num_vertices", "num_edges", "num_wires", "num_faces", "num_shells", "num_solids"):
        if before.get(key) != after.get(key):
            return True
    return any(abs(before[key] - after[key]) > 1e-9 * max(1.0, abs(before[key])) for key in ("area", "volume"))


# =============================================================================
# Boolean Operations
# =============================================================================


def _boolean_operands(doc_name, names, label):
    doc = _get_doc(doc_name)
    if not isinstance(names, list) or len(names) < 2:
        raise ValueError(f"{label} requires at least two objects")
    if len(set(names)) != len(names):
        raise ValueError(f"{label} operands must be distinct objects")
    objects = [_get_object(n, doc.Name) for n in names]
    for obj in objects:
        _require_shape(obj)
    return doc, objects


def _boolean_result(feature, objects, empty_message):
    """Validate a recomputed Part boolean; a result without volume or elements is not a success."""
    quality_before = {obj.Name: _shape_quality(_require_shape(obj)) for obj in objects}
    result = _shape_result(feature)
    shape = feature.Shape
    if all(obj.Shape.Solids for obj in objects):
        reference = max(abs(obj.Shape.Volume) for obj in objects)
        if not shape.Solids or abs(shape.Volume) <= 1e-9 * max(reference, 1e-12):
            raise ValueError(empty_message)
    elif not shape.Vertexes:
        raise ValueError(empty_message)
    for obj in objects:
        obj.Visibility = False
    result["quality"] = {"inputs": quality_before, "output": _shape_quality(shape)}
    return result


# =============================================================================
# Part-level Fillet & Chamfer
# =============================================================================


def _dressup_edges(doc, obj, edges, edge_filter=None):
    """Resolve edge references or an edge filter to unique 1-based indices; legacy EdgeN/int stay valid for batch steps."""
    from freecad_ai_bridge.geometry_ops import _edges_by_filter, _selection_names

    if (edges is None) == (edge_filter is None):
        raise ValueError("Provide either edges or edge_filter" + ("" if edges is None else ", not both"))
    names = (_selection_names(doc.Name, obj.Name, edges, "edge") if edge_filter is None
             else _edges_by_filter(doc.Name, obj.Name, edge_filter))
    indices = []
    for edge in names:
        if type(edge) is int and edge >= 1:
            indices.append(edge)
        elif isinstance(edge, str) and re.fullmatch(r"Edge[1-9][0-9]*", edge):
            indices.append(int(edge[4:]))
        else:
            raise ValueError(f"Invalid edge reference {edge!r}; use revision-checked selections")
    if len(set(indices)) != len(indices):
        raise ValueError("edges must not contain duplicates")
    count = len(obj.Shape.Edges)
    for index in indices:
        if index > count:
            raise ValueError(f"Edge{index} does not exist on '{obj.Name}' ({count} edges)")
    return indices


def _dressup_effect(feature, base, hint):
    result = _shape_result(feature, hint)
    if base.Shape.Solids and abs(feature.Shape.Volume - base.Shape.Volume) <= max(
            1e-9, 1e-9 * abs(base.Shape.Volume)):
        raise ValueError(f"'{feature.Name}' had no effect on the solid; {hint}")
    return result


# =============================================================================
# Transform Operations
# =============================================================================


def _placement_state(obj):
    placement = obj.Placement
    return {"position": [placement.Base.x, placement.Base.y, placement.Base.z],
            "quaternion": [float(value) for value in placement.Rotation.Q]}


def _side_curve(first, second, order):
    """A smooth curve from the end of one edge to the end of another, continuing the faces they border.

    first and second are (point, direction out of the face, face). For G2 the curve also takes over the curvature the
    face has in that direction; else the filling cannot be curvature continuous at the corners.
    """
    (start, out_start, face_start), (end, out_end, face_end) = first, second
    span = start.distanceToPoint(end)
    if span < 1e-6:
        return None
    curve = Part.BezierCurve()
    if order == 1:
        curve.setPoles([start, start + out_start * (span / 3), end + out_end * (span / 3), end])
        return curve.toShape()
    handle = span / 5

    def third(point, out, face):
        normal = face.normalAt(*face.Surface.parameter(point))
        step = span * 0.001
        near = face.Surface.value(*face.Surface.parameter(point - out * step))
        bend = 2 * (near - point).dot(normal) / step ** 2       # normal curvature of the face along out
        return point + out * (2 * handle) + normal * (1.25 * bend * handle ** 2)

    curve.setPoles([start, start + out_start * handle, third(start, out_start, face_start),
                    third(end, out_end, face_end), end + out_end * handle, end])
    return curve.toShape()


_BLEND_SAMPLES = (64, 128, 256, 512)   # sections across; more until the edges are met closely enough to be sewn


def _leaving_sign(face, edge, length):
    """+1 or -1 so that sign * (edge tangent x face normal) points out of the face, the same way along the whole edge."""
    for fraction in (0.5, 0.25, 0.75, 0.1):
        parameter = edge.getParameterByLength(edge.Length * fraction)
        point = edge.valueAt(parameter)
        direction = edge.tangentAt(parameter).cross(face.normalAt(*face.Surface.parameter(point)))
        direction.normalize()
        step = length * 0.001
        inward = face.distToShape(Part.Vertex(point - direction * step))[0]
        outward = face.distToShape(Part.Vertex(point + direction * step))[0]
        if abs(inward - outward) > step * 0.1:
            return 1.0 if outward > inward else -1.0
    raise ValueError("Cannot tell which side of the edge the face is on")


def _cross_sample(face, edge, sign, fraction):
    """(point, direction out of the face) at a fraction of the edge length."""
    parameter = edge.getParameterByLength(edge.Length * fraction)
    point = edge.valueAt(parameter)
    direction = edge.tangentAt(parameter).cross(face.normalAt(*face.Surface.parameter(point))) * sign
    direction.normalize()
    return point, direction


def _pairing(edges, closed):
    """The running direction and start of the second edge that give the shortest connections to the first."""
    count = _BLEND_SAMPLES[0]
    points = [[edge.valueAt(edge.getParameterByLength(edge.Length * index / count)) for index in range(count + (not closed))]
              for edge in edges]
    if not closed:
        straight = points[0][0].distanceToPoint(points[1][0]) + points[0][-1].distanceToPoint(points[1][-1])
        crossed = points[0][0].distanceToPoint(points[1][-1]) + points[0][-1].distanceToPoint(points[1][0])
        return (1, 0) if straight <= crossed else (-1, 0)
    return min(((turn, shift) for turn in (1, -1) for shift in range(count)),
               key=lambda pair: sum(points[0][index].distanceToPoint(points[1][(pair[1] + pair[0] * index) % count]) ** 2
                                    for index in range(count)))


def _cross_surface(rows, closed):
    """The B-spline surface whose sections across are the given Bezier curves (rows of poles, one row per sample)."""
    count = len(rows) - 1
    parameters = [index / count for index in range(count + 1)]
    columns = []
    for column in range(len(rows[0])):
        curve = Part.BSplineCurve()
        points = [row[column] for row in rows]
        if closed:
            curve.interpolate(Points=points[:count], Parameters=parameters, PeriodicFlag=True)   # the last repeats
        else:
            curve.interpolate(Points=points, Parameters=parameters)
        columns.append(curve)
    degree = len(rows[0]) - 1
    surface = Part.BSplineSurface()
    surface.buildFromPolesMultsKnots(
        [[column.getPole(index) for column in columns] for index in range(1, columns[0].NbPoles + 1)],
        columns[0].getMultiplicities(), [degree + 1, degree + 1], columns[0].getKnots(), [0.0, 1.0],
        closed, False, columns[0].Degree, degree)
    return surface


def _normal_curvature(surface, u, v, direction):
    """Curvature of a surface in the given tangent direction, signed along its own normal."""
    du, dv = surface.getDN(u, v, 1, 0), surface.getDN(u, v, 0, 1)
    normal = du.cross(dv)
    normal.normalize()
    e, f, g = du.dot(du), du.dot(dv), dv.dot(dv)
    a, b = direction.dot(du), direction.dot(dv)
    x, y = (a * g - b * f) / (e * g - f * f), (b * e - a * f) / (e * g - f * f)
    second = (surface.getDN(u, v, 2, 0).dot(normal) * x * x + 2 * surface.getDN(u, v, 1, 1).dot(normal) * x * y
              + surface.getDN(u, v, 0, 2).dot(normal) * y * y)
    return second / (e * x * x + 2 * f * x * y + g * y * y), normal


def _blend_errors(surface, faces, edges, order):
    """Largest gap, angle and curvature difference between the patch and both faces, between the sample points."""
    gap = angle = curvature = 0.0
    for index in range(_BLEND_SAMPLES[0]):
        u = (index + 0.5) / _BLEND_SAMPLES[0]
        for side, (face, edge) in enumerate(zip(faces, edges)):
            point = surface.value(u, float(side))
            gap = max(gap, Part.Vertex(point).distToShape(edge)[0])
            normal = face.normalAt(*face.Surface.parameter(point))
            own = surface.getDN(u, float(side), 1, 0).cross(surface.getDN(u, float(side), 0, 1))
            own.normalize()
            angle = max(angle, math.acos(min(1.0, abs(own.dot(normal)))))
            if order == 2:
                across = surface.getDN(u, float(side), 0, 1)
                across = across - normal * across.dot(normal)
                across.normalize()
                mine, own = _normal_curvature(surface, u, float(side), across)
                parameters = face.Surface.parameter(point)
                theirs, facing = _normal_curvature(face.Surface, *parameters, across) \
                    if hasattr(face.Surface, "getDN") else (0.0, normal)
                curvature = max(curvature, abs(mine - theirs * (1 if own.dot(facing) > 0 else -1)))
    return gap, angle, curvature


def _blend_patch(doc, sources, order, name):
    """Transition surface between one edge of each of two faces, tangent or curvature continuous to both.

    Built from cross curves: at 64 places along the edges a curve leaves one face and enters the other. Open edges and
    closed ones (a round boss on a plate) work the same way.
    """
    links = _surface_links(doc, [{key: value for key, value in source.items() if key != "faces"} for source in sources],
                           "edge", 2, 2, "blend")
    if [len(edges) for _obj, edges in links] != [1, 1]:
        raise ValueError("blend needs two sources with one edge each")
    support = _tangent_faces(links, [source.get("faces") for source in sources])
    edges = [obj.Shape.Edges[int(names[0][4:]) - 1] for obj, names in links]
    faces = [obj.Shape.Faces[int(face[4:]) - 1] for (obj, _names), face in zip(links, support)]
    closed = [edge.isClosed() for edge in edges]
    if closed[0] != closed[1]:
        raise ValueError("A closed edge can only be blended with another closed edge")
    closed = closed[0]
    turn, shift = _pairing(edges, closed)
    span = edges[0].valueAt(edges[0].FirstParameter).distanceToPoint(edges[1].valueAt(edges[1].FirstParameter))
    signs = [_leaving_sign(face, edge, max(edge.Length, span)) for face, edge in zip(faces, edges)]
    for count in _BLEND_SAMPLES:
        rows = []
        for index in range(count + 1):
            fraction = index / count
            if closed:
                start_at = shift / _BLEND_SAMPLES[0]
                other = (start_at + turn * fraction) % 1.0
                fraction = fraction % 1.0
            else:
                other = fraction if turn == 1 else 1 - fraction
            (start, out_start), (end, out_end) = (_cross_sample(face, edge, sign, value) for face, edge, sign, value
                                                  in zip(faces, edges, signs, (fraction, other)))
            curve = _side_curve((start, out_start, faces[0]), (end, out_end, faces[1]), order)
            if curve is None:
                raise ValueError("The two edges touch; use filling for a corner")
            rows.append(curve.Curve.getPoles())
        surface = _cross_surface(rows, closed)
        miss = max(Part.Vertex(surface.value((index + 0.5) / count, float(side))).distToShape(edge)[0]
                   for index in range(count) for side, edge in enumerate(edges))
        if miss < 2e-6:
            break
    patch = surface.toShape()
    gap, angle, curvature = _blend_errors(surface, faces, edges, order)
    previous = None
    for index in range(_BLEND_SAMPLES[0] + 1):   # a fold turns the surface normal over, along or across
        normals = [surface.normal(index / _BLEND_SAMPLES[0], step / 16) for step in range(17)]
        if (any(one.dot(other) < 0 for one, other in zip(normals, normals[1:]))
                or previous and any(one.dot(other) < 0 for one, other in zip(previous, normals))):
            raise ValueError("No transition surface fits between these edges: it would fold over itself; check which "
                             "faces the edges belong to")
        previous = normals
    measured = SimpleNamespace(G0Error=lambda: gap, G1Error=lambda: angle, G2Error=lambda: curvature)
    return links, patch, measured


def _patch_fits(patch, filling, order):
    return not (patch.isNull() or not patch.isValid() or filling.G0Error() > 0.01 or filling.G1Error() > 0.02
                or (order == 2 and filling.G2Error() > 0.1))


def _checked_patch(doc, patch, filling, order, links, name, kind):
    gap, angle = filling.G0Error(), filling.G1Error()
    curvature = filling.G2Error() if order == 2 else 0.0
    if not _patch_fits(patch, filling, order):
        raise ValueError(f"No G{order} surface fits these edges (gap {gap:.3g} mm, angle {angle:.3g} rad, "
                         f"curvature {curvature:.3g})")
    feature = doc.addObject("Part::Feature", name)
    feature.Shape = patch
    if kind == "filling":
        for obj, _edges in links:
            obj.Visibility = False
    doc.recompute()
    result = _shape_result(feature)
    result.update(area=feature.Shape.Area, kind=kind, continuity=f"G{order}", tangent_error_rad=angle, gap_mm=gap)
    if order == 2:
        result["curvature_error"] = curvature
    return result


def _untrim(doc, sources, name):
    """The underlying surface of a face in its full parameter rectangle: holes and cut outlines are gone."""
    links = _surface_links(doc, sources, "face", 1, 1, "untrim")
    if len(links[0][1]) != 1:
        raise ValueError("untrim needs exactly one face")
    source = links[0][0]
    face = source.Shape.Faces[int(links[0][1][0][4:]) - 1]
    patch = face.Surface.toShape(*face.ParameterRange)
    feature = doc.addObject("Part::Feature", name)
    feature.Shape = patch
    source.Visibility = False
    doc.recompute()
    result = _shape_result(feature)
    result.update(area=feature.Shape.Area, kind="untrim", area_before=face.Area)
    return result


def _tangent_patch(doc, sources, name, order=1):
    """A patch that continues the neighbouring faces smoothly (OCC filling; the native feature cannot). Fixed copy."""
    if not isinstance(sources, list):
        raise ValueError("filling needs 1..16 sources")
    sources = [dict(source) if isinstance(source, dict) else source for source in sources]
    neighbours = [source.pop("faces", None) if isinstance(source, dict) else None for source in sources]
    links = _surface_links(doc, sources, "edge", 1, 16, "filling")
    support = iter(_tangent_faces(links, neighbours))
    try:
        filling = Part.BRepOffsetAPI.MakeFilling()
        if order == 2:
            filling.setResolParam(NbPtsOnCur=30, NbIter=4)
            filling.setApproxParam(MaxDegree=10, MaxSegments=20)
        for obj, edges in links:
            for edge_name in edges:
                face = obj.Shape.Faces[int(next(support)[4:]) - 1]
                filling.add(obj.Shape.Edges[int(edge_name[4:]) - 1], face, order)
        filling.build()
        patch = filling.shape()
    except Exception as error:
        raise ValueError(f"No tangent patch fits these edges ({error})") from error
    result = _checked_patch(doc, patch, filling, order, links, name, "filling")
    from freecad_ai_bridge import recipes

    support = iter(_tangent_faces(links, neighbours))
    marks = [recipes.blend_mark(obj, edge_name, next(support)) for obj, edges in links for edge_name in edges]
    recipes.record(doc.getObject(result["name"]), "tangent_filling", {"continuity": f"G{order}"}, extra={"edges": marks})
    return result


def _tangent_faces(links, neighbours):
    """For every boundary edge the face the patch continues smoothly: given explicitly or the only one at that edge."""
    support = []
    for (obj, edges), given in zip(links, neighbours):
        shape = obj.Shape
        if given is not None and len(given) != len(edges):
            raise ValueError(f"faces of '{obj.Name}' must name one face per edge")
        for index, edge_name in enumerate(edges):
            edge = shape.Edges[int(edge_name[4:]) - 1]
            touching = [f"Face{number + 1}" for number, face in enumerate(shape.Faces)
                        if any(edge.isSame(other) for other in face.Edges)]
            chosen = given[index] if given is not None else (touching[0] if len(touching) == 1 else None)
            if chosen not in touching:
                raise ValueError(f"tangent: name the face next to {edge_name} of '{obj.Name}' in faces (one of {touching})")
            support.append(chosen)
    return support


def _cutting_shape(cutter, shape, direction):
    """What the surface is split with: the tool itself, or its curves swept both ways along direction (projection)."""
    if direction is None:
        return Part.makeCompound(cutter.Faces) if cutter.Faces else cutter
    vector = Vector(*(_finite("direction", value) for value in direction))
    if vector.Length < 1e-9:
        raise ValueError("direction must not be zero")
    vector.normalize()
    if cutter.Faces or not cutter.Edges:
        raise ValueError("With direction the second source gives curves to project: a sketch, a wire or edges")
    box = shape.BoundBox
    box.add(cutter.BoundBox)
    reach = 2 * box.DiagonalLength + 1
    walls = []
    for group in Part.sortEdges(cutter.Edges):
        wire = Part.Wire(group).copy()
        wire.translate(vector * -reach)
        walls.append(wire.extrude(vector * (2 * reach)))
    return Part.makeCompound(walls)


def _trim_pieces(shape, cutting, point, what):
    """The faces of shape that stay: the one next to point and everything reached from it without crossing the cut."""
    from BOPTools import SplitAPI

    if len(shape.Faces) > 1:
        shape = Part.makeCompound(shape.Faces).copy()
        shape.sewShape()
    pieces = SplitAPI.slice(shape, [cutting], "Split").Faces
    if not pieces:
        raise ValueError(f"The cutting shape does not divide the {what}")

    def open_edge(edge):
        if edge.Degenerated:
            return False
        middle = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
        return Part.Vertex(middle).distToShape(cutting)[0] > 1e-5

    edges = [[edge for edge in face.Edges if open_edge(edge)] for face in pieces]
    near = Part.Vertex(point)
    kept = {min(range(len(pieces)), key=lambda index: pieces[index].distToShape(near)[0])}
    waiting = list(kept)
    while waiting:
        current = waiting.pop()
        for index in range(len(pieces)):
            if index not in kept and any(one.isSame(other) for one in edges[current] for other in edges[index]):
                kept.add(index)
                waiting.append(index)
    if len(kept) == len(pieces):
        raise ValueError(f"The cutting shape does not divide the {what}")
    return [pieces[index] for index in sorted(kept)], len(pieces)


def _trim_surface(doc, sources, keep, name, direction=None, keep_tool=None):
    """Cut a surface and keep the part connected to the point keep; with keep_tool trim both and sew them (fixed copy)."""
    if not isinstance(sources, list) or len(sources) != 2 or any(set(source) != {"obj_name"} for source in sources):
        raise ValueError("trim needs exactly two sources: {obj_name} of the surface, then {obj_name} of the cutting shape")
    for label, value in (("keep", keep), ("keep_tool", keep_tool)):
        if (value is not None or label == "keep") and (not isinstance(value, list) or len(value) != 3):
            raise ValueError(f"{label} must be [x, y, z]")
    if direction is not None and keep_tool is not None:
        raise ValueError("keep_tool trims two surfaces against each other; it cannot be combined with direction")
    point = Vector(*(_finite("keep", value) for value in keep))
    surface, tool = (_get_object(source["obj_name"], doc.Name) for source in sources)
    shape, cutter = _require_shape(surface), _require_shape(tool)
    if shape.Solids or not shape.Faces:
        raise ValueError("trim works on a face or shell; use part_split or a boolean cut for solids")
    faces, count = _trim_pieces(shape, _cutting_shape(cutter, shape, direction), point, "surface")
    result_shape = Part.makeShell(faces) if len(faces) > 1 else faces[0]
    if keep_tool is not None:
        if cutter.Solids or not cutter.Faces:
            raise ValueError("keep_tool needs a face or shell as the second source")
        other, _count = _trim_pieces(cutter, _cutting_shape(shape, cutter, None),
                                     Vector(*(_finite("keep_tool", value) for value in keep_tool)), "second surface")
        joined = Part.makeCompound(faces + other)
        joined.sewShape()
        if len(joined.Shells) != 1 or len(joined.Shells[0].Faces) != len(faces) + len(other):
            raise ValueError("The two kept parts do not meet along the cut; check the points keep and keep_tool")
        result_shape = joined.Shells[0]
        faces = result_shape.Faces
    feature = doc.addObject("Part::Feature", name)
    feature.Shape = result_shape
    surface.Visibility = False
    tool.Visibility = False
    doc.recompute()
    from freecad_ai_bridge import recipes

    arguments = {"sources": sources, "keep": keep}
    arguments.update({key: value for key, value in (("direction", direction), ("keep_tool", keep_tool)) if value is not None})
    recipes.record(feature, "trim", arguments)
    result = _shape_result(feature)
    result.update(area=feature.Shape.Area, kind="trim", pieces=count, faces=len(faces))
    return result


def _points_surface(doc, points, thickness, name):
    """A smooth B-spline surface through a grid of points, optionally thickened to a solid; editable with regenerate."""
    from freecad_ai_bridge import surface_tools

    if thickness is not None:
        thickness = _finite("thickness", thickness)
    shape, surface, miss = surface_tools.grid_surface(points)
    result = _freeform_feature(doc, name, shape, thickness, "points", {"points": points, "thickness": thickness}, surface)
    result["max_point_distance_mm"] = miss
    return result


def _fit_surface(doc, sources, tolerance, direction, thickness, name):
    """A surface fitted to scanned points, with its measured deviation; editable with regenerate."""
    from freecad_ai_bridge import surface_tools

    shape, surface, report, objects = surface_tools.fit_surface(doc, sources, tolerance, direction)
    arguments = {"sources": sources, "tolerance": tolerance, "direction": direction, "thickness": thickness}
    result = _freeform_feature(doc, name, shape, thickness, "fit", arguments, surface)
    result.update(report)
    for obj in objects:
        obj.Visibility = False
    return result


def _freeform_feature(doc, name, shape, thickness, kind, arguments, surface):
    from freecad_ai_bridge import recipes, surface_tools

    if thickness is not None:
        shape = surface_tools.thicken(shape, thickness)
    feature = doc.addObject("Part::Feature", name)
    feature.Shape = shape
    recipes.record(feature, kind, arguments, extra={"control": surface_tools.surface_control(surface)})
    doc.recompute()
    result = _shape_result(feature)
    result.update(kind=kind, area=feature.Shape.Area)
    if thickness is not None:
        result["volume"] = feature.Shape.Volume
    return result


def _surface_links(doc, sources, element, minimum, maximum, label):
    """Resolve [{obj_name, edges|face}] to [(object, (subelement, ...))] with index checks; at most maximum entries."""
    if not isinstance(sources, list) or not minimum <= len(sources) <= maximum:
        raise ValueError(f"{label} needs {minimum}..{maximum} sources")
    from freecad_ai_bridge.geometry_ops import _selection_names

    key = "edges" if element == "edge" else "faces"
    links, seen = [], set()
    for source in sources:
        if not isinstance(source, dict) or set(source) != {"obj_name", key}:
            raise ValueError(f"Each source needs exactly obj_name and {key}")
        obj = _get_object(source["obj_name"], doc.Name)
        shape = _require_shape(obj)
        names = [str(item) for item in _selection_names(doc.Name, obj.Name, source[key], element)]
        count = len(shape.Edges if element == "edge" else shape.Faces)
        for item in names:
            digits = "".join(filter(str.isdigit, item))
            prefix = "Edge" if element == "edge" else "Face"
            if not item.startswith(prefix) or not digits or not 1 <= int(digits) <= count:
                raise ValueError(f"{element.capitalize()} '{item}' of '{obj.Name}' does not exist")
            if (obj.Name, item) in seen:
                raise ValueError(f"{item} of '{obj.Name}' is listed twice")
            seen.add((obj.Name, item))
        links.append((obj, tuple(names)))
    return links
