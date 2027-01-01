"""MCP live gate for ``freecad-mcp headless``: modelling and file work over real MCP without any FreeCAD window.

Starts its own freecadcmd (private config, working-tree addon) through the CLI and stops only that process tree.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_headless.py [--port 9973]
Other runtime: set FREECAD_TEST_EXE to its FreeCAD GUI executable or AppRun; freecadcmd next to it is used.
"""

import asyncio
import json
import math
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import live_addon_operations as ops  # noqa: E402  (shared MCP client helpers)

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9973


def console_executable() -> str:
    gui = Path(os.environ.get("FREECAD_TEST_EXE") or r"C:\Program Files\FreeCAD 1.1\bin\freecad.exe")
    if gui.name.lower() in ("freecad.exe", "freecad"):
        return str(gui.with_name("freecadcmd.exe" if gui.suffix else "freecadcmd"))
    return str(gui)  # AppRun takes "freecadcmd" as its first argument, which the CLI adds


def stop(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        os.killpg(process.pid, signal.SIGTERM)
    process.wait(60)


async def gate(base: Path) -> dict:
    profile = base / "profile"
    profile.mkdir()
    environment = dict(os.environ, FREECAD_USER_HOME=str(profile), PYTHONPATH=str(ROOT / "src"))
    log = open(base / "headless.log", "w")
    process = subprocess.Popen([sys.executable, "-B", "-m", "freecad_mcp.cli", "headless", "--freecad", console_executable(),
                                "--port", str(PORT)], env=environment, stdout=log, stderr=subprocess.STDOUT,
                               start_new_session=os.name != "nt")
    results = {}
    try:
        deadline = time.monotonic() + 90
        while True:
            try:
                socket.create_connection(("127.0.0.1", PORT), 1).close()
                break
            except OSError:
                assert process.poll() is None and time.monotonic() < deadline, (base / "headless.log").read_text(errors="replace")
                time.sleep(0.5)
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            document = (await mcp.read("create_document", name="Headless"))["name"]
            batch = [dict(id=step, operation=operation, doc_name=document, arguments=arguments) for step, operation, arguments in (
                ("body", "partdesign_body", {"name": "Body"}),
                ("box", "partdesign_primitive", {"body_name": {"$ref": "body"}, "kind": "box", "length": 20, "width": 20, "height": 10}),
                ("bore", "partdesign_primitive", {"body_name": {"$ref": "body"}, "kind": "cylinder", "operation": "subtractive",
                                                  "radius": 4, "height": 10, "x": 10, "y": 10}))]
            await mcp.data("execute_batch", steps=batch)
            mass = (await mcp.data("get_mass_properties", doc_name=document, obj_names=["Body"]))[0]
            assert abs(mass["objects"][0]["volume_mm3"] - (4000 - math.pi * 160)) < 1e-6, mass

            async def refused(tool, code, **arguments):
                error = (await mcp.call(tool, **arguments)).structured_content["error"]
                assert error and error["code"] == code, (tool, error)

            await refused("close_document_safe", "unsaved_changes", doc_name=document)
            await refused("capture_view", "gui_required", doc_name=document)
            await refused("set_color", "gui_required", doc_name=document, obj_name="Body", r=1, g=0, b=0)
            saved, step, stl = str(base / "part.FCStd"), str(base / "part.step"), str(base / "part.stl")
            await mcp.data("save_document_safe", doc_name=document, path=saved)
            await mcp.data("exchange_export", doc_name=document, path=step, obj_names=["Body"],
                           options={"format": "step", "step_schema": "AP214"})
            await mcp.ok("export_stl", path=stl, doc_name=document)
            assert all(Path(path).stat().st_size > 0 for path in (saved, step, stl))
            await mcp.ok("close_document_safe", doc_name=document)  # saved, so no discard is needed
            opened = (await mcp.data("open_document", path=saved))[0]["name"]
            await mcp.ok("close_document_safe", doc_name=opened)  # just opened, so unchanged
            imported = (await mcp.read("create_document", name="Imported"))["name"]
            await mcp.data("exchange_import", doc_name=imported, path=step, format="step")
            await mcp.ok("close_document_safe", doc_name=imported, discard_changes=True)
            results.update(volume="ok", gui_only_refused=True, files="ok", unsaved_guard="ok", step_roundtrip="ok")
    finally:
        stop(process)
        log.close()
    return results


def main() -> None:
    base = Path(tempfile.mkdtemp(prefix="fcmcp_headless_"))
    print(json.dumps(asyncio.run(gate(base)), indent=2))
    print("PASSED headless gate")


if __name__ == "__main__":
    main()
