"""Cabinet panels, shelf sag, cut list and sheet layout. No FreeCAD import. Lengths mm, loads kg.

Coordinates of a cabinet: X width, Y depth (front at 0), Z height, outer lower front left corner at the origin.
"""

import math

# modulus of elasticity in bending (N/mm^2), density (kg/m^3)
MATERIALS = {"chipboard": (2500, 650), "mdf": (3000, 750), "birch_plywood": (8000, 680), "spruce_glulam": (10000, 470),
             "beech_glulam": (12000, 700)}
CREEP = 2.0  # long term deflection of wood based panels under a constant load


def _number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be a number within {low:g}..{high:g}")
    return float(value)


def _count(value, name, high):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= high:
        raise ValueError(f"{name} must be a whole number 0..{high}")
    return value


def shelf_sag(span, depth, thickness, load_kg, material):
    """Deflection of a simply supported shelf under an even load, now and after creeping."""
    modulus, density = MATERIALS[material]
    own = density * span * depth * thickness * 1e-9
    line = (load_kg + own) * 9.81 / span
    inertia = depth * thickness ** 3 / 12
    instant = 5 * line * span ** 4 / (384 * modulus * inertia)
    return instant, instant * CREEP


def cabinet(width, height, depth, thickness=18.0, material="chipboard", back_thickness=8.0, shelves=1, doors=0, drawers=0,
            plinth=0.0, shelf_load_kg=20.0):
    """The panels of a carcass with their boxes (position and size) and the shelf deflection."""
    width, height, depth = (_number(v, n, 100, 5000) for v, n in ((width, "width"), (height, "height"), (depth, "depth")))
    t = _number(thickness, "thickness", 6, 60)
    back = _number(back_thickness, "back_thickness", 3, 25)
    if material not in MATERIALS:
        raise ValueError(f"material must be one of {', '.join(MATERIALS)}")
    shelves, doors, drawers = _count(shelves, "shelves", 20), _count(doors, "doors", 2), _count(drawers, "drawers", 10)
    plinth = _number(plinth, "plinth", 0, 300)
    load = _number(shelf_load_kg, "shelf_load_kg", 0, 1000)
    if doors and drawers:
        raise ValueError("choose doors or drawers, not both")
    inner_width, inner_height = width - 2 * t, height - plinth - 2 * t
    if inner_width < 50 or inner_height < 50:
        raise ValueError("the boards leave no inside space")
    panels, warnings = [], []
    groove, setback = min(8.0, t / 2), 10.0
    back_y = depth - setback - back

    def panel(name, position, size, grain, edges=""):
        # length runs along the grain, thickness is the smallest dimension
        thin = min(range(3), key=lambda k: size[k])
        others = [k for k in range(3) if k != thin]
        long = grain if grain in others else max(others, key=lambda k: size[k])
        short = next(k for k in others if k != long)
        panels.append({"name": name, "position": [round(v, 3) for v in position], "size": [round(v, 3) for v in size],
                       "length": round(size[long], 2), "width": round(size[short], 2), "thickness": round(size[thin], 2),
                       "edges": edges, "material": material})

    panel("side left", (0, 0, 0), (t, depth, height), 2, "front")
    panel("side right", (width - t, 0, 0), (t, depth, height), 2, "front")
    panel("bottom", (t, 0, plinth), (inner_width, depth, t), 0, "front")
    panel("top", (t, 0, height - t), (inner_width, depth, t), 0, "front")
    panel("back", (t - groove, back_y, plinth + t - groove), (inner_width + 2 * groove, back, inner_height + 2 * groove), 2)
    if plinth:
        panel("plinth", (t, 30, 0), (inner_width, t, plinth), 0)
    shelf_depth = back_y - 10
    for k in range(shelves):
        z = plinth + t + (k + 1) * inner_height / (shelves + 1) - t / 2
        panel(f"shelf {k + 1}", (t + 0.5, 10 if doors or drawers else 0, z), (inner_width - 1, shelf_depth - 10, t), 0, "front")
    if shelves and drawers:
        raise ValueError("a cabinet with drawers takes no shelves")
    front_z, front_h = plinth, height - plinth
    gap = 2.0
    for k in range(doors):
        each = (width - gap * (doors + 1)) / doors
        panel(f"door {k + 1}", (gap + k * (each + gap), -t - 1, front_z + gap), (each, t, front_h - 2 * gap), 2, "all four")
    if drawers:
        each = (front_h - gap * (drawers + 1)) / drawers
        if each < 80:
            raise ValueError("the drawers would be lower than 80 mm")
        side, slide, bottom = 12.0, 13.0, 6.0
        box_depth = math.floor((back_y - 10) / 50) * 50
        box_width = inner_width - 2 * slide
        for k in range(drawers):
            z = front_z + gap + k * (each + gap)
            panel(f"drawer {k + 1} front", (gap, -t - 1, z), (width - 2 * gap, t, each), 0, "all four")
            box_z = max(z + 15, plinth + t + 3) if k == 0 else z + 15
            box_h = min(each - 40, z + each - 10 - box_z)
            x0 = t + slide
            for label, x in (("left", x0), ("right", x0 + box_width - side)):
                panel(f"drawer {k + 1} side {label}", (x, -1, box_z), (side, box_depth, box_h), 1, "top")
            panel(f"drawer {k + 1} end front", (x0 + side, -1, box_z), (box_width - 2 * side, side, box_h), 0, "top")
            panel(f"drawer {k + 1} end back", (x0 + side, box_depth - side - 1, box_z), (box_width - 2 * side, side, box_h), 0, "top")
            panel(f"drawer {k + 1} bottom", (x0 + side, side - 1, box_z), (box_width - 2 * side, box_depth - 2 * side, bottom), 1)
    sag = None
    if shelves:
        instant, long = shelf_sag(inner_width - 1, shelf_depth - 10, t, load, material)
        allowed = inner_width / 300
        sag = {"load_kg": load, "span": round(inner_width - 1, 2), "instant_mm": round(instant, 2), "long_term_mm": round(long, 2),
               "guide_value_mm": round(allowed, 2)}
        if long > allowed:
            warnings.append(f"A shelf sags {long:.1f} mm with {load:g} kg over time (guide value {allowed:.1f} mm): use a "
                            "thicker or stiffer board, or a middle wall.")
    if doors == 1 and width > 600:
        warnings.append("A single door wider than 600 mm strains its hinges.")
    mass = sum(p["size"][0] * p["size"][1] * p["size"][2] for p in panels) * 1e-9 * MATERIALS[material][1]
    return {"panels": panels, "inner": [round(inner_width, 2), round(depth, 2), round(inner_height, 2)],
            "mass_kg": round(mass, 2), "shelf_sag": sag, "groove": {"depth": groove, "width": back, "y": round(back_y, 3)},
            "warnings": warnings}


def cut_list(panels):
    """Equal panels grouped, with area and edge banding length."""
    rows = {}
    for p in panels:
        key = (p["material"], p["thickness"], p["length"], p["width"], p.get("edges", ""))
        row = rows.setdefault(key, {"material": key[0], "thickness": key[1], "length": key[2], "width": key[3], "edges": key[4],
                                    "quantity": 0, "names": []})
        row["quantity"] += 1
        row["names"].append(p["name"])
    result = sorted(rows.values(), key=lambda r: (r["material"], -r["thickness"], -r["length"], -r["width"]))
    area = sum(r["quantity"] * r["length"] * r["width"] for r in result) / 1e6
    banding = 0.0
    for r in result:
        per = {"front": r["length"], "top": r["length"], "all four": 2 * (r["length"] + r["width"])}.get(r["edges"], 0)
        banding += per * r["quantity"]
    return {"rows": result, "area_m2": round(area, 3), "edge_banding_m": round(banding / 1000, 2)}


def nest(pieces, sheet_length, sheet_width, kerf=3.2, keep_grain=True, trim=10.0):
    """Lay rectangles on sheets in strips (guillotine cuts): pieces = [(name, length, width), ...], length along the grain."""
    sheet_length = _number(sheet_length, "sheet_length", 100, 10000)
    sheet_width = _number(sheet_width, "sheet_width", 100, 5000)
    kerf = _number(kerf, "kerf", 0, 10)
    trim = _number(trim, "trim", 0, 100)
    usable_l, usable_w = sheet_length - 2 * trim, sheet_width - 2 * trim
    items = []
    for name, length, width in pieces:
        turned = False
        if not keep_grain and width > length:
            length, width, turned = width, length, True
        if length > usable_l or width > usable_w:
            if not keep_grain and width <= usable_l and length <= usable_w:
                length, width, turned = width, length, not turned
            else:
                raise ValueError(f"'{name}' ({length:g} x {width:g}) does not fit on the sheet")
        items.append((name, length, width, turned))
    items.sort(key=lambda item: (-item[2], -item[1]))
    sheets = []  # each: list of strips [y, height, used length]
    placed = []
    for name, length, width, turned in items:
        target = None
        for s, strips in enumerate(sheets):
            for strip in strips:
                if width <= strip[1] and strip[2] + length <= usable_l + 1e-9:
                    target = (s, strip)
                    break
            if target:
                break
            used = sum(st[1] + kerf for st in strips)
            if used + width <= usable_w + 1e-9:
                strip = [used, width, 0.0]
                strips.append(strip)
                target = (s, strip)
                break
        if target is None:
            strip = [0.0, width, 0.0]
            sheets.append([strip])
            target = (len(sheets) - 1, strip)
        s, strip = target
        placed.append({"name": name, "sheet": s + 1, "x": round(trim + strip[2], 2), "y": round(trim + strip[0], 2),
                       "length": length, "width": width, "turned": turned})
        strip[2] += length + kerf
    area = sum(p["length"] * p["width"] for p in placed)
    return {"sheets": len(sheets), "layout": placed, "sheet": [sheet_length, sheet_width],
            "waste_percent": round(100 * (1 - area / (len(sheets) * sheet_length * sheet_width)), 1) if sheets else 0.0}
