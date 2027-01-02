"""Steel sections and bolt pattern rules. No FreeCAD import. Lengths mm.

Section sizes are the common nominal values of rolled sections (not checked against the standard sheets).
Bolt distances follow the minimum values of EN 1993-1-8 as usually quoted.
"""

import math
import re

DENSITY = 7850.0  # kg/m^3

# height, width, web, flange, root radius
IPE = {"80": (80, 46, 3.8, 5.2, 5), "100": (100, 55, 4.1, 5.7, 7), "120": (120, 64, 4.4, 6.3, 7), "140": (140, 73, 4.7, 6.9, 7),
       "160": (160, 82, 5.0, 7.4, 9), "180": (180, 91, 5.3, 8.0, 9), "200": (200, 100, 5.6, 8.5, 12),
       "220": (220, 110, 5.9, 9.2, 12), "240": (240, 120, 6.2, 9.8, 15), "270": (270, 135, 6.6, 10.2, 15),
       "300": (300, 150, 7.1, 10.7, 15)}
HEA = {"100": (96, 100, 5, 8, 12), "120": (114, 120, 5, 8, 12), "140": (133, 140, 5.5, 8.5, 12), "160": (152, 160, 6, 9, 15),
       "180": (171, 180, 6, 9.5, 15), "200": (190, 200, 6.5, 10, 18), "220": (210, 220, 7, 11, 18),
       "240": (230, 240, 7.5, 12, 21), "260": (250, 260, 7.5, 12.5, 24), "300": (290, 300, 8.5, 14, 27)}
HEB = {"100": (100, 100, 6, 10, 12), "120": (120, 120, 6.5, 11, 12), "140": (140, 140, 7, 12, 12), "160": (160, 160, 8, 13, 15),
       "180": (180, 180, 8.5, 14, 15), "200": (200, 200, 9, 15, 18), "220": (220, 220, 9.5, 16, 18),
       "240": (240, 240, 10, 17, 21), "260": (260, 260, 10, 17.5, 24), "300": (300, 300, 11, 19, 27)}
UPN = {"80": (80, 45, 6, 8, 8), "100": (100, 50, 6, 8.5, 8.5), "120": (120, 55, 7, 9, 9), "140": (140, 60, 7, 10, 10),
       "160": (160, 65, 7.5, 10.5, 10.5), "200": (200, 75, 8.5, 11.5, 11.5)}
TABLES = {"IPE": IPE, "HEA": HEA, "HEB": HEB, "UPN": UPN}

# bolt: hole diameter, width across flats, washer diameter
BOLTS = {"M10": (11, 16, 20), "M12": (13, 18, 24), "M16": (18, 24, 30), "M20": (22, 30, 37), "M24": (26, 36, 44),
         "M27": (30, 41, 50), "M30": (33, 46, 56)}


def section(name):
    """'IPE 200', 'HEA 160', 'UPN 120', 'SHS 80x4', 'RHS 120x60x5', 'CHS 88.9x4', 'L 60x6', 'FL 80x8'."""
    match = re.fullmatch(r"\s*([A-Za-z]+)\s*([0-9.]+(?:\s*[xX]\s*[0-9.]+){0,2})\s*", name or "")
    if not match:
        raise ValueError("profile must look like 'IPE 200', 'HEA 160', 'SHS 80x4', 'RHS 120x60x5', 'CHS 88.9x4' or 'L 60x6'")
    family = match.group(1).upper()
    text = re.sub(r"\s", "", match.group(2)).lower()
    if family in TABLES:
        if text not in TABLES[family]:
            raise ValueError(f"{family} sizes: {', '.join(TABLES[family])}")
        h, b, tw, tf, r = TABLES[family][text]
        return {"name": f"{family} {text}", "family": family, "height": h, "width": b, "web": tw, "flange": tf, "radius": r}
    values = [float(v) for v in text.split("x")]
    if any(not 0 < v <= 1000 for v in values):
        raise ValueError("profile sizes must be positive and at most 1000 mm")
    expected = {"SHS": 2, "RHS": 3, "CHS": 2, "L": 2, "FL": 2}.get(family)
    if expected is None or len(values) != expected:
        raise ValueError("profile families: IPE, HEA, HEB, UPN, SHS (side x wall), RHS (h x b x wall), CHS (d x wall), "
                         "L (leg x thickness), FL (width x thickness)")
    if family == "SHS":
        h = b = values[0]
        t = values[1]
    elif family == "RHS":
        h, b, t = values
    else:
        h = b = values[0]
        t = values[1]
    if family == "FL":
        h, b = values[1], values[0]
        t = values[1]
    elif family != "L" and 2 * t >= min(h, b):
        raise ValueError("the wall is too thick for this section")
    elif t >= min(h, b):
        raise ValueError("the thickness must be smaller than the leg")
    label = f"{family} {text}"
    return {"name": label, "family": family, "height": h, "width": b, "web": t, "flange": t, "radius": 0}


def bolt(name):
    if name not in BOLTS:
        raise ValueError(f"bolt must be one of {', '.join(BOLTS)}")
    hole, flats, washer = BOLTS[name]
    return {"name": name, "diameter": float(name[1:]), "hole": hole, "flats": flats, "washer": washer}


def spacing_check(holes, plate, thickness, bolt_name):
    """Edge and pitch distances of holes [(x, y)] on a plate [width, height] centred at the origin."""
    size = bolt(bolt_name)
    d0 = size["hole"]
    problems = []
    low_edge, low_pitch, high_edge = 1.2 * d0, 2.2 * d0, 4 * thickness + 40
    edges = []
    for index, (x, y) in enumerate(holes, 1):
        edge = min(plate[0] / 2 - abs(x), plate[1] / 2 - abs(y))
        edges.append(edge)
        if edge < low_edge - 1e-6:
            problems.append(f"hole {index}: edge distance {edge:.1f} mm is below 1.2 d0 = {low_edge:.1f} mm")
        elif edge > high_edge + 1e-6:
            problems.append(f"hole {index}: edge distance {edge:.1f} mm is above 4t+40 = {high_edge:.0f} mm (gap, corrosion)")
    pitches = [math.dist(a, b) for i, a in enumerate(holes) for b in holes[i + 1:]]
    if pitches and min(pitches) < low_pitch - 1e-6:
        problems.append(f"pitch {min(pitches):.1f} mm is below 2.2 d0 = {low_pitch:.1f} mm")
    return {"hole_diameter": d0, "smallest_edge_mm": round(min(edges), 1) if edges else None,
            "smallest_pitch_mm": round(min(pitches), 1) if pitches else None, "minimum_edge_mm": round(low_edge, 1),
            "minimum_pitch_mm": round(low_pitch, 1), "problems": problems}
