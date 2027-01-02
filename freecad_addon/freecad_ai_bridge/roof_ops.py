"""Timber roofs: gable, shed, hip, half-hip, mansard and flat frames, collar beams, roof windows, dormers and covering (toolset "carpentry").

Frame coordinates: the span is X, the ridge runs along Y, z = 0 is the top of the walls. Every roof slope is a "plane":
u is the horizontal distance from the outer face of its eave wall, under(u) the underside of the rafters there.
"""

import json
import math

import FreeCAD
import Part

from freecad_ai_bridge import carpentry_math
from freecad_ai_bridge.mech_support import PROPERTY, calculate, fail, feature, lookup, number, one_solid, sheet, update
from freecad_ai_bridge.part_support import _get_doc

V = FreeCAD.Vector
SHAPES = ("gable", "shed", "hip", "half_hip", "mansard", "flat")


def _point(p, u, y, z):
    """Global frame point from plane coordinates; side planes run along X, the end planes of a hip roof along Y."""
    along = p["origin"] + p["dir"] * u
    return V(along, y, z) if p["axis"] == "x" else V(y, along, z)


def _under(p, u):
    return p["z0"] + p["slope"] * (u - p["u_ref"])


def _rise(p):
    return p["h"] * math.sqrt(1 + p["slope"] ** 2)


def _top(p, u):
    return _under(p, u) + _rise(p)


def _prism(p, outline, y0, dy):
    """A prism from (u, z) points of the plane, y0..y0+dy across it."""
    points = [_point(p, u, y0, z) for u, z in outline]
    direction = V(0, dy, 0) if p["axis"] == "x" else V(dy, 0, 0)
    return Part.Face(Part.makePolygon(points + points[:1])).extrude(direction)


def _band(p, ua, ub, low, high, y0, dy):
    """A slab parallel to the slope, between under(u)+low and under(u)+high."""
    return _prism(p, [(ua, _under(p, ua) + low), (ub, _under(p, ub) + low), (ub, _under(p, ub) + high),
                      (ua, _under(p, ua) + high)], y0, dy)


def _below(p, ua, ub, y0, dy):
    """Everything under the roof surface, to trim what stands on it."""
    return _prism(p, [(ua, -50000), (ub, -50000), (ub, _top(p, ub)), (ua, _top(p, ua))], y0, dy)


class _Frame:
    def __init__(self, doc, group, place):
        self.doc, self.group, self.place, self.names = doc, group, place, []

    def add(self, label, shape, section, length, note, **extra):
        shape = max(shape.Solids, key=lambda s: s.Volume) if len(shape.Solids) > 1 else shape
        item = dict({"kind": "timber", "name": label, "section": section, "length": round(length, 0), "cuts": note,
                     "group": self.group.Name}, **extra)
        obj = feature(self.doc, "Timber", label, one_solid(shape, label), item, self.place)
        self.group.addObject(obj)
        self.names.append(obj.Name)
        return obj

    def part(self, label, shape, **extra):
        obj = feature(self.doc, "RoofPart", label, shape, dict({"kind": "roof_part", "group": self.group.Name}, **extra),
                      self.place)
        self.group.addObject(obj)
        self.names.append(obj.Name)
        return obj


def _planes(shape, span, length, pitch, h, b, plate, overhang, upper_pitch, break_width, hip_start=None):
    slope = math.tan(math.radians(pitch))
    notch = h / 3 * math.sqrt(1 + slope ** 2)
    base = {"axis": "x", "slope": slope, "z0": plate - notch, "u_ref": 0.0, "h": h, "b": b, "y0": 0.0, "y1": length}
    if shape == "shed":
        return {"main": dict(base, origin=0.0, dir=1, ua=-overhang, ub=span + overhang)}
    sides = {"left": (0.0, 1), "right": (span, -1)}
    planes = {}
    for name, (origin, direction) in sides.items():
        if shape == "mansard":
            upper = math.tan(math.radians(upper_pitch))
            planes[f"{name} lower"] = dict(base, origin=origin, dir=direction, ua=-overhang, ub=break_width)
            planes[f"{name} upper"] = dict(base, origin=origin, dir=direction, ua=break_width, ub=span / 2, slope=upper,
                                           u_ref=break_width, z0=base["z0"] + slope * break_width)
        else:
            planes[name] = dict(base, origin=origin, dir=direction, ua=-overhang, ub=span / 2)
    if shape in ("hip", "half_hip"):
        # a half hip starts at hip_start above the walls: the hip lines begin where the long slopes reach that height
        inset = 0.0 if shape == "hip" else (hip_start - base["z0"]) / slope
        level = base["z0"] if shape == "hip" else hip_start
        for name, (origin, direction) in {"front": (0.0, 1), "back": (length, -1)}.items():
            planes[name] = dict(base, axis="y", origin=origin, dir=direction, ua=-overhang, ub=span / 2 - inset, y0=0.0,
                                y1=span, z0=level, inset=inset)
    return planes


def _region(name, span, length, overhang, inset=0.0):
    """Plan polygon of a hip roof slope (between the 45 degree hip lines); a half hip starts them inset from the eaves."""
    o, half, d = overhang, span / 2, inset
    run, low = half - d, d - o
    left = [(-o, -o), (half, run), (half, length - run), (-o, length + o)]
    if d:
        left = [(-o, -o), (low, -o), (half, run), (half, length - run), (low, length + o), (-o, length + o)]
    points = {"left": left, "right": [(span - x, y) for x, y in left],
              "front": [(low, -o), (span - low, -o), (half, run)],
              "back": [(low, length + o), (span - low, length + o), (half, length - run)]}[name]
    vectors = [V(x, y, -50000) for x, y in points]
    return Part.Face(Part.makePolygon(vectors + vectors[:1])).extrude(V(0, 0, 100000))


def _positions(first, last, b, spacing):
    free = last - first - b
    count = max(2, int(math.ceil(free / spacing - 1e-9)) + 1)
    return [first + k * free / (count - 1) for k in range(count)]


def _flat_roof(doc, span, length, pitch, spacing, rafter_width, rafter_height, overhang, plate, position, name,
               gable_thickness):
    """Flat roof: level joists on wall plates, tapered firrings that give the fall, and the decking."""
    if gable_thickness is not None:
        raise fail("a flat roof has no gable walls")
    span = number(span, "span", 1500, 20000)
    length = number(length, "length", 500, 60000)
    pitch = number(pitch, "pitch (the fall of a flat roof)", 0, 5)
    spacing = number(spacing, "spacing", 300, 1500)
    b = number(rafter_width, "rafter_width", 40, 200)
    h = number(rafter_height, "rafter_height", 80, 360)
    overhang = number(overhang, "overhang", 0, 2000)
    plate = number(plate, "plate", 60, 300)
    place = FreeCAD.Placement(V(*(position or [0, 0, 0])), FreeCAD.Rotation())
    group = doc.addObject("App::DocumentObjectGroup", "RoofFrame")
    group.Label = name
    frame = _Frame(doc, group, place)
    for number_, x in enumerate((0.0, span - plate), 1):
        frame.add(f"Wall plate {number_}", Part.makeBox(plate, length, plate, V(x, 0, 0)), f"{plate:g}x{plate:g}", length, "square")
    slope = math.tan(math.radians(pitch))
    low, high = -overhang, span + overhang
    thin = 20.0
    positions = _positions(0, length, b, spacing)
    for number_, y in enumerate(positions, 1):
        joist = Part.makeBox(high - low, b, h, V(low, y, plate))
        frame.add(f"Joist {number_}", joist, f"{b:g}x{h:g}", high - low, "square", rafter=True, plane="flat", y=round(y, 3))
        if slope:
            points = [V(low, y, plate + h), V(high, y, plate + h), V(high, y, plate + h + thin + (high - low) * slope),
                      V(low, y, plate + h + thin)]
            wedge = Part.Face(Part.makePolygon(points + points[:1])).extrude(V(0, b, 0))
            frame.add(f"Firring {number_}", wedge, f"{b:g}x{thin:g}..{thin + (high - low) * slope:.0f}", high - low, "tapered")
    base = plate + h + (thin if slope else 0.0)
    rise = (high - low) * slope
    points = [V(low, 0, base), V(high, 0, base + rise), V(high, 0, base + rise + 24), V(low, 0, base + 24)]
    deck = Part.Face(Part.makePolygon(points + points[:1])).extrude(V(0, length, 0))
    frame.part("Decking", one_solid(deck, "decking"))
    group.addProperty("App::PropertyString", PROPERTY, "MCP")
    setattr(group, PROPERTY, json.dumps({"kind": "roof_frame", "shape": "flat", "span": span, "length": length, "b": b,
                                         "h": h, "overhang": overhang, "planes": {}, "position": list(place.Base),
                                         "openings": [], "covered": False, "deck": [low, high, base + 24, slope]}))
    group.setEditorMode(PROPERTY, 1)
    doc.recompute()
    volume = sum(doc.getObject(n).Shape.Volume for n in frame.names) / 1e9
    warnings = [] if pitch >= 1.1 else ["A flat roof should have at least 2 % fall (1.1 deg) so water runs off."]
    return {"name": group.Name, "shape": "flat", "members": len(frame.names), "rafters": len(positions), "collar_beams": 0,
            "volume_m3": round(volume, 3), "spacing": round(positions[1] - positions[0], 1), "gable_walls": [],
            "planes": [], "fall_mm": round(rise, 1), "warnings": warnings}


def _cover_flat(doc, group, data, frame, insulation, sheet_name):
    """Membrane on the decking and insulation between the joists, with a quantity list."""
    low, high, top, slope = data["deck"]
    length, b, h = data["length"], data["b"], data["h"]
    if insulation > h:
        raise fail("the insulation between the joists cannot be thicker than the joist height")
    rise = (high - low) * slope
    points = [V(low, 0, top), V(high, 0, top + rise), V(high, 0, top + rise + 5), V(low, 0, top + 5)]
    membrane = Part.Face(Part.makePolygon(points + points[:1])).extrude(V(0, length, 0))
    made = frame.part("Roof membrane", one_solid(membrane, "membrane"))
    if made.ViewObject:
        made.ViewObject.ShapeColor = (0.2, 0.2, 0.2)
    area = math.hypot(high - low, rise) * length / 1e6
    insulation_m2 = 0.0
    if insulation:
        ys, plate_top, plates = [], None, []
        for obj in group.Group:
            item = json.loads(getattr(obj, PROPERTY)) if PROPERTY in obj.PropertiesList else {}
            if item.get("plane") == "flat":
                ys.append(item["y"])
                box = obj.Shape.BoundBox
                plate_top = box.ZMin - frame.place.Base.z
        fields = [Part.makeBox(data["span"], c - a - b, insulation, V(0, a + b, plate_top))
                  for a, c in zip(sorted(ys), sorted(ys)[1:]) if c - a - b >= 20]
        if fields:
            insulation_m2 = sum(s.Volume for s in fields) / insulation / 1e6
            made = frame.part("Insulation", Part.makeCompound(fields))
            if made.ViewObject:
                made.ViewObject.ShapeColor = (0.95, 0.85, 0.35)
    upstand = 2 * (high - low + length) / 1000 * 0.25
    rows = [("Item", "Quantity", "Unit"), ("Roof area", f"{area:.1f}", "m2"),
            ("Membrane with 10 % overlap and 250 mm upstand", f"{area * 1.1 + upstand:.1f}", "m2"),
            ("Decking 24 mm", f"{area * 1.05:.1f}", "m2"), ("Insulation", f"{insulation_m2:.1f}", "m2"),
            ("Insulation thickness", f"{insulation:g}", "mm")]
    table = sheet(doc, "RoofList", sheet_name or "Roof quantities", rows)
    data["covered"] = True
    update(group, data)
    doc.recompute()
    return {"name": group.Name, "sheet": table["name"], "area_m2": round(area, 1),
            "membrane_m2": round(area * 1.1 + upstand, 1), "insulation_m2": round(insulation_m2, 1), "warnings": []}


def create_roof_frame(span: float = None, length: float = None, pitch: float = None, spacing: float = 800.0,
                      rafter_width: float = 80.0, rafter_height: float = 180.0, overhang: float = 500.0,
                      plate: float = 140.0, ridge_width: float = 140.0, ridge_height: float = 200.0, position: list = None,
                      name: str = "Roof frame", gable_thickness: float = None, shape: str = "gable",
                      collar_height: float = None, collar_section: float = 160.0, upper_pitch: float = 30.0,
                      break_width: float = None, hip_start: float = None, doc_name: str = None) -> dict:
    """Wall plates, purlins and notched rafters as separate solids."""
    doc = _get_doc(doc_name)
    if shape not in SHAPES:
        raise fail(f"shape must be one of {', '.join(SHAPES)}")
    if shape == "flat":
        if collar_height is not None:
            raise fail("collar beams are built for gable roofs")
        return _flat_roof(doc, span, length, pitch, spacing, rafter_width, rafter_height, overhang, plate, position, name,
                          gable_thickness)
    steep = shape == "mansard"
    if steep:
        pitch = number(pitch, "pitch", 30, 75)
    data = calculate(carpentry_math.roof, span, length, min(pitch, 65) if steep else pitch, spacing, rafter_width, rafter_height, overhang, plate,
                     ridge_width, ridge_height)
    b, h = data["rafter"]
    rw, rh = data["ridge"]
    if shape == "hip" and length <= span + rw:
        raise fail("a hip roof needs a length greater than the span")
    if shape == "mansard":
        break_width = number(break_width if break_width is not None else span / 5, "break_width", 300, span / 2 - 500)
        upper_pitch = number(upper_pitch, "upper_pitch", 10, 50)
        if upper_pitch >= pitch:
            raise fail("upper_pitch must be flatter than pitch (the lower slope)")
    if gable_thickness is not None:
        if shape == "hip":
            raise fail("a hip roof has no gable walls")
        gable_thickness = number(gable_thickness, "gable_thickness", 30, min(800.0, length / 2))
    hipped = shape in ("hip", "half_hip")
    inset = 0.0
    if shape == "half_hip":
        slope = math.tan(math.radians(pitch))
        foot = plate - h / 3 * math.sqrt(1 + slope ** 2)
        reach = (span / 2) * slope
        hip_start = number(hip_start if hip_start is not None else foot + 0.6 * reach, "hip_start", foot + 300 * slope,
                           foot + reach - 300 * slope)
        inset = (hip_start - foot) / slope
        if length <= 2 * (span / 2 - inset) + rw:
            raise fail("this half hip needs a longer roof or a higher hip_start")
    planes = _planes(shape, span, length, pitch, h, b, plate, overhang, upper_pitch, break_width, hip_start)
    place = FreeCAD.Placement(V(*(position or [0, 0, 0])), FreeCAD.Rotation())
    group = doc.addObject("App::DocumentObjectGroup", "RoofFrame")
    group.Label = name
    frame = _Frame(doc, group, place)
    supports = []

    def box(x, y, z, dx, dy, dz):
        return Part.makeBox(dx, dy, dz, V(x, y, z))

    def beam(label, shape_, dx, dy, section):
        frame.add(label, shape_, section, max(dx, dy), "square")
        supports.append(shape_)

    square = f"{plate:g}x{plate:g}"
    if shape == "hip":
        beam("Wall plate 1", box(0, 0, 0, plate, length, plate), plate, length, square)
        beam("Wall plate 2", box(span - plate, 0, 0, plate, length, plate), plate, length, square)
        beam("Wall plate 3", box(plate, 0, 0, span - 2 * plate, plate, plate), span - 2 * plate, plate, square)
        beam("Wall plate 4", box(plate, length - plate, 0, span - 2 * plate, plate, plate), span - 2 * plate, plate, square)
    else:
        high = (span - plate) * math.tan(math.radians(pitch)) if shape == "shed" else 0.0
        beam("Wall plate 1", box(0, 0, 0, plate, length, plate), plate, length, square)
        beam("Wall plate 2", box(span - plate, 0, high, plate, length, plate), plate, length, square)
    ridge_top = None
    if shape != "shed":
        p = planes["left upper" if shape == "mansard" else "left"]
        ridge_top = _under(p, span / 2 - rw / 2) + _rise(p) / 4
        run = span / 2 - inset
        y0, y1 = (run - rw, length - run + rw) if hipped else (0, length)
        beam("Ridge purlin", box(span / 2 - rw / 2, y0, ridge_top - rh, rw, y1 - y0, rh), rw, y1 - y0, f"{rw:g}x{rh:g}")
    if shape == "mansard":
        p = planes["left lower"]
        top = _under(p, break_width) + _rise(p) / 4
        for number_, x in enumerate((break_width - rw / 2, span - break_width - rw / 2), 1):
            beam(f"Break purlin {number_}", box(x, 0, top - rh, rw, length, rh), rw, length, f"{rw:g}x{rh:g}")

    if shape == "half_hip":  # the beam on top of each gable wall that carries the short end rafters
        notch = h / 3 * math.sqrt(1 + planes["front"]["slope"] ** 2)
        for number_, y in enumerate((0.0, length - plate), 1):
            beam(f"Gable plate {number_}", box(inset, y, hip_start + notch - plate, span - 2 * inset, plate, plate),
                 span - 2 * inset, plate, square)

    hips = []
    if hipped:
        p = planes["left"]
        width = max(b, 100.0)
        for number_, (cx, cy, sx, sy) in enumerate(((0, 0, 1, 1), (span, 0, -1, 1), (0, length, 1, -1),
                                                    (span, length, -1, -1)), 1):
            # u runs the same along both axes on a hip line, so its height follows under(u)
            side = V(-sy * sx, 1, 0) if False else V(sx, -sy, 0)
            side = V(sx, -sy, 0) * (1 / math.sqrt(2))

            def at(u, z):
                return V(cx + sx * u, cy + sy * (u - inset), z) - side * (width / 2)

            a, c = inset - overhang, span / 2
            points = [at(a, _under(p, a)), at(c, _under(p, c)), at(c, _top(p, c)), at(a, _top(p, a))]
            solid = Part.Face(Part.makePolygon(points + points[:1])).extrude(side * width)
            # backing: bevel the top so it does not stick out above the two roof surfaces that meet here
            for q in (planes["left" if sx > 0 else "right"], planes["front" if sy > 0 else "back"]):
                far = q["ub"] + 2 * width
                solid = solid.cut(_prism(q, [(q["ua"] - 2 * width, _top(q, q["ua"] - 2 * width)), (far, _top(q, far)),
                                             (far, 100000), (q["ua"] - 2 * width, 100000)], -50000, 200000))
            for support in supports:
                solid = solid.cut(support)
            for other in hips:
                solid = solid.cut(other)
            solid = max(solid.Solids, key=lambda s: s.Volume)
            hips.append(solid)
            frame.add(f"Hip rafter {number_}", solid, f"{width:g}x{h:g}", math.hypot((c - a) * math.sqrt(2),
                      _under(p, c) - _under(p, a)), "hip cuts")

    rafters, count = [], {}
    for plane_name, p in planes.items():
        if hipped:
            first, last = (0, length) if p["axis"] == "x" else (inset, span - inset)
            positions = _positions(first, last, b, data["spacing_actual"] or spacing)
        else:
            positions = data["positions"]
        region = _region(plane_name, span, length, overhang, inset) if hipped else None
        side_label = plane_name
        for y in positions:
            solid = _band(p, p["ua"], p["ub"], 0, _rise(p), y, b)
            if region is not None:
                solid = solid.common(region)
            for other in supports + hips:
                if solid.BoundBox.intersect(other.BoundBox):
                    solid = solid.cut(other)
            if not solid.Solids:
                continue
            count[plane_name] = count.get(plane_name, 0) + 1
            box_ = max(solid.Solids, key=lambda s: s.Volume).BoundBox
            run = (box_.XLength if p["axis"] == "x" else box_.YLength)
            rafter = frame.add(f"Rafter {count[plane_name]} {side_label}", solid, f"{b:g}x{h:g}",
                               run * math.sqrt(1 + p["slope"] ** 2) + h * p["slope"],
                               f"plumb cuts {90 - math.degrees(math.atan(p['slope'])):.0f} deg", rafter=True,
                               plane=plane_name, y=round(y, 3))
            rafters.append(rafter)

    collars = 0
    if collar_height is not None:
        if shape != "gable":
            raise fail("collar beams are built for gable roofs")
        p = planes["left"]
        hc = number(collar_section, "collar_section", 60, 300)
        c = number(collar_height, "collar_height", _under(p, 0) + 50, 20000)
        if c + hc > ridge_top - rh:
            raise fail(f"the collar beam would reach the ridge purlin: collar_height at most {ridge_top - rh - hc:.0f}")
        u0 = (c - p["z0"]) / p["slope"]
        u1 = (c + hc - p["z0"]) / p["slope"]
        for number_, y in enumerate(data["positions"], 1):
            solid = _prism(p, [(u0, c), (span - u0, c), (span - u1, c + hc), (u1, c + hc)], y, b)
            frame.add(f"Collar beam {number_}", solid, f"{b:g}x{hc:g}", span - 2 * u0,
                      f"both ends {math.degrees(math.atan(p['slope'])):.0f} deg")
            collars += 1

    gables = []
    if gable_thickness:
        from freecad_ai_bridge import bim_ops

        if shape == "shed":
            p = planes["main"]
            outline = [(0, 0), (span, 0), (span, _under(p, span)), (0, _under(p, 0))]
        elif shape == "mansard":
            low, up = planes["left lower"], planes["left upper"]
            knee = _under(low, break_width)
            outline = [(0, 0), (span, 0), (span, _under(low, 0)), (span - break_width, knee), (span / 2, _under(up, span / 2)),
                       (break_width, knee), (0, _under(low, 0))]
        elif shape == "half_hip":
            p = planes["left"]
            outline = [(0, 0), (span, 0), (span, _under(p, 0)), (span - inset, hip_start), (inset, hip_start), (0, _under(p, 0))]
        else:
            p = planes["left"]
            outline = [(0, 0), (span, 0), (span, _under(p, 0)), (span / 2, _under(p, span / 2)), (0, _under(p, 0))]
        for index, y in enumerate((0, length - gable_thickness), 1):
            points = [V(x, y, z) for x, z in outline]
            wall = Part.Face(Part.makePolygon(points + points[:1])).extrude(V(0, gable_thickness, 0))
            for support in supports:
                if wall.BoundBox.intersect(support.BoundBox):
                    wall = wall.cut(support)
            solid = doc.addObject("Part::Feature", "GableBase")
            solid.Label = f"Gable {index} base"
            solid.Shape = one_solid(max(wall.Solids, key=lambda s: s.Volume), "gable wall")
            solid.Placement = place.multiply(solid.Placement)
            doc.recompute()
            made = bim_ops.create_wall(doc.Name, {"base": {"kind": "object", "name": solid.Name}}, f"Gable wall {index}")
            if solid.ViewObject:
                solid.ViewObject.Visibility = False
            gables.append(made["name"])

    group.addProperty("App::PropertyString", PROPERTY, "MCP")
    setattr(group, PROPERTY, json.dumps({"kind": "roof_frame", "shape": shape, "span": span, "length": length, "b": b,
                                         "overhang": overhang, "planes": planes, "position": list(place.Base),
                                         "openings": [], "covered": False, "inset": inset}))
    group.setEditorMode(PROPERTY, 1)
    doc.recompute()
    volume = sum(doc.getObject(n).Shape.Volume for n in frame.names) / 1e9
    result = {"name": group.Name, "shape": shape, "members": len(frame.names), "rafters": len(rafters), "collar_beams": collars,
              "volume_m3": round(volume, 3), "spacing": round(data["spacing_actual"], 1), "gable_walls": gables,
              "planes": list(planes), "warnings": []}
    if ridge_top is not None:
        result["ridge_height"] = round(ridge_top, 1)
    if collars:
        result["clear_height_above_walls"] = collar_height
    if shape == "half_hip":
        result["hip_starts_at"] = round(hip_start, 1)
    if shape == "mansard":
        result["warnings"].append("The break purlins need posts or a wall below them; these are not built.")
    return result


def _frame(doc, frame_name):
    group, data = lookup(doc, frame_name, "roof_frame")
    place = FreeCAD.Placement(V(*data["position"]), FreeCAD.Rotation())
    return group, data, _Frame(doc, group, place)


def _plane(data, side):
    planes = data["planes"]
    if not planes:
        raise fail("roof windows and dormers go on sloped roofs", "precondition_failed")
    name = side if side in planes else next((n for n in (f"{side} lower", "main") if n in planes), None)
    if name is None:
        raise fail(f"side must be one of {', '.join(planes)}")
    return name, planes[name]


def _trim(doc, data, frame, plane_name, p, u0, u1, y0, y1, tb):
    """Cut the rafters in the opening and set trimmers (Wechsel) above and below, between the rafters beside it."""
    b = data["b"]
    rafters = []
    for obj in frame.group.Group:
        item = json.loads(getattr(obj, PROPERTY)) if PROPERTY in obj.PropertiesList else {}
        if item.get("rafter") and item.get("plane") == plane_name:
            rafters.append((item["y"], obj, item))
    cut = [entry for entry in rafters if entry[0] < y1 and entry[0] + b > y0]
    left = [y + b for y, _o, _i in rafters if y + b <= y0 + 1e-6]
    right = [y for y, _o, _i in rafters if y >= y1 - 1e-6]
    if not left or not right:
        raise fail("the opening needs a whole rafter on each side: move it away from the gable")
    ya, yb = max(left), min(right)
    for other in data["openings"]:
        if other["plane"] == plane_name and other["y0"] < yb and other["y1"] > ya and other["u0"] < u1 and other["u1"] > u0:
            raise fail("this roof opening overlaps an existing one", "precondition_failed")
    if u0 - tb < p["ua"] or u1 + tb > p["ub"] - 50:
        raise fail(f"the opening must stay between {p['ua'] + tb:.0f} and {p['ub'] - 50 - tb:.0f} mm from the eave wall")
    rise = _rise(p)
    for _y, obj, item in cut:
        local = obj.Shape.copy()
        local.Placement = frame.place.inverse().multiply(local.Placement)
        hole = _prism(p, [(u0 - tb, -50000), (u1 + tb, -50000), (u1 + tb, 50000), (u0 - tb, 50000)], item["y"] - 1, b + 2)
        pieces = sorted(local.cut(hole).Solids, key=lambda s: s.BoundBox.ZMin)
        if not pieces:
            frame.group.removeObject(obj)
            doc.removeObject(obj.Name)
            continue
        solid = pieces[0].copy()
        solid.Placement = solid.Placement
        obj.Shape = solid
        obj.Placement = frame.place
        short = dict(item, length=round(solid.BoundBox.XLength * math.sqrt(1 + p["slope"] ** 2), 0), rafter=False,
                     name=f"{item['name']} (trimmed)")
        update(obj, short)
        obj.Label = short["name"]
        for extra in pieces[1:]:
            frame.add(f"{item['name']} upper end", extra, item["section"],
                      extra.BoundBox.XLength * math.sqrt(1 + p["slope"] ** 2), item["cuts"])
    for label, ua, ub in (("lower", u0 - tb, u0), ("upper", u1, u1 + tb)):
        frame.add(f"Trimmer {label} {plane_name}", _band(p, ua, ub, 0, rise, ya, yb - ya), f"{tb:g}x{p['h']:g}", yb - ya,
                  "square")
    return ya, yb, len(cut)


def _remember(group, data, plane_name, u0, u1, y0, y1):
    data["openings"].append({"plane": plane_name, "u0": u0, "u1": u1, "y0": y0, "y1": y1})
    update(group, data)


def add_roof_window(frame_name: str = None, side: str = "left", position: float = None, width: float = 780.0,
                    height: float = 1180.0, distance: float = 900.0, doc_name: str = None) -> dict:
    """A roof window in a slope: rafters trimmed with Wechsel, frame and glass lying in the roof surface."""
    doc = _get_doc(doc_name)
    group, data, frame = _frame(doc, frame_name)
    plane_name, p = _plane(data, side)
    if data["covered"]:
        raise fail("add windows and dormers before the covering", "precondition_failed")
    width = number(width, "width", 300, 3000)
    height = number(height, "height", 300, 3000)
    position = number(position, "position", 0, data["length"])
    cosine = 1 / math.sqrt(1 + p["slope"] ** 2)
    u0 = number(distance, "distance", -2000, 20000)
    u1 = u0 + height * cosine
    ya, yb, cut = _trim(doc, data, frame, plane_name, p, u0, u1, position, position + width, 80.0)
    rise = _rise(p)
    border = 70.0
    outer = _band(p, u0, u1, rise, rise + 90, position, width)
    inner = _band(p, u0 + border * cosine, u1 - border * cosine, rise - 5, rise + 100, position + border, width - 2 * border)
    frame.part(f"Roof window frame {len(data['openings']) + 1}", one_solid(outer.cut(inner), "window frame"))
    glass = frame.part(f"Roof window glass {len(data['openings']) + 1}",
                       one_solid(_band(p, u0 + border * cosine, u1 - border * cosine, rise + 40, rise + 60,
                                       position + border, width - 2 * border), "glass"))
    if glass.ViewObject:
        glass.ViewObject.Transparency = 60
    _remember(group, data, plane_name, u0 - 80, u1 + 80, ya, yb)
    doc.recompute()
    return {"name": group.Name, "rafters_trimmed": cut, "opening_between_rafters": round(yb - ya, 1),
            "sill_above_wall": round(_top(p, u0), 0), "warnings": []}


def add_dormer(frame_name: str = None, side: str = "left", position: float = None, width: float = 1800.0,
               kind: str = "shed", distance: float = 800.0, front_height: float = 1200.0, dormer_pitch: float = None,
               doc_name: str = None) -> dict:
    """A shed or gable dormer: opening with Wechsel, front posts and header, cheeks, its own rafters and a window."""
    doc = _get_doc(doc_name)
    group, data, frame = _frame(doc, frame_name)
    plane_name, p = _plane(data, side)
    if data["covered"]:
        raise fail("add windows and dormers before the covering", "precondition_failed")
    if p["axis"] != "x":
        raise fail("dormers go on the long sides")
    if kind not in ("shed", "gable"):
        raise fail("kind must be shed or gable")
    width = number(width, "width", 800, 8000)
    position = number(position, "position", 0, data["length"])
    height = number(front_height, "front_height", 500, 3000)
    u0 = number(distance, "distance", -1000, 20000)
    tb, post, header = 100.0, 100.0, 120.0
    s = p["slope"]
    front = u0 - tb
    zt = _top(p, u0) + height
    y0, y1 = position, position + width
    if kind == "shed":
        pitch = number(dormer_pitch if dormer_pitch is not None else 15, "dormer_pitch", 3, 60)
        sd = math.tan(math.radians(pitch))
        if sd >= s - 0.08:
            raise fail("a shed dormer must be clearly flatter than the roof")
        u1 = u0 + height / (s - sd)
    else:
        pitch = number(dormer_pitch if dormer_pitch is not None else math.degrees(math.atan(s)), "dormer_pitch", 10, 60)
        sd = math.tan(math.radians(pitch))
        peak = zt + width / 2 * sd
        u1 = u0 + (peak + 80 - _top(p, u0)) / s
    ya, yb, cut = _trim(doc, data, frame, plane_name, p, u0, min(u1, p["ub"] - 160), y0, y1, tb)
    if u1 > p["ub"] - 50:
        raise fail(f"the dormer would reach over the ridge: lower front_height or move it down (needs {u1:.0f}, "
                   f"slope ends at {p['ub']:.0f})")
    trim_solid = _below(p, front - 600, u1 + 600, y0 - 600, width + 1200)
    index = len(data["openings"]) + 1

    def flat(ua, ub, za, zb, ya_, dy):
        return _prism(p, [(ua, za), (ub, za), (ub, zb), (ua, zb)], ya_, dy)

    def standing(solid):
        return max(solid.cut(trim_solid).Solids, key=lambda s_: s_.Volume)

    for number_, y in enumerate((y0, y1 - post), 1):
        solid = standing(flat(front, front + post, _top(p, front) - 200, zt - header, y, post))
        frame.add(f"Dormer {index} post {number_}", solid, f"{post:g}x{post:g}", solid.BoundBox.ZLength, "foot on the slope")
    head = flat(front, front + post, zt - header, zt, y0, width)
    frame.add(f"Dormer {index} header", head, f"{post:g}x{header:g}", width, "square")
    uc = u0 + height / s  # where the eave of the dormer walls meets the roof
    for number_, y in enumerate((y0, y1 - 60), 1):
        corner = (u1, _top(p, u1)) if kind == "shed" else (uc, zt)
        cheek = _prism(p, [(u0, _top(p, u0)), (u0, zt), corner], y, 60)
        frame.part(f"Dormer {index} cheek {number_}", one_solid(cheek, "cheek"))
    thick, rb = 100.0, 60.0
    if kind == "shed":
        start = front - 250
        for number_, y in enumerate(_positions(y0, y1, rb, 700), 1):
            solid = _prism(p, [(start, zt + (start - u0) * sd), (u1 + 400, zt + (u1 + 400 - u0) * sd),
                               (u1 + 400, zt + (u1 + 400 - u0) * sd + thick), (start, zt + (start - u0) * sd + thick)], y, rb)
            solid = standing(solid.cut(head))  # notched over the header
            frame.add(f"Dormer {index} rafter {number_}", solid, f"{rb:g}x{thick:g}",
                      solid.BoundBox.XLength / math.cos(math.radians(pitch)), "ends on the main roof")
    else:
        mid = (y0 + y1) / 2
        ridge_w = 80.0
        ridge = standing(flat(front - 200, u1 + 400, peak - 60, peak + 80, mid - ridge_w / 2, ridge_w))
        frame.add(f"Dormer {index} ridge", ridge, f"{ridge_w:g}x140", ridge.BoundBox.XLength, "ends on the main roof")
        over = 150.0
        stations = _positions(front - 200, u1, rb, 700)
        for number_, u in enumerate(stations, 1):
            for label, edge, sign in (("a", y0, 1), ("b", y1, -1)):
                eave = edge - sign * over
                points = [_point(p, u, eave, zt - over * sd), _point(p, u, mid, peak), _point(p, u, mid, peak + thick),
                          _point(p, u, eave, zt - over * sd + thick)]
                solid = Part.Face(Part.makePolygon(points + points[:1])).extrude(V(p["dir"] * rb, 0, 0))
                rest = solid.cut(trim_solid).cut(ridge)
                if rest.Solids and max(x.Volume for x in rest.Solids) > 1e5:
                    frame.add(f"Dormer {index} rafter {number_}{label}", rest, f"{rb:g}x{thick:g}",
                              (width / 2 + over) / math.cos(math.radians(pitch)), "ridge and eave plumb")
        gable_points = [_point(p, front, y0, zt), _point(p, front, mid, peak), _point(p, front, y1, zt)]
        gable = Part.Face(Part.makePolygon(gable_points + gable_points[:1])).extrude(V(p["dir"] * 60, 0, 0)).cut(ridge)
        frame.part(f"Dormer {index} gable", one_solid(max(gable.Solids, key=lambda x: x.Volume), "dormer gable"))
    # the window between the posts
    sill = _top(p, front + 60) + 20
    if zt - header - sill > 250:
        outer = flat(front + 20, front + 70, sill, zt - header, y0 + post, width - 2 * post)
        inner = flat(front, front + 90, sill + 60, zt - header - 60, y0 + post + 60, width - 2 * post - 120)
        frame.part(f"Dormer {index} window frame", one_solid(outer.cut(inner), "window frame"))
        glass = frame.part(f"Dormer {index} window glass",
                           one_solid(flat(front + 35, front + 55, sill + 60, zt - header - 60, y0 + post + 60,
                                          width - 2 * post - 120), "glass"))
        if glass.ViewObject:
            glass.ViewObject.Transparency = 60
    _remember(group, data, plane_name, front, u1 + tb, ya, yb)
    doc.recompute()
    return {"name": group.Name, "kind": kind, "rafters_trimmed": cut, "meets_roof_at": round(u1, 0),
            "window_height": round(max(0.0, zt - header - sill), 0), "warnings": []}


def create_covering(frame_name: str = None, insulation: float = 0.0, batten_spacing: float = 340.0,
                    tiles_per_m2: float = 10.0, sheet_name: str = None, doc_name: str = None) -> dict:
    """Counter battens, tile battens and insulation between the rafters, with a quantity list."""
    doc = _get_doc(doc_name)
    group, data, frame = _frame(doc, frame_name)
    if data["covered"]:
        raise fail("this roof already has its covering", "precondition_failed")
    insulation = number(insulation, "insulation", 0, 400)
    batten_spacing = number(batten_spacing, "batten_spacing", 100, 600)
    tiles_per_m2 = number(tiles_per_m2, "tiles_per_m2", 0, 100)
    if data["shape"] == "flat":
        return _cover_flat(doc, group, data, frame, insulation, sheet_name)
    b, shape = data["b"], data["shape"]
    rafters = {}
    for obj in group.Group:
        item = json.loads(getattr(obj, PROPERTY)) if PROPERTY in obj.PropertiesList else {}
        if item.get("plane") is not None:
            rafters.setdefault(item["plane"], []).append((item["y"], obj))
    area = counter_m = batten_m = insulation_m2 = 0.0
    warnings = []
    for plane_name, p in data["planes"].items():
        rise = _rise(p)
        cosine = 1 / math.sqrt(1 + p["slope"] ** 2)
        y0, y1 = p["y0"], p["y1"]
        if shape in ("hip", "half_hip"):
            region = _region(plane_name, data["span"], data["length"], data["overhang"], data.get("inset", 0.0))
            y0, y1 = -data["overhang"], (data["length"] if p["axis"] == "x" else data["span"]) + data["overhang"]
        else:
            region = None
        holes = [_prism(p, [(o["u0"], -50000), (o["u1"], -50000), (o["u1"], 50000), (o["u0"], 50000)], o["y0"],
                        o["y1"] - o["y0"]) for o in data["openings"] if o["plane"] == plane_name]

        def clipped(solid):
            if region is not None:
                solid = solid.common(region)
            for hole in holes:
                solid = solid.cut(hole)
            return list(solid.Solids)

        counters = []
        for y, _obj in rafters.get(plane_name, []):
            counters += clipped(_band(p, p["ua"], p["ub"], rise, rise + 24 / cosine, y, b))
        battens = []
        u = p["ua"]
        while u <= p["ub"] - 48 * cosine + 1e-6:
            battens += clipped(_band(p, u, u + 48 * cosine, rise + 24 / cosine, rise + 54 / cosine, y0, y1 - y0))
            u += batten_spacing * cosine
        slab = _band(p, p["ua"], p["ub"], rise, rise + 1, y0, y1 - y0)
        volume = sum(s.Volume for s in clipped(slab))
        area += volume / cosine / 1e6  # the slab is 1 mm high: its volume is the plan area
        counter_m += sum(s.Volume / (b * 24) for s in counters) / 1000
        batten_m += sum(s.Volume / (48 * 30) for s in battens) / 1000
        if counters:
            frame.part(f"Counter battens {plane_name}", Part.makeCompound(counters))
        if battens:
            frame.part(f"Tile battens {plane_name}", Part.makeCompound(battens))
        if insulation and p["axis"] == "x":
            if insulation > p["h"]:
                raise fail("the insulation between the rafters cannot be thicker than the rafter height")
            ys = sorted(y for y, _o in rafters.get(plane_name, []))
            fields = []
            thick = insulation / cosine
            for a, c in zip(ys, ys[1:]):
                if c - a - b < 20:
                    continue
                solid = _band(p, max(p["ua"], 0.0), p["ub"] - 100, rise - thick, rise, a + b, c - a - b)
                for obj in group.Group:  # keep clear of trimmers and purlins
                    local = obj.Shape.copy()
                    local.Placement = frame.place.inverse().multiply(local.Placement)
                    if solid.BoundBox.intersect(local.BoundBox):
                        solid = solid.cut(local)
                fields += clipped(solid)
            if fields:
                insulation_m2 += sum(s.Volume for s in fields) / insulation / 1e6
                made = frame.part(f"Insulation {plane_name}", Part.makeCompound(fields))
                if made.ViewObject:
                    made.ViewObject.ShapeColor = (0.95, 0.85, 0.35)
    if insulation and shape in ("hip", "half_hip"):
        warnings.append("Insulation is only placed on the long sides.")
    if any(o for o in data["openings"]):
        warnings.append("Dormer roofs and cheeks are not covered: add their area by hand.")
    tiles = int(math.ceil(area * tiles_per_m2 * 1.05))
    rows = [("Item", "Quantity", "Unit"), ("Roof area", f"{area:.1f}", "m2"), ("Underlay with 10 % overlap", f"{area * 1.1:.1f}", "m2"),
            (f"Counter battens {b:g}x24", f"{counter_m:.1f}", "m"), ("Tile battens 48x30", f"{batten_m:.1f}", "m"),
            ("Tiles incl. 5 % waste", tiles, "pcs"), ("Insulation", f"{insulation_m2:.1f}", "m2"),
            ("Insulation thickness", f"{insulation:g}", "mm")]
    table = sheet(doc, "RoofList", sheet_name or "Roof quantities", rows)
    data["covered"] = True
    update(group, data)
    doc.recompute()
    return {"name": group.Name, "sheet": table["name"], "area_m2": round(area, 1), "batten_m": round(batten_m, 1),
            "counter_batten_m": round(counter_m, 1), "tiles": tiles, "insulation_m2": round(insulation_m2, 1),
            "warnings": warnings}
