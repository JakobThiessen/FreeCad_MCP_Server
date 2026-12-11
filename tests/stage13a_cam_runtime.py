"""Stage 13a MCP live gate: CAM runtime probe reported through get_capabilities over real MCP stdio.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and
an MCP host with default toolsets. The user's FreeCAD session is never touched; only the GUI started here is
terminated, by its own PID. No toolpath run: 13a only proves availability reporting, not CAM tools.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage13a_cam_runtime.py [--port 9979]
Other runtime: set FREECAD_TEST_EXE to its FreeCAD GUI executable (e.g. C:\\FreeCAD_26.3\\bin\\FreeCAD.exe).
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9979


async def gate(base):
    gui = ops.Gui("cam13a", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            names = [tool.name for tool in (await mcp.session.list_tools()).tools]
            assert len(names) == 200, len(names)
            assert not any(name.startswith("cam_") for name in names), "13a registers no CAM tools"
            results["default_tools"] = len(names)
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            assert capabilities["features"]["raw_python_enabled"] is False
            cam = capabilities["cam_runtime"]
            assert cam["stage"] in {"13a", "13b", "13c", "13d"} and cam["status"] in {"runtime_probe_only", "job_stock_tool_controllers", "operations_without_dressups", "operations_dressups", "check_export_analysis"}, cam
            assert cam["cam_module"] is True and cam["path_module"] is True and cam["usable"] is True, cam
            assert all(cam["modules"].values()), cam["modules"]
            assert "Profile" in cam["operation_modules"] and "Drilling" in cam["operation_modules"], cam["operation_modules"]
            assert cam["target_postprocessor"] == "grbl" and cam["target_postprocessor_available"] is True, cam
            verified = set(cam["verified_postprocessors"])
            assert {"grbl", "linuxcnc", "mach3_mach4", "fanuc", "centroid", "smoothie"} <= verified, cam
            assert ("haas" in cam["postprocessors"]) == ("haas" in verified) == ("marlin" in verified), cam   # 26.x ships haas and verifies marlin
            assert "grbl" in cam["postprocessors"] and "endmill" in cam["toolbit_shapes"], cam
            assert cam["problems"] == [], cam
            results["cam_runtime"] = {"freecad": capabilities["freecad_version"][:3], "operations": len(cam["operation_modules"]),
                                      "postprocessors": len(cam["postprocessors"]), "toolbit_shapes": len(cam["toolbit_shapes"])}
        results["success"] = True
    finally:
        gui.kill()
    return results


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage13a-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
