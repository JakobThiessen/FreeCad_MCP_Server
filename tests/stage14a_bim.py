"""Stage 14a MCP gate: BIM structure, wall and inspect over the real MCP stdio transport.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and
two MCP host processes: default toolsets (no bim tools, 194 tools) and FREECAD_MCP_TOOLSETS=all,bim (198).
The user's FreeCAD session is never touched; only the GUI started here is terminated, by its own PID.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage14a_bim.py [--port 9987]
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
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import stage12c_operations as ops  # noqa: E402  (shared isolated-GUI and MCP client helpers)

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9987
BIM_TOOLS = {"bim_create_structure", "bim_create_wall", "bim_inspect", "bim_set_containment"}
TOL = 1.0  # mm^3


def close(actual, expected, tolerance=TOL):
    assert abs(actual - expected) <= tolerance, (actual, expected)


async def tool_names(host):
    names = [tool.name for tool in (await host.session.list_tools()).tools]
    return names


async def gate(base):
    gui = ops.Gui("bim14a", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        # 1. default toolsets: BIM is opt-in and absent; the tool count is unchanged
        async with ops.mcp_session(ROOT / "src") as host:
            names = await tool_names(host)
            assert len(names) == 194 and not BIM_TOOLS & set(names), (len(names), BIM_TOOLS & set(names))
            results["default_tools"] = len(names)
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all") as host:
            assert not BIM_TOOLS & set(await tool_names(host))
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,bim") as mcp:
            names = await tool_names(mcp)
            assert len(names) == 198 and BIM_TOOLS <= set(names), len(names)
            results["bim_tools"] = len(names)
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            bim = capabilities["options"]["bim"]
            assert bim["arch_available"] is True and bim["stage"] == "14a", bim
            assert capabilities["host_toolsets"]["enabled"].count("bim") == 1
            assert capabilities["features"]["raw_python_enabled"] is False
            results["arch"] = {key: bim[key] for key in ("arch_available", "ifcopenshell_version", "make_functions")}
            await check_ba1(mcp, results, base)
        # 2. bim tools without the opt-in cannot be called (not registered)
        async with ops.mcp_session(ROOT / "src") as host:
            await host.ok("connect", port=PORT)
            response = await host.call("bim_inspect", doc_name="Nothing")
            assert response.is_error, response
        results["success"] = True
    finally:
        gui.kill()
    return results


async def check_ba1(mcp, results, base):
    created = json.loads(await mcp.text("create_document", name="BimGate"))
    doc = created["name"]
    other = json.loads(await mcp.text("create_document", name="BimForeign"))["name"]
    try:
        project, _ = await mcp.data("bim_create_structure", doc_name=doc, kind="project", name="Project")
        site, _ = await mcp.data("bim_create_structure", doc_name=doc, kind="site", name="Site", parent=project["name"])
        building, _ = await mcp.data("bim_create_structure", doc_name=doc, kind="building", name="Building", parent=site["name"])
        level0, _ = await mcp.data("bim_create_structure", doc_name=doc, kind="level", name="Level0", parent=building["name"], elevation=0, height=3000)
        level1, _ = await mcp.data("bim_create_structure", doc_name=doc, kind="level", name="Level1", parent=building["name"], elevation=3000, height=3000)
        assert level1["elevation_mm"] == 3000 and level0["building"]["object"] == building["name"]
        # errors
        for arguments, code in [(dict(kind="level", parent=site["name"]), "invalid_arguments"),
                                (dict(kind="site", parent=building["name"]), "invalid_arguments"),
                                (dict(kind="building", elevation=1), "invalid_arguments"),
                                (dict(kind="level", parent="Missing"), "object_not_found")]:
            error = await mcp.failure("bim_create_structure", doc_name=doc, **arguments)
            assert error["code"] == code and error["state"] in {"unchanged", "rolled_back"}, (arguments, error)
        error = await mcp.failure("bim_create_structure", doc_name="NoSuchDocument", kind="site")
        assert error["code"] == "document_not_found", error
        # BA1: four walls on a 6000 x 4000 rectangle (centre line), t=200, h=2800, in Level0
        corners = [[0, 0, 0], [6000, 0, 0], [6000, 4000, 0], [0, 4000, 0]]
        walls = []
        for index in range(4):
            start, end = corners[index], corners[(index + 1) % 4]
            wall, _ = await mcp.data("bim_create_wall", doc_name=doc, name=f"Wall{index}", spec={
                "base": {"kind": "points", "points": [start, end]}, "width": 200, "height": 2800, "level": level0["name"]})
            walls.append(wall)
            length = 6000 if index % 2 == 0 else 4000
            close(wall["quantities"]["volume_mm3"], length * 200 * 2800)
            assert wall["level"]["object"] == level0["name"] and wall["ifc_type"] == "Wall"
        assert [w["align"] for w in walls] == ["Center"] * 4
        left, _ = await mcp.data("bim_create_wall", doc_name=doc, name="LeftWall", spec={
            "base": {"kind": "points", "points": [[0, 5000, 0], [4000, 5000, 0]]}, "width": 200, "height": 2800, "align": "Left"})
        box = left["quantities"]["bbox_mm"]
        assert (box["min"][1], box["max"][1]) == (4800.0, 5000.0), box   # Left of +X is -Y: wall occupies y 4800..5000
        # wall errors without partial model
        before = await object_names(mcp, doc)
        for spec, code in [({"base": {"kind": "points", "points": [[0, 0, 0], [0, 0, 0]]}, "width": 200, "height": 2800}, "invalid_arguments"),
                           ({"base": {"kind": "points", "points": [[0, 0, 0], [1000, 0, 0]]}, "width": 200, "height": 2800, "level": site["name"]}, "invalid_arguments"),
                           ({"base": {"kind": "points", "points": [[0, 0, 0], [1000, 0, 0]]}, "width": 200, "height": 2800, "level": "Missing"}, "object_not_found"),
                           ({"base": {"kind": "object", "name": "Missing"}, "width": 200, "height": 2800}, "object_not_found")]:
            error = await mcp.failure("bim_create_wall", doc_name=doc, spec=spec)
            assert error["code"] == code, (spec, error)
        assert before == await object_names(mcp, doc)
        # schema-level rejections are protocol errors (no wall without base, zero width, unknown align)
        for spec in [{"width": 200, "height": 2800}, {"base": {"kind": "points", "points": [[0, 0, 0], [1, 0, 0]]}, "width": 0, "height": 1},
                     {"base": {"kind": "points", "points": [[0, 0, 0], [1, 0, 0]]}, "width": 1, "height": 1, "align": "Top"}]:
            response = await mcp.call("bim_create_wall", doc_name=doc, spec=spec)
            assert response.is_error, spec
        # solid and edge-path object bases
        box_solid = json.loads(await mcp.text("part_box", doc_name=doc, name="BaseBox", length=1000, width=300, height=2000))
        solid, _ = await mcp.data("bim_create_wall", doc_name=doc, name="SolidWall", spec={"base": {"kind": "object", "name": box_solid["name"]}})
        close(solid["quantities"]["volume_mm3"], 6e8)
        face = json.loads(await mcp.text("part_box", doc_name=doc, name="NotAWall", length=10, width=10, height=10))
        # inspect
        overview, _ = await mcp.data("bim_inspect", doc_name=doc)
        kinds = [item["kind"] for item in overview["objects"]]
        assert kinds.count("wall") == 6 and kinds.count("level") == 2 and "project" in kinds, kinds
        limited, _ = await mcp.data("bim_inspect", doc_name=doc, limit=3)
        assert len(limited["objects"]) == 3 and limited["truncated"] is True
        assert (await mcp.failure("bim_inspect", doc_name=doc, obj_name=face["name"]))["code"] == "invalid_arguments"
        assert (await mcp.failure("bim_inspect", doc_name=doc, obj_name="Missing"))["code"] == "object_not_found"
        level_info, _ = await mcp.data("bim_inspect", doc_name=doc, obj_name=level0["name"])
        assert level_info["member_count"] >= 4 and level_info["elevation_mm"] == 0
        # edit: wall height 2800 -> 3000 through the core property tool
        edited, _ = await mcp.data("set_properties", doc_name=doc, obj_name=walls[0]["name"],
                                   values={"Height": {"value": 3000, "unit": "mm"}})
        after, _ = await mcp.data("bim_inspect", doc_name=doc, obj_name=walls[0]["name"])
        close(after["quantities"]["volume_mm3"], 6000 * 200 * 3000)
        # undo / redo of a bim_create_wall
        extra, _ = await mcp.data("bim_create_wall", doc_name=doc, name="UndoWall", spec={
            "base": {"kind": "points", "points": [[0, 7000, 0], [1000, 7000, 0]]}, "width": 100, "height": 1000})
        await mcp.ok("undo", doc_name=doc)
        assert extra["name"] not in await object_names(mcp, doc)
        await mcp.ok("redo", doc_name=doc)
        assert extra["name"] in await object_names(mcp, doc)
        # foreign document isolation
        foreign, _ = await mcp.data("bim_create_wall", doc_name=other, name="ForeignWall", spec={
            "base": {"kind": "points", "points": [[0, 0, 0], [1000, 0, 0]]}, "width": 100, "height": 1000})
        close(foreign["quantities"]["volume_mm3"], 1e8)
        assert (await mcp.data("bim_inspect", doc_name=other))[0]["count"] == 1
        # B02: move to another level (generated base travels along), undo/redo, release, errors
        moved, _ = await mcp.data("bim_set_containment", doc_name=doc, obj_name=walls[1]["name"], container=level1["name"])
        assert moved["level"]["object"] == level1["name"] and moved["warnings"] == []
        await mcp.ok("undo", doc_name=doc)
        assert (await mcp.data("bim_inspect", doc_name=doc, obj_name=walls[1]["name"]))[0]["level"]["object"] == level0["name"]
        await mcp.ok("redo", doc_name=doc)
        assert (await mcp.data("bim_inspect", doc_name=doc, obj_name=walls[1]["name"]))[0]["level"]["object"] == level1["name"]
        released, _ = await mcp.data("bim_set_containment", doc_name=doc, obj_name=walls[1]["name"])
        assert released["level"] is None
        for arguments, code in [(dict(obj_name=walls[2]["name"], container=walls[3]["name"]), "invalid_arguments"),
                                (dict(obj_name=level0["name"], container=level1["name"]), "invalid_arguments"),
                                (dict(obj_name=walls[2]["name"], container="Missing"), "object_not_found")]:
            assert (await mcp.failure("bim_set_containment", doc_name=doc, **arguments))["code"] == code, arguments
        # execute_batch: atomic success with $ref, atomic rollback, two documents non-atomic
        names_before = await object_names(mcp, doc)
        ok_steps = [{"id": "lv", "operation": "bim_create_structure", "doc_name": doc,
                     "arguments": {"kind": "level", "name": "BatchLevel", "parent": building["name"], "elevation": 6000.0}},
                    {"id": "w", "operation": "bim_create_wall", "doc_name": doc,
                     "arguments": {"spec": {"base": {"kind": "points", "points": [[0, 0, 6000], [2000, 0, 6000]]},
                                            "width": 100, "height": 1000, "level": {"$ref": "lv"}}}},
                    {"id": "mv", "operation": "bim_set_containment", "doc_name": doc,
                     "arguments": {"obj_name": walls[1]["name"], "container": {"$ref": "lv"}}}]
        batch, _ = await mcp.data("execute_batch", steps=ok_steps)
        assert batch["status"] == "succeeded", batch
        batch_wall = batch["steps"][1]["data"]
        close(batch_wall["quantities"]["volume_mm3"], 2000 * 100 * 1000)
        assert batch_wall["level"]["object"] == batch["steps"][0]["data"]["name"]
        names_mid = await object_names(mcp, doc)
        fine = {"spec": {"base": {"kind": "points", "points": [[0, 0, 0], [1000, 0, 0]]}, "width": 100, "height": 1000}}
        broken = {"spec": {"base": {"kind": "points", "points": [[0, 0, 0], [0, 0, 0]]}, "width": 100, "height": 1000}}
        rolled = await mcp.call("execute_batch", steps=[
            {"id": "a", "operation": "bim_create_wall", "doc_name": doc, "arguments": fine},
            {"id": "b", "operation": "bim_create_wall", "doc_name": doc, "arguments": broken}])
        payload = rolled.structured_content
        assert payload["status"] == "error" and payload["data"]["status"] == "rolled_back", payload
        assert [step["status"] for step in payload["data"]["steps"]] == ["rolled_back", "failed"]
        assert await object_names(mcp, doc) == names_mid
        foreign_before = await object_names(mcp, other)
        partial = (await mcp.call("execute_batch", atomic=False, steps=[
            {"id": "a", "operation": "bim_create_wall", "doc_name": doc, "arguments": fine},
            {"id": "b", "operation": "bim_create_wall", "doc_name": other, "arguments": broken}])).structured_content
        assert partial["data"]["status"] == "partial", partial
        assert await object_names(mcp, other) == foreign_before
        assert len(await object_names(mcp, doc)) > len(names_mid)
        preview, _ = await mcp.data("execute_batch", steps=ok_steps[:1], preview=True)
        assert preview["status"] == "preview"
        # save, close, reopen, inspect, second edit
        path = str(Path(base) / "bim_gate.FCStd")
        await mcp.data("save_document_safe", doc_name=doc, path=path)
        await mcp.data("close_document_safe", doc_name=doc)
        reopened = json.loads(await mcp.text("open_document", path=path))
        doc = reopened["name"]
        again, _ = await mcp.data("bim_inspect", doc_name=doc, obj_name=walls[0]["name"])
        close(again["quantities"]["volume_mm3"], 6000 * 200 * 3000)
        assert again["level"]["object"] == level0["name"] and again["building"]["object"] == building["name"]
        await mcp.data("set_properties", doc_name=doc, obj_name=walls[0]["name"], values={"Width": {"value": 250, "unit": "mm"}})
        edited2, _ = await mcp.data("bim_inspect", doc_name=doc, obj_name=walls[0]["name"])
        close(edited2["quantities"]["volume_mm3"], 6000 * 250 * 3000)
        late, _ = await mcp.data("bim_create_wall", doc_name=doc, name="AfterReopen", spec={
            "base": {"kind": "points", "points": [[0, 9000, 0], [2000, 9000, 0]]}, "width": 200, "height": 2800, "level": level1["name"]})
        close(late["quantities"]["volume_mm3"], 2000 * 200 * 2800)
        # normal mode: no raw Python
        raw = await mcp.call("execute_python", code="result = 1")
        assert raw.is_error, raw
        results["ba1"] = {"walls": 6, "checks": "structure, errors, rollback, edit, undo/redo, isolation, reopen, second edit"}
    finally:
        for name in (doc, other):
            await mcp.call("close_document_safe", doc_name=name, discard_changes=True)


async def object_names(mcp, document):
    data, _ = await mcp.data("inspect_document", doc_name=document)
    return sorted(item["reference"]["object"] for item in data["objects"])


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage14a-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
