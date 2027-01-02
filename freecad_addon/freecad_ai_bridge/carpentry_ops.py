"""Stair planning, timber list and floor plan (toolset "carpentry")."""

import json
import math

import FreeCAD
import Part

from freecad_ai_bridge import carpentry_math
from freecad_ai_bridge.mech_support import PROPERTY, calculate, fail, feature, number, one_solid, sheet
from freecad_ai_bridge.part_support import _get_doc


def design_stair(floor_height: float = None, available_run: float = None, steps: int = None, step_length: float = 630.0,
                 width: float = 900.0) -> dict:
    return calculate(carpentry_math.stair, floor_height, available_run, steps, step_length, width)


def check_timber(span: float = None, length: float = None, pitch: float = None, spacing: float = 800.0,
                 rafter_width: float = 80.0, rafter_height: float = 180.0, dead_load: float = 1.0, snow_load: float = 0.85,
                 wind_load: float = 0.5, ridge_width: float = 140.0, ridge_height: float = 200.0, posts: int = 1) -> dict:
    return calculate(carpentry_math.timber_estimate, span, length, pitch, spacing, rafter_width, rafter_height, dead_load,
                     snow_load, wind_load, ridge_width, ridge_height, posts)


def list_timber(sheet_name: str = None, doc_name: str = None) -> dict:
    """The cutting list of all timbers as a spreadsheet."""
    doc = _get_doc(doc_name)
    rows = {}
    for obj in doc.Objects:
        if PROPERTY not in obj.PropertiesList:
            continue
        item = json.loads(getattr(obj, PROPERTY) or "{}")
        if item.get("kind") != "timber":
            continue
        key = (item["section"], item["length"], item["cuts"])
        row = rows.setdefault(key, {"quantity": 0, "names": []})
        row["quantity"] += 1
        row["names"].append(item["name"])
    if not rows:
        raise fail("there are no timbers in this document", "precondition_failed", doc)
    table = [("Member", "Qty", "Section mm", "Length mm", "Cuts", "Volume m3")]
    total = 0.0
    for (section, length, cuts), row in sorted(rows.items()):
        width, height = (float(v) for v in section.split("x"))
        volume = width * height * length * row["quantity"] / 1e9
        total += volume
        table.append((row["names"][0].rsplit(" ", 2)[0] if row["quantity"] > 1 else row["names"][0], row["quantity"], section,
                      f"{length:g}", cuts, f"{volume:.3f}"))
    table.append(("Total", "", "", "", "", f"{total:.3f}"))
    result = sheet(doc, "TimberList", sheet_name or "Timber list", table)
    return dict(result, volume_m3=round(total, 3), warnings=[])


def create_floor_plan(rooms: list = None, openings: list = None, height: float = 2600.0, outer_thickness: float = 300.0,
                      inner_thickness: float = 115.0, spaces: bool = True, doc_name: str = None) -> dict:
    """Walls, doors, windows and rooms from rectangles on the wall axes, as native BIM objects."""
    from freecad_ai_bridge import bim_ops

    doc = _get_doc(doc_name)
    height = number(height, "height", 1500, 8000)
    outer = number(outer_thickness, "outer_thickness", 50, 800)
    inner = number(inner_thickness, "inner_thickness", 50, 500)
    segments = calculate(carpentry_math.walls, rooms)
    rooms = [dict(room, name=room.get("name") or f"room {index}") for index, room in enumerate(rooms, 1)]
    places = [(entry, *calculate(carpentry_math.opening_place, rooms, segments, entry)) for entry in openings or []]
    made_walls = []
    for index, (orientation, at, a, b, is_inner) in enumerate(segments, 1):
        points = [[a, at, 0], [b, at, 0]] if orientation == "h" else [[at, a, 0], [at, b, 0]]
        spec = {"base": {"kind": "points", "points": points}, "width": inner if is_inner else outer, "height": height}
        wall = bim_ops.create_wall(doc.Name, spec, f"{'Inner' if is_inner else 'Outer'} wall {index}")
        made_walls.append(wall["name"])
    made_openings = []
    for number_, (entry, segment, offset) in enumerate(places, 1):
        door = entry.get("type") == "door"
        result = bim_ops.create_opening(
            doc.Name, made_walls[segment], "Simple door" if door else "Open 2-pane", entry["width"],
            entry.get("height") or (2100 if door else 1200), offset, 0.0 if door else entry.get("sill", 900.0),
            f"{'Door' if door else 'Window'} {number_}")
        made_openings.append(result["name"])
    made_rooms = []
    for room in rooms:
        thickness = [outer, outer, outer, outer]  # south, north, west, east
        for k, (side, orientation, at, low, high) in enumerate((
                ("south", "h", room["y"], room["x"], room["x"] + room["width"]),
                ("north", "h", room["y"] + room["depth"], room["x"], room["x"] + room["width"]),
                ("west", "v", room["x"], room["y"], room["y"] + room["depth"]),
                ("east", "v", room["x"] + room["width"], room["y"], room["y"] + room["depth"]))):
            if any(s[0] == orientation and abs(s[1] - at) < 1e-6 and s[4] and s[2] < high - 1 and s[3] > low + 1 for s in segments):
                thickness[k] = inner
        clear_w = room["width"] - (thickness[2] + thickness[3]) / 2
        clear_d = room["depth"] - (thickness[0] + thickness[1]) / 2
        entry = {"name": room["name"], "area_m2": round(clear_w * clear_d / 1e6, 2)}
        if spaces:
            box = doc.addObject("Part::Feature", "RoomBase")
            box.Label = f"{room['name']} volume"
            box.Shape = Part.makeBox(clear_w, clear_d, height, FreeCAD.Vector(room["x"] + thickness[2] / 2,
                                                                             room["y"] + thickness[0] / 2, 0))
            space = bim_ops.create_space(doc.Name, room["name"], base=box.Name)
            if box.ViewObject:
                box.ViewObject.Visibility = False
            entry["space"] = space["name"]
        made_rooms.append(entry)
    doc.recompute()
    return {"name": made_walls[0], "walls": made_walls, "openings": made_openings, "rooms": made_rooms,
            "floor_area_m2": round(sum(r["area_m2"] for r in made_rooms), 2), "warnings": []}


def _prism(points, z, thickness):
    vectors = [FreeCAD.Vector(x, y, z) for x, y in points]
    return Part.Face(Part.makePolygon(vectors + vectors[:1])).extrude(FreeCAD.Vector(0, 0, thickness))


def create_stair(floor_height: float = None, shape: str = "straight", turn: str = "landing", width: float = 900.0,
                 steps: int = None, step_length: float = 630.0, first_flight: int = None, winders: int = None,
                 gap: float = 100.0, construction: str = "timber", tread_thickness: float = 50.0, slab: float = 250.0,
                 headroom: float = 2000.0, position: list = None, rotation: float = 0.0, name: str = "Stair",
                 doc_name: str = None) -> dict:
    """Straight, quarter or half turn stair with a landing or winders, and the stairwell opening it needs."""
    doc = _get_doc(doc_name)
    width = number(width, "width", 500, 3000)
    if construction not in ("timber", "massive"):
        raise fail("construction must be timber or massive")
    thickness = number(tread_thickness, "tread_thickness", 20, 200)
    rotation = number(rotation, "rotation", -360, 360)
    plan = calculate(carpentry_math.stair_layout, floor_height, shape, turn, width, steps, step_length, first_flight,
                     winders, gap, slab, headroom)
    riser, going = floor_height / plan["steps"], step_length - 2 * floor_height / plan["steps"]
    mirrored = shape.endswith("right")
    mirror = FreeCAD.Vector(0, width / 2, 0)
    place = FreeCAD.Placement(FreeCAD.Vector(*(position or [0, 0, 0])), FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), rotation))
    group = doc.addObject("App::DocumentObjectGroup", "Stair")
    group.Label = name
    names, footprint = [], []

    def add(label, solid, data):
        if mirrored:
            solid = solid.mirror(mirror, FreeCAD.Vector(0, 1, 0))
        obj = feature(doc, "Step", label, one_solid(solid, label), data, place)
        group.addObject(obj)
        names.append(obj.Name)
        return obj

    turn_clip = None
    if plan["turn_box"]:
        x0, y0, x1, y1 = plan["turn_box"]
        turn_clip = _prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], -100, floor_height + 200)
    newel = None
    if plan["turn_box"] and turn == "winder":
        x0 = plan["turn_box"][0]
        cy = width + gap / 2 if shape.startswith("half") else width
        radius = 60.0
        newel = Part.makeCylinder(radius, floor_height, FreeCAD.Vector(x0, cy, 0))
    for tread in plan["treads"]:
        top = tread["top"]
        low = 0.0 if construction == "massive" else top - thickness
        solid = _prism(tread["outline"], low, top - low)
        if tread["kind"] != "tread":
            solid = solid.common(turn_clip)
        if newel is not None and solid.BoundBox.intersect(newel.BoundBox):
            solid = solid.cut(newel)
        solid = max(solid.Solids, key=lambda s: s.Volume)
        shown = solid.mirror(mirror, FreeCAD.Vector(0, 1, 0)) if mirrored else solid
        footprint.append((tread["number"], shown.BoundBox))
        label = f"{name} {tread['kind']} {tread['number']}"
        add(label, solid, {"kind": "stair_step", "group": group.Name, "top": round(top, 1), "turn": tread["kind"]})
    if newel is not None:
        add(f"{name} newel", newel, {"kind": "stair_part", "group": group.Name})
    if construction == "timber":
        # closed stringers beside the straight flights
        board, depth = 50.0, 280.0
        flights = [(1, 0.0, [(0, 0), (width - board, 0)])]
        first = plan["flights"][0]

        def stringer(label, along, start, count, base_z, offset):
            if count < 1:
                return
            end = count * going
            slope = riser / going
            nose = [(0, base_z + riser), (end, base_z + riser + end * slope)]
            points = [(nose[0][0], nose[0][1]), (nose[1][0], nose[1][1]), (nose[1][0], nose[1][1] - depth),
                      (nose[0][0], nose[0][1] - depth)]
            vectors = [along(start, u, offset, z) for u, z in points]
            direction = along(start, 0, offset + board, 0) - along(start, 0, offset, 0)
            solid = Part.Face(Part.makePolygon(vectors + vectors[:1])).extrude(direction)
            solid = solid.common(Part.makeBox(1e5, 1e5, floor_height + 500, FreeCAD.Vector(-5e4, -5e4, 0)))
            for tread in plan["treads"]:  # the treads are housed into the stringer
                cutter = _prism(tread["outline"], tread["top"] - thickness, thickness)
                if tread["kind"] == "tread" and solid.BoundBox.intersect(cutter.BoundBox):
                    solid = solid.cut(cutter)
            if newel is not None:
                solid = solid.cut(newel)  # and into the newel
            if solid.Solids:
                add(label, max(solid.Solids, key=lambda s: s.Volume), {"kind": "stair_part", "group": group.Name})

        def run_x(_start, u, y, z):
            return FreeCAD.Vector(u, y, z)

        for offset, label in ((0.0, "a"), (width - board, "b")):
            stringer(f"{name} stringer 1{label}", run_x, 0, first, 0.0, offset)
        if len(plan["flights"]) > 1:
            second = plan["flights"][1]
            base_z = riser * (first + plan["turn_treads"])
            corner = first * going
            if shape.startswith("half"):
                def back(_start, u, y, z):
                    return FreeCAD.Vector(corner - u, y, z)
                for offset, label in ((width + gap, "a"), (2 * width + gap - board, "b")):
                    stringer(f"{name} stringer 2{label}", back, 0, second, base_z, offset)
            else:
                def side(_start, u, x, z):
                    return FreeCAD.Vector(x, width + u, z)
                for offset, label in ((corner, "a"), (corner + width - board, "b")):
                    stringer(f"{name} stringer 2{label}", side, 0, second, base_z, offset)
    opening = None
    if plan["open_treads"]:
        boxes = [b for n, b in footprint if n in plan["open_treads"]]
        opening = [round(min(b.XMin for b in boxes), 1), round(min(b.YMin for b in boxes), 1),
                   round(max(b.XMax for b in boxes), 1), round(max(b.YMax for b in boxes), 1)]
    doc.recompute()
    return {"name": group.Name, "shape": shape, "turn": turn if shape != "straight" else None, "steps": plan["steps"],
            "riser": plan["riser"], "going": plan["going"], "flights": plan["flights"], "turn_treads": plan["turn_treads"],
            "parts": len(names), "stairwell_opening": opening, "open_from_tread": plan["open_from_tread"],
            "headroom_mm": headroom, "warnings": plan["warnings"]}
