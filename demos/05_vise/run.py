"""Demo 5: a small vise as an assembly with joints, collision check, exploded view and bill of materials. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

SPINDLE_HEIGHT = 34


async def cylinder(cad, doc, name, radius, length, x, y, z, **rotation):
    made = (await cad("part_cylinder", doc_name=doc, name=name, radius=radius, height=length))["name"]
    await cad("set_placement", doc_name=doc, obj_name=made, x=x, y=y, z=z, **rotation)
    return made


async def jaw(cad, doc, name, x):
    """A jaw block with the bore for the spindle."""
    block = (await cad("part_box", doc_name=doc, name=f"{name}Block", length=20, width=60, height=35, x=x, z=15))["name"]
    bore = await cylinder(cad, doc, f"{name}Bore", 4.5, 20, x, 30, SPINDLE_HEIGHT, ry=90)
    return (await cad("boolean_cut", doc_name=doc, name=name, base_name=block, tool_name=bore))["name"]


async def demo(cad):
    parts_doc = (await cad("create_document", name="Demo_ViseParts"))["name"]

    cad.step("four parts: base with fixed jaw, moving jaw, spindle, handle")
    plate = (await cad("part_box", doc_name=parts_doc, name="Plate", length=140, width=60, height=15))["name"]
    fixed = await jaw(cad, parts_doc, "FixedJaw", 0)
    rod = await cylinder(cad, parts_doc, "SpindleRod", 4.5, 110, -30, 30, SPINDLE_HEIGHT, ry=90)
    cross_hole = await cylinder(cad, parts_doc, "CrossHole", 2.5, 20, -26, 20, SPINDLE_HEIGHT, rx=-90)  # for the handle
    parts = {"Base": (await cad("boolean_fuse", doc_name=parts_doc, name="Base", obj_names=[plate, fixed]))["name"],
             "MovingJaw": await jaw(cad, parts_doc, "MovingJaw", 60),
             "Spindle": (await cad("boolean_cut", doc_name=parts_doc, name="Spindle", base_name=rod, tool_name=cross_hole))["name"],
             "Handle": await cylinder(cad, parts_doc, "Handle", 2.5, 50, -26, 5, SPINDLE_HEIGHT, rx=-90)}
    await cad("save_document_safe", doc_name=parts_doc, path=cad.path("vise_parts.FCStd"))

    cad.step("assembly: base fixed to the ground, jaw slides, spindle and handle move with the jaw")
    doc = (await cad("create_document", name="Demo_Vise"))["name"]
    await cad("save_document_safe", doc_name=doc, path=cad.path("vise.FCStd"))
    assembly = (await cad("assembly_create", doc_name=doc, name="Vise"))["name"]
    colors = {"Base": (0.55, 0.55, 0.6), "MovingJaw": (0.2, 0.45, 0.8), "Spindle": (0.8, 0.8, 0.82), "Handle": (0.95, 0.65, 0.15)}
    links = {}
    for name, source in parts.items():
        links[name] = (await cad("assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=parts_doc,
                                 source_object=source, name=name))["name"]
        await cad("set_color", doc_name=doc, obj_name=links[name], **dict(zip("rgb", colors[name])))
    await cad("assembly_set_grounded", doc_name=doc, assembly_name=assembly, component_name=links["Base"])
    # the whole-component connectors point along Z; turning both by 90 degrees about Y makes the slider run along X
    await cad("assembly_create_joint", doc_name=doc, assembly_name=assembly, joint_type="slider", component1=links["Base"],
              component2=links["MovingJaw"], offset1_rotation=[0, 90, 0], offset2_rotation=[0, 90, 0], name="JawSlider")
    for first, second in (("MovingJaw", "Spindle"), ("Spindle", "Handle")):
        await cad("assembly_create_joint", doc_name=doc, assembly_name=assembly, joint_type="fixed",
                  component1=links[first], component2=links[second], name=f"{second}Fixed")

    async def opening(distance, picture):
        await cad("assembly_set_component_pose", doc_name=doc, assembly_name=assembly, component_name=links["MovingJaw"],
                  position=[distance - 40, 0, 0], rotation=[0, 0, 0], solve=True)
        await cad("recompute_document", doc_name=doc)
        found = await cad("assembly_check_collisions", doc_name=doc, assembly_name=assembly)
        await cad.picture(doc, picture)
        hits = [f"{pair['first']}/{pair['second']}" for pair in found["interferences"]]
        print(f"  jaws {distance} mm apart: {'overlapping parts: ' + ', '.join(hits) if hits else 'no parts overlap'}")

    cad.step("open and close the vise, check for collisions")
    await opening(40, "1_open.png")
    await opening(15, "2_closed.png")

    cad.step("run the jaw from open to closed, check every step and save the motion as an animation")
    await cad("assembly_set_component_pose", doc_name=doc, assembly_name=assembly, component_name=links["MovingJaw"],
              position=[0, 0, 0], rotation=[0, 0, 0], solve=True)
    moved = await cad("assembly_check_collisions", doc_name=doc, assembly_name=assembly, motion={
        "drives": [{"component": links[name], "translate": [-25, 0, 0]} for name in ("MovingJaw", "Spindle", "Handle")],
        "steps": 16, "gif_path": cad.path("motion.gif")})
    print(f"  {moved['motion']['steps_checked']} positions checked, collision free: {moved['motion']['collision_free']}")

    cad.step("bill of materials and exploded view")
    bom = (await cad("assembly_create_bom", doc_name=doc, name="PartsList", assembly_name=assembly,
                     columns=["Index", "Name", "Quantity"]))
    name = bom["name"]
    await cad("assembly_export_bom", doc_name=doc, bom_name=name, path=cad.path("parts_list.csv"), format="csv",
              delimiter="semicolon", refresh=True)
    await cad("assembly_create_exploded_view", doc_name=doc, assembly_name=assembly, mode="manual", offsets={
        links["MovingJaw"]: [0, 0, 45], links["Spindle"]: [-60, 0, 25], links["Handle"]: [-95, 0, 25]})
    for link in links.values():  # show only the exploded snapshot, then bring the parts back
        await cad("set_visibility", doc_name=doc, obj_name=link, visible=False)
    await cad.picture(doc, "3_exploded.png")
    for link in links.values():
        await cad("set_visibility", doc_name=doc, obj_name=link, visible=True)
    await cad("save_document_safe", doc_name=doc, path=cad.path("vise.FCStd"), overwrite=True)
    print((cad.out / "parts_list.csv").read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    _demo.run(demo, "Demo 5: vise assembly")
