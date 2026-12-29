"""Gate for the small options of 2.6: batch delta, checkpoints, user selection, variable fillet.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_options.py [--port 9987]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stage12c_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9987


async def checks(mcp):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Options"))["name"]

    async def volume(name):
        data = await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name])
        assert "objects" in data, data
        return data["objects"][0]["volume_mm3"]

    async def names():
        return sorted(item["name"] for item in (await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=100))["objects"])

    def step(key, operation, **arguments):
        return {"id": key, "operation": operation, "doc_name": doc, "arguments": arguments}

    batch = await mcp.read("execute_batch", steps=[
        step("a", "part_box", length=20, width=20, height=20, name="Base"),
        step("b", "part_box", length=10, width=10, height=10, name="Tool"),
        step("c", "boolean_cut", base_name={"$ref": "a"}, tool_name={"$ref": "b"}, name="Cut")])
    assert batch["steps"][2]["delta_volume_mm3"] == -1000, batch["steps"][2]

    # checkpoints
    before = await names()
    await call("undo", doc_name=doc, set_checkpoint="start")
    await call("part_box", doc_name=doc, length=1, width=1, height=1, name="One")
    await call("part_box", doc_name=doc, length=1, width=1, height=1, name="Two")
    back = await call("undo", doc_name=doc, to_checkpoint="start")
    assert back["undone_steps"] == 2 and await names() == before, (back, await names())
    assert (await mcp.call("undo", doc_name=doc, to_checkpoint="nothing")).is_error
    await call("undo", doc_name=doc, set_checkpoint="later")
    await call("undo", doc_name=doc)
    await call("part_box", doc_name=doc, length=2, width=2, height=2, name="Other")
    changed = await names()
    refused = await mcp.call("undo", doc_name=doc, to_checkpoint="later")
    assert refused.is_error and await names() == changed, refused

    # variable fillet: between the constant fillets of both radii
    await call("part_box", doc_name=doc, length=20, width=20, height=20, name="Round")

    async def filleted(name, **radii):
        await call("part_box", doc_name=doc, length=20, width=20, height=20, name=name + "Box")
        edges = [{"filters": {"position": [0, 0, 10]}}][0]
        made = await call("part_fillet", doc_name=doc, obj_name=name + "Box", name=name,
                          edge_filter={**edges, "expected_count": 1}, **radii)
        return await volume(made["name"])

    small, large, variable = [await filleted("Small", radius=1), await filleted("Large", radius=4),
                              await filleted("Variable", radius=1, radius_end=4)]
    assert large < variable < small, (small, variable, large)

    # opt-in selection: present in the answers, empty here because nothing is selected
    answer = await call("part_box", doc_name=doc, length=1, width=1, height=1, name="Hint")
    assert answer["user_selection"] == [], answer
    await drawing(mcp, call, doc)
    await forms(mcp, call, doc)
    await lettering(mcp, call, doc)
    await surfaces(mcp, call, doc)
    await frames(mcp, call, doc)


async def drawing(mcp, call, doc):
    plate = (await call("part_box", doc_name=doc, length=60, width=20, height=5, name="Plate"))["name"]
    holes = plate
    for number, x in enumerate((10, 25, 45)):
        pin = (await call("part_cylinder", doc_name=doc, radius=2, height=5, x=x, y=10, name=f"Pin{number}"))["name"]
        holes = (await call("boolean_cut", doc_name=doc, base_name=holes, tool_name=pin, name=f"Drilled{number}"))["name"]
    templates = await mcp.read("techdraw_list_templates")
    template = next(item for item in str(templates).split("'") if item.endswith(".svg") and "A4" in item and "Landscape" in item)
    page = (await call("techdraw_create_page", doc_name=doc, template=template))["name"]
    view = (await call("techdraw_create_view", doc_name=doc, page_name=page, source_names=[holes], direction=[0, 0, 1],
                       x=150, y=110, scale=2.0))["name"]

    async def corners():
        listed = await mcp.read("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=view)
        found = {}
        for item in listed["vertices"]:
            found.setdefault(round(item["point_mm"][0], 3), item["selection"])
        return found, listed

    for kind, x, y, expected in (("chain_x", 150, 75, None), ("ordinate_x", 150, 145, None)):
        found, listed = await corners()
        chosen = [found[key] for key in sorted(found)]
        result = await call("techdraw_create_dimension", doc_name=doc, page_name=page, kind=kind,
                            selections=chosen[:4], x=x, y=y)
        values = [round(item["value"], 3) for item in result["dimensions"]]
        positions = [item["position_mm"] for item in result["dimensions"]]
        assert len(values) == 3 and all(v > 0 for v in values), result
        if kind == "ordinate_x":
            assert values == sorted(values) and positions[0][1] < positions[2][1], (values, positions)
        else:
            assert abs(positions[0][1] - positions[2][1]) < 1e-6 and positions[0][0] < positions[1][0], (values, positions)
    weld = await call("techdraw_create_leader", doc_name=doc, page_name=page, view_name=view, points=[[0, 0], [30, 25], [45, 25]],
                      weld={"symbol": "fillet", "other_side": "v", "size": "a3", "all_around": True})
    assert weld["weld_symbol"], weld
    for gdt, points in (({"characteristic": "position", "value": 0.1, "diameter": True, "datums": ["A", "B"]}, [[20, 0], [40, 25]]),
                        ({"datum": "A"}, [[-20, -10], [-45, -30]])):
        framed = await call("techdraw_create_leader", doc_name=doc, page_name=page, view_name=view, points=points, gdt=gdt)
        assert framed["gdt_symbol"], framed
    picture = await mcp.call("capture_view", doc_name=doc, page_name=page, width=1400, height=1000)
    assert not picture.is_error, picture.content
    image = next(item for item in picture.content if item.type == "image")
    Path(os.environ.get("FREECAD_OPTIONS_PICTURE", os.devnull)).write_bytes(__import__("base64").b64decode(image.data))


async def forms(mcp, call, doc):
    body = (await call("partdesign_body", doc_name=doc, name="FormBody"))["name"]
    sketch = (await call("create_sketch", doc_name=doc, body_name=body, name="FormBase", plane="XY"))["name"]
    await call("sketch_add_profile", doc_name=doc, sketch_name=sketch, name="Plate",
               profile={"kind": "rectangle", "width": 80, "height": 60})
    await call("partdesign_pad", doc_name=doc, sketch_name=sketch, length=10, name="FormPad")

    async def top(z):
        found = await mcp.read("select_subelement", doc_name=doc, obj_name=body, kind="face", filters={"position": [0, 0, z]})
        assert "selection" in found, found
        return found["selection"]

    async def top_of_plate():
        found = await mcp.read("list_subelements", doc_name=doc, obj_name=body, kind="face", filters={"normal": [0, 0, 1]})
        items = found["items"] if "items" in found else found["candidates"]
        best = max(items, key=lambda item: item["area"])
        return best["selection"]

    async def feature(**arguments):
        return await call("partdesign_face_feature", doc_name=doc, face_selection=await top_of_plate(), **arguments)

    made = await feature(operation="boss", shape={"kind": "circle", "diameter": 8, "position": [-30, -20]}, height=6, screw="M3")
    core = made["volume_change"]
    assert abs(core - 3.14159265 * (16 - 1.25 ** 2) * 6) < 0.5, made
    made = await feature(operation="rib", rib={"from": [-10, -20], "to": [20, -20], "thickness": 2, "height": 8, "end_height": 0})
    assert abs(made["volume_change"] - 30 * 8 / 2 * 2) < 1e-3, made
    made = await feature(operation="snap_hook", hook={"width": 6, "height": 12, "thickness": 2, "overhang": 1.5,
                                                      "position": [25, 15], "angle": 180})
    assert abs(made["volume_change"] - (2 * 12 + 1.5 * 2.7 / 2) * 6) < 1e-3, made
    made = await feature(operation="dome", shape={"kind": "circle", "diameter": 20, "position": [-15, 10]}, height=4)
    assert abs(made["volume_change"] - 3.14159265 * 4 * (3 * 100 + 16) / 6) < 0.5, made
    before = await volume_of(mcp, doc, body)
    pulled = await feature(operation="press_pull", height=-3)
    assert pulled["volume_change"] < -1000 and await volume_of(mcp, doc, body) < before, pulled


async def lettering(mcp, call, doc):
    roll = (await call("part_cylinder", doc_name=doc, radius=20, height=30, name="Roll"))["name"]
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=roll, kind="face")
    items = listed["items"] if "items" in listed else listed["candidates"]
    side = max(items, key=lambda item: item["area"])["selection"]
    raised = await call("part_shapestring", doc_name=doc, text="AB", height=8, face_selection=side, depth=1.0)
    assert 10 < raised["volume_change"] < 8 * 16 * 1.3, raised
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=raised["name"], kind="face", filters={"normal": [0, 0, 1]})
    items = listed["items"] if "items" in listed else listed["candidates"]
    top = max(items, key=lambda item: item["area"])["selection"]
    engraved = await call("part_shapestring", doc_name=doc, text="X1", height=6, face_selection=top, depth=-0.5)
    assert engraved["volume_change"] < -1, engraved
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=engraved["name"], kind="face")
    items = listed["items"] if "items" in listed else listed["candidates"]
    side = max(items, key=lambda item: item["area"])["selection"]
    assert (await mcp.call("part_shapestring", doc_name=doc, text="far too wide for it", height=10,
                           face_selection=side, depth=1.0)).is_error


async def surfaces(mcp, call, doc):
    drum = (await call("part_cone", doc_name=doc, radius1=10, radius2=8, height=2, name="Drum"))["name"]
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=drum, kind="face")
    items = listed["items"] if "items" in listed else listed["candidates"]
    side = min(items, key=lambda item: item["area"])["selection"]["subelement"]
    edges = await mcp.read("list_subelements", doc_name=doc, obj_name=drum, kind="edge", filters={"position": [0, 0, 2]})
    items = edges["items"] if "items" in edges else edges["candidates"]
    rim = next(item["selection"]["subelement"] for item in items if abs(item["position"][2] - 2) < 1e-6)
    patch = await call("part_surface", doc_name=doc, kind="filling", name="Patch",
                       sources=[{"obj_name": drum, "edges": [rim], "faces": [side]}], tangent=True)
    assert patch["area"] > 3.14159265 * 64 + 1, patch
    sheet = (await call("part_box", doc_name=doc, length=40, width=40, height=1, name="Sheet"))["name"]
    edges = await mcp.read("list_subelements", doc_name=doc, obj_name=sheet, kind="edge")
    items = edges["items"] if "items" in edges else edges["candidates"]
    loop = [item["selection"]["subelement"] for item in items if abs(item["position"][2] - 1) < 1e-6]
    flat = await call("part_surface", doc_name=doc, kind="geom_fill", name="Flat", sources=[{"obj_name": sheet, "edges": loop}])
    punch = (await call("part_cylinder", doc_name=doc, radius=5, height=10, name="Punch"))["name"]
    await call("set_placement", doc_name=doc, obj_name=punch, x=20, y=20, z=-4)
    trimmed = await call("part_surface", doc_name=doc, kind="trim", keep=[2, 2, 1],
                         sources=[{"obj_name": flat["name"]}, {"obj_name": punch}])
    assert abs(trimmed["area"] - (1600 - 3.14159265 * 25)) < 1e-2, trimmed


async def frames(mcp, call, doc):
    skeleton = (await call("create_sketch", doc_name=doc, name="Skeleton", plane="XY"))["name"]
    await call("sketch_add_profile", doc_name=doc, sketch_name=skeleton, name="Outline",
               profile={"kind": "rectangle", "width": 100, "height": 60})
    made = await call("part_sweep", doc_name=doc, path_name=skeleton,
                      frame={"section": "rect_tube", "width": 20, "thickness": 2})
    assert made["cut_list"] == [{"quantity": 2, "length_mm": 120.0, "cuts_deg": [45.0, 45.0]},
                                {"quantity": 2, "length_mm": 80.0, "cuts_deg": [45.0, 45.0]}], made
    assert abs(await volume_of(mcp, doc, made["name"]) - (400 - 256) * 320) < 1e-3, made
    post = (await call("draft_create_element", doc_name=doc, spec={"kind": "wire", "points": [[200, 0, 0], [200, 0, 100],
                                                                                                [300, 0, 100]]}))
    made = await call("part_sweep", doc_name=doc, path_name=post["name"], frame={"section": "round_tube", "width": 20, "thickness": 2})
    assert made["cut_list"] == [{"quantity": 2, "length_mm": 110.0, "cuts_deg": [0.0, 45.0]}], made


async def volume_of(mcp, doc, name):
    return (await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name]))["objects"][0]["volume_mm3"]


async def run(base):
    gui = ops.Gui("options", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_SELECTION="1") as mcp:
            await mcp.ok("connect", port=PORT)
            await checks(mcp)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-options-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
