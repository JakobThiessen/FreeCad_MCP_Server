"""Seat and ball valves as separate solids that can be opened and closed (toolset "valve")."""

import math

import FreeCAD
import Part

from freecad_ai_bridge import spring_ops, valve_math
from freecad_ai_bridge.mech_support import ORIGIN, Z, calculate, fail, feature, lookup, number, one_solid, placement, update
from freecad_ai_bridge.part_support import _get_doc, _shape_result

_X = FreeCAD.Vector(1, 0, 0)


def design(kind: str = "poppet", dn: int = None, opening: float = 1.0, pressure_drop: float = None,
           density: float = 1000.0, closing_pressure: float = None, flow_m3h: float = None) -> dict:
    return calculate(valve_math.design, kind, dn, opening, pressure_drop, density, closing_pressure, flow_m3h)


def _cylinder(radius, z0, z1, base=ORIGIN):
    return Part.makeCylinder(radius, z1 - z0, FreeCAD.Vector(base.x, base.y, z0))


def _poppet_parts(sizes):
    d, c = sizes["seat_diameter"], sizes["seat_width"]
    seat, top = sizes["seat_height"], sizes["body_height"]
    chamber, outer = sizes["chamber_radius"], sizes["body_radius"]
    cap_bottom = top - sizes["cap_depth"]
    stem = sizes["stem_diameter"] / 2

    body = _cylinder(outer, 0, top)
    body = body.cut(_cylinder(d / 2, -1, seat))
    body = body.cut(Part.makeCone(d / 2, d / 2 + c, c, FreeCAD.Vector(0, 0, seat - c)))
    body = body.cut(_cylinder(chamber, seat, top + 1))
    outlet = Part.makeCylinder(d / 2, outer + 2, FreeCAD.Vector(0, 0, sizes["outlet_height"]), _X)
    body = body.cut(outlet)

    cap = _cylinder(chamber, cap_bottom, top).fuse(_cylinder(outer, top, top + 0.5 * sizes["cap_depth"]))
    cap = cap.cut(_cylinder(stem + 0.1, cap_bottom - 1, top + sizes["cap_depth"] + 1))

    low, cone_low = seat - 1.5 * c, d / 2 - 0.5 * c
    poppet = Part.makeCone(cone_low, d / 2 + c, 1.5 * c, FreeCAD.Vector(0, 0, low))
    poppet = poppet.fuse(_cylinder(d / 2 + c, seat, seat + sizes["disc_height"]))
    poppet = poppet.fuse(_cylinder(stem, seat + sizes["disc_height"], top + sizes["cap_depth"] + sizes["maximum_lift"] + 2))
    return body.removeSplitter(), cap.removeSplitter(), poppet.removeSplitter()


def _ball_parts(dn, angle):
    r, ball = dn / 2, valve_math.ball_radius(dn)
    length, outer = round(3.2 * dn + 20, 2), round(ball + 0.2 * dn + 4, 2)
    stem = max(3.0, 0.2 * dn)
    stem_top = outer + 0.6 * dn + 8

    body = Part.makeCylinder(outer, length, FreeCAD.Vector(-length / 2, 0, 0), _X)
    body = body.cut(Part.makeCylinder(r, length + 2, FreeCAD.Vector(-length / 2 - 1, 0, 0), _X))
    body = body.cut(Part.makeSphere(ball + 0.1))
    body = body.cut(_cylinder(stem + 0.1, 0, outer + 2))

    trim = 0.82 * ball
    sphere = Part.makeSphere(ball).common(Part.makeBox(2 * trim, 2 * ball, 2 * ball, FreeCAD.Vector(-trim, -ball, -ball)))
    turned = sphere.cut(Part.makeCylinder(r, 2 * ball + 2, FreeCAD.Vector(-ball - 1, 0, 0), _X))
    slot = _cylinder(stem + 0.05, ball - 0.35 * dn, ball + 1)
    turned = turned.cut(slot)
    lever = Part.makeBox(1.8 * dn + 15, 1.6 * stem, 0.8 * stem + 1, FreeCAD.Vector(-0.8 * stem, -0.8 * stem, stem_top))
    handle = _cylinder(stem, ball - 0.35 * dn, stem_top + 0.4 * stem).fuse(lever)
    for part in (turned, handle):
        part.rotate(ORIGIN, Z, angle)
    return body.removeSplitter(), turned.removeSplitter(), handle.removeSplitter(), length


def _spring_shape(data, lift):
    spec = data["spring"]
    return spring_ops._compression(spec["wire_diameter"], spec["mean_diameter"], spec["active_coils"],
                                   spec["installed_length"] - lift, 1)


def _new(doc, base, name, label, shape, data, local=None):
    return feature(doc, name, label, one_solid(shape, label), data, base.multiply(local or FreeCAD.Placement()))


def create_valve(kind: str = "poppet", dn: int = None, opening: float = 0.0, closing_pressure: float = 3.0,
                 position: list = None, direction: list = None, doc_name: str = None) -> dict:
    """A valve as body, moving part(s) and, for a poppet valve, cap and closing spring."""
    doc = _get_doc(doc_name)
    base = placement(position, direction)
    data = calculate(valve_math.design, kind, dn, opening, None, 1000.0, closing_pressure if kind == "poppet" else None)
    warnings = data.pop("warnings")
    parts = {}
    if kind == "poppet":
        sizes = valve_math.dimensions(dn)
        lift = opening * sizes["maximum_lift"]
        body, cap, poppet = _poppet_parts(sizes)
        parts["body"] = _new(doc, base, "ValveBody", f"Valve body DN{dn}", body, {"kind": "valve_part"})
        parts["cap"] = _new(doc, base, "ValveCap", f"Valve cap DN{dn}", cap, {"kind": "valve_part"})
        parts["moving"] = _new(doc, base, "Poppet", f"Poppet DN{dn}", poppet, {"kind": "valve_part"},
                               FreeCAD.Placement(Z * lift, FreeCAD.Rotation()))
        if "spring" in data:
            foot = sizes["seat_height"] + sizes["disc_height"]
            parts["spring"] = _new(doc, base, "ValveSpring", f"Closing spring DN{dn}", _spring_shape(data, lift),
                                   {"kind": "valve_part"}, FreeCAD.Placement(Z * (foot + lift), FreeCAD.Rotation()))
    else:
        body, ball, handle, length = _ball_parts(dn, 90 * (1 - opening))
        data["length"] = length
        parts["body"] = _new(doc, base, "ValveBody", f"Ball valve body DN{dn}", body, {"kind": "valve_part"})
        parts["moving"] = _new(doc, base, "Ball", f"Ball DN{dn}", ball, {"kind": "valve_part"})
        parts["handle"] = _new(doc, base, "Handle", f"Handle DN{dn}", handle, {"kind": "valve_part"})
    names = {key: item.Name for key, item in parts.items()}
    stored = dict(data, kind="valve", valve_kind=kind, parts=names)
    update(parts["body"], stored)
    doc.recompute()
    result = _shape_result(parts["body"])
    result.update(valve=stored, parts=names, overlaps=_overlaps(doc, names), warnings=warnings)
    return result


def _overlaps(doc, names):
    items = [(key, doc.getObject(name)) for key, name in names.items() if doc.getObject(name)]
    found = []
    for index, (first, one) in enumerate(items):
        for second, two in items[index + 1:]:
            volume = one.Shape.common(two.Shape).Volume
            if volume > 0.5:
                found.append({"parts": [first, second], "volume_mm3": round(volume, 1)})
    return found


def set_opening(body_name: str, opening: float, doc_name: str = None) -> dict:
    """Move the poppet (and compress its spring) or turn the ball."""
    doc = _get_doc(doc_name)
    body, data = lookup(doc, body_name, "valve")
    opening = number(opening, "opening", 0, 1)
    names = data["parts"]
    moving = doc.getObject(names["moving"])
    if moving is None:
        raise fail("the moving part of this valve was deleted", "precondition_failed", doc, body)
    base = body.Placement
    if data["valve_kind"] == "poppet":
        sizes = valve_math.dimensions(data["dn"])
        lift = opening * sizes["maximum_lift"]
        moving.Placement = base.multiply(FreeCAD.Placement(Z * lift, FreeCAD.Rotation()))
        spring = doc.getObject(names.get("spring", ""))
        if spring is not None:
            place = spring.Placement
            spring.Shape = one_solid(_spring_shape(data, lift), "the spring")
            foot = sizes["seat_height"] + sizes["disc_height"]
            spring.Placement = base.multiply(FreeCAD.Placement(Z * (foot + lift), FreeCAD.Rotation()))
    else:
        turn = 90 * (data["opening"] - opening)
        for key in ("moving", "handle"):
            item = doc.getObject(names[key])
            local = base.inverse().multiply(item.Placement)
            item.Placement = base.multiply(FreeCAD.Placement(ORIGIN, FreeCAD.Rotation(Z, turn)).multiply(local))
    now = calculate(valve_math.design, data["valve_kind"], data["dn"], opening)
    data.update(opening=opening, free_area_mm2=now["free_area_mm2"], kv_m3_h=now["kv_m3_h"])
    update(body, data)
    doc.recompute()
    return {"name": body.Name, "opening": opening, "free_area_mm2": now["free_area_mm2"], "kv_m3_h": now["kv_m3_h"],
            "overlaps": _overlaps(doc, names), "warnings": []}
