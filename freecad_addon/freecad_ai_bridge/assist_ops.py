"""Intent operations: one call builds a whole design step from the existing PartDesign and sketch-profile functions."""

import math

import FreeCAD
import Part

from freecad_ai_bridge import face_forms
from freecad_ai_bridge import partdesign_ops
from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _expression as _checked_expression, set_expression
from freecad_ai_bridge.sketch_profiles import add_profile

# Common metric values in mm: clearance hole (ISO 273 medium), counterbore diameter and depth for socket head cap screws
# (DIN 974-1), countersink diameter for 90 degree countersunk screws, tap core diameter.
SCREWS = {
    "M3": {"diameter": 3.0, "clearance": 3.4, "counterbore": 6.5, "counterbore_depth": 3.4, "countersink": 6.3, "core": 2.5},
    "M4": {"diameter": 4.0, "clearance": 4.5, "counterbore": 8.0, "counterbore_depth": 4.4, "countersink": 9.4, "core": 3.3},
    "M5": {"diameter": 5.0, "clearance": 5.5, "counterbore": 10.0, "counterbore_depth": 5.4, "countersink": 10.4, "core": 4.2},
    "M6": {"diameter": 6.0, "clearance": 6.6, "counterbore": 11.0, "counterbore_depth": 6.4, "countersink": 12.6, "core": 5.0},
    "M8": {"diameter": 8.0, "clearance": 9.0, "counterbore": 15.0, "counterbore_depth": 8.6, "countersink": 17.3, "core": 6.8},
    "M10": {"diameter": 10.0, "clearance": 11.0, "counterbore": 18.0, "counterbore_depth": 10.6, "countersink": 20.0, "core": 8.5},
    "M12": {"diameter": 12.0, "clearance": 13.5, "counterbore": 20.0, "counterbore_depth": 12.6, "countersink": 24.0, "core": 10.2},
}
HEADS = ("socket_head", "countersunk", "none")


def _invalid(message):
    raise BridgeError("invalid_arguments", message)


def _number(value, label, minimum=0.0, inclusive=False):
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            or value < minimum or (value == minimum and not inclusive)):
        _invalid(f"{label} must be a number {'>=' if inclusive else '>'} {minimum:g}")
    return float(value)


def _document(doc_name):
    try:
        return FreeCAD.getDocument(doc_name)
    except Exception as error:
        raise BridgeError("document_not_found", f"Document '{doc_name}' not found") from error


def _screw(screw, head):
    if screw not in SCREWS:
        _invalid(f"screw must be one of {', '.join(SCREWS)}")
    if head not in HEADS:
        _invalid(f"head must be one of {', '.join(HEADS)}")
    return SCREWS[screw]


def _head_cut(data, head):
    if head == "socket_head":
        return {"cut_type": "counterbore", "cut_diameter": data["counterbore"], "cut_depth": data["counterbore_depth"]}
    if head == "countersunk":
        return {"cut_type": "countersink", "cut_diameter": data["countersink"], "countersink_angle": 90}
    return {"cut_type": "simple"}


def _expression(params, text):
    """Expression text with every {Variable} replaced by a reference into the VarSet."""
    return text.format(**{name: f"{params.Name}.{name}" for name in params.PropertiesList})


class _Case:
    """Builds bodies whose sketches and feature lengths are bound to one VarSet."""

    def __init__(self, document, params):
        self.document, self.params = document, params

    def body(self, name):
        return self.document.addObject("PartDesign::Body", name)

    def sketch(self, body, name, z):
        sketch = body.newObject("Sketcher::SketchObject", name)
        plane = next(item for item in body.Origin.OriginFeatures if item.Role == "XY_Plane")
        sketch.AttachmentSupport = [(plane, "")]
        sketch.MapMode = "FlatFace"
        sketch.setExpression(".AttachmentOffset.Base.z", _expression(self.params, z))
        self.document.recompute()
        return sketch

    def profile(self, sketch, name, **profile):
        for key, value in profile.items():
            if key == "position":
                profile[key] = [{"expression": _expression(self.params, item)} if isinstance(item, str) else item
                                for item in value]
            elif isinstance(value, str) and key not in ("kind", "anchor"):
                profile[key] = {"expression": _expression(self.params, value)}
        add_profile(sketch, name, profile, False)

    def feature(self, body, kind, name, sketch, length, reversed=False):
        feature = body.newObject(f"PartDesign::{kind}", name)
        feature.Profile = sketch
        feature.Reversed = reversed
        feature.setExpression("Length", _expression(self.params, length))
        sketch.Visibility = False
        self.document.recompute()
        if "Invalid" in feature.State or feature.Shape.isNull() or len(feature.Shape.Solids) != 1:
            raise BridgeError("recompute_failed", f"{name} failed: {feature.getStatusString()}; check the dimensions")
        return feature


def create_enclosure(doc_name: str, length: float, width: float, height: float, wall: float = 2.0,
                     corner_radius: float = 4.0, lip_height: float = 3.0, clearance: float = 0.2,
                     screw: str = None, name: str = "Case") -> dict:
    """Box with a fitting lid as two parametric PartDesign bodies, bottom at Z=0, centred on the Z axis.

    The lid plate and the floor are as thick as the walls. With a screw size the case gets four corner bosses with core
    holes and the lid gets pillars with counterbored clearance holes.
    """
    document = _document(doc_name)
    length, width, height = (_number(value, label) for value, label in
                             ((length, "length"), (width, "width"), (height, "height")))
    wall = _number(wall, "wall", 0.4, True)
    radius = _number(corner_radius, "corner_radius", 0, True)
    lip = _number(lip_height, "lip_height")
    gap = _number(clearance, "clearance", 0, True)
    data = _screw(screw, "socket_head") if screw is not None else None
    if not isinstance(name, str) or not name.isidentifier() or len(name) > 64:
        _invalid("name must be an identifier with at most 64 characters")
    boss = data["counterbore"] + 3.5 if data else 0.0
    if radius * 2 >= min(length, width):
        _invalid("corner_radius must be smaller than half of the shorter side")
    if min(length, width) <= 2 * (2 * wall + gap) + 1:
        _invalid("length and width are too small for the walls and the lid lip")
    if height <= 2 * wall + lip + (3 if data else 0.5):
        _invalid("height is too small for floor, lid and lip (screw bosses need at least 3 mm below the lip)")
    if data and min(length, width) < 2 * (wall + boss) + 1:
        _invalid(f"length and width must be at least {2 * (wall + boss) + 1:g} mm for {screw} screw bosses")
    if data and wall + lip < data["counterbore_depth"] + 1:
        _invalid(f"lip_height must be at least {data['counterbore_depth'] + 1 - wall:g} mm for {screw} screw heads")
    params_name = f"{name}Params"
    for taken in (params_name, f"{name}Base", f"{name}Lid"):
        if document.getObject(taken) is not None:
            raise BridgeError("object_exists", f"Object '{taken}' already exists; choose another name")

    params = document.addObject("App::VarSet", params_name)
    for key, value in (("Length", length), ("Width", width), ("Height", height), ("Wall", wall), ("CornerRadius", radius),
                       ("LipHeight", lip), ("Clearance", gap), ("BossDiameter", boss)):
        if key == "BossDiameter" and not data:
            continue
        params.addProperty("App::PropertyLength", key, "Parameters")
        setattr(params, key, value)
    # values that need min/max live in the VarSet: profile dimensions accept plain arithmetic only
    derived = {"InnerRadius": "max({CornerRadius} - {Wall}; 0.5 mm)",
               "LipRadius": "max({CornerRadius} - {Wall} - {Clearance}; 0.4 mm)",
               "LipInnerRadius": "max({CornerRadius} - 2 * {Wall} - {Clearance}; 0.3 mm)"}
    if data:  # boss centres overlap the walls by 0.5 mm but stay inside the rounded cavity corner
        for axis, side in (("X", "Length"), ("Y", "Width")):
            derived[f"Boss{axis}"] = (f"min({{{side}}} / 2 - {{Wall}} - {{BossDiameter}} / 2 + 0.5 mm; "
                                      f"{{{side}}} / 2 - {{CornerRadius}} + ({{CornerRadius}} - {{Wall}} - {{BossDiameter}} / 2 + 0.5 mm) * 0.7071)")
    for key, text in derived.items():
        params.addProperty("App::PropertyLength", key, "Derived")
        params.setExpression(key, _expression(params, text))
    document.recompute()
    case = _Case(document, params)

    def corners(corner):
        return {} if radius == 0 else {"corner_radius": corner}

    inner = {"width": "{Length} - 2 * {Wall}", "height": "{Width} - 2 * {Wall}"}
    grid = {"kind": "hole_grid", "count_x": 2, "count_y": 2, "pitch_x": "2 * {BossX}", "pitch_y": "2 * {BossY}"}

    base = case.body(f"{name}Base")
    sketch = case.sketch(base, f"{name}BaseOutline", "0 mm")
    case.profile(sketch, "Outline", kind="rectangle", width="{Length}", height="{Width}", **corners("{CornerRadius}"))
    case.feature(base, "Pad", f"{name}Shell", sketch, "{Height} - {Wall}")
    sketch = case.sketch(base, f"{name}CavityOutline", "{Height} - {Wall}")
    case.profile(sketch, "Cavity", kind="rectangle", **inner, **corners("{InnerRadius}"))
    case.feature(base, "Pocket", f"{name}Cavity", sketch, "{Height} - 2 * {Wall}")

    lid = case.body(f"{name}Lid")
    sketch = case.sketch(lid, f"{name}LidOutline", "{Height} - {Wall}")
    case.profile(sketch, "Outline", kind="rectangle", width="{Length}", height="{Width}", **corners("{CornerRadius}"))
    case.feature(lid, "Pad", f"{name}Plate", sketch, "{Wall}")
    sketch = case.sketch(lid, f"{name}LipOutline", "{Height} - {Wall}")
    case.profile(sketch, "LipOuter", kind="rectangle", width="{Length} - 2 * {Wall} - 2 * {Clearance}",
                 height="{Width} - 2 * {Wall} - 2 * {Clearance}", **corners("{LipRadius}"))
    case.profile(sketch, "LipInner", kind="rectangle", width="{Length} - 4 * {Wall} - 2 * {Clearance}",
                 height="{Width} - 4 * {Wall} - 2 * {Clearance}",
                 **corners("{LipInnerRadius}"))
    case.feature(lid, "Pad", f"{name}Lip", sketch, "{LipHeight}", reversed=True)

    if data:
        seat = "{Height} - {Wall} - {LipHeight}"
        sketch = case.sketch(base, f"{name}BossOutline", "{Wall}")
        case.profile(sketch, "Boss", hole_diameter="{BossDiameter}", **grid)
        case.feature(base, "Pad", f"{name}Bosses", sketch, f"{seat} - {{Wall}}")
        sketch = case.sketch(base, f"{name}CorePositions", seat)
        case.profile(sketch, "Core", hole_diameter=data["core"], **grid)
        document.recompute()
        depth = min(3 * data["diameter"], height - 2 * wall - lip)
        partdesign_ops.hole(sketch.Name, data["core"], depth, name=f"{name}CoreHoles", doc_name=document.Name)

        sketch = case.sketch(lid, f"{name}PillarOutline", "{Height} - {Wall}")
        case.profile(sketch, "Pillar", hole_diameter="{BossDiameter} - 1 mm - 2 * {Clearance}", **grid)
        case.feature(lid, "Pad", f"{name}Pillars", sketch, "{LipHeight}", reversed=True)
        sketch = case.sketch(lid, f"{name}ScrewPositions", "{Height}")
        case.profile(sketch, "Screw", hole_diameter=data["clearance"], **grid)
        document.recompute()
        partdesign_ops.hole(sketch.Name, data["clearance"], wall + lip, through_all=True, name=f"{name}ScrewHoles",
                            doc_name=document.Name, **_head_cut(data, "socket_head"))

    document.recompute()
    for body in (base, lid):
        if "Invalid" in body.State or len(body.Shape.Solids) != 1:
            raise BridgeError("recompute_failed", f"{body.Name} is not a single valid solid; check the dimensions")
    overlap = base.Shape.common(lid.Shape).Volume
    result = {"base_body": base.Name, "lid_body": lid.Name, "variables": params.Name,
              "base_volume": base.Shape.Volume, "lid_volume": lid.Shape.Volume, "overlap_volume": overlap,
              "cavity": {"length": length - 2 * wall, "width": width - 2 * wall, "depth": height - 2 * wall},
              "hint": f"Change sizes with edit_varset on {params.Name}; both bodies follow."}
    if data:
        result["screws"] = {"size": screw, "count": 4, "head": "socket_head",
                            "length_suggestion": round(wall + lip - data["counterbore_depth"] + 2 * data["diameter"], 1)}
    return result


def _global_shape(body):
    shape = body.Shape.copy()
    parent = body.getGlobalPlacement().multiply(body.Placement.inverse())
    shape.transformShape(parent.toMatrix())
    return shape


def _first_material(shape, start, direction):
    """(distance to entry, thickness) of the first stretch of material along a ray, or None."""
    reach = shape.BoundBox.DiagonalLength + shape.BoundBox.Center.distanceToPoint(start) + 1.0
    line = Part.makeLine(start, start + direction * reach)
    spans = []
    for edge in line.common(shape).Edges:
        ends = sorted((vertex.Point - start).dot(direction) for vertex in edge.Vertexes)
        spans.append((ends[0], ends[-1]))
    if not spans:
        return None
    spans.sort()
    entry, exit_ = spans[0]
    for first, last in spans[1:]:
        if first - exit_ > 1e-6:
            break
        exit_ = max(exit_, last)
    return entry, exit_ - entry


def _body_of(obj):
    if obj.TypeId == "PartDesign::Body":
        return obj
    parent = obj.getParentGeoFeatureGroup()
    return parent if parent is not None and parent.TypeId == "PartDesign::Body" else None


def _hole_sketch(document, body, name, points, normal, x_axis, diameter):
    """Sketch with one fully constrained circle per global point, on the plane through the points."""
    rotation = FreeCAD.Rotation(x_axis, normal.cross(x_axis), normal, "ZXY")
    plane = FreeCAD.Placement(points[0], rotation)
    sketch = body.newObject("Sketcher::SketchObject", name)
    sketch.MapMode = "Deactivated"
    sketch.Placement = body.getGlobalPlacement().inverse().multiply(plane)
    document.recompute()
    for index, point in enumerate(points, 1):
        local = plane.inverse().multVec(point)
        add_profile(sketch, f"Hole{index}", {"kind": "circle", "diameter": diameter,
                                             "position": [round(local.x, 7), round(local.y, 7)]}, False)
    sketch.Visibility = False
    document.recompute()
    return sketch


def screw_connection(doc_name: str, head_face: dict, target_body: str, positions: list, screw: str = "M4",
                     head: str = "socket_head", thread_depth: float = None, name: str = "Screw") -> dict:
    """Clearance holes (with head recess) through the part of head_face and core holes in the part behind it."""
    from freecad_ai_bridge.geometry_ops import _resolve

    document = _document(doc_name)
    data = _screw(screw, head)
    selected, obj, element, kind = _resolve(head_face)
    if selected is not document or kind != "face":
        _invalid("head_face must be a face selection of this document")
    upper = _body_of(obj)
    lower = document.getObject(target_body) if isinstance(target_body, str) else None
    if upper is None or lower is None or lower.TypeId != "PartDesign::Body" or lower is upper:
        _invalid("head_face must belong to a PartDesign Body and target_body must name a different PartDesign Body")
    if not isinstance(positions, list) or not 1 <= len(positions) <= 32:
        _invalid("positions must list 1..32 points [x, y, z]")
    if not isinstance(name, str) or not name.isidentifier() or len(name) > 64:
        _invalid("name must be an identifier with at most 64 characters")
    face = obj.getSubObject(head_face["subelement"]) if element is None else element
    if type(getattr(face, "Surface", None)).__name__ != "Plane":
        _invalid("head_face must be planar")
    parent = obj.getGlobalPlacement().multiply(obj.Placement.inverse())
    face = face.copy()
    face.transformShape(parent.toMatrix())
    u, v = face.ParameterRange[0], face.ParameterRange[2]
    normal = face.normalAt(u, v)
    inward = normal * -1
    origin = face.CenterOfMass
    points = []
    for position in positions:
        if (not isinstance(position, list) or len(position) != 3
                or any(isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item)
                       for item in position)):
            _invalid("Each position must be [x, y, z] in document coordinates")
        point = FreeCAD.Vector(*position)
        point -= normal * (point - origin).dot(normal)  # projected onto the face plane
        if not face.isInside(point, 1e-6, True):
            _invalid(f"Position {position} is not on head_face")
        points.append(point)

    upper_shape, lower_shape = _global_shape(upper), _global_shape(lower)
    spans = []
    for position, point in zip(positions, points):
        start = point + normal * 0.001
        first = _first_material(upper_shape, start, inward)
        second = _first_material(lower_shape, start, inward)
        if first is None or second is None:
            _invalid(f"At position {position} there is no material of both parts behind head_face")
        spans.append((first[1], second[0] - 0.001, second[1]))
    if any(abs(a - b) > 1e-3 for span in spans for a, b in zip(span, spans[0])):
        _invalid("The positions meet different thicknesses or depths; make one call per group of equal positions")
    thickness, start_depth, available = spans[0]
    if start_depth < thickness - 1e-3:
        _invalid("target_body must lie behind the part of head_face, not overlap it")
    cut = _head_cut(data, head)
    recess = data["counterbore_depth"] if head == "socket_head" else (
        (data["countersink"] - data["clearance"]) / 2 if head == "countersunk" else 0.0)
    if recess >= thickness - 0.2:
        _invalid(f"The {head} recess of {screw} ({recess:g} mm) does not fit into {thickness:g} mm; "
                 "use head 'countersunk' or 'none', or a smaller screw")
    depth = _number(thread_depth, "thread_depth") if thread_depth is not None else 2 * data["diameter"]
    through = depth >= available - 1e-6
    depth = min(depth, available)

    x_axis = FreeCAD.Vector(1, 0, 0) if abs(normal.x) < 0.9 else FreeCAD.Vector(0, 1, 0)
    x_axis = (x_axis - normal * x_axis.dot(normal)).normalize()
    before = (upper.Shape.Volume, lower.Shape.Volume)
    sketch = _hole_sketch(document, upper, f"{name}ClearancePositions", points, normal, x_axis, data["clearance"])
    clearance = partdesign_ops.hole(sketch.Name, data["clearance"], thickness, name=f"{name}ClearanceHoles",
                                    doc_name=document.Name, **cut)
    behind = [point + inward * start_depth for point in points]
    sketch = _hole_sketch(document, lower, f"{name}CorePositions", behind, normal, x_axis, data["core"])
    core = partdesign_ops.hole(sketch.Name, data["core"], depth, name=f"{name}CoreHoles", doc_name=document.Name,
                               through_all=through)
    document.recompute()
    if not (upper.Shape.Volume < before[0] - 1e-6 and lower.Shape.Volume < before[1] - 1e-6):
        raise BridgeError("recompute_failed", "A hole removed no material; check head_face and positions")
    gap = start_depth - thickness
    return {"screw": screw, "head": head, "count": len(points),
            "clearance_holes": clearance["name"], "core_holes": core["name"],
            "clearance_diameter": data["clearance"], "core_diameter": data["core"],
            "clamped_thickness": thickness, "thread_depth": depth, "through": through,
            "max_screw_length": round(thickness + gap + depth - (recess if head == "socket_head" else 0.0), 1),
            "warnings": [f"The parts are {gap:.3f} mm apart"] if gap > 1e-3 else []}


# --- features placed on a face ----------------------------------------------------------------------------------------

PATTERNS = {"single": ((), ("at",)), "grid": (("count_x", "count_y"), ("pitch_x", "pitch_y", "at")),
            "corners": (("inset",), ()), "bolt_circle": (("count", "pitch_diameter"), ("start_angle", "at"))}


def _sketch_on_face(doc, face_selection, name):
    """A sketch on a planar face of a Body: origin in the middle of the face, X along global +X (global +Y for faces
    looking in X), normal out of the material. Attached to the face, so it follows later changes of the part."""
    from freecad_ai_bridge.geometry_ops import _feature_support, _resolve

    support_doc, owner, shape, kind = _resolve(face_selection)
    if support_doc.Name != doc.Name:
        _invalid(f"The face must be in document '{doc.Name}'")
    if kind != "face" or not isinstance(shape.Surface, Part.Plane):
        _invalid("face_selection must be a planar face")
    body = owner if owner.TypeId == "PartDesign::Body" else owner.getParentGeoFeatureGroup()
    if body is None or body.TypeId != "PartDesign::Body":
        _invalid("The face must belong to a PartDesign Body")
    subelement = face_selection["subelement"]
    owner, _redirect = _feature_support(owner, subelement, body)
    face = shape.copy()
    u_min, u_max, v_min, v_max = face.ParameterRange
    normal = face.normalAt((u_min + u_max) / 2, (v_min + v_max) / 2)
    reference = FreeCAD.Vector(0, 1, 0) if abs(normal.x) > 0.99 else FreeCAD.Vector(1, 0, 0)
    x_axis = reference - normal * reference.dot(normal)
    x_axis.normalize()
    y_axis = normal.cross(x_axis)
    frame = FreeCAD.Placement(face.CenterOfMass, FreeCAD.Rotation(x_axis, y_axis, normal, "XYZ"))
    local = face.copy()
    local.transformShape(frame.inverse().toMatrix(), False, False)
    box = local.optimalBoundingBox(False, False)
    origin = frame.multVec(FreeCAD.Vector((box.XMin + box.XMax) / 2, (box.YMin + box.YMax) / 2, 0))
    frame.Base = origin
    sketch = body.newObject("Sketcher::SketchObject", name)
    sketch.AttachmentSupport = (owner, [subelement])
    sketch.MapMode = "FlatFace"
    doc.recompute()
    wanted = body.getGlobalPlacement().inverse().multiply(frame)
    sketch.AttachmentOffset = sketch.Placement.inverse().multiply(wanted)
    doc.recompute()
    info = {"origin": [round(value, 9) for value in origin], "x_axis": [round(value, 9) for value in x_axis],
            "y_axis": [round(value, 9) for value in y_axis], "size": [round(box.XLength, 9), round(box.YLength, 9)]}
    return body, sketch, face, frame, info


def _position(value, label="at"):
    if value is None:
        return [0.0, 0.0]
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value)):
        _invalid(f"{label} must be [x, y] in mm")
    return [float(value[0]), float(value[1])]


def _hole_profile(pattern, diameter, size):
    if not isinstance(pattern, dict) or pattern.get("kind") not in PATTERNS:
        _invalid(f"pattern.kind must be one of {', '.join(PATTERNS)}")
    required, optional = PATTERNS[pattern["kind"]]
    missing = [key for key in required if pattern.get(key) is None]
    foreign = sorted(key for key, value in pattern.items() if value is not None and key not in ("kind",) + required + optional)
    if missing or foreign:
        _invalid(f"{pattern['kind']} pattern: missing {missing}, not used {foreign}")
    at = _position(pattern.get("at"))
    kind = pattern["kind"]
    if kind == "single":
        return {"kind": "circle", "diameter": diameter, "position": at}, [at]
    if kind == "bolt_circle":
        count, pitch = pattern["count"], _number(pattern["pitch_diameter"], "pitch_diameter")
        start = pattern.get("start_angle") or 0.0
        points = [[at[0] + pitch / 2 * math.cos(math.radians(start) + 2 * math.pi * i / count),
                   at[1] + pitch / 2 * math.sin(math.radians(start) + 2 * math.pi * i / count)] for i in range(count)]
        return {"kind": "bolt_circle", "count": count, "pitch_diameter": pitch, "hole_diameter": diameter,
                "start_angle": start, "position": at}, points
    if kind == "corners":
        inset = _number(pattern["inset"], "inset")
        pitch_x, pitch_y = size[0] - 2 * inset, size[1] - 2 * inset
        if pitch_x <= 0 or pitch_y <= 0:
            _invalid(f"inset {inset:g} leaves no room on a face of {size[0]:g} x {size[1]:g} mm")
        count_x = count_y = 2
    else:
        count_x, count_y = pattern["count_x"], pattern["count_y"]
        pitch_x, pitch_y = pattern.get("pitch_x"), pattern.get("pitch_y")
        for count, pitch, label in ((count_x, pitch_x, "pitch_x"), (count_y, pitch_y, "pitch_y")):
            if (count > 1) != (pitch is not None):
                _invalid(f"{label} is required exactly when its count is larger than 1")
    profile = {"kind": "hole_grid", "count_x": count_x, "count_y": count_y, "hole_diameter": diameter, "position": at}
    if count_x > 1:
        profile["pitch_x"] = pitch_x
    if count_y > 1:
        profile["pitch_y"] = pitch_y
    points = [[at[0] + (column - (count_x - 1) / 2) * (pitch_x or 0), at[1] + (row - (count_y - 1) / 2) * (pitch_y or 0)]
              for row in range(count_y) for column in range(count_x)]
    return profile, points


def _length_expression(sketch, label, spec):
    """(millimetres, expression that is a length) of a bound length; a unitless result counts as millimetres."""
    number, text, carries = partdesign_ops._evaluate(sketch, label, spec, "mm")
    return number, text if carries else f"({text}) * 1 mm"


def _bound_circle(sketch, pattern):
    """A bolt circle whose count or diameter is an {expression}: current values and the sketch binding of the first hole."""
    if not isinstance(pattern, dict) or pattern.get("kind") != "bolt_circle":
        return None
    count, pitch = pattern.get("count"), pattern.get("pitch_diameter")
    if not isinstance(count, dict) and not isinstance(pitch, dict):
        return None
    if pattern.get("at") is not None:
        _invalid("A bolt circle bound to variables is centred on the face: omit 'at'")
    values = []
    for label, item in (("count", count), ("pitch_diameter", pitch)):
        if isinstance(item, dict):
            if set(item) != {"expression"}:
                _invalid(f"{label} must be a number or {{\"expression\": text}}")
            text = _checked_expression(item["expression"])
            try:
                result = sketch.evalExpression(text)
                values.append((float(getattr(result, "Value", result)), text))
            except Exception as error:
                raise BridgeError("invalid_expression", f"{label}: {error}") from error
        else:
            values.append((float(item), None))
    (number, count_expression), (diameter, pitch_expression) = values
    if abs(number - round(number)) > 1e-9 or not 2 <= number <= 100:
        _invalid(f"count must be a whole number 2..100, got {number:g}")
    if not diameter > 0:
        _invalid("pitch_diameter must be larger than 0")
    start = math.radians(pattern.get("start_angle") or 0.0)
    position = []
    for factor in (math.cos(start), math.sin(start)):
        if abs(factor) < 1e-9:
            position.append(0)
        elif pitch_expression:
            position.append({"expression": f"({pitch_expression}) * {factor / 2:.12f}"})
        else:
            position.append(diameter * factor / 2)
    return {"count": int(round(number)), "pitch_diameter": diameter, "position": position, "count_expression": count_expression}


def _bound_grid(sketch, pattern, size, diameter):
    """A grid or corner pattern with expressions: numbers for the checks and, when a count is bound, the seed hole and the
    directions of the LinearPattern that repeats it. A bound pitch or inset alone stays a dimension of the sketch."""
    if not isinstance(pattern, dict) or pattern.get("kind") not in ("grid", "corners"):
        return None
    keys = ("inset",) if pattern["kind"] == "corners" else ("count_x", "count_y", "pitch_x", "pitch_y")
    if not any(isinstance(pattern.get(key), dict) for key in keys):
        return None
    numbers = dict(pattern)
    if pattern["kind"] == "corners":
        inset, text = _length_expression(sketch, "inset", pattern["inset"])
        numbers["inset"] = _number(inset, "inset")
        if size[0] <= 2 * inset or size[1] <= 2 * inset:
            _invalid(f"inset {inset:g} leaves no room on a face of {size[0]:g} x {size[1]:g} mm")
        profile = {"kind": "hole_grid", "count_x": 2, "count_y": 2, "position": _position(None)}
        for key, extent in zip(("pitch_x", "pitch_y"), size):  # the face size is taken as it is now
            profile[key] = {"expression": f"{extent:.9f} mm - 2 * ({text})"}
        return {"numbers": numbers, "profile": profile, "seed": None}
    texts, counts = {}, {}
    for axis in "xy":
        count, pitch = f"count_{axis}", f"pitch_{axis}"
        if isinstance(pattern.get(count), dict):
            number, texts[count], _carries = partdesign_ops._evaluate(sketch, count, pattern[count], None)
            if abs(number - round(number)) > 1e-9 or not 1 <= number <= 100:
                _invalid(f"{count} must be a whole number 1..100, got {number:g}")
            numbers[count], counts[axis] = int(round(number)), texts[count]
            if pattern.get(pitch) is None:
                _invalid(f"{pitch} is required when {count} is an expression")
        if isinstance(pattern.get(pitch), dict):
            number, texts[pitch] = _length_expression(sketch, pitch, pattern[pitch])
            numbers[pitch] = _number(number, pitch)
        elif pattern.get(pitch) is not None:
            texts[pitch] = f"{_number(pattern[pitch], pitch):.9f} mm"
    if not counts:
        profile = {key: value for key, value in pattern.items() if value is not None}
        profile.update(kind="hole_grid", position=_position(pattern.get("at")))
        for key in ("pitch_x", "pitch_y"):
            if key in texts:
                profile[key] = {"expression": texts[key]}
        profile.pop("at", None)
        return {"numbers": numbers, "profile": profile, "seed": None}
    if numbers.get("count_x") is None or numbers.get("count_y") is None:
        _invalid("A grid needs count_x and count_y")
    if not 2 <= numbers["count_x"] * numbers["count_y"] <= 100:
        _invalid("The grid needs 2..100 holes")
    at, position, directions = _position(pattern.get("at")), [], []
    for index, (axis, direction) in enumerate((("x", "H_Axis"), ("y", "V_Axis"))):
        count, pitch = numbers[f"count_{axis}"], numbers.get(f"pitch_{axis}")
        if axis not in counts and (count > 1) != (pitch is not None):
            _invalid(f"pitch_{axis} is required exactly when its count is larger than 1")
        if pitch is None:
            position.append(at[index])
            continue
        if pitch <= diameter:
            _invalid(f"pitch_{axis} must be larger than the hole diameter")
        steps = f"(({counts[axis]}) - 1)" if axis in counts else f"{count - 1}"
        position.append({"expression": f"{at[index]:.9f} mm - {steps} * ({texts[f'pitch_{axis}']}) / 2"})
        if axis in counts or count > 1:
            directions.append({"axis": direction, "occurrences": count, "count_expression": counts.get(axis),
                               "length": pitch * (count - 1), "length_expression": f"{steps} * ({texts[f'pitch_{axis}']})"})
    return {"numbers": numbers, "profile": None, "seed": {"position": position, "directions": directions}}


def _repeat(doc, body, sketch, seed, name, kind, directions):
    """Pattern of the seed hole: a full circle, or one or two straight directions of the sketch."""
    pattern = doc.addObject(f"PartDesign::{kind}Pattern", name)
    pattern.Originals = [seed]
    if kind == "Polar":
        pattern.Angle = 360.0
        pattern.Axis = (sketch, ["N_Axis"])
        pattern.Occurrences = directions[0]["occurrences"]
    else:
        for suffix, item in zip(("", "2"), directions):
            setattr(pattern, f"Direction{suffix}", (sketch, [item["axis"]]))
            setattr(pattern, f"Length{suffix}", item["length"])
            setattr(pattern, f"Occurrences{suffix}", item["occurrences"])
    body.addObject(pattern)
    body.Tip = pattern
    seed.Visibility = False
    for suffix, item in zip(("", "2"), directions):
        if item["count_expression"]:
            set_expression(doc.Name, pattern.Name, f"Occurrences{suffix}", item["count_expression"])
        if item.get("length_expression"):
            set_expression(doc.Name, pattern.Name, f"Length{suffix}", item["length_expression"])
    doc.recompute()
    return pattern


def hole_pattern(face_selection: dict, pattern: dict, diameter: float, depth: float = None, through_all: bool = False,
                 cut_type: str = "simple", cut_diameter: float = None, cut_depth: float = None,
                 countersink_angle: float = 90, threaded: bool = False, thread_size: str = "M6",
                 modeled_thread: bool = False, name: str = "Holes", doc_name: str = None) -> dict:
    """Drill a pattern of holes into a planar face: a dimensioned sketch plus one Hole feature."""
    doc = _document(doc_name)
    if not isinstance(diameter, dict):
        diameter = _number(diameter, "diameter")
    if through_all == (depth is not None):
        _invalid("Give either depth or through_all")
    body, sketch, face, frame, info = _sketch_on_face(doc, face_selection, name + "Sketch")
    # hole() binds the feature dimensions; the numbers are needed here for the sketch and the fit on the face
    drill = partdesign_ops._dimension(sketch, "diameter", diameter)[0]
    recess = partdesign_ops._dimension(sketch, "cut_diameter", cut_diameter)[0]
    circle = diameter if isinstance(diameter, dict) else drill
    bound = _bound_circle(sketch, pattern)
    grid = _bound_grid(sketch, pattern, info["size"], drill)
    if bound:
        pattern = dict(pattern, count=bound["count"], pitch_diameter=bound["pitch_diameter"])
    elif grid:
        pattern = grid["numbers"]
    profile, points = _hole_profile(pattern, drill, info["size"])
    radius = max(drill, recess or 0) / 2
    for point in points:
        world = frame.multVec(FreeCAD.Vector(point[0], point[1], 0))
        if not face.isInside(world, 1e-7, True) or any(
                Part.Vertex(world).distToShape(wire)[0] < radius - 1e-7 for wire in face.Wires):
            _invalid(f"A hole at [{point[0]:g}, {point[1]:g}] does not lie completely on the face "
                     f"({info['size'][0]:g} x {info['size'][1]:g} mm, origin in the middle)")
    repeat = None
    if bound:
        profile = {"kind": "circle", "diameter": circle, "position": bound["position"]}
        repeat = ("Polar", [{"occurrences": len(points), "count_expression": bound["count_expression"]}])
    elif grid and grid["seed"]:
        profile = {"kind": "circle", "diameter": circle, "position": grid["seed"]["position"]}
        repeat = ("Linear", grid["seed"]["directions"])
    else:
        if grid:
            profile = grid["profile"]
        profile["diameter" if profile["kind"] == "circle" else "hole_diameter"] = circle
    add_profile(sketch, "Pattern", profile, False)
    result = partdesign_ops.hole(sketch.Name, diameter, 1.0 if depth is None else depth,
                                 name=name + ("Seed" if repeat else ""), threaded=threaded, thread_size=thread_size,
                                 through_all=through_all, cut_type=cut_type, cut_diameter=cut_diameter,
                                 cut_depth=cut_depth, countersink_angle=countersink_angle,
                                 modeled_thread=modeled_thread, doc_name=doc.Name)
    if repeat:
        seed = doc.getObject(result["name"])
        ring = _repeat(doc, body, sketch, seed, name, *repeat)
        result = dict(partdesign_ops._pattern_result(ring, [seed]), hole_feature=seed.Name)
    result.update(sketch=sketch.Name, holes=len(points), face=info)
    return result


def face_feature(face_selection: dict, operation: str, shape: dict = None, depth: float = None, through_all: bool = False,
                 height: float = None, name: str = None, doc_name: str = None, screw: str = None, rib: dict = None,
                 hook: dict = None) -> dict:
    """Work on a planar face: cut or raise an outline, add a rib, snap hook or dome, or move the face."""
    doc = _document(doc_name)
    labels = {"cutout": "Cutout", "boss": "Boss", "rib": "Rib", "snap_hook": "SnapHook", "dome": "Dome", "press_pull": "PressPull"}
    if operation not in labels:
        _invalid(f"operation must be one of {', '.join(labels)}")
    if operation == "cutout" and (height is not None or through_all == (depth is not None)):
        _invalid("A cutout needs either depth or through_all, and no height")
    if operation == "boss" and (height is None or depth is not None or through_all):
        _invalid("A boss needs height, and neither depth nor through_all")
    if operation not in ("cutout", "boss") and (depth is not None or through_all):
        _invalid(f"{operation} takes neither depth nor through_all")
    if operation in ("cutout", "boss", "dome") and not isinstance(shape, dict):
        _invalid("shape must be a sketch profile such as {kind: rectangle, width, height}")
    for value, owner, label in ((screw, "boss", "screw"), (rib, "rib", "rib"), (hook, "snap_hook", "hook")):
        if value is not None and operation != owner:
            _invalid(f"{label} belongs to operation {owner}")
    label = name or labels[operation]
    body, sketch, _face, frame, info = _sketch_on_face(doc, face_selection, label + "Sketch")
    if operation == "press_pull":
        subelement = face_selection["subelement"]
        owner = sketch.AttachmentSupport[0][0]
        doc.removeObject(sketch.Name)
        result, sketch = face_forms.press_pull(doc, body, subelement, owner, height, label), None
    elif operation == "rib":
        result = face_forms.rib(doc, body, sketch, frame, rib, label)
    elif operation == "snap_hook":
        result = face_forms.snap_hook(doc, body, sketch, frame, hook, label)
    elif operation == "dome":
        result = face_forms.dome(doc, body, sketch, frame, shape, height, label)
    else:
        outline = {key: value for key, value in shape.items() if value is not None}
        add_profile(sketch, "Shape", outline, False)
        if screw is not None:
            core = _screw(screw, "none")["core"]
            if outline.get("kind") != "circle" or outline.get("diameter", 0) < core + 2:
                _invalid(f"A screw boss needs a circle of at least {core + 2:g} mm diameter for {screw}")
            add_profile(sketch, "Core", {"kind": "circle", "diameter": core, "position": outline.get("position", [0, 0])}, False)
        if operation == "boss":
            result = partdesign_ops.pad(sketch.Name, _number(height, "height"), name=label, doc_name=doc.Name)
        else:
            result = partdesign_ops.pocket(sketch.Name, None if through_all else _number(depth, "depth"), name=label,
                                           through_all=through_all, doc_name=doc.Name)
    # volume_change is what the feature did; a profile beside the face would change nothing
    feature = doc.getObject(result["name"])
    change = feature.Shape.Volume - feature.BaseFeature.Shape.Volume
    if abs(change) <= 1e-6:
        _invalid(f"The {operation} does not touch the part; check position and size")
    if len(feature.Shape.Solids) != 1:
        _invalid(f"The {operation} would not be attached to the part; check position and size")
    result.update(face=info, volume_change=change)
    if sketch is not None:
        result["sketch"] = sketch.Name
    return result
