"""Demo 17: helical springs (calculated and built) and O-ring grooves on a piston and in a cover. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

SIZE = dict(wire_diameter=3, mean_diameter=24, active_coils=8)
WIRE, STEEL, RUBBER, ALU = (0.22, 0.40, 0.66), (0.75, 0.77, 0.80), (0.10, 0.10, 0.11), (0.82, 0.66, 0.30)


async def demo(cad):
    async def paint(name, colour):
        await cad("set_color", doc_name=doc, obj_name=name, r=colour[0], g=colour[1], b=colour[2])

    cad.step("calculate a compression spring with two load points")
    result = await cad("spring_design", free_length=70, force1=40, force2=120, **SIZE)
    points = ", ".join(f"{p['force_N']:g} N at {p['length']:.1f} mm" for p in result["load_points"])
    print(f"  rate {result['rate_N_mm']:.2f} N/mm: {points}")

    doc = (await cad("create_document", name="Demo_Springs"))["name"]
    cad.step("compression spring free and installed, extension spring, torsion spring")
    names = []
    for index, extra in enumerate((dict(free_length=70, name="Free"), dict(free_length=70, name="Installed"),
                                   dict(kind="extension", name="Extension"), dict(kind="torsion", leg_length=30, name="Torsion"))):
        made = await cad("spring_create", doc_name=doc, position=[index * 55, 0, 0], **SIZE, **extra)
        names.append(made["name"])
        await paint(made["name"], WIRE)
    await cad("part_regenerate", doc_name=doc, obj_name=names[1], changes={"length": 45})
    await paint(names[1], WIRE)
    await cad.picture(doc, "1_springs.png", direction=[-0.15, 1.0, -0.3])
    async def pose(number):
        share = (number if number <= 12 else 24 - number) / 12
        await cad("part_regenerate", doc_name=doc, obj_name=names[1], changes={"length": 70 - 25 * share})
        await paint(names[1], WIRE)

    await cad.gif("motion.gif", doc, 24, pose, ms=70, direction=[-0.15, 1.0, -0.3])
    await cad("part_regenerate", doc_name=doc, obj_name=names[1], changes={"length": 45})
    await paint(names[1], WIRE)
    await cad("save_document_safe", doc_name=doc, path=cad.path("springs.FCStd"))

    cad.step("O-ring grooves: calculated dimensions, then cut into a piston and into a cover face")
    for arrangement, diameter in (("shaft", 40), ("face", 60)):
        groove = await cad("seal_design", cord_diameter=3, arrangement=arrangement, diameter=diameter)
        print(f"  {arrangement}: groove {groove['groove_depth']:.2f} deep, {groove['groove_width']:.2f} wide, ring {groove['ring']}")
    doc = (await cad("create_document", name="Demo_Seals"))["name"]
    piston = (await cad("part_cylinder", doc_name=doc, radius=20, height=40, name="Piston"))["name"]
    first = await cad("seal_groove_create", doc_name=doc, base_name=piston, cord_diameter=3, arrangement="shaft",
                      diameter=40, position=[0, 0, 12])
    second = await cad("seal_groove_create", doc_name=doc, base_name=first["name"], cord_diameter=3, arrangement="shaft",
                       diameter=40, position=[0, 0, 28])
    cover = (await cad("part_cylinder", doc_name=doc, radius=45, height=12, x=110, name="Cover"))["name"]
    face = await cad("seal_groove_create", doc_name=doc, base_name=cover, cord_diameter=3, arrangement="face",
                     diameter=60, position=[110, 0, 12])
    await paint(second["name"], STEEL)
    await paint(face["name"], ALU)
    for made in (first, second, face):
        await paint(made["o_ring"], RUBBER)
    await cad.picture(doc, "2_seals.png", direction=[-0.3, 0.8, -0.65])
    await cad.picture(doc, "3_section.png", direction=[0, 1, -0.2], section={"axis": "y", "offset": 0, "keep": "above"})
    await cad("save_document_safe", doc_name=doc, path=cad.path("seals.FCStd"))


if __name__ == "__main__":
    _demo.run(demo, "Demo 17: springs and seals", toolsets="all,springs")
