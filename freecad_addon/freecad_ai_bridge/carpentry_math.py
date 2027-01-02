"""Stair proportions, roof timber estimate and floor plan walls. No FreeCAD import. Lengths mm.

Rules of thumb and simple beam formulas for planning; not a structural verification.
"""

import math


def _number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be a number within {low:g}..{high:g}")
    return float(value)


def stair(floor_height, available_run=None, steps=None, step_length=630.0, width=900.0):
    """Riser and going by the step rule 2h + a = step length; with the run they need."""
    height = _number(floor_height, "floor_height", 200, 6000)
    rule = _number(step_length, "step_length", 590, 660)
    width = _number(width, "width", 500, 3000)
    if steps is None:
        steps = max(2, round(height / 178))
        if available_run is not None:
            run = _number(available_run, "available_run", 300, 20000)
            fitting = [n for n in range(max(2, math.ceil(height / 200)), int(height // 140) + 1)
                       if (n - 1) * (rule - 2 * height / n) <= run]
            if fitting and steps not in fitting:
                steps = min(fitting, key=lambda n: abs(height / n - 178))
    if isinstance(steps, bool) or not isinstance(steps, int) or not 2 <= steps <= 40:
        raise ValueError("steps must be 2..40")
    riser = height / steps
    going = rule - 2 * riser
    if going < 150:
        raise ValueError(f"with {steps} steps the riser of {riser:.0f} mm leaves no usable going")
    run = (steps - 1) * going
    angle = math.degrees(math.atan(riser / going))
    warnings = []
    if not 140 <= riser <= 200:
        warnings.append(f"Riser {riser:.0f} mm is outside the usual 140..200 mm.")
    if not 230 <= going <= 370:
        warnings.append(f"Going {going:.0f} mm is outside the usual 230..370 mm.")
    if available_run is not None and run > available_run + 0.5:
        warnings.append(f"The flight needs {run:.0f} mm, only {available_run:.0f} mm are available: use a turning stair.")
    if width < 800:
        warnings.append("Narrower than 800 mm: below the usual minimum for a house stair.")
    return {"steps": steps, "riser": round(riser, 2), "going": round(going, 2), "run": round(run, 1),
            "angle_degrees": round(angle, 2), "step_rule": round(2 * riser + going, 1),
            "comfort_going_minus_riser": round(going - riser, 1), "safety_going_plus_riser": round(going + riser, 1),
            "bim_create_stairs": {"length": round(run, 1), "width": width, "height": height, "steps": steps},
            "warnings": warnings}


def roof(span, length, pitch, spacing=800.0, rafter_width=80.0, rafter_height=180.0, overhang=500.0, plate=140.0,
         ridge_width=140.0, ridge_height=200.0):
    """Geometry of a gable roof with wall plates and a ridge purlin."""
    span = _number(span, "span", 1500, 20000)
    length = _number(length, "length", 500, 60000)
    pitch = _number(pitch, "pitch", 10, 65)
    spacing = _number(spacing, "spacing", 300, 1500)
    b = _number(rafter_width, "rafter_width", 40, 200)
    h = _number(rafter_height, "rafter_height", 80, 360)
    overhang = _number(overhang, "overhang", 0, 2000)
    plate = _number(plate, "plate", 60, 300)
    ridge_width = _number(ridge_width, "ridge_width", 60, 300)
    ridge_height = _number(ridge_height, "ridge_height", 80, 500)
    slope = math.tan(math.radians(pitch))
    cosine = math.cos(math.radians(pitch))
    notch = h / 3 / cosine  # vertical depth of the notch on the wall plate
    count = int(math.ceil((length - b) / spacing)) + 1
    positions = [k * (length - b) / (count - 1) for k in range(count)] if count > 1 else [0.0]

    def under(x):  # underside of the left rafter
        return plate - notch + x * slope

    ridge_top = under(span / 2 - ridge_width / 2) + h / 4 / cosine
    return {"span": span, "length": length, "pitch": pitch, "slope": slope, "notch_vertical": notch, "rafter": [b, h],
            "overhang": overhang, "plate": plate, "ridge": [ridge_width, ridge_height], "positions": positions,
            "spacing_actual": positions[1] - positions[0] if count > 1 else 0.0,
            "rafter_length": round((span / 2 + overhang) / cosine + h * slope, 1), "ridge_top": ridge_top,
            "ridge_height_above_walls": round(under(span / 2) + h / cosine, 1)}


def timber_estimate(span, length, pitch, spacing=800.0, rafter_width=80.0, rafter_height=180.0, dead_load=1.0,
                    snow_load=0.85, wind_load=0.5, ridge_width=140.0, ridge_height=200.0, posts=1):
    """Bending and deflection of rafter and ridge purlin in C24 under kN/m2 loads (roof area dead, ground area snow)."""
    data = roof(span, length, pitch, spacing, rafter_width, rafter_height, 0, 140, ridge_width, ridge_height)
    dead = _number(dead_load, "dead_load", 0, 10)
    snow = _number(snow_load, "snow_load", 0, 20)
    wind = _number(wind_load, "wind_load", 0, 10)
    if isinstance(posts, bool) or not isinstance(posts, int) or not 0 <= posts <= 20:
        raise ValueError("posts must be 0..20")
    angle = math.radians(data["pitch"])
    mu = 0.8 if data["pitch"] <= 30 else max(0.0, 0.8 * (60 - data["pitch"]) / 30)
    modulus, strength, factor = 11000.0, 24 * 0.8 / 1.3, 1.4  # C24, medium term design strength, load factor

    def beam(name, line, span_mm, width, height):
        # line in N/mm perpendicular to the beam
        moment = line * span_mm ** 2 / 8
        stress = factor * moment / (width * height ** 2 / 6)
        sag = 5 * line * span_mm ** 4 / (384 * modulus * width * height ** 3 / 12)
        return {"member": name, "span_mm": round(span_mm), "load_N_mm": round(line, 3), "stress_N_mm2": round(stress, 2),
                "stress_use": round(stress / strength, 2), "deflection_mm": round(sag, 1), "limit_mm": round(span_mm / 300, 1)}

    q = (dead * math.cos(angle) + snow * mu * math.cos(angle) ** 2 + wind) * data["spacing_actual"] / 1000
    rafter = beam("rafter", q, data["span"] / 2 / math.cos(angle), rafter_width, rafter_height)
    vertical = (dead / math.cos(angle) + snow * mu + wind) * data["span"] / 2 / 1000
    ridge = beam("ridge purlin", vertical, data["length"] / (posts + 1), ridge_width, ridge_height)
    warnings = []
    for item in (rafter, ridge):
        if item["stress_use"] > 1 or item["deflection_mm"] > item["limit_mm"]:
            warnings.append(f"The {item['member']} is too weak: {item['stress_use']:.0%} of the strength, "
                            f"{item['deflection_mm']:g} mm deflection (limit {item['limit_mm']:g}).")
    return {"members": [rafter, ridge], "snow_shape_factor": round(mu, 2), "warnings": warnings,
            "note": "Estimate for single span beams in C24; no verification, no connections, no wind suction."}


SIDES = ("south", "north", "west", "east")


def walls(rooms):
    """Wall segments from rectangular rooms given on the wall axes: (orientation, coordinate, start, end, inner)."""
    if not isinstance(rooms, list) or not 1 <= len(rooms) <= 40:
        raise ValueError("rooms needs 1..40 entries {name, x, y, width, depth}")
    boxes, lines = [], {}
    for number_, room in enumerate(rooms, 1):
        x = _number(room.get("x"), f"room {number_} x", -1e6, 1e6)
        y = _number(room.get("y"), f"room {number_} y", -1e6, 1e6)
        w = _number(room.get("width"), f"room {number_} width", 600, 50000)
        d = _number(room.get("depth"), f"room {number_} depth", 600, 50000)
        for other in boxes:
            if x < other[2] - 1 and other[0] < x + w - 1 and y < other[3] - 1 and other[1] < y + d - 1:
                raise ValueError(f"room {number_} overlaps another room")
        boxes.append((x, y, x + w, y + d))
        for key, span in ((("h", y), (x, x + w)), (("h", y + d), (x, x + w)), (("v", x), (y, y + d)), (("v", x + w), (y, y + d))):
            lines.setdefault(key, []).append(span)
    segments = []
    for (orientation, at), spans in sorted(lines.items()):
        cuts = sorted({v for span in spans for v in span})
        parts = []
        for a, b in zip(cuts, cuts[1:]):
            used = sum(1 for low, high in spans if low <= a + 1e-6 and high >= b - 1e-6)
            if not used:
                continue
            inner = used > 1
            if parts and parts[-1][1] == a and parts[-1][2] == inner:
                parts[-1][1] = b
            else:
                parts.append([a, b, inner])
        segments += [(orientation, at, a, b, inner) for a, b, inner in parts]
    return segments


def opening_place(rooms, segments, entry):
    """Which wall segment holds a door or window given by room, side and offset, and the offset along it."""
    names = [room.get("name") or f"room {index}" for index, room in enumerate(rooms, 1)]
    if entry.get("room") not in names:
        raise ValueError(f"opening: unknown room '{entry.get('room')}'; rooms are {', '.join(names)}")
    room = rooms[names.index(entry["room"])]
    side = entry.get("side")
    if side not in SIDES:
        raise ValueError(f"opening: side must be one of {', '.join(SIDES)}")
    orientation = "h" if side in ("south", "north") else "v"
    at = {"south": room["y"], "north": room["y"] + room["depth"], "west": room["x"], "east": room["x"] + room["width"]}[side]
    start = (room["x"] if orientation == "h" else room["y"]) + _number(entry.get("offset"), "opening offset", 0, 50000)
    end = start + _number(entry.get("width"), "opening width", 300, 10000)
    for index, (o, c, a, b, _inner) in enumerate(segments):
        if o == orientation and abs(c - at) < 1e-6 and a - 1e-6 <= start and end <= b + 1e-6:
            return index, start - a
    raise ValueError(f"opening in {entry['room']} {side}: does not fit into one wall piece (offset {entry.get('offset'):g})")


STAIR_SHAPES = ("straight", "quarter_left", "quarter_right", "half_left", "half_right")


def stair_layout(floor_height, shape="straight", turn="landing", width=900.0, steps=None, step_length=630.0,
                 first_flight=None, winders=None, gap=100.0, slab=250.0, headroom=2000.0):
    """Treads of a straight or turning stair as outlines in plan; left turns, mirrored for right ones.

    Flight 1 runs along +X from the origin, the stair occupies y 0..width; tread i has its top at i * riser.
    """
    if shape not in STAIR_SHAPES:
        raise ValueError(f"shape must be one of {', '.join(STAIR_SHAPES)}")
    if turn not in ("landing", "winder"):
        raise ValueError("turn must be landing or winder")
    base = stair(floor_height, None, steps, step_length, width)
    riser, going, width = base["riser"], base["going"], float(width)
    riser = floor_height / base["steps"]
    going = step_length - 2 * riser
    total = base["steps"] - 1  # the last riser reaches the upper floor
    gap = _number(gap, "gap", 0, 1000)
    slab = _number(slab, "slab", 50, 800)
    headroom = _number(headroom, "headroom", 1800, 2600)
    half = shape.startswith("half")
    turning = 0
    if shape != "straight":
        if turn == "landing":
            turning = 1
        else:
            walk = math.pi * (width + gap) / 2 if half else math.pi * width / 4
            turning = winders if winders is not None else max(2, round(walk / going))
            if isinstance(turning, bool) or not isinstance(turning, int) or not 2 <= turning <= 12:
                raise ValueError("winders must be 2..12")
    rest = total - turning
    if shape == "straight":
        first = total
    else:
        first = rest // 2 if first_flight is None else first_flight
        if isinstance(first, bool) or not isinstance(first, int) or not 0 <= first <= rest:
            raise ValueError(f"first_flight must be 0..{rest} treads")
    second = rest - first if shape != "straight" else 0
    treads = []

    def add(kind, outline, flight):
        treads.append({"number": len(treads) + 1, "kind": kind, "flight": flight, "top": riser * (len(treads) + 1),
                       "outline": outline})

    for i in range(first):
        add("tread", [(i * going, 0), ((i + 1) * going, 0), ((i + 1) * going, width), (i * going, width)], 1)
    corner = first * going
    if shape != "straight":
        depth = 2 * width + gap if half else width
        if turn == "landing":
            add("landing", [(corner, 0), (corner + width, 0), (corner + width, depth), (corner, depth)], 0)
        else:
            centre = (corner, width + gap / 2 if half else width)
            sweep = 180.0 if half else 90.0
            borders = [-90 + sweep * k / turning for k in range(turning + 1)]
            far = 4 * (width + gap)
            for a, b in zip(borders, borders[1:]):
                wedge = [centre] + [(centre[0] + far * math.cos(math.radians(a + (b - a) * k / 4)),
                                     centre[1] + far * math.sin(math.radians(a + (b - a) * k / 4))) for k in range(5)]
                add("winder", wedge, 0)
        for i in range(second):
            if half:
                x = corner - i * going
                add("tread", [(x - going, width + gap), (x, width + gap), (x, 2 * width + gap), (x - going, 2 * width + gap)], 2)
            else:
                y = width + i * going
                add("tread", [(corner, y), (corner + width, y), (corner + width, y + going), (corner, y + going)], 2)
    warnings = list(base["warnings"])
    if turning and turn == "winder":
        warnings.append("Winders meet at the inner corner: check the inner going against your building rules and set a newel.")
    # where the upper floor must be open: every tread with less than the headroom below the slab
    limit = floor_height - slab - headroom
    low = [t for t in treads if t["top"] > limit + 1e-6]
    return {"steps": base["steps"], "riser": round(riser, 2), "going": round(going, 2), "treads": treads,
            "flights": [first, second] if shape != "straight" else [first], "turn_treads": turning,
            "turn_box": [corner, 0, corner + width, 2 * width + gap if half else width] if shape != "straight" else None,
            "open_from_tread": low[0]["number"] if low else None, "open_treads": [t["number"] for t in low],
            "angle_degrees": base["angle_degrees"], "warnings": warnings}
