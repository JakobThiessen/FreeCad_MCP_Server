"""Demo 19: a laser cut box with finger joints, plate checks, the cutting files and a kerf test strip. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

LENGTH, WIDTH, HEIGHT = 180, 110, 70
WOOD = {"bottom": (0.72, 0.52, 0.30), "top": (0.90, 0.74, 0.50), "front": (0.86, 0.66, 0.40), "back": (0.86, 0.66, 0.40),
        "left": (0.78, 0.58, 0.34), "right": (0.78, 0.58, 0.34)}
# where each plate goes in the exploded picture
APART = {"bottom": (0, 0, -35), "top": (0, 0, 75), "front": (0, -45, 0), "back": (0, 45, 0), "left": (-45, 0, 0), "right": (45, 0, 0)}


async def demo(cad):
    async def paint(name, colour):
        await cad("set_color", doc_name=doc, obj_name=name, r=colour[0], g=colour[1], b=colour[2])

    doc = (await cad("create_document", name="Demo_Laser"))["name"]
    cad.step("material: 3 mm plywood, 0.15 mm kerf, sheets of 600 x 300 mm")
    await cad("laser_profile", doc_name=doc, material="plywood_3", kerf=0.15, sheet=[600, 300])

    cad.step(f"box {LENGTH} x {WIDTH} x {HEIGHT} mm with finger joints")
    box = await cad("laser_box_create", doc_name=doc, length=LENGTH, width=WIDTH, height=HEIGHT, finger=12, name="Box")
    plates = box["plates"]
    print(f"  {len(plates)} plates, inside {box['inner']} mm")
    for label, name in plates.items():
        await paint(name, WOOD[label])

    cad.step("check every plate: flat, material thickness, webs, fits on the sheet")
    for label, name in plates.items():
        report = await cad("laser_check", doc_name=doc, obj_name=name)
        if not report["ok"]:
            raise _demo.DemoError(f"{label}: {report['problems']}")
    print(f"  {len(plates)} plates can be cut")
    await cad.picture(doc, "1_box.png", direction=[-0.55, 0.9, -0.55])

    cad.step("cutting files: outlines corrected by half the kerf, laid out on sheets")
    for suffix in ("dxf", "svg"):
        out = await cad("laser_export", doc_name=doc, path=cad.path(f"box.{suffix}"), obj_names=list(plates.values()), gap=3)
        print(f"  box.{suffix}: {out['parts']} parts on {out['sheets']} sheet(s)")

    cad.step("exploded view")
    for label, name in plates.items():
        dx, dy, dz = APART[label]
        await cad("move_object", doc_name=doc, obj_name=name, dx=dx, dy=dy, dz=dz)
    await cad.picture(doc, "2_exploded.png", direction=[-0.55, 0.9, -0.55])
    for label, name in plates.items():
        dx, dy, dz = APART[label]
        await cad("move_object", doc_name=doc, obj_name=name, dx=-dx, dy=-dy, dz=-dz)

    cad.step("test strip to find the kerf of the own machine")
    coupon = await cad("laser_test_coupon", doc_name=doc, position=[LENGTH + 40, 0, 0])
    await cad("laser_export", doc_name=doc, path=cad.path("kerf_test.dxf"), obj_names=list(coupon["plates"].values()))
    await cad("save_document_safe", doc_name=doc, path=cad.path("laser_box.FCStd"))


if __name__ == "__main__":
    _demo.run(demo, "Demo 19: laser cut box", toolsets="all,laser")
