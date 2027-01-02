"""Laser cutting: profile, plate check, finger boxes, tabs and slots, engraving and export (toolset "laser")."""

import json
import math

import FreeCAD
import Part

from freecad_ai_bridge import laser_math, wood_math
from freecad_ai_bridge.mech_support import PROPERTY, calculate, fail, feature, number, one_solid
from freecad_ai_bridge.part_support import _bundled_font, _get_doc, _get_object

V = FreeCAD.Vector


def _data(obj):
    if PROPERTY in obj.PropertiesList:
        return json.loads(getattr(obj, PROPERTY) or "{}")
    return {}


def _stored(doc):
    for obj in doc.Objects:
        if _data(obj).get("kind") == "laser_profile":
            return obj, _data(obj)["values"]
    return None, None


def _profile(doc):
    return _stored(doc)[1] or laser_math.profile()


def set_profile(material: str = "plywood_3", thickness: float = None, kerf: float = None, sheet: list = None,
                min_web: float = None, clearance: float = None, doc_name: str = None) -> dict:
    """Store material and machine values in the document; the other laser tools use them."""
    doc = _get_doc(doc_name)
    values = calculate(laser_math.profile, material, thickness, kerf, sheet, min_web, clearance)
    obj = _stored(doc)[0]
    if obj is None:
        obj = doc.addObject("App::FeaturePython", "LaserProfile")
        obj.addProperty("App::PropertyString", PROPERTY, "MCP")
        obj.setEditorMode(PROPERTY, 1)
    obj.Label = f"Laser profile {values['material']}"
    setattr(obj, PROPERTY, json.dumps({"kind": "laser_profile", "values": values}))
    doc.recompute()
    return {"name": obj.Name, "values": values, "warnings": []}


def _plate(doc, obj_name):
    """The object, its large face (global coordinates), the normal and the thickness."""
    obj = _get_object(obj_name, doc.Name)
    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull() or len(shape.Solids) != 1:
        raise fail(f"'{obj_name}' needs exactly one solid", "precondition_failed", doc)
    planar = [f for f in shape.Faces if isinstance(f.Surface, Part.Plane)]
    if not planar:
        raise fail(f"'{obj_name}' has no flat face", "precondition_failed", doc)
    face = max(planar, key=lambda f: f.Area)
    normal = face.normalAt(0, 0)
    levels = [v.Point.dot(normal) for v in shape.Vertexes]
    top = face.CenterOfMass.dot(normal)
    thickness = top - min(levels)
    if thickness < 0.05 or max(levels) - top > 1e-6:
        raise fail(f"'{obj_name}' is not a flat plate", "precondition_failed", doc)
    return obj, face, normal, thickness


def check(obj_name: str, doc_name: str = None) -> dict:
    """Can this part be cut from one sheet: flat, constant thickness, square edges, webs, holes and size."""
    doc = _get_doc(doc_name)
    values = _profile(doc)
    obj, face, normal, thickness = _plate(doc, obj_name)
    problems = []
    if abs(thickness - values["thickness"]) > 0.05:
        problems.append(f"Thickness {thickness:g} mm does not match the material ({values['thickness']:g} mm).")
    flat = slanted = 0
    base = face.CenterOfMass.dot(normal) - thickness
    for other in obj.Shape.Faces:
        if isinstance(other.Surface, Part.Plane):
            cosine = abs(other.normalAt(0, 0).dot(normal))
            if cosine > 0.999:
                level = other.CenterOfMass.dot(normal)
                if min(abs(level - base), abs(level - base - thickness)) > 1e-4:
                    flat += 1
                continue
            if cosine < 1e-4:
                continue
        elif isinstance(other.Surface, Part.Cylinder) and abs(other.Surface.Axis.dot(normal)) > 0.999:
            continue
        elif isinstance(other.Surface, Part.SurfaceOfExtrusion) and abs(other.Surface.Direction.dot(normal)) > 0.999:
            continue
        slanted += 1
    if flat:
        problems.append(f"{flat} face(s) are pockets or steps: a laser cuts through or engraves, it does not mill.")
    if slanted:
        problems.append(f"{slanted} face(s) are not square to the plate (chamfer, slant or curved surface).")
    wires = face.Wires
    narrow = None
    for index, wire in enumerate(wires):
        for other in wires[index + 1:]:
            gap = wire.distToShape(other)[0]
            narrow = gap if narrow is None else min(narrow, gap)
    if narrow is not None and narrow < values["min_web"] - 1e-6:
        problems.append(f"A web of {narrow:.2f} mm is below {values['min_web']:g} mm and may burn or break.")
    small = 0
    outer = face.OuterWire
    for wire in wires:
        if not wire.isSame(outer) and min(Part.Face(wire).BoundBox.XLength + Part.Face(wire).BoundBox.YLength,
                                          wire.Length / 2) < thickness:
            small += 1
    if small:
        problems.append(f"{small} opening(s) are smaller than the thickness.")
    length, width = _size(face, normal)
    sheet = values["sheet"]
    if not (max(length, width) <= max(sheet) + 1e-6 and min(length, width) <= min(sheet) + 1e-6):
        problems.append(f"The part ({length:.0f} x {width:.0f}) does not fit on the sheet {sheet[0]:g} x {sheet[1]:g}.")
    return {"ok": not problems, "problems": problems, "thickness": round(thickness, 3), "size": [round(length, 2), round(width, 2)],
            "openings": len(wires) - 1, "smallest_web": None if narrow is None else round(narrow, 2), "warnings": []}


def _flatten(face, normal):
    """A placement that brings the face into the XY plane."""
    return FreeCAD.Placement(V(), FreeCAD.Rotation(normal, V(0, 0, 1)))


def _size(face, normal):
    flat = face.copy()
    flat.Placement = _flatten(face, normal).multiply(flat.Placement)
    box = flat.BoundBox
    return box.XLength, box.YLength


def box(length: float = None, width: float = None, height: float = None, finger: float = None, lid: bool = True,
        position: list = None, name: str = "Box", doc_name: str = None) -> dict:
    """Six (or five) plates with finger joints; the outer size is length x width x height."""
    doc = _get_doc(doc_name)
    values = _profile(doc)
    t = values["thickness"]
    size = [number(length, "length", 4 * t, 2000), number(width, "width", 4 * t, 2000), number(height, "height", 4 * t, 2000)]
    finger = number(finger if finger is not None else 3 * t, "finger", 1.5 * t, 500)
    base = FreeCAD.Placement(V(*(position or [0, 0, 0])), FreeCAD.Rotation())
    L, W, H = size
    # name: (axis of the normal, coordinate of the plate's lower face)
    plates = {"bottom": (2, 0), "top": (2, H - t), "front": (1, 0), "back": (1, W - t), "left": (0, 0), "right": (0, L - t)}
    if not lid:
        del plates["top"]

    def cube(ranges):
        return Part.makeBox(*(b - a for a, b in ranges), V(*(a for a, _b in ranges)))

    # every plate is built from what it owns: its middle, every second finger of each edge and some corners
    owned = {}
    for label, (axis, low) in plates.items():
        ranges = [(t, size[k] - t) for k in range(3)]
        ranges[axis] = (low, low + t)
        owned[label] = [cube(ranges)]

    def edge_plates(a, la, b, lb):
        return [n for n, (axis, low) in plates.items() if (axis == a and low == la) or (axis == b and low == lb)]

    for a, b in ((0, 1), (0, 2), (1, 2)):
        run = 3 - a - b  # direction of the common edge
        borders = calculate(laser_math.fingers, size[run] - 2 * t, finger)
        for la in (0, size[a] - t):
            for lb in (0, size[b] - t):
                sharing = edge_plates(a, la, b, lb)
                if not sharing:
                    continue
                for index in range(len(borders) - 1):
                    ranges = [None, None, None]
                    ranges[a], ranges[b] = (la, la + t), (lb, lb + t)
                    ranges[run] = (t + borders[index], t + borders[index + 1])
                    owned[sharing[index % len(sharing)]].append(cube(ranges))
    # the corner cubes belong to one plate each: bottom and top first, then front and back
    for x in (0, L - t):
        for y in (0, W - t):
            for z in (0, H - t):
                corner = [(x, x + t), (y, y + t), (z, z + t)]
                owners = [n for n, (axis, low) in plates.items() if abs(corner[axis][0] - low) < 1e-9]
                if owners:
                    owned[owners[0]].append(cube(corner))
    shapes = {label: pieces[0].fuse(pieces[1:]) for label, pieces in owned.items()}
    group = doc.addObject("App::DocumentObjectGroup", "LaserBox")
    group.Label = name
    made = {}
    for label, shape in shapes.items():
        shape = shape.removeSplitter()
        obj = feature(doc, "Plate", f"{name} {label}", one_solid(shape, label),
                      {"kind": "laser_plate", "group": group.Name, "thickness": t}, base)
        group.addObject(obj)
        made[label] = obj.Name
    doc.recompute()
    return {"name": group.Name, "plates": made, "inner": [round(v - 2 * t, 2) for v in size], "finger": finger,
            "thickness": t, "warnings": []}


def tabs(first_name: str, second_name: str, count: int = None, tab_width: float = None, doc_name: str = None) -> dict:
    """Tabs on the edge of the first plate and matching slots in the second plate it stands on."""
    doc = _get_doc(doc_name)
    values = _profile(doc)
    first, _face1, normal1, t1 = _plate(doc, first_name)
    second, _face2, normal2, t2 = _plate(doc, second_name)
    if abs(normal1.dot(normal2)) > 1e-4:
        raise fail("the two plates must stand at a right angle", "precondition_failed")
    levels = [v.Point.dot(normal2) for v in second.Shape.Vertexes]
    low, high = min(levels), max(levels)
    own = [v.Point.dot(normal2) for v in first.Shape.Vertexes]
    if abs(min(own) - high) < 0.01:
        toward, plane = normal2 * -1, high
    elif abs(max(own) - low) < 0.01:
        toward, plane = normal2, low
    else:
        raise fail("an edge of the first plate must stand on a face of the second", "precondition_failed")
    edge = normal1.cross(normal2)
    edge.normalize()
    touching = [v.Point for v in first.Shape.Vertexes if abs(v.Point.dot(normal2) - plane) < 0.01]
    u = [p.dot(edge) for p in touching]
    across = [p.dot(normal1) for p in touching]
    u0, u1, n0 = min(u), max(u), min(across)
    length = u1 - u0
    width = number(tab_width if tab_width is not None else max(3 * t1, 8), "tab_width", 2, 500)
    if count is None:
        count = max(1, int(length // (3 * width)))
    if not isinstance(count, int) or not 1 <= count <= 50 or count * width > length - 2:
        raise fail("the tabs do not fit on this edge: fewer or narrower tabs")

    def block(a0, a1, b0, b1, c0, c1):
        points = [edge * a + normal1 * b + normal2 * plane + toward * c0 for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]
        return Part.Face(Part.makePolygon(points + points[:1])).extrude(toward * (c1 - c0))

    shape1, shape2 = first.Shape.copy(), second.Shape.copy()
    clearance = values["clearance"]
    for index in range(count):
        centre = u0 + length * (index + 0.5) / count
        shape1 = shape1.fuse(block(centre - width / 2, centre + width / 2, n0, n0 + t1, 0, t2))
        shape2 = shape2.cut(block(centre - width / 2 - clearance, centre + width / 2 + clearance, n0 - clearance,
                                  n0 + t1 + clearance, -0.01, t2 + 0.01))
    for obj, shape in ((first, shape1), (second, shape2)):
        place = obj.Placement
        solid = one_solid(shape.removeSplitter(), obj.Label)
        solid.Placement = place.inverse().multiply(solid.Placement)
        obj.Shape = solid
        obj.Placement = place
    doc.recompute()
    return {"name": first.Name, "first": first.Name, "second": second.Name, "tabs": count, "tab_width": width,
            "slot": [round(width + 2 * clearance, 3), round(t1 + 2 * clearance, 3)], "warnings": []}


def engrave(obj_name: str, text: str = None, height: float = 6.0, offset: list = None, doc_name: str = None) -> dict:
    """Text on the large face of a plate as outlines for the engraving layer; default text is the object's label."""
    doc = _get_doc(doc_name)
    obj, face, normal, _t = _plate(doc, obj_name)
    text = text if text is not None else obj.Label
    if not text.strip() or len(text) > 200:
        raise fail("text must have 1..200 characters")
    height = number(height, "height", 1, 300)
    font = calculate(_bundled_font)
    wires = [wire for char in Part.makeWireString(text, str(font.parent) + "/", font.name, height, 0) for wire in char]
    if not wires:
        raise fail("the text produced no outlines")
    letters = Part.makeCompound(wires)
    flat = face.copy()
    turn = _flatten(face, normal)
    flat.Placement = turn.multiply(flat.Placement)
    box_, mark = flat.BoundBox, letters.BoundBox
    dx, dy = offset or [0.0, 0.0]
    at = V((box_.XMin + box_.XMax - mark.XMin - mark.XMax) / 2 + dx, (box_.YMin + box_.YMax - mark.YMin - mark.YMax) / 2 + dy,
           box_.ZMax - mark.ZMin)
    letters.translate(at)
    inside = letters.BoundBox
    warnings = []
    if inside.XMin < box_.XMin or inside.XMax > box_.XMax or inside.YMin < box_.YMin or inside.YMax > box_.YMax:
        warnings.append("The text reaches beyond the plate: use a smaller height.")
    letters.Placement = turn.inverse().multiply(letters.Placement)
    mark_obj = feature(doc, "Engraving", f"{obj.Label} engraving", letters, {"kind": "laser_engrave", "plate": obj.Name, "text": text},
                       FreeCAD.Placement())
    doc.recompute()
    return {"name": mark_obj.Name, "text": text, "plate": obj.Name,
            "size": [round(inside.XLength, 1), round(inside.YLength, 1)], "warnings": warnings}


def _path_of(wire, layer):
    edges = wire.OrderedEdges
    if len(edges) == 1 and isinstance(edges[0].Curve, Part.Circle) and edges[0].isClosed():
        centre = edges[0].Curve.Center
        return ("circle", layer, (centre.x, centre.y), edges[0].Curve.Radius)
    points = wire.discretize(Deflection=0.02)
    closed = wire.isClosed()
    if closed and (points[0] - points[-1]).Length < 1e-6:
        points = points[:-1]
    return ("line", layer, [(p.x, p.y) for p in points], closed)


def _moved(item, dx, dy):
    if item[0] == "circle":
        return (item[0], item[1], (item[2][0] + dx, item[2][1] + dy), item[3])
    return (item[0], item[1], [(x + dx, y + dy) for x, y in item[2]], item[3])


def export(path: str = None, obj_names: list = None, format: str = None, overwrite: bool = False, gap: float = 2.0,
           doc_name: str = None) -> dict:
    """Outlines of the plates, grown by half the kerf (holes shrunk), laid out on sheets; engravings on their own layer."""
    from pathlib import Path

    doc = _get_doc(doc_name)
    values = _profile(doc)
    if not path or Path(path).suffix.lower() not in (".dxf", ".svg"):
        raise fail("path must be an absolute .dxf or .svg file")
    target = Path(path)
    format = target.suffix.lower()[1:]
    if not target.is_absolute() or not target.parent.is_dir() or (target.exists() and not target.is_file()):
        raise fail("path must be absolute, in an existing folder")
    gap = number(gap, "gap", 0, 50)
    if not obj_names:
        obj_names = [o.Name for o in doc.Objects if _data(o).get("kind") == "laser_plate"]
    if not obj_names:
        raise fail("name the plates in obj_names", "precondition_failed", doc)
    marks = {}
    for obj in doc.Objects:
        item = _data(obj)
        if item.get("kind") == "laser_engrave":
            marks.setdefault(item["plate"], []).append(obj)
    kerf = values["kerf"]
    parts = {}
    for name in obj_names:
        _obj, face, normal, thickness = _plate(doc, name)
        if abs(thickness - values["thickness"]) > 0.05:
            raise fail(f"'{name}' is {thickness:g} mm thick, the material {values['thickness']:g} mm: set laser_profile",
                       "precondition_failed", doc)
        turn = _flatten(face, normal)
        flat = face.copy()
        flat.Placement = turn.multiply(flat.Placement)
        level = flat.BoundBox.ZMin
        flat.translate(V(0, 0, -level))
        grown = flat.makeOffset2D(kerf / 2, join=2) if kerf else flat
        box_ = grown.BoundBox
        paths = [_path_of(w, "CUT") for f in grown.Faces for w in f.Wires]
        for mark in marks.get(name, []):
            letters = mark.Shape.copy()
            letters.Placement = turn.multiply(letters.Placement)
            paths += [_path_of(Part.Wire(w.Edges), "ENGRAVE") for w in letters.Wires]
        paths = [_moved(p, -box_.XMin, -box_.YMin) for p in paths]
        parts[name] = (paths, box_.XLength, box_.YLength)
    layout = calculate(wood_math.nest, [(name, length, width) for name, (_p, length, width) in parts.items()],
                       values["sheet"][0], values["sheet"][1], gap, False, 2.0)
    files = []
    for sheet_number in range(1, layout["sheets"] + 1):
        drawing = []
        for place in (p for p in layout["layout"] if p["sheet"] == sheet_number):
            paths, length, _width = parts[place["name"]]
            if place["turned"]:  # a quarter turn: (x, y) -> (width - y, x)
                turned_width = place["length"]
                paths = [(p[0], p[1], (turned_width - p[2][1], p[2][0]), p[3]) if p[0] == "circle"
                         else (p[0], p[1], [(turned_width - y, x) for x, y in p[2]], p[3]) for p in paths]
            drawing += [_moved(p, place["x"], place["y"]) for p in paths]
        file = target if layout["sheets"] == 1 else target.with_name(f"{target.stem}_{sheet_number}{target.suffix}")
        if file.exists() and not overwrite:
            raise fail(f"{file} exists; set overwrite", "precondition_failed")
        text = laser_math.dxf(drawing) if format == "dxf" else laser_math.svg(drawing, *values["sheet"])
        files.append((file, text))
    for file, text in files:
        file.write_text(text, encoding="ascii", newline="\n")
    return {"files": [str(f) for f, _t in files], "sheets": layout["sheets"], "kerf": kerf, "parts": len(parts),
            "engraved": sum(len(marks.get(name, [])) for name in parts), "warnings": []}


def coupon(position: list = None, doc_name: str = None) -> dict:
    """A test strip with slots of different widths; the best fitting slot gives the kerf and clearance."""
    doc = _get_doc(doc_name)
    values = _profile(doc)
    t = values["thickness"]
    offsets = (-0.2, -0.1, -0.05, 0.0, 0.05, 0.1, 0.2)
    plate = Part.makeBox(14 * len(offsets) + 4, 30, t)
    legend = []
    for index, delta in enumerate(offsets):
        slot = t + delta
        plate = plate.cut(Part.makeBox(slot, 15, t + 2, V(9 + 14 * index - slot / 2, -0.01, -1)))
        legend.append({"slot": index + 1, "width": round(slot, 3)})
    base = FreeCAD.Placement(V(*(position or [0, 0, 0])), FreeCAD.Rotation())
    strip = feature(doc, "Coupon", "Kerf test strip", one_solid(plate.removeSplitter(), "strip"), {"kind": "laser_plate"}, base)
    key = feature(doc, "Coupon", "Kerf test key", Part.makeBox(30, 30, t, V(0, 40, 0)), {"kind": "laser_plate"}, base)
    doc.recompute()
    return {"name": strip.Name, "plates": {"strip": strip.Name, "key": key.Name}, "legend": legend,
            "next": "Cut both, push the key into the slots; set kerf and clearance with laser_profile.", "warnings": []}
