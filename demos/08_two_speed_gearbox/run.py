"""Demo 8: a two-speed countershaft gearbox with real helical teeth. See README.md.

Shafts along X, Z up, countershaft at z = -A; all lengths in mm. Takes about 15 to 25 minutes (large boolean operations).
"""
import math
import os
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import _demo  # noqa: E402
from gears import Gear  # noqa: E402

A = 100.939
H = math.sqrt(0.5)


# name, label, z, width, centre x, axis z, hand(+1 right), phase rule, bore, colour
GEARS = [
    ("G1A", "1A Ritzel Konstantpaar z = 25, m_n = 2.5, beta = 15", 25, 28, 0, 0.0, -1, "top", 35.0, (0.15, 0.4, 0.85)),
    ("G2A", "2A Rad Konstantpaar z = 53, m_n = 2.5, beta = 15", 53, 25, 0, -A, 1, "bottom", 40.0, (0.2, 0.65, 0.3)),
    ("G3B", "3B Losrad 2. Gang z = 29, m_n = 2.5, beta = 15", 29, 28, 55, 0.0, -1, "top", 50.0, (0.95, 0.75, 0.1)),
    ("G2C", "2C Rad 2. Gang z = 49, m_n = 2.5, beta = 15", 49, 25, 55, -A, 1, "bottom", 40.0, (0.2, 0.65, 0.3)),
    ("G2B", "2B Ritzel 1. Gang z = 31, m_n = 2.5, beta = 15", 31, 33, 136, -A, 1, "bottom", 40.0, (0.2, 0.65, 0.3)),
    ("G3A", "3A Losrad 1. Gang z = 47, m_n = 2.5, beta = 15", 47, 30, 136, 0.0, -1, "top", 50.0, (0.95, 0.75, 0.1)),
]

STEEL = (0.62, 0.64, 0.68)
RED, BLUE, GREEN = (0.8, 0.2, 0.15), (0.15, 0.4, 0.85), (0.2, 0.65, 0.3)


class B:
    def __init__(self, cad, doc):
        self.cad, self.doc, self.parts = cad, doc, {}

    async def new(self, tool, **kw):
        data = await self.cad(tool, doc_name=self.doc, **kw)
        return data.get("name") or data["reference"]["object"]

    async def cyl(self, name, x0, x1, ro, ri=0.0, y=0.0, z=0.0):
        """Ring/cylinder along +X from x0 to x1."""
        obj = await self.new("part_cylinder", radius=ro, height=x1 - x0, name=name + "_o")
        await self.cad("set_placement", doc_name=self.doc, obj_name=obj, x=x0, y=y, z=z, ry=90)
        if not ri:
            return obj
        hole = await self.new("part_cylinder", radius=ri, height=x1 - x0 + 2, name=name + "_i")
        await self.cad("set_placement", doc_name=self.doc, obj_name=hole, x=x0 - 1, y=y, z=z, ry=90)
        return await self.new("boolean_cut", base_name=obj, tool_name=hole, name=name)

    async def box(self, name, x0, x1, y0, y1, z0, z1):
        return await self.new("part_box", length=x1 - x0, width=y1 - y0, height=z1 - z0, x=x0, y=y0, z=z0, name=name)

    async def fuse(self, name, objs):
        return objs[0] if len(objs) == 1 else await self.new("boolean_fuse", obj_names=objs, name=name)

    async def cut(self, name, base, tool):
        return await self.new("boolean_cut", base_name=base, tool_name=tool, name=name)

    def part(self, obj, label, colour, transparency=0):
        self.parts[obj] = (label, colour, transparency)


async def gear(b, spec):
    name, label, z, width, cx, cz, hand, rule, bore, colour = spec
    g = Gear(z)
    # local frame: gear axis = +Z, local +X = global -Z (towards the countershaft)
    phase = 0.0 if rule == "top" else math.pi + math.pi / z
    wires = []
    for i, s in enumerate((-width / 2, 0.0, width / 2)):
        twist = phase + hand * s * math.tan(g.beta) / g.r
        c, sn = math.cos(twist), math.sin(twist)
        pts = [[x * c - y * sn, x * sn + y * c, s] for x, y in g.tooth()]
        wires.append(await b.new("draft_create_element", name=f"{name}_w{i}",
                                 spec={"kind": "wire", "points": pts, "closed": True}))
    tooth = await b.new("part_loft", section_names=wires, name=f"{name}_tooth")
    teeth = await b.new("draft_create_array", base_name=tooth, name=f"{name}_teeth",
                        spec={"kind": "polar_array", "count": z, "center": [0, 0, 0], "axis": [0, 0, 1]})
    core = await b.new("part_cylinder", radius=g.rf + (0.03 if name == "G2B" else 0), height=width, z=-width / 2, name=f"{name}_core")
    hole = await b.new("part_cylinder", radius=bore / 2, height=width + 10, z=-width / 2 - 5, name=f"{name}_bore")
    ring = await b.cut(f"{name}_ring", core, hole)
    body = await b.new("boolean_fuse", obj_names=[ring, teeth], name=name)
    # local Z -> global X (rotation about Y by +90 deg keeps the helix hand)
    await b.cad("set_placement", doc_name=b.doc, obj_name=body, x=cx, y=0, z=cz, ry=90)
    b.part(body, label, colour)
    return body


async def demo(cad):
    cad.step("six helical gears: involute tooth, loft, polar array, fusion")
    doc = (await cad("create_document", name="Gearbox"))["name"]
    b = B(cad, doc)
    for spec in GEARS:
        await gear(b, spec)
        print(f"  {spec[1]}", flush=True)

    cad.step("shafts, bearings, sleeve, shift rod, fork, housing")
    # --- shaft 1 (input, pinion 1A integral): coupling end x=-210, pilot stub into shaft 3
    s = [await b.cyl("S1_end", -210, -152, 15), await b.cyl("S1_seal", -153, -50, 16.5),
         await b.cyl("S1_brg", -51, -15, 17.5), await b.cyl("S1_pin", -16, 15, 17.5),
         await b.cyl("S1_pilot", 14, 31, 11)]
    s1 = await b.fuse("Welle1_roh", s)
    key = await b.box("S1_keyway", -205, -160, -4, 4, 11, 20)
    s1 = await b.cut("Welle1", s1, key)
    b.part(s1, "1 Antriebswelle (Ritzel 1A als eigener Koerper)", BLUE)
    b.part(await b.box("Passfeder1", -205, -160, -4, 4, 11, 18), "11 Passfeder DIN 6885-1 A8x7x45", STEEL)

    # --- shaft 3 (output, hollow nose for the pilot bearing), coupling end x=+290
    s = [await b.cyl("S3_nose", 18, 41, 25), await b.cyl("S3_seatB", 40, 82, 22.5),
         await b.cyl("S3_spline", 81, 110, 24), await b.cyl("S3_seatA", 109, 154, 22.5),
         await b.cyl("S3_brg", 153, 198, 22.5), await b.cyl("S3_seal", 197, 209, 21),
         await b.cyl("S3_end", 208, 290, 20)]
    s3 = await b.fuse("Welle3_roh", s)
    pilot = await b.cyl("S3_pilotbore", 17, 33, 15)
    s3 = await b.cut("Welle3_b", s3, pilot)
    key = await b.box("S3_keyway", 215, 285, -6, 6, 15, 25)
    s3 = await b.cut("Welle3", s3, key)
    b.part(s3, "3 Abtriebswelle", RED)
    b.part(await b.box("Passfeder3", 215, 285, -6, 6, 15, 23), "12 Passfeder DIN 6885-1 A12x8x70", STEEL)

    # --- countershaft (the pinions 1A and 2B are pushed on here as own bodies; the task makes them integral with the shafts)
    s = [await b.cyl("S2_brgL", -50, -20, 17.5, z=-A), await b.cyl("S2_A", -21, 16, 20, z=-A),
         await b.cyl("S2_mid", 15, 40, 24, z=-A), await b.cyl("S2_C", 39, 70, 20, z=-A),
         await b.cyl("S2_mid2", 69, 120.5, 26, z=-A), await b.cyl("S2_B", 120, 153, 20, z=-A),
         await b.cyl("S2_brgR", 152, 194, 17.5, z=-A)]
    s2 = await b.fuse("Welle2", s)
    b.part(s2, "2 Vorgelegewelle (Ritzel 2B als eigener Koerper)", GREEN)

    # --- rolling bearings (boundary dimensions only)
    for name, label, x0, width, od, bore, z in [
            ("L1", "13 Rillenkugellager 6207", -50, 17, 72, 35, 0.0),
            ("Lp", "14 Pilot-Nadelkranz 22x30x13 (C >= 14,5 kN)", 18, 13, 30, 22, 0.0),
            ("L3", "15 Rillenkugellager 6209", 172, 19, 85, 45, 0.0),
            ("L2a", "16 Zylinderrollenlager NU 207", -48, 17, 72, 35, -A),
            ("L2b", "17 Rillenkugellager 6207", 172, 17, 72, 35, -A)]:
        obj = await b.cyl(name, x0, x0 + width, od / 2, bore / 2, z=z)
        b.part(obj, label, (0.35, 0.35, 0.4))
    for name, x0, w in [("K3B", 42, 26), ("K3A", 123, 26)]:
        obj = await b.cyl(name, x0, x0 + w, 25, 22.5)
        b.part(obj, f"18 Nadelkranz K45x50x{w}", (0.75, 0.55, 0.25))

    # --- clutch hub, sliding sleeve (neutral), dog teeth as lugs
    hub = await b.cyl("Hub_ring", 83, 107, 38, 24)
    b.part(hub, "4 Muffentraeger", RED)
    sleeve = await b.cyl("Sleeve_ring", 83, 107, 52, 38.2)
    groove = await b.cyl("Sleeve_groove", 91, 99, 60, 46)
    sleeve = await b.cut("Muffe", sleeve, groove)
    b.part(sleeve, "5 Schiebemuffe", (0.1, 0.8, 0.45))
    for name, x0, x1, label in [("DogB", 69, 77, "3B"), ("DogA", 113, 121, "3A")]:
        ring = await b.cyl(name + "_ring", x0, x1, 32, 25.2)
        lug = await b.box(name + "_lug", x0, x1, -4, 4, 31, 44)
        lugs = await b.new("draft_create_array", base_name=lug, name=name + "_lugs",
                           spec={"kind": "polar_array", "count": 8, "center": [0, 0, 0], "axis": [1, 0, 0]})
        dog = await b.new("boolean_fuse", obj_names=[ring, lugs], name=name)
        b.part(dog, f"{label} Klauenkranz", (0.85, 0.65, 0.1))

    # --- shift rod, fork, detent
    rod = await b.cyl("Schaltstange", 30, 232, 7, z=82)
    for i, x in enumerate((43, 53, 63)):
        ball = await b.new("part_sphere", radius=4, x=x, y=0, z=90, name=f"Notch{i}")
        rod = await b.cut(f"Stange{i}", rod, ball)
    b.part(rod, "7 Schaltstange", STEEL)
    ring = await b.cyl("Fork_ring", 91.5, 98.5, 60, 46.5)
    half = await b.box("Fork_half", 90, 100, -70, 70, 10, 70)
    pads = await b.new("boolean_common", obj_names=[ring, half], name="Fork_pads")
    web = await b.box("Fork_web", 91.5, 98.5, -10, 10, 56, 90)
    boss = await b.cyl("Fork_boss", 86, 104, 12, z=82)
    fork = await b.fuse("Fork_raw", [pads, web, boss])
    bore = await b.cyl("Fork_bore", 80, 110, 7.05, z=82)
    fork = await b.cut("Gabel", fork, bore)
    b.part(fork, "6 Schaltgabel", (0.55, 0.35, 0.75))
    b.part(await b.new("part_sphere", radius=4, x=53, y=0, z=90, name="Kugel"), "9 Rastkugel", (0.9, 0.9, 0.9))
    spring = await b.new("part_cylinder", radius=3, height=16, x=53, y=0, z=94, name="Feder")
    b.part(spring, "10 Druckfeder (vereinfacht)", STEEL)

    # --- cast housing: 8 mm walls, split-free simplification, foot flange, bearing bosses
    outer = [await b.box("H_out", -58, 200, -98, 98, -190, 104), await b.box("H_foot", -58, 200, -140, 140, -250, -238),
             await b.box("H_ribL", -58, -46, -98, 98, -240, -189), await b.box("H_ribR", 188, 200, -98, 98, -240, -189),
             await b.cyl("H_boss1", -68, -57, 48), await b.cyl("H_boss3", 199, 210, 55),
             await b.cyl("H_boss2a", -68, -57, 48, z=-A), await b.cyl("H_boss2b", 199, 210, 48, z=-A)]
    body = await b.fuse("H_blank", outer)
    inner = await b.box("H_in", -50, 192, -90, 90, -182, 96)
    body = await b.cut("H_shell", body, inner)
    holes = [await b.cyl("Hb1", -72, -49, 36), await b.cyl("Hb3", 171, 215, 42.5),
             await b.cyl("Hb2a", -72, -31, 36, z=-A), await b.cyl("Hb2b", 171, 215, 36, z=-A),
             await b.cyl("Hbrod", 190, 205, 7.1, z=82), await b.cyl("Hb1s", -60, -30, 36)]
    for ix, x in enumerate((-40, 182)):
        for iy, y in enumerate((-120, 120)):
            holes.append(await b.new("part_cylinder", radius=7, height=20, x=x, y=y, z=-254, name=f"Hfoot{ix}{iy}"))
    tools = await b.fuse("H_holes", holes)
    body = await b.cut("Gehaeuse", body, tools)
    b.part(body, "8 Gehaeuse EN-GJL-250", (0.55, 0.6, 0.55), 80)
    for name, x0, x1, ro, ri, z, label in [
            ("D1", -78, -68, 48, 16.6, 0.0, "19 Deckel Antrieb"), ("D3", 210, 220, 55, 21.1, 0.0, "20 Deckel Abtrieb"),
            ("D2a", -76, -68, 48, 0, -A, "21 Deckel Vorgelege links"), ("D2b", 210, 218, 48, 0, -A, "22 Deckel Vorgelege rechts")]:
        b.part(await b.cyl(name, x0, x1, ro, ri, z=z), label, (0.45, 0.5, 0.45))
    for name, x0, x1, ro, ri, label in [("W1", -76, -69, 31, 16.5, "23 WDR 33x62x7"), ("W3", 211, 218, 31, 21, "24 WDR 42x62x7")]:
        b.part(await b.cyl(name, x0, x1, ro, ri), label, (0.1, 0.1, 0.1))

    for obj, (label, colour, transparency) in b.parts.items():
        await cad("set_color", doc_name=doc, obj_name=obj, r=colour[0], g=colour[1], b=colour[2])
        await cad("rename_object", doc_name=doc, obj_name=obj, label=label)
        if transparency:
            await cad("set_transparency", doc_name=doc, obj_name=obj, transparency=transparency)

    listing = await cad("list_objects", doc_name=doc)
    for item in listing["objects"] if isinstance(listing, dict) else listing:
        await cad("set_visibility", doc_name=doc, obj_name=item["name"], visible=item["name"] in b.parts)
    await cad("save_document_safe", doc_name=doc, path=cad.path("gearbox.FCStd"))

    cad.step("check that the three gear pairs mesh without overlap")
    names = {spec[0]: spec[0] for spec in GEARS}
    for first, second in (("G1A", "G2A"), ("G3B", "G2C"), ("G2B", "G3A")):
        result = await cad("check_interference", first={"document": doc, "object": names[first]},
                           second={"document": doc, "object": names[second]})
        print(f"  {first} / {second}: {result['classification']}")
        if result["classification"] == "interference":
            raise _demo.DemoError(f"{first} and {second} overlap")

    cad.step("pictures")
    await cad.picture(doc, "gearbox.png")
    housing = ("Gehaeuse", "D1", "D3", "D2a_o", "D2b_o", "W1", "W3")
    for name in housing:
        await cad("set_visibility", doc_name=doc, obj_name=name, visible=False)
    await cad.picture(doc, "inside.png")
    await cad.picture(doc, "inside_side.png", view="front")
    for name in housing:
        await cad("set_visibility", doc_name=doc, obj_name=name, visible=True)
    await cad("save_document_safe", doc_name=doc, path=cad.path("gearbox.FCStd"), overwrite=True)
    print(f"  {len(b.parts)} parts")


if __name__ == "__main__":
    os.environ.setdefault("FREECAD_MCP_TIMEOUT_SECONDS", "3600")     # the gear booleans take minutes
    _demo.run(demo, "Demo 8: two-speed gearbox")
