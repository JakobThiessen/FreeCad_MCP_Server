"""Cylindrical involute gears, racks, gear pairs, planetary sets, drive wheels and gear checks (toolset "gear").

Every solid is a plain Part feature that stores its arguments, so part_regenerate rebuilds it with changed values.
"""

import json
import math

import FreeCAD
import Part

from freecad_ai_bridge import gear_math, recipes
from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.part_support import _get_doc, _shape_result

_Z = FreeCAD.Vector(0, 0, 1)
_PROPERTY = "MCPGear"
# DIN 6885-1 hub keyway: shaft diameter up to, width b, depth t2 in the hub
_KEYWAYS = ((8, 2, 1.0), (10, 3, 1.4), (12, 4, 1.8), (17, 5, 2.3), (22, 6, 2.8), (30, 8, 3.3), (38, 10, 3.3), (44, 12, 3.3),
            (50, 14, 3.8), (58, 16, 4.3), (65, 18, 4.4), (75, 20, 4.9), (85, 22, 5.4), (95, 25, 5.4))
# roller chains (ISO 606): pitch, roller diameter, inner width
_CHAINS = {"06B": (9.525, 6.35, 5.72), "08B": (12.7, 8.51, 7.75), "10B": (15.875, 10.16, 9.65),
           "12B": (19.05, 12.07, 11.68), "16B": (25.4, 15.88, 17.02)}
# timing belts: pitch, pitch line differential, groove radius, groove depth (approximate tooth form)
_BELTS = {"gt2": (2.0, 0.254, 0.61, 0.76), "htd3m": (3.0, 0.381, 0.90, 1.28), "htd5m": (5.0, 0.5715, 1.50, 2.10)}


def _fail(message, code="invalid_arguments", doc=None):
    return BridgeError(code, message, [{"document": doc.Name}] if doc is not None else [])


def _math(function, *arguments, **keywords):
    try:
        return function(*arguments, **keywords)
    except gear_math.GearError as error:
        raise BridgeError("invalid_arguments", str(error)) from error


def _number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise _fail(f"{name} must be a number within {low:g}..{high:g}")
    return float(value)


def _polar(radius, angle):
    return FreeCAD.Vector(radius * math.cos(angle), radius * math.sin(angle), 0)


def _thin(points, limit=28):
    """Fewer, well separated points for one spline (ends kept)."""
    if len(points) > limit:
        step = (len(points) - 1) / (limit - 1)
        points = [points[round(i * step)] for i in range(limit)]
    result = [points[0]]
    for point in points[1:]:
        if (point - result[-1]).Length > 1e-4:
            result.append(point)
    if (points[-1] - result[-1]).Length > 0:
        result[-1] = points[-1]
    return result


def _curve(points):
    points = _thin(points)
    if len(points) < 2:
        return None
    if len(points) == 2:
        return Part.makeLine(points[0], points[1])
    spline = Part.BSplineCurve()
    spline.interpolate(points)
    return spline.toShape()


def _arc(radius, start, end):
    if (end - start) * radius < 1e-4:
        return None
    return Part.Arc(_polar(radius, start), _polar(radius, (start + end) / 2), _polar(radius, end)).toShape()


def _outline(teeth, curve, involute):
    """Closed wire of a toothed disc; tooth k is centred at 360 k / teeth degrees. curve and involute are
    [(radius, half angle)] from the root to the tip; without a curve the flank starts on the first involute point."""
    flank = list(curve) or involute[:1]
    edges = []
    pitch = 2 * math.pi / teeth
    for k in range(teeth):
        axis = k * pitch
        parts = [_curve([_polar(r, axis - h) for r, h in flank]),
                 _curve([_polar(r, axis - h) for r, h in involute]),
                 _arc(involute[-1][0], axis - involute[-1][1], axis + involute[-1][1]),
                 _curve([_polar(r, axis + h) for r, h in reversed(involute)]),
                 _curve([_polar(r, axis + h) for r, h in reversed(flank)]),
                 _arc(flank[0][0], axis + flank[0][1], axis + pitch - flank[0][1])]
        edges.extend(part for part in parts if part is not None)
    wire = Part.Wire(edges)
    if not wire.isClosed():
        raise BridgeError("operation_failed", "The tooth outline did not close")
    return wire


def _twisted(wire, width, pitch_radius, beta):
    """Extrude a transverse outline, turning with the helix angle beta (rad, positive = right hand).

    A smooth loft through turned copies of the outline, at most 4 degrees and at least three steps apart: the sections then
    match the turned outline (wider steps deviate by up to 0.3 % in volume). Far faster than a sweep along a helix, which takes
    minutes on FreeCAD 26.3."""
    if abs(beta) < 1e-9:
        return Part.Face(wire).extrude(FreeCAD.Vector(0, 0, width))
    twist = math.degrees(width * math.tan(beta) / pitch_radius)
    count = max(4, math.ceil(abs(twist) / 4) + 1)
    sections = []
    for i in range(count):
        section = wire.copy()
        section.rotate(FreeCAD.Vector(), _Z, twist * i / (count - 1))
        section.translate(FreeCAD.Vector(0, 0, width * i / (count - 1)))
        sections.append(section)
    return Part.makeLoft(sections, True, False)


def _toothed(gear, width, double_helical):
    """The toothed disc of an external gear (or the cutter of an internal one), z from 0 to width."""
    curve, involute = _math(gear.flank)
    # for an internal gear the cutter's arcs between two spaces are the tip circle of the ring
    outline = _outline(gear.z, [] if gear.internal else curve, involute)
    if not double_helical:
        return _twisted(outline, width, gear.r, gear.beta)
    return _herringbone(_twisted(outline, width / 2, gear.r, gear.beta), width / 2)


def _herringbone(half, middle):
    """Join a helical half with its mirror image: the shared end face is dropped and the shells sewn (no slow boolean)."""
    def outer(shape):
        return [face for face in shape.Faces
                if not (abs(face.BoundBox.ZMin - middle) < 1e-6 and abs(face.BoundBox.ZMax - middle) < 1e-6)]

    joined = Part.makeCompound(outer(half) + outer(half.mirror(FreeCAD.Vector(0, 0, middle), _Z)))
    joined.sewShape()
    solid = Part.Solid(Part.Shell(joined.Faces))
    if solid.Volume < 0:
        solid.reverse()
    return solid


def _one_solid(shape, what):
    solids = shape.Solids
    if len(solids) != 1 or not solids[0].isValid() or solids[0].Volume <= 0:
        raise BridgeError("operation_failed", f"Could not build {what}: no single valid solid")
    return solids[0]


def _keyway(bore):
    for limit, width, depth in _KEYWAYS:
        if bore <= limit:
            return width, depth
    raise _fail("keyway: bore is larger than the table (95 mm)")


def _bore_and_hub(shape, width, root_radius, module, bore, keyway, hub_diameter, hub_length):
    info = {}
    if hub_length or hub_diameter:
        if not (hub_length and hub_diameter):
            raise _fail("a hub needs both hub_diameter and hub_length")
        hub = Part.makeCylinder(_number(hub_diameter, "hub_diameter", 1, 5000) / 2,
                                _number(hub_length, "hub_length", 0.5, 2000), FreeCAD.Vector(0, 0, width))
        shape = shape.fuse(hub).removeSplitter()
    total = width + (hub_length or 0)
    if bore:
        bore = _number(bore, "bore_diameter", 0.5, 4000)
        reach = bore / 2
        if keyway:
            key_width, depth = _keyway(bore)
            reach = bore / 2 + depth
            info["keyway"] = {"width": key_width, "depth": depth, "standard": "DIN 6885-1"}
        if reach >= root_radius - 0.5 * module:
            raise _fail(f"the bore{' with keyway' if keyway else ''} leaves less than half a module of material below the "
                        f"root circle (root radius {root_radius:.2f} mm)")
        if hub_diameter and reach >= hub_diameter / 2 - 0.5:
            raise _fail("the hub is too small for this bore")
        cutter = Part.makeCylinder(bore / 2, total + 2, FreeCAD.Vector(0, 0, -1))
        if keyway:
            cutter = cutter.fuse(Part.makeBox(reach, key_width, total + 2, FreeCAD.Vector(0, -key_width / 2, -1)))
        shape = shape.cut(cutter)
    elif keyway:
        raise _fail("keyway needs bore_diameter")
    return shape, info


def _rack_shape(gear_module, count, width, pressure_angle, helix_angle, backlash, base_height, root_radius, clearance):
    beta = math.radians(helix_angle)
    mt = gear_module / math.cos(beta)
    alpha = math.atan(math.tan(math.radians(pressure_angle)) / math.cos(beta))
    pitch = math.pi * mt
    ha, hf = gear_module, (1 + clearance) * gear_module
    half = (pitch / 2 - backlash) / 2
    root_half, tip_half = half + hf * math.tan(alpha), half - ha * math.tan(alpha)
    if tip_half <= 0 or root_half >= pitch / 2:
        raise _fail("these values give pointed or overlapping rack teeth")
    turn = math.pi / 2 - alpha
    rho = min(root_radius * gear_module, 0.9 * (pitch / 2 - root_half) / math.tan(turn / 2))
    cut = rho * math.tan(turn / 2)
    up = FreeCAD.Vector(math.sin(alpha), math.cos(alpha), 0)
    down = FreeCAD.Vector(math.sin(alpha), -math.cos(alpha), 0)

    def point(x, y):
        return FreeCAD.Vector(x, y, 0)

    def fillet(corner, before, after):
        start, end = corner - before * cut, corner + after * cut
        middle = (start + end) * 0.5
        # the arc bulges towards the corner
        bisector = corner - middle
        centre_distance = rho / math.cos(turn / 2)
        bisector.normalize()
        centre = corner - bisector * centre_distance
        return Part.Arc(start, centre + bisector * rho, end).toShape(), start, end

    edges, here = [], point(0, -hf)
    for k in range(count):
        centre = (k + 0.5) * pitch
        left, right = point(centre - root_half, -hf), point(centre + root_half, -hf)
        arc_left, start, end = fillet(left, point(1, 0), up)
        tip_left, tip_right = point(centre - tip_half, ha), point(centre + tip_half, ha)
        arc_right, start2, end2 = fillet(right, down, point(1, 0))
        if (start - here).Length > 1e-7:
            edges.append(Part.makeLine(here, start))
        edges += [arc_left, Part.makeLine(end, tip_left), Part.makeLine(tip_left, tip_right),
                  Part.makeLine(tip_right, start2), arc_right]
        here = end2
    length = count * pitch
    bottom = -hf - base_height
    if length - here.x > 1e-7:
        edges.append(Part.makeLine(here, point(length, -hf)))
        here = point(length, -hf)
    edges += [Part.makeLine(here, point(here.x, bottom)), Part.makeLine(point(here.x, bottom), point(0, bottom)),
              Part.makeLine(point(0, bottom), point(0, -hf))]
    face = Part.Face(Part.Wire(edges))
    # seen from a pinion above the rack, a rack of helix angle +b meshes with a pinion of -b (as two gears do)
    shape = face.extrude(FreeCAD.Vector(-width * math.tan(beta), 0, width))
    data = {"module": gear_module, "teeth": count, "pitch": pitch, "length": length, "tooth_height": ha + hf,
            "pitch_line_height_above_bottom": hf + base_height, "helix_angle": helix_angle, "warnings": []}
    return shape, data


def _place(position, direction, angle=0.0):
    axis = FreeCAD.Vector(*(direction or [0, 0, 1]))
    if axis.Length < 1e-9:
        raise _fail("direction must not be zero")
    rotation = FreeCAD.Rotation(_Z, axis).multiply(FreeCAD.Rotation(_Z, angle))
    return FreeCAD.Placement(FreeCAD.Vector(*(position or [0, 0, 0])), rotation)


def _new_feature(doc, name, label, shape, arguments, data, placement):
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    obj.Label = label
    obj.addProperty("App::PropertyString", _PROPERTY, "Gear")
    obj.MCPGear = json.dumps(data)
    obj.setEditorMode(_PROPERTY, 1)
    obj.Placement = placement
    recipes.record(obj, "gear", arguments)
    return obj


def create_gear(module: float = None, teeth: int = None, kind: str = "external", width: float = None,
                pressure_angle: float = 20.0, helix_angle: float = 0.0, profile_shift: float = 0.0, backlash: float = 0.0,
                double_helical: bool = False, clearance: float = 0.25, root_radius: float = 0.38, bore_diameter: float = None,
                keyway: bool = False, hub_diameter: float = None, hub_length: float = None, rim_thickness: float = None,
                base_height: float = None, tip_shortening: float = 0.0, position: list = None, direction: list = None,
                rotation: float = 0.0, name: str = None, doc_name: str = None) -> dict:
    """One gear, ring gear or rack as a single solid; position is the centre of the face at z = 0, the axis is direction."""
    doc = _get_doc(doc_name)
    if kind not in ("external", "internal", "rack"):
        raise _fail("kind must be external, internal or rack")
    _number(module, "module", 0.2, 50)
    if not isinstance(teeth, int) or isinstance(teeth, bool) or not 1 <= teeth <= 400:
        raise _fail("teeth must be 1..400")
    width = _number(10 * module if width is None else width, "width", 0.2, 2000)
    backlash = _number(backlash, "backlash", 0, module)
    arguments = dict(module=module, teeth=teeth, kind=kind, width=width, pressure_angle=pressure_angle,
                     helix_angle=helix_angle, profile_shift=profile_shift, backlash=backlash, double_helical=double_helical,
                     clearance=clearance, root_radius=root_radius, bore_diameter=bore_diameter, keyway=keyway,
                     hub_diameter=hub_diameter, hub_length=hub_length, rim_thickness=rim_thickness,
                     base_height=base_height, tip_shortening=tip_shortening, position=position, direction=direction,
                     rotation=rotation)
    extra = {}
    if kind == "rack":
        if profile_shift or double_helical or bore_diameter or keyway or hub_diameter or hub_length or rim_thickness:
            raise _fail("a rack takes no profile_shift, double_helical, bore, keyway, hub or rim")
        base = _number(2 * module if base_height is None else base_height, "base_height", 0.5, 500)
        shape, data = _rack_shape(module, teeth, width, pressure_angle, helix_angle, backlash, base, root_radius, clearance)
        label = f"Rack m{module:g} z{teeth} (gear rack)"
    else:
        if base_height:
            raise _fail("base_height belongs to a rack")
        if double_helical and not helix_angle:
            raise _fail("double_helical needs a helix_angle")
        gear = _math(gear_math.Gear, module, teeth, pressure_angle, helix_angle, profile_shift, backlash, clearance,
                     1.0, root_radius, kind == "internal", tip_shortening)
        data = _math(gear.data)
        toothed = _toothed(gear, width, double_helical)
        if kind == "internal":
            if bore_diameter or keyway or hub_diameter or hub_length:
                raise _fail("an internal gear takes no bore or hub; use rim_thickness")
            rim = _number(2 * module if rim_thickness is None else rim_thickness, "rim_thickness", 0.2 * module, 1000)
            data["outer_diameter"] = round(2 * (gear.rf + rim), 5)
            shape = Part.makeCylinder(gear.rf + rim, width).cut(toothed)
        else:
            if rim_thickness:
                raise _fail("rim_thickness belongs to an internal gear")
            shape, extra = _bore_and_hub(toothed, width, gear.rf, module, bore_diameter, keyway, hub_diameter, hub_length)
        label = f"{'Ring gear' if kind == 'internal' else 'Gear'} m{module:g} z{teeth} (involute)"
    solid = _one_solid(shape, f"{kind} gear m{module:g} z{teeth}")
    data.update(extra)
    data.update(kind=kind, width=width, double_helical=double_helical, auto_label=label)
    warnings = data.pop("warnings", [])
    obj = _new_feature(doc, "Rack" if kind == "rack" else "Gear", name or label, solid, arguments, data,
                       _place(position, direction, rotation))
    doc.recompute()
    result = _shape_result(obj)
    result.update(gear=data, warnings=warnings)
    return result


def create_pair(module: float = None, teeth1: int = None, teeth2: int = None, width: float = None,
                pressure_angle: float = 20.0, helix_angle: float = 0.0, profile_shift1: float = None,
                profile_shift2: float = None, centre_distance: float = None, backlash: float = 0.0, internal: bool = False,
                bore1: float = None, bore2: float = None, keyway: bool = False, rim_thickness: float = None,
                position: list = None, name: str = None, doc_name: str = None) -> dict:
    """Two meshing gears with parallel axes along +Z: gear 1 at position, gear 2 towards +X, teeth phased to mesh."""
    doc = _get_doc(doc_name)
    first, second, mesh = _math(gear_math.pair, module, teeth1, teeth2, pressure_angle, helix_angle, profile_shift1,
                                profile_shift2, centre_distance, backlash, internal)
    origin = FreeCAD.Vector(*(position or [0, 0, 0]))
    a = mesh["centre_distance"]
    common = dict(module=module, width=width, pressure_angle=pressure_angle, tip_shortening=mesh["tip_shortening"],
                  backlash=backlash / 2, doc_name=doc.Name)
    prefix = f"{name} " if name else ""
    one = create_gear(**dict(common, teeth=teeth1, helix_angle=helix_angle, profile_shift=first.x,
                                        bore_diameter=bore1, keyway=keyway and bool(bore1), position=list(origin),
                                        name=f"{prefix}pinion z{teeth1} (gear)"))
    if internal:
        if bore2:
            raise _fail("the ring gear takes no bore2")
        common["tip_shortening"] = mesh["tip_shortening_ring"]
        two = create_gear(**dict(common, teeth=teeth2, kind="internal", helix_angle=helix_angle,
                                            rim_thickness=rim_thickness, position=list(origin - FreeCAD.Vector(a, 0, 0)),
                                            name=f"{prefix}ring z{teeth2} (gear)"))
    else:
        two = create_gear(**dict(common, teeth=teeth2, helix_angle=-helix_angle, profile_shift=second.x,
                                            bore_diameter=bore2, keyway=keyway and bool(bore2),
                                            position=list(origin + FreeCAD.Vector(a, 0, 0)),
                                            rotation=180 - 180 / teeth2, name=f"{prefix}wheel z{teeth2} (gear)"))
    mesh = {key: round(value, 5) if isinstance(value, float) else value for key, value in mesh.items()}
    face = width or 10 * module
    mesh["overlap_ratio"] = round(gear_math.overlap_ratio(module, helix_angle, face), 4)
    warnings = mesh.pop("warnings") + one["warnings"] + two["warnings"]
    if mesh["transverse_contact_ratio"] < 1.2:
        warnings.append(f"Low contact ratio {mesh['transverse_contact_ratio']:.2f}; aim for 1.2 or more.")
    return {"name": one["name"], "gear1": one["name"], "gear2": two["name"], "mesh": mesh,
            "gears": [one["gear"], two["gear"]], "warnings": warnings}


def create_planetary(module: float = None, sun_teeth: int = None, planet_teeth: int = None, planets: int = 3,
                     width: float = None, pressure_angle: float = 20.0, helix_angle: float = 0.0, backlash: float = 0.0,
                     sun_bore: float = None, planet_bore: float = None, rim_thickness: float = None, position: list = None,
                     doc_name: str = None) -> dict:
    """Sun, equally spaced planets and ring gear (teeth = sun + 2 planet), axes along +Z, phased to mesh."""
    doc = _get_doc(doc_name)
    if not isinstance(planets, int) or not 1 <= planets <= 12:
        raise _fail("planets must be 1..12")
    ring_teeth = sun_teeth + 2 * planet_teeth
    if (sun_teeth + ring_teeth) % planets:
        possible = [n for n in range(2, 7) if not (sun_teeth + ring_teeth) % n]
        raise _fail(f"{planets} planets cannot be spaced equally: (sun + ring) = {sun_teeth + ring_teeth} is not divisible by "
                    f"it; possible here: {possible or 'none, change a tooth number'}")
    sun, planet, mesh = _math(gear_math.pair, module, sun_teeth, planet_teeth, pressure_angle, helix_angle, 0, 0, None,
                              backlash, False)
    a = mesh["centre_distance"]
    if planets > 1 and 2 * a * math.sin(math.pi / planets) <= 2 * planet.ra + 0.5:
        raise _fail("neighbouring planets would touch: use fewer planets or smaller planets")
    origin = FreeCAD.Vector(*(position or [0, 0, 0]))
    common = dict(module=module, width=width, pressure_angle=pressure_angle, backlash=backlash / 2, doc_name=doc.Name)
    made = [create_gear(**common, teeth=sun_teeth, helix_angle=helix_angle, bore_diameter=sun_bore, position=list(origin),
                        name=f"Sun z{sun_teeth} (gear)")]
    phases = []
    for i in range(planets):
        theta = 2 * math.pi * i / planets
        sun_phase = (theta * sun_teeth / (2 * math.pi)) % 1.0
        share = (0.5 - sun_phase) % 1.0
        angle = math.degrees(theta + math.pi - share * 2 * math.pi / planet_teeth)
        centre = origin + FreeCAD.Vector(a * math.cos(theta), a * math.sin(theta), 0)
        made.append(create_gear(**common, teeth=planet_teeth, helix_angle=-helix_angle, bore_diameter=planet_bore,
                                position=list(centre), rotation=angle, name=f"Planet {i + 1} z{planet_teeth} (gear)"))
        inner = ((theta - math.radians(angle)) * planet_teeth / (2 * math.pi)) % 1.0
        phases.append(math.degrees(theta - inner * 2 * math.pi / ring_teeth))
    # the ring shares the planets' hand (internal mesh)
    ring = _math(gear_math.pair, module, planet_teeth, ring_teeth, pressure_angle, helix_angle, None, None, None, backlash, True)[2]
    made.append(create_gear(**common, teeth=ring_teeth, kind="internal", helix_angle=-helix_angle,
                            tip_shortening=ring["tip_shortening_ring"],
                            rim_thickness=rim_thickness, position=list(origin), rotation=phases[0], name=f"Ring z{ring_teeth} (gear)"))
    warnings = [text for item in made for text in item["warnings"]]
    warnings += ring["warnings"]
    return {"name": made[0]["name"], "sun": made[0]["name"], "planets": [item["name"] for item in made[1:-1]],
            "ring": made[-1]["name"], "centre_distance": round(a, 5), "ring_teeth": ring_teeth,
            "ratios": {"ring_fixed_sun_to_carrier": round(1 + ring_teeth / sun_teeth, 5),
                       "carrier_fixed_sun_to_ring": round(-ring_teeth / sun_teeth, 5),
                       "sun_fixed_ring_to_carrier": round(1 + sun_teeth / ring_teeth, 5)},
            "warnings": sorted(set(warnings))}


def _gear_object(doc, obj_name):
    obj = doc.getObject(obj_name) if isinstance(obj_name, str) else None
    if obj is None:
        raise BridgeError("object_not_found", f"Object '{obj_name}' does not exist", [{"document": doc.Name}])
    if _PROPERTY not in obj.PropertiesList or not obj.MCPGear:
        raise BridgeError("precondition_failed", f"'{obj_name}' is not a gear made by this server",
                          [{"document": doc.Name, "object": obj.Name}])
    return obj, json.loads(obj.MCPGear)


def check_pair(gear1_name: str, gear2_name: str, steps: int = 8, doc_name: str = None) -> dict:
    """Do two gears fit together as placed? Data, axes, centre distance, and overlap while both are turned through one pitch."""
    doc = _get_doc(doc_name)
    (first, one), (second, two) = _gear_object(doc, gear1_name), _gear_object(doc, gear2_name)
    if "rack" in (one["kind"], two["kind"]) or (one["kind"] == two["kind"] == "internal"):
        raise _fail("gear_check needs two external gears or one external and one internal gear", doc=doc)
    if two["kind"] != "internal" and one["kind"] == "internal":
        first, one, second, two = second, two, first, one
    if not isinstance(steps, int) or not 1 <= steps <= 48:
        raise _fail("steps must be 1..48")
    internal = two["kind"] == "internal"
    problems, facts = [], {}
    for key, text in (("module", "module"), ("pressure_angle", "pressure angle")):
        if abs(one[key] - two[key]) > 1e-6:
            problems.append(f"Different {text}: {one[key]:g} and {two[key]:g}.")
    expected_helix = one["helix_angle"] if internal else -one["helix_angle"]
    if abs(two["helix_angle"] - expected_helix) > 1e-6:
        problems.append(f"Helix: gear 2 needs {expected_helix:g} degrees, it has {two['helix_angle']:g}.")
    axis1, axis2 = first.Placement.Rotation.multVec(_Z), second.Placement.Rotation.multVec(_Z)
    if axis1.cross(axis2).Length > 1e-6:
        problems.append("The axes are not parallel.")
    offset = second.Placement.Base - first.Placement.Base
    distance = (offset - axis1 * offset.dot(axis1)).Length
    facts["centre_distance"] = round(distance, 5)
    spans = []
    for obj, data in ((first, one), (second, two)):
        start = obj.Placement.Base.dot(axis1)
        end = start + data["width"] * obj.Placement.Rotation.multVec(_Z).dot(axis1)
        spans.append((min(start, end), max(start, end)))
    axial = min(s[1] for s in spans) - max(s[0] for s in spans)
    facts["common_face_width"] = round(max(0.0, axial), 5)
    if axial <= 0:
        problems.append("The tooth faces do not overlap axially.")
    if not problems:
        try:
            _a, _b, mesh = gear_math.pair(one["module"], one["teeth"], two["teeth"], one["pressure_angle"],
                                          one["helix_angle"], one["profile_shift"], two["profile_shift"], None, 0.0, internal)
            facts.update(theoretical_centre_distance=round(mesh["centre_distance"], 5),
                         transverse_contact_ratio=round(mesh["transverse_contact_ratio"], 4),
                         overlap_ratio=round(gear_math.overlap_ratio(one["module"], one["helix_angle"], max(0.0, axial)), 4))
            if distance < mesh["centre_distance"] - 1e-3:
                problems.append(f"Centre distance {distance:.4f} mm is below the theoretical {mesh['centre_distance']:.4f} mm.")
            elif distance > mesh["centre_distance"] + 0.05 * one["module"]:
                problems.append(f"Centre distance {distance:.4f} mm is {distance - mesh['centre_distance']:.3f} mm too large: "
                                "backlash and less overlap.")
            if mesh["transverse_contact_ratio"] < 1.0:
                problems.append("Contact ratio below 1: the drive is not continuous.")
        except gear_math.GearError as error:
            problems.append(str(error))
    # roll both gears through one pitch and look for material of both in the same place, in cross sections
    worst, ratio = 0.0, one["teeth"] / two["teeth"]
    levels = _section_levels((first, one), (second, two), axis1)
    sections = [(_section(first.Shape, axis1, level), _section(second.Shape, axis1, level)) for level in levels]
    for step in range(steps):
        angle = 360.0 / one["teeth"] * step / steps
        for face1, face2 in sections:
            a, b = face1.copy(), face2.copy()
            a.rotate(first.Placement.Base, axis1, angle)  # a point on the axis is enough as centre
            b.rotate(second.Placement.Base, axis1, angle * ratio * (1 if internal else -1))
            worst = max(worst, a.common(b).Area)
    facts["largest_overlap_area_mm2"] = round(worst, 5)
    if worst > 0.002 * one["module"] ** 2:
        problems.append(f"The teeth collide while turning (up to {worst:.3f} mm^2 in the cross section): wrong tooth phase, "
                        "centre distance or undercut.")
    return {"fits": not problems, "problems": problems, **facts}


def _section_levels(first, second, axis):
    """Heights along the axis at which to cut both gears: one for straight teeth, several for slanted ones."""
    spans = []
    for obj, data in (first, second):
        start = obj.Placement.Base.dot(axis)
        end = start + data["width"] * obj.Placement.Rotation.multVec(_Z).dot(axis)
        spans.append((min(start, end), max(start, end)))
    low, high = max(item[0] for item in spans), min(item[1] for item in spans)
    if high <= low:
        low, high = spans[0]
    fractions = (0.2, 0.8) if first[1]["helix_angle"] or second[1]["helix_angle"] else (0.5,)
    return [low + (high - low) * f for f in fractions]


def _section(shape, axis, level):
    wires = shape.slice(axis, level)
    if not wires:
        return Part.Shape()
    # a gear section is one outline plus holes (bore, ring opening); the outline is the largest wire
    face = Part.Face(sorted(wires, key=lambda wire: wire.BoundBox.DiagonalLength, reverse=True))
    # bring all sections to the same plane so that they can be compared
    face.translate(axis * -level)
    return face


def data_table(obj_name: str, sheet_name: str = None, doc_name: str = None) -> dict:
    """A Spreadsheet with the gear data for the drawing (place it with techdraw_create_bom_table)."""
    doc = _get_doc(doc_name)
    obj, data = _gear_object(doc, obj_name)
    labels = [("module", "Normal module m_n", "mm"), ("teeth", "Number of teeth z", ""), ("pressure_angle", "Pressure angle", "deg"),
              ("helix_angle", "Helix angle (+ right)", "deg"), ("profile_shift", "Profile shift x", ""),
              ("pitch_diameter", "Pitch diameter d", "mm"), ("tip_diameter", "Tip diameter d_a", "mm"),
              ("root_diameter", "Root diameter d_f", "mm"), ("base_diameter", "Base diameter d_b", "mm"),
              ("width", "Face width b", "mm"), ("span_teeth", "Teeth spanned k", ""), ("span_measure", "Span measure W_k", "mm"),
              ("ball_diameter", "Ball diameter D_M", "mm"), ("measure_over_balls", "Measure over balls M", "mm"),
              ("length", "Rack length", "mm"), ("pitch", "Transverse pitch", "mm")]
    rows = [("Gear data", "", "")] + [(text, f"{data[key]:g}", unit) for key, text, unit in labels if key in data]
    sheet = doc.addObject("Spreadsheet::Sheet", "GearData")
    sheet.Label = sheet_name or f"{obj.Label} data"
    for row, values in enumerate(rows, 1):
        for column, value in zip("ABC", values):
            if value:
                sheet.set(f"{column}{row}", "'" + value)
    sheet.setColumnWidth("A", 190)
    sheet.setColumnWidth("B", 90)
    sheet.setColumnWidth("C", 50)
    doc.recompute()
    return {"name": sheet.Name, "label": sheet.Label, "type": sheet.TypeId, "cell_range": f"A1:C{len(rows)}",
            "rows": [list(row) for row in rows]}


def _sprocket(chain, teeth):
    if chain not in _CHAINS:
        raise _fail(f"chain must be one of {', '.join(_CHAINS)}")
    if not 9 <= teeth <= 150:
        raise _fail("a sprocket needs 9..150 teeth")
    pitch, roller, inner = _CHAINS[chain]
    pitch_diameter = pitch / math.sin(math.pi / teeth)
    tip = pitch_diameter + (1 - 1.6 / teeth) * pitch - roller
    width = round(0.93 * inner, 2)
    radius, seat = 0.505 * roller, pitch_diameter / 2
    flank = math.radians(22)
    reach = tip / 2 + roller - seat
    gap = Part.makeCylinder(radius, width + 2, FreeCAD.Vector(seat, 0, -1))
    start = FreeCAD.Vector(seat, 0, -1)
    half = radius * math.cos(flank)
    points = [start + FreeCAD.Vector(radius * math.sin(flank), -half, 0),
              start + FreeCAD.Vector(reach, -half - (reach - radius * math.sin(flank)) * math.tan(flank), 0),
              start + FreeCAD.Vector(reach, half + (reach - radius * math.sin(flank)) * math.tan(flank), 0),
              start + FreeCAD.Vector(radius * math.sin(flank), half, 0)]
    gap = gap.fuse(Part.Face(Part.makePolygon(points + points[:1])).extrude(FreeCAD.Vector(0, 0, width + 2)))
    shape = Part.makeCylinder(tip / 2, width)
    tools = []
    for k in range(teeth):
        tool = gap.copy()
        tool.rotate(FreeCAD.Vector(), _Z, 360 * k / teeth)
        tools.append(tool)
    shape = shape.cut(Part.makeCompound(tools)).removeSplitter()
    data = {"chain": chain, "teeth": teeth, "pitch": pitch, "roller_diameter": roller, "pitch_diameter": round(pitch_diameter, 4),
            "tip_diameter": round(tip, 4), "width": width, "root_diameter": round(pitch_diameter - 2 * radius, 4)}
    return shape, data, ["Simplified ISO 606 tooth gap for one chain strand: check before machining a loaded drive."]


def _pulley(profile, teeth, width, flanges):
    if profile not in _BELTS:
        raise _fail(f"profile must be one of {', '.join(_BELTS)}")
    if not 10 <= teeth <= 200:
        raise _fail("a pulley needs 10..200 teeth")
    pitch, differential, radius, depth = _BELTS[profile]
    pitch_diameter = teeth * pitch / math.pi
    outer = pitch_diameter - 2 * differential
    if width is None:
        width = {"gt2": 7.0, "htd3m": 10.0, "htd5m": 16.0}[profile]
    centre = outer / 2 - depth + radius
    groove = Part.makeCylinder(radius, width + 2, FreeCAD.Vector(centre, 0, -1))
    groove = groove.fuse(Part.makeBox(outer / 2 + 1 - centre, 2 * radius, width + 2, FreeCAD.Vector(centre, -radius, -1)))
    tools = []
    for k in range(teeth):
        tool = groove.copy()
        tool.rotate(FreeCAD.Vector(), _Z, 360 * k / teeth)
        tools.append(tool)
    shape = Part.makeCylinder(outer / 2, width).cut(Part.makeCompound(tools))
    if flanges:
        flange = Part.makeCylinder(outer / 2 + 1.5, 1.0, FreeCAD.Vector(0, 0, -1.0))
        shape = shape.fuse([flange, flange.translated(FreeCAD.Vector(0, 0, width + 1.0))])
        shape.translate(FreeCAD.Vector(0, 0, 1.0))
    shape = shape.removeSplitter()
    data = {"profile": profile, "teeth": teeth, "pitch": pitch, "pitch_diameter": round(pitch_diameter, 4),
            "outer_diameter": round(outer, 4), "width": width, "flanges": flanges,
            "root_diameter": round(outer - 2 * depth, 4)}
    return shape, data, ["Approximate groove form (the belt makers' profiles are not published): for printing and layout."]


def _spline(module, teeth, width, hub, outer_diameter, clearance):
    if not 6 <= teeth <= 120:
        raise _fail("a spline needs 6..120 teeth")
    _number(module, "module", 0.25, 10)
    width = _number(20 * module if width is None else width, "width", 0.5, 1000)
    # stub involute teeth, 30 degree pressure angle; the hub is the shaft outline plus clearance
    grow = clearance if hub else 0.0
    gear = _math(gear_math.Gear, module, teeth, 30.0, 0.0, 0.0, -grow, 0.1, 0.5, 0.16, False, -grow / 2)
    curve, involute = _math(gear.flank)
    toothed = _twisted(_outline(teeth, curve, involute), width, gear.r, 0.0)
    data = {"module": module, "teeth": teeth, "pressure_angle": 30.0, "pitch_diameter": round(gear.d, 4),
            "major_diameter": round(2 * gear.ra, 4), "minor_diameter": round(2 * gear.rf, 4), "width": width,
            "member": "hub" if hub else "shaft", "clearance": clearance if hub else 0.0}
    warnings = ["Involute spline with 30 degree flanks, not dimensioned to DIN 5480 or ISO 4156."]
    if not hub:
        return toothed, data, warnings
    outer = _number(2 * gear.ra + 6 * module if outer_diameter is None else outer_diameter, "outer_diameter",
                    2 * gear.ra + module, 2000)
    data["outer_diameter"] = round(outer, 4)
    return Part.makeCylinder(outer / 2, width).cut(toothed), data, warnings


def create_wheel(kind: str, teeth: int = None, chain: str = None, profile: str = None, module: float = None,
                 width: float = None, flanges: bool = True, outer_diameter: float = None, clearance: float = 0.05,
                 bore_diameter: float = None, keyway: bool = False, position: list = None, direction: list = None,
                 name: str = None, doc_name: str = None) -> dict:
    """Chain sprocket, timing belt pulley or involute spline (shaft or hub) as one solid."""
    doc = _get_doc(doc_name)
    if not isinstance(teeth, int) or isinstance(teeth, bool):
        raise _fail("teeth must be a whole number")
    arguments = dict(kind=kind, teeth=teeth, chain=chain, profile=profile, module=module, width=width, flanges=flanges,
                     outer_diameter=outer_diameter, clearance=clearance, bore_diameter=bore_diameter, keyway=keyway,
                     position=position, direction=direction)
    if width is not None:
        width = _number(width, "width", 0.5, 1000)
    if kind == "sprocket":
        shape, data, warnings = _sprocket(chain, teeth)
        label = f"Sprocket {chain} z{teeth}"
    elif kind == "pulley":
        shape, data, warnings = _pulley(profile, teeth, width, flanges)
        label = f"Pulley {profile.upper()} z{teeth}"
    elif kind in ("spline_shaft", "spline_hub"):
        shape, data, warnings = _spline(module, teeth, width, kind == "spline_hub", outer_diameter, clearance)
        label = f"Spline {'hub' if kind == 'spline_hub' else 'shaft'} m{module:g} z{teeth}"
    else:
        raise _fail("kind must be sprocket, pulley, spline_shaft or spline_hub")
    if bore_diameter or keyway:
        if kind == "spline_hub":
            raise _fail("a spline hub already has its bore")
        bore = _number(bore_diameter, "bore_diameter", 0.5, 4000)
        box = shape.BoundBox
        cutter = Part.makeCylinder(bore / 2, box.ZLength + 2, FreeCAD.Vector(0, 0, box.ZMin - 1))
        reach = bore / 2
        if keyway:
            key_width, depth = _keyway(bore)
            reach += depth
            cutter = cutter.fuse(Part.makeBox(reach, key_width, box.ZLength + 2, FreeCAD.Vector(0, -key_width / 2, box.ZMin - 1)))
            data["keyway"] = {"width": key_width, "depth": depth, "standard": "DIN 6885-1"}
        root = data.get("root_diameter", data.get("minor_diameter"))
        if reach >= root / 2 - 0.5:
            raise _fail(f"the bore is too large for the root diameter {root:g} mm")
        shape = shape.cut(cutter)
    solid = _one_solid(shape, label)
    data.update(kind=kind, auto_label=f"{label} (wheel)")
    label = data["auto_label"]
    obj = doc.addObject("Part::Feature", "Wheel")
    obj.Shape = solid
    obj.Label = name or label
    obj.addProperty("App::PropertyString", _PROPERTY, "Gear")
    obj.MCPGear = json.dumps(data)
    obj.setEditorMode(_PROPERTY, 1)
    obj.Placement = _place(position, direction)
    recipes.record(obj, "gear_wheel", arguments)
    doc.recompute()
    result = _shape_result(obj)
    result.update(wheel=data, warnings=warnings)
    return result


def design(module: float = None, teeth1: int = None, teeth2: int = None, pressure_angle: float = 20.0,
           helix_angle: float = 0.0, profile_shift1: float = None, profile_shift2: float = None,
           centre_distance: float = None, backlash: float = 0.0, internal: bool = False, width: float = None,
           torque_nm: float = None, speed_rpm: float = None, material1: str = "16MnCr5_case_hardened",
           material2: str = "16MnCr5_case_hardened", load_factor: float = 1.5) -> dict:
    """Calculate a single gear or a pair without touching a document."""
    _number(module, "module", 0.2, 50)
    if teeth2 is None:
        if any(value is not None for value in (centre_distance, torque_nm, profile_shift2, speed_rpm)) or internal:
            raise _fail("centre_distance, torque_nm, speed_rpm, profile_shift2 and internal belong to a pair: give teeth2")
        gear = _math(gear_math.Gear, module, teeth1, pressure_angle, helix_angle, profile_shift1 or 0.0, backlash)
        return {"gears": [_math(gear.data)], "minimum_profile_shift_without_undercut": round(gear.minimum_shift(), 4),
                "warnings": []}
    first, second, mesh = _math(gear_math.pair, module, teeth1, teeth2, pressure_angle, helix_angle, profile_shift1,
                                profile_shift2, centre_distance, backlash, internal)
    gears = [_math(first.data), _math(second.data)]
    face = _number(10 * module if width is None else width, "width", 0.2, 2000)
    warnings = mesh.pop("warnings") + gears[0].pop("warnings") + gears[1].pop("warnings")
    if mesh["transverse_contact_ratio"] < 1.2:
        warnings.append(f"Low contact ratio {mesh['transverse_contact_ratio']:.2f}; aim for 1.2 or more.")
    result = {"mesh": {k: round(v, 5) if isinstance(v, float) else v for k, v in mesh.items()}, "gears": gears,
              "warnings": warnings}
    result["mesh"]["overlap_ratio"] = round(gear_math.overlap_ratio(module, helix_angle, face), 4)
    if speed_rpm is not None:
        speed = _number(speed_rpm, "speed_rpm", 0, 1e6)
        diameter = 2 * mesh["centre_distance"] * teeth1 / (teeth2 - teeth1 if internal else teeth1 + teeth2)
        result["mesh"].update(output_speed_rpm=round(speed * teeth1 / teeth2, 4),
                              pitch_line_speed_m_s=round(math.pi * diameter * speed / 60000, 3))
    if torque_nm is not None:
        torque = _number(torque_nm, "torque_nm", 0, 1e7)
        result["mesh"]["output_torque_nm"] = round(torque * teeth2 / teeth1, 4)
        if internal:
            result["mesh"]["tooth_forces_N"] = {k: round(v, 1) for k, v in gear_math.forces(torque, first).items()}
        elif torque > 0:
            result["strength"] = _math(gear_math.strength, first, second, mesh, torque, face, material1, material2,
                                       _number(load_factor, "load_factor", 1, 10))
            for item in result["strength"]["gears"]:
                if item["root_safety"] < 1.4 or item["flank_safety"] < 1.1:
                    warnings.append(f"Gear with {item['teeth']} teeth: estimated safety is low (root {item['root_safety']}, "
                                    f"flank {item['flank_safety']}).")
    return result
