"""BOM gate M1/M2 over the real MCP stdio transport: custom properties and native Assembly bill of materials.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and MCP host
processes with different toolsets. The user's FreeCAD session is never touched; only the GUI started here is
terminated, by its own PID. No execute_python anywhere: the reference task is built from structured tools only.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\bom_m1_m2_gate.py [--port 9983]
Design and criteria: docs/BOM.md (M1 properties, M2 core BOM).
"""

import asyncio
import csv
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9983
NEW_TOOLS = {"add_properties", "remove_properties", "set_properties_bulk", "assembly_create_bom", "assembly_get_bom", "assembly_export_bom"}
PROCUREMENT_TOOLS = {"procurement_check_bom", "procurement_summarize_bom", "procurement_bom_to_spreadsheet"}
SPECIAL = 'Ä,"x"\nz'


async def tool_names(host):
    return [tool.name for tool in (await host.session.list_tools()).tools]


def by_name(rows, column):
    return {row[1]: row[column] for row in rows}


async def gate(base):
    gui = ops.Gui("bom", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        # 1. toolsets: the five tools are part of the default set; core alone has the property tools only
        async with ops.mcp_session(ROOT / "src") as host:
            names = await tool_names(host)
            assert len(names) == 200 and NEW_TOOLS <= set(names), (len(names), NEW_TOOLS - set(names))
            results["default_tools"] = len(names)
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,procurement") as host:
            names = await tool_names(host)
            assert len(names) == 203 and PROCUREMENT_TOOLS <= set(names), len(names)
            await host.ok("connect", port=PORT)
            await check_m3(host, results, base)
        async with ops.mcp_session(ROOT / "src") as host:
            assert not PROCUREMENT_TOOLS & set(await tool_names(host))
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="core") as host:
            names = set(await tool_names(host))
            assert {"add_properties", "remove_properties"} <= names and not names & {
                "assembly_create_bom", "assembly_get_bom", "assembly_export_bom"}, names
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            assert capabilities["features"]["raw_python_enabled"] is False
            assert capabilities["bridge_api_version"] == "0.11.0", capabilities["bridge_api_version"]
            await check_m1(mcp, results)
            await check_m2(mcp, results, base)
            raw = await mcp.call("execute_python", code="result = 1")
            assert raw.is_error, raw
        results["success"] = True
    finally:
        gui.kill()
    return results


async def check_m1(mcp, results):
    doc = json.loads(await mcp.text("create_document", name="PropGate"))["name"]
    try:
        box = json.loads(await mcp.text("part_box", length=10, width=10, height=10, name="Cube", doc_name=doc))["name"]
        definitions = [{"name": "PN", "type": "string", "group": "Procurement", "doc": "part number"},
                       {"name": "Qty", "type": "integer"}, {"name": "Cost", "type": "float"}, {"name": "Flag", "type": "bool"},
                       {"name": "State", "type": "enumeration", "choices": ["Draft", "Approved"]}]
        created, _ = await mcp.data("add_properties", doc_name=doc, obj_name=box, properties=definitions)
        assert {item["name"]: item["type"] for item in created["properties"]} == {
            "PN": "App::PropertyString", "Qty": "App::PropertyInteger", "Cost": "App::PropertyFloat",
            "Flag": "App::PropertyBool", "State": "App::PropertyEnumeration"}, created
        values = {"PN": "A-1", "Qty": 3, "Cost": 1.25, "Flag": True, "State": "Approved"}
        await mcp.data("set_properties", doc_name=doc, obj_name=box, values=values)
        read, _ = await mcp.data("get_properties", doc_name=doc, obj_name=box, properties=list(values))
        assert {item["name"]: item["value"] for item in read["properties"]} == values, read
        # errors: structured, nothing changed
        before = (await mcp.data("get_properties", doc_name=doc, obj_name=box))[0]
        for properties, code in (([{"name": "PN", "type": "string"}], "property_exists"),
                                 ([{"name": "Fresh", "type": "string"}, {"name": "PN", "type": "string"}], "property_exists")):
            error = await mcp.failure("add_properties", doc_name=doc, obj_name=box, properties=properties)
            assert error["code"] == code and error["state"] in {"unchanged", "rolled_back"}, error
        for properties in ([{"name": "1bad", "type": "string"}], [{"name": "Vec", "type": "vector"}],
                           [{"name": "En", "type": "enumeration"}], [{"name": "X", "type": "string", "code": "pass"}], []):
            response = await mcp.call("add_properties", doc_name=doc, obj_name=box, properties=properties)
            assert response.is_error or response.structured_content["status"] == "error", properties
        after = (await mcp.data("get_properties", doc_name=doc, obj_name=box))[0]
        assert [item["name"] for item in after["properties"]] == [item["name"] for item in before["properties"]]
        # undo/redo of add and remove
        await mcp.data("add_properties", doc_name=doc, obj_name=box, properties=[{"name": "Tmp", "type": "string"}])
        await mcp.ok("undo", doc_name=doc)
        error = await mcp.failure("get_properties", doc_name=doc, obj_name=box, properties=["Tmp"])
        assert error["code"] == "property_not_found", error
        await mcp.ok("redo", doc_name=doc)
        removed, _ = await mcp.data("remove_properties", doc_name=doc, obj_name=box, names=["Tmp", "Cost"])
        assert removed["removed"] == ["Tmp", "Cost"]
        for names, code in ((["Length"], "property_not_removable"), (["Qty", "Length"], "property_not_removable"),
                            (["Missing"], "property_not_found")):
            error = await mcp.failure("remove_properties", doc_name=doc, obj_name=box, names=names)
            assert error["code"] == code, error
        await mcp.ok("undo", doc_name=doc)
        restored, _ = await mcp.data("get_properties", doc_name=doc, obj_name=box, properties=["Cost"])
        assert restored["properties"][0]["value"] == 1.25
        # preset
        preset, _ = await mcp.data("add_properties", doc_name=doc, obj_name=box, preset="procurement")
        assert len(preset["properties"]) == 10 and preset["skipped"] == [], preset
        again, _ = await mcp.data("add_properties", doc_name=doc, obj_name=box, preset="procurement")
        assert again["properties"] == [] and len(again["skipped"]) == 10 and again["warnings"], again
        results["m1"] = {"types": 5, "preset": 10, "checks": "types, errors, atomic, undo/redo, remove, preset"}
    finally:
        await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)


async def check_m2(mcp, results, base):
    doc = json.loads(await mcp.text("create_document", name="BomGate"))["name"]
    reopened = None
    try:
        parts = {}
        for index, (name, number) in enumerate((("Plate", "PN-PLATE"), ("Bolt", "PN-BOLT"), ("Nut", "PN-NUT"), ("Washer", "PN-WASH"))):
            parts[name] = json.loads(await mcp.text("part_box", length=10 + index, width=10, height=5, name=name, doc_name=doc))["name"]
            await mcp.data("add_properties", doc_name=doc, obj_name=parts[name],
                           properties=[{"name": "PartNumber", "type": "string", "group": "Procurement"},
                                       {"name": "UnitCost", "type": "float", "group": "Procurement"}])
            await mcp.data("set_properties", doc_name=doc, obj_name=parts[name],
                           values={"PartNumber": number, "UnitCost": 1.5 * (index + 1)})
        assembly, _ = await mcp.data("assembly_create", doc_name=doc, name="Vise")
        for index, (label, source) in enumerate((("P1", "Plate"), ("B1", "Bolt"), ("B2", "Bolt"), ("N1", "Nut"))):
            await mcp.data("assembly_add_component", doc_name=doc, assembly_name=assembly["name"], source_document=doc,
                           source_object=parts[source], name=label, position=[40 * index, 0, 0])
        # sub-assembly as a component (add_component fix): its Washer must appear in the main BOM
        sub, _ = await mcp.data("assembly_create", doc_name=doc, name="Fasteners")
        await mcp.data("assembly_add_component", doc_name=doc, assembly_name=sub["name"], source_document=doc,
                       source_object=parts["Washer"], name="W1")
        linked, _ = await mcp.data("assembly_add_component", doc_name=doc, assembly_name=assembly["name"], source_document=doc,
                                   source_object=sub["name"], name="SubL", position=[200, 0, 0])
        assert linked["name"] == "SubL"
        inspected, _ = await mcp.data("assembly_inspect", doc_name=doc, assembly_name=assembly["name"])
        assert "SubL" in [item["name"] for item in inspected["components"]], inspected
        # errors leave nothing behind
        objects_before = (await mcp.data("inspect_document", doc_name=doc))[0]["objects"]
        for arguments in (dict(columns=["A", "A"]), dict(assembly_name="Plate"), dict(name="")):
            response = await mcp.call("assembly_create_bom", doc_name=doc, **arguments)
            assert response.is_error or response.structured_content["status"] == "error", arguments
        assert (await mcp.data("inspect_document", doc_name=doc))[0]["objects"] == objects_before
        error = await mcp.failure("assembly_get_bom", doc_name=doc, bom_name="Plate")
        assert error["code"] == "invalid_arguments", error
        # BOM with auto-fill columns; quantities known from the construction
        bom, _ = await mcp.data("assembly_create_bom", doc_name=doc, name="ViseBOM", assembly_name=assembly["name"],
                                columns=["Index", "Name", "Quantity", ".PartNumber", ".UnitCost"])
        data, _ = await mcp.data("assembly_get_bom", doc_name=doc, bom_name=bom["name"])
        assert data["columns"] == ["Index", "Name", "Quantity", ".PartNumber", ".UnitCost"], data
        rows = data["rows"]
        # the sub-assembly is its own row ("Fasteners", index 4) and its part follows as 4.1; properties it lacks carry FreeCAD's localized marker
        assert by_name(rows, 2) == {"Plate": 1, "Bolt": 2, "Nut": 1, "Fasteners": 1, "Washer": 1}, rows
        parts_only = {"Plate", "Bolt", "Nut", "Washer"}
        assert {key: value for key, value in by_name(rows, 3).items() if key in parts_only} == {
            "Plate": "PN-PLATE", "Bolt": "PN-BOLT", "Nut": "PN-NUT", "Washer": "PN-WASH"}, rows
        assert {key: value for key, value in by_name(rows, 4).items() if key in parts_only} == {
            "Plate": 1.5, "Bolt": 3, "Nut": 4.5, "Washer": 6}, rows
        assert [row[0] for row in rows if row[1] in ("Fasteners", "Washer")] == ["4", "4.1"], rows
        page, _ = await mcp.data("assembly_get_bom", doc_name=doc, bom_name=bom["name"], offset=1, limit=1)
        assert page["rows"] == rows[1:2] and page["has_more"] is True and page["total_rows"] == 5
        # snapshot: an edit shows after refresh only
        await mcp.data("set_properties", doc_name=doc, obj_name=parts["Bolt"], values={"PartNumber": SPECIAL})
        stale, _ = await mcp.data("assembly_get_bom", doc_name=doc, bom_name=bom["name"], refresh=False)
        assert by_name(stale["rows"], 3)["Bolt"] == "PN-BOLT" and stale["warnings"], stale
        # CSV equals the rows cell for cell (umlaut, comma, quote, newline); no staging leftovers
        directory = Path(base) / "csv"
        directory.mkdir()
        target = directory / "bom.csv"
        exported, _ = await mcp.data("assembly_export_bom", doc_name=doc, bom_name=bom["name"], path=str(target))
        assert exported["rows"] == 5 and exported["delimiter"] == "comma" and exported["encoding"] == "utf-8", exported
        with target.open(newline="", encoding="utf-8") as source:
            written = list(csv.reader(source))
        fresh, _ = await mcp.data("assembly_get_bom", doc_name=doc, bom_name=bom["name"], refresh=False)
        assert written[0] == fresh["columns"] and written[1:] == [[str(cell) for cell in row] for row in fresh["rows"]]
        assert by_name(written[1:], 3)["Bolt"] == SPECIAL
        assert [item.name for item in directory.iterdir()] == ["bom.csv"]
        original = target.read_bytes()
        error = await mcp.failure("assembly_export_bom", doc_name=doc, bom_name=bom["name"], path=str(target))
        assert error["code"] == "file_exists" and target.read_bytes() == original, error
        semicolon = directory / "semi.csv"
        await mcp.data("assembly_export_bom", doc_name=doc, bom_name=bom["name"], path=str(semicolon),
                       delimiter="semicolon", encoding="utf-8-sig", refresh=False)
        assert semicolon.read_bytes().startswith(b"\xef\xbb\xbf")
        with semicolon.open(newline="", encoding="utf-8-sig") as source:
            assert list(csv.reader(source, delimiter=";")) == written
        for path in ("relative.csv", str(directory / "bom.txt"), str(directory / "missing" / "bom.csv")):
            error = await mcp.failure("assembly_export_bom", doc_name=doc, bom_name=bom["name"], path=path, overwrite=True)
            assert error["code"] == "invalid_arguments", (path, error)
        for arguments in (dict(delimiter="pipe"), dict(encoding="latin-1"), dict(overwrite="yes")):
            response = await mcp.call("assembly_export_bom", doc_name=doc, bom_name=bom["name"],
                                      path=str(directory / "x.csv"), **arguments)
            assert response.is_error, arguments
        assert sorted(item.name for item in directory.iterdir()) == ["bom.csv", "semi.csv"]
        # undo of create_bom; save, close, reopen keeps the BOM
        second, _ = await mcp.data("assembly_create_bom", doc_name=doc, name="Tmp", columns=["Index", "Name"])
        await mcp.ok("undo", doc_name=doc)
        error = await mcp.failure("assembly_get_bom", doc_name=doc, bom_name=second["name"])
        assert error["code"] == "object_not_found", error
        path = str(Path(base) / "bom_gate.FCStd")
        await mcp.data("save_document_safe", doc_name=doc, path=path)
        await mcp.data("close_document_safe", doc_name=doc)
        reopened = json.loads(await mcp.text("open_document", path=path))["name"]
        again, _ = await mcp.data("assembly_get_bom", doc_name=reopened, bom_name=bom["name"], refresh=False)
        assert (again["columns"], again["rows"]) == (fresh["columns"], fresh["rows"])
        await mcp.data("set_properties", doc_name=reopened, obj_name=parts["Nut"], values={"PartNumber": "PN-NUT-2"})
        latest, _ = await mcp.data("assembly_get_bom", doc_name=reopened, bom_name=bom["name"])
        assert by_name(latest["rows"], 3)["Nut"] == "PN-NUT-2"
        doc = None
        results["m2"] = {"rows": 5, "checks": "autofill, quantities, snapshot/refresh, csv text/delimiter/encoding, no-clobber, undo, reopen"}
    finally:
        for name in (doc, reopened):
            if name:
                await mcp.call("close_document_safe", doc_name=name, discard_changes=True)


async def check_m3(mcp, results, base):
    doc = json.loads(await mcp.text("create_document", name="ProcGate"))["name"]
    try:
        spec = {"PartA": ("PN-A", "EUR", 2.5, "Steel"), "PartB": ("PN-B", "EUR", 4.0, ""), "PartC": ("PN-A", "USD", 10.0, "Alu")}
        for index, name in enumerate(spec):
            await mcp.text("part_box", length=10 + index, width=10, height=5, name=name, doc_name=doc)
            await mcp.data("add_properties", doc_name=doc, obj_name=name, preset="procurement")
        items = [{"obj_name": name, "values": {"PartNumber": number, "Currency": currency, "UnitCost": cost, "Material": material}}
                 for name, (number, currency, cost, material) in spec.items()]
        # bulk set: atomic (a rejected entry leaves everything), one undo step
        error = await mcp.failure("set_properties_bulk", doc_name=doc,
                                  items=[items[0], {"obj_name": "PartB", "values": {"ProcurementStatus": "Bogus"}}])
        assert error["code"] == "invalid_enum" and error["state"] in {"unchanged", "rolled_back"}, error
        untouched, _ = await mcp.data("get_properties", doc_name=doc, obj_name="PartA", properties=["PartNumber"])
        assert untouched["properties"][0]["value"] == "", untouched
        bulk, _ = await mcp.data("set_properties_bulk", doc_name=doc, items=items)
        assert len(bulk["objects"]) == 3 and len(bulk["references"]) == 3, bulk
        await mcp.ok("undo", doc_name=doc)
        undone, _ = await mcp.data("get_properties", doc_name=doc, obj_name="PartC", properties=["UnitCost"])
        assert undone["properties"][0]["value"] == 0.0, undone
        await mcp.ok("redo", doc_name=doc)
        assembly, _ = await mcp.data("assembly_create", doc_name=doc, name="Main")
        for label, source, offset in (("A1", "PartA", 0), ("A2", "PartA", 30), ("B1", "PartB", 60), ("C1", "PartC", 90)):
            await mcp.data("assembly_add_component", doc_name=doc, assembly_name=assembly["name"], source_document=doc,
                           source_object=source, name=label, position=[offset, 0, 0])
        bom, _ = await mcp.data("assembly_create_bom", doc_name=doc, name="ProcBOM", assembly_name=assembly["name"],
                                columns=["Index", "Name", "Quantity", ".PartNumber", ".Material", ".UnitCost", ".Currency"])
        report, _ = await mcp.data("procurement_check_bom", doc_name=doc, bom_name=bom["name"])
        assert report["ok"] is False and report["issue_counts"] == {"missing_value": 1, "duplicate_part_number": 2}, report
        await mcp.data("set_properties_bulk", doc_name=doc, items=[
            {"obj_name": "PartC", "values": {"PartNumber": "PN-C"}}, {"obj_name": "PartB", "values": {"Material": "Brass"}}])
        report, _ = await mcp.data("procurement_check_bom", doc_name=doc, bom_name=bom["name"])
        assert report["ok"] is True and report["rows_checked"] == 3, report
        summary, _ = await mcp.data("procurement_summarize_bom", doc_name=doc, bom_name=bom["name"], group_by=".Currency")
        assert summary["totals"][".UnitCost"] == {"EUR": 9.0, "USD": 10.0} and summary["total_quantity"] == 4, summary
        error = await mcp.failure("procurement_summarize_bom", doc_name=doc, bom_name=bom["name"], value_columns=[".Mass"])
        assert error["code"] == "column_missing", error
        sheet, _ = await mcp.data("procurement_bom_to_spreadsheet", doc_name=doc, bom_name=bom["name"], sheet_name="BomSheet")
        assert sheet["rows"] == 3 and sheet["cells"] == 28, sheet
        error = await mcp.failure("procurement_bom_to_spreadsheet", doc_name=doc, bom_name=bom["name"], sheet_name="BomSheet")
        assert error["code"] == "object_exists", error
        read, _ = await mcp.data("read_spreadsheet", doc_name=doc, obj_name="BomSheet", cell_range="A1:G4")
        assert "PartA" in json.dumps(read), read
        await mcp.data("procurement_bom_to_spreadsheet", doc_name=doc, bom_name=bom["name"], sheet_name="BomSheet", overwrite=True)
        # JSON next to CSV
        directory = Path(base) / "json"
        directory.mkdir()
        target = directory / "bom.json"
        exported, _ = await mcp.data("assembly_export_bom", doc_name=doc, bom_name=bom["name"], path=str(target), format="json")
        assert exported["format"] == "json" and exported["rows"] == 3, exported
        document = json.loads(target.read_text(encoding="utf-8"))
        assert [row["Name"] for row in document["rows"]].count("PartA") == 1 and document["columns"][0] == "Index", document
        error = await mcp.failure("assembly_export_bom", doc_name=doc, bom_name=bom["name"], path=str(directory / "bom.csv"), format="json")
        assert error["code"] == "invalid_arguments", error
        results["m3"] = {"checks": "bulk atomic/undo, check, summary per currency, spreadsheet copy, json export, toolset gating"}
    finally:
        await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-bom-gate-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
