"""Materials, finger division and drawing files for laser cutting. No FreeCAD import. Lengths mm.

Kerf and fit are starting values; only a test piece on the own machine gives the real ones. PVC and other materials with
chlorine must not be cut with a laser and are not offered.
"""

import math

# thickness, kerf width, sheet [length, width], smallest web
MATERIALS = {"plywood_3": (3.0, 0.15, (600, 300), 2.0), "plywood_4": (4.0, 0.17, (600, 300), 2.5),
             "plywood_6": (6.0, 0.2, (600, 300), 3.0), "mdf_3": (3.0, 0.2, (600, 300), 2.5), "mdf_6": (6.0, 0.25, (600, 300), 3.5),
             "acrylic_3": (3.0, 0.18, (600, 300), 2.5), "acrylic_5": (5.0, 0.2, (600, 300), 3.5),
             "cardboard_2": (2.0, 0.2, (600, 300), 2.0)}


def profile(material="plywood_3", thickness=None, kerf=None, sheet=None, min_web=None, clearance=None):
    if material not in MATERIALS:
        raise ValueError(f"material must be one of {', '.join(MATERIALS)}")
    base_t, base_kerf, base_sheet, base_web = MATERIALS[material]
    result = {"material": material, "thickness": thickness or base_t, "kerf": base_kerf if kerf is None else kerf,
              "sheet": list(sheet or base_sheet), "min_web": base_web if min_web is None else min_web,
              "clearance": 0.05 if clearance is None else clearance}
    limits = {"thickness": (0.3, 25), "kerf": (0, 1), "min_web": (0.3, 50), "clearance": (-0.3, 1)}
    for key, (low, high) in limits.items():
        value = result[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"{key} must be within {low}..{high}")
    if len(result["sheet"]) != 2 or not all(50 <= v <= 5000 for v in result["sheet"]):
        raise ValueError("sheet is [length, width] with 50..5000 mm")
    return result


def fingers(length, width):
    """Odd number of equal segments of about `width` along an edge; returns the borders."""
    count = max(1, int(round(length / width)))
    if count % 2 == 0:
        count += 1 if count * width < length else -1
    count = max(1, count)
    return [length * k / count for k in range(count + 1)]


def _number(value):
    return f"{value:.4f}".rstrip("0").rstrip(".") or "0"


def dxf(paths):
    """ASCII DXF (R12) from [(layer, [(x, y), ...], closed)] and circles [(layer, (x, y), radius)]."""
    lines = ["0", "SECTION", "2", "ENTITIES"]
    for item in paths:
        if item[0] == "circle":
            _kind, layer, (x, y), radius = item
            lines += ["0", "CIRCLE", "8", layer, "10", _number(x), "20", _number(y), "40", _number(radius)]
            continue
        _kind, layer, points, closed = item
        lines += ["0", "POLYLINE", "8", layer, "66", "1", "70", "1" if closed else "0"]
        for x, y in points:
            lines += ["0", "VERTEX", "8", layer, "10", _number(x), "20", _number(y)]
        lines += ["0", "SEQEND"]
    return "\n".join(lines + ["0", "ENDSEC", "0", "EOF"]) + "\n"


def svg(paths, width, height):
    """SVG in millimetres; cut lines red, engraving black; Y is flipped so that it looks like the drawing."""
    colors = {"CUT": "#ff0000", "ENGRAVE": "#000000"}
    body = []
    for item in paths:
        if item[0] == "circle":
            _kind, layer, (x, y), radius = item
            body.append(f'<circle cx="{_number(x)}" cy="{_number(height - y)}" r="{_number(radius)}" stroke="{colors[layer]}"/>')
            continue
        _kind, layer, points, closed = item
        data = " L ".join(f"{_number(x)} {_number(height - y)}" for x, y in points)
        body.append(f'<path d="M {data}{" Z" if closed else ""}" stroke="{colors[layer]}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{_number(width)}mm" height="{_number(height)}mm" '
            f'viewBox="0 0 {_number(width)} {_number(height)}" fill="none" stroke-width="0.1">\n' + "\n".join(body) + "\n</svg>\n")
