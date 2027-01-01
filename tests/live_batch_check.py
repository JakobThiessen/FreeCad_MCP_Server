"""Gate for the check loop of execute_batch, the part checks of lint_document and the design helpers (gables, sills, colours, views).

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_batch_check.py [--port 9987]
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
import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9987


def box(step, doc, name, x=0, length=10):
    return {"id": step, "operation": "part_box", "doc_name": doc, "arguments": {"name": name, "length": length, "width": 10, "height": 10, "x": x}}


async def names(mcp, doc):
    return [item["name"] for item in (await mcp.read("list_objects_page", doc_name=doc))["objects"]]


async def design(mcp):
    """Gable walls, sill board, colour per face and the picture options."""
    doc = (await mcp.read("create_document", name="Design"))["name"]
    level = (await mcp.data("bim_create_structure", doc_name=doc, kind="level", elevation=0, height=2600))[0]["name"]
    wall = (await mcp.data("bim_create_wall", doc_name=doc, spec={"base": {"kind": "points", "points": [[0, 0, 0], [4000, 0, 0]]},
                                                                 "width": 200, "height": 2600, "level": level}))[0]["name"]
    window = (await mcp.data("bim_create_opening", doc_name=doc, host=wall, preset="Open 1-pane", width=1000, height=1000,
                             offset=500, sill=900, sill_board={"projection_mm": 80, "side": "right"}))[0]
    board = (await mcp.data("measure", doc_name=doc, obj_name=window["sill_board"]["name"]))[0]
    assert abs(board["volume"] - 1080 * 80 * 40) < 1, board
    outline = (await mcp.data("draft_create_element", doc_name=doc, spec={"kind": "rectangle", "length": 4000, "width": 3000,
                                                                        "position": [0, 0, 2600]}))[0]["name"]
    slope = {"angle": 45, "run": 1500}
    roof = (await mcp.data("bim_create_roof", doc_name=doc, base=outline, thickness=100,
                           edges=[slope, {"angle": 90}, slope, {"angle": 90}], gable_walls={"thickness_mm": 200}))[0]
    assert len(roof["gable_walls"]) == 2, roof
    gable = (await mcp.data("measure", doc_name=doc, obj_name=roof["gable_walls"][0]))[0]
    assert abs(gable["volume"] - 3000 * 1500 / 2 * 200) < 1e3, gable
    refused = await mcp.call("bim_create_roof", doc_name=doc, base=outline, thickness=100, angle=30, run=1000,
                             gable_walls={"thickness_mm": 200})
    assert refused.is_error

    await mcp.ok("set_color", doc_name=doc, obj_name=board_name(window), r=1.0, g=0.0, b=0.0, faces=["Face1"])
    assert (await mcp.call("set_color", doc_name=doc, obj_name=board_name(window), r=0.0, g=0.0, b=0.0, faces=["Face99"])).is_error
    for options in ({"views": ["front", "top"]}, {"perspective": True, "edges": False}):
        picture = await mcp.call("capture_view", doc_name=doc, width=400, height=300, **options)
        assert not picture.is_error and picture.content[1].type == "image", picture.content[0]
    assert (await mcp.call("capture_view", doc_name=doc, views=["front"])).is_error


def board_name(window):
    return window["sill_board"]["name"]


async def run(base):
    gui = ops.Gui("batchcheck", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,bim") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Check"))["name"]
            good = [{"object": {"$ref": "a"}, "volume_mm3": 1000, "size_mm": [10, 10, 10], "solids": 1}]

            data = await mcp.read("execute_batch", steps=[box("a", doc, "A")], dry_run=True, expect=good)
            assert data["status"] == "dry_run" and data["steps"][0]["measure"] == {"volume_mm3": 1000.0, "size_mm": [10.0, 10.0, 10.0], "solids": 1}, data
            assert await names(mcp, doc) == [], await names(mcp, doc)

            response = await mcp.call("execute_batch", steps=[box("a", doc, "A")], expect=[dict(good[0], volume_mm3=999)])
            error = gate_client.envelope(response)["error"]
            assert response.is_error and error["code"] == "expectation_failed" and error["state"] == "rolled_back", error
            assert "expected 999" in error["message"] and await names(mcp, doc) == [], error

            response = await mcp.call("execute_batch", steps=[box("a", doc, "A")], expect=good, capture="isometric")
            assert not response.is_error and [item.type for item in response.content] == ["text", "image"], response.content[0]
            assert await names(mcp, doc) == ["A"]

            refused = await mcp.call("execute_batch", steps=[box("b", doc, "B")], dry_run=True, capture="top")
            assert refused.is_error
            refused = await mcp.call("execute_batch", steps=[box("b", doc, "B")], dry_run=True, atomic=False)
            assert gate_client.envelope(refused)["error"]["code"] == "invalid_batch"

            await mcp.ok("execute_batch", steps=[box("b", doc, "Overlapping", x=5), box("c", doc, "Far", x=100), box("d", doc, "Touching", x=-10)])
            findings = (await mcp.data("lint_document", doc_name=doc))[0]["findings"]
            found = sorted((item["code"], item["reference"]["object"]) for item in findings)
            assert found == [("part_disconnected", "Far"), ("solids_overlap", "A")], findings
            await design(mcp)
            return {"ok": True}
    finally:
        gui.kill()


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-batchcheck-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
