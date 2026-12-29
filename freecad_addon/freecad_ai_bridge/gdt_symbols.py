"""Geometric tolerance frames and datum labels as SVG drawing symbols (TechDraw has no native type for them)."""

from xml.sax.saxutils import escape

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


def check(spec):
    if not isinstance(spec, dict) or (spec.get("characteristic") is None) == (spec.get("datum") is None):
        raise BridgeError("invalid_arguments", "gdt needs either characteristic with value, or datum")
    letters = list(spec.get("datums") or []) + ([spec["datum"]] if spec.get("datum") else [])
    if any(not isinstance(item, str) or not 1 <= len(item) <= 3 or not item.isalpha() for item in letters):
        raise BridgeError("invalid_arguments", "Datums are 1..3 letters")
    if spec.get("datum") is not None:
        return
    if spec["characteristic"] not in SIGNS:
        raise BridgeError("invalid_arguments", f"characteristic must be one of {', '.join(SIGNS)}")
    value = spec.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1000:
        raise BridgeError("invalid_arguments", "gdt.value is the tolerance in mm (0..1000)")


def _decimal(value):
    """The number with the decimal sign FreeCAD uses for the dimensions on the same sheet."""
    from PySide import QtCore

    return f"{value:g}".replace(".", str(QtCore.QLocale().decimalPoint()))


def svg(spec):
    """(svg text, width mm, height mm) of the frame or datum label."""

    def text(x, width, content):
        return (f'<text x="{x + width / 2:g}" y="{CELL / 2 + 1.25:g}" font-family="sans-serif" '
                f'font-size="3.5" text-anchor="middle" stroke="none" fill="black">{escape(content)}</text>')

    if spec.get("datum") is not None:
        width = CELL
        body = f'<rect x="0" y="0" width="{CELL:g}" height="{CELL:g}"/>' + text(0, CELL, spec["datum"].upper())
    else:
        value = f'{"Ø " if spec.get("diameter") else ""}{_decimal(spec["value"])}'
        cells = [CELL, max(CELL, 2.3 * len(value) + 3)] + [CELL] * len(spec.get("datums") or [])
        width = sum(cells)
        body = f'<rect x="0" y="0" width="{width:g}" height="{CELL:g}"/>'
        x = 0.0
        for cell in cells[:-1]:
            x += cell
            body += f'<path d="M {x:g} 0 V {CELL:g}"/>'
        body += f'<g transform="translate({CELL / 2:g} {CELL / 2:g})">{SIGNS[spec["characteristic"]]}</g>'
        body += text(cells[0], cells[1], value)
        x = cells[0] + cells[1]
        for letter in spec.get("datums") or []:
            body += text(x, CELL, letter.upper())
            x += CELL
    size = f'width="{width / UNIT:g}" height="{CELL / UNIT:g}" viewBox="0 0 {width:g} {CELL:g}"'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" {size}>'
            f'<g fill="none" stroke="black" stroke-width="0.25">{body}</g></svg>', width, CELL)


def place(page, view, points, spec, name):
    """Symbol beyond the leader end point (view-local paper mm, Y up), on the side the leader points to."""
    end, side = points[-1], -1 if points[-1][0] < points[-2][0] else 1
    drawing, width, _height = svg(spec)
    x, y, item = float(view.X), float(view.Y), view
    for group in item.InList:
        if group.TypeId == "TechDraw::DrawProjGroup" and item in group.Views:
            x, y = x + float(group.X), y + float(group.Y)
    symbol = page.Document.addObject("TechDraw::DrawViewSymbol", name)
    symbol.addProperty("App::PropertyString", "MCPGdt", "MCP")
    symbol.MCPGdt = spec.get("datum") or spec["characteristic"]
    symbol.setEditorMode("MCPGdt", 1)
    symbol.Symbol = drawing
    page.addView(symbol)
    symbol.ScaleType = "Custom"
    symbol.Scale = 1.0
    symbol.X, symbol.Y = x + end[0] + side * width / 2, y + end[1]
    page.Document.recompute()
    return symbol
