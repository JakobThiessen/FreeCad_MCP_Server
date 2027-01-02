"""Demo 20: six roof shapes and three stairs, each in one call. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

ROOFS = (("gable", {"pitch": 45, "collar_height": 2400}), ("shed", {"pitch": 15}), ("hip", {"pitch": 40}),
         ("half_hip", {"pitch": 45, "gable_thickness": 300}), ("mansard", {"pitch": 65}), ("flat", {"pitch": 2}))
STAIRS = (("straight", "landing", "massive"), ("quarter_left", "winder", "timber"), ("half_left", "landing", "timber"))


async def demo(cad):
    async def paint(prefix, colour):
        data = await cad("list_objects", doc_name=doc)
        for item in data["objects"] if isinstance(data, dict) else data:
            if item["name"].startswith(prefix):
                await cad("set_color", doc_name=doc, obj_name=item["name"], r=colour[0], g=colour[1], b=colour[2])

    doc = (await cad("create_document", name="Demo_Roof_Shapes"))["name"]
    cad.step("roof frames: gable with collar beams, shed, hip, half hip, mansard and flat")
    for number, (shape, extra) in enumerate(ROOFS):
        roof = await cad("roof_frame_create", doc_name=doc, span=7000, length=8000, shape=shape,
                         position=[(number % 3) * 11000, (number // 3) * 12000, 0], **extra)
        print(f"  {shape:<9} {roof['members']} timbers, {roof['volume_m3']} m3")
    await paint("Timber", (0.85, 0.62, 0.34))
    await cad.picture(doc, "1_roofs.png", direction=[-0.5, 0.8, -0.65])

    doc = (await cad("create_document", name="Demo_Stair_Shapes"))["name"]
    cad.step("stairs: straight massive, quarter turn with winders, half turn with landing")
    for number, (shape, turn, construction) in enumerate(STAIRS):
        stair = await cad("stair_create", doc_name=doc, floor_height=2800, shape=shape, turn=turn,
                          construction=construction, position=[0, number * 3200, 0])
        print(f"  {shape:<13} {stair['steps']} risers of {stair['riser']} mm, opening {stair['stairwell_opening']}")
    await paint("Step", (0.78, 0.55, 0.32))
    await cad.picture(doc, "2_stairs.png", direction=[-0.35, 0.75, -0.75])
    await cad("save_document_safe", doc_name=doc, path=cad.path("stairs.FCStd"))


if __name__ == "__main__":
    _demo.run(demo, "Demo 20: roof shapes and stairs", toolsets="all,carpentry")
