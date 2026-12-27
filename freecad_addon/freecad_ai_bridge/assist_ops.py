"""Intent operations: one call builds a whole design step from the existing PartDesign and sketch-profile functions."""

import math

import FreeCAD
import Part

from freecad_ai_bridge import partdesign_ops
from freecad_ai_bridge.contracts import BridgeError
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
