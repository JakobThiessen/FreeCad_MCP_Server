"""Demo 6: a flange built step by step, one picture after every step, joined to an animation. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402


async def demo(cad):
    doc = (await cad("create_document", name="Demo_Steps"))["name"]
    frames = []

    async def frame(text, view="isometric"):
        cad.step(text)
        name = f"step_{len(frames) + 1}.png"
        await cad.picture(doc, name, view=view)
        frames.append(cad.out / name)

    body = (await cad("partdesign_body", doc_name=doc, name="Flange"))["name"]

    async def pad(name, diameter, height, plane="XY", offset=0):
        sketch = (await cad("create_sketch", doc_name=doc, body_name=body, name=name + "Sketch", plane=plane,
                            offset=offset))["name"]
        await cad("sketch_add_profile", doc_name=doc, sketch_name=sketch, name=name,
                  profile={"kind": "circle", "diameter": diameter})
        return (await cad("partdesign_pad", doc_name=doc, sketch_name=sketch, length=height, name=name))["name"]

    async def top(feature, height):
        return await cad.select(doc, feature, "face", geometry_type="plane", normal=[0, 0, 1],
                                bbox={"min": [-61, -61, height - 0.1], "max": [61, 61, height + 0.1]})

    await pad("Plate", 120, 14)
    await frame("plate, diameter 120 x 14 mm")
    hub = await pad("Hub", 60, 30, offset=14)
    await frame("hub, diameter 60 x 30 mm")
    bore = (await cad("partdesign_hole_pattern", doc_name=doc, face_selection=await top(hub, 44),
                      pattern={"kind": "single"}, diameter=32, through_all=True, name="Bore"))["name"]
    await frame("bore 32 mm through")
    bolts = (await cad("partdesign_hole_pattern", doc_name=doc, face_selection=await top(bore, 14),
                       pattern={"kind": "bolt_circle", "count": 6, "pitch_diameter": 90}, diameter=9, through_all=True,
                       cut_type="counterbore", cut_diameter=15, cut_depth=8, name="Bolts"))["name"]
    await frame("six counterbored holes on a 90 mm circle")
    await cad("partdesign_chamfer", doc_name=doc, base_name=bolts, size=2, name="Chamfer", edge_filter={
        "filters": {"geometry_type": "circle", "radius": {"min": 59.9, "max": 60.1}, "position": [0, 0, 14]},
        "expected_count": 1})
    await frame("chamfer 2 mm on the rim")
    await cad("set_color", doc_name=doc, obj_name=body, r=0.35, g=0.55, b=0.8)
    await frame("finished flange, seen from above", view="top")

    mass = await cad("get_mass_properties", doc_name=doc, obj_names=[body], density_kg_m3=7850)
    print(f"  steel flange: {mass['objects'][0]['mass_kg']:.2f} kg")
    await cad("save_document_safe", doc_name=doc, path=cad.path("flange.FCStd"))
    try:
        from PIL import Image
    except ImportError:
        print("  Pillow is not installed: the single pictures are kept, no animation")
        return
    images = [Image.open(path).convert("RGB").resize((600, 450)) for path in frames]
    images[0].save(cad.path("steps.gif"), save_all=True, append_images=images[1:], duration=[900] * 5 + [2500], loop=0)


if __name__ == "__main__":
    _demo.run(demo, "Demo 6: step by step")
