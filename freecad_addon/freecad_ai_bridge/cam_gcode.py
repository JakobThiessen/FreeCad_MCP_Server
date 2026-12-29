"""G-code reading for the CAM tools: pure Python, no FreeCAD."""


def _strip_gcode(line):
    import re

    line = re.sub(r"\([^)]*\)", " ", line)
    return line.split(";", 1)[0].strip()


def _analyze_text(text):
    """Parse G-code (G0-G3, G20/G21, G90/G91, F, S, canned cycles) into extents, feeds, speeds, length and a time estimate."""
    import math
    import re

    word = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
    scale = 1.0
    absolute = True
    arc_absolute = False
    pos = {"X": None, "Y": None, "Z": None}
    feed = None
    spindle = None
    motion = None
    cut_len = rapid_len = 0.0
    seconds = 0.0
    low, high, cut_low, cut_high = {}, {}, {}, {}
    feeds, speeds = [], []
    counts = {"moves": 0, "rapid": 0, "linear": 0, "arc": 0, "cycles": 0, "tool_changes": 0}
    unit_note = "G21 (mm)"
    warnings = []
    lines = text.splitlines()

    def extend(box_low, box_high, point):
        for axis, value in point.items():
            if value is not None:
                box_low[axis] = value if axis not in box_low else min(box_low[axis], value)
                box_high[axis] = value if axis not in box_high else max(box_high[axis], value)

    for raw in lines:
        code = _strip_gcode(raw)
        if not code:
            continue
        words = [(m.group(1).upper(), float(m.group(2))) for m in word.finditer(code)]
        values = {}
        gcodes = []
        for letter, number in words:
            if letter == "G":
                gcodes.append(number)
            elif letter == "M" and number == 6:
                counts["tool_changes"] += 1
            else:
                values[letter] = number
        for g in gcodes:
            if g == 20:
                scale, unit_note = 25.4, "G20 (inch)"
            elif g == 21:
                scale, unit_note = 1.0, "G21 (mm)"
            elif g == 90:
                absolute = True
            elif g == 91:
                absolute = False
            elif g == 90.1:
                arc_absolute = True
            elif g == 91.1:
                arc_absolute = False
            elif g in (0, 1, 2, 3, 81, 82, 83, 73, 85, 86, 89):
                motion = int(g)
            elif g == 80:
                motion = None
        if "F" in values:
            feed = values["F"] * scale
            feeds.append(feed)
        if "S" in values:
            spindle = values["S"]
            speeds.append(spindle)
        has_axis = any(axis in values for axis in "XYZ")
        if motion is None or not has_axis:
            continue
        target = dict(pos)
        for axis in "XYZ":
            if axis in values:
                value = values[axis] * scale
                target[axis] = value if absolute or pos[axis] is None else pos[axis] + value
        if motion in (81, 82, 83, 73, 85, 86, 89):
            counts["cycles"] += 1
            counts["moves"] += 1
            retract = values.get("R")
            retract = target["Z"] if retract is None else (retract * scale if absolute else (pos["Z"] or 0) + retract * scale)
            depth = abs(retract - target["Z"])
            cut_len += depth
            if feed:
                seconds += depth / feed * 60.0
            extend(low, high, {"X": target["X"], "Y": target["Y"], "Z": retract})
            extend(cut_low, cut_high, {"X": target["X"], "Y": target["Y"], "Z": target["Z"]})
            extend(low, high, {"Z": target["Z"]})
            pos = {"X": target["X"], "Y": target["Y"], "Z": retract}
            continue
        counts["moves"] += 1
        known = all(pos[axis] is not None for axis in "XYZ") and all(target[axis] is not None for axis in "XYZ")
        extend(low, high, target)
        distance = 0.0
        if motion == 0:
            counts["rapid"] += 1
            if known:
                distance = math.dist([pos[a] for a in "XYZ"], [target[a] for a in "XYZ"])
                rapid_len += distance
        elif motion == 1:
            counts["linear"] += 1
            if known:
                distance = math.dist([pos[a] for a in "XYZ"], [target[a] for a in "XYZ"])
                cut_len += distance
            if pos["X"] is not None:
                extend(cut_low, cut_high, pos)
            extend(cut_low, cut_high, target)
        else:
            counts["arc"] += 1
            if known and ("I" in values or "J" in values):
                cx = values.get("I", 0.0) * scale + (0.0 if arc_absolute else pos["X"])
                cy = values.get("J", 0.0) * scale + (0.0 if arc_absolute else pos["Y"])
                radius = math.hypot(pos["X"] - cx, pos["Y"] - cy)
                sweep = math.atan2(target["Y"] - cy, target["X"] - cx) - math.atan2(pos["Y"] - cy, pos["X"] - cx)
                clockwise = motion == 2
                if clockwise and sweep >= 0:
                    sweep -= 2 * math.pi
                if not clockwise and sweep <= 0:
                    sweep += 2 * math.pi
                distance = math.hypot(abs(sweep) * radius, target["Z"] - pos["Z"])
                cut_len += distance
                start_angle = math.atan2(pos["Y"] - cy, pos["X"] - cx)
                for quarter in range(4):          # axis extremes of the circle inside the swept angle (endpoints alone undershoot)
                    offset = (quarter * math.pi / 2 - start_angle) % (2 * math.pi)
                    if clockwise:
                        offset = (2 * math.pi - offset) % (2 * math.pi)
                    if 0 < offset < abs(sweep):
                        point = {"X": cx + radius * math.cos(quarter * math.pi / 2), "Y": cy + radius * math.sin(quarter * math.pi / 2),
                                 "Z": pos["Z"] + (target["Z"] - pos["Z"]) * offset / abs(sweep)}
                        extend(low, high, point)
                        extend(cut_low, cut_high, point)
            elif known:
                warnings.append("Arc with R or without I/J measured as a chord")
                distance = math.dist([pos[a] for a in "XYZ"], [target[a] for a in "XYZ"])
                cut_len += distance
            if pos["X"] is not None:
                extend(cut_low, cut_high, pos)
            extend(cut_low, cut_high, target)
        if motion != 0 and feed and distance:
            seconds += distance / feed * 60.0
        pos = target
    result = {"lines": len(lines), "units_declared": unit_note, "moves": counts,
              "cutting_length_mm": round(cut_len, 3), "rapid_length_mm": round(rapid_len, 3),
              "estimated_cutting_time_s": round(seconds, 1), "warnings": sorted(set(warnings))}
    if len(low) == 3:
        result["bounding_box_mm"] = {"min": [round(low[a], 4) for a in "XYZ"], "max": [round(high[a], 4) for a in "XYZ"]}
    if len(cut_low) == 3:
        result["cutting_bounding_box_mm"] = {"min": [round(cut_low[a], 4) for a in "XYZ"], "max": [round(cut_high[a], 4) for a in "XYZ"]}
    if feeds:
        result["feed_mm_min"] = {"min": round(min(feeds), 3), "max": round(max(feeds), 3)}
    if speeds:
        result["spindle_rpm"] = {"min": min(speeds), "max": max(speeds)}
    return result
