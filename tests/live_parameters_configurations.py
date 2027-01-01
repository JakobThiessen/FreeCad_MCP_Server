"""Gate for manage_configurations, manage_parameters and the mass/interference outputs of run_parameter_study.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_parameters_configurations.py [--port 9989]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import sys
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9989


def close(left, right, tolerance=1e-6):
    return abs(left - right) <= tolerance * max(1.0, abs(right))


async def checks(mcp, directory):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    async def refused(code, tool, /, **arguments):
        failure = await mcp.failure(tool, **arguments)
        assert failure["code"] == code, (tool, arguments, failure)
        return failure

    doc = (await mcp.read("create_document", name="Params"))["name"]

    async def configurations(action, **arguments):
        return await call("manage_configurations", doc_name=doc, action=action, **arguments)

    async def parameters(action, **arguments):
        return await call("manage_parameters", doc_name=doc, action=action, **arguments)

    async def volume(name):
        return (await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name]))["objects"][0]["volume_mm3"]

    # a plate with a fillet, all values fixed
    body = (await call("partdesign_body", doc_name=doc, name="Body"))["name"]
    sketch = (await call("create_sketch", doc_name=doc, body_name=body, name="Sketch"))["name"]
    await call("sketch_add_profile", doc_name=doc, sketch_name=sketch, name="Plate",
               profile={"kind": "rectangle", "position": [0, 0], "width": 40, "height": 20})
    pad = (await call("partdesign_pad", doc_name=doc, sketch_name=sketch, length=5, name="Pad"))["name"]
    fillet = (await call("partdesign_fillet", doc_name=doc, base_name=pad, radius=2, name="Round",
                         edge_filter={"filters": {"position": [20, 10, 2.5]}, "expected_count": 1}))["name"]
    start = await volume(body)

    listed = await parameters("list")
    found = {item["id"]: item for item in listed["parameters"]}
    constraints = [item for item in listed["parameters"] if item["kind"] == "constraint" and item["driving"]]
    widths = {round(abs(item["value"]), 6): item for item in constraints}
    assert 40 in widths and 20 in widths and close(found[f"{pad}.Length"]["value"], 5), listed["parameters"]
    assert close(found[f"{fillet}.Radius"]["value"], 2), found

    def reference(item):
        return item["name"] or item["index"]

    promoted = await parameters("promote", items=[
        {"object": sketch, "constraint": reference(widths[40]), "variable": "Width"},
        {"object": sketch, "constraint": reference(widths[20]), "variable": "Depth"},
        {"object": pad, "property": "Length", "variable": "Thickness"},
        {"object": fillet, "property": "Radius", "variable": "Radius"}])
    assert len(promoted["promoted"]) == 4 and close(await volume(body), start), promoted
    found = {item["id"]: item for item in (await parameters("list"))["parameters"]}
    assert found["Variables.Width"]["used_by_count"] == 1 and found["Variables.Thickness"]["used_by"][0]["object"] == pad, found
    assert found[f"{pad}.Length"]["expression"] == "Variables.Thickness", found[f"{pad}.Length"]
    await refused("expression_driven", "manage_parameters", doc_name=doc, action="promote",
                  items=[{"object": pad, "property": "Length", "variable": "Again"}])
    # all or nothing: the first item is valid, the second is not
    await refused("property_not_found", "manage_parameters", doc_name=doc, action="promote", varset="Other",
                  items=[{"object": fillet, "property": "Nothing", "variable": "X"}])
    assert "Other" not in str(await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=100))

    # negative coordinates and angles: the variable holds the magnitude, the expression the sign; equal values share a variable
    other = (await call("create_sketch", doc_name=doc, name="Loose"))["name"]
    await call("sketch_add_profile", doc_name=doc, sketch_name=other, name="Hole",
               profile={"kind": "circle", "position": [-15, -15], "diameter": 4})
    await call("sketch_add_profile", doc_name=doc, sketch_name=other, name="Slot",
               profile={"kind": "slot", "position": [30, 30], "center_distance": 10, "width": 4, "angle": -30})
    loose = [item for item in (await parameters("list"))["parameters"] if item["object"] == other and item["driving"]]
    negative = [item for item in loose if item["value"] < 0]
    assert len(negative) >= 2 and any(item["unit"] == "deg" for item in loose), loose
    offsets = [item for item in negative if close(item["value"], -15)]
    turned = [item for item in loose if item["unit"] == "deg"]
    moved = await parameters("promote", varset="Offsets", items=
        [{"object": other, "constraint": reference(item), "variable": "Offset"} for item in offsets]
        + [{"object": other, "constraint": reference(turned[0]), "variable": "Turn"}])
    assert [item["shared"] for item in moved["promoted"][:2]] == [False, True], moved
    assert moved["promoted"][0]["expression"] == "-Offsets.Offset" and moved["promoted"][0]["value"] == 15, moved

    # spreadsheet constants are driving, formulas are not
    sheet = (await call("create_spreadsheet", doc_name=doc, name="Sheet"))["reference"]["object"]
    await call("set_spreadsheet_cells", doc_name=doc, obj_name=sheet, cells={"A1": "7 mm", "A2": "=A1 * 2"})
    await call("set_spreadsheet_alias", doc_name=doc, obj_name=sheet, cell="A1", alias="gap")
    await call("set_spreadsheet_alias", doc_name=doc, obj_name=sheet, cell="A2", alias="double")
    found = {item["id"]: item for item in (await parameters("list"))["parameters"]}
    assert found[f"{sheet}.gap"]["expression"] is None and found[f"{sheet}.double"]["expression"] == "=A1 * 2", found
    assert found[f"{sheet}.gap"]["used_by_count"] == 1, found[f"{sheet}.gap"]

    # configurations
    saved = await configurations("save", name="Standard", suppressed=[])
    assert saved["configuration"]["values"] == {"Variables.Width": 40, "Variables.Depth": 20, "Variables.Thickness": 5,
                                                "Variables.Radius": 2, f"{sheet}.gap": "7 mm",
                                                "Offsets.Offset": 15, "Offsets.Turn": saved["configuration"]["values"]["Offsets.Turn"]}, saved
    await configurations("save", name="Wide plain", suppressed=[fillet],
                         values={"Variables.Width": 60, "Variables.Thickness": "1 cm", f"{sheet}.gap": "9 mm"})
    await refused("configuration_exists", "manage_configurations", doc_name=doc, action="save", name="Standard")
    await refused("property_not_found", "manage_configurations", doc_name=doc, action="save", name="Bad",
                  values={"Variables.Nothing": 1})
    await refused("unsupported_feature", "manage_configurations", doc_name=doc, action="save", name="Bad", suppressed=[sketch])

    await configurations("apply", name="Wide plain")
    assert close(await volume(body), 60 * 20 * 10), await volume(body)
    states = {item["name"]: item["active"] for item in (await configurations("list"))["configurations"]}
    assert states == {"Standard": False, "Wide plain": True}, states
    await call("undo", doc_name=doc)
    assert close(await volume(body), start), "one undo step must restore the whole configuration"
    await call("redo", doc_name=doc)
    await configurations("apply", name="Standard")
    assert close(await volume(body), start), "apply must unsuppress the fillet again"

    # a configuration that cannot be built is rolled back
    await configurations("save", name="Broken", values={"Variables.Radius": 30, "Variables.Width": 55}, suppressed=[])
    await refused("recompute_failed", "manage_configurations", doc_name=doc, action="apply", name="Broken")
    assert close(await volume(body), start)
    found = {item["id"]: item for item in (await parameters("list"))["parameters"]}
    assert found["Variables.Width"]["value"] == 40, found["Variables.Width"]

    # export: files per configuration, state restored, existing files protected
    out = directory / "out"
    out.mkdir()
    exported = await configurations("export", directory=str(out), format="step")
    by_name = {item["configuration"]: item for item in exported["files"]}
    assert exported["restored"] and "error" in by_name["Broken"], exported
    assert close(by_name["Wide plain"]["volumes_mm3"][body], 12000) and close(by_name["Standard"]["volumes_mm3"][body], start)
    assert sorted(path.name for path in out.iterdir()) == [f"{doc}_Standard.step", f"{doc}_Wide plain.step"]
    assert close(await volume(body), start)
    imported = await call("exchange_import", doc_name=doc, path=str(out / f"{doc}_Wide plain.step"), format="step")
    assert close(sum(item.get("volume_mm3", 0) for item in imported["objects"]), 12000), imported
    await call("undo", doc_name=doc)
    await refused("file_exists", "manage_configurations", doc_name=doc, action="export", directory=str(out), format="step",
                  name="Standard")
    again = await configurations("export", directory=str(out), format="stl", name="Standard", obj_names=[body])
    assert again["files"][0]["bytes"] > 100 and again["restored"], again
    await configurations("delete", name="Broken")

    # tables
    table = directory / "table.csv"
    table.write_text(f"name;Variables.Width;Variables.Thickness;{sheet}.gap;suppressed\n"
                     f"Small;30;2,5;3 mm;{fillet}\nLarge;80;;;\n", encoding="utf-8")
    result = await configurations("import_table", path=str(table))
    assert result["imported"] == ["Small", "Large"], result
    await configurations("apply", name="Small")
    assert close(await volume(body), 30 * 20 * 2.5), await volume(body)
    await refused("configuration_exists", "manage_configurations", doc_name=doc, action="import_table", path=str(table))
    bad = directory / "bad.csv"
    bad.write_text("name,Variables.Width\nFine,10\nWrong,abc\n", encoding="utf-8")
    await refused("invalid_unit", "manage_configurations", doc_name=doc, action="import_table", path=str(bad))
    assert "Fine" not in [item["name"] for item in (await configurations("list"))["configurations"]]
    book = directory / "table.xlsx"
    with zipfile.ZipFile(book, "w") as archive:
        ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        archive.writestr("xl/sharedStrings.xml", f'<sst xmlns="{ns}"><si><t>name</t></si><si><t>Variables.Width</t></si>'
                         '<si><t>Book</t></si></sst>')
        archive.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c>'
                         '<c r="B1" t="s"><v>1</v></c><c r="C1" s="1"/><c r="D1" s="1"/></row><row r="2"><c r="A2" t="s"><v>2</v></c><c r="B2"><v>45.0</v></c></row>'
                         # formatted and cleared cells, as Excel and LibreOffice keep them
                         '<row r="3"><c r="A3" s="1"/><c r="D3" s="1"/></row></sheetData></worksheet>')
    await configurations("import_table", path=str(book))
    await configurations("apply", name="Book")
    await configurations("apply", name="Standard")
    assert close(await volume(body), start)

    # ranges
    ranged = await parameters("set_range", ranges=[{"parameter": "Variables.Width", "min": 10, "max": 70},
                                                   {"parameter": "Variables.Radius", "min": 1, "max": 30}])
    assert ranged["ranges"]["Variables.Width"] == {"min": 10, "max": 70} and not ranged["warnings"], ranged
    found = {item["id"]: item for item in (await parameters("list"))["parameters"]}
    assert found["Variables.Width"]["max"] == 70, found["Variables.Width"]
    await refused("range_violation", "edit_varset", doc_name=doc, varset_name="Variables", set_values={"Width": 71})
    await refused("range_violation", "manage_configurations", doc_name=doc, action="apply", name="Large")
    assert close(await volume(body), start)
    checked = await parameters("check_ranges")
    outcome = {(item["parameter"], item["bound"]): item["ok"] for item in checked["checks"]}
    assert outcome == {("Variables.Width", "min"): True, ("Variables.Width", "max"): True,
                       ("Variables.Radius", "min"): True, ("Variables.Radius", "max"): False}, checked
    assert checked["restored"] and checked["failed"] == 1 and close(await volume(body), start), checked
    await parameters("set_range", ranges=[{"parameter": "Variables.Radius"}])
    await refused("invalid_arguments", "manage_parameters", doc_name=doc, action="set_range",
                  ranges=[{"parameter": f"{sheet}.gap", "min": 1}])
    await call("edit_varset", doc_name=doc, varset_name="Variables", add=[{"name": "Spare", "type": "length", "value": 1}])
    await parameters("set_range", ranges=[{"parameter": "Variables.Spare", "max": 2}])
    await call("edit_varset", doc_name=doc, varset_name="Variables", remove=["Spare"])
    await call("edit_varset", doc_name=doc, varset_name="Variables", add=[{"name": "Spare", "type": "length", "value": 1}])
    await call("edit_varset", doc_name=doc, varset_name="Variables", set_values={"Spare": 50})

    # study outputs: mass and interference
    block = (await call("part_box", doc_name=doc, length=10, width=10, height=10, x=100, name="Block"))["name"]
    probe = (await call("part_box", doc_name=doc, length=10, width=10, height=10, x=105, name="Probe"))["name"]
    study = await call("run_parameter_study", doc_name=doc,
                       parameters=[{"object": probe, "property": "Length", "values": [2, 8]},
                                   {"object": probe, "property": "Width", "values": [4, 10]}], mode="zip",
                       outputs=[{"object": block, "metric": "mass_kg", "density_kg_m3": 7850, "label": "mass"},
                                {"object": block, "metric": "interference_volume_mm3", "other_object": probe, "label": "overlap"}])
    assert close(study["baseline"]["mass"], 1000 * 7850e-9) and close(study["baseline"]["overlap"], 500), study
    assert [round(run["results"]["overlap"], 6) for run in study["runs"]] == [80, 500] and study["restored"], study
    await refused("invalid_arguments", "run_parameter_study", doc_name=doc,
                  parameters=[{"object": probe, "property": "Length", "values": [2]}],
                  outputs=[{"object": block, "metric": "mass_kg"}])

    # save, close, reopen: configurations and ranges are part of the document
    file = str(directory / "params.FCStd")
    await call("save_document_safe", doc_name=doc, path=file)
    await call("close_document_safe", doc_name=doc)
    doc = (await mcp.read("open_document", path=file))["name"]
    names = [item["name"] for item in (await configurations("list"))["configurations"]]
    assert names == ["Standard", "Wide plain", "Small", "Large", "Book"], names
    await refused("range_violation", "edit_varset", doc_name=doc, varset_name="Variables", set_values={"Width": 71})
    await configurations("apply", name="Wide plain")
    assert close(await volume(body), 12000)


async def run(base):
    gui = ops.Gui("parameters", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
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
    with tempfile.TemporaryDirectory(prefix="freecad-parameters-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
