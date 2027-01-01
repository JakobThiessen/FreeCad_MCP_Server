"""D: real-dialog check of the approval dialog, driven by a person or by computer use (mouse), not by the test hook.

Starts one isolated FreeCAD GUI with FREECAD_MCP_CONFIRM=destructive and NO FREECAD_TEST_CONFIRM, creates a box and asks for its
deletion twice over MCP. Each call opens the real Qt dialog: answer the first with "No" (the model must stay unchanged, error
approval_denied text) and the second with "Yes" (the object is deleted). Progress lines "ROUND n WAITING" tell the operator when a
dialog is open. Exit 0 = both answers had the expected effect. Only the GUI started here is terminated, by its own PID.

Usage:  .venv\\Scripts\\python.exe -B tests\\live_agents_mouse.py [--port 9990]
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["FREECAD_MCP_CONFIRM"] = "destructive"
os.environ["FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS"] = "300"
os.environ["FREECAD_MCP_GUI_TIMEOUT_SECONDS"] = "600"  # the dialog wait is capped by the GUI timeout
os.environ["FREECAD_MCP_TIMEOUT_SECONDS"] = "600"
os.environ.pop("FREECAD_TEST_CONFIRM", None)

import live_addon_operations as ops  # noqa: E402
from live_agents_approval import declined, objects  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9990


async def main():
    with tempfile.TemporaryDirectory(prefix="freecad-c7d-mouse-") as directory:
        gui = ops.Gui("c7d-mouse", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, Path(directory))
        try:
            gui.start()
            gui.wait_ready()
            async with ops.mcp_session(ROOT / "src") as mcp:
                await mcp.ok("connect", port=PORT)
                await mcp.ok("create_document", name="Mouse")
                await mcp.ok("part_box", doc_name="Mouse", length=10, width=10, height=10, name="Keep")
                print("ROUND 1 WAITING: answer the dialog with No", flush=True)
                await declined(mcp, "delete_object", doc_name="Mouse", obj_name="Keep")
                assert await objects(mcp, "Mouse") == ["Keep"], "No must leave the model unchanged"
                print("ROUND 1 OK (declined, unchanged)", flush=True)
                print("ROUND 2 WAITING: answer the dialog with Yes", flush=True)
                await mcp.ok("delete_object", doc_name="Mouse", obj_name="Keep")
                assert await objects(mcp, "Mouse") == [], "Yes must delete the object"
                print("ROUND 2 OK (deleted)", flush=True)
        finally:
            gui.kill()
    print("MOUSE GATE PASS", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
