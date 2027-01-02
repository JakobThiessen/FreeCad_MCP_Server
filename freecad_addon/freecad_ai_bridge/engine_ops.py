"""Crank drive and camshaft as solids (toolset "engine"). The calculation is engine_math."""

import math

import FreeCAD
import Part

from freecad_ai_bridge import engine_math
from freecad_ai_bridge.mech_support import ORIGIN, Z, calculate, fail, feature, lookup, number, one_solid, placement, update
from freecad_ai_bridge.part_support import _get_doc, _shape_result

_Y = FreeCAD.Vector(0, 1, 0)


def design(bore: float = None, stroke: float = None, rod_length: float = None, speed_rpm: float = None,
           reciprocating_mass_kg: float = None, gas_pressure_bar: float = None, clearance_volume_cm3: float = None,
           cylinders: int = 1) -> dict:
    return calculate(engine_math.crank_analysis, bore, stroke, rod_length, speed_rpm, reciprocating_mass_kg,
                     gas_pressure_bar, clearance_volume_cm3, cylinders)


def design_cam(base_radius: float = None, lift: float = None, rise_angle: float = None, fall_angle: float = None,
               dwell_angle: float = 0.0, law: str = "cycloidal", roller_radius: float = 8.0, speed_rpm: float = None) -> dict:
    return calculate(engine_math.cam_design, base_radius, lift, rise_angle, fall_angle, dwell_angle, law, roller_radius,
                     speed_rpm)[0]


def check_valves(bore: float = None, stroke: float = None, rod_length: float = None, clearance_mm: float = None,
                 valves: list = None, law: str = "cycloidal") -> dict:
    return calculate(engine_math.valve_clearance, bore, stroke, rod_length, clearance_mm, valves, law)


def _along_y(diameter, y0, y1, x=0.0, z=0.0):
    return Part.makeCylinder(diameter / 2, y1 - y0, FreeCAD.Vector(x, y0, z), _Y)


def _crankshaft(s):
    """At top dead centre: crank pin at +Z, crank axis along Y."""
    r, pin, main, web, width = (s[k] for k in ("crank_radius", "pin_diameter", "main_diameter", "web_thickness", "rod_width"))
    inner = width / 2 + 0.5
    solid = _along_y(pin, -inner - 0.01, inner + 0.01, 0, r)
    # the counterweight swings up under the piston at bottom dead centre
    room = s["rod_length"] - r - (s["piston_height"] - s["compression_height"]) - 2
    weight = min(r + pin / 2, room, s["bore"] / 2 - 2)
    for sign in (-1, 1):
        y0, y1 = sorted((sign * inner, sign * (inner + web)))
        arm = Part.makeBox(pin * 1.3, web, r, FreeCAD.Vector(-pin * 0.65, y0, 0))
        cheek = arm.fuse([_along_y(pin * 1.3, y0, y1, 0, r), _along_y(main * 1.25, y0, y1)])
        if weight > main * 0.7:
            half = _along_y(2 * weight, y0, y1).common(
                Part.makeBox(2 * weight, web, weight, FreeCAD.Vector(-weight, y0, -weight)))
            cheek = cheek.fuse(half)
        journal = _along_y(main, *sorted((sign * (inner + web - 0.01), sign * (inner + web + 0.3 * s["bore"]))))
        solid = solid.fuse([cheek, journal])
    return solid.removeSplitter()


def _rod(s):
    """Big end at the origin, small end at +Z, in the plane of motion."""
    pin, wrist, width, length = s["pin_diameter"], s["wrist_diameter"], s["rod_width"], s["rod_length"]
    big, small = pin * 1.4, wrist * 1.5
    shank = Part.makeBox(wrist * 0.9, width * 0.6, length, FreeCAD.Vector(-wrist * 0.45, -width * 0.3, 0))
    solid = _along_y(big, -width / 2, width / 2).fuse([_along_y(small, -width / 2, width / 2, 0, length), shank])
    solid = solid.cut(_along_y(pin + 0.05, -width, width)).cut(_along_y(wrist + 0.03, -width, width, 0, length))
    return solid.removeSplitter()


def _piston(s):
    """Wrist pin axis through the origin, crown at +Z."""
    bore, height, crown, wrist, width = (s[k] for k in ("bore", "piston_height", "compression_height", "wrist_diameter",
                                                        "rod_width"))
    radius, low = bore / 2 - 0.05, crown - height
    solid = Part.makeCylinder(radius, height, FreeCAD.Vector(0, 0, low))
    inner = Part.makeCylinder(bore * 0.40, crown - 0.14 * bore - low + 1, FreeCAD.Vector(0, 0, low - 1))
    solid = solid.cut(inner)
    for sign in (-1, 1):  # pin bosses beside the rod
        y0, y1 = sorted((sign * (width / 2 + 0.5), sign * bore * 0.42))
        boss = _along_y(wrist * 1.6, y0, y1).common(Part.makeCylinder(radius, height, FreeCAD.Vector(0, 0, low)))
        stem = Part.makeBox(wrist * 1.2, y1 - y0, crown - 0.13 * bore, FreeCAD.Vector(-wrist * 0.6, y0, 0))
        solid = solid.fuse([boss, stem.common(Part.makeCylinder(radius, height, FreeCAD.Vector(0, 0, low)))])
    solid = solid.cut(_along_y(wrist + 0.02, -bore, bore))
    for k in (1, 2, 3):  # ring grooves
        z = crown - 0.05 * bore - k * 0.05 * bore
        ring = Part.makeCylinder(radius + 1, 0.022 * bore, FreeCAD.Vector(0, 0, z))
        solid = solid.cut(ring.cut(Part.makeCylinder(radius - 0.035 * bore, 0.022 * bore, FreeCAD.Vector(0, 0, z))))
    return solid.removeSplitter()


def _pose(angle, s):
    """Placements of crankshaft, rod and piston (with its pin) at a crank angle."""
    r, length = s["crank_radius"], s["rod_length"]
    a = math.radians(angle)
    pin = FreeCAD.Vector(r * math.sin(a), 0, r * math.cos(a))
    height = r * math.cos(a) + math.sqrt(length ** 2 - (r * math.sin(a)) ** 2)
    lean = math.degrees(math.atan2(-pin.x, height - pin.z))
    top = FreeCAD.Placement(FreeCAD.Vector(0, 0, height), FreeCAD.Rotation())
    return {"crankshaft": FreeCAD.Placement(ORIGIN, FreeCAD.Rotation(_Y, angle)),
            "rod": FreeCAD.Placement(pin, FreeCAD.Rotation(_Y, lean)), "piston": top, "wrist_pin": top}


def create_crank(bore: float = None, stroke: float = None, rod_length: float = None, angle: float = 0.0,
                 liner: bool = True, position: list = None, doc_name: str = None) -> dict:
    """Crankshaft, connecting rod, piston, wrist pin and cylinder liner; the cylinder axis is +Z, the crank axis Y."""
    doc = _get_doc(doc_name)
    s = calculate(engine_math.crank_dimensions, bore, stroke, rod_length)
    angle = number(angle, "angle", -720, 720)
    base = placement(position)
    poses = _pose(angle, s)
    shapes = {"crankshaft": _crankshaft(s), "rod": _rod(s), "piston": _piston(s),
              "wrist_pin": _along_y(s["wrist_diameter"], -0.42 * s["bore"], 0.42 * s["bore"]).cut(
                  _along_y(s["wrist_diameter"] * 0.55, -s["bore"], s["bore"]))}
    parts = {}
    for key, shape in shapes.items():
        parts[key] = feature(doc, key.title().replace("_", ""), f"{key.replace('_', ' ').capitalize()} {bore:g}x{stroke:g}",
                             one_solid(shape, key), {"kind": "engine_part"}, base.multiply(poses[key]))
    if liner:
        low = s["rod_length"] - s["crank_radius"] - 0.1 * s["bore"]
        high = s["rod_length"] + s["crank_radius"] + s["compression_height"]
        tube = Part.makeCylinder(bore / 2 + max(3, 0.08 * bore), high - low, FreeCAD.Vector(0, 0, low))
        tube = tube.cut(Part.makeCylinder(bore / 2, high - low, FreeCAD.Vector(0, 0, low)))
        parts["liner"] = feature(doc, "Liner", f"Cylinder liner {bore:g}", one_solid(tube, "the liner"),
                                 {"kind": "engine_part"}, base)
        if parts["liner"].ViewObject:
            parts["liner"].ViewObject.Transparency = 70
    names = {key: item.Name for key, item in parts.items()}
    data = {"kind": "crank", "sizes": s, "angle": angle, "parts": names}
    update(parts["crankshaft"], data)
    parts["crankshaft"].addProperty("App::PropertyString", "MCPBase", "MCP")
    parts["crankshaft"].MCPBase = ",".join(str(v) for v in (*base.Base, *base.Rotation.Q))
    parts["crankshaft"].setEditorMode("MCPBase", 2)
    doc.recompute()
    result = _shape_result(parts["crankshaft"])
    result.update(parts=names, sizes={k: round(v, 3) for k, v in s.items()}, angle=angle,
                  piston_drop=round(engine_math.piston_drop(angle, s["crank_radius"], s["rod_length"]), 4),
                  overlaps=_overlaps(doc, names), warnings=[])
    return result


def _overlaps(doc, names):
    items = [(key, doc.getObject(name)) for key, name in names.items() if doc.getObject(name)]
    found = []
    for index, (first, one) in enumerate(items):
        for second, two in items[index + 1:]:
            if not one.Shape.BoundBox.intersect(two.Shape.BoundBox):
                continue
            volume = one.Shape.common(two.Shape).Volume
            if volume > 0.5:
                found.append({"parts": [first, second], "volume_mm3": round(volume, 1)})
    return found


def set_angle(crank_name: str, angle: float, sweep: bool = False, doc_name: str = None) -> dict:
    """Turn the crank drive to a crank angle; with sweep, first look for collisions over a whole turn."""
    doc = _get_doc(doc_name)
    crank, data = lookup(doc, crank_name, "crank")
    angle = number(angle, "angle", -720, 720)
    s, names = data["sizes"], data["parts"]
    values = [float(v) for v in crank.MCPBase.split(",")]
    base = FreeCAD.Placement(FreeCAD.Vector(*values[:3]), FreeCAD.Rotation(*values[3:]))

    def pose(at):
        for key, local in _pose(at, s).items():
            item = doc.getObject(names[key])
            if item is None:
                raise fail(f"the {key} of this crank drive was deleted", "precondition_failed", doc, crank)
            item.Placement = base.multiply(local)

    collisions = []
    if sweep:
        for at in range(0, 360, 20):
            pose(at)
            collisions += [dict(item, angle=at) for item in _overlaps(doc, names)]
    pose(angle)
    data["angle"] = angle
    update(crank, data)
    doc.recompute()
    result = {"name": crank.Name, "angle": angle,
              "piston_drop": round(engine_math.piston_drop(angle, s["crank_radius"], s["rod_length"]), 4),
              "overlaps": _overlaps(doc, names), "warnings": []}
    if sweep:
        result["collisions_over_a_turn"] = collisions
    return result


def create_camshaft(base_radius: float = None, lift: float = None, rise_angle: float = None, fall_angle: float = None,
                    dwell_angle: float = 0.0, law: str = "cycloidal", roller_radius: float = 8.0, width: float = 10.0,
                    shaft_diameter: float = None, lobes: list = None, position: list = None, direction: list = None,
                    name: str = None, doc_name: str = None) -> dict:
    """A shaft with one disc cam per lobe {position, phase}; the cams are the roller follower profile."""
    doc = _get_doc(doc_name)
    data, points = calculate(engine_math.cam_design, base_radius, lift, rise_angle, fall_angle, dwell_angle, law,
                             roller_radius, None)
    width = number(width, "width", 1, 200)
    shaft = number(1.4 * base_radius if shaft_diameter is None else shaft_diameter, "shaft_diameter", 2, 2 * base_radius)
    lobes = lobes or [{"position": 0.0, "phase": 0.0}]
    curve = Part.BSplineCurve()
    curve.interpolate([FreeCAD.Vector(x, y, 0) for x, y in points[::2]], PeriodicFlag=True)
    face = Part.Face(Part.Wire(curve.toShape()))
    cams, last = [], 0.0
    for number_, lobe in enumerate(lobes, 1):
        at = number(lobe.get("position", 0.0), f"lobe {number_} position", 0, 3000)
        phase = number(lobe.get("phase", 0.0), f"lobe {number_} phase", -360, 360)
        cam = face.extrude(Z * width)
        cam.rotate(ORIGIN, Z, phase)
        cam.translate(Z * at)
        cams.append(cam)
        last = max(last, at + width)
    core = Part.makeCylinder(shaft / 2, last + 20, FreeCAD.Vector(0, 0, -10))
    solid = one_solid(core.fuse(cams).removeSplitter(), "the camshaft")
    label = f"Camshaft {len(lobes)} x lift {lift:g}"
    stored = dict(data, kind="camshaft", auto_label=label)
    stored.pop("warnings", None)
    arguments = dict(base_radius=base_radius, lift=lift, rise_angle=rise_angle, fall_angle=fall_angle,
                     dwell_angle=dwell_angle, law=law, roller_radius=roller_radius, width=width,
                     shaft_diameter=shaft_diameter, lobes=lobes, position=position, direction=direction)
    obj = feature(doc, "Camshaft", name or label, solid, stored, placement(position, direction),
                  ("engine_ops", "create_camshaft", arguments, ("base_radius", "lift", "rise_angle", "fall_angle",
                                                                "dwell_angle", "law", "roller_radius", "width",
                                                                "shaft_diameter", "lobes")))
    doc.recompute()
    result = _shape_result(obj)
    result.update(cam=data, warnings=data["warnings"])
    return result
