"""Gate for part_shapestring: lines, angle, alignment, editable lettering on faces.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_text.py [--port 9972]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9972


def close(value, expected, tolerance, label):
    assert abs(value - expected) <= tolerance, (label, value, expected)


def box_of(answer):
    low, high = answer["bounding_box_mm"]["min"], answer["bounding_box_mm"]["max"]
    return low, high, [high[axis] - low[axis] for axis in range(3)]


async def checks(mcp, directory):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Lettering"))["name"]

    async def text(value, height=8, **arguments):
        return await call("part_shapestring", doc_name=doc, text=value, height=height, **arguments)

    async def mass(name):
        data = await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name])
        return data["objects"][0]["volume_mm3"], data["objects"][0]["center_of_mass_mm"]

    async def volume(name):
        return (await mass(name))[0]

    async def names():
        found = await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=100)
        return sorted(item["name"] for item in found["objects"])

    async def face(name, normal):
        data = await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind="face",
                              filters={"geometry_type": "plane", "normal": normal})
        return max(data["items"], key=lambda item: item["area"])["selection"]

    async def plate(name, y, length=80, width=40, height=10):
        return (await call("part_box", doc_name=doc, name=name, length=length, width=width, height=height, x=0, y=y, z=0))["name"]

    async def refused(**arguments):
        before = await names()
        arguments.setdefault("height", 8)
        result = await mcp.call("part_shapestring", doc_name=doc, **arguments)
        assert result.is_error, arguments
        assert await names() == before, ("a refused call must leave nothing", arguments)

    # --- flat: default unchanged, alignment, angle ---------------------------------------------------------------
    plain = await text("Hg", x=10, y=20, z=0)
    low, high, size = box_of(plain)
    assert plain["type"] == "Part::Part2DObjectPython" and "text_objects" not in plain, plain
    close(low[0], 10, 0.05, "default: left side at x")
    assert low[1] < 20 - 1 and high[1] > 20 + 7.5, ("default: baseline at y, descender below", low, high)
    centred = await text("Hg", x=10, y=20, align_x="center", align_y="middle")
    low, high, centred_size = box_of(centred)
    close((low[0] + high[0]) / 2, 10, 1e-3, "center")
    close((low[1] + high[1]) / 2, 20, 1e-3, "middle")
    close(centred["area"], plain["area"], 1e-6, "alignment keeps the glyphs")
    low, high, _ = box_of(await text("Hg", x=10, y=20, align_x="right", align_y="top"))
    close(high[0], 10, 1e-3, "right")
    close(high[1], 20, 1e-3, "top")
    low, high, turned = box_of(await text("Hg", x=10, y=20, angle=90, align_x="center", align_y="middle"))
    close(turned[0], centred_size[1], 1e-3, "turned width")
    close(turned[1], centred_size[0], 1e-3, "turned height")
    close((low[0] + high[0]) / 2, 10, 1e-3, "turned about the anchor")

    # --- flat: several lines -------------------------------------------------------------------------------------
    one = await text("MM")
    block = await text("MM\n\nMMMM", align_x="center", align_y="bottom", x=0, y=100, line_spacing=12, name="Sign")
    low, high, size = box_of(block)
    assert block["type"] == "Part::Compound" and len(block["text_objects"]) == 2 and block["label"] == "Sign", block
    close(low[1], 100, 1e-3, "block bottom")
    close(size[1], 24 + 8, 0.05, "a blank line keeps its space")
    close(block["area"], 3 * one["area"], 1e-3, "three times MM")
    close((low[0] + high[0]) / 2, 0, 1e-3, "lines centred")
    close(block["text_box_mm"][1], size[1], 1e-6, "text_box_mm")
    solid = await call("part_extrude", doc_name=doc, obj_name=block["name"], vector_x=0, vector_y=0, vector_z=2)
    close(await volume(solid["name"]), 2 * block["area"], 1e-3, "extruded lines")
    await refused(text="A\nB", line_spacing=4)
    await refused(text="\n".join("A" * 21))
    await refused(text="A\rB")
    await refused(text="A", editable=True)
    await refused(text="A", align_x="middle")
    await refused(text="A", line_spacing=0)

    # --- fixed copy on a face ------------------------------------------------------------------------------------
    flat = await text("AB")
    base = await plate("Raised", 200)
    base_volume, base_center = await mass(base)

    async def added(result):
        after, center = await mass(result["name"])
        change = after - base_volume
        return change, [(after * center[axis] - base_volume * base_center[axis]) / change for axis in range(3)]

    raised = await text("AB", face_selection=await face(base, [0, 0, 1]), depth=1.0)
    change, centre = await added(raised)
    close(change, flat["area"], 1e-3, "raised volume")
    close(centre[0], 40, 1.0, "default: centred on the face")
    close(centre[1], 220, 1.0, "default: centred on the face")

    for anchor, side in (({"align_x": "left"}, 1), ({"align_x": "right"}, -1)):
        base = await plate(f"Side{side + 1}", 200)
        base_volume, base_center = await mass(base)
        result = await text("AB", face_selection=await face(base, [0, 0, 1]), depth=1.0, **anchor)
        _, centre = await added(result)
        assert side * (centre[0] - 40) > 3, (anchor, centre)

    base = await plate("Engraved", 300, width=60)
    base_volume, base_center = await mass(base)
    lines = await text("AB\nAB", face_selection=await face(base, [0, 0, 1]), depth=-0.5, angle=90, offset=[5, 0])
    change, centre = await added(lines)
    close(change, -2 * flat["area"] * 0.5, 1e-3, "two engraved lines")
    close(centre[0], 45, 1.0, "turned block around the offset point")
    close(centre[1], 330, 1.0, "turned block around the offset point")
    again = await call("part_regenerate", doc_name=doc, obj_name=lines["name"],
                       changes={"text": "AB\nAB\nAB", "angle": 0, "line_spacing": 14})
    close(again["volume_change"], -3 * flat["area"] * 0.5, 1e-3, "regenerated with three lines")

    roll = (await call("part_cylinder", doc_name=doc, radius=25, height=60, name="Roll"))["name"]
    await call("set_placement", doc_name=doc, obj_name=roll, x=0, y=-100, z=0)
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=roll, kind="face")
    side_face = max(listed["items"], key=lambda item: item["area"])["selection"]
    wrapped = await text("AB\nCD", height=6, face_selection=side_face, depth=1.0, angle=20)
    assert wrapped["volume_change"] > 20 and wrapped["num_solids"] == 1, wrapped

    # --- editable ------------------------------------------------------------------------------------------------
    base = await plate("Live", 400)
    base_volume = await volume(base)
    live = await text("AB", face_selection=await face(base, [0, 0, 1]), depth=-1.0, editable=True, name="Label",
                      offset=[10, 5], angle=30)
    assert live["editable"] and live["type"] == "Part::Cut" and len(live["text_objects"]) == 1, live
    close(live["volume_change"], -flat["area"], 1e-3, "editable engraving")
    close(await volume(live["name"]), base_volume - flat["area"], 1e-3, "editable volume")
    line = live["text_objects"][0]

    async def engraved(result, part):
        await call("recompute_document", doc_name=doc)
        return await volume(part) - await volume(result["name"])

    longer = await text("ABAB")
    await call("set_properties", doc_name=doc, obj_name=line, values={"String": "ABAB"})
    close(await engraved(live, base), longer["area"], 1e-3, "new String updates the part")
    await call("undo", doc_name=doc)
    close(await engraved(live, base), flat["area"], 1e-3, "undo")
    before = (await mass(live["name"]))[1]
    await call("set_properties", doc_name=doc, obj_name=base, values={"Height": {"value": 25, "unit": "mm"}})
    close(await engraved(live, base), flat["area"], 1e-3, "text follows a higher part")
    after = (await mass(live["name"]))[1]
    assert after[2] > before[2] + 7, (before, after)

    base = await plate("Stack", 500, width=60)
    stack = await text("AB\nAB", face_selection=await face(base, [0, 0, 1]), depth=2.0, editable=True)
    assert stack["type"] == "Part::Fuse" and len(stack["text_objects"]) == 2, stack
    close(stack["volume_change"], 2 * flat["area"] * 2, 1e-3, "editable raised lines")
    await call("set_properties", doc_name=doc, obj_name=stack["text_objects"][1], values={"String": "ABAB"})
    close(await engraved(stack, base), -(flat["area"] + longer["area"]) * 2, 1e-3, "one line changed")

    body = (await call("partdesign_body", doc_name=doc, name="Holder"))["name"]
    await call("partdesign_primitive", doc_name=doc, body_name=body, kind="box", length=60, width=30, height=8)
    body_volume = await volume(body)
    on_body = await text("AB", face_selection=await face(body, [0, 0, 1]), depth=-0.5, editable=True)
    close(body_volume - await volume(on_body["name"]), flat["area"] * 0.5, 1e-3, "editable on a Body")

    base = await plate("Tiny", 600, length=8, width=8)
    await refused(text="far too wide", face_selection=await face(base, [0, 0, 1]), depth=1.0, editable=True)
    await refused(text="far too wide", face_selection=await face(base, [0, 0, 1]), depth=1.0)

    await guard(mcp, call, doc, text, mass, face, plate)
    await cylinders(mcp, call, doc, text, mass, directory)

    # --- saved and opened again the chain still works ------------------------------------------------------------
    path = str(directory / "lettering.FCStd")
    await call("save_document", doc_name=doc, path=path)
    await call("close_document", doc_name=doc)
    doc = (await mcp.read("open_document", path=path))["name"]
    await call("set_properties", doc_name=doc, obj_name=line, values={"String": "AB"})
    await call("recompute_document", doc_name=doc)
    close(await volume("Live") - await volume(live["name"]), flat["area"], 1e-3, "after reopening")
    picture = await mcp.call("capture_view", doc_name=doc, objects=[live["name"]], width=800, height=600)
    assert not picture.is_error, picture.content


async def unchanged(mcp, doc, result, line, tool, **arguments):
    """The change is refused and neither the part nor the String moves."""
    async def state():
        mass = await mcp.read("get_mass_properties", doc_name=doc, obj_names=[result["name"]])
        properties = (await mcp.read("get_properties", doc_name=doc, obj_name=line))["properties"]
        return (round(mass["objects"][0]["volume_mm3"], 6),
                {item["name"]: item["value"] for item in properties if item["name"] in ("String", "Size", "Tracking")})

    before = await state()
    answer = await mcp.call(tool, doc_name=doc, **arguments)
    assert answer.is_error, (tool, arguments)
    assert await state() == before, (tool, arguments, before, await state())


async def guard(mcp, call, doc, text, mass, face, plate):
    """Every structured way to change an editable text is checked."""
    base = await plate("Guarded", 700, width=40)
    made = await text("AB\nCD", height=6, face_selection=await face(base, [0, 0, 1]), depth=-1.0, editable=True)
    first, second = made["text_objects"]
    long = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    async def refused(tool, **arguments):
        await unchanged(mcp, doc, made, first, tool, **arguments)

    for values in ({"String": long}, {"String": ""}, {"Size": {"value": 60, "unit": "mm"}},
                   {"Tracking": {"value": 100, "unit": "mm"}}):
        await refused("set_properties", obj_name=first, values=values)
    # the lower line grows into the upper one
    await unchanged(mcp, doc, made, second, "set_properties", obj_name=second, values={"Size": {"value": 14, "unit": "mm"}})
    await refused("set_properties_bulk", items=[{"obj_name": second, "values": {"String": "OK"}},
                                                {"obj_name": first, "values": {"String": long}}])
    await refused("set_properties", obj_name=base, values={"Length": {"value": 12, "unit": "mm"}})
    answer = await mcp.call("set_properties", doc_name=doc, obj_name=first, values={"String": long})
    assert answer.is_error and "runs off the face" in str(answer.content), answer
    # expressions can only give numbers: the size of the lower line follows a variable
    await call("create_varset", doc_name=doc, name="Sizes", variables=[{"name": "Cap", "type": "length", "value": 6}])
    await call("set_expression", doc_name=doc, obj_name=second, property_name="Size", expression="Sizes.Cap")
    await unchanged(mcp, doc, made, second, "edit_varset", varset_name="Sizes", set_values={"Cap": 14})
    await call("edit_varset", doc_name=doc, varset_name="Sizes", set_values={"Cap": 5})
    await call("set_expression", doc_name=doc, obj_name=second, property_name="Size", expression=None)
    await call("edit_varset", doc_name=doc, varset_name="Sizes", set_values={"Cap": 14})
    await unchanged(mcp, doc, made, second, "set_expression", obj_name=second, property_name="Size", expression="Sizes.Cap")
    await call("set_properties", doc_name=doc, obj_name=first, values={"String": "GH"})  # a good change still works
    await call("delete_object", doc_name=doc, obj_name=made["name"])  # deleting the lettering is not refused


async def cylinders(mcp, call, doc, text, mass, directory):
    async def side(name):
        listed = await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind="face",
                                filters={"geometry_type": "cylinder"})
        return max(listed["items"], key=lambda item: item["area"])["selection"]

    async def radii(name):
        listed = await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind="face",
                                filters={"geometry_type": "cylinder"})
        return sorted({round(item["radius"], 4) for item in listed["items"]})

    async def cylinder(name, x, radius=20, height=40):
        return (await call("part_cylinder", doc_name=doc, name=name, radius=radius, height=height, x=x, y=800, z=0))["name"]

    flat = (await text("O"))["area"]
    for depth, name, x in ((1.0, "Out", 0), (-1.0, "In", 100)):
        roll = await cylinder(name, x)
        made = await text("O", face_selection=await side(roll), depth=depth, editable=True)
        assert made["editable"] and made["num_solids"] == 1, made
        assert await radii(made["name"]) == sorted({20.0, 20 + depth}), ("radial depth", await radii(made["name"]))
        # parallel walls between two coaxial surfaces: flat area x depth, a little more towards the sides
        close(made["volume_change"] / (flat * depth), 1.005, 0.01, "wrapped volume")
        line = made["text_objects"][0]

        async def change():
            await call("recompute_document", doc_name=doc)
            return (await mass(made["name"]))[0] - (await mass(roll))[0]

        await call("set_properties", doc_name=doc, obj_name=line, values={"String": "OO"})
        close(await change(), 2 * made["volume_change"], 0.05 * abs(made["volume_change"]), "new String on the cylinder")
        for values in ({"String": "OOOOOOOOOOOO"}, {"Size": {"value": 50, "unit": "mm"}}, {"String": " "}):
            await unchanged(mcp, doc, made, line, "set_properties", obj_name=line, values=values)
        await call("set_properties", doc_name=doc, obj_name=line, values={"String": "O"})
        await call("set_properties", doc_name=doc, obj_name=roll, values={"Radius": {"value": 30, "unit": "mm"}})
        close(await change() / (flat * depth), 1.002, 0.005, "follows the radius")
        assert await radii(made["name"]) == sorted({30.0, 30 + depth}), await radii(made["name"])
        await unchanged(mcp, doc, made, line, "set_properties", obj_name=roll, values={"Radius": {"value": 2.5, "unit": "mm"}})
        await unchanged(mcp, doc, made, line, "set_properties", obj_name=roll, values={"Height": {"value": 4, "unit": "mm"}})
        before = (await mass(made["name"]))[1]
        await call("set_placement", doc_name=doc, obj_name=roll, x=x + 7, y=800, z=5, rx=90)
        close(await change() / (flat * depth), 1.002, 0.005, "follows the moved cylinder")
        assert (await mass(made["name"]))[1] != before

        (directory / name).mkdir()
        path = str(directory / name / f"{doc}.FCStd")  # the same file stem keeps the document name
        await call("save_document", doc_name=doc, path=path)
        await call("close_document", doc_name=doc)
        assert (await mcp.read("open_document", path=path))["name"] == doc
        await call("set_properties", doc_name=doc, obj_name=line, values={"String": "OO"})
        close(await change() / (2 * flat * depth), 1.01, 0.015, "after reopening")
        await unchanged(mcp, doc, made, line, "set_properties", obj_name=line, values={"String": "OOOOOOOOOOOOOOOOOOOO"})

    # across the seam, several lines, a turned text, on a Body
    roll = await cylinder("Seam", 200)
    seam = await text("OO\nOO", height=6, face_selection=await side(roll), depth=1.0, editable=True, offset=[0, 180], angle=15)
    assert seam["num_solids"] == 1 and len(seam["text_objects"]) == 2 and seam["volume_change"] > 20, seam
    body = (await call("partdesign_body", doc_name=doc, name="Drum"))["name"]
    await call("partdesign_primitive", doc_name=doc, body_name=body, kind="cylinder", radius=15, height=30)
    drum = await text("OK", face_selection=await side(body), depth=-0.6, editable=True)
    assert drum["num_solids"] == 1 and drum["volume_change"] < -5, drum

    async def refused(**arguments):
        before = (await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=200))["objects"]
        answer = await mcp.call("part_shapestring", doc_name=doc, height=8, editable=True, **arguments)
        assert answer.is_error, arguments
        assert (await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=200))["objects"] == before, arguments

    roll = await cylinder("Small", 300, radius=10, height=20)
    for arguments in ({"text": "OOOOOOOOOO", "depth": 1.0}, {"text": "O", "depth": -10.0},
                      {"text": "O", "depth": 1.0, "offset": [10, 0]}):
        await refused(face_selection=await side(roll), **arguments)
    pipe = await cylinder("Holed", 400)
    drill = (await call("part_cylinder", doc_name=doc, name="Cross", radius=3, height=60, x=370, y=800, z=20))["name"]
    await call("set_placement", doc_name=doc, obj_name=drill, x=370, y=800, z=20, ry=90)
    holed = (await call("boolean_cut", doc_name=doc, base_name=pipe, tool_name=drill, name="HoledCut"))["name"]
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=holed, kind="face", filters={"geometry_type": "cylinder"})
    outer = max((item for item in listed["items"] if abs(item["radius"] - 20) < 1e-6), key=lambda item: item["area"])["selection"]
    await refused(text="OOO", face_selection=outer, depth=1.0)


async def run(base):
    gui = ops.Gui("text", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            await checks(mcp, base)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-text-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
