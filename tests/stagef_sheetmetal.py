"""Sheet metal gate (opt-in toolset "sheetmetal") over the real MCP transport with the third-party SheetMetal workbench.

Usage (host venv):  SHEETMETAL_DIR=<folder of the SheetMetal add-on> .venv\\Scripts\\python.exe -B tests\\stagef_sheetmetal.py [--port 9986]
Other runtime: set FREECAD_TEST_EXE. Starts its own isolated FreeCAD GUI, raw Python disabled. Without SHEETMETAL_DIR only the
"add-on missing" message is checked.
"""
import asyncio
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import gate_client  # noqa: E402
import stage12c_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9986
ADDON = os.environ.get("SHEETMETAL_DIR", "")
_start = ops.freecad_process.start


def _start_with_sheetmetal(command, **options):
    return _start(command + ["-M", ADDON] if ADDON else command, **options)


ops.freecad_process.start = _start_with_sheetmetal


async def one_face(mcp, doc, obj, **filters):
    data = await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="face", filters=filters)
    assert data["total"] == 1, data
    return data["items"][0]["selection"]


async def edges(mcp, doc, obj, **filters):
    data = await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="edge", filters=filters)
    return [item["selection"] for item in data["items"]]


async def failed(mcp, tool, **arguments):
    response = await mcp.call(tool, **arguments)
    assert gate_client.failed(response), (tool, arguments)
    return gate_client.envelope(response)["error"]


async def sketch(mcp, doc, name, lines, **options):
    item = (await mcp.read("create_sketch", doc_name=doc, name=name, **options))["name"]
    for x1, y1, x2, y2 in lines:
        await mcp.read("sketch_add_line", doc_name=doc, sketch_name=item, x1=x1, y1=y1, x2=x2, y2=y2)
    await mcp.read("recompute_document", doc_name=doc)
    return item


async def plate_body(mcp, doc, name, shift):
    """A 100 x 60 x 1.5 plate in its own Body, moved along x by drawing it there."""
    body = (await mcp.read("partdesign_body", doc_name=doc, name=name))["name"]
    x = shift
    outline = await sketch(mcp, doc, name + "Outline",
                           [(x, 0, x + 100, 0), (x + 100, 0, x + 100, 60), (x + 100, 60, x, 60), (x, 60, x, 0)], body_name=body)
    made, _ = await mcp.data("sheetmetal_create_base", doc_name=doc, sketch_name=outline, thickness_mm=1.5, name=name + "Plate")
    return body, made["reference"]["object"]


async def long_edge(mcp, doc, plate):
    """The upper long edge at y = 0."""
    rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=plate, kind="edge",
                           filters={"geometry_type": "line", "length": {"min": 99.9, "max": 100.1}}))["items"]
    return [next(row["selection"] for row in rows if abs(row["position"][2] - 1.5) < 1e-6 and abs(row["position"][1]) < 1e-6)]


async def stage_one(mcp, doc):
    """Miter, relief, hems, fold on a line and the material table."""
    out = {}

    async def undo():
        await mcp.read("undo", doc_name=doc)

    _, plate = await plate_body(mcp, doc, "Miter", 200)

    async def flange(**options):
        made, _ = await mcp.data("sheetmetal_add_flange", doc_name=doc, selections=await long_edge(mcp, doc, plate), length_mm=20,
                                 radius_mm=2, **options)
        await undo()
        return made["volume_mm3"]

    out["flange"] = plain = await flange()
    out["miter"] = mitered = await flange(miter_left_deg=30, miter_right_deg=30)
    # each end loses a right triangle of the 20 mm leg: 20 * 20 tan(30) / 2 * 1.5
    assert abs((plain - mitered) - 2 * 200 * math.tan(math.radians(30)) * 1.5) < 40, out
    out["relief_small"] = await flange(gap_left_mm=10, gap_right_mm=10, relief_width_mm=1, relief_depth_mm=1)
    out["relief_large"] = await flange(gap_left_mm=10, gap_right_mm=10, relief_width_mm=4, relief_depth_mm=3)
    assert out["relief_small"] - out["relief_large"] > 5, out

    for kind, height, options in (("Flat", 3.0, {}), ("Open", 4.0, {"opening_mm": 1}), ("Teardrop", None, {"radius_mm": 2}),
                                  ("Rolled", None, {"radius_mm": 2})):
        made, _ = await mcp.data("sheetmetal_add_hem", doc_name=doc, selections=await long_edge(mcp, doc, plate), hem_type=kind,
                                 width_mm=12, **options)
        size = made["size_mm"]
        out["hem_" + kind] = {"volume": round(made["volume_mm3"], 2), "size": [round(v, 3) for v in size]}
        assert made["volume_mm3"] > 9000 and abs(size[0] - 100) < 0.01, out
        if height is not None:
            assert abs(size[2] - height) < 0.02, out
        await undo()
    error = await failed(mcp, "sheetmetal_add_hem", doc_name=doc, selections=await long_edge(mcp, doc, plate), hem_type="Teardrop",
                         width_mm=1, radius_mm=2)
    out["hem_too_short"] = error["code"]

    body, panel = await plate_body(mcp, doc, "Folded", 400)
    line = await sketch(mcp, doc, "BendLine", [(395, 40, 505, 40)], body_name=body, offset=1.5)
    low = await sketch(mcp, doc, "LowLine", [(395, 20, 505, 20)], body_name=body)

    async def top():
        return await one_face(mcp, doc, panel, geometry_type="plane", normal=[0, 0, 1])

    wrong = await failed(mcp, "sheetmetal_fold", doc_name=doc, selection=await top(), sketch_name=low)
    assert wrong["code"] == "invalid_geometry", wrong
    folded, _ = await mcp.data("sheetmetal_fold", doc_name=doc, selection=await top(), sketch_name=line, radius_mm=2, k_factor=0.4)
    out["fold"] = {"volume": round(folded["volume_mm3"], 2), "size": [round(v, 3) for v in folded["size_mm"]]}
    assert 8990 < folded["volume_mm3"] < 9080 and folded["size_mm"][2] > 10, out
    still = await one_face(mcp, doc, folded["reference"]["object"], geometry_type="plane", normal=[0, 0, 1], area={"min": 1000})
    flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=still, k_factor=0.4, name="FoldFlat")
    out["fold_flat"] = flat["flat_size_mm"]
    assert all(abs(a - b) < 0.05 for a, b in zip(flat["flat_size_mm"], [100, 60])), out   # folding keeps the blank

    _, table_plate = await plate_body(mcp, doc, "Table", 600)
    made, _ = await mcp.data("sheetmetal_add_flange", doc_name=doc, selections=await long_edge(mcp, doc, table_plate), length_mm=20,
                             radius_mm=2)
    part = made["reference"]["object"]

    async def base_face():
        return await one_face(mcp, doc, part, geometry_type="plane", normal=[0, 0, 1], area={"min": 5000, "max": 7000})

    sheet = (await mcp.read("create_spreadsheet", doc_name=doc, name="material_steel"))["name"]
    await mcp.read("set_spreadsheet_cells", doc_name=doc, obj_name=sheet,
                   cells={"A1": "Radius / Thickness", "B1": "K-factor (ANSI)", "A2": "1", "B2": "0.40", "A3": "2", "B3": "0.46"})
    flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=await base_face(), material_sheet=sheet, name="TableFlat")
    out["table_rule"] = flat["table_rule"]
    k = 0.40 + 0.06 * (2 / 1.5 - 1) if flat["table_rule"] == "linear" else 0.46
    expected = [100, 60 + (2 + k * 1.5) * math.pi / 2 + 20]
    out["table_flat"] = flat["flat_size_mm"]
    assert all(abs(a - b) < 0.02 for a, b in zip(flat["flat_size_mm"], sorted(expected, reverse=True))), (out, expected)
    both = await failed(mcp, "sheetmetal_unfold", doc_name=doc, selection=await base_face(), material_sheet=sheet, k_factor=0.4)
    await mcp.read("set_spreadsheet_cells", doc_name=doc, obj_name=sheet, cells={"B1": "K"})
    bad = await failed(mcp, "sheetmetal_unfold", doc_name=doc, selection=await base_face(), material_sheet=sheet)
    assert both["code"] == bad["code"] == "invalid_arguments", (both, bad)
    if os.environ.get("SHEET_PICTURE"):   # one hem and the folded part, for a visual check
        import base64
        await mcp.data("sheetmetal_add_hem", doc_name=doc, selections=await long_edge(mcp, doc, plate), hem_type="Teardrop",
                       width_mm=12, radius_mm=2)
        response = await mcp.call("capture_view", doc_name=doc, view="isometric", width=1200, height=600)
        image = next(item for item in response.content if item.type == "image")
        Path(os.environ["SHEET_PICTURE"]).write_bytes(base64.b64decode(image.data))
    return out


async def run(base):
    gui = ops.Gui("sheet", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    outcome = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,sheetmetal") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Sheet"))["name"]
            body = (await mcp.read("partdesign_body", doc_name=doc, name="Panel"))["name"]
            outline = await sketch(mcp, doc, "Outline", [(0, 0, 100, 0), (100, 0, 100, 60), (100, 60, 0, 60), (0, 60, 0, 0)],
                                   body_name=body)
            if not ADDON:
                error = await failed(mcp, "sheetmetal_create_base", doc_name=doc, sketch_name=outline, thickness_mm=1.5)
                assert error["code"] == "unsupported_feature" and "Addon manager" in error["message"], error
                return {"ok": True, "addon": "missing", "message": error["message"]}
            plate, _ = await mcp.data("sheetmetal_create_base", doc_name=doc, sketch_name=outline, thickness_mm=1.5)
            assert abs(plate["volume_mm3"] - 9000) < 0.01, plate
            plate = plate["reference"]["object"]
            rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=plate, kind="edge",
                                   filters={"geometry_type": "line", "length": {"min": 99.9, "max": 100.1}}))["items"]
            chosen = [row["selection"] for row in rows if abs(row["position"][2] - 1.5) < 1e-6]
            assert len(chosen) == 2, rows
            flanged, _ = await mcp.data("sheetmetal_add_flange", doc_name=doc, selections=chosen, length_mm=20, radius_mm=2)
            leg = 20 * 1.5 * 100
            bend = math.pi / 4 * (3.5 ** 2 - 2 ** 2) * 100
            assert abs(flanged["volume_mm3"] - (9000 + 2 * (leg + bend))) < 0.5, flanged
            assert abs(sorted(flanged["size_mm"])[0] - (20 + 2 + 1.5)) < 0.01, flanged
            flange = flanged["reference"]["object"]
            await mcp.read("undo", doc_name=doc)
            assert flange not in [item["name"] for item in (await mcp.read("list_objects", doc_name=doc))], "undo"
            await mcp.read("redo", doc_name=doc)
            stale = await failed(mcp, "sheetmetal_add_flange", doc_name=doc, selections=chosen, length_mm=10)
            face = await one_face(mcp, doc, flange, geometry_type="plane", normal=[0, 0, 1], area={"min": 5000, "max": 7000})
            flat_path = str(base / "panel.dxf")
            flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=face, k_factor=0.44, dxf_path=flat_path)
            allowance = (2 + 0.44 * 1.5) * math.pi / 2
            expected = sorted([60 + 2 * (allowance + 20), 100], reverse=True)
            assert all(abs(a - b) < 0.05 for a, b in zip(flat["flat_size_mm"], expected)), (flat, expected)
            assert os.path.getsize(flat_path) == flat["dxf_bytes"] > 0
            entities = Path(flat_path).read_text(encoding="utf-8", errors="replace").split()
            assert entities.count("LINE") >= 4 + 2, entities.count("LINE")  # outline and two bend lines
            face = await one_face(mcp, doc, flange, geometry_type="plane", normal=[0, 0, 1], area={"min": 5000, "max": 7000})
            exists = await failed(mcp, "sheetmetal_unfold", doc_name=doc, selection=face, k_factor=0.44, dxf_path=flat_path)
            assert exists["code"] == "file_exists", exists

            # open profile outside a Body: a bent L wall, legs 40 and 30, extruded 50
            profile = await sketch(mcp, doc, "Profile", [(0, 0, 40, 0), (40, 0, 40, 30)], plane="XZ", z_up=True)
            missing = await failed(mcp, "sheetmetal_create_base", doc_name=doc, sketch_name=profile, thickness_mm=1)
            assert missing["code"] == "invalid_arguments", missing
            wall, _ = await mcp.data("sheetmetal_create_base", doc_name=doc, sketch_name=profile, thickness_mm=1, radius_mm=2,
                                     length_mm=50, name="Angle")
            assert wall["profile"] == "open" and 3300 < wall["volume_mm3"] < 3600, wall

            stage1 = await stage_one(mcp, doc)

            saved = str(base / "sheet.FCStd")
            await mcp.data("save_document_safe", doc_name=doc, path=saved)
            await mcp.data("close_document_safe", doc_name=doc)
            opened = await mcp.read("open_document", path=saved)
            again = await mcp.read("inspect_object", doc_name=opened["name"], obj_name=flange)
            assert abs(again["shape"]["volume"] - flanged["volume_mm3"]) < 0.5, again["shape"]
            outcome = {"ok": True, "flange_volume_mm3": flanged["volume_mm3"], "flat_size_mm": flat["flat_size_mm"],
                       "expected_flat_mm": expected, "stage1": stage1, "wall_volume_mm3": wall["volume_mm3"], "stale_code": stale["code"]}
    finally:
        gui.kill()
    return outcome


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-sheetmetal-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
