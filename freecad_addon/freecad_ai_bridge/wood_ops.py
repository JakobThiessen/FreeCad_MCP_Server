"""Cabinets: panels, joints, checks, cut list and sheet layout (toolset "woodwork")."""

import json
import math

import FreeCAD
import Part

from freecad_ai_bridge import wood_math
from freecad_ai_bridge.mech_support import PROPERTY, Z, calculate, fail, feature, lookup, number, one_solid, sheet, update
from freecad_ai_bridge.part_support import _get_doc


def design(width: float = None, height: float = None, depth: float = None, thickness: float = 18.0,
           material: str = "chipboard", back_thickness: float = 8.0, shelves: int = 1, doors: int = 0, drawers: int = 0,
           plinth: float = 0.0, shelf_load_kg: float = 20.0) -> dict:
    result = calculate(wood_math.cabinet, width, height, depth, thickness, material, back_thickness, shelves, doors, drawers,
                       plinth, shelf_load_kg)
    result["cut_list"] = wood_math.cut_list(result["panels"])
    return result


def _box(position, size):
    return Part.makeBox(*size, FreeCAD.Vector(*position))


def create_cabinet(width: float = None, height: float = None, depth: float = None, thickness: float = 18.0,
                   material: str = "chipboard", back_thickness: float = 8.0, shelves: int = 1, doors: int = 0,
                   drawers: int = 0, plinth: float = 0.0, hole_rows: bool = True, position: list = None,
                   name: str = "Cabinet", doc_name: str = None) -> dict:
    """All panels as separate solids in a group, with back groove and rows of shelf holes (system 32)."""
    doc = _get_doc(doc_name)
    plan = calculate(wood_math.cabinet, width, height, depth, thickness, material, back_thickness, shelves, doors, drawers,
                     plinth)
    base = FreeCAD.Vector(*(position or [0, 0, 0]))
    group = doc.addObject("App::DocumentObjectGroup", "Cabinet")
    group.Label = name
    groove = plan["groove"]
    t = float(thickness)
    # the groove tool: the back panel itself, reaching into the four boards around it
    back = next(p for p in plan["panels"] if p["name"] == "back")
    groove_tool = _box(back["position"], back["size"])
    names = {}
    for item in plan["panels"]:
        shape = _box(item["position"], item["size"])
        if item["name"] in ("side left", "side right", "bottom", "top"):
            shape = shape.cut(groove_tool)
        if item["name"].startswith("side") and hole_rows and shelves:
            inside = t if item["name"] == "side left" else width - t
            drill = FreeCAD.Vector(-1 if item["name"] == "side left" else 1, 0, 0)
            holes = []
            z = plinth + t + 96
            while z < height - t - 96:
                for y in (37.0, groove["y"] - 37.0):
                    holes.append(Part.makeCylinder(2.5, 12, FreeCAD.Vector(inside, y, z), drill))
                z += 32
            if holes:
                shape = shape.cut(Part.makeCompound(holes))
        data = dict(item, kind="panel", cabinet=group.Name)
        obj = feature(doc, "Panel", f"{name} {item['name']}", one_solid(shape, item["name"]), data,
                      FreeCAD.Placement(base, FreeCAD.Rotation()))
        group.addObject(obj)
        names[item["name"]] = obj.Name
    group.addProperty("App::PropertyString", PROPERTY, "MCP")
    setattr(group, PROPERTY, json.dumps({"kind": "cabinet", "parts": names, "origin": list(base), "depth": depth,
                                         "width": width}))
    group.setEditorMode(PROPERTY, 1)
    doc.recompute()
    return {"name": group.Name, "panels": names, "mass_kg": plan["mass_kg"], "shelf_sag": plan["shelf_sag"],
            "warnings": plan["warnings"]}


def _contact(first, second):
    """The face where the end of one board meets the face of the other: axis, plane, direction and common rectangle."""
    a, b = first.BoundBox, second.BoundBox
    low = [(a.XMin, b.XMin), (a.YMin, b.YMin), (a.ZMin, b.ZMin)]
    high = [(a.XMax, b.XMax), (a.YMax, b.YMax), (a.ZMax, b.ZMax)]
    for axis in range(3):
        for sign, plane, other in ((1, high[axis][0], low[axis][1]), (-1, low[axis][0], high[axis][1])):
            if abs(plane - other) > 0.01:
                continue
            spans = [(max(low[k]), min(high[k])) for k in range(3) if k != axis]
            if all(top - bottom > 1 for bottom, top in spans):
                return axis, plane, sign, spans
    return None


def joint(first_name: str, second_name: str, kind: str = "dowel", count: int = None, doc_name: str = None) -> dict:
    """Join the end of the first board to the face of the second: dowels, cam fittings, tenons or dovetails."""
    doc = _get_doc(doc_name)
    first, one = lookup(doc, first_name, "panel")
    second, two = lookup(doc, second_name, "panel")
    if kind not in ("dowel", "cam", "biscuit", "tenon", "dovetail"):
        raise fail("kind must be dowel, cam, biscuit, tenon or dovetail")
    base = first.Placement
    if not base.isSame(second.Placement, 1e-7):
        raise fail("both boards need the same placement: move them together", "precondition_failed")
    # everything below is calculated in the boards' own coordinates
    shape1, shape2 = first.Shape.copy(), second.Shape.copy()
    shape1.Placement = shape2.Placement = FreeCAD.Placement()
    found = _contact(shape1, shape2)
    if found is None:
        raise fail("the end of the first board does not touch the second board", "precondition_failed")
    axis, plane, sign, spans = found
    across = [k for k in range(3) if k != axis]
    along = 0 if spans[0][1] - spans[0][0] >= spans[1][1] - spans[1][0] else 1
    u, v = across[along], across[1 - along]  # u: along the joint, v: through the thickness of the first board
    (u0, u1), (v0, v1) = spans[along], spans[1 - along]
    length, thick = u1 - u0, v1 - v0
    box2 = shape2.BoundBox
    through = (box2.XLength, box2.YLength, box2.ZLength)[axis]
    if count is None:
        count = max(2, min(12, int(length // 128) + 1))
    if not isinstance(count, int) or not 1 <= count <= 40:
        raise fail("count must be 1..40")

    def point(a, b, c):
        values = [0.0, 0.0, 0.0]
        values[axis], values[u], values[v] = a, b, c
        return FreeCAD.Vector(*values)

    forward = point(sign, 0, 0)
    middle = (v0 + v1) / 2
    inset = min(40.0, length / (count * 2))
    stations = [u0 + length / 2] if count == 1 else [u0 + inset + k * (length - 2 * inset) / (count - 1) for k in range(count)]
    extras = []
    if kind == "dowel":
        diameter = 8.0 if thick >= 14 else 6.0
        deep_face = min(12.0, through - 4)
        for s in stations:
            start = point(plane, s, middle)
            shape2 = shape2.cut(Part.makeCylinder(diameter / 2, deep_face, start, forward))
            shape1 = shape1.cut(Part.makeCylinder(diameter / 2, 30 - deep_face + 2, start, forward * -1))
            extras.append((f"Dowel {diameter:g}x30", Part.makeCylinder(diameter / 2, 29, start - forward * (29 - deep_face + 0.5),
                                                                        forward)))
    elif kind == "biscuit":
        # Lamello: a lens shaped wafer, half in each board; #20 is 56 x 23 x 4, #0 is 47 x 15 x 4
        big = through >= 15 and length / count >= 62
        label, half, radius = ("#20", 11.5, 39.9) if big else ("#0", 7.5, 40.6)
        if through < half + 3.5 or thick < 10:
            raise fail("biscuits need a board of at least 10 mm and 11 mm depth behind the joint")

        def lens(s, reach, height):
            discs = []
            for side in (-1, 1):
                centre = point(plane + side * (radius - half), s, middle - height / 2)
                discs.append(Part.makeCylinder(radius + reach - half, height, centre, point(0, 0, 1)))
            return discs[0].common(discs[1])

        for s in stations:
            slot = lens(s, half + 0.5, 4.0)
            shape1, shape2 = shape1.cut(slot), shape2.cut(slot)
            extras.append((f"Biscuit {label}", one_solid(lens(s, half, 3.9), "the biscuit")))
    elif kind == "cam":
        if thick < 15:
            raise fail("cam fittings need boards of at least 15 mm")
        for s in stations:
            start = point(plane, s, middle)
            shape2 = shape2.cut(Part.makeCylinder(2.5, min(11.0, through - 3), start, forward))
            shape1 = shape1.cut(Part.makeCylinder(4.0, 34.0, start, forward * -1))
            face = point(plane - sign * 34.0, s, v0)
            shape1 = shape1.cut(Part.makeCylinder(7.5, 12.5, face, point(0, 0, 1)))
    else:
        width = length / (2 * count + 1)
        flare = width * 0.15 if kind == "dovetail" else 0.0
        depth_ = through
        thickness_cut = thick if kind == "dovetail" else min(thick, max(6.0, thick / 3))
        low_v = middle - thickness_cut / 2
        for k in range(count):
            s = u0 + (2 * k + 1) * width
            corners = [point(plane, s + flare, low_v), point(plane, s + width - flare, low_v),
                       point(plane + sign * depth_, s + width, low_v), point(plane + sign * depth_, s, low_v)]
            pin = Part.Face(Part.makePolygon(corners + corners[:1])).extrude(point(0, 0, thickness_cut))
            shape2 = shape2.cut(pin)
            shape1 = shape1.fuse(pin)
    for obj, shape, label in ((first, shape1, "first"), (second, shape2, "second")):
        obj.Shape = one_solid(shape.removeSplitter(), f"the {label} board")
        obj.Placement = base
    made = []
    for label, shape in extras:
        item = feature(doc, "Dowel", label, shape, {"kind": "fitting", "name": label}, base)
        made.append(item.Name)
        group = doc.getObject(one.get("cabinet", ""))
        if group is not None:
            group.addObject(item)
    if kind in ("tenon", "dovetail"):  # the tenons make the first board longer in the cut list
        box = shape1.BoundBox
        one["length"] = max(one["length"], round(max(box.XLength, box.YLength, box.ZLength), 2))
    one.setdefault("joints", []).append({"to": second.Name, "kind": kind, "count": count})
    update(first, one)
    doc.recompute()
    warnings = ["Cam fittings are modelled as holes only; take the drill distances from the fitting maker."] if kind == "cam" else []
    return {"name": first.Name, "first": first.Name, "second": second.Name, "kind": kind, "count": count,
            "fittings": made, "warnings": warnings}


def _holes(shape):
    """Drilled holes of a board in its own coordinates: (axis index, centre, radius, start, end)."""
    shape = shape.copy()
    shape.Placement = FreeCAD.Placement()
    found = {}
    for face in shape.Faces:
        surface = face.Surface
        if surface.__class__.__name__ != "Cylinder":
            continue
        u0, u1 = face.ParameterRange[:2]
        if u1 - u0 < 1.8:
            continue  # a short arc: the curved ground of a biscuit slot, not a hole
        direction = surface.Axis
        axis = max(range(3), key=lambda k: abs(direction[k]))
        if abs(direction[axis]) < 0.999:
            continue
        centre = surface.Center
        middle = face.BoundBox.Center
        probe = FreeCAD.Vector(centre.x, centre.y, centre.z)
        probe[axis] = middle[axis]
        if shape.isInside(probe, 1e-6, True):
            continue  # a round edge or a pin, not a hole
        box = face.BoundBox
        low, high = (box.XMin, box.XMax) if axis == 0 else (box.YMin, box.YMax) if axis == 1 else (box.ZMin, box.ZMax)
        across = tuple(round(centre[k], 2) for k in range(3) if k != axis)
        key = (axis, across, round(surface.Radius, 2))
        for span in found.setdefault(key, []):
            if low <= span[1] + 0.01 and high >= span[0] - 0.01:
                span[0], span[1] = min(span[0], low), max(span[1], high)
                break
        else:
            found[key].append([low, high])
    holes = []
    for (axis, across, radius), spans in found.items():
        for low, high in spans:
            centre = [0.0, 0.0, 0.0]
            for k, value in zip((k for k in range(3) if k != axis), across):
                centre[k] = value
            centre[axis] = low
            holes.append((axis, FreeCAD.Vector(*centre), radius, low, high))
    return shape, holes


def _drilling(name, obj, min_edge, min_web, min_wall):
    """Holes too close to an edge, to each other or to the other face."""
    shape, holes = _holes(obj.Shape)
    box = shape.BoundBox
    lows, highs = (box.XMin, box.YMin, box.ZMin), (box.XMax, box.YMax, box.ZMax)
    problems, solids = [], []
    for axis, centre, radius, low, high in holes:
        where = f"{name}: hole {2 * radius:g} mm at ({centre.x:.0f}, {centre.y:.0f}, {centre.z:.0f})"
        direction = FreeCAD.Vector()
        direction[axis] = 1
        solids.append(Part.makeCylinder(radius, high - low, centre, direction))
        for k in (k for k in range(3) if k != axis):
            rest = min(centre[k] - lows[k], highs[k] - centre[k]) - radius
            if rest < min_edge - 0.01:
                problems.append(f"{where} leaves only {max(rest, 0):.1f} mm to the edge.")
        open_low, open_high = low - lows[axis] < 0.01, highs[axis] - high < 0.01
        if open_low != open_high:
            wall = highs[axis] - high if open_low else low - lows[axis]
            if wall < min_wall - 0.01:
                problems.append(f"{where} leaves only {wall:.1f} mm to the other face.")
    for i, (axis, centre, radius, low, high) in enumerate(holes):
        for j in range(i + 1, len(holes)):
            other_axis, other, other_radius, other_low, other_high = holes[j]
            if axis != other_axis and sorted((round(radius, 1), round(other_radius, 1))) == [4.0, 7.5]:
                continue  # the bolt of a cam fitting runs into its housing on purpose
            # cheap test first: OpenCascade distances for every pair take minutes on a drilled side panel
            first, second = solids[i].BoundBox, solids[j].BoundBox
            if max(second.XMin - first.XMax, first.XMin - second.XMax, second.YMin - first.YMax,
                   first.YMin - second.YMax, second.ZMin - first.ZMax, first.ZMin - second.ZMax) >= min_web:
                continue
            if axis == other_axis:
                across = math.hypot(*(centre[k] - other[k] for k in range(3) if k != axis)) - radius - other_radius
                along = max(other_low - high, low - other_high)
                gap = math.hypot(max(across, 0.0), max(along, 0.0))
                merged = across < -0.01 and along < -0.01
            else:
                gap = solids[i].distToShape(solids[j])[0]
                merged = gap < 0.01 and solids[i].common(solids[j]).Volume > 0.1
            at = f"near ({other.x:.0f}, {other.y:.0f}, {other.z:.0f})"
            if merged:
                problems.append(f"{name}: two holes run into each other {at}.")
            elif 0.01 <= gap < min_web - 0.01:
                problems.append(f"{name}: only {gap:.1f} mm between two holes {at}.")
    return problems, len(holes)


def check(cabinet_name: str, min_edge: float = 3.0, min_web: float = 4.0, min_wall: float = 3.0,
          doc_name: str = None) -> dict:
    """Collisions of the panels (also doors open and drawers out) and the distances of all drilled holes."""
    doc = _get_doc(doc_name)
    group, data = lookup(doc, cabinet_name, "cabinet")
    panels = {name: doc.getObject(obj) for name, obj in data["parts"].items()}
    panels = {name: obj for name, obj in panels.items() if obj is not None}
    problems = []

    def clash(moved, others, when):
        for name, shape in moved.items():
            for other, item in others.items():
                if not shape.BoundBox.intersect(item.Shape.BoundBox):
                    continue
                volume = shape.common(item.Shape).Volume
                if volume > 1.0:
                    problems.append(f"{name} and {other} overlap by {volume:.0f} mm^3 {when}.")

    min_edge, min_web, min_wall = (number(v, n, 0, 30) for v, n in
                                   ((min_edge, "min_edge"), (min_web, "min_web"), (min_wall, "min_wall")))
    drilled = 0
    for name, obj in panels.items():
        found, count = _drilling(name, obj, min_edge, min_web, min_wall)
        problems += found
        drilled += count
    names = list(panels)
    for index, name in enumerate(names):
        clash({name: panels[name].Shape}, {other: panels[other] for other in names[index + 1:]}, "when closed")
    origin = FreeCAD.Vector(*data["origin"])
    for name in names:
        if name.startswith("door"):
            shape = panels[name].Shape.copy()
            box = shape.BoundBox
            right = (box.XMin + box.XMax) / 2 > origin.x + data["width"] / 2
            hinge = FreeCAD.Vector(box.XMax if right else box.XMin, box.YMin, 0)
            shape.rotate(hinge, Z, 90 if right else -90)
            clash({name: shape}, {k: v for k, v in panels.items() if k != name and not k.startswith("door")}, "with the door open")
    for number_ in sorted({name.split()[1] for name in names if name.startswith("drawer")}):
        own = [name for name in names if name.startswith(f"drawer {number_} ")]
        moved = {}
        for name in own:
            shape = panels[name].Shape.copy()
            shape.translate(FreeCAD.Vector(0, -0.7 * data["depth"], 0))
            moved[name] = shape
        clash(moved, {k: v for k, v in panels.items() if k not in own}, "with the drawer pulled out")
    return {"name": group.Name, "ok": not problems, "problems": problems, "panels": len(panels), "holes": drilled, "warnings": []}


def _panels(doc, cabinet_name):
    panels = []
    if cabinet_name:
        _group, data = lookup(doc, cabinet_name, "cabinet")
        candidates = [doc.getObject(name) for name in data["parts"].values()]
    else:
        candidates = list(doc.Objects)
    for obj in candidates:
        if obj is None or PROPERTY not in obj.PropertiesList:
            continue
        item = json.loads(getattr(obj, PROPERTY) or "{}")
        if item.get("kind") == "panel":
            panels.append(item)
    if not panels:
        raise fail("there are no panels in this document", "precondition_failed", doc)
    return panels


def cut_list(cabinet_name: str = None, sheet_name: str = None, doc_name: str = None) -> dict:
    """Cut list of the panels as a spreadsheet."""
    doc = _get_doc(doc_name)
    data = wood_math.cut_list(_panels(doc, cabinet_name))
    rows = [("Names", "Qty", "Length", "Width", "Thickness", "Material", "Edges")]
    rows += [(", ".join(r["names"]), r["quantity"], f"{r['length']:g}", f"{r['width']:g}", f"{r['thickness']:g}",
              r["material"], r["edges"]) for r in data["rows"]]
    rows += [("Area m2", f"{data['area_m2']:g}"), ("Edge banding m", f"{data['edge_banding_m']:g}")]
    table = sheet(doc, "CutList", sheet_name or "Cut list", rows)
    return dict(data, name=table["name"], cell_range=table["cell_range"], warnings=[])


def nesting(cabinet_name: str = None, sheet_length: float = 2800.0, sheet_width: float = 2070.0, kerf: float = 3.2,
            keep_grain: bool = True, doc_name: str = None) -> dict:
    """Distribute the panels on raw boards, per material and thickness."""
    doc = _get_doc(doc_name)
    groups = {}
    for item in _panels(doc, cabinet_name):
        groups.setdefault((item["material"], item["thickness"]), []).append((item["name"], item["length"], item["width"]))
    result = []
    for (material, thickness), pieces in sorted(groups.items()):
        plan = calculate(wood_math.nest, pieces, sheet_length, sheet_width, kerf, keep_grain)
        result.append(dict(plan, material=material, thickness=thickness))
    return {"boards": result, "sheets": sum(item["sheets"] for item in result), "warnings": []}
