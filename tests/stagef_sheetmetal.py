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

            saved = str(base / "sheet.FCStd")
            await mcp.data("save_document_safe", doc_name=doc, path=saved)
            await mcp.data("close_document_safe", doc_name=doc)
            opened = await mcp.read("open_document", path=saved)
            again = await mcp.read("inspect_object", doc_name=opened["name"], obj_name=flange)
            assert abs(again["shape"]["volume"] - flanged["volume_mm3"]) < 0.5, again["shape"]
            outcome = {"ok": True, "flange_volume_mm3": flanged["volume_mm3"], "flat_size_mm": flat["flat_size_mm"],
                       "expected_flat_mm": expected, "wall_volume_mm3": wall["volume_mm3"], "stale_code": stale["code"]}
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
