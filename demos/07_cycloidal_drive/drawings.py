"""Manufacturing drawings of the cycloidal drive, made with the TechDraw tools only.

Every number on a sheet is a dimension bound to the model; edges and points are found by their measured size and position, never by
an edge number. Run one sheet alone with  python drawings.py --sheet Shaft --parts drive_parts.FCStd --port ... --out ...
"""
import argparse
import datetime
import sys
from math import asin, atan2, cos, hypot, radians, sin, tan
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import _demo  # noqa: E402
import design as d  # noqa: E402
from bom import DATA  # noqa: E402

A3, A4 = "ISO/localized/de/A3_Landscape_ISO7200_DE.svg", "ISO/localized/de/A4_Landscape_ISO7200_DE.svg"
TOP, BOTTOM, FRONT = [0, 0, 1], [0, 0, -1], [0, -1, 0]
WIDTHS = {**dict.fromkeys("!:;.,()Iijl", 0.24), **dict.fromkeys("1Jcrtf\u00b0", 0.4), **dict.fromkeys("AVYwBGDHNOQUXKPRmMW\u2300", 0.6)}


def text_width(line, size):
    """Printed width of a line in the drawing font (mm); a text size of 1 prints characters 1.33 mm high."""
    return 1.33 * size * sum(WIDTHS.get(c, 0.48) for c in line)


LIFT = (3.0, 3.8)   # the dimension line runs this far under the text (without / with printed limits)
GENERAL = ["Allgemeintoleranzen ISO 2768-mK, Tolerierung ISO 8015", "Unbemaßte Kanten gebrochen 0,2 × 45°",
           "Gerahmte Maße sind theoretisch genau (ISO 1101)"]


class View:
    """A view on the sheet. ``to_local`` turns the two model coordinates seen in it into its own (unscaled, Y up) ones."""

    def __init__(self, sheet, name, center, scale, to_local, rotation=0):
        self.sheet, self.name, self.center, self.scale, self.to_local = sheet, name, center, scale, to_local
        self.rotation = rotation

    def paper(self, u, v):
        x, y = self.to_local(u, v)
        return self.center[0] + x * self.scale, self.center[1] + y * self.scale

    async def geometry(self):
        return await self.sheet.call("techdraw_list_geometry", view_name=self.name)

    async def circle(self, radius, u=0.0, v=0.0):
        """The circular edge with this radius around the model point (u, v)."""
        x, y = self.to_local(u, v)
        found = [e for e in (await self.geometry())["edges"] if "radius_mm" in e and abs(e["radius_mm"] - radius) < 0.01
                 and abs(e["center_mm"][0] - x) < 0.02 and abs(e["center_mm"][1] - y) < 0.02]
        if not found:
            raise _demo.DemoError(f"{self.name}: no circle with radius {radius} at {u}, {v}")
        return max(found, key=lambda e: e["length_mm"])["selection"]

    async def points(self, *wanted):
        """The projected points (corners or circle centres) at these model positions."""
        vertices, found = (await self.geometry())["vertices"], []
        for u, v in wanted:
            x, y = self.to_local(u, v)
            near = min(vertices, key=lambda item: abs(item["point_mm"][0] - x) + abs(item["point_mm"][1] - y))
            if abs(near["point_mm"][0] - x) + abs(near["point_mm"][1] - y) > 0.03:
                raise _demo.DemoError(f"{self.name}: no point at {u}, {v}; nearest {near['point_mm']}, wanted {x}, {y}")
            found.append(near["selection"])
        return found


class Sheet:
    def __init__(self, cad, doc, part, template=A3, scale="1:1", title=None):
        self.cad, self.doc = cad, doc
        self.number, self.title, self.material = DATA[part][:3]
        self.number, self.title, self.name = title or (self.number, self.title.replace("aussen", "außen"), part)
        self.template, self.scale, self.count = template, scale, 0
        self.later = []

    async def call(self, tool, /, **arguments):
        return await self.cad(tool, doc_name=self.doc, page_name=self.page, **arguments)

    def set(self, obj, **values):
        """Properties without a drawing tool of their own; written together at the end."""
        known = next((item for item in self.later if item["obj_name"] == obj), None)
        if known:
            known["values"].update(values)
        else:
            self.later.append({"obj_name": obj, "values": values})

    def new(self, kind):
        self.count += 1
        return f"{self.name}_{kind}{self.count}"

    async def start(self):
        page = await self.cad("techdraw_create_page", doc_name=self.doc, template=self.template, name=f"Blatt_{self.name}")
        self.page = page["name"]
        await self.call("techdraw_set_layout", texts={
            "drawing_title": self.title, "Sachnummer": self.number, "projekt": "Zykloidgetriebe 19:1",
            "document_type": "Einzelteil", "author_name": "FreeCAD-MCP", "Genehmiger": "offen", "owner_1": "Demo 07",
            "fc-date": datetime.date.today().isoformat(), "fc-sc": self.scale, "page_number": f"{list(SHEETS).index(self.name) + 1}/{len(SHEETS)}"})
        return self

    async def view(self, body, direction, x, y, scale=1.0, center=(0.0, 0.0, 0.0)):
        """Exterior view; ``center`` is the middle of the part's bounding box in the model."""
        made = await self.call("techdraw_create_view", source_names=[body], direction=direction, x=x, y=y, scale=scale,
                               name=self.new("Ansicht"))
        local = {2: lambda u, v: (u - center[0], (v - center[1]) * direction[2]),   # u=x, v=y; from below with y down
                 1: lambda u, v: (u - center[0], v - center[2])}[2 if direction[2] else 1]
        return View(self, made["name"], (x, y), scale, local)

    async def picture(self, body, x, y, scale=1.0):
        """Oblique view from above, Z up."""
        made = await self.call("techdraw_create_view", source_names=[body], direction=[1, -1, 1], x=x, y=y, scale=scale,
                               name=self.new("Ansicht"))
        await self.call("techdraw_set_layout", view_name=made["name"], rotation=-30)

    async def section(self, base, normal, origin, x, y, letter="A", scale=1.0, center=(0.0, 0.0), caption_at=None, rotation=0):
        """Section with its caption; coordinates are (along the cut, z). ``center`` is the middle of the cut part."""
        made = await self.call("techdraw_create_section", base_view=base.name, origin=origin, normal=normal, x=x, y=y, scale=scale,
                               name=self.new("Schnitt"), symbol=letter)
        if rotation:
            await self.call("techdraw_set_layout", view_name=made["name"], rotation=rotation)
        local = (lambda u, v: (u - center[0], v - center[1]))
        if normal[0] == 1:   # z runs to the right, y up
            local = (lambda u, v: (v - center[1], u - center[0]))
        if rotation == -90:   # z runs to the right
            local = (lambda u, v: (v - center[1], center[0] - u))
        ratio = f"{scale:g}:1"
        cx, cy = caption_at or (x, y + 30)
        await self.text([f"{letter}\u2013{letter} ({ratio})"], cx, cy, 5)
        return View(self, made["name"], (x, y), scale, local, rotation)

    async def text(self, lines, x, y, size=3.5, left=False):
        """Text block around (x, y), or with its left edge at x and its first line at y."""
        if left:
            x += max(text_width(line, size) for line in lines) / 2
            y -= (len(lines) - 1) * size * 1.6 / 2
        if len(lines) > 1:   # closer lines; the PDF cuts the foot of the last line then, so an invisible one follows
            lines = [*lines, "\u200b"]
        made = await self.call("techdraw_create_annotation", text=lines, x=x, y=y, size=size, name=self.new("Text"))
        if len(lines) > 1:
            self.set(made["name"], LineSpace=70)

    async def dimension(self, kind, pick, at, fit=None, limits=None, exact=False, count=None, round_=False):
        tolerance = {"fit": fit} if fit else {"upper": limits[0], "lower": limits[1]} if limits else {"exact": True} if exact else None
        for last in (False, False, True):   # TechDraw sometimes updates a view between the two calls: measure and pick again
            try:
                data = await self.call("techdraw_create_dimension", kind=kind, selections=await pick(), x=at[0], y=at[1],
                                       name=self.new("Mass"), tolerance=tolerance, count=count)
                break
            except _demo.DemoError as error:
                if last or "stale_selection" not in str(error):
                    raise
        # A diameter measured across a section or between hole centres gets no diameter sign from the tool, and plain
        # dimensions print two decimals ("16,00"): one number format for all.
        sign = "\u2300" if round_ or kind == "diameter" else "R" if kind == "radius" else ""
        self.set(data["name"], FormatSpec=(f"{count}\u00d7 " if count else "") + f"{sign}%.3w" + (f" {fit}" if fit else ""))
        return data["value"]

    async def dia(self, view, radius, at, u=0.0, v=0.0, frame=None, drop=9.0, **options):
        """Diameter of a circle; ``frame`` hangs a tolerance frame for its axis under the dimension line."""
        async def pick():
            return [await view.circle(radius, u, v)]

        value = await self.dimension("diameter", pick, at, **options)
        if frame:
            (x, y), side = view.paper(u, v), 1 if at[0] > view.paper(u, v)[0] else -1
            slope = atan2(at[1] - y, abs(at[0] - x)) - asin(LIFT[1] / hypot(at[0] - x, at[1] - y))
            px = at[0] - side * 17
            py = y + abs(px - x) * tan(slope)
            await self.hang((px, py), (px, py - drop), (px + side * 2, py - drop), view=view, **frame)
        return value

    async def linear(self, kind, view, p, q, at, datum=None, frame=None, way=None, frame_way=None, **options):
        """Distance along one paper axis. ``datum``/``frame`` go on the prolongation of the dimension line, as ISO 1101 asks for
        when the axis of a diameter is meant; ``way`` = the steps from the end of that line to the frame."""
        value = await self.dimension(kind, lambda: view.points(p, q), at, **options)
        for spec, way in (({"datum": datum} if datum else None, way), (frame, frame_way or way)):
            if not spec:
                continue
            ends, flat = (view.paper(*p), view.paper(*q)), kind == "distance_x"
            lift = LIFT[bool(options.get("fit") or options.get("limits"))]
            way = way or ((9, 0),)
            sign = 1 if (way[0][0] if flat else way[0][1]) > 0 else -1
            end = sign * max(sign * point[0 if flat else 1] for point in ends)
            points = [(end, at[1] - lift) if flat else (at[0] + lift, end)]
            for dx, dy in way:
                points.append((points[-1][0] + dx, points[-1][1] + dy))
            await self.hang(*points, view=view, **spec)
        return value

    async def wide(self, *args, **options):
        """Horizontal distance on paper."""
        return await self.linear("distance_x", *args, **options)

    async def high(self, *args, **options):
        """Vertical distance on paper."""
        return await self.linear("distance_y", *args, **options)

    async def angle(self, view, first, second, at, **options):
        """Angle between two straight edges, each given by its two end points."""
        async def pick():
            edges, found = (await view.geometry())["edges"], []
            for line in (first, second):
                ends = [view.to_local(*point) for point in line]
                for edge in edges:
                    points = edge["points_mm"]
                    if edge["curve"] == "Line" and any(
                            all(abs(p[0] - q[0]) + abs(p[1] - q[1]) < 0.03 for p, q in zip(points, order))
                            for order in (ends, ends[::-1])):
                        found.append(edge["selection"])
                        break
                else:
                    raise _demo.DemoError(f"{view.name}: no line {line}")
            return found

        return await self.dimension("angle", pick, at, **options)

    async def hang(self, *way, view, tip="None", **frame):
        """Line along paper points; with ``frame`` a tolerance frame or datum letter at its end."""
        points = [[px - view.center[0], py - view.center[1]] for px, py in way]
        if frame.get("datum"):
            tip = "Filled triangle"
        made = await self.call("techdraw_create_leader", view_name=view.name, points=points, name=self.new("Hinweis"),
                               **({"gdt": frame} if frame else {}))
        self.set(made["name"], StartSymbol=tip)

    async def leader(self, view, target, *way, reach=0.0, **frame):
        """Arrow on the model point ``target`` (or on a circle of radius ``reach`` around it), then along the paper points ``way``."""
        (x, y), (nx, ny) = view.paper(*target), way[0]
        part = reach * view.scale / hypot(nx - x, ny - y)
        await self.hang((x + (nx - x) * part, y + (ny - y) * part), *way, view=view, tip="Filled arrow", **frame)

    async def note(self, view, target, at, lines, size=3.5, reach=0.0):
        """Leader with text; ``at`` is where the leader bends towards the text."""
        x, y = at
        side = 1 if x >= view.paper(*target)[0] else -1
        width = max(text_width(line, size) for line in lines)
        await self.leader(view, target, (x, y), (x + side * 4, y), reach=reach)
        await self.text(lines, x + side * (7 + width / 2), y, size)

    async def gdt(self, view, target, *way, reach=0.0, **frame):
        """Tolerance frame or datum letter that belongs to a surface or an edge."""
        await self.leader(view, target, *way, reach=reach, **frame)

    async def notes(self, *lines, pieces=1, x=26, y=50, size=3.0):
        """General notes left of the title block."""
        await self.text([f"Werkstoff: {self.material}, Stückzahl {pieces}", *lines, *GENERAL], x, y, size, left=True)

    async def finish(self):
        """Write the deferred properties, then a picture and the PDF file."""
        if self.later:
            await self.cad("set_properties_bulk", doc_name=self.doc, items=self.later)
        name = f"{self.number.replace(' ', '')}_{self.title.replace(' ', '_')}"
        await self.cad.picture(self.doc, f"{name}.png", page_name=self.page, width=2048)
        path = self.cad.path(f"{name}.pdf")
        await self.call("techdraw_export_page", path=path, format="pdf", overwrite=True)
        return Path(path)


def at(radius, angle):
    return radius * cos(radians(angle)), radius * sin(radians(angle))


async def plate(cad, doc, bodies):
    s = await Sheet(cad, doc, "Plate").start()
    body, mid = bodies["Plate"], (0, 0, 8)
    top = await s.view(body, TOP, 105, 215, center=mid)
    cut = await s.section(top, FRONT, [0, 0, 8], 105, 105, center=(0, 8), caption_at=(105, 142))
    side = await s.view(body, FRONT, 310, 105, center=mid)
    low = await s.section(side, TOP, [0, 0, 7], 310, 215, "B", caption_at=(252, 279))
    await s.call("techdraw_set_layout", view_name=low.name, center_lines=["horizontal"])

    place = {"characteristic": "position", "value": 0.02, "diameter": True, "datums": ["B", "A"]}
    await s.dia(top, 3, (198, 256), *at(40, 18), fit="H7", count=20, frame=place)
    await s.dia(top, 2.5, (199, 222), *at(52.5, 0), fit="H7", count=2, frame=place)
    await s.high(top, (0, 40), (0, -40), (84, 230), exact=True, round_=True)
    await s.wide(top, (-52.5, 0), (52.5, 0), (122, 233), exact=True, round_=True)
    await s.note(top, at(52.5, 67.5), (146, 277), ["8× M5 durchgehend", "auf ⌀105, versetzt 22,5°"], reach=2.1)

    await s.wide(cut, (-60, 16), (60, 16), (105, 132), round_=True)
    await s.wide(cut, (-12, 16), (12, 16), (105, 123), round_=True)
    await s.wide(cut, (-19.075, 0), (19.075, 0), (105, 79), fit="H8", round_=True, datum="A")
    await s.high(cut, (59, 0), (60, 16), (188, 105))
    await s.high(cut, (19.075, 0), (19.075, 2), (177, 90))
    await s.high(cut, (-55, 16), (-55, 9), (39, 121))
    await s.high(cut, (-43, 16), (-43, 10.4), (29, 121), limits=(0.1, -0.1))
    await s.high(cut, (-1.87, 7), (-19.075, 0), (98, 91))
    await s.gdt(cut, (40, 0), (152, 86), datum="B")
    await s.gdt(cut, (58, 16), (172, 123), characteristic="parallelism", value=0.02, datums=["B"])

    await s.dimension("distance", lambda: low.points((59.572, 7.157), (58.868, 11.602)), (377.5, 241), count=2, round_=True)
    await s.angle(low, (at(12, 9), at(60, 9)), (at(12, 99), at(60, 99)), (355, 262))
    await s.angle(low, (at(12, 9), at(60, 9)), ((-63, 0), (63, 0)), (392, 221))
    await s.note(low, (23.57, 23.57), (350, 279), ["4× M5 – 9 tief", "von der Motorseite"], reach=2.1)
    await s.wide(low, (-23.57, -23.57), (23.57, -23.57), (310, 146), exact=True)
    await s.high(low, (-23.57, -23.57), (-23.57, 23.57), (242, 215), exact=True)
    await s.note(side, (-59.5, 0.5), (236, 86), ["1 × 45°"])
    await s.notes("Oberfläche Ra 3,2; ⌀38,15 H8, ⌀6 H7, ⌀5 H7 und Fläche gegenüber der Motorseite: Ra 1,6",
                  "20× ⌀6: 18° geteilt, erste bei 0°; ⌀6 und ⌀5: Grund flach, Tiefe = nutzbar",
                  "M5: 45° bzw. 90° geteilt; Schnitt B–B liegt 7 mm über der Motorseite", "Gewinde- und Durchgangslöcher: Position ⌀0,2 zu A")
    return await s.finish()


async def shaft(cad, doc, bodies):
    s = await Sheet(cad, doc, "Shaft", scale="5:1").start()
    body, mid = bodies["Shaft"], (0, 0, 21.5)
    low = await s.view(body, BOTTOM, 340, 235, 2, center=mid)
    top = await s.view(body, TOP, 340, 150, 2, center=mid)
    cut = await s.section(low, FRONT, [0, 0, 21.5], 155, 200, scale=5, center=(0, 21.5), caption_at=(155, 279), rotation=-90)

    await s.high(cut, (8.5, 0.5), (-8.5, 0.5), (24, 200), round_=True)
    await s.high(cut, (4, 0), (-4, 0), (36, 200), fit="H7", round_=True, datum="A", way=((0, -12), (-3, 0)))
    await s.high(cut, (4, 42.5), (-4, 42.5), (272, 200), fit="g6", round_=True, way=None, frame_way=((0, -14), (3, 0)),
                 frame={"characteristic": "position", "value": 0.01, "diameter": True, "datums": ["A"]})
    await s.high(cut, (5.5, 36), (-5.5, 36), (283, 200), round_=True)
    for z0, z1, u0, u1 in ((15, 22, -8.5, -10.5), (22, 25, -10.5, -10.5), (25, 32, -11.25, -5.5), (32, 36, -5.5, -4), (36, 43, -4, -3.5)):
        await s.wide(cut, (u0, z0), (u1, z1), (47.5 + 2.5 * (z0 + z1), 267))
    await s.wide(cut, (4, 0), (-3.5, 43), (155, 133))
    await s.wide(cut, (4, 0), (4, 20.5), (98, 142))
    await s.wide(cut, (4, 0), (0, 4.5), (58, 150))
    await s.note(cut, (0, 4.5), (80, 266), ["2× M4 radial,", "90° versetzt"], 3, reach=1.65)
    await s.note(cut, (3.75, 42.75), (268, 150), ["2× 0,5 × 45°"], 3)
    along = {"characteristic": "position", "value": 0.02, "diameter": True, "datums": ["A"]}
    for view, side, y, title in ((low, 1, 235, "Ansicht von unten (2:1)"), (top, -1, 150, "Ansicht von oben (2:1)")):
        await s.dia(view, 10, (389, y - 1), side * d.ECCENTRICITY, 0, fit="h6", frame=along)
        await s.wide(view, (0, 0), (side * d.ECCENTRICITY, 0), (340 + 15 * side, y - 27), exact=True)
        await s.text([title], 340, y - 38, 3)
    await s.dia(top, 10.5, (385, 172))
    await s.picture(body, 150, 92)
    await s.notes("Oberfläche Ra 3,2; ⌀20 h6, ⌀8 g6: Ra 0,8; ⌀8 H7: Ra 1,6",
                  "Exzenter theoretisch genau 180° versetzt, Positionen gelten gemeinsam; Parallelität zu A 0,01",
                  "Eine M4 liegt in Richtung des linken Exzenters", "Innenkanten an den Lagersitzen: R ≤ 0,3 oder Freistich")
    return await s.finish()


async def ring(cad, doc, bodies):
    s = await Sheet(cad, doc, "Ring").start()
    body, mid = bodies["Ring"], (0, 0, 10)
    top = await s.view(body, TOP, 105, 215, center=mid)
    cut = await s.section(top, FRONT, [0, 0, 10], 105, 105, center=(0, 10), caption_at=(105, 142))
    await s.picture(body, 325, 190)
    await s.dia(top, 2.75, (196, 247), *at(52.5, 22.5), count=8)
    await s.text(["45° geteilt, versetzt 22,5° zu ⌀5 F7"], 215, 257, 3)
    await s.dia(top, 2.5, (199, 222), *at(52.5, 0), fit="F7", count=2,
                frame={"characteristic": "position", "value": 0.02, "diameter": True})
    await s.wide(top, (-52.5, 0), (52.5, 0), (105, 233), exact=True, round_=True)
    await s.wide(cut, (-60, 20), (60, 20), (105, 132), round_=True)
    await s.wide(cut, (-44, 0), (44, 0), (105, 80), round_=True)
    await s.high(cut, (60, 0), (60, 20), (190, 105), fit="h7")
    await s.gdt(cut, (47, 0), (160, 84), datum="A")
    await s.gdt(cut, (47, 20), (172, 126), characteristic="parallelism", value=0.01, datums=["A"])
    await s.notes("Oberfläche Ra 3,2; Planflächen und ⌀5 F7: Ra 1,6", "8× ⌀5,5: Position ⌀0,2 zu den Bohrungen ⌀5 F7")
    return await s.finish()


async def disc(cad, doc, bodies):
    s = await Sheet(cad, doc, "Disc", scale="2:1").start()
    body = bodies["Disc"]
    edge = d.disc_profile()
    mid = [(min(p[i] for p in edge) + max(p[i] for p in edge)) / 2 for i in (0, 1)] + [4]
    top = await s.view(body, TOP, 115, 205, 2, center=mid)
    cut = await s.section(top, FRONT, [0, 0, 4], 115, 98, scale=2, center=(mid[0], 4), caption_at=(60, 118))
    await s.dia(top, d.OUT_HOLE / 2, (226, 214), *at(26, 0), fit="H8", count=6,
                frame={"characteristic": "position", "value": 0.02, "diameter": True, "datums": ["A"]})
    await s.wide(top, (-26, 0), (26, 0), (115, 188), exact=True, round_=True)
    await s.hang((222, 196.5), (222, 189), (226, 189), view=top, datum="C")
    outer = max(edge, key=lambda p: p[0] * cos(radians(38)) + p[1] * sin(radians(38)))
    await s.gdt(top, outer, (205, 262), characteristic="profile_line", value=0.02, datums=["A", "C"])
    await s.note(top, at(18.2, 30), (206, 243), ["Einbaumarke ⌀1,5 × 0,5 tief", "bei 30°, R 18,2"], 3, reach=0.75)
    await s.wide(cut, (-16, 0.3), (16, 0.3), (115, 76), fit="M7", round_=True, datum="A", frame_way=((-9, 0),),
                 frame={"characteristic": "perpendicularity", "value": 0.01, "diameter": True, "datums": ["B"]})
    await s.high(cut, (16.3, 0), (16.3, 8), (212, 98), limits=(0, -0.02))
    await s.gdt(cut, (33, 0), (190, 78), datum="B")
    await s.gdt(cut, (34, 8), (197, 119), characteristic="parallelism", value=0.01, datums=["B"])
    # placed on the middle of the section: TechDraw draws a text near it there anyway, whatever X says
    await s.leader(cut, (-15.85, 7.85), (91, 124), (95, 124))
    await s.text(["beidseitig 0,3 × 45°"], 115, 124, 3)
    await s.picture(body, 330, 215)
    tip, root = 2 * max(hypot(*p) for p in edge), 2 * min(hypot(*p) for p in edge)
    await s.text(["Kontur: maßgebend ist die STEP-Datei CD19-04.",
                  f"Bahn der Bolzenmitte: x = {d.PIN_CIRCLE:g}·cos t – 1,25·cos 20t,  y = {d.PIN_CIRCLE:g}·sin t – 1,25·sin 20t",
                  "t = 0 ist das Kurvental vor der Bohrung ⌀10,6 im Bild rechts; Bohrungen 60° geteilt",
                  "Kontur = Bahn, um 3,05 nach innen versetzt (Bolzenradius 3 + Spiel 0,05)",
                  f"{d.RATIO} Kurven, Kopfkreis ⌀{tip:.1f}, Fußkreis ⌀{root:.1f} (Hilfsmaße)".replace(".", ",")], 238, 145, 2.8, left=True)
    await s.notes("Einsatzgehärtet, Eht 0,5; Kontur, Bohrungen und Planflächen nach dem Härten schleifen oder hartfräsen",
                  "Oberfläche Ra 3,2; Kontur, Planflächen, ⌀32 M7 und ⌀10,6 H8: Ra 0,8",
                  "Einbau: Lager 6804 beidseitig 0,5 ± 0,1 gegen die Planflächen zurückgesetzt einpressen", pieces=2, size=2.8)
    return await s.finish()


async def carrier(cad, doc, bodies):
    s = await Sheet(cad, doc, "Carrier", scale="2:1").start()
    body, mid = bodies["Carrier"], (0, 0, 21.25)
    top = await s.view(body, TOP, 285, 228, center=mid)
    cut = await s.section(top, FRONT, [0, 0, 21.25], 128, 207, scale=2, center=(0, 21.25), caption_at=(128, 281))
    low = await s.view(body, BOTTOM, 362, 178, center=mid)
    cross = await s.section(top, [1, 0, 0], [0, 0, 21.25], 265, 95, "B", center=(0, 21.25), caption_at=(250, 148))

    place = {"characteristic": "position", "value": 0.02, "diameter": True, "datums": ["A"]}
    await s.wide(cut, (-37.5, 41.5), (37.5, 41.5), (128, 269), round_=True)
    await s.wide(cut, (-15, 42.5), (15, 42.5), (128, 258), fit="H7", round_=True, frame=place)
    await s.wide(cut, (-11, 0), (11, 0), (128, 154), fit="M7", round_=True, frame=place)
    await s.wide(cut, (-33.5, 6.85), (33.5, 6.85), (128, 145), fit="h12", round_=True)
    await s.wide(cut, (-35, 1), (35, 1), (128, 136), fit="k6", round_=True, datum="A")
    await s.high(cut, (36.5, 42.5), (34, 0), (226, 207))
    await s.high(cut, (37.5, 34.5), (36.5, 42.5), (213, 242))
    await s.high(cut, (37.5, 34.5), (35, 6.85), (213, 206), limits=(0.05, 0))
    await s.high(cut, (-35, 6.85), (-35, 9.5), (45, 196), fit="H13")
    await s.high(cut, (-30, 0), (-30, 21), (33, 186))
    await s.high(cut, (-11, 0), (-11, 9), (114, 173))
    await s.high(cut, (-8, 10.5), (-11, 0), (128, 176))
    await s.high(cut, (-15, 39.5), (-15, 42.5), (110, 246))

    await s.gdt(cut, (-36.3, 34.5), (51.5, 226), (49.5, 226), characteristic="runout", value=0.01, datums=["A"])
    await s.note(cut, (-34.5, 0.5), (50, 157), ["2× 1 × 45°"])
    await s.high(top, (0, 30), (0, -30), (262.5, 235), exact=True, round_=True)
    await s.note(top, at(30, 30), (328, 264), ["6× M6 – 15 tief", "auf ⌀60, 60° geteilt"], 3, reach=2.5)
    await s.note(top, at(26, 60), (320, 280), ["6× Entlüftung ⌀3 durchgehend"], 3, reach=1.5)
    await s.dia(low, 4, (303, 150), *at(26, 120), fit="H7", count=6, frame=place)
    await s.wide(low, (-26, 0), (26, 0), (362, 194.5), exact=True, round_=True)
    await s.dia(low, 8, (393, 146))
    await s.text(["Draufsicht (1:1)"], 240, 264, 3)
    await s.text(["Ansicht von unten (1:1)"], 362, 133, 3)
    await s.wide(cross, (32.5, 42.5), (32.5, 27.5), (279, 141))
    await s.notes("Oberfläche Ra 3,2; ⌀70 k6, ⌀22 M7: Ra 0,8; ⌀30 H7, ⌀8 H7: Ra 1,6",
                  "6× ⌀8: 60° geteilt, Stifte bis auf Grund, mit Fügekleber (Typ Loctite 648) sichern",
                  "Innenkanten an den Lagersitzen: ⌀70 R ≤ 0,6, ⌀22 R ≤ 0,3 oder Freistich",
                  "Nut für Sicherungsring DIN 471 – 70 × 2,5", "Gewinde- und Durchgangslöcher: Position ⌀0,2 zu A")
    return await s.finish()


async def cover(cad, doc, bodies):
    s = await Sheet(cad, doc, "Cover").start()
    body, mid = bodies["Cover"], (0, 0, 17.45)
    top = await s.view(body, TOP, 105, 222, center=mid)
    cut = await s.section(top, FRONT, [0, 0, 17.45], 105, 110, center=(0, 17.45), caption_at=(40, 157))
    low = await s.view(body, BOTTOM, 297, 222, center=mid)
    turn = radians(22.5)
    slant = await s.section(top, [sin(turn), -cos(turn), 0], [0, 0, 17.45], 297, 110, "B", center=(0, 17.45), caption_at=(297, 148))

    await s.dia(top, 5, (199, 182), *at(52.5, -22.5), count=8)
    await s.note(top, at(52.5, 45), (158, 276), ["8× M4 – 10 tief", "45° geteilt auf ⌀105"], reach=1.65)
    await s.high(top, (0, 52.5), (0, -52.5), (91.8, 236), exact=True, round_=True)
    await s.wide(cut, (-60, 33.9), (60, 33.9), (105, 146), round_=True)
    await s.wide(cut, (-45, 34.9), (45, 34.9), (105, 137), fit="H7", round_=True, datum="A", way=((24, 0),))
    await s.wide(cut, (-35.5, 0), (35.5, 0), (105, 80), round_=True)
    await s.high(cut, (60, 0), (59, 34.9), (192, 110), limits=(0.1, -0.1))
    await s.high(cut, (45, 10), (45, 34.9), (179, 116), limits=(0, -0.05))
    await s.high(cut, (43.03, 0), (43.03, 5.2), (179, 87))
    await s.high(cut, (-55, 0), (-55, 6.2), (39, 86))
    await s.high(cut, (-42.5, 6.9), (-45, 34.9), (39, 115), limits=(0.2, 0))
    await s.gdt(cut, (-48, 0), (52, 74), characteristic="perpendicularity", value=0.02, datums=["A"])
    await s.gdt(cut, (-43.7, 10), (70, 119), (76, 119), characteristic="runout", value=0.01, datums=["A"])
    place = {"characteristic": "position", "value": 0.02, "diameter": True, "datums": ["A"]}
    await s.dia(low, 3.03, (386, 260), *at(40, -18), limits=(0.02, 0), count=20, frame=place)
    await s.dia(low, 2.5, (388, 228), 52.5, 0, fit="F7", count=2, frame=place)
    await s.dia(low, 2.75, (387, 188), *at(52.5, 22.5), count=8)
    await s.high(low, (0, 40), (0, -40), (286.8, 236), exact=True, round_=True)
    await s.text(["Ansicht von unten"], 297, 157, 3)
    await s.wide(slant, (-42.5, 6.9), (42.5, 6.9), (297, 80), round_=True)
    await s.high(slant, (57.5, 24), (57.5, 34.9), (367, 122))
    await s.note(slant, (59.5, 34.4), (366, 140), ["1 × 45°"])
    await s.notes("Oberfläche Ra 3,2; ⌀90 H7: Ra 0,8; ⌀6,06, ⌀5 F7 und Unterseite: Ra 1,6",
                  "20× ⌀6,06: 18° geteilt; ⌀6,06 und ⌀5: Grund flach, Tiefe = nutzbar", "Innenkante am Lagersitz ⌀90: R ≤ 0,6 oder Freistich", "⌀10 und ⌀5,5 auf ⌀105, 45° geteilt, versetzt 22,5° zu M4",
                  "Gewinde- und Durchgangslöcher: Position ⌀0,2 zu A")
    return await s.finish()


async def retainer(cad, doc, bodies):
    s = await Sheet(cad, doc, "Retainer", scale="1:1").start()
    body, mid = bodies["Retainer"], (0, 0, 2.5)
    top = await s.view(body, TOP, 105, 215, center=mid)
    cut = await s.section(top, FRONT, [0, 0, 2.5], 105, 105, center=(0, 2.5), caption_at=(105, 134))
    await s.picture(body, 325, 220)
    await s.dia(top, 2.25, (196, 240), *at(52.5, 0), count=8)
    await s.wide(top, (-52.5, 0), (52.5, 0), (105, 230), exact=True, round_=True)
    await s.wide(cut, (-60, 0), (60, 0), (105, 84), round_=True)
    await s.wide(cut, (-40, 0), (40, 0), (105, 93), round_=True)
    await s.high(cut, (60, 0), (59, 5), (180, 114))
    made = await s.call("techdraw_create_detail", base_view=cut.name, anchor=[52.5, 0], radius=9, x=300, y=110, scale=5,
                        name=s.new("Einzelheit"))
    zoom = View(s, made["name"], (300, 110), 5, lambda u, v: (u - 52.5, v - 2.5))
    await s.text(["Einzelheit 1 (5:1)"], 300, 161, 5)
    await s.wide(zoom, (48, 5), (57, 5), (300, 146), round_=True)
    await s.angle(zoom, ((48, 5), (50.25, 2.75)), ((57, 5), (54.75, 2.75)), (300, 133))
    await s.wide(zoom, (50.25, 0), (54.75, 0), (300, 87), round_=True)
    await s.note(zoom, (59.5, 4.5), (356, 138), ["1 × 45°"])
    await s.notes("Oberfläche Ra 3,2", "8× ⌀4,5: 45° geteilt, Position ⌀0,2")
    return await s.finish()


async def spacers(cad, doc, bodies):
    s = await Sheet(cad, doc, "SpacerOuter", template=A4, title=("CD19-08 + CD19-09", "Distanzringe", "Spacers")).start()
    # only the diameter on the bearing seat (90 H7 in the cover, 70 k6 on the carrier) needs a play that is sure to fit
    for number, (name, x, outer, inner, outer_limits, inner_limits) in enumerate((
            ("SpacerOuter", 80, 45, 42, (-0.05, -0.15), None), ("SpacerInner", 205, 37.5, 35, None, (0.15, 0.05)))):
        top = await s.view(bodies[name], TOP, x, 145, center=(0, 0, 2.5))
        cut = await s.section(top, FRONT, [0, 0, 2.5], x, 78, "AB"[number], center=(0, 2.5), caption_at=(x + 28, 92))
        await s.wide(cut, (-outer, 0), (outer, 0), (x, 60), limits=outer_limits, round_=True)
        await s.wide(cut, (-inner, 0), (inner, 0), (x, 69), limits=inner_limits, round_=True)
        await s.high(cut, (outer, 0), (outer, 5), (x + 58, 92), limits=(0.4, 0.3))
        await s.text([f"{DATA[name][0]}", DATA[name][1].replace("aussen", "außen")], x, 160)
    # Bearings 6814 may be up to 0.15 narrower than 10, the seat in the cover is 24.85..24.9 deep: rings of exactly 5 would leave the
    # outer rings loose under the retainer. Largest height needed: 24.9 + 0.1 - 2 x 9.85 = 5.3.
    await s.notes("Höhe 5 ist Fertigmaß im Modell, bemaßt ist die Anlieferung;", "beim Einbau beide Ringe zusammen schleifen (Differenz ≤ 0,01),",
                  "bis der obere Lageraußenring 0,05 bis 0,10 übersteht", "Oberfläche Ra 3,2; Planflächen Ra 1,6",
                  pieces="je 1", x=24, y=48, size=2.2)
    return await s.finish()


async def washer(cad, doc, bodies):
    s = await Sheet(cad, doc, "Washer", template=A4).start()
    outer, inner, thick = d.WASHER
    top = await s.view(bodies["Washer"], TOP, 105, 140, center=(0, 0, thick / 2))
    cut = await s.section(top, FRONT, [0, 0, thick / 2], 105, 80, center=(0, thick / 2), caption_at=(133, 91))
    await s.wide(cut, (-outer / 2, 0), (outer / 2, 0), (105, 62), limits=(0, -0.1), round_=True)
    await s.wide(cut, (-inner / 2, 0), (inner / 2, 0), (105, 71), limits=(0.1, 0), round_=True)
    await s.high(cut, (outer / 2, 0), (outer / 2, thick), (160, 92), limits=(0.04, -0.04))
    await s.picture(bodies["Washer"], 215, 140)
    await s.notes("Eben, gratfrei; Kanten beidseitig verrundet", "Läuft gefettet zwischen Scheiben und Gehäuse", pieces=4, x=24, y=48, size=2.2)
    return await s.finish()


SHEETS = {"Plate": plate, "Shaft": shaft, "Ring": ring, "Disc": disc, "Carrier": carrier, "Cover": cover, "Retainer": retainer,
          "Spacers": spacers, "Washer": washer}


async def build(cad, doc, bodies, only=None):
    """All sheets (or those named in ``only``); returns the PDF files."""
    files = []
    for name in only or SHEETS:
        cad.step(f"drawing {name}")
        files.append(await SHEETS[name](cad, doc, bodies))
    return files


if __name__ == "__main__":
    options = argparse.ArgumentParser(add_help=False)
    options.add_argument("--sheet", choices=list(SHEETS), action="append", help="only this sheet (may be repeated)")
    options.add_argument("--parts", required=True, help="the document with the parts (drive_parts.FCStd)")
    chosen, sys.argv[1:] = options.parse_known_args()

    async def demo(cad):
        for name in (await cad("get_status"))["documents"]:   # a second run starts from the saved parts
            if name == Path(chosen.parts).stem:
                await cad("close_document_safe", doc_name=name, discard_changes=True)
        doc = (await cad("open_document", path=str(Path(chosen.parts).resolve())))["name"]
        names = {item: item for item in ("Plate", "Shaft", "Ring", "Disc", "Carrier", "Cover", "Retainer", "SpacerOuter", "SpacerInner", "Washer")}
        for path in await build(cad, doc, names, chosen.sheet):
            print(f"  {path.name}")

    _demo.run(demo, "Demo 7: drawings")
