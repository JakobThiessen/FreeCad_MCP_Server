"""Demo 10: a planetary gear stage with carrier, and a tray of other drive wheels. See README.md."""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

MODULE, SUN, PLANET, WIDTH = 2, 18, 18, 16


async def demo(cad):
    async def paint(name, r, g, b):
        await cad("set_color", doc_name=doc, obj_name=name, r=r, g=g, b=b)

    doc = (await cad("create_document", name="Demo_Planetary"))["name"]
    cad.step(f"planetary set: sun {SUN}, three planets {PLANET}, ring {SUN + 2 * PLANET}, module {MODULE}")
    stage = await cad("gear_create_planetary", doc_name=doc, module=MODULE, sun_teeth=SUN, planet_teeth=PLANET, planets=3,
                      width=WIDTH, sun_bore=12, planet_bore=12, rim_thickness=7)
    ratio = stage["ratios"]["ring_fixed_sun_to_carrier"]
    print(f"  ratio sun to carrier with the ring held: {ratio:g} : 1")
    await paint(stage["sun"], 0.90, 0.42, 0.12)
    for planet in stage["planets"]:
        await paint(planet, 0.93, 0.72, 0.22)
    await paint(stage["ring"], 0.35, 0.50, 0.68)

    cad.step("check: sun against every planet, every planet against the ring")
    for planet in stage["planets"]:
        for other in (stage["sun"], stage["ring"]):
            report = await cad("gear_check", doc_name=doc, gear1_name=planet, gear2_name=other)
            if not report["fits"]:
                raise _demo.DemoError(f"{planet} does not fit {other}: {report}")
    print("  six tooth meshes, none collides")

    cad.step("planet carrier with three pins and the two shafts")
    radius = stage["centre_distance"]
    parts = [(await cad("part_cylinder", doc_name=doc, radius=radius + 9, height=5, z=-7, name="CarrierPlate"))["name"]]
    for index in range(3):
        angle = 2 * math.pi * index / 3
        parts.append((await cad("part_cylinder", doc_name=doc, radius=5.9, height=WIDTH + 4, z=-2,
                                x=radius * math.cos(angle), y=radius * math.sin(angle), name=f"Pin{index + 1}"))["name"])
    parts.append((await cad("part_cylinder", doc_name=doc, radius=10, height=20, z=-27, name="OutputShaft"))["name"])
    carrier = (await cad("boolean_fuse", doc_name=doc, obj_names=parts, name="Carrier"))["name"]
    await paint(carrier, 0.62, 0.65, 0.70)
    shaft = (await cad("part_cylinder", doc_name=doc, radius=5.95, height=WIDTH + 28, z=0, name="InputShaft"))["name"]
    await paint(shaft, 0.75, 0.77, 0.80)
    await cad.picture(doc, "1_planetary.png", direction=[-0.5, 0.7, -0.75])
    await cad.picture(doc, "2_top.png", view="top")
    cad.step("animation: ring held, the sun turns four times as fast as the carrier")
    sun = [await cad.spinner(doc, name, "z", [0, 0, 0]) for name in (stage["sun"], shaft)]
    planets = [await cad.spinner(doc, name, "z", [0, 0, 0]) for name in stage["planets"]]
    carry = await cad.spinner(doc, carrier, "z", [0, 0, 0])

    async def pose(number):
        angle = 1.5 * number  # of the carrier: 120 degrees bring the three planets onto each other again
        for turn in sun:
            await turn(ratio * angle)
        for turn in planets:
            await turn(-2 * angle, orbit=angle)
        await carry(angle)

    await cad.gif("motion.gif", doc, 80, pose, ms=50, view="top")
    await cad("gear_data_table", doc_name=doc, obj_name=stage["sun"])
    await cad("export_step", doc_name=doc, path=cad.path("planetary.step"),
              obj_names=[stage["sun"], *stage["planets"], stage["ring"], carrier, shaft])
    await cad("save_document_safe", doc_name=doc, path=cad.path("planetary.FCStd"))

    doc = (await cad("create_document", name="Demo_Drive_Wheels"))["name"]
    cad.step("other drive elements: sprocket, timing belt pulleys, spline shaft and hub, herringbone gear, rack and pinion")
    wheels = (
        ("gear_create_wheel", dict(kind="sprocket", chain="08B", teeth=19, bore_diameter=20, keyway=True), [0, 0, 0],
         (0.55, 0.57, 0.62)),
        ("gear_create_wheel", dict(kind="pulley", profile="gt2", teeth=48, width=9, bore_diameter=8), [70, 0, 0],
         (0.90, 0.42, 0.12)),
        ("gear_create_wheel", dict(kind="pulley", profile="htd5m", teeth=24, width=15, bore_diameter=12, keyway=True),
         [125, 0, 0], (0.20, 0.42, 0.68)),
        ("gear_create_wheel", dict(kind="spline_shaft", module=1.5, teeth=16, width=50), [0, 85, 0], (0.75, 0.77, 0.80)),
        ("gear_create_wheel", dict(kind="spline_hub", module=1.5, teeth=16, width=22, outer_diameter=45), [50, 85, 0],
         (0.40, 0.65, 0.40)),
        ("gear_create", dict(module=2, teeth=28, width=24, helix_angle=25, double_helical=True, bore_diameter=14, keyway=True),
         [120, 85, 0], (0.93, 0.72, 0.22)),
        ("gear_create", dict(module=2, teeth=18, width=14, bore_diameter=10, keyway=True), [20, -65, 0], (0.80, 0.25, 0.18)),
        ("gear_create", dict(kind="rack", module=2, teeth=22, width=14), [0, -95, 0], (0.45, 0.47, 0.52)),
    )
    for tool, arguments, position, colour in wheels:
        made = await cad(tool, doc_name=doc, position=position, **arguments)
        await paint(made["name"], *colour)
    await cad.picture(doc, "3_drive_wheels.png", direction=[-0.35, 0.6, -0.72])
    await cad("save_document_safe", doc_name=doc, path=cad.path("drive_wheels.FCStd"))


if __name__ == "__main__":
    _demo.run(demo, "Demo 10: planetary gear and drive wheels", toolsets="all,gear")
