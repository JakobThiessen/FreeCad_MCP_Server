"""Gate for the check loop of execute_batch (measure, expect, dry_run, capture) and the part checks of lint_document.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_batch_check.py [--port 9987]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_client  # noqa: E402
import stage12c_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9987


def box(step, doc, name, x=0, length=10):
    return {"id": step, "operation": "part_box", "doc_name": doc, "arguments": {"name": name, "length": length, "width": 10, "height": 10, "x": x}}


async def names(mcp, doc):
    return [item["name"] for item in (await mcp.read("list_objects_page", doc_name=doc))["objects"]]


async def run(base):
    gui = ops.Gui("batchcheck", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Check"))["name"]
            good = [{"object": {"$ref": "a"}, "volume_mm3": 1000, "size_mm": [10, 10, 10], "solids": 1}]

            data = await mcp.read("execute_batch", steps=[box("a", doc, "A")], dry_run=True, expect=good)
            assert data["status"] == "dry_run" and data["steps"][0]["measure"] == {"volume_mm3": 1000.0, "size_mm": [10.0, 10.0, 10.0], "solids": 1}, data
            assert await names(mcp, doc) == [], await names(mcp, doc)

            response = await mcp.call("execute_batch", steps=[box("a", doc, "A")], expect=[dict(good[0], volume_mm3=999)])
            error = gate_client.envelope(response)["error"]
            assert response.is_error and error["code"] == "expectation_failed" and error["state"] == "rolled_back", error
            assert "expected 999" in error["message"] and await names(mcp, doc) == [], error

            response = await mcp.call("execute_batch", steps=[box("a", doc, "A")], expect=good, capture="isometric")
            assert not response.is_error and [item.type for item in response.content] == ["text", "image"], response.content[0]
            assert await names(mcp, doc) == ["A"]

            refused = await mcp.call("execute_batch", steps=[box("b", doc, "B")], dry_run=True, capture="top")
            assert refused.is_error
            refused = await mcp.call("execute_batch", steps=[box("b", doc, "B")], dry_run=True, atomic=False)
            assert gate_client.envelope(refused)["error"]["code"] == "invalid_batch"

            await mcp.ok("execute_batch", steps=[box("b", doc, "Overlapping", x=5), box("c", doc, "Far", x=100), box("d", doc, "Touching", x=-10)])
            findings = (await mcp.data("lint_document", doc_name=doc))[0]["findings"]
            found = sorted((item["code"], item["reference"]["object"]) for item in findings)
            assert found == [("part_disconnected", "Far"), ("solids_overlap", "A")], findings
            return {"ok": True}
    finally:
        gui.kill()


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-batchcheck-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
