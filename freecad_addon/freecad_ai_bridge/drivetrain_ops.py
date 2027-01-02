"""Shafts with bearings, keys, retaining rings and wheels (toolset "drivetrain"). The calculation is drivetrain_math."""

import math

import FreeCAD
import Part

from freecad_ai_bridge import drivetrain_math as dm
from freecad_ai_bridge import iso_fits
from freecad_ai_bridge.mech_support import (ORIGIN, Z, calculate, fail, feature, lookup, number, one_solid, placement, sheet,
                                            update)
from freecad_ai_bridge.part_support import _get_doc, _shape_result

_CHANGEABLE = ("segments", "features", "bore_diameter", "chamfer", "supports", "loads", "material")
_H = math.sqrt(0.5)


def design(segments: list = None, supports: list = None, loads: list = None, features: list = None,
           bore_diameter: float = None, chamfer: float = 0.5, material: str = "C45_quenched_tempered",
           load_factor: float = 1.5, speed_rpm: float = None, required_safety: float = 1.5) -> dict:
    """Bearing forces, safety of every critical section, deflection, keys and bearing life; creates nothing."""
    return calculate(dm.analyse, segments, supports, loads, features, bore_diameter, chamfer, material, load_factor,
                     speed_rpm, required_safety)


def select_bearing(bore_diameter: float = None, radial_load_n: float = None, axial_load_n: float = 0.0,
                   speed_rpm: float = None, required_hours: float = None, required_static_safety: float = 1.0) -> dict:
    return calculate(dm.select_bearings, bore_diameter, radial_load_n, axial_load_n, speed_rpm, required_hours,
                     required_static_safety)


def _line(a, b):
    return Part.makeLine(FreeCAD.Vector(a[0], 0, a[1]), FreeCAD.Vector(b[0], 0, b[1]))


def _profile(shaft):
    """The shaft of revolution in the (radius, z) half plane, with end chamfers and the radii at the shoulders."""
    segments, bore, ch = shaft.segments, shaft.bore / 2, shaft.chamfer
    edges, here = [], (bore, 0.0)

    def to(point):
        nonlocal here
        if math.dist(here, point) > 1e-7:
            edges.append(_line(here, point))
            here = point

    def arc(end, centre, dx, dz, radius):
        nonlocal here
        middle = FreeCAD.Vector(centre[0] + dx * _H * radius, 0, centre[1] + dz * _H * radius)
        edges.append(Part.Arc(FreeCAD.Vector(here[0], 0, here[1]), middle, FreeCAD.Vector(end[0], 0, end[1])).toShape())
        here = end

    first, last = segments[0]["diameter"] / 2, segments[-1]["diameter"] / 2
    to((first - ch, 0.0))
    to((first, ch))
    for left, right in zip(segments, segments[1:]):
        a, b, z, radius = left["diameter"] / 2, right["diameter"] / 2, left["end"], left["radius"]
        if a < b:
            to((a, z - radius))
            if radius:
                arc((a + radius, z), (a + radius, z - radius), -1, 1, radius)
            to((b, z))
        else:
            to((a, z))
            if b < a and radius:
                to((b + radius, z))
                arc((b, z + radius), (b + radius, z + radius), -1, -1, radius)
            to((b, z))
    to((last, shaft.length - ch))
    to((last - ch, shaft.length))
    to((bore, shaft.length))
    to((bore, 0.0))
    return Part.Face(Part.Wire(edges)).revolve(ORIGIN, Z, 360)


def _ring(inner, outer, z, height):
    base = FreeCAD.Vector(0, 0, z)
    return Part.makeCylinder(outer, height, base).cut(Part.makeCylinder(inner, height, base))


def _keyway_cutter(item):
    radius, width, depth = item["diameter"] / 2, item["width"], item["depth"]
    floor, reach = radius - depth, depth + 1.0
    first, last = item["position"] + width / 2, item["position"] + item["length"] - width / 2
    cutter = Part.makeBox(reach, width, last - first, FreeCAD.Vector(floor, -width / 2, first))
    ends = [Part.makeCylinder(width / 2, reach, FreeCAD.Vector(floor, 0, z), FreeCAD.Vector(1, 0, 0)) for z in (first, last)]
    cutter = cutter.fuse(ends)
    cutter.rotate(ORIGIN, Z, item["angle"])
    return cutter


def _centre_bore(shaft, end):
    diameter = shaft.segments[0 if end == "start" else -1]["diameter"]
    pilot = next(d for limit, d in ((10, 1.6), (18, 2.5), (30, 3.15), (50, 4.0), (1e9, 6.3)) if diameter <= limit)
    mouth = 2.12 * pilot
    cone_height = (mouth - pilot) / 2 / math.tan(math.radians(30))
    cone = Part.makeCone(mouth / 2, pilot / 2, cone_height)
    tool = cone.fuse(Part.makeCylinder(pilot / 2, pilot, FreeCAD.Vector(0, 0, cone_height)))
    if end == "end":
        tool.rotate(ORIGIN, FreeCAD.Vector(1, 0, 0), 180)
        tool.translate(FreeCAD.Vector(0, 0, shaft.length))
    return tool


def _spline_cutter(segment):
    from freecad_ai_bridge.gear_ops import _spline

    module, teeth = segment["spline"]["module"], segment["spline"]["teeth"]
    if abs(segment["diameter"] - module * (teeth + 1)) > 1e-6:
        raise fail(f"a spline segment has the diameter module x (teeth + 1) = {module * (teeth + 1):g} mm")
    toothed = _spline(module, teeth, segment["length"], False, None, 0.0)[0]
    toothed.translate(FreeCAD.Vector(0, 0, segment["start"]))
    outer = segment["diameter"] / 2 + 1
    ring = Part.makeCylinder(outer, segment["length"], FreeCAD.Vector(0, 0, segment["start"]))
    return ring.cut(toothed)


def _shaft_shape(shaft):
    shape = _profile(shaft)
    cutters = [_spline_cutter(s) for s in shaft.segments if s["spline"]]
    for item in shaft.features:
        if item["type"] == "keyway":
            cutters.append(_keyway_cutter(item))
        elif item["type"] == "circlip_groove":
            cutters.append(_ring(item["groove_diameter"] / 2, item["diameter"] / 2 + 0.5, item["start"], item["width"]))
        elif item["type"] == "relief":
            core = item["diameter"] / 2 - item["depth"]
            cutters.append(_ring(core, item["diameter"] / 2 + 0.01, item["start"], item["width"]))
        else:
            cutters += [_centre_bore(shaft, end) for end in ("start", "end") if item["end"] in (end, "both")]
    for cutter in cutters:
        shape = shape.cut(cutter)
    return one_solid(shape, "the shaft")


def _shaft(data):
    return calculate(dm.Shaft, data["segments"], data["features"], data["bore_diameter"], data["chamfer"])


def create_shaft(segments: list = None, features: list = None, bore_diameter: float = None, chamfer: float = 0.5,
                 supports: list = None, loads: list = None, material: str = "C45_quenched_tempered",
                 position: list = None, direction: list = None, name: str = None, doc_name: str = None) -> dict:
    """A stepped shaft as one solid along its axis; supports and loads are stored for mounting and checking."""
    doc = _get_doc(doc_name)
    if material not in dm.MATERIALS:
        raise fail(f"material must be one of {', '.join(dm.MATERIALS)}")
    arguments = dict(segments=segments, features=features, bore_diameter=bore_diameter, chamfer=chamfer, supports=supports,
                     loads=loads, material=material, position=position, direction=direction)
    shaft = _shaft(arguments)
    if supports is not None:
        calculate(dm._supports, supports, shaft.length)
    if loads is not None:
        calculate(dm.resolve_loads, loads, shaft.length)
    solid = _shaft_shape(shaft)
    label = f"Shaft {max(s['diameter'] for s in shaft.segments):g}x{shaft.length:g}"
    data = {"kind": "shaft", "segments": segments, "features": features, "bore_diameter": bore_diameter,
            "chamfer": chamfer, "supports": supports, "loads": loads, "material": material, "length": shaft.length,
            "mounted": [], "auto_label": label}
    obj = feature(doc, "Shaft", name or label, solid, data, placement(position, direction),
                  ("drivetrain_ops", "create_shaft", arguments, _CHANGEABLE))
    doc.recompute()
    result = _shape_result(obj)
    result.update(shaft={"length": shaft.length, "mass_kg": round(solid.Volume * 7.85e-6, 4),
                         "segments": [{k: s[k] for k in ("diameter", "length", "start", "end", "radius")} for s in shaft.segments],
                         "features": shaft.features}, warnings=[])
    return result


def _circlip_shape(item):
    shaft_diameter, inner, thickness = item["diameter"], item["groove_diameter"] / 2, item["thickness"]
    outer = shaft_diameter / 2 + max(1.6, 0.09 * shaft_diameter + 0.8)
    ring = Part.makeCylinder(outer, thickness).cut(Part.makeCylinder(inner, thickness))
    half = outer * math.tan(math.radians(15))
    points = [ORIGIN, FreeCAD.Vector(outer * 1.1, -half * 1.1, 0), FreeCAD.Vector(outer * 1.1, half * 1.1, 0), ORIGIN]
    return ring.cut(Part.Face(Part.makePolygon(points)).extrude(Z * thickness))


def _standard(doc, kind, size, length, local, base):
    from freecad_ai_bridge.standard_ops import create_standard_part

    made = create_standard_part(kind, size, length, doc_name=doc.Name)
    obj = doc.getObject(made["name"])
    obj.Placement = base.multiply(local)
    return obj


def mount(shaft_name: str, bearings: bool = True, circlips: bool = True, keys: bool = True, parts: list = None,
          spacers: list = None, doc_name: str = None) -> dict:
    """Put bearings, keys, retaining rings, spacers and existing wheels on their places on the shaft."""
    doc = _get_doc(doc_name)
    obj, data = lookup(doc, shaft_name, "shaft")
    shaft, base = _shaft(data), obj.Placement
    data["mounted"] = [m for m in data["mounted"] if doc.getObject(m["name"])]
    present = {m["key"] for m in data["mounted"]}
    made, warnings = [], []

    def add(item, role, key):
        data["mounted"].append({"name": item.Name, "role": role, "key": key})
        made.append({"name": item.Name, "label": item.Label, "role": role})

    for number_, entry in enumerate(parts or [], 1):
        part = doc.getObject(entry.get("obj_name") or "")
        if part is None or not hasattr(part, "Shape") or part.Name == obj.Name:
            raise fail(f"parts {number_}: obj_name must name a solid in the document")
        z = number(entry.get("position"), f"parts {number_} position", 0, shaft.length)
        angle = entry.get("angle")
        if angle is None:  # line the hub keyway (+X) up with the shaft keyway under the part
            angle = next((f["angle"] for f in shaft.features if f["type"] == "keyway"
                          and f["position"] < z + part.Shape.BoundBox.ZLength and f["position"] + f["length"] > z), 0.0)
        local = FreeCAD.Placement(FreeCAD.Vector(0, 0, z), FreeCAD.Rotation(Z, float(angle)))
        part.Placement = base.multiply(local)
        data["mounted"] = [m for m in data["mounted"] if m["name"] != part.Name]
        add(part, "part", f"part:{part.Name}")
    for support in (data["supports"] or []) if bearings else []:
        size, z = support.get("bearing"), support["position"]
        if not size:
            warnings.append(f"The support at {z:g} mm has no bearing size.")
        elif f"bearing@{z:g}" not in present:
            width = dm.BEARINGS[size][2] if size in dm.BEARINGS else None
            if width is None:
                raise fail(f"bearing must be one of {', '.join(dm.BEARINGS)}")
            local = FreeCAD.Placement(FreeCAD.Vector(0, 0, z - width / 2), FreeCAD.Rotation())
            add(_standard(doc, "ball_bearing", size, None, local, base), "bearing", f"bearing@{z:g}")
    for item in shaft.features:
        if item["type"] == "circlip_groove" and circlips and f"circlip@{item['position']:g}" not in present:
            z = item["position"] if item["side"] == "before" else item["position"] - item["thickness"]
            ring = feature(doc, "Circlip", f"DIN 471 {item['diameter']:g}x{item['thickness']:g}", _circlip_shape(item),
                           {"kind": "circlip", "diameter": item["diameter"]},
                           base.multiply(FreeCAD.Placement(FreeCAD.Vector(0, 0, z), FreeCAD.Rotation(Z, 180))))
            add(ring, "circlip", f"circlip@{item['position']:g}")
        if item["type"] == "keyway" and keys and f"key@{item['position']:g}" not in present:
            size = f"{item['width']:g}x{item['height']:g}"
            upright = FreeCAD.Rotation(Z, 180).multiply(FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), -90))
            turn = FreeCAD.Placement(ORIGIN, FreeCAD.Rotation(Z, item["angle"]))
            local = turn.multiply(FreeCAD.Placement(
                FreeCAD.Vector(item["diameter"] / 2 - item["depth"], 0, item["position"] + item["length"] / 2), upright))
            add(_standard(doc, "parallel_key", size, item["length"], local, base), "key", f"key@{item['position']:g}")
    for number_, entry in enumerate(spacers or [], 1):
        z = number(entry.get("position"), f"spacer {number_} position", 0, shaft.length)
        length = number(entry.get("length"), f"spacer {number_} length", 0.2, shaft.length)
        inner = shaft.diameter(z + length / 2)
        outer = number(entry.get("outer_diameter"), f"spacer {number_} outer_diameter", inner + 1, 2000)
        sleeve = feature(doc, "Spacer", f"Spacer {inner:g}/{outer:g}x{length:g}", _ring(inner / 2, outer / 2, 0, length),
                         {"kind": "spacer"}, base.multiply(FreeCAD.Placement(FreeCAD.Vector(0, 0, z), FreeCAD.Rotation())))
        add(sleeve, "spacer", f"spacer@{z:g}")
    update(obj, data)
    doc.recompute()
    return {"name": obj.Name, "mounted": made, "warnings": warnings}


def check(shaft_name: str, doc_name: str = None) -> dict:
    """Seats, axial fixation, mountability and collisions of everything mounted on the shaft."""
    doc = _get_doc(doc_name)
    obj, data = lookup(doc, shaft_name, "shaft")
    shaft, back = _shaft(data), obj.Placement.inverse()
    problems, warnings, parts = [], [], []
    tol = 0.05
    axis = Part.makeLine(FreeCAD.Vector(0, 0, -1000), FreeCAD.Vector(0, 0, shaft.length + 1000))
    for entry in data["mounted"]:
        item = doc.getObject(entry["name"])
        if item is None:
            warnings.append(f"'{entry['name']}' was deleted.")
            continue
        shape = item.Shape.copy()
        shape.Placement = back.multiply(item.Placement)
        box = shape.BoundBox
        parts.append({"name": item.Name, "role": entry["role"], "shape": shape, "from": box.ZMin, "to": box.ZMax,
                      "bore": 2 * shape.distToShape(axis)[0], "sides": set()})
    seated = [p for p in parts if p["role"] != "key"]

    def widest(low, high):
        return max((s["diameter"] for s in shaft.segments if s["end"] > low + tol and s["start"] < high - tol), default=0.0)

    for part in seated:
        who, low, high, bore = part["name"], part["from"], part["to"], part["bore"]
        if part["role"] == "circlip":
            if not any(f["type"] == "circlip_groove" and f["start"] - tol <= low and high <= f["start"] + f["width"] + tol
                       for f in shaft.features):
                problems.append(f"{who}: there is no groove under the retaining ring.")
            continue
        seat = widest(low, high)
        if bore < seat - 0.01:
            problems.append(f"{who}: its bore of {bore:.2f} mm is smaller than the {seat:g} mm shaft under it.")
        elif bore > shaft.diameter(min(max((low + high) / 2, 0), shaft.length)) + 0.05:
            problems.append(f"{who}: its bore of {bore:.2f} mm does not sit on the {shaft.diameter((low + high) / 2):g} mm shaft.")
        from_start, from_end = widest(-1, low) <= bore + 0.01, widest(high, shaft.length + 1) <= bore + 0.01
        if not (from_start or from_end):
            problems.append(f"{who}: cannot be pushed on from either end, a larger step is in the way.")
    for part in seated:  # shoulders and grooved rings hold directly
        if part["role"] == "circlip":
            part["sides"] = {"low", "high"}
            continue
        for left, right in zip(shaft.segments, shaft.segments[1:]):
            if abs(left["end"] - part["from"]) <= tol and left["diameter"] > part["bore"] + 0.01:
                part["sides"].add("low")
            if abs(left["end"] - part["to"]) <= tol and right["diameter"] > part["bore"] + 0.01:
                part["sides"].add("high")
    changed = True
    while changed:  # a neighbour holds if it is held itself on that side
        changed = False
        for part in seated:
            for other in seated:
                for mine, theirs, gap in (("low", "low", part["from"] - other["to"]), ("high", "high", other["from"] - part["to"])):
                    if other is part or mine in part["sides"] or abs(gap) > 0.15:
                        continue
                    if other["role"] == "circlip" or theirs in other["sides"]:
                        part["sides"].add(mine)
                        changed = True
    for part in seated:
        for side, text, z in (("low", "towards the start", part["from"]), ("high", "towards the end", part["to"])):
            if side not in part["sides"]:
                problems.append(f"{part['name']}: nothing holds it {text} (at {z:.2f} mm).")

    # Bearings and hubs have a corner radius or chamfer that clears the shoulder radius: compare with sharp shoulders
    # and judge the radius by itself.
    for left, right in zip(shaft.segments, shaft.segments[1:]):
        for part in seated:
            if part["role"] in ("bearing", "part") and left["radius"] and \
                    min(abs(part["from"] - left["end"]), abs(part["to"] - left["end"])) <= tol:
                limit = 1.0 if part["role"] == "part" or part["bore"] > 25 else 0.6
                if left["radius"] > limit + 1e-6:
                    warnings.append(f"{part['name']}: the shoulder radius {left['radius']:g} mm at {left['end']:g} mm is "
                                    f"larger than {limit:g} mm; the part will not sit flat against it.")
    sharp = _shaft(data)
    for segment in sharp.segments:
        segment["radius"] = 0.0
    body = _shaft_shape(sharp)
    solids = [("shaft", body)] + [(p["name"], p["shape"]) for p in parts]
    for index, (first, one) in enumerate(solids):
        for second, two in solids[index + 1:]:
            if not one.BoundBox.intersect(two.BoundBox):
                continue
            volume = one.common(two).Volume
            if volume > 0.5:
                problems.append(f"{first} and {second} overlap by {volume:.1f} mm^3.")

    bearings = [p for p in parts if p["role"] == "bearing"]
    for support in data["supports"] or []:
        if not any(p["from"] - tol <= support["position"] <= p["to"] + tol for p in bearings):
            problems.append(f"No bearing is mounted at the support at {support['position']:g} mm.")
    for load in data["loads"] or []:
        if load.get("type") not in ("gear", "belt"):
            continue
        z = load["position"]
        if not any(p["role"] == "part" and p["from"] - tol <= z <= p["to"] + tol for p in parts):
            warnings.append(f"No wheel is mounted at the {load['type']} load at {z:g} mm.")
        if not any(f["type"] == "keyway" and f["position"] <= z <= f["position"] + f["length"] for f in shaft.features) \
                and not shaft.segment_at(z)["spline"]:
            warnings.append(f"No keyway or spline carries the torque of the {load['type']} at {z:g} mm.")
    return {"name": obj.Name, "ok": not problems, "problems": problems, "warnings": warnings,
            "parts": [{"name": p["name"], "role": p["role"], "from": round(p["from"], 3), "to": round(p["to"], 3),
                       "bore": round(p["bore"], 3)} for p in parts]}


def data_table(shaft_name: str, sheet_name: str = None, doc_name: str = None) -> dict:
    """Step table with tolerance classes and features for the drawing."""
    doc = _get_doc(doc_name)
    obj, data = lookup(doc, shaft_name, "shaft")
    shaft = _shaft(data)
    seats = {}
    for support in data["supports"] or []:
        if support.get("bearing") in dm.BEARINGS:
            seats[shaft.segment_at(support["position"])["start"]] = dm.fit_suggestion(dm.BEARINGS[support["bearing"]][0])["shaft"]
    for load in data["loads"] or []:
        if load.get("type") in ("gear", "belt"):
            seats.setdefault(shaft.segment_at(load["position"])["start"], "k6")
    rows = [("Step", "Diameter mm", "Tolerance", "Deviations mm", "From mm", "To mm", "Radius mm")]
    for index, segment in enumerate(shaft.segments, 1):
        fit = seats.get(segment["start"], "")
        limits = ""
        if fit:
            upper, lower = calculate(iso_fits.deviations, segment["diameter"], fit)
            limits = f"{upper:+.3f} / {lower:+.3f}"
        rows.append((str(index), f"{segment['diameter']:g}", fit, limits, f"{segment['start']:g}", f"{segment['end']:g}",
                     f"{segment['radius']:g}" if segment["radius"] else ""))
    rows.append(("Feature", "Size mm", "", "", "From mm", "To mm", ""))
    for item in shaft.features:
        if item["type"] == "keyway":
            rows.append(("Keyway DIN 6885", f"b {item['width']:g} t1 {item['depth']:g}", "N9", "", f"{item['position']:g}",
                         f"{item['position'] + item['length']:g}", ""))
        elif item["type"] == "circlip_groove":
            rows.append(("Groove DIN 471", f"d2 {item['groove_diameter']:g} m {item['width']:g}", "H13", "",
                         f"{item['start']:g}", f"{item['start'] + item['width']:g}", ""))
        elif item["type"] == "relief":
            rows.append(("Relief groove", f"{item['width']:g} x {item['depth']:g}", "", "", f"{item['start']:g}",
                         f"{item['start'] + item['width']:g}", ""))
        else:
            rows.append(("Centre bore", item["end"], "", "", "", "", ""))
    rows.append(("Material", data["material"], "", "", "", "", ""))
    rows.append(("End chamfer", f"{shaft.chamfer:g} x 45 deg", "", "", "", "", ""))
    return sheet(doc, "ShaftData", sheet_name or f"{obj.Label} data", rows)
