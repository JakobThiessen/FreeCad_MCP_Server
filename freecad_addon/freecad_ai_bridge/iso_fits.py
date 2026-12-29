"""ISO 286 tolerance classes (limit deviations) for drawing dimensions; pure tables, no FreeCAD import."""

import re

SIZES = (3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500)  # upper end of each nominal range in mm
GRADES = {  # standard tolerances in micrometres
    5: (4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27),
    6: (6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40),
    7: (10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63),
    8: (14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97),
    9: (25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155),
    10: (40, 48, 58, 70, 84, 100, 120, 140, 160, 185, 210, 230, 250),
    11: (60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400),
    12: (100, 120, 150, 180, 210, 250, 300, 350, 400, 460, 520, 570, 630),
    13: (140, 180, 220, 270, 330, 390, 460, 540, 630, 720, 810, 890, 970),
}
UPPER = {  # clearance shafts: upper deviation; holes mirror it
    "d": (-20, -30, -40, -50, -65, -80, -100, -120, -145, -170, -190, -210, -230),
    "e": (-14, -20, -25, -32, -40, -50, -60, -72, -85, -100, -110, -125, -135),
    "f": (-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68),
    "g": (-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20),
    "h": (0,) * 13,
}
LOWER = {  # transition and light press shafts: lower deviation
    "k": (0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5),
    "m": (2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23),
    "n": (4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40),
    "p": (6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68),
}


def deviations(size, fit):
    """(upper, lower) limit deviation in mm of a class such as H7 or k6 at a nominal size; ValueError if not tabulated."""
    match = re.fullmatch(r"(js|JS|[d-hkmnpD-HKMNP])(\d{1,2})", fit or "")
    if not match or int(match[2]) not in GRADES:
        raise ValueError(f"Unknown tolerance class '{fit}': use D..H, JS, K, M, N, P (hole) or d..h, js, k, m, n, p (shaft) "
                         "with grade 5..13, e.g. H7 or k6")
    if not 0 < size <= SIZES[-1]:
        raise ValueError(f"ISO 286 classes are tabulated for sizes up to {SIZES[-1]} mm, got {size:g}")
    letter, grade = match[1], int(match[2])
    row = next(index for index, limit in enumerate(SIZES) if size <= limit + 1e-6)
    width = GRADES[grade][row]
    if letter in ("js", "JS"):
        return width / 2000, -width / 2000
    key = letter.lower()
    if key in UPPER:
        near = UPPER[key][row]
        upper = near if letter == key else width - near
    elif letter == key:
        if key == "k" and grade > 7:
            raise ValueError("Shaft class k is tabulated for grades 5..7")
        upper = LOWER[key][row] + width
    else:
        highest = 7 if key == "p" else 8
        if not 6 <= grade <= highest or (letter, grade, SIZES[row]) == ("M", 6, 315):
            raise ValueError(f"Hole class {letter} is tabulated for grades 6..{highest}" + (" (not M6 at 250..315 mm)" if key == "m" else ""))
        step = 0 if row == 0 else width - GRADES[grade - 1][row]  # ISO 286 delta rule for K, M, N, P
        upper = step - LOWER[key][row]
    return upper / 1000, (upper - width) / 1000
