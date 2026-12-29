"""The parts of the cycloidal drive, each a PartDesign Body in one document."""
from math import cos, radians, sin

import design as d


class Part:
    """Short names for the few modelling steps the parts need."""

    def __init__(self, cad, doc, name):
        self.cad, self.doc, self.name, self.count = cad, doc, name, 0

    async def start(self):
        self.body = (await self.cad("partdesign_body", doc_name=self.doc, name=self.name))["name"]
        return self

    async def sketch(self, *profiles, z=0.0, points=None, **plane):
        self.count += 1
        sketch = (await self.cad("create_sketch", doc_name=self.doc, body_name=self.body, name=f"{self.name}S{self.count}",
                                 offset=z, **plane))["name"]
        for number, profile in enumerate(profiles):
            await self.cad("sketch_add_profile", doc_name=self.doc, sketch_name=sketch, name=f"P{number}", profile=profile)
        if points:
            await self.cad("sketch_add_bspline", doc_name=self.doc, sketch_name=sketch, points=points)
        return sketch

    async def pad(self, z, length, *profiles, points=None):
        self.tip = (await self.cad("partdesign_pad", doc_name=self.doc, length=length, name=f"{self.name}Pad",
                                   sketch_name=await self.sketch(*profiles, z=z, points=points)))["name"]

    async def cut(self, top, depth, *profiles):
        """Remove the profiles from height ``top`` down by ``depth``."""
        self.tip = (await self.cad("partdesign_pocket", doc_name=self.doc, length=depth, name=f"{self.name}Cut",
                                   sketch_name=await self.sketch(*profiles, z=top)))["name"]

    async def groove(self, z0, z1, inner, outer):
        """Ring groove from radius ``inner`` to ``outer``."""
        sketch = await self.sketch({"kind": "rectangle", "width": outer - inner, "height": z1 - z0,
                                    "position": [(outer + inner) / 2, (z0 + z1) / 2]}, plane="XZ", z_up=True)
        self.tip = (await self.cad("partdesign_groove", doc_name=self.doc, sketch_name=sketch, name=f"{self.name}Groove"))["name"]

    async def holes(self, top, pattern, diameter, **options):
        """Hole feature on the upper or lower face; ``pattern`` as in partdesign_hole_pattern."""
        faces = (await self.cad("list_subelements", doc_name=self.doc, obj_name=self.body, kind="face",
                                filters={"geometry_type": "plane", "normal": [0, 0, 1 if top else -1]}))["items"]
        face = (max if top else min)(faces, key=lambda item: item["position"][2])
        self.tip = (await self.cad("partdesign_hole_pattern", doc_name=self.doc, face_selection=face["selection"], pattern=pattern,
                                   diameter=diameter, name=f"{self.name}Holes", **options))["name"]

    async def chamfer(self, size, *circles):
        """Chamfer full circles given as (radius, z)."""
        for radius, z in circles:
            self.tip = (await self.cad("partdesign_chamfer", doc_name=self.doc, base_name=self.tip, size=size, edge_filter={
                "expected_count": 1, "filters": {"geometry_type": "circle", "position": [0, 0, z],
                                                 "radius": {"min": radius - 0.001, "max": radius + 0.001}}}))["name"]


def circle(diameter, x=0.0, y=0.0):
    return {"kind": "circle", "diameter": diameter, "position": [x, y]}


def around(count, radius, diameter, start=0.0):
    return {"kind": "bolt_circle", "count": count, "pitch_diameter": 2 * radius, "hole_diameter": diameter, "start_angle": start}


def ring_of(count, radius, start=0.0):
    return {"kind": "bolt_circle", "count": count, "pitch_diameter": 2 * radius, "start_angle": start}


async def radial_hole(part, angle, z, diameter, start, length):
    """Two holes 90 degrees apart that run outwards from radius ``start``."""
    plane = (await part.cad("partdesign_datum", doc_name=part.doc, body_name=part.body, kind="plane", name=f"{part.name}Radial",
                            x=start * cos(radians(angle)), y=start * sin(radians(angle)), z=z, rotation_y=90, rotation_z=angle))["name"]
    sketch = await part.sketch()
    await part.cad("sketch_set_attachment", doc_name=part.doc, sketch_name=sketch, support_name=plane)
    await part.cad("sketch_add_profile", doc_name=part.doc, sketch_name=sketch, name="Bore", profile=circle(diameter))
    hole = (await part.cad("partdesign_pocket", doc_name=part.doc, sketch_name=sketch, length=length, reversed=True,
                           name=f"{part.name}SetScrew"))["name"]
    part.tip = (await part.cad("partdesign_polar_pattern", doc_name=part.doc, feature_name=hole, axis="Z", angle=90, occurrences=2,
                               name=f"{part.name}SetScrews"))["name"]


SCREW_CIRCLE = 52.5


async def plate(cad, doc):
    p = await Part(cad, doc, "Plate").start()
    await p.pad(0, 16, circle(120))
    await p.chamfer(1, (60, 0))
    await p.cut(2, 2, circle(38.15))                                        # motor pilot 38.1 with play, the bearing 608 centres
    await p.cut(16, 14, circle(24))                                         # room for the shaft hub
    await p.cut(16, 5.6, around(d.RING_PINS, d.PIN_CIRCLE, 2 * d.PIN_RADIUS))
    await p.cut(16, 7, around(2, SCREW_CIRCLE, 5))                        # dowel pins
    await p.holes(True, ring_of(8, SCREW_CIRCLE, 22.5), 4.2, through_all=True, threaded=True, thread_size="M5")
    await p.holes(False, ring_of(4, 47.14 / 2 ** 0.5 * 1.0, 45), 4.2, depth=9, threaded=True, thread_size="M5")
    await radial_hole(p, 9, 7, 4.5, 10, 55)                                 # reach the set screws of the shaft
    return p


async def shaft(cad, doc):
    p = await Part(cad, doc, "Shaft").start()
    await p.pad(0, 15, circle(17))                                          # bearing A must pass over it, 1.25 off centre
    await p.pad(15, 7, circle(20, d.ECCENTRICITY))
    await p.pad(22, 3, circle(21))
    await p.pad(25, 7, circle(20, -d.ECCENTRICITY))
    await p.pad(32, 4, circle(11))
    await p.pad(36, 7, circle(8))
    await p.chamfer(0.5, (4, 43), (8.5, 0))
    await p.cut(20.5, 20.5, circle(8))
    await radial_hole(p, 0, 4.5, 3.3, 2, 10)
    return p


async def ring(cad, doc):
    p = await Part(cad, doc, "Ring").start()
    await p.pad(0, 20, circle(120), circle(88), around(8, SCREW_CIRCLE, 5.5, 22.5), around(2, SCREW_CIRCLE, 5))
    return p


async def disc(cad, doc):
    p = await Part(cad, doc, "Disc").start()
    await p.pad(0, 8, circle(32), around(d.OUT_PINS, d.OUT_CIRCLE, d.OUT_HOLE), points=d.disc_profile())
    await p.chamfer(0.3, (16, 0), (16, 8))
    await p.cut(8, 0.5, circle(1.5, 18.2 * cos(radians(30)), 18.2 * sin(radians(30))))   # assembly mark
    return p


async def carrier(cad, doc):
    p = await Part(cad, doc, "Carrier").start()
    await p.pad(0, 34.5, circle(70))
    await p.pad(34.5, 8, circle(75))
    await p.chamfer(1, (35, 0), (37.5, 42.5))
    await p.groove(6.85, 9.5, 33.5, 36)                                     # circlip DIN 471 70 x 2.5
    await p.cut(9, 9, circle(22))                                           # bearing 608
    await p.cut(10.5, 1.5, circle(16))
    await p.cut(21, 21, around(d.OUT_PINS, d.OUT_CIRCLE, 2 * d.OUT_RADIUS))
    await p.cut(42.5, 21.5, around(d.OUT_PINS, d.OUT_CIRCLE, 3))            # vents, also to press the pins out
    await p.cut(42.5, 3, circle(30))                                        # centring for the driven part
    await p.holes(True, ring_of(6, 30, 30), 5, depth=15, threaded=True, thread_size="M6")
    return p


async def cover(cad, doc):
    p = await Part(cad, doc, "Cover").start()
    await p.pad(0, 34.9, circle(120))
    await p.chamfer(1, (60, 34.9))
    await p.cut(34.9, 34.9, circle(71))
    await p.cut(34.9, 28, circle(85))                                     # room for the circlip
    await p.cut(34.9, 24.9, circle(90))                                     # bearing seat
    await p.cut(5.2, 5.2, around(d.RING_PINS, d.PIN_CIRCLE, 6.06))           # loose: 20 pins are held by the plate
    await p.cut(6.2, 6.2, around(2, SCREW_CIRCLE, 5))
    await p.cut(34.9, 34.9, around(8, SCREW_CIRCLE, 5.5, 22.5))
    await p.cut(34.9, 10.9, around(8, SCREW_CIRCLE, 10, 22.5))              # screw heads
    await p.holes(True, ring_of(8, SCREW_CIRCLE), 3.3, depth=10, threaded=True, thread_size="M4")
    return p


async def retainer(cad, doc):
    p = await Part(cad, doc, "Retainer").start()
    await p.pad(0, 5, circle(120), circle(80))
    await p.chamfer(1, (60, 5))
    await p.holes(True, ring_of(8, SCREW_CIRCLE), 4.5, through_all=True, cut_type="countersink", cut_diameter=9)
    return p


async def sleeve(cad, doc, name, outer, inner, length):
    p = await Part(cad, doc, name).start()
    await p.pad(0, length, circle(outer), circle(inner))
    return p


async def bearing(cad, doc, name, bore, outside, width, inner_land, outer_land):
    """Simplified bought bearing: envelope with the recess between the rings."""
    p = await sleeve(cad, doc, name, outside, bore, width)
    await p.cut(width, 0.6, circle(outer_land), circle(inner_land))
    await p.cut(0.6, 0.6, circle(outer_land), circle(inner_land))
    await p.chamfer(0.3, (bore / 2, 0), (bore / 2, width), (outside / 2, 0), (outside / 2, width))
    return p


async def pin(cad, doc, name, diameter, length):
    p = await Part(cad, doc, name).start()
    await p.pad(0, length, circle(diameter))
    await p.chamfer(0.6, (diameter / 2, 0), (diameter / 2, length))
    return p


async def cap_screw(cad, doc, name, size, core, head, length, free, key):
    """Socket head cap screw, tip at z = 0; the engaged part is drawn with the core diameter."""
    p = await Part(cad, doc, name).start()
    await p.pad(0, length - free, circle(core))
    if free:
        await p.pad(length - free, free, circle(size))
    await p.pad(length, size, circle(head))
    await p.cut(length + size, size / 2, {"kind": "polygon", "sides": 6, "across_flats": key})
    await p.chamfer(0.4, (head / 2, length + size))
    return p


async def countersunk(cad, doc, name):
    """M4 x 12 countersunk screw ISO 10642, tip at z = 0, flush at z = 12."""
    p = await Part(cad, doc, name).start()
    await p.pad(0, 7.1, circle(3.3))
    await p.pad(7.1, 2.65, circle(4))
    await p.pad(9.75, 2.25, circle(8.5))
    await p.chamfer(2.2, (4.25, 9.75))
    await p.cut(12, 1.5, {"kind": "polygon", "sides": 6, "across_flats": 2.5})
    return p


async def circlip(cad, doc):
    p = await sleeve(cad, doc, "Circlip", 80, 67, 2.5)
    await p.cut(2.5, 2.5, {"kind": "rectangle", "width": 12, "height": 14, "position": [37, 0]})
    return p


async def motor(cad, doc):
    p = await Part(cad, doc, "Motor").start()
    await p.pad(0, 51, {"kind": "rectangle", "width": 52, "height": 52, "corner_radius": 19.5})
    await p.pad(51, 5, {"kind": "rectangle", "width": 57, "height": 57, "corner_radius": 5},
                {"kind": "hole_grid", "count_x": 2, "count_y": 2, "pitch_x": 47.14, "pitch_y": 47.14, "hole_diameter": 5.2})
    await p.pad(56, 1.6, circle(38.1))
    await p.pad(57.6, 19.4, circle(8))
    return p


async def build(cad, doc):
    """Build every part once; returns {part name: body name}."""
    made = [await plate(cad, doc), await shaft(cad, doc), await ring(cad, doc), await disc(cad, doc), await carrier(cad, doc),
            await cover(cad, doc), await retainer(cad, doc),
            await sleeve(cad, doc, "SpacerOuter", 90, 84, 5), await sleeve(cad, doc, "SpacerInner", 75, 70, 5),
            await sleeve(cad, doc, "Washer", *d.WASHER),
            await bearing(cad, doc, "Bearing6804", 20, 32, 7, 23.5, 29), await bearing(cad, doc, "Bearing608", 8, 22, 7, 12, 19),
            await bearing(cad, doc, "Bearing6814", 70, 90, 10, 75.5, 84.5),
            await pin(cad, doc, "RingPin", 6, 30), await pin(cad, doc, "OutPin", 8, 40), await pin(cad, doc, "Dowel", 5, 32),
            await cap_screw(cad, doc, "ScrewM5x55", 5, 4.2, 8.5, 55, 44, 4), await cap_screw(cad, doc, "ScrewM5x12", 5, 4.2, 8.5, 12, 5, 4),
            await countersunk(cad, doc, "ScrewM4x12"), await pin(cad, doc, "SetScrewM4x4", 3.3, 4),
            await circlip(cad, doc), await motor(cad, doc)]
    return {part.name: part.body for part in made}
