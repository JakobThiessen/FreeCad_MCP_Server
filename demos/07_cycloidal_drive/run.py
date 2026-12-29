"""Demo 7: a 19:1 cycloidal drive for a NEMA 23 motor, from the parts to the bill of materials. See README.md.

``--gif`` also records the animation (about five minutes more). drawings.py, cam.py and fem.py go on from the saved parts.
"""
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import _demo  # noqa: E402
import animation  # noqa: E402
import assembly  # noqa: E402
import bom  # noqa: E402
import parts  # noqa: E402

GIF = "--gif" in sys.argv
if GIF:
    sys.argv.remove("--gif")
ANGLES = (47.0, 200.0)      # motor angles that are checked for collisions besides the mounting position


async def demo(cad):
    cad.step("22 different parts, each a PartDesign body")
    doc = (await cad("create_document", name="Drive_Parts"))["name"]
    bodies = await parts.build(cad, doc)
    for name, body in bodies.items():
        await cad("set_visibility", doc_name=doc, obj_name=body, visible=False)
        quality = (await cad("part_validate", doc_name=doc, obj_name=body))["quality"]
        if not quality["valid"]:
            raise _demo.DemoError(f"{name} is not a valid solid: {quality}")
    await bom.describe(cad, doc, bodies)
    await cad("save_document_safe", doc_name=doc, path=cad.path("drive_parts.FCStd"))
    (cad.out / "state.json").write_text(json.dumps({"parts": doc, "bodies": bodies}), encoding="utf-8")

    cad.step("STEP files of the parts to be made")
    for name, body in bodies.items():
        if bom.DATA[name][3] == bom.MADE:
            await cad("exchange_export", doc_name=doc, obj_names=[body], path=cad.path(f"{bom.DATA[name][0]}_{name}.step"),
                      options={"format": "step", "step_schema": "AP214"})

    cad.step("assembly, collision check in three positions, check of the mounting ways")
    drive, asm, links = await assembly.build(cad, doc, bodies, cad.path("drive.FCStd"))
    before = assembly.SHAFT_ANGLE
    for angle in (before, *ANGLES):
        await assembly.turn(cad, drive, asm, links, angle, before)
        before = angle
        found, _all = await assembly.overlaps(cad, drive, asm)
        print(f"  motor at {angle:.0f} degrees, {len(links)} components: {'OVERLAP ' + str(found) if found else 'no parts overlap'}")
        if found:
            raise _demo.DemoError("Parts overlap")
    await assembly.turn(cad, drive, asm, links, assembly.SHAFT_ANGLE, before)
    blocked = await assembly.blocked_ways(cad, drive, asm, links)
    print(f"  mounting: {'BLOCKED ' + str(blocked) if blocked else 'every group of parts reaches its place'}")
    if blocked:
        raise _demo.DemoError("A part cannot be mounted")
    await cad("recompute_document", doc_name=drive)

    cad.step("bill of materials, exploded view, pictures")
    await bom.create(cad, drive, asm, cad.path("parts_list.csv"))
    exploded = (await cad("assembly_create_exploded_view", doc_name=drive, assembly_name=asm, mode="manual",
                          offsets=assembly.exploded(links)))["reference"]["object"]
    components = list(links.values())
    await cad.picture(drive, "exploded.png", objects=[exploded], direction=[-0.8, 0.6, -0.45])
    await cad.picture(drive, "drive.png", objects=components, direction=animation.VIEW)
    await cad.picture(drive, "section.png", objects=components, view="front", section={"axis": "y", "offset": 0})
    await cad("save_document_safe", doc_name=drive, path=cad.path("drive.FCStd"), overwrite=True)
    await cad("exchange_export", doc_name=drive, obj_names=[asm], path=cad.path("drive.step"),
              options={"format": "step", "step_schema": "AP214"})
    print((cad.out / "parts_list.csv").read_text(encoding="utf-8").strip())

    if GIF:
        cad.step("animation")
        frames = cad.out / "frames"
        frames.mkdir(exist_ok=True)
        specks = await animation.markers(cad, drive, [-60, -60, -56], [60, 60, 140])
        built = await animation.build_up(cad, drive, asm, links, "frames", specks)
        specks = await animation.markers(cad, drive, [-47, -47, 14], [47, 47, 56])
        await animation.running(cad, drive, asm, links, "frames", specks, 0, 720, 48)
        turning = [(frames / f"r{angle:05d}.png", angle) for angle in range(0, 720, 15)]
        if not animation.save_gif(cad.out / "preview.gif", [(cad.out / name, caption) for name, caption in built], turning):
            print("  Pillow is not installed: the single pictures are kept, no animation")


if __name__ == "__main__":
    _demo.run(demo, "Demo 7: cycloidal drive")
