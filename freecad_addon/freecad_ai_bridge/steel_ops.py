"""Steel members, bolted plate connections, checks and saw list (toolset "steelwork")."""

import json
import math

import FreeCAD
import Part

from freecad_ai_bridge import steel_math
from freecad_ai_bridge.mech_support import PROPERTY, calculate, fail, feature, lookup, number, one_solid, sheet, update
from freecad_ai_bridge.part_support import _get_doc

V = FreeCAD.Vector


def _face(section):
    """Cross section in the XY plane, centred; X is the width, Y the height."""
    h, b, tw, tf, r = (section[k] for k in ("height", "width", "web", "flange", "radius"))
    family = section["family"]

    def polygon(points):
        vectors = [V(x, y, 0) for x, y in points]
        return Part.Face(Part.makePolygon(vectors + vectors[:1]))

    def rect(w, d):
        return polygon([(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)])

    if family == "CHS":
        outer = Part.Face(Part.Wire(Part.makeCircle(h / 2)))
        return outer.cut(Part.Face(Part.Wire(Part.makeCircle(h / 2 - tw))))
    if family in ("SHS", "RHS"):
        return rect(b, h).cut(rect(b - 2 * tw, h - 2 * tw))
    if family == "FL":
        return rect(b, h)
    if family == "L":
        return polygon([(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, -h / 2 + tw), (-b / 2 + tw, -h / 2 + tw),
                        (-b / 2 + tw, h / 2), (-b / 2, h / 2)])
    if family == "UPN":
        face = rect(b, h).cut(polygon([(-b / 2 + tw, -h / 2 + tf), (b / 2, -h / 2 + tf), (b / 2, h / 2 - tf),
                                       (-b / 2 + tw, h / 2 - tf)]))
        return face.Faces[0]
    face = rect(b, h)
    for side in (1, -1):
        inner, edge, top = side * tw / 2, side * b / 2, h / 2 - tf
        face = face.cut(polygon([(inner, -top), (edge, -top), (edge, top), (inner, top)]))
    if r:
        for sx in (1, -1):
            for sy in (1, -1):
                x, y = sx * tw / 2, sy * (h / 2 - tf)
                square = polygon([(x, y), (x + sx * r, y), (x + sx * r, y - sy * r), (x, y - sy * r)])
                disc = Part.Face(Part.Wire(Part.makeCircle(r, V(x + sx * r, y - sy * r, 0))))
                face = face.fuse(square.cut(disc))
    return face.removeSplitter().Faces[0]


def _half_space(z, tilt, keep_above, size):
    """A large box that removes everything beyond a plane at height z, tilted about the X axis."""
    box = Part.makeBox(size, size, size, V(-size / 2, -size / 2, -size if keep_above else 0))
    box.rotate(V(0, 0, 0), V(1, 0, 0), tilt)
    box.translate(V(0, 0, z))
    return box


def create_profile(profile: str = None, start: list = None, end: list = None, roll: float = 0.0, miter_start: float = 0.0,
                   miter_end: float = 0.0, name: str = None, doc_name: str = None) -> dict:
    """A member from start to end; web upright for horizontal members. Miter angles tilt the saw cut across the height."""
    doc = _get_doc(doc_name)
    section = calculate(steel_math.section, profile)
    if not start or not end or len(start) != 3 or len(end) != 3:
        raise fail("start and end are points [x, y, z]")
    a, b = V(*start), V(*end)
    axis = b - a
    length = axis.Length
    if not 1 <= length <= 30000:
        raise fail("the member must be 1..30000 mm long")
    roll = number(roll, "roll", -360, 360)
    miter_start = number(miter_start, "miter_start", -60, 60)
    miter_end = number(miter_end, "miter_end", -60, 60)
    axis.normalize()
    up = V(0, 1, 0) if abs(axis.z) > 0.999 else V(0, 0, 1)
    height_axis = up - axis * up.dot(axis)
    height_axis.normalize()
    rotation = FreeCAD.Rotation(height_axis.cross(axis), height_axis, axis, "ZXY")
    rotation = FreeCAD.Rotation(axis, roll).multiply(rotation)
    extra = section["height"] * (abs(math.tan(math.radians(miter_start))) + abs(math.tan(math.radians(miter_end)))) / 2 + 1
    body = _face(section).extrude(V(0, 0, length + 2 * extra))
    body.translate(V(0, 0, -extra))
    size = 4 * (length + section["height"] + section["width"])
    body = body.cut(_half_space(0, miter_start, True, size)).cut(_half_space(length, miter_end, False, size))
    volume = body.Volume
    data = {"kind": "steel_member", "profile": section["name"], "section": section, "length": round(length, 1),
            "miter_start": miter_start, "miter_end": miter_end,
            "mass_kg": round(volume * steel_math.DENSITY / 1e9, 3), "paint_m2": round(body.Area / 1e6, 3)}
    obj = feature(doc, "Member", name or section["name"], one_solid(body, section["name"]), data, FreeCAD.Placement(a, rotation))
    doc.recompute()
    return {"name": obj.Name, "profile": section["name"], "length": data["length"], "mass_kg": data["mass_kg"], "warnings": []}


def _pattern(columns, rows, pitch_x, pitch_y):
    return [(round((i - (columns - 1) / 2) * pitch_x, 3), round((j - (rows - 1) / 2) * pitch_y, 3))
            for j in range(rows) for i in range(columns)]


def _plate(doc, label, shape, data, place):
    data = dict(data, kind="steel_plate",
                mass_kg=round(shape.Volume * steel_math.DENSITY / 1e9, 3), paint_m2=round(shape.Area / 1e6, 3))
    return feature(doc, "Plate", label, one_solid(shape, label), data, place)


def connect_end(member_name: str, end: str = "start", kind: str = "base_plate", thickness: float = None, width: float = None,
                height: float = None, bolt: str = "M16", columns: int = 2, rows: int = 2, pitch_x: float = None,
                pitch_y: float = None, doc_name: str = None) -> dict:
    """A base plate (with overhang for anchors) or end plate, welded to one end of a member, with its bolt holes."""
    doc = _get_doc(doc_name)
    member, data = lookup(doc, member_name, "steel_member")
    if end not in ("start", "end") or kind not in ("base_plate", "end_plate"):
        raise fail("end is start or end; kind is base_plate or end_plate")
    if data["miter_start" if end == "start" else "miter_end"]:
        raise fail("a plate needs a square cut at this end", "precondition_failed")
    size = calculate(steel_math.bolt, bolt)
    section = data["section"]
    for value, label in ((columns, "columns"), (rows, "rows")):
        if not isinstance(value, int) or not 1 <= value <= 6:
            raise fail(f"{label} must be 1..6")
    margin = 2 * size["washer"] + 10 if kind == "base_plate" else 20
    thickness = number(thickness if thickness is not None else (20 if kind == "base_plate" else 12), "thickness", 3, 80)
    width = number(width if width is not None else math.ceil((section["width"] + 2 * margin) / 10) * 10, "width", 30, 2000)
    height = number(height if height is not None else math.ceil((section["height"] + 2 * margin) / 10) * 10, "height", 30, 2000)
    edge = math.ceil(1.5 * size["hole"] / 5) * 5
    pitch_x = number(pitch_x if pitch_x is not None else max(0.0, width - 2 * edge) / max(1, columns - 1), "pitch_x", 0, 2000)
    pitch_y = number(pitch_y if pitch_y is not None else max(0.0, height - 2 * edge) / max(1, rows - 1), "pitch_y", 0, 2000)
    holes = _pattern(columns, rows, pitch_x, pitch_y)
    z = -thickness if end == "start" else data["length"]
    shape = Part.makeBox(width, height, thickness, V(-width / 2, -height / 2, z))
    for x, y in holes:
        if abs(x) + size["hole"] / 2 >= width / 2 or abs(y) + size["hole"] / 2 >= height / 2:
            raise fail("the bolt pattern does not fit on the plate")
        shape = shape.cut(Part.makeCylinder(size["hole"] / 2, thickness + 2, V(x, y, z - 1)))
    report = calculate(steel_math.spacing_check, holes, [width, height], thickness, bolt)
    item = {"member": member.Name, "end": end, "connection": kind, "thickness": thickness, "size": [width, height],
            "holes": holes, "bolt": bolt, "weld_mm": round(_face(section).Area / max(section["web"], 1) * 2, 0)}
    obj = _plate(doc, f"{'Base' if kind == 'base_plate' else 'End'} plate {member.Label}", shape, item, member.Placement)
    doc.recompute()
    return {"name": obj.Name, "size": [width, height, thickness], "bolts": len(holes), "bolt": bolt,
            "weld_mm": item["weld_mm"], "warnings": report["problems"]}


def splice(first_name: str, second_name: str, bolt: str = "M16", plate_thickness: float = None, rows: int = 2,
           doc_name: str = None) -> dict:
    """Web plates on both sides of two collinear members that meet end to end, bolted through the web."""
    doc = _get_doc(doc_name)
    first, one = lookup(doc, first_name, "steel_member")
    second, two = lookup(doc, second_name, "steel_member")
    if one["profile"] != two["profile"] or one["section"]["family"] not in ("IPE", "HEA", "HEB", "UPN"):
        raise fail("a web splice needs two IPE, HEA, HEB or UPN members of the same size", "precondition_failed")
    far = first.Placement.multVec(V(0, 0, one["length"]))
    gap = (second.Placement.Base - far).Length
    turned = first.Placement.Rotation.inverted().multiply(second.Placement.Rotation)
    if gap > 20 or abs(turned.Angle) > 1e-4:
        raise fail("the second member must start where the first ends (at most 20 mm gap), in the same direction",
                   "precondition_failed")
    size = calculate(steel_math.bolt, bolt)
    section = one["section"]
    if not isinstance(rows, int) or not 1 <= rows <= 6:
        raise fail("rows must be 1..6")
    t = number(plate_thickness if plate_thickness is not None else max(6, math.ceil(section["web"])), "plate_thickness", 3, 40)
    d0 = size["hole"]
    edge, pitch = math.ceil(1.4 * d0 / 5) * 5, math.ceil(2.4 * d0 / 5) * 5
    clear = section["height"] - 2 * section["flange"] - 2 * section["radius"]
    height = (rows - 1) * pitch + 2 * edge
    if height > clear:
        raise fail(f"{rows} bolt rows need {height} mm, the web offers {clear:.0f} mm: fewer rows or smaller bolts")
    columns = [-edge, edge] if gap < 1e-6 else [-edge - gap / 2, edge + gap / 2]
    reach = columns[1] + edge
    length = one["length"]
    drills = [(y, z) for z in columns for _x, y in _pattern(1, rows, 0, pitch)]  # z from the joint
    offset = 0.0 if section["family"] != "UPN" else -section["width"] / 2 + section["web"] / 2
    shapes = {first: first.Shape.copy(), second: second.Shape.copy()}
    for member in shapes:
        shapes[member].Placement = FreeCAD.Placement()
    made, warnings = [], []
    centre = length + gap / 2
    for y, z in drills:
        drill = Part.makeCylinder(d0 / 2, section["width"] + 4 * t, V(offset - section["width"] / 2 - 2 * t, y, centre + z),
                                  V(1, 0, 0))
        if z < 0:
            shapes[first] = shapes[first].cut(drill)
        else:
            drill.translate(V(0, 0, -(length + gap)))
            shapes[second] = shapes[second].cut(drill)
    for side in (1, -1):
        if section["family"] == "UPN" and side < 0:
            continue
        x = offset + section["web"] / 2 if side > 0 else offset - section["web"] / 2 - t
        shape = Part.makeBox(t, height, 2 * reach, V(x, -height / 2, centre - reach))
        for y, z in drills:
            shape = shape.cut(Part.makeCylinder(d0 / 2, t + 2, V(x - 1, y, centre + z), V(1, 0, 0)))
        item = {"member": first.Name, "second": second.Name, "connection": "splice", "thickness": t,
                "size": [2 * reach, height], "holes": [(z, y) for y, z in drills], "bolt": bolt, "weld_mm": 0}
        made.append(_plate(doc, f"Splice plate {first.Label} {len(made) + 1}", shape, item, first.Placement).Name)
    for member, shape in shapes.items():
        place = member.Placement
        member.Shape = one_solid(shape, member.Label)
        member.Placement = place
    doc.recompute()
    if section["family"] == "UPN":
        warnings.append("A channel gets one splice plate on the flange side only.")
    return {"name": made[0], "plates": made, "bolts": len(drills), "bolt": bolt, "warnings": warnings}


def gusset(first_name: str, second_name: str, thickness: float = 10.0, leg: float = 250.0, bolt: str = "M12",
           bolts_per_member: int = 2, doc_name: str = None) -> dict:
    """A gusset plate beside the webs where the axes of two members meet, bolted to both."""
    doc = _get_doc(doc_name)
    first, one = lookup(doc, first_name, "steel_member")
    second, two = lookup(doc, second_name, "steel_member")
    size = calculate(steel_math.bolt, bolt)
    t = number(thickness, "thickness", 3, 40)
    leg = number(leg, "leg", 60, 2000)
    if not isinstance(bolts_per_member, int) or not 1 <= bolts_per_member <= 6:
        raise fail("bolts_per_member must be 1..6")
    ends = []
    for obj, data in ((first, one), (second, two)):
        ends.append([obj.Placement.Base, obj.Placement.multVec(V(0, 0, data["length"]))])
    best = None
    for i in (0, 1):
        for j in (0, 1):
            distance = (ends[0][i] - ends[1][j]).Length
            if best is None or distance < best[0]:
                best = (distance, i, j)
    if best[0] > leg / 2:
        raise fail("the two members must meet at one end", "precondition_failed")
    node = (ends[0][best[1]] + ends[1][best[2]]) * 0.5
    direction1 = ends[0][1 - best[1]] - ends[0][best[1]]
    direction2 = ends[1][1 - best[2]] - ends[1][best[2]]
    direction1.normalize()
    direction2.normalize()
    normal = direction1.cross(direction2)
    if normal.Length < 0.1:
        raise fail("the members are nearly parallel", "precondition_failed")
    normal.normalize()
    offset = max(one["section"]["web"], two["section"]["web"]) / 2
    if one["section"]["family"] in ("SHS", "RHS", "CHS"):
        offset = max(one["section"]["width"], two["section"]["width"]) / 2
    side1 = direction2 - direction1 * direction2.dot(direction1)
    side2 = direction1 - direction2 * direction1.dot(direction2)
    side1.normalize()
    side2.normalize()
    half = max(one["section"]["height"], two["section"]["height"]) / 2
    base = node + normal * offset
    points = [base - (side1 + side2) * (half / 2), base + direction1 * leg - side1 * (half / 2),
              base + direction1 * leg + side1 * (half / 2), base + direction2 * leg + side2 * (half / 2),
              base + direction2 * leg - side2 * (half / 2)]
    plate = Part.Face(Part.makePolygon(points + points[:1])).extrude(normal * t)
    # the plate lies beside the web; whatever reaches into flanges is cut away
    for obj in (first, second):
        plate = plate.cut(obj.Shape)
    if not plate.Solids:
        raise fail("nothing is left of the plate: the members cover it", "precondition_failed")
    plate = max(plate.Solids, key=lambda s: s.Volume)
    shapes = {first: first.Shape.copy(), second: second.Shape.copy()}
    holes = []
    pitch = math.ceil(2.4 * size["hole"] / 5) * 5
    for obj, direction, data in ((first, direction1, one), (second, direction2, two)):
        start = leg - math.ceil(1.5 * size["hole"] / 5) * 5 - (bolts_per_member - 1) * pitch
        if start <= 0:
            raise fail("the leg is too short for these bolts")
        for k in range(bolts_per_member):
            point = node + direction * (start + k * pitch)
            thick = data["section"]["web"] / 2 + offset + t + 1
            drill = Part.makeCylinder(size["hole"] / 2, thick + data["section"]["web"] / 2, point - normal * (data["section"]["web"] / 2 + 0.5),
                                      normal)
            shapes[obj] = shapes[obj].cut(drill)
            plate = plate.cut(drill)
            holes.append(point)
    for obj, shape in shapes.items():
        place = obj.Placement
        solid = one_solid(shape, obj.Label)
        solid.Placement = place.inverse().multiply(solid.Placement)
        obj.Shape = solid
        obj.Placement = place
    item = {"member": first.Name, "second": second.Name, "connection": "gusset", "thickness": t, "size": [leg, leg],
            "holes": [], "bolt": bolt, "bolts": len(holes), "weld_mm": 0}
    obj = _plate(doc, f"Gusset {first.Label}", plate, item, FreeCAD.Placement())
    doc.recompute()
    return {"name": obj.Name, "bolts": len(holes), "bolt": bolt, "thickness": t, "warnings": []}


def _items(doc):
    found = []
    for obj in doc.Objects:
        if PROPERTY in obj.PropertiesList:
            data = json.loads(getattr(obj, PROPERTY) or "{}")
            if data.get("kind") in ("steel_member", "steel_plate"):
                found.append((obj, data))
    if not found:
        raise fail("there are no steel members or plates in this document", "precondition_failed", doc)
    return found


def check(doc_name: str = None) -> dict:
    """Bolt distances, room for the spanner beside the member and collisions between all steel parts."""
    doc = _get_doc(doc_name)
    items = _items(doc)
    by_name = {obj.Name: (obj, data) for obj, data in items}
    problems, plates = [], []
    for obj, data in items:
        if data["kind"] != "steel_plate" or not data["holes"]:
            continue
        report = steel_math.spacing_check(data["holes"], data["size"], data["thickness"], data["bolt"])
        problems += [f"{obj.Label}: {text}" for text in report["problems"]]
        if data["connection"] in ("base_plate", "end_plate") and data["member"] in by_name:
            section = by_name[data["member"]][1]["section"]
            washer = steel_math.bolt(data["bolt"])["washer"]
            face = _face(section)
            for index, (x, y) in enumerate(data["holes"], 1):
                disc = Part.Face(Part.Wire(Part.makeCircle(washer / 2, V(x, y, 0))))
                if disc.common(face).Area > 1:
                    problems.append(f"{obj.Label}: the washer of hole {index} sits on the member; no room to fit the bolt.")
        plates.append({"plate": obj.Name, "edge_mm": report["smallest_edge_mm"], "pitch_mm": report["smallest_pitch_mm"]})
    for index, (first, _data) in enumerate(items):
        for second, _other in items[index + 1:]:
            if first.Shape.BoundBox.intersect(second.Shape.BoundBox):
                volume = first.Shape.common(second.Shape).Volume
                if volume > 5:
                    problems.append(f"{first.Label} and {second.Label} overlap by {volume:.0f} mm^3.")
    return {"ok": not problems, "problems": problems, "plates": plates, "parts": len(items), "warnings": []}


def cut_list(sheet_name: str = None, doc_name: str = None) -> dict:
    """Saw list of members, list of plates and bolts, weight and paint area, as a spreadsheet."""
    doc = _get_doc(doc_name)
    rows, bolts, mass, paint = {}, {}, 0.0, 0.0
    for obj, data in _items(doc):
        mass += data["mass_kg"]
        paint += data["paint_m2"]
        if data["kind"] == "steel_member":
            key = ("member", data["profile"], f"{data['length']:g}", f"{data['miter_start']:g} / {data['miter_end']:g}")
        else:
            key = ("plate", f"PL {data['thickness']:g}", f"{data['size'][0]:g} x {data['size'][1]:g}", data["connection"])
            count = data.get("bolts", len(data["holes"]))
            # both splice plates share the same bolts
            if count and not (data["connection"] == "splice" and obj.Label.endswith(" 2")):
                bolts[data["bolt"]] = bolts.get(data["bolt"], 0) + count
        row = rows.setdefault(key, [0, 0.0])
        row[0] += 1
        row[1] += data["mass_kg"]
    table = [("Type", "Section", "Length / size", "Miter deg / use", "Qty", "Mass kg")]
    table += [key + (count, f"{weight:.2f}") for key, (count, weight) in sorted(rows.items())]
    table += [("bolt", name, "", "", count, "") for name, count in sorted(bolts.items())]
    table += [("Total mass kg", f"{mass:.1f}"), ("Paint area m2", f"{paint:.2f}")]
    result = sheet(doc, "SteelList", sheet_name or "Steel list", table)
    return dict(result, mass_kg=round(mass, 1), paint_m2=round(paint, 2), bolts=bolts, warnings=[])
