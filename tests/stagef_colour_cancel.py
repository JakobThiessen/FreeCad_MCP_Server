"""Gate for face colours that survive modelling operations and for cooperative cancel_job.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_colour_cancel.py [--port 9965]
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

import gate_client  # noqa: E402
import stage12c_operations as ops  # noqa: E402
from stagef_bugfixes import body, created, document, rectangle, volume  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9965
RED, GREEN = [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]


async def faces(mcp, doc, obj):
    return (await mcp.data("list_subelements", doc_name=doc, obj_name=obj, kind="face", limit=256))[0]["items"]


async def face_at(mcp, doc, obj, axis, value):
    """Names of the faces lying completely in the plane axis = value."""
    return [item["selection"]["subelement"] for item in await faces(mcp, doc, obj)
            if abs(item["bbox"]["min"][axis] - value) < 1e-6 and abs(item["bbox"]["max"][axis] - value) < 1e-6]


async def colours_of(mcp, doc, obj):
    state = (await mcp.data("get_view_state", doc_name=doc, obj_names=[obj]))[0]["objects"][0]
    return {tuple(entry["color"]): sorted(entry["faces"]) for entry in state.get("face_colors", [])}


async def expect(mcp, doc, obj, label, x0=0.0, top=10.0):
    """Red stays on the face in x = x0, green on the face(s) in z = top, everything else has neither."""
    found = await colours_of(mcp, doc, obj)
    wanted_red, wanted_green = await face_at(mcp, doc, obj, 0, x0), await face_at(mcp, doc, obj, 2, top)
    assert wanted_red and wanted_green, (label, "no such face")
    assert found.get(tuple(RED)) == sorted(wanted_red), (label, "red", found, wanted_red)
    assert found.get(tuple(GREEN)) == sorted(wanted_green), (label, "green", found, wanted_green)


async def paint(mcp, doc, obj, x0=0.0, top=10.0):
    for colour, names in ((RED, await face_at(mcp, doc, obj, 0, x0)), (GREEN, await face_at(mcp, doc, obj, 2, top))):
        await mcp.ok("set_color", doc_name=doc, obj_name=obj, r=colour[0], g=colour[1], b=colour[2], faces=names)
    await expect(mcp, doc, obj, "painted", x0, top)


async def partdesign_colours(mcp):
    doc = await document(mcp, "PdColours")
    part = await body(mcp, doc)
    base = await created(mcp, "partdesign_primitive", doc_name=doc, body_name=part, kind="box", length=20, width=20, height=10)
    await paint(mcp, doc, base)
    sketch = await rectangle(mcp, doc, part, "Cut", 5, 5, 5, 5, z=10)
    pocket = await created(mcp, "partdesign_pocket", doc_name=doc, sketch_name=sketch, length=3)
    await expect(mcp, doc, pocket, "pocket")
    await mcp.ok("undo", doc_name=doc)
    await expect(mcp, doc, base, "undo")
    await mcp.ok("redo", doc_name=doc)
    await expect(mcp, doc, pocket, "redo")

    second = await rectangle(mcp, doc, part, "Cut2", 12, 12, 4, 4, z=10)
    batch = await mcp.read("execute_batch", steps=[{"id": "p", "operation": "partdesign_pocket", "doc_name": doc,
                                                    "arguments": {"sketch_name": second, "length": 2, "name": "Batch"}}])
    assert batch["status"] == "succeeded", batch
    await expect(mcp, doc, "Batch", "batch pocket")
    edges = (await mcp.data("list_subelements", doc_name=doc, obj_name="Batch", kind="edge",
                            filters={"position": [20, 0, 5]}))[0]["items"]
    fillet = await created(mcp, "partdesign_fillet", doc_name=doc, base_name="Batch", radius=2, edges=[edges[0]["selection"]])
    await expect(mcp, doc, fillet, "fillet")


async def part_colours(mcp):
    doc = await document(mcp, "PartColours")
    await mcp.data("part_box", doc_name=doc, name="Box", length=20, width=20, height=10)
    await paint(mcp, doc, "Box")
    await mcp.data("move_object", doc_name=doc, obj_name="Box", dx=0, dy=30, dz=0)
    await expect(mcp, doc, "Box", "moved")
    await mcp.data("part_cylinder", doc_name=doc, name="Drill", radius=3, height=20, x=10, y=40, z=-5)
    cut = await created(mcp, "boolean_cut", doc_name=doc, base_name="Box", tool_name="Drill")
    await expect(mcp, doc, cut, "boolean cut")
    await mcp.data("set_properties", doc_name=doc, obj_name="Box", values={"Length": {"value": 25, "unit": "mm"}})
    await expect(mcp, doc, "Box", "resized input")
    await expect(mcp, doc, cut, "cut after resize")

    await mcp.data("part_box", doc_name=doc, name="Plate", length=60, width=30, height=10, x=100)
    await paint(mcp, doc, "Plate", x0=100)
    top = (await mcp.data("select_subelement", doc_name=doc, obj_name="Plate", kind="face",
                          filters={"position": [130, 15, 10]}))[0]["selection"]
    text = (await mcp.data("part_shapestring", doc_name=doc, text="AB", height=8, face_selection=top, depth=-1))[0]["name"]
    await expect(mcp, doc, text, "engraved lettering", x0=100)


async def cancel_batch_job(mcp):
    doc = await document(mcp, "CancelJob")
    idle = (await mcp.data("cancel_job"))[0]
    assert idle["cancellation"] == "nothing_running", idle
    steps = [{"id": f"s{i}", "operation": "part_torus", "doc_name": doc,
              "arguments": {"radius1": 10, "radius2": 2, "name": f"T{i}"}} for i in range(100)]
    job = (await mcp.data("start_batch_job", steps=steps))[0]["job_id"]
    for _ in range(200):
        if (await mcp.data("get_job", job_id=job))[0]["status"] == "running":
            break
        await asyncio.sleep(0.02)
    answer = (await mcp.data("cancel_job", job_id=job))[0]
    assert answer["cancellation"] == "cancel_requested", answer
    finished = await ops.wait_job(mcp, job, 120)
    assert finished["status"] == "cancelled" and finished["result"]["status"] == "rolled_back", finished
    assert await ops.object_names(mcp, doc) == []


async def cancel_running_call(mcp, task, operation):
    """cancel_job without an ID while another tool call of the same server is waiting."""
    for _ in range(400):
        await asyncio.sleep(0.05)
        assert not task.done(), (operation, "finished before it could be cancelled", task.result().content)
        answer = (await mcp.data("cancel_job"))[0]
        if answer["cancellation"] != "nothing_running" and answer.get("operation") == operation:
            break
    assert answer["cancellation"] == "cancel_requested", answer
    payload = gate_client.envelope(await task)
    assert payload["status"] == "error" and payload["error"]["code"] == "cancelled", payload
    return payload["error"]


async def cancel_loops(mcp):
    doc = await document(mcp, "CancelLoops")
    names = [await created(mcp, "part_sphere", doc_name=doc, name=f"S{i}", radius=8, x=i * 5, y=(i % 5) * 4) for i in range(30)]
    fuse = await created(mcp, "boolean_fuse", doc_name=doc, obj_names=names)
    before = await volume(mcp, doc, fuse)
    study = asyncio.create_task(mcp.call("run_parameter_study", doc_name=doc, max_runs=200,
                                         parameters=[{"object": names[0], "property": "Radius",
                                                      "values": [6 + i * 0.01 for i in range(200)]}],
                                         outputs=[{"object": fuse, "metric": "volume_mm3"}]))
    error = await cancel_running_call(mcp, study, "run_parameter_study")
    assert 0 <= error["diagnostics"]["completed"] < 200, error
    assert abs(await volume(mcp, doc, fuse) - before) < 1e-6, "the study was not rolled back"

    assembly = await created(mcp, "assembly_create", doc_name=doc, name="Assembly")
    part = await created(mcp, "assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=doc, source_object=fuse)
    other = await created(mcp, "assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=doc, source_object=fuse)
    pose = (await mcp.data("measure", doc_name=doc, obj_name=other))[0]
    motion = asyncio.create_task(mcp.call("assembly_check_collisions", doc_name=doc, assembly_name=assembly,
                                          motion={"drives": [{"component": other, "translate": [0, 0, 20]}], "steps": 72}))
    error = await cancel_running_call(mcp, motion, "check_collisions")
    assert (await mcp.data("measure", doc_name=doc, obj_name=other))[0] == pose, ("pose not restored", part, error)


async def run(base):
    gui = ops.Gui("colourcancel", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all") as mcp:
            await mcp.ok("connect", port=PORT)
            results = {}
            for check in (partdesign_colours, part_colours, cancel_batch_job, cancel_loops):
                try:
                    await check(mcp)
                    results[check.__name__] = "ok"
                except Exception as error:  # report every phase
                    results[check.__name__] = f"{type(error).__name__}: {str(error)[:1500]}"
            return {"ok": all(value == "ok" for value in results.values()), **results}
    finally:
        gui.kill()


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-colour-", ignore_cleanup_errors=True) as directory:
        result = asyncio.run(run(Path(directory)))
        print(json.dumps(result, indent=1))
        sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
