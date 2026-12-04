"""Stage 15a MCP live gate: FEM runtime probe reported through get_capabilities over real MCP stdio.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and
an MCP host with default toolsets. The user's FreeCAD session is never touched; only the GUI started here is
terminated, by its own PID. No solver run: 15a only proves availability reporting, not analysis tools.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage15a_fem_runtime.py [--port 9989]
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9989


async def gate(base):
    gui = ops.Gui("fem15a", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            names = [tool.name for tool in (await mcp.session.list_tools()).tools]
            assert len(names) == 197, len(names)
            assert not any(name.startswith("fem_") for name in names), "15a registers no FEM tools"
            results["default_tools"] = len(names)
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            assert capabilities["features"]["raw_python_enabled"] is False
            fem = capabilities["fem_runtime"]
            assert fem["stage"] in {"15a", "15b", "15c", "15e"} and fem["status"] in {"runtime_probe_only", "analysis_setup", "analysis_setup_and_mesh", "analysis_mesh_solve_results"}, fem
            assert fem["fem_module"] is True and fem["usable"] is True, fem
            assert fem["ccx"]["path"] and fem["ccx"]["version"], fem
            assert fem["gmsh"]["path"] and fem["gmsh"]["version"], fem
            assert fem["problems"] == [], fem
            results["fem_runtime"] = {"ccx": fem["ccx"]["version"], "gmsh": fem["gmsh"]["version"]}
        results["success"] = True
    finally:
        gui.kill()
    return results


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage15a-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
