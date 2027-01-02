"""Stair planning, timber roof and floor plan (toolset "carpentry")."""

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


def create_roof_frame(span: float = None, length: float = None, pitch: float = None, spacing: float = 800.0,
                      rafter_width: float = 80.0, rafter_height: float = 180.0, overhang: float = 500.0,
                      plate: float = 140.0, ridge_width: float = 140.0, ridge_height: float = 200.0, position: list = None,
                      name: str = "Roof frame", gable_thickness: float = None,
                      doc_name: str = None) -> dict:
    """Wall plates, ridge purlin and notched rafters as separate solids; the span is X, the ridge runs along Y."""
    doc = _get_doc(doc_name)
    data = calculate(carpentry_math.roof, span, length, pitch, spacing, rafter_width, rafter_height, overhang, plate,
                     ridge_width, ridge_height)
    base = FreeCAD.Placement(FreeCAD.Vector(*(position or [0, 0, 0])), FreeCAD.Rotation())
    if gable_thickness is not None:
        gable_thickness = number(gable_thickness, "gable_thickness", 30, min(800.0, length / 2))
    group = doc.addObject("App::DocumentObjectGroup", "RoofFrame")
    group.Label = name
    b, h = data["rafter"]
    slope, cosine = data["slope"], math.cos(math.radians(data["pitch"]))
    members, names = [], []

    def add(label, shape, section, long, note):
        item = {"kind": "timber", "name": label, "section": section, "length": round(long, 0), "cuts": note, "group": group.Name}
        obj = feature(doc, "Timber", label, one_solid(shape, label), item, base)
        group.addObject(obj)
        names.append(obj.Name)
        members.append(item)
        return obj

    plates = [Part.makeBox(plate, length, plate, FreeCAD.Vector(x, 0, 0)) for x in (0, span - plate)]
    rw, rh = data["ridge"]
    ridge = Part.makeBox(rw, length, rh, FreeCAD.Vector(span / 2 - rw / 2, 0, data["ridge_top"] - rh))
    for index, shape in enumerate(plates, 1):
        add(f"Wall plate {index}", shape, f"{plate:g}x{plate:g}", length, "square")
    add("Ridge purlin", ridge, f"{rw:g}x{rh:g}", length, "square")

    def under(x):
        return plate - data["notch_vertical"] + x * slope

    rise = h / cosine
    corners = [(-overhang, under(-overhang)), (span / 2, under(span / 2)), (span / 2, under(span / 2) + rise),
               (-overhang, under(-overhang) + rise)]
    for number_, y in enumerate(data["positions"], 1):
        for side in ("left", "right"):
            points = [FreeCAD.Vector(x if side == "left" else span - x, y, z) for x, z in corners]
            rafter = Part.Face(Part.makePolygon(points + points[:1])).extrude(FreeCAD.Vector(0, b, 0))
            for support in plates + [ridge]:
                rafter = rafter.cut(support)
            rafter = max(rafter.Solids, key=lambda s: s.Volume)
            add(f"Rafter {number_} {side}", rafter, f"{b:g}x{h:g}", data["rafter_length"],
                f"ridge {90 - data['pitch']:g} deg, notch {h / 3:.0f} mm on the wall plate")
    gables = []
    if gable_thickness:
        from freecad_ai_bridge import bim_ops

        # from the top of the walls (z = 0) up to the underside of the rafters; plates and ridge pass through
        outline = [(0, 0), (span, 0), (span, under(0)), (span / 2, under(span / 2)), (0, under(0))]
        for index, y in enumerate((0, length - gable_thickness), 1):
            points = [FreeCAD.Vector(x, y, z) for x, z in outline]
            wall = Part.Face(Part.makePolygon(points + points[:1])).extrude(FreeCAD.Vector(0, gable_thickness, 0))
            for support in plates + [ridge]:
                wall = wall.cut(support)
            solid = doc.addObject("Part::Feature", "GableBase")
            solid.Label = f"Gable {index} base"
            solid.Shape = one_solid(max(wall.Solids, key=lambda s: s.Volume), "gable wall")
            solid.Placement = base.multiply(solid.Placement)
            doc.recompute()
            made = bim_ops.create_wall(doc.Name, {"base": {"kind": "object", "name": solid.Name}}, f"Gable wall {index}")
            if solid.ViewObject:
                solid.ViewObject.Visibility = False
            gables.append(made["name"])
    group.addProperty("App::PropertyString", PROPERTY, "MCP")
    setattr(group, PROPERTY, json.dumps({"kind": "roof_frame", "parts": names}))
    group.setEditorMode(PROPERTY, 1)
    doc.recompute()
    volume = sum(doc.getObject(n).Shape.Volume for n in names) / 1e9
    return {"name": group.Name, "members": len(names), "rafters": 2 * len(data["positions"]), "volume_m3": round(volume, 3),
            "spacing": round(data["spacing_actual"], 1), "ridge_height": data["ridge_height_above_walls"], "gable_walls": gables, "warnings": []}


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
