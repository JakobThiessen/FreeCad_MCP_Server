"""Helical springs and O-ring grooves as solids (toolset "springs"). The calculation is spring_math."""

import math

import FreeCAD
import Part

from freecad_ai_bridge import spring_math
from freecad_ai_bridge.mech_support import ORIGIN, Z, calculate, fail, feature, lookup, number, one_solid, placement
from freecad_ai_bridge.part_support import _get_doc, _shape_result

_SPRING = ("kind", "wire_diameter", "mean_diameter", "active_coils", "material", "free_length", "initial_tension",
           "leg_length", "left_hand", "length")


def design(kind: str = "compression", wire_diameter: float = None, mean_diameter: float = None, active_coils: float = None,
           material: str = "spring_steel_SH", free_length: float = None, force1: float = None, force2: float = None,
           initial_tension: float = None, torque_nm: float = None, leg_length: float = None) -> dict:
    return calculate(spring_math.design, kind, wire_diameter, mean_diameter, active_coils, material, free_length, force1,
                     force2, initial_tension, torque_nm, leg_length)


def seal_design(cord_diameter: float = None, arrangement: str = None, diameter: float = None, dynamic: bool = False) -> dict:
    return calculate(spring_math.seal, cord_diameter, arrangement, diameter, dynamic)


def _coil_points(radius, segments, hand, per_turn=24):
    """Points of a helix whose pitch changes by section: segments = [(turns, pitch), ...], blended linearly between."""
    points, z, turn = [], 0.0, 0.0
    total = sum(turns for turns, _ in segments)
    steps = int(math.ceil(total * per_turn))
    bounds, at = [], 0.0
    for turns, pitch in segments:
        bounds.append((at, at + turns, pitch))
        at += turns

    def pitch_at(t):
        for start, end, pitch in bounds:
            if t <= end + 1e-9:
                return pitch
        return bounds[-1][2]

    def smooth(t):  # average over half a turn so that the pitch does not jump
        samples = [pitch_at(min(max(t - 0.25 + 0.05 * k, 0), total)) for k in range(11)]
        return sum(samples) / len(samples)

    for k in range(steps + 1):
        t = total * k / steps
        if k:
            z += smooth((t + turn) / 2) * (t - turn)
        turn = t
        angle = 2 * math.pi * t * hand
        points.append(FreeCAD.Vector(radius * math.cos(angle), radius * math.sin(angle), z))
    return points


def _sweep(edges, wire_radius):
    path = Part.Wire(edges)
    start = path.Edges[0]
    at = start.valueAt(start.FirstParameter)
    circle = Part.Wire(Part.makeCircle(wire_radius, at, start.tangentAt(start.FirstParameter)))
    solid = path.makePipeShell([circle], True, True)
    if solid.Volume < 0:  # inside out for some hands and directions; booleans then drop it
        solid.reverse()
    return solid


def _spline_through(points):
    curve = Part.BSplineCurve()
    curve.interpolate(points)
    return curve.toShape()


def _compression(d, mean, n, length, hand):
    """Closed and ground ends: one dead coil at each end lies flat, the ends are cut plane."""
    dead = 1.0
    flat = d * 1.03
    active_pitch = (length - d - 2 * dead * flat) / n
    if active_pitch <= flat:
        raise fail("the free length is too short for these coils")
    points = _coil_points(mean / 2, [(dead, flat), (n, active_pitch), (dead, flat)], hand)
    rise = points[-1].z
    scale = length / rise
    points = [FreeCAD.Vector(p.x, p.y, p.z * scale) for p in points]
    solid = _sweep([_spline_through(points)], d / 2)
    block = Part.makeBox(2 * (mean + d), 2 * (mean + d), length, FreeCAD.Vector(-mean - d, -mean - d, 0))
    return solid.common(block)


def _extension(d, mean, n, length, hand):
    """Close wound body with a round loop at each end; length is measured inside the loops."""
    radius = mean / 2
    turns, pitch = n + 1, d * 1.04
    # an exact helix: the end loops fuse with it, they do not with an interpolated one
    coil = Part.makeHelix(pitch, pitch * turns, radius, 0, hand < 0)
    top = pitch * turns
    ends = (coil.Edges[0].valueAt(coil.Edges[0].FirstParameter), coil.Edges[-1].valueAt(coil.Edges[-1].LastParameter))
    shape = _sweep(coil.Edges, d / 2)
    gap = (length - top) / 2
    if gap < d:
        raise fail("the free length is too short for the body and the loops")
    for end_point, sign, base in ((ends[0], -1, 0.0), (ends[1], 1, top)):
        angle = math.atan2(end_point.y, end_point.x)
        outward = FreeCAD.Vector(math.cos(angle), math.sin(angle), 0)
        reach = gap - d / 2
        centre = FreeCAD.Vector(0, 0, base + sign * max(reach - radius, 0))
        crown = centre + Z * (sign * radius)
        across = centre - outward * radius
        loop = [Part.Arc(centre + outward * radius, crown, across).toShape()]
        if (centre + outward * radius - end_point).Length > 1e-6:
            loop.insert(0, Part.makeLine(end_point, centre + outward * radius))
        # a ball at the joint closes the gap between the turning coil end and the upright wire
        shape = shape.fuse([_sweep(loop, d / 2), Part.makeSphere(d / 2, end_point)])
    return shape


def _torsion(d, mean, n, leg, hand):
    radius = mean / 2
    points = _coil_points(radius, [(n, d * 1.04)], hand)
    coil = _spline_through(points)
    first, last = coil.tangentAt(coil.FirstParameter), coil.tangentAt(coil.LastParameter)
    edges = [Part.makeLine(points[0] - first * leg, points[0]), coil, Part.makeLine(points[-1], points[-1] + last * leg)]
    return _sweep(edges, d / 2)


def create_spring(kind: str = "compression", wire_diameter: float = None, mean_diameter: float = None,
                  active_coils: float = None, material: str = "spring_steel_SH", free_length: float = None,
                  initial_tension: float = None, leg_length: float = None, left_hand: bool = False, length: float = None,
                  position: list = None, direction: list = None, name: str = None, doc_name: str = None) -> dict:
    """A spring along its axis. length is the installed length (compressed or stretched); default the free length."""
    doc = _get_doc(doc_name)
    data = calculate(spring_math.design, kind, wire_diameter, mean_diameter, active_coils, material, free_length, None, None,
                     initial_tension, None, leg_length)
    d, mean, n = data["wire_diameter"], data["mean_diameter"], data["active_coils"]
    hand = -1 if left_hand else 1
    if kind == "torsion":
        if length is not None:
            raise fail("length belongs to compression and extension springs")
        shape = _torsion(d, mean, n, data["leg_length"], hand)
        installed = data["body_length"]
    else:
        installed = data["free_length"] if length is None else number(length, "length", 0.5, 5000)
        if kind == "compression":
            if installed > data["free_length"] + 1e-6 or installed < data["solid_length"] + 0.02 * n * d:
                raise fail(f"length must be between {data['solid_length'] + 0.02 * n * d:.2f} and {data['free_length']:g} mm")
            shape = _compression(d, mean, n, installed, hand)
        else:
            if installed < data["free_length"] - 1e-6:
                raise fail(f"an extension spring is not shorter than its free length {data['free_length']:g} mm")
            shape = _extension(d, mean, n, installed, hand)
    solid = one_solid(shape, f"the {kind} spring")
    label = f"{kind.capitalize()} spring {d:g}x{mean:g}x{n:g}"
    arguments = dict(kind=kind, wire_diameter=wire_diameter, mean_diameter=mean_diameter, active_coils=active_coils,
                     material=material, free_length=free_length, initial_tension=initial_tension, leg_length=leg_length,
                     left_hand=left_hand, length=length, position=position, direction=direction)
    data.pop("load_points", None)
    warnings = data.pop("warnings")
    stored = dict(data, kind="spring", spring_kind=kind, installed_length=installed, auto_label=label)
    obj = feature(doc, "Spring", name or label, solid, stored, placement(position, direction),
                  ("spring_ops", "create_spring", arguments, _SPRING))
    doc.recompute()
    result = _shape_result(obj)
    result.update(spring=stored, warnings=warnings)
    return result


def _groove_tool(data):
    width = data["groove_width"]
    arrangement = data["arrangement"]
    if arrangement == "face":
        inner, outer, depth = data["groove_inner_diameter"] / 2, data["groove_outer_diameter"] / 2, data["groove_depth"]
        base = FreeCAD.Vector(0, 0, -depth)
        return Part.makeCylinder(outer, depth + 0.01, base).cut(Part.makeCylinder(inner, depth + 0.01, base))
    base = FreeCAD.Vector(0, 0, -width / 2)
    diameter = data["diameter"] / 2
    groove = data["groove_diameter"] / 2
    low, high = (groove, diameter + 0.5) if arrangement == "shaft" else (diameter - 0.5, groove)
    return Part.makeCylinder(high, width, base).cut(Part.makeCylinder(low, width, base))


def _ring_solid(data):
    cord = data["cord_diameter"]
    if data["arrangement"] == "face":
        mean = data["diameter"] / 2
        height = -data["groove_depth"] + cord / 2
    else:
        # in the groove, not yet squeezed by the other part
        sign = 1 if data["arrangement"] == "shaft" else -1
        mean = data["groove_diameter"] / 2 + sign * cord / 2
        height = 0.0
    return Part.makeTorus(mean, cord / 2, FreeCAD.Vector(0, 0, height))


def create_seal_groove(cord_diameter: float = None, arrangement: str = None, diameter: float = None, dynamic: bool = False,
                       base_name: str = None, position: list = None, direction: list = None, ring: bool = True,
                       doc_name: str = None) -> dict:
    """Cut an O-ring groove into an existing solid (a Part::Cut, the original stays) and add the ring."""
    doc = _get_doc(doc_name)
    data = calculate(spring_math.seal, cord_diameter, arrangement, diameter, dynamic)
    base = doc.getObject(base_name) if isinstance(base_name, str) else None
    if base is None or not hasattr(base, "Shape") or not base.Shape.Solids:
        raise fail("base_name must name a solid in the document")
    warnings = data.pop("warnings")
    data.update(kind="seal_groove", diameter=float(diameter))
    place = placement(position, direction)
    tool_shape = _groove_tool(data)
    probe = tool_shape.copy()
    probe.Placement = place
    if base.Shape.common(probe).Volume < 1e-3:
        raise fail("the groove does not touch the part: check position, direction and diameter")
    tool = feature(doc, "GrooveTool", f"Groove tool {data['ring']}", tool_shape, data, place)
    cut = doc.addObject("Part::Cut", "Grooved")
    cut.Base, cut.Tool = base, tool
    cut.Label = f"{base.Label} with O-ring groove"
    ring_obj = None
    if ring:
        ring_obj = feature(doc, "ORing", f"O-ring {data['ring']}", _ring_solid(data), dict(data, kind="o_ring"), place)
    doc.recompute()
    if not cut.Shape.isValid() or not cut.Shape.Solids:
        raise fail("the groove could not be cut", "operation_failed")
    if base.ViewObject:
        base.ViewObject.Visibility = False
        tool.ViewObject.Visibility = False
    result = _shape_result(cut)
    result.update(groove=data, tool=tool.Name, o_ring=ring_obj.Name if ring_obj else None, warnings=warnings)
    return result
