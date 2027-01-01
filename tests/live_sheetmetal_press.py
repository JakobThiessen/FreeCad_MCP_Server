"""Press brake collision check of sheetmetal_bend_table over the real MCP transport, with the SheetMetal workbench.

Usage (host venv):  SHEETMETAL_DIR=<folder of the SheetMetal add-on> .venv\\Scripts\\python.exe -B tests\\live_sheetmetal_press.py [--port 9945]
Other runtime: set FREECAD_TEST_EXE. Starts its own isolated FreeCAD GUI, raw Python disabled.
"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import live_sheetmetal as sheet  # noqa: E402  (also loads the add-on into the test GUI)

ROOT, ops = sheet.ROOT, sheet.ops
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9945


async def run(base):
    gui = ops.Gui("press", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    out = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,sheetmetal") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Press"))["name"]

            async def table(part, press, area=1.0):
                faces = (await mcp.read("list_subelements", doc_name=doc, obj_name=part, kind="face",
                                        filters={"geometry_type": "plane", "normal": [0, 0, 1], "area": {"min": area}}))["items"]
                face = max(faces, key=lambda row: row["area"])["selection"]
                data, _ = await mcp.data("sheetmetal_bend_table", doc_name=doc, selection=face, k_factor=0.4, press_brake=press)
                return data

            async def wall(label, points, press=None):
                """A 1 mm profile with radius 2, 50 long; points are (x, z) of the sketched polyline, material outside it."""
                lines = [(*a, *b) for a, b in zip(points, points[1:])]
                profile = await sheet.sketch(mcp, doc, label + "Profile", lines, plane="XZ", z_up=True)
                made, _ = await mcp.data("sheetmetal_create_base", doc_name=doc, sketch_name=profile, thickness_mm=1, radius_mm=2,
                                         length_mm=50, name=label)
                return await table(made["reference"]["object"], {} if press is None else press)

            def brief(data):
                press = data["press_brake"]
                return {"status": press["status"], "steps": [(row["bend"], row["status"], row.get("with")) for row in press.get("steps", [])],
                        "search": press.get("order_search"), "reason": press.get("reason")}

            # shallow wide U: free with the default tools (V = 8 x thickness)
            data = await wall("Wide", [(0, 20), (0, 0), (80, 0), (80, 20)])
            out["wide_u"] = brief(data)
            assert data["press_brake"]["status"] == "ok" and data["press_brake"]["machine"]["die_opening_mm"] == 8, data
            assert [row["status"] for row in data["press_brake"]["steps"]] == ["ok", "ok"], data
            assert not any("No check of collisions" in text for text in data["warnings"]), data

            # deep narrow U: the first wall stands in the way of the punch in either order
            data = await wall("Deep", [(0, 60), (0, 0), (30, 0), (30, 60)])
            out["deep_u"] = brief(data)
            press = data["press_brake"]
            assert press["status"] == "collision" and press["order_search"] == "none_exists", data
            assert press["steps"][0]["status"] == "ok" and press["steps"][1]["with"] == ["punch"], data
            assert "collision_free_order" not in press, data

            # a leg of 5 mm outer size (4 mm sketched + thickness) cannot rest on an 8 mm die (needs 0.707 x 8), on a 6 mm die it can
            data = await wall("Short", [(0, 4), (0, 0), (40, 0)])
            out["short_flange"] = brief(data)
            assert data["press_brake"]["steps"][0].get("with") == ["die_support"], data
            data = await wall("Small", [(0, 4), (0, 0), (40, 0)], {"die_opening_mm": 6})
            assert data["press_brake"]["status"] == "ok", data

            # a lip on one wall: the suggested order runs into a gooseneck punch, another order does not
            points = [(15, 30), (0, 30), (0, 0), (30, 0), (30, 10)]
            data = await wall("Lip", points, {"punch": "gooseneck"})
            press = data["press_brake"]
            out["lip"] = dict(brief(data), proposed=[step["bend"] for step in data["bend_order"]],
                              found=[(row["bend"], row["status"]) for row in press.get("collision_free_order", [])])
            assert press["status"] == "collision" and press["order_search"] == "found", data
            found = press["collision_free_order"]
            assert all(row["status"] == "ok" for row in found) and len(found) == 3, data
            assert [row["bend"] for row in found] != out["lip"]["proposed"], data

            # without press_brake nothing changes
            made, _ = await mcp.data("sheetmetal_create_shape", doc_name=doc, shape_type="Tub", thickness_mm=1, radius_mm=2,
                                     length_mm=100, width_mm=80, height_mm=20, name="PressTub")
            data = await table(made["reference"]["object"], None, 3000)
            assert "press_brake" not in data, data
            # crossing bend lines are outside the scope: never "ok"
            data = await table(made["reference"]["object"], {}, 3000)
            out["tub"] = brief(data)
            assert data["press_brake"]["status"] == "not_checked" and "parallel" in data["press_brake"]["reason"], data
            assert "steps" not in data["press_brake"], data
    finally:
        gui.kill()
    return dict(out, ok=True)


def main():
    assert sheet.ADDON, "set SHEETMETAL_DIR"
    with tempfile.TemporaryDirectory(prefix="freecad-press-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
