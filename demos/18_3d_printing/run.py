"""Demo 18: design for 3D printing: check, turn, add printing features, split a long part, print test pieces. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

PART, PIN, TEST = (0.95, 0.52, 0.12), (0.25, 0.27, 0.30), (0.20, 0.55, 0.70)


async def demo(cad):
    async def paint(name, colour=PART):
        await cad("set_color", doc_name=doc, obj_name=name, r=colour[0], g=colour[1], b=colour[2])

    async def box_of(name):
        data = await cad("list_objects", doc_name=doc)
        items = data["objects"] if isinstance(data, dict) else data
        return next(item["bounding_box"] for item in items if item["name"] == name)

    doc = (await cad("create_document", name="Demo_Print"))["name"]
    await cad("print_profile", doc_name=doc, profile="fdm_petg", build=[220, 220, 250])
    cad.step("a mounting foot as first drawn: a stem with a wide flange on top, two screw holes")
    stem = (await cad("part_box", doc_name=doc, length=22, width=30, height=30, x=-11, name="Stem"))["name"]
    flange = (await cad("part_box", doc_name=doc, length=64, width=30, height=6, x=-32, z=30, name="Flange"))["name"]
    foot = (await cad("boolean_fuse", doc_name=doc, obj_names=[stem, flange], name="Foot"))["name"]
    for index, x in enumerate((-22, 22), 1):
        drill = (await cad("part_cylinder", doc_name=doc, radius=2.25, height=10, x=x, y=15, z=28, name=f"Drill{index}"))["name"]
        foot = (await cad("boolean_cut", doc_name=doc, base_name=foot, tool_name=drill, name="Foot"))["name"]
    await paint(foot)
    await cad.picture(doc, "1_as_drawn.png", direction=[-0.5, 0.9, -0.45])

    report = await cad("print_check", doc_name=doc, obj_name=foot)
    print(f"  {report['support_area']:.0f} mm2 need support")
    for problem in report["problems"]:
        print(f"  ! {problem}")

    cad.step("turn it into the best position")
    turned = await cad("print_orient", doc_name=doc, obj_name=foot, apply=True)
    print(f"  best: up = {turned['choices'][0]['up']}, {turned['choices'][0]['support_area']:.0f} mm2 support")

    cad.step("printing features: slide fit for the screw holes, heat set insert in the stem, chamfer against elephant's foot")
    fitted = await cad("print_fit", doc_name=doc, obj_name=foot, fit="loose")
    name = fitted["name"]
    for change in fitted["changed"]:
        print(f"  {change['type']} {change['diameter_before']} -> {change['diameter_after']} mm")
    size = await box_of(name)
    top = [(size["x_min"] + size["x_max"]) / 2, (size["y_min"] + size["y_max"]) / 2, size["z_max"]]
    for arguments in (dict(kind="heat_insert", size="M4", position=top), dict(kind="bed_chamfer")):
        name = (await cad("print_feature", doc_name=doc, obj_name=name, **arguments))["name"]
        report = await cad("print_check", doc_name=doc, obj_name=name)
        print(f"  after {arguments['kind']}: {'ready to print' if report['ok'] else report['problems']}")
    await paint(name)
    await cad.picture(doc, "2_ready.png", direction=[-0.5, 0.9, -0.6])
    await cad.picture(doc, "3_section.png", direction=[0, 1, -0.15], section={"axis": "y", "offset": top[1], "keep": "above"})
    await cad("export_stl", doc_name=doc, path=cad.path("foot.stl"), obj_names=[name])
    await cad("save_document_safe", doc_name=doc, path=cad.path("foot.FCStd"))

    doc = (await cad("create_document", name="Demo_Print_Split"))["name"]
    await cad("print_profile", doc_name=doc, profile="fdm_petg", build=[220, 220, 250])
    cad.step("a rail of 380 mm does not fit a 220 mm bed: split it with dowels")
    rail = (await cad("part_box", doc_name=doc, length=380, width=32, height=18, name="Rail"))["name"]
    report = await cad("print_check", doc_name=doc, obj_name=rail)
    print(f"  ! {report['problems'][0]}")
    halves = await cad("print_split", doc_name=doc, obj_name=rail, axis="x", dowels=2, dowel_diameter=6)
    print(f"  {len(halves['parts'])} parts, {len(halves['dowels'])} dowels, {halves['depth']} mm deep on each side")
    for part in halves["parts"]:
        await paint(part)
    for pin in halves["dowels"]:
        await paint(pin, PIN)
        await cad("move_object", doc_name=doc, obj_name=pin, dx=30)
    await cad("move_object", doc_name=doc, obj_name=halves["parts"][1], dx=60)
    cad.step("or without dowels: halves that slide together on a dovetail")
    rail = (await cad("part_box", doc_name=doc, length=380, width=60, height=20, y=90, name="Keyed"))["name"]
    keyed = await cad("print_split", doc_name=doc, obj_name=rail, axis="x", connector="dovetail")
    for part in keyed["parts"]:
        await paint(part)
    await cad("move_object", doc_name=doc, obj_name=keyed["parts"][1], dx=20, dz=35)
    await cad.picture(doc, "4_split.png", direction=[-0.55, 0.75, -0.6])

    doc = (await cad("create_document", name="Demo_Print_Calibration"))["name"]
    cad.step("test pieces that give the values for the printer profile")
    for kind, position in (("clearance", [20, 0, 0]), ("holes", [0, 40, 0]), ("overhang", [135, 10, 0])):
        made = await cad("print_calibration", doc_name=doc, kind=kind, position=position)
        for part in made["parts"]:
            await paint(part, TEST)
    await cad.picture(doc, "5_calibration.png", direction=[-0.45, 0.8, -0.7])


if __name__ == "__main__":
    _demo.run(demo, "Demo 18: design for 3D printing", toolsets="all,printing")
