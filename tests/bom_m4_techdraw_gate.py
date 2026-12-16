"""BOM gate M4a over the real MCP stdio transport: native TechDraw table bound to an Assembly bill of materials.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and MCP host
processes with different toolsets. The user's FreeCAD session is never touched; only the GUI started here is
terminated, by its own PID. No execute_python anywhere: the reference task is built from structured tools only.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\bom_m4_techdraw_gate.py [--port 9984]
Design and criteria: docs/BOM.md (M4: TechDraw-Stueckliste, M4a table).
"""

import asyncio
import json
import math
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import stage12c_operations as ops  # noqa: E402  (shared isolated-GUI and MCP client helpers)

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9984
TABLE_TOOL = "techdraw_create_bom_table"
BALLOON_TOOLS = ("techdraw_create_balloons", "techdraw_update_bom_annotations")
SPECIAL = 'Ä,"x" <y>'


async def tool_names(host):
    return [tool.name for tool in (await host.session.list_tools()).tools]


def svg_rect_box(path):
    """Paper rectangle (x0, y0, x1, y1 in mm, Y up, A3 height 297) of all <rect> cells in a TechDraw SVG export."""
    box = [math.inf, math.inf, -math.inf, -math.inf]

    def walk(element, matrix):
        transform = element.attrib.get("transform")
        if transform:
            a, b, c, d, e, f = (float(value) for value in re.findall(r"[-0-9.eE]+", transform))
            A, B, C, D, E, F = matrix
            matrix = (A * a + C * b, B * a + D * b, A * c + C * d, B * c + D * d, A * e + C * f + E, B * e + D * f + F)
        if element.tag.endswith("}rect"):
            x0, y0 = float(element.attrib["x"]), float(element.attrib["y"])
            for px, py in ((x0, y0), (x0 + float(element.attrib["width"]), y0 + float(element.attrib["height"]))):
                sx, sy = matrix[0] * px + matrix[2] * py + matrix[4], matrix[1] * px + matrix[3] * py + matrix[5]
                box[0], box[1], box[2], box[3] = min(box[0], sx), min(box[1], sy), max(box[2], sx), max(box[3], sy)
        for child in element:
            walk(child, matrix)

    walk(ElementTree.parse(path).getroot(), (1, 0, 0, 1, 0, 0))
    return box[0] / 10, 297 - box[3] / 10, box[2] / 10, 297 - box[1] / 10


async def gate(base):
    gui = ops.Gui("bomtable", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        # toolsets: the table tool belongs to the default techdraw set, not to core
        async with ops.mcp_session(ROOT / "src") as host:
            names = await tool_names(host)
            assert len(names) == 209 and TABLE_TOOL in names and set(BALLOON_TOOLS) <= set(names), len(names)
            results["default_tools"] = len(names)
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="core") as host:
            core = await tool_names(host)
            assert TABLE_TOOL not in core and not set(BALLOON_TOOLS) & set(core)
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="techdraw") as host:
            draw = await tool_names(host)
            assert TABLE_TOOL in draw and set(BALLOON_TOOLS) <= set(draw)
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            assert capabilities["features"]["raw_python_enabled"] is False
            assert capabilities["bridge_api_version"] == "0.11.0", capabilities["bridge_api_version"]
            await check_m4a(mcp, results, base)
            await check_m4b(mcp, results, base)
            raw = await mcp.call("execute_python", code="result = 1")
            assert raw.is_error, raw
        results["success"] = True
    finally:
        gui.kill()
    return results


async def check_m4a(mcp, results, base):
    doc = json.loads(await mcp.text("create_document", name="BomTableGate"))["name"]
    reopened = None
    directory = Path(base) / "out"
    directory.mkdir()
    try:
        parts = {}
        for index, (name, number) in enumerate((("Plate", "PN-PLATE"), ("Bolt", SPECIAL), ("Washer", "PN-WASH"))):
            parts[name] = json.loads(await mcp.text("part_box", length=10 + index, width=10, height=5, name=name, doc_name=doc))["name"]
            await mcp.data("add_properties", doc_name=doc, obj_name=parts[name],
                           properties=[{"name": "PartNumber", "type": "string", "group": "Procurement"}])
            await mcp.data("set_properties", doc_name=doc, obj_name=parts[name], values={"PartNumber": number})
        assembly, _ = await mcp.data("assembly_create", doc_name=doc, name="Vise")
        for index, (label, source) in enumerate((("P1", "Plate"), ("B1", "Bolt"), ("B2", "Bolt"))):
            await mcp.data("assembly_add_component", doc_name=doc, assembly_name=assembly["name"], source_document=doc,
                           source_object=parts[source], name=label, position=[40 * index, 0, 0])
        sub, _ = await mcp.data("assembly_create", doc_name=doc, name="Fasteners")
        await mcp.data("assembly_add_component", doc_name=doc, assembly_name=sub["name"], source_document=doc,
                       source_object=parts["Washer"], name="W1")
        await mcp.data("assembly_add_component", doc_name=doc, assembly_name=assembly["name"], source_document=doc,
                       source_object=sub["name"], name="SubL", position=[200, 0, 0])
        bom, _ = await mcp.data("assembly_create_bom", doc_name=doc, name="ViseBOM", assembly_name=assembly["name"],
                                columns=["Index", "Name", "Quantity", ".PartNumber"])
        expected, _ = await mcp.data("assembly_get_bom", doc_name=doc, bom_name=bom["name"])
        page, _ = await mcp.data("techdraw_create_page", doc_name=doc, template="ISO/A3_Landscape_TD.svg")
        await mcp.data("techdraw_create_view", doc_name=doc, page_name=page["name"], source_names=[parts["Plate"]],
                       direction=[0, 0, 1], x=80, y=200)

        # 1. table equals the BOM; printed size and center from the GUI export
        table, response = await mcp.data(TABLE_TOOL, doc_name=doc, page_name=page["name"], bom_name=bom["name"], x=300, y=200)
        assert table["is_bom"] and table["refreshed"] and table["header"] == expected["columns"], table
        assert (table["rows"], table["columns"]) == (expected["total_rows"] + 1, 4), table
        assert abs(table["size_mm"][1] - 7 * table["rows"]) < 1e-6 and abs(table["size_mm"][0] - 4 * 7 * 100 / 30) < 1e-6, table
        inspected, _ = await mcp.data("techdraw_inspect_page", doc_name=doc, page_name=page["name"])
        assert [item["name"] for item in inspected["tables"]] == [table["name"]], inspected["tables"]
        svg = directory / "page.svg"
        await mcp.data("techdraw_export_page", doc_name=doc, page_name=page["name"], path=str(svg), format="svg")
        x0, y0, x1, y1 = svg_rect_box(svg)
        assert abs((x1 - x0) - table["size_mm"][0]) < 0.5 and abs((y1 - y0) - table["size_mm"][1]) < 0.5, (x0, y0, x1, y1)
        assert abs((x0 + x1) / 2 - 300) < 0.5 and abs((y0 + y1) / 2 - 200) < 0.5, (x0, y0, x1, y1)
        pdf = directory / "page.pdf"
        await mcp.data("techdraw_export_page", doc_name=doc, page_name=page["name"], path=str(pdf), format="pdf")
        assert pdf.read_bytes().startswith(b"%PDF-")
        results["table"] = {"rows": table["rows"], "size_mm": [round(v, 2) for v in table["size_mm"]],
                            "export_center_mm": [round((x0 + x1) / 2, 2), round((y0 + y1) / 2, 2)]}

        # 2. undo/redo: one step
        await mcp.ok("undo", doc_name=doc)
        inspected, _ = await mcp.data("techdraw_inspect_page", doc_name=doc, page_name=page["name"])
        assert inspected["tables"] == [], inspected["tables"]
        await mcp.ok("redo", doc_name=doc)
        inspected, _ = await mcp.data("techdraw_inspect_page", doc_name=doc, page_name=page["name"])
        assert [item["name"] for item in inspected["tables"]] == [table["name"]]

        # 3. refresh: an edit appears in a new table only with refresh (default), not with refresh=false
        await mcp.data("set_properties", doc_name=doc, obj_name=parts["Plate"], values={"PartNumber": "PN-PLATE-2"})
        stale, _ = await mcp.data(TABLE_TOOL, doc_name=doc, page_name=page["name"], bom_name=bom["name"], x=300, y=120,
                                  refresh=False, name="Stale")
        assert stale["refreshed"] is False
        latest, _ = await mcp.data("assembly_get_bom", doc_name=doc, bom_name=bom["name"])
        assert "PN-PLATE-2" in json.dumps(latest["rows"]), latest
        ranged, _ = await mcp.data(TABLE_TOOL, doc_name=doc, page_name=page["name"], bom_name=bom["name"], x=300, y=60,
                                   cell_range="A1:C3", row_height=5, text_size=2.5, name="Ranged")
        assert (ranged["rows"], ranged["columns"], ranged["header"]) == (3, 3, ["Index", "Name", "Quantity"]), ranged

        # 4. errors: structured, nothing created
        before = (await mcp.data("inspect_document", doc_name=doc))[0]["objects"]
        empty = (await mcp.data("create_spreadsheet", doc_name=doc, name="Empty"))[0]["name"]
        for arguments, code in ((dict(x=5, y=150), "layout_out_of_paper"), (dict(x=200, y=250, row_height=30), "layout_out_of_paper"),
                                (dict(x=200, y=150, cell_range="A1:A201"), "limit_exceeded"),
                                (dict(x=200, y=150, cell_range="B2:A1"), "invalid_arguments"),
                                (dict(x=200, y=150, text_size=6.4), "invalid_arguments"),
                                (dict(x=200, y=150, bom_name=parts["Plate"]), "invalid_arguments"),
                                (dict(x=200, y=150, bom_name=empty), "empty_bom")):
            arguments = dict(dict(doc_name=doc, page_name=page["name"], bom_name=bom["name"]), **arguments)
            error = await mcp.failure(TABLE_TOOL, **arguments)
            assert error["code"] == code, (arguments, error)
        for arguments in (dict(cell_range="A1"), dict(row_height=40), dict(refresh="yes")):
            response = await mcp.call(TABLE_TOOL, doc_name=doc, page_name=page["name"], bom_name=bom["name"], x=200, y=150, **arguments)
            assert response.is_error or response.structured_content["status"] == "error", arguments
        after = (await mcp.data("inspect_document", doc_name=doc))[0]["objects"]
        assert len(after) == len(before) + 1, (len(before), len(after))  # only the empty spreadsheet

        # 5. layout edit and reopen
        moved, _ = await mcp.data("techdraw_set_layout", doc_name=doc, page_name=page["name"], view_name=table["name"], x=310, y=205)
        assert next(item for item in moved["tables"] if item["name"] == table["name"])["position_mm"] == [310.0, 205.0]
        path = str(Path(base) / "bom_table_gate.FCStd")
        await mcp.data("save_document_safe", doc_name=doc, path=path)
        await mcp.data("close_document_safe", doc_name=doc)
        doc = None
        reopened = json.loads(await mcp.text("open_document", path=path))["name"]
        updated, _ = await mcp.data("techdraw_update_page", doc_name=reopened, page_name=page["name"])
        names = sorted(item["name"] for item in updated["tables"])
        assert names == sorted([table["name"], stale["name"], ranged["name"]]), names
        restored = next(item for item in updated["tables"] if item["name"] == table["name"])
        assert restored["source"]["object"] == bom["name"] and restored["position_mm"] == [310.0, 205.0], restored
        results["m4a"] = {"checks": "toolsets, table=BOM, export size/center, pdf, undo/redo, refresh, errors, layout, reopen"}
    finally:
        for name in (doc, reopened):
            if name:
                await mcp.call("close_document_safe", doc_name=name, discard_changes=True)


def svg_dots_and_bubbles(path):
    """(kind, x, y) of leader dots (~1.75 mm) and circular bubbles (8-13.6 mm) in a TechDraw SVG export; paper mm, Y up."""
    found = []

    def walk(element, matrix):
        transform = element.attrib.get("transform")
        if transform:
            a, b, c, d, e, f = (float(v) for v in re.findall(r"[-0-9.eE]+", transform))
            A, B, C, D, E, F = matrix
            matrix = (A * a + C * b, B * a + D * b, A * c + C * d, B * c + D * d, A * e + C * f + E, B * e + D * f + F)
        if element.tag.endswith("}path") and "d" in element.attrib:
            numbers = [float(v) for v in re.findall(r"[-0-9.eE]+", element.attrib["d"])]
            points = [((matrix[0] * x + matrix[2] * y + matrix[4]) / 10, 297 - (matrix[1] * x + matrix[3] * y + matrix[5]) / 10)
                      for x, y in zip(numbers[0::2], numbers[1::2])]
            xs, ys = [q[0] for q in points], [q[1] for q in points]
            width, height = max(xs) - min(xs), max(ys) - min(ys)
            if abs(width - height) < 0.3 and len(points) >= 4:
                kind = "dot" if 1.5 < width < 2.6 else "bubble" if 8.0 < width < 13.6 else None
                if kind:
                    found.append((kind, (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2))
        for child in element:
            walk(child, matrix)

    walk(ElementTree.parse(path).getroot(), (1, 0, 0, 1, 0, 0))
    return found


async def check_m4b(mcp, results, base):
    doc = json.loads(await mcp.text("create_document", name="BalloonGate"))["name"]
    directory = Path(base) / "balloons"
    directory.mkdir()
    try:
        parts = {}
        for name, dims in (("Plate", (60, 10, 10)), ("Bolt", (10, 10, 20))):
            parts[name] = json.loads(await mcp.text("part_box", length=dims[0], width=dims[1], height=dims[2], name=name, doc_name=doc))["name"]
        assembly, _ = await mcp.data("assembly_create", doc_name=doc, name="Vise")
        for label, source, x in (("P1", "Plate", 0), ("B1", "Bolt", 80), ("B2", "Bolt", 110)):
            await mcp.data("assembly_add_component", doc_name=doc, assembly_name=assembly["name"], source_document=doc,
                           source_object=parts[source], name=label, position=[x, 0, 0])
        sub, _ = await mcp.data("assembly_create", doc_name=doc, name="Pack")
        await mcp.data("assembly_add_component", doc_name=doc, assembly_name=sub["name"], source_document=doc,
                       source_object=parts["Bolt"], name="PB", position=[5, 0, 0])
        await mcp.data("assembly_add_component", doc_name=doc, assembly_name=assembly["name"], source_document=doc,
                       source_object=sub["name"], name="SubP", position=[0, 30, 0])
        bom, _ = await mcp.data("assembly_create_bom", doc_name=doc, name="ViseBOM", assembly_name=assembly["name"],
                                columns=["Index", "Name", "Quantity"])
        page, _ = await mcp.data("techdraw_create_page", doc_name=doc, template="ISO/A3_Landscape_TD.svg")
        await mcp.data("techdraw_create_view", doc_name=doc, page_name=page["name"], source_names=[assembly["name"]],
                       direction=[0, -1, 0], x=150, y=150, name="Front")
        # level detail: the nested row is anchored inside the sub-assembly (Pack at y=30, bolt at x=5 -> global x 5..15, z 0..20)
        detail, _ = await mcp.data("techdraw_create_balloons", doc_name=doc, page_name=page["name"], view_name="Front",
                                   bom_name=bom["name"], level="detail", name="Detail")
        indices = sorted(item["index"] for item in detail["balloons"])
        assert indices[0] == "1" and any("." in i for i in indices), indices
        assert not detail["unmatched"] and not detail["skipped_nested"], detail
        await mcp.ok("undo", doc_name=doc)
        balloons, _ = await mcp.data("techdraw_create_balloons", doc_name=doc, page_name=page["name"], view_name="Front", bom_name=bom["name"])
        assert sorted(item["index"] for item in balloons["balloons"]) == ["1", "2", "3"], balloons
        assert not balloons["unmatched"] and not balloons["unplaced"], balloons
        # bounding-box centers in the front view (x right, z up): the assembly bbox center is (60, 10) at paper (150, 150)
        centers = {"1": (30, 5), "2": (85, 10), "3": (10, 10)}
        for item in balloons["balloons"]:
            expected = (150 + centers[item["index"]][0] - 60, 150 + centers[item["index"]][1] - 10)
            assert abs(item["anchor_mm"][0] - expected[0]) < 1e-6 and abs(item["anchor_mm"][1] - expected[1]) < 1e-6, (item, expected)
        svg = directory / "balloons.svg"
        await mcp.data("techdraw_export_page", doc_name=doc, page_name=page["name"], path=str(svg), format="svg")
        drawn = svg_dots_and_bubbles(svg)
        for item in balloons["balloons"]:
            dots = [q for q in drawn if q[0] == "dot" and math.hypot(q[1] - item["anchor_mm"][0], q[2] - item["anchor_mm"][1]) < 0.35]
            discs = [q for q in drawn if q[0] == "bubble" and math.hypot(q[1] - item["bubble_mm"][0], q[2] - item["bubble_mm"][1]) < 0.35]
            assert (len(dots), len(discs)) == (1, 1), (item, drawn)
        # errors leave nothing behind; one undo removes all balloons
        for code, arguments in (("balloon_exists", {}), ("invalid_arguments", {"items": ["7"]})):
            error = await mcp.failure("techdraw_create_balloons", doc_name=doc, page_name=page["name"], view_name="Front",
                                      bom_name=bom["name"], **arguments)
            assert error["code"] == code, error
        await mcp.ok("undo", doc_name=doc)
        after_undo, _ = await mcp.data("techdraw_update_page", doc_name=doc, page_name=page["name"])
        assert after_undo["balloons"] == [], after_undo["balloons"]
        await mcp.ok("redo", doc_name=doc)
        again, _ = await mcp.data("techdraw_update_page", doc_name=doc, page_name=page["name"])
        assert len(again["balloons"]) == 3, again["balloons"]
        # the model changes: anchors follow, bubbles stay
        await mcp.data("assembly_set_component_pose", doc_name=doc, assembly_name=assembly["name"], component_name="B1",
                       position=[90, 0, 0], rotation=[0, 0, 0])
        before = {item["index"]: item for item in again["balloons"]}
        update, _ = await mcp.data("techdraw_update_bom_annotations", doc_name=doc, page_name=page["name"], bom_name=bom["name"])
        assert update["orphaned"] == [] and {item["index"]: item["moved"] for item in update["updated"]} == {"1": False, "2": True, "3": False}, update
        moved, _ = await mcp.data("techdraw_update_page", doc_name=doc, page_name=page["name"])
        for item in moved["balloons"]:
            assert item["bubble_mm"] == before[item["index"]]["bubble_mm"], item
            assert (item["anchor_mm"] != before[item["index"]]["anchor_mm"]) == (item["index"] == "2"), item
        results["m4b"] = {"checks": "toolsets, anchors vs analytic, export dots/bubbles, errors, undo/redo, update follows model"}
    finally:
        await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-bom-table-gate-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
