"""CAM postprocessor gate: export one job (contour, pocket, four holes) with one shipped post over the real MCP transport and print the result.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage13f_cam_posts.py --post linuxcnc [--port 9983]
Other runtime: set FREECAD_TEST_EXE. Starts its own isolated FreeCAD GUI, raw Python disabled, no execute_python. The exit code is 0 when the post
exports G-code whose analysis matches the model (cutting box X/Y -2.5..102.5 / -2.5..62.5 for the 5 mm mill, four holes reached, units mm).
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

import gate_client  # noqa: E402
import stage12c_operations as ops  # noqa: E402
import stage13e_cam_reference as ref  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9983
POST = sys.argv[sys.argv.index("--post") + 1] if "--post" in sys.argv else "grbl"


async def run(base):
    gui = ops.Gui("cam13f", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    outcome = {"post": POST}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,cam") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="CamPost"))["name"]
            part = await ref.build_plate(mcp, doc)
            bottom = await ref.faces(mcp, doc, part, geometry_type="plane", normal=[0, 0, -1], area={"min": 1000})
            floor = await ref.faces(mcp, doc, part, geometry_type="plane", normal=[0, 0, 1], position=[50, 30, 6])
            walls = await ref.faces(mcp, doc, part, geometry_type="cylinder", radius={"min": 2.9, "max": 3.1})
            created, _ = await mcp.data("cam_create_job", doc_name=doc, model_names=[part])
            job = created["reference"]["object"]
            mill = created["job"]["tool_controllers"][0]["reference"]["object"]
            await mcp.data("cam_edit_tool_controller", doc_name=doc, controller_name=mill, spindle_speed_rpm=12000,
                           horizontal_feed_mm_min=900, vertical_feed_mm_min=300)
            drill, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="drill", diameter_mm=6,
                                      spindle_speed_rpm=4000, horizontal_feed_mm_min=300, vertical_feed_mm_min=120)
            await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="profile", controller_name=mill, side="Outside",
                           step_down_mm=5, base=[{"object": part, "subelements": bottom}])
            await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="pocket", controller_name=mill,
                           base=[{"object": part, "subelements": floor}])
            await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="drilling", controller_name=drill["reference"]["object"],
                           base=[{"object": part, "subelements": walls}])
            target = Path(base) / f"{POST}.nc"
            response = await mcp.call("cam_export_gcode", doc_name=doc, job_name=job, path=str(target), post=POST, split_tools=False)
            payload = gate_client.envelope(response)
            if gate_client.failed(response):
                outcome.update(ok=False, error=(payload or {}).get("error", {}).get("message", str(response.content))[:300])
                return outcome
            analysis = payload["data"]["analysis"]
            text = target.read_text(encoding="utf-8", errors="replace")
            cut = analysis.get("cutting_bounding_box_mm") or {}
            positions = ref.plunge_positions(text)
            checks = {"box": bool(cut) and all(abs(a - b) < 0.1 for a, b in zip(cut["min"][:2] + cut["max"][:2], [-2.5, -2.5, 102.5, 62.5])),
                      "holes": set(ref.HOLES) <= positions, "units_mm": "G21" in analysis["units_declared"],
                      "spindle": analysis.get("spindle_rpm") == {"min": 4000.0, "max": 12000.0}}
            outcome.update(ok=all(checks.values()), checks=checks, lines=analysis["lines"], cutting_length_mm=analysis["cutting_length_mm"],
                           moves=analysis["moves"], warnings=analysis["warnings"], first_lines=text.splitlines()[:6])
    finally:
        gui.kill()
    return outcome


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage13f-") as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
