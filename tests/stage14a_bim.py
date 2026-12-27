"""Stage 14a MCP gate: BIM structure, wall and inspect over the real MCP stdio transport.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and
two MCP host processes: default toolsets (no bim tools, 209 tools) and FREECAD_MCP_TOOLSETS=all,bim (233).
The user's FreeCAD session is never touched; only the GUI started here is terminated, by its own PID.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage14a_bim.py [--port 9987]
"""

import asyncio
import json
import os
import math
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import gate_client  # noqa: E402
import stage12c_operations as ops  # noqa: E402  (shared isolated-GUI and MCP client helpers)

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9987
BIM_TOOLS = {"bim_create_structure", "bim_create_wall", "bim_inspect", "bim_set_containment", "bim_create_structure_element",
             "bim_create_opening", "bim_set_hosting", "bim_create_roof", "bim_create_stairs", "bim_create_axes",
             "bim_edit_element", "bim_set_ifc", "bim_set_material", "bim_quantities",
             "bim_create_axis_system", "bim_create_grid", "bim_create_element", "bim_create_specialist",
             "bim_create_space", "bim_create_schedule", "bim_create_section_plane", "bim_create_section_view",
             "bim_export_ifc", "bim_inspect_ifc", "bim_import_ifc"}
TOL = 1.0  # mm^3


def close(actual, expected, tolerance=TOL):
    assert abs(actual - expected) <= tolerance, (actual, expected)


async def specialist_parts(mcp):
    """B16 fence and B19 parts over MCP: analytic volumes, rollback on bad input, Undo/Redo."""
    doc = (await mcp.data("create_document", name="BimSpecialist"))[0]["name"]

    async def box(name, length, width, height, **position):
        await mcp.ok("part_box", doc_name=doc, name=name, length=length, width=width, height=height, **position)
        return name

    async def part(kind, **arguments):
        return (await mcp.data("bim_create_specialist", doc_name=doc, kind=kind, **arguments))[0]

    async def refused(code, kind, **arguments):
        before = await mcp.read("list_objects", doc_name=doc)
        error = await mcp.failure("bim_create_specialist", doc_name=doc, kind=kind, **arguments)
        assert error["code"] == code, error
        assert await mcp.read("list_objects", doc_name=doc) == before, "a refused part must leave nothing behind"

    section = await box("FenceSection", 2000, 50, 1000, y=5000)
    post = await box("FencePost", 100, 100, 1200, y=6000)
    path, _ = await mcp.data("draft_create_element", doc_name=doc, spec={"kind": "line", "points": [[0, 0, 0], [6000, 0, 0]]}, name="FencePath")
    fence = await part("fence", section_name=section, post_name=post, path_name=path["name"], name="Fence")
    assert (fence["kind"], fence["sections"], fence["posts"]) == ("fence", 3, 4), fence
    close(fence["quantities"]["volume_mm3"], 3 * 1900 * 50 * 1000 + 4 * 100 * 100 * 1200)

    pipe = await part("pipe", points=[[0, 1000, 0], [3000, 1000, 0]], diameter=100, name="Pipe")
    close(pipe["quantities"]["volume_mm3"], math.pi * 50 ** 2 * 3000, 100)
    hollow = await part("pipe", points=[[0, 1500, 0], [3000, 1500, 0]], diameter=100, wall_thickness=5, name="Tube")
    close(hollow["quantities"]["volume_mm3"], math.pi * (50 ** 2 - 45 ** 2) * 3000, 100)
    await refused("invalid_arguments", "pipe", points=[[0, 0, 0], [1000, 0, 0]], diameter=100, wall_thickness=50)
    await refused("invalid_arguments", "pipe", points=[[0, 0, 0], [1000, 0, 0]], diameter=100, amount=2)

    first = await part("pipe", points=[[0, 2000, 0], [1000, 2000, 0]], diameter=60, name="RunA")
    second = await part("pipe", points=[[1000, 2000, 0], [1000, 3000, 0]], diameter=60, name="RunB")
    fitting = await part("pipe_connector", pipe_names=[first["name"], second["name"]], name="Elbow")
    assert fitting["kind"] == "pipe_connector" and fitting["quantities"]["volume_mm3"] > 0 and fitting["warnings"], fitting
    shortened, _ = await mcp.data("bim_inspect", doc_name=doc, obj_name=first["name"])
    assert shortened["quantities"]["volume_mm3"] < first["quantities"]["volume_mm3"], shortened
    await refused("invalid_arguments", "pipe_connector", pipe_names=[first["name"], section])

    truss = await part("truss", points=[[0, 4000, 0], [6000, 4000, 0]], height_start=300, height_end=300, name="Truss")
    bounds = truss["quantities"]["bbox_mm"]
    assert truss["kind"] == "truss" and abs(bounds["max"][2] - bounds["min"][2] - 300) < 1 and truss["quantities"]["volume_mm3"] > 0, truss

    host = await box("Beam", 2000, 300, 300, y=7000)
    await mcp.ok("create_sketch", doc_name=doc, name="BarLine")
    await mcp.ok("sketch_add_line", doc_name=doc, sketch_name="BarLine", x1=0, y1=7000, x2=2000, y2=7000)
    bars = await part("rebar", host_name=host, sketch_name="BarLine", diameter=12, amount=4, offset=30, name="Bars")
    assert (bars["kind"], bars["amount"], bars["total_length_mm"]) == ("rebar", 4, 8000.0), bars
    close(bars["quantities"]["volume_mm3"], 4 * math.pi * 6 ** 2 * 2000, 100)

    column = await box("Column", 200, 200, 3000, y=8000)
    axes, _ = await mcp.data("bim_create_axes", doc_name=doc, positions=[0, 3000, 6000], length=2000)
    system = await part("structural_system", base_name=column, axis_names=[axes["reference"]["object"]], name="Columns")
    assert system["quantities"]["solids"] == 3, system
    close(system["quantities"]["volume_mm3"], 3 * 200 * 200 * 3000)

    panel, _ = await mcp.data("bim_create_element", doc_name=doc, kind="panel", length=1000, width=500, thickness=18)
    cut = await part("panel_cut", panel_name=panel["name"], name="Cut")
    assert cut["kind"] == "panel_cut" and cut["size_mm"] == [1000.0, 500.0], cut
    sheet = await part("panel_sheet", panel_cut_names=[cut["name"]], sheet_width=2000, sheet_height=1000, name="Sheet")
    assert sheet["kind"] == "panel_sheet" and 24 <= sheet["fill_ratio_percent"] <= 25, sheet

    await mcp.ok("undo", doc_name=doc)
    assert sheet["name"] not in str(await mcp.read("list_objects", doc_name=doc))
    await mcp.ok("redo", doc_name=doc)
    assert sheet["name"] in str(await mcp.read("list_objects", doc_name=doc))
    await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)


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
            assert len(names) == 219 and not BIM_TOOLS & set(names), (len(names), BIM_TOOLS & set(names))
            results["default_tools"] = len(names)
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all") as host:
            assert not BIM_TOOLS & set(await tool_names(host))
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,bim") as mcp:
            names = await tool_names(mcp)
            assert len(names) == 244 and BIM_TOOLS <= set(names), len(names)
            results["bim_tools"] = len(names)
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            bim = capabilities["options"]["bim"]
            assert bim["arch_available"] is True and bim["stage"] == "14d", bim
            assert capabilities["host_toolsets"]["enabled"].count("bim") == 1
            assert capabilities["features"]["raw_python_enabled"] is False
            results["arch"] = {key: bim[key] for key in ("arch_available", "ifcopenshell_version", "make_functions")}
            await check_ba1(mcp, results, base)
            await specialist_parts(mcp)
            results["specialist_parts"] = "fence, pipe, connector, truss, rebar, structural system, panel cut/sheet"
        # 2. bim tools without the opt-in cannot be called (not registered)
        async with ops.mcp_session(ROOT / "src") as host:
            await host.ok("connect", port=PORT)
            response = await host.call("bim_inspect", doc_name="Nothing")
            assert gate_client.rejected_by_schema(response), response
        results["success"] = True
    finally:
        gui.kill()
    return results


async def check_ba1(mcp, results, base):
    created = await mcp.read("create_document", name="BimGate")
    doc = created["name"]
    other = (await mcp.read("create_document", name="BimForeign"))["name"]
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
            assert gate_client.rejected_by_schema(response), spec
        # solid and edge-path object bases
        box_solid = await mcp.read("part_box", doc_name=doc, name="BaseBox", length=1000, width=300, height=2000)
        solid, _ = await mcp.data("bim_create_wall", doc_name=doc, name="SolidWall", spec={"base": {"kind": "object", "name": box_solid["name"]}})
        close(solid["quantities"]["volume_mm3"], 6e8)
        face = await mcp.read("part_box", doc_name=doc, name="NotAWall", length=10, width=10, height=10)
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
        # 14b-1: structure elements (B13), openings (B12) and hosting (B23) with BA1 values, wall walls[2] runs in -X
        column, _ = await mcp.data("bim_create_structure_element", doc_name=doc, kind="column", length=300, width=300, height=3000,
                                   position=[500, 500, 0], name="Column", level=level0["name"])
        close(column["quantities"]["volume_mm3"], 2.7e8)
        assert column["ifc_type"] == "Column" and column["level"]["object"] == level0["name"]
        slab, _ = await mcp.data("bim_create_structure_element", doc_name=doc, kind="slab", length=6000, width=4000, height=300,
                                 position=[3000, 2000, -300], name="Slab")
        close(slab["quantities"]["volume_mm3"], 7.2e9)
        assert (await mcp.failure("bim_create_structure_element", doc_name=doc, kind="column", length=1, width=1, height=1,
                                  level=building["name"]))["code"] == "invalid_arguments"
        target = walls[2]["name"]
        window, _ = await mcp.data("bim_create_opening", doc_name=doc, host=target, preset="Open 1-pane", width=1000, height=1200,
                                   offset=1000, sill=800, name="Window")
        close(window["void_volume_mm3"], 1000 * 1200 * 200)
        assert window["kind"] == "window" and window["level"]["object"] == level0["name"]
        door, _ = await mcp.data("bim_create_opening", doc_name=doc, host=target, preset="Simple door", width=900, height=2100, offset=3000, name="Door")
        close(door["void_volume_mm3"], 900 * 2100 * 200)
        assert door["ifc_type"] == "Door"
        host_volume = (await mcp.data("bim_inspect", doc_name=doc, obj_name=target))[0]
        close(host_volume["quantities"]["volume_mm3"], 6000 * 200 * 2800 - 2.4e8 - 3.78e8)
        assert len(host_volume["openings"]) == 2
        for arguments, code in [(dict(host=target, preset="Fixed", width=1000, height=1000, offset=5500), "invalid_arguments"),
                                (dict(host=target, preset="Bogus", width=1, height=1, offset=0), "invalid_arguments"),
                                (dict(host=column["name"], preset="Fixed", width=1, height=1, offset=0), "invalid_arguments"),
                                (dict(host="Missing", preset="Fixed", width=1, height=1, offset=0), "object_not_found")]:
            assert (await mcp.failure("bim_create_opening", doc_name=doc, **arguments))["code"] == code, arguments
        freed, _ = await mcp.data("bim_set_hosting", doc_name=doc, obj_name=window["name"])
        assert freed["hosts"] == [] and abs(freed["host_volume_mm3"][target]["after"] - freed["host_volume_mm3"][target]["before"] - 2.4e8) < 1
        back, _ = await mcp.data("bim_set_hosting", doc_name=doc, obj_name=window["name"], host=target)
        assert back["hosts"][0]["object"] == target
        assert (await mcp.failure("bim_set_hosting", doc_name=doc, obj_name=walls[1]["name"], host=target))["code"] == "invalid_arguments"
        assert (await mcp.failure("bim_set_hosting", doc_name=doc, obj_name=window["name"], host=walls[3]["name"]))["code"] == "invalid_geometry"
        await mcp.ok("undo", doc_name=doc)  # undo the re-attach
        assert (await mcp.data("bim_inspect", doc_name=doc, obj_name=window["name"]))[0]["hosts"] == []
        await mcp.ok("redo", doc_name=doc)
        assert (await mcp.data("bim_inspect", doc_name=doc, obj_name=window["name"]))[0]["hosts"][0]["object"] == target
        # 14b-2: roof (B14), stairs (B15), axes (B03) with BA1-style values
        rect, _ = await mcp.data("draft_create_element", doc_name=doc, spec={"kind": "rectangle", "length": 6000, "width": 4000}, name="RoofProfile")
        open_line, _ = await mcp.data("draft_create_element", doc_name=doc, spec={"kind": "line", "points": [[0, 0, 0], [1000, 0, 0]]}, name="OpenProfile")
        roof, _ = await mcp.data("bim_create_roof", doc_name=doc, base=rect["name"], angle=30, run=2000, thickness=200, name="Roof")
        close(roof["rise_expected_mm"], 2000 * math.tan(math.radians(30)), 1e-6)
        close(roof["roof_height_mm"], roof["rise_expected_mm"] + 200 / math.cos(math.radians(30)), 0.01)
        assert roof["kind"] == "roof" and roof["quantities"]["volume_mm3"] > 0
        assert (await mcp.failure("bim_create_roof", doc_name=doc, base=open_line["name"], angle=30, run=1000, thickness=100))["code"] == "invalid_arguments"
        stairs, _ = await mcp.data("bim_create_stairs", doc_name=doc, length=4000, width=1000, height=3000, steps=17,
                                   position=[0, 6000, 0], name="Stairs", level=level0["name"])
        close(stairs["riser_height_mm"], 3000 / 17, 1e-6)
        close(stairs["tread_depth_mm"], 250, 1e-6)
        assert stairs["matches_level_height"] is True and stairs["level"]["object"] == level0["name"]
        wrong, _ = await mcp.data("bim_create_stairs", doc_name=doc, length=4000, width=1000, height=2500, steps=14, name="Stairs2", level=level0["name"])
        assert wrong["matches_level_height"] is False and any("level height" in text for text in wrong["warnings"])
        axes, _ = await mcp.data("bim_create_axes", doc_name=doc, positions=[0, 3000, 6000, 9000], length=5000, name="Axes")
        assert [line["position_mm"] for line in axes["lines"]] == [0, 3000, 6000, 9000] and axes["kind"] == "axis"
        assert (await mcp.failure("bim_create_axes", doc_name=doc, positions=[3000, 0], length=5000))["code"] == "invalid_arguments"
        axis_wall, _ = await mcp.data("bim_create_wall", doc_name=doc, name="AxisWall", spec={
            "base": {"kind": "points", "points": [axes["lines"][1]["start_mm"], axes["lines"][1]["end_mm"]]}, "width": 200, "height": 2800})
        close(axis_wall["quantities"]["bbox_mm"]["min"][0], 2900, 1e-6)
        batch, _ = await mcp.data("execute_batch", steps=[
            {"id": "ax", "operation": "bim_create_axes", "doc_name": doc, "arguments": {"positions": [0.0, 2000.0], "length": 3000.0, "name": "BatchAxes"}},
            {"id": "st", "operation": "bim_create_stairs", "doc_name": doc,
             "arguments": {"length": 3000.0, "width": 900.0, "height": 2800.0, "steps": 16, "name": "BatchStairs"}}])
        assert batch["status"] == "succeeded", batch
        listing = (await mcp.data("bim_inspect", doc_name=doc))[0]
        assert {"roof", "stairs", "axis"} <= {item["kind"] for item in listing["objects"]}, listing
        # 14b rest: per-edge roof, U-turn stairs, axis system, grid
        gable, _ = await mcp.data("bim_create_roof", doc_name=doc, base=rect["name"], thickness=200, name="Gable", edges=[
            {"angle": 30, "run": 2000}, {"angle": 90}, {"angle": 30, "run": 2000}, {"angle": 90}])
        close(gable["rise_expected_mm"], 2000 * math.tan(math.radians(30)), 1e-6)
        close(gable["roof_height_mm"], gable["rise_expected_mm"] + 200 / math.cos(math.radians(30)), 0.01)
        assert (await mcp.failure("bim_create_roof", doc_name=doc, base=rect["name"], thickness=200, edges=[{"angle": 30, "run": 1000}] * 3))["code"] == "invalid_arguments"
        assert (await mcp.failure("bim_create_roof", doc_name=doc, base=rect["name"], thickness=200))["code"] == "invalid_arguments"
        turn, _ = await mcp.data("bim_create_stairs", doc_name=doc, length=4000, width=1000, height=3000, steps=17,
                                 flight="HalfTurnLeft", landing="At center", position=[0, 12000, 0], name="UStairs")
        close(turn["riser_height_mm"], 3000 / 17, 1e-6)
        close(turn["quantities"]["bbox_mm"]["max"][1] - turn["quantities"]["bbox_mm"]["min"][1], 2000, 1.0)
        assert (await mcp.failure("bim_create_stairs", doc_name=doc, length=4000, width=1000, height=3000, steps=17,
                                  flight="HalfTurnLeft"))["code"] == "invalid_arguments"
        system, _ = await mcp.data("bim_create_axis_system", doc_name=doc, axes=[axes["name"]], name="AxisSystem")
        assert system["kind"] == "axis_system" and system["axes"][0]["object"] == axes["name"]
        assert (await mcp.failure("bim_create_axis_system", doc_name=doc, axes=[rect["name"]]))["code"] == "invalid_arguments"
        grid, _ = await mcp.data("bim_create_grid", doc_name=doc, width=8000, height=6000, rows=3, columns=4, position=[1000, 2000, 0])
        close(grid["bbox_mm"]["max"][0] - grid["bbox_mm"]["min"][0], 8000, 1e-6)
        close(grid["bbox_mm"]["max"][1] - grid["bbox_mm"]["min"][1], 6000, 1e-6)
        uneven, _ = await mcp.data("bim_create_grid", doc_name=doc, width=8000, height=6000, rows=3, columns=4,
                                   column_sizes=[1000, 2000, 3000, 2000], row_sizes=[3000, 2000, 1000], name="Uneven")
        assert uneven["x_lines_mm"] == [0.0, 1000.0, 3000.0, 6000.0, 8000.0], uneven
        assert (await mcp.failure("bim_create_grid", doc_name=doc, width=8000, height=6000, rows=3, columns=4,
                                  column_sizes=[1000, 2000, 3000, 1000]))["code"] == "invalid_arguments"
        # 14c-1: edit (B11), IFC (B22), material (B21), quantities (B30)
        edit_target = walls[3]["name"]
        before_edit = (await mcp.data("bim_inspect", doc_name=doc, obj_name=edit_target))[0]["quantities"]["volume_mm3"]
        edited, _ = await mcp.data("bim_edit_element", doc_name=doc, obj_name=edit_target, changes={"height": 3000})
        close(edited["volume_before_mm3"], before_edit)
        close(edited["volume_after_mm3"], before_edit * 3000 / 2800, 2.0)
        await mcp.ok("undo", doc_name=doc)
        close((await mcp.data("bim_inspect", doc_name=doc, obj_name=edit_target))[0]["quantities"]["volume_mm3"], before_edit)
        await mcp.ok("redo", doc_name=doc)
        assert (await mcp.failure("bim_edit_element", doc_name=doc, obj_name=edit_target, changes={"length": 100}))["code"] == "invalid_arguments"
        assert (await mcp.failure("bim_edit_element", doc_name=doc, obj_name=building["name"], changes={"height": 100}))["code"] == "unsupported_feature"
        level_edit, _ = await mcp.data("bim_edit_element", doc_name=doc, obj_name=level1["name"], changes={"height": 3100})
        assert level_edit["height_mm"] == 3100 and level_edit["changed"] == ["height"], level_edit
        await mcp.data("bim_edit_element", doc_name=doc, obj_name=level1["name"], changes={"height": 3000})
        ifc, _ = await mcp.data("bim_set_ifc", doc_name=doc, obj_name=edit_target, ifc_type="Wall Standard Case",
                                properties=[{"pset": "Pset_WallCommon", "name": "FireRating", "type": "IfcLabel", "value": "F30"}])
        assert ifc["ifc_type"] == "Wall Standard Case" and ifc["properties"][0]["value"] == "F30", ifc
        failure = await mcp.failure("bim_set_ifc", doc_name=doc, obj_name=edit_target, ifc_type="Bogus")
        assert failure["code"] == "invalid_arguments" and "choices" in failure["message"], failure
        material, _ = await mcp.data("bim_set_material", doc_name=doc, obj_name=edit_target, name="Concrete", color=[0.6, 0.6, 0.6], density="2400 kg/m^3")
        assert material["material"]["label"] == "Concrete"
        assert (await mcp.failure("bim_set_material", doc_name=doc, obj_name=edit_target,
                                  layers=[{"name": "Brick", "thickness": 100}, {"name": "Insulation", "thickness": 50}]))["code"] == "invalid_arguments"
        layered, _ = await mcp.data("bim_set_material", doc_name=doc, obj_name=edit_target,
                                    layers=[{"name": "Brick", "thickness": 150}, {"name": "Insulation", "thickness": 50}])
        assert layered["material"]["total_thickness_mm"] == 200 and layered["solids"] == 2, layered
        close(layered["volume_after_mm3"], layered["volume_before_mm3"], 2.0)
        report, _ = await mcp.data("bim_quantities", doc_name=doc, obj_name=building["name"])
        single_sum = 0.0
        for row in report["elements"]:
            single_sum += row["volume_mm3"] if row["kind"] == "wall" else 0.0
        if not report["truncated"]:
            close(report["totals"]["wall"]["volume_mm3"], single_sum, 2.0)
        assert report["totals"]["wall"]["count"] >= 4 and report["totals"]["wall"]["length_mm"] > 0, report
        assert (await mcp.data("bim_quantities", doc_name=doc, obj_name=column["name"]))[0]["element_count"] == 1
        # 14c-2: space (B20), schedule (B31), section plane (B32), deletion preview (B24) on the BA1 walls
        corners = [[20000, 0, 0], [26000, 0, 0], [26000, 4000, 0], [20000, 4000, 0]]
        ring = []
        for index in range(4):
            made, _ = await mcp.data("bim_create_wall", doc_name=doc, name=f"RoomWall{index}", spec={
                "base": {"kind": "points", "points": [corners[index], corners[(index + 1) % 4]]}, "width": 200, "height": 2800,
                "level": level0["name"]})
            ring.append(made["name"])
        room, _ = await mcp.data("bim_create_space", doc_name=doc, walls=ring, name="Room", level=level0["name"])
        close(room["area_mm2"], 5800 * 3800)
        close(room["area_m2"], 22.04, 1e-6)
        open_ring = await mcp.failure("bim_create_space", doc_name=doc, walls=ring[:3])
        assert open_ring["code"] == "invalid_geometry", open_ring
        schedule, _ = await mcp.data("bim_create_schedule", doc_name=doc, name="WallSchedule", rows=[
            {"label": "Walls", "quantity": "count", "objects": [level0["name"]], "kind": "wall"},
            {"label": "Volume", "quantity": "volume", "objects": ring},
            {"label": "Length", "quantity": "length", "objects": ring}])
        filtered, _ = await mcp.data("bim_create_schedule", doc_name=doc, name="IfcSchedule", rows=[
            {"label": "IfcWalls", "quantity": "count", "objects": ring, "ifc_type": "Wall"}])
        assert filtered["rows"][0]["value"] == 4, filtered
        rows = {row["label"]: row["value"] for row in schedule["rows"]}
        assert rows["Walls"] >= 4 and rows["Length"] > 0 and rows["Volume"] > 0, rows
        sheet = await mcp.data("read_spreadsheet", doc_name=doc, obj_name=schedule["sheet"]["object"], cell_range="A1:C4")
        assert "Volume" in json.dumps(sheet[0]), sheet
        section, _ = await mcp.data("bim_create_section_plane", doc_name=doc, plane="yz", offset=23000, objects=ring)
        cut = [item for item in section["regions"] if item["kind"] == "wall"]
        assert len(cut) == 2 and all(abs(item["extent_mm"][1] - 200) < 1e-6 for item in cut), section
        assert (await mcp.failure("bim_create_section_plane", doc_name=doc, plane="xz", offset=50000, objects=ring))["code"] == "invalid_arguments"
        # B32 section view on a TechDraw page (GUI session renders the Arch drawing)
        page, _ = await mcp.data("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg")
        view, _ = await mcp.data("bim_create_section_view", doc_name=doc, page=page["name"], section_plane=section["name"], scale=0.02)
        assert view["kind"] == "section_view" and view["path_count"] > 0 and view["extent_mm"][0] > 0, view
        assert (await mcp.failure("bim_create_section_view", doc_name=doc, page=ring[0], section_plane=section["name"]))["code"] == "invalid_arguments"
        assert (await mcp.failure("bim_create_section_view", doc_name=doc, page=page["name"], section_plane=ring[0]))["code"] == "invalid_arguments"
        preview, _ = await mcp.data("preview_delete", doc_name=doc, obj_names=[ring[0]])
        previewed = {item["object"] for item in preview["references"]}
        assert ring[0] in previewed and level0["name"] not in previewed and ring[1] not in previewed, previewed
        # 14d: IFC4 export (B40), inspection (B41), NativeIFC import (B42), roundtrip (B43) of the BA1 building
        ifc_path = str(base / "ba1.ifc")
        exported, _ = await mcp.data("bim_export_ifc", doc_name=doc, objects=[building["name"]], path=ifc_path)
        assert exported["schema"] == "IFC4" and exported["verified"] is True, exported
        assert exported["element_types"].get("IfcWall", 0) >= 4 and exported["spatial_structure"][0]["type"] == "IfcProject", exported
        assert abs(exported["total_volume_mm3"] - exported["model_volume_mm3"]) <= 0.005 * exported["model_volume_mm3"], exported
        assert (await mcp.failure("bim_export_ifc", doc_name=doc, objects=[building["name"]], path=ifc_path))["code"] == "file_exists"
        assert (await mcp.failure("bim_export_ifc", doc_name=doc, objects=[building["name"]], path="relative.ifc"))["code"] == "invalid_arguments"
        inspected, _ = await mcp.data("bim_inspect_ifc", path=ifc_path)
        assert inspected["schema"] == "IFC4" and inspected["element_types"] == exported["element_types"], inspected
        close(inspected["total_volume_mm3"], exported["total_volume_mm3"], 1.0)
        bad_file = base / "bad.ifc"
        bad_file.write_text("not an ifc file")
        assert (await mcp.failure("bim_inspect_ifc", path=str(bad_file)))["code"] == "invalid_ifc"
        await mcp.read("create_document", name="IfcRoundtrip")
        imported, _ = await mcp.data("bim_import_ifc", doc_name="IfcRoundtrip", path=ifc_path)
        assert imported["verified"] is True and imported["losses"], imported
        close(imported["volume_mm3"], inspected["total_volume_mm3"], 0.005 * inspected["total_volume_mm3"])
        assert (await mcp.failure("bim_import_ifc", doc_name="IfcRoundtrip", path=str(bad_file)))["code"] == "invalid_ifc"
        results["ifc"] = {"elements": exported["element_count"], "volume_mm3": exported["total_volume_mm3"]}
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
        _names_before = await object_names(mcp, doc)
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
        payload = gate_client.envelope(rolled)
        assert payload["status"] == "error" and payload["data"]["status"] == "rolled_back", payload
        assert [step["status"] for step in payload["data"]["steps"]] == ["rolled_back", "failed"]
        assert await object_names(mcp, doc) == names_mid
        foreign_before = await object_names(mcp, other)
        partial = gate_client.envelope(await mcp.call("execute_batch", atomic=False, steps=[
            {"id": "a", "operation": "bim_create_wall", "doc_name": doc, "arguments": fine},
            {"id": "b", "operation": "bim_create_wall", "doc_name": other, "arguments": broken}]))
        assert partial["data"]["status"] == "partial", partial
        assert await object_names(mcp, other) == foreign_before
        assert len(await object_names(mcp, doc)) > len(names_mid)
        preview, _ = await mcp.data("execute_batch", steps=ok_steps[:1], preview=True)
        assert preview["status"] == "preview"
        # save, close, reopen, inspect, second edit
        path = str(Path(base) / "bim_gate.FCStd")
        await mcp.data("save_document_safe", doc_name=doc, path=path)
        await mcp.data("close_document_safe", doc_name=doc)
        reopened = await mcp.read("open_document", path=path)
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
