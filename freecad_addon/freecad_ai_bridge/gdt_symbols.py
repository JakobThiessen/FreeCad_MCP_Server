"""Geometric tolerance frames and datum labels as SVG drawing symbols (TechDraw has no native type for them)."""

import math
import re
from xml.sax.saxutils import escape

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError

# characteristic sign in a box of -3..3, drawn with lines (the drawing fonts have no GD&T glyphs)
SIGNS = {
    "straightness": '<path d="M -2.5 0 H 2.5"/>',
    "flatness": '<path d="M -2.5 1.5 L -1 -1.5 H 2.5 L 1 1.5 Z"/>',
    "circularity": '<circle r="2"/>',
    "cylindricity": '<circle r="1.6"/><path d="M -2.6 1.6 L -0.6 -2.4 M 0.6 2.4 L 2.6 -1.6"/>',
    "profile_line": '<path d="M -2.5 1 A 2.5 2.5 0 0 1 2.5 1"/>',
    "profile_surface": '<path d="M -2.5 1 A 2.5 2.5 0 0 1 2.5 1 Z"/>',
    "parallelism": '<path d="M -2 2 L 0 -2 M 0.5 2 L 2.5 -2"/>',
    "perpendicularity": '<path d="M -2.5 2 H 2.5 M 0 2 V -2.5"/>',
    "angularity": '<path d="M 2.5 2 H -2.5 L 1.5 -2"/>',
    "position": '<circle r="1.6"/><path d="M -2.8 0 H 2.8 M 0 -2.8 V 2.8"/>',
    "concentricity": '<circle r="1.2"/><circle r="2.4"/>',
    "symmetry": '<path d="M -1.8 -1.6 H 1.8 M -2.8 0 H 2.8 M -1.8 1.6 H 1.8"/>',
    "runout": '<path d="M -1.8 2.2 L 1.8 -2.2 M 1.8 -2.2 L 0 -1.4 M 1.8 -2.2 L 1.6 -0.2"/>',
    "total_runout": '<path d="M -3 2.2 L 0 -2.2 M 0 -2.2 L -1.6 -1.3 M 0 -2.2 L -0.1 -0.3 M 0 2.2 L 3 -2.2 M 3 -2.2 L 1.4 -1.3 '
                    'M 3 -2.2 L 2.9 -0.3 M -3 2.2 H 0"/>',
}
UNIT = 0.1  # an SVG with a size is drawn with 0.1 mm per unit (scene units)
CELL = 7.0  # frame height in mm


_DATUM = re.compile(r"([A-Za-z]{1,3})(?:\(([ML])\))?\Z")  # "A", "A(M)", "B(L)"
# form, profile and runout tolerances apply to a surface or line: no material condition modifier
_NO_MATERIAL = {"flatness", "circularity", "cylindricity", "profile_line", "profile_surface", "runout", "total_runout"}
PROCESSES = ("any", "removal_required", "removal_prohibited")


def _positive(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and 0 < value <= 1000


def datum_letters(entries):
    """Upper-case letters of frame datum entries such as "A" or "B(M)"."""
    return [_DATUM.match(entry).group(1).upper() for entry in entries or []]


def check(spec):
    given = [key for key in ("characteristic", "datum", "finish") if isinstance(spec, dict) and spec.get(key) is not None]
    if len(given) != 1:
        raise BridgeError("invalid_arguments", "gdt needs exactly one of: characteristic with value, datum, finish")
    if given[0] != "characteristic" and (spec.get("material") or spec.get("datums")):
        raise BridgeError("invalid_arguments", "material and datums belong to a tolerance frame")
    if given[0] == "finish":
        finish = spec["finish"]
        if not isinstance(finish, dict) or not set(finish) <= {"ra", "rz", "process"} or finish.get("process", "any") not in PROCESSES:
            raise BridgeError("invalid_arguments", f"finish takes ra or rz (micrometres) and process ({', '.join(PROCESSES)})")
        values = [finish[key] for key in ("ra", "rz") if finish.get(key) is not None]
        if len(values) > 1 or not all(_positive(value) for value in values):
            raise BridgeError("invalid_arguments", "finish takes one of ra, rz as a number 0..1000 micrometres")
        return
    if given[0] == "datum":
        if not isinstance(spec["datum"], str) or not 1 <= len(spec["datum"]) <= 3 or not spec["datum"].isalpha():
            raise BridgeError("invalid_arguments", "Datums are 1..3 letters")
        return
    if any(not isinstance(item, str) or not _DATUM.match(item) for item in spec.get("datums") or []):
        raise BridgeError("invalid_arguments", "Datums are 1..3 letters, optionally with (M) or (L)")
    if spec["characteristic"] not in SIGNS:
        raise BridgeError("invalid_arguments", f"characteristic must be one of {', '.join(SIGNS)}")
    if not _positive(spec.get("value")):
        raise BridgeError("invalid_arguments", "gdt.value is the tolerance in mm (0..1000)")
    if spec.get("material") not in (None, "M", "L"):
        raise BridgeError("invalid_arguments", "material is M or L")
    if spec.get("material") and spec["characteristic"] in _NO_MATERIAL:
        raise BridgeError("invalid_arguments", f"{spec['characteristic']} takes no material condition modifier")


def _decimal(value):
    """The number with the decimal sign FreeCAD uses for the dimensions on the same sheet."""
    from PySide import QtCore

    return f"{value:g}".replace(".", str(QtCore.QLocale().decimalPoint()))


def svg(spec):
    """(svg text, width mm, height mm) of the frame, datum label or surface finish symbol."""

    def modifier(x, letter):  # circled M or L
        return (f'<circle cx="{x:g}" cy="{CELL / 2:g}" r="2.1"/><text x="{x:g}" y="{CELL / 2 + 1.05:g}" font-family="sans-serif" '
                f'font-size="3" text-anchor="middle" stroke="none" fill="black">{letter}</text>')

    def text(x, width, content):
        return (f'<text x="{x + width / 2:g}" y="{CELL / 2 + 1.25:g}" font-family="sans-serif" '
                f'font-size="3.5" text-anchor="middle" stroke="none" fill="black">{escape(content)}</text>')

    height = CELL
    if spec.get("finish") is not None:  # ISO 1302 basic symbol: short leg, long leg, value above the extension line
        finish = spec["finish"]
        value = next((f"{key.capitalize()} {_decimal(finish[key])}" for key in ("ra", "rz") if finish.get(key) is not None), "")
        width, height = max(14.0, 2.0 * len(value) + 9), 10.0
        body = '<path d="M 1.5 5.5 L 3.5 9 L 8 1.2"/>' + f'<path d="M 8 1.2 H {width - 0.5:g}"/>'
        process = finish.get("process", "any")
        if process == "removal_required":
            body += '<path d="M 1.5 5.5 H 5.5"/>'
        elif process == "removal_prohibited":
            body += '<circle cx="3.5" cy="6.6" r="1.2"/>'
        if value:
            body += (f'<text x="{(8 + width) / 2:g}" y="4.9" font-family="sans-serif" font-size="3" text-anchor="middle" '
                     f'stroke="none" fill="black">{escape(value)}</text>')
    elif spec.get("datum") is not None:
        width = CELL
        body = f'<rect x="0" y="0" width="{CELL:g}" height="{CELL:g}"/>' + text(0, CELL, spec["datum"].upper())
    else:
        value = f'{"Ø " if spec.get("diameter") else ""}{_decimal(spec["value"])}'
        material = spec.get("material")
        datums = [_DATUM.match(entry).groups() for entry in spec.get("datums") or []]
        cells = [CELL, max(CELL, 2.3 * len(value) + 3) + (5 if material else 0)] + [CELL + (5 if m else 0) for _, m in datums]
        width = sum(cells)
        body = f'<rect x="0" y="0" width="{width:g}" height="{CELL:g}"/>'
        x = 0.0
        for cell in cells[:-1]:
            x += cell
            body += f'<path d="M {x:g} 0 V {CELL:g}"/>'
        body += f'<g transform="translate({CELL / 2:g} {CELL / 2:g})">{SIGNS[spec["characteristic"]]}</g>'
        if material:
            body += text(cells[0], cells[1] - 5, value) + modifier(cells[0] + cells[1] - 3.5, material)
        else:
            body += text(cells[0], cells[1], value)
        x = cells[0] + cells[1]
        for (letter, datum_material), cell in zip(datums, cells[2:]):
            body += text(x, CELL, letter.upper())
            if datum_material:
                body += modifier(x + cell - 3.5, datum_material)
            x += cell
    size = f'width="{width / UNIT:g}" height="{height / UNIT:g}" viewBox="0 0 {width:g} {height:g}"'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" {size}>'
            f'<g fill="none" stroke="black" stroke-width="0.25">{body}</g></svg>', width, height)


def _kind(symbol):
    if "MCPGdtKind" in symbol.PropertiesList:
        return symbol.MCPGdtKind
    return "datum" if len(symbol.MCPGdt) <= 3 else "frame"


def datum_labels(page):
    return [item.MCPGdt.upper() for item in page.Views if "MCPGdt" in item.PropertiesList and _kind(item) == "datum"]


def missing_datums(page):
    """(frame, letters) for frames that refer to datum letters without a label on the page."""
    labels = set(datum_labels(page))
    found = []
    for item in page.Views:
        if "MCPGdtDatums" in item.PropertiesList:
            letters = sorted(set(item.MCPGdtDatums) - labels)
            if letters:
                found.append((item, letters))
    return found


def _anchor(symbol):
    """Paper position that belongs to the symbol's leader end (without a manual shift); None when it is lost."""
    leader = symbol.Document.getObject(symbol.MCPGdtLeader)
    view = None if leader is None else leader.LeaderParent
    if view is None or not leader.WayPoints:
        return None
    x, y = float(view.X), float(view.Y)
    for group in view.InList:
        if group.TypeId == "TechDraw::DrawProjGroup" and view in group.Views:
            x, y = x + float(group.X), y + float(group.Y)
    scale, turn = float(view.Scale), math.radians(float(view.Rotation))
    points = [(float(leader.X) * scale + point.x, float(leader.Y) * scale - point.y) for point in leader.WayPoints]
    end, before = [(px * math.cos(turn) - py * math.sin(turn), px * math.sin(turn) + py * math.cos(turn))
                   for px, py in (points[-1], points[-2])]
    width, height = symbol.MCPGdtSize
    if _kind(symbol) == "finish":  # the tip of the check mark sits on the leader end
        dx, dy = width / 2 - 3.5, height / 2 - 1.0
    else:
        dx, dy = (-1 if end[0] < before[0] - 1e-6 else 1) * width / 2, 0.0
    return x + end[0] + dx, y + end[1] + dy


def follow(page):
    """Move the symbols after their leaders (view moved, turned or rescaled). Returns the number of moved symbols."""
    moved = 0
    for symbol in page.Views:
        if "MCPGdtLeader" in symbol.PropertiesList:
            place_at = _anchor(symbol)
            if place_at is not None:
                symbol.X, symbol.Y = place_at[0] + symbol.MCPGdtShift.x, place_at[1] + symbol.MCPGdtShift.y
                moved += 1
    return moved


def keep_shift(symbol):
    """After the user moved a symbol by hand: remember the offset to its leader end."""
    anchor = _anchor(symbol) if "MCPGdtLeader" in symbol.PropertiesList else None
    if anchor is not None:
        symbol.MCPGdtShift = FreeCAD.Vector(float(symbol.X) - anchor[0], float(symbol.Y) - anchor[1], 0)


def place(page, leader, spec, name):
    """Symbol at the leader end point, on the side the leader points to; it remembers the leader so that it can follow."""
    drawing, width, height = svg(spec)
    symbol = page.Document.addObject("TechDraw::DrawViewSymbol", name)
    kind = "datum" if spec.get("datum") else "finish" if spec.get("finish") is not None else "frame"
    values = [("App::PropertyString", "MCPGdt", (spec.get("datum") or "").upper() or spec.get("characteristic") or "finish"),
              ("App::PropertyString", "MCPGdtKind", kind),
              ("App::PropertyString", "MCPGdtLeader", leader.Name),
              ("App::PropertyFloatList", "MCPGdtSize", [width, height]),
              ("App::PropertyVector", "MCPGdtShift", FreeCAD.Vector())]
    if kind == "frame":
        values.append(("App::PropertyStringList", "MCPGdtDatums", datum_letters(spec.get("datums"))))
    for type_name, property_name, value in values:
        symbol.addProperty(type_name, property_name, "MCP")
        setattr(symbol, property_name, value)
        symbol.setEditorMode(property_name, 1)
    symbol.Symbol = drawing
    page.addView(symbol)
    symbol.ScaleType = "Custom"
    symbol.Scale = 1.0
    follow(page)
    page.Document.recompute()
    return symbol
