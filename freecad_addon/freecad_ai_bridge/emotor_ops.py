"""Electric motor outlines, matching mounts and shaft couplings (toolset "emotor").

Flange dimensions are the common NEMA stepper sizes and IEC 60072 flange motors as listed in public catalogs; motor
bodies are simplified envelopes. Check the data sheet of the motor that is bought.
"""

import math

import FreeCAD
import Part

from freecad_ai_bridge.mech_support import ORIGIN, Z, fail, feature, number, one_solid, placement
from freecad_ai_bridge.part_support import _get_doc, _shape_result

# NEMA: frame, hole square, hole diameter, thread, pilot diameter, pilot height, shaft diameter, shaft length, body length
NEMA = {"NEMA14": (35.2, 26.0, 3.0, "M3", 22.0, 2.0, 5.0, 22.0, 34.0), "NEMA17": (42.3, 31.0, 3.0, "M3", 22.0, 2.0, 5.0, 24.0, 40.0),
        "NEMA23": (56.4, 47.14, 5.0, "clearance", 38.1, 1.6, 6.35, 21.0, 56.0),
        "NEMA34": (86.0, 69.58, 6.5, "clearance", 73.0, 2.0, 14.0, 37.0, 98.0)}
# IEC: shaft diameter, shaft length, key width, body diameter, body length, B5 (M, N, P, S), B14 (M, N, P, S)
IEC = {"IEC56": (9, 20, 3, 110, 170, (100, 80, 120, 7), (65, 50, 80, 5)),
       "IEC63": (11, 23, 4, 123, 190, (115, 95, 140, 10), (75, 60, 90, 5)),
       "IEC71": (14, 30, 5, 140, 215, (130, 110, 160, 10), (85, 70, 105, 6)),
       "IEC80": (19, 40, 6, 157, 240, (165, 130, 200, 12), (100, 80, 120, 6))}
SIZES = tuple(NEMA) + tuple(IEC)


def _interface(size, flange):
    """Everything a mount has to match."""
    if size in NEMA:
        if flange not in (None, "face"):
            raise fail("a NEMA motor has one face flange: leave flange out")
        frame, square, hole, thread, pilot, pilot_height, shaft, shaft_length, body = NEMA[size]
        half = square / 2
        return {"size": size, "flange": "face", "outline": frame, "holes": [(x, y) for x in (-half, half) for y in (-half, half)],
                "hole_diameter": hole, "screw": "M3" if size in ("NEMA14", "NEMA17") else ("M5" if size == "NEMA23" else "M6"),
                "pilot_diameter": pilot, "pilot_height": pilot_height, "shaft_diameter": shaft, "shaft_length": shaft_length,
                "body_length": body, "key_width": 0}
    if size not in IEC:
        raise fail(f"size must be one of {', '.join(SIZES)}")
    flange = flange or "B5"
    if flange not in ("B5", "B14"):
        raise fail("an IEC motor takes flange B5 or B14")
    shaft, shaft_length, key, body_diameter, body, b5, b14 = IEC[size]
    circle, pilot, outer, screw = b5 if flange == "B5" else b14
    offset = circle / 2 * math.sqrt(0.5)
    return {"size": size, "flange": flange, "outline": outer, "body_diameter": body_diameter,
            "holes": [(x, y) for x in (-offset, offset) for y in (-offset, offset)], "bolt_circle": circle,
            "hole_diameter": screw if flange == "B5" else screw + 0.5,
            "screw": {7: "M6", 10: "M8", 12: "M10"}[screw] if flange == "B5" else f"M{screw}",
            "pilot_diameter": pilot, "pilot_height": 3.0, "shaft_diameter": shaft, "shaft_length": shaft_length,
            "body_length": body, "key_width": key}


def motor_data(size: str = None, flange: str = None) -> dict:
    """Interface dimensions of a motor size."""
    data = _interface(size, flange)
    data["holes"] = [[round(x, 3), round(y, 3)] for x, y in data["holes"]]
    return data


def _box(width, height, depth, z=0.0, x=0.0, y=0.0):
    return Part.makeBox(width, height, depth, FreeCAD.Vector(x - width / 2, y - height / 2, z))


def _cylinder(diameter, z0, z1, x=0.0, y=0.0):
    return Part.makeCylinder(diameter / 2, z1 - z0, FreeCAD.Vector(x, y, z0))


def create_motor(size: str = None, flange: str = None, body_length: float = None, position: list = None,
                 direction: list = None, name: str = None, doc_name: str = None) -> dict:
    """The motor: its flange face lies in z = 0, the shaft points along +Z, the body lies below."""
    doc = _get_doc(doc_name)
    data = _interface(size, flange)
    length = data["body_length"] if body_length is None else number(body_length, "body_length", 10, 1000)
    if size in NEMA:
        solid = _box(data["outline"], data["outline"], length, -length)
        edge = data["outline"] / 2 - 4
        corners = [_box(8, 8, length, -length, x, y).rotated(FreeCAD.Vector(x, y, 0), Z, 45)
                   for x in (-edge - 5.5, edge + 5.5) for y in (-edge - 5.5, edge + 5.5)]
        solid = solid.cut(Part.makeCompound(corners))
        depth = 4.5 if data["hole_diameter"] <= 3 else length + 1
        for x, y in data["holes"]:
            solid = solid.cut(_cylinder(data["hole_diameter"] * (0.9 if depth < length else 1), -depth, 1, x, y))
    else:
        plate = _cylinder(data["outline"], -10, 0)
        solid = plate.fuse(_cylinder(data["body_diameter"], -length, -8))
        for x, y in data["holes"]:
            solid = solid.cut(_cylinder(data["hole_diameter"], -11, 1, x, y))
    solid = solid.fuse(_cylinder(data["pilot_diameter"], 0, data["pilot_height"]))
    shaft = _cylinder(data["shaft_diameter"], 0, data["shaft_length"])
    if data["key_width"]:
        width = data["key_width"]
        depth = width * 0.6
        slot = _box(depth + 1, width, data["shaft_length"] * 0.8 + 1, data["shaft_length"] * 0.2,
                    data["shaft_diameter"] / 2 - depth + (depth + 1) / 2, 0)
        shaft = shaft.cut(slot)
    else:
        flat = data["shaft_diameter"] / 2 - 0.45
        shaft = shaft.cut(_box(2, data["shaft_diameter"], data["shaft_length"], 4, flat + 1, 0))
    solid = one_solid(solid.fuse(shaft).removeSplitter(), f"the {size} motor")
    label = f"Motor {size} {data['flange']}"
    stored = {"kind": "motor", "size": size, "flange": data["flange"], "auto_label": label}
    obj = feature(doc, "Motor", name or label, solid, stored, placement(position, direction),
                  ("emotor_ops", "create_motor", dict(size=size, flange=flange, body_length=body_length, position=position,
                                                      direction=direction), ("size", "flange", "body_length")))
    doc.recompute()
    result = _shape_result(obj)
    result.update(interface=motor_data(size, data["flange"]), warnings=[])
    return result


def create_mount(size: str = None, flange: str = None, style: str = "plate", thickness: float = 6.0, slot_travel: float = 0.0,
                 axis_height: float = None, position: list = None, direction: list = None, name: str = None,
                 doc_name: str = None) -> dict:
    """A plate or an angle bracket that takes the motor; its motor side lies in z = 0 and the motor sits below it."""
    doc = _get_doc(doc_name)
    data = _interface(size, flange)
    if style not in ("plate", "bracket"):
        raise fail("style must be plate or bracket")
    thickness = number(thickness, "thickness", max(2.0, data["pilot_height"] + 0.5), 50)
    travel = number(slot_travel, "slot_travel", 0, 100)
    margin = data["hole_diameter"] * 2
    width = data["outline"] + 2 * margin + 0.0
    height = data["outline"] + margin + travel
    plate = _box(width, height, thickness, 0.0, 0.0, travel / 2)

    def slot(diameter, x, y):
        hole = _cylinder(diameter, -1, thickness + 1, x, y)
        if not travel:
            return hole
        return hole.fuse([_cylinder(diameter, -1, thickness + 1, x, y + travel),
                          _box(diameter, travel, thickness + 2, -1, x, y + travel / 2)])

    warnings = []
    plate = plate.cut(slot(data["pilot_diameter"] + 0.4, 0, 0))
    for x, y in data["holes"]:
        plate = plate.cut(slot(data["hole_diameter"] + 0.4, x, y))
    if style == "bracket":
        low = -data["outline"] / 2 - margin / 2
        drop = -low if axis_height is None else number(axis_height, "axis_height", -low, 1000)
        body = data["body_length"] if size in NEMA else data["body_length"] * 0.6
        stretch = drop + low  # the upright reaches further down to the wanted axis height
        if stretch > 0:
            plate = plate.fuse(_box(width, stretch, thickness, 0.0, 0.0, low - stretch / 2))
        foot = Part.makeBox(width, thickness, body, FreeCAD.Vector(-width / 2, -drop - thickness, -body + thickness))
        plate = plate.fuse(foot)
        for x in (-width / 2 + margin, width / 2 - margin):
            for z in (-body * 0.75 + thickness, -body * 0.25 + thickness):
                plate = plate.cut(Part.makeCylinder(data["hole_diameter"] / 2 + 0.2, thickness + 2,
                                                    FreeCAD.Vector(x, -drop - thickness - 1, z), FreeCAD.Vector(0, 1, 0)))
        rib = Part.Face(Part.makePolygon([FreeCAD.Vector(0, -drop, 0), FreeCAD.Vector(0, -drop, -body * 0.8),
                                          FreeCAD.Vector(0, min(-drop + body * 0.8, data["outline"] / 2), 0),
                                          FreeCAD.Vector(0, -drop, 0)])).extrude(FreeCAD.Vector(thickness, 0, 0))
        side = data["outline"] / 2 + margin - thickness
        if size in NEMA:
            for x in (-width / 2, width / 2 - thickness):
                copy = rib.copy()
                copy.translate(FreeCAD.Vector(x, 0, 0))
                plate = plate.fuse(copy)
        else:
            warnings.append(f"The IEC bracket has no ribs (motor body in the way up to {side:.0f} mm): check its stiffness.")
    elif axis_height is not None:
        raise fail("axis_height belongs to a bracket")
    solid = one_solid(plate.removeSplitter(), "the motor mount")
    label = f"Motor {style} {size}"
    stored = {"kind": "motor_mount", "size": size, "auto_label": label, "screw": data["screw"]}
    arguments = dict(size=size, flange=flange, style=style, thickness=thickness, slot_travel=travel, axis_height=axis_height,
                     position=position, direction=direction)
    obj = feature(doc, "MotorMount", name or label, solid, stored, placement(position, direction),
                  ("emotor_ops", "create_mount", arguments, ("size", "flange", "style", "thickness", "slot_travel", "axis_height")))
    doc.recompute()
    result = _shape_result(obj)
    result.update(screw=data["screw"], holes=len(data["holes"]), warnings=warnings)
    return result


def create_coupling(bore1: float = None, bore2: float = None, outer_diameter: float = None, length: float = None,
                    position: list = None, direction: list = None, name: str = None, doc_name: str = None) -> dict:
    """A split clamp coupling between two shafts, one solid with two clamp screws per side."""
    doc = _get_doc(doc_name)
    first = number(bore1, "bore1", 3, 100)
    second = number(bore2, "bore2", 3, 100)
    big = max(first, second)
    outer = number(outer_diameter if outer_diameter is not None else round(big * 2.2 + 8, 1), "outer_diameter", big + 6, 300)
    length = number(length if length is not None else round(big * 2.5 + 10, 1), "length", 10, 400)
    half = length / 2
    solid = _cylinder(outer, 0, length)
    solid = solid.cut(_cylinder(first, -1, half)).cut(_cylinder(second, half, length + 1))
    solid = solid.cut(_box(outer, 1.2, length + 2, -1, outer / 2, 0))  # the clamp slit towards +X
    screw = max(3.0, round(big / 4))
    offset = (big / 2 + outer / 2) / 2
    for z in (length * 0.25, length * 0.75):
        bore = Part.makeCylinder(screw / 2, outer * 2, FreeCAD.Vector(offset, -outer, z), FreeCAD.Vector(0, 1, 0))
        head = Part.makeCylinder(screw * 0.9, outer, FreeCAD.Vector(offset, screw * 0.8, z), FreeCAD.Vector(0, 1, 0))
        solid = solid.cut(bore).cut(head)
    solid = one_solid(solid, "the coupling")
    label = f"Clamp coupling {first:g}/{second:g}"
    stored = {"kind": "coupling", "auto_label": label}
    arguments = dict(bore1=bore1, bore2=bore2, outer_diameter=outer_diameter, length=length, position=position, direction=direction)
    obj = feature(doc, "Coupling", name or label, solid, stored, placement(position, direction),
                  ("emotor_ops", "create_coupling", arguments, ("bore1", "bore2", "outer_diameter", "length")))
    doc.recompute()
    result = _shape_result(obj)
    result.update(outer_diameter=outer, length=length, clamp_screw=f"M{screw:g}", warnings=[])
    return result
