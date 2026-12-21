"""C7d MCP live gate: optional approval dialogs (FREECAD_MCP_CONFIRM) over real MCP stdio.

Two isolated FreeCAD GUIs (private config, working-tree addon via -M, raw Python disabled), each with the decision
hook FREECAD_TEST_CONFIRM (no dialog; the real Qt dialog is covered by the native test test_c7d_approval_dialogs):
deny -> approval_denied and an unchanged model, allow -> the operation runs, off -> never asks.
The user's FreeCAD session is never touched; only GUIs started here are terminated, by their own PID.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagec7d_approval.py [--port 9987]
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9987


async def phase(base, label, port, environment, check):
    saved = {key: os.environ.get(key) for key in environment}
    os.environ.update(environment)
    gui = ops.Gui(label, SimpleNamespace(addon=ROOT / "freecad_addon"), port, base)
    try:
        gui.start()
        gui.wait_ready()
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=port)
            return await check(mcp)
    finally:
        gui.kill()
        for key, value in saved.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)


async def objects(mcp, document):
    listing = json.loads(await mcp.text("list_objects", doc_name=document))
    return sorted(item["name"] for item in (listing["objects"] if isinstance(listing, dict) else listing))


async def declined(mcp, tool, /, **arguments):
    """Legacy (string) tools report a bridge error as a protocol error whose text carries the message."""
    response = await mcp.call(tool, **arguments)
    assert response.is_error, (tool, response.content)
    text = response.content[0].text
    assert "declined" in text and "nothing was changed" in text, text


async def make_document(mcp, name):
    document = name
    await mcp.ok("create_document", name=name)
    await mcp.ok("part_box", doc_name=document, length=10, width=10, height=10, name="Keep")
    return document


async def deny(mcp):
    capabilities, _ = await mcp.data("get_capabilities")
    approval = capabilities["approval"]
    assert approval["mode"] == "destructive" and approval["timeout_seconds"] > 0, approval
    assert any("delete_object" in entry for entry in approval["destructive_operations"]), approval
    document = await make_document(mcp, "ApprovalDeny")
    assert await objects(mcp, document) == ["Keep"]
    await declined(mcp, "delete_object", doc_name=document, obj_name="Keep")
    assert await objects(mcp, document) == ["Keep"], "a declined deletion must leave the model unchanged"
    response = await mcp.call("execute_batch", steps=[
        {"id": "extra", "operation": "part_box", "doc_name": document, "arguments": {"length": 1, "width": 1, "height": 1, "name": "Extra"}},
        {"id": "gone", "operation": "delete_object", "doc_name": document, "arguments": {"obj_name": "Keep"}}], atomic=True)
    batch = response.structured_content["data"]
    assert batch["status"] == "rolled_back" and batch["error"]["code"] == "approval_denied", batch
    assert [step["status"] for step in batch["steps"]] == ["rolled_back", "failed"], batch["steps"]
    assert await objects(mcp, document) == ["Keep"], "a declined batch step must roll the whole batch back"
    path = Path(tempfile.mkdtemp(prefix="freecad-c7d-")) / "approval.FCStd"
    await mcp.ok("save_document_safe", doc_name=document, path=str(path))
    before = path.read_bytes()
    error = await mcp.failure("save_document_safe", doc_name=document, path=str(path), overwrite=True)
    assert error["code"] == "approval_denied" and path.read_bytes() == before, error
    error = await mcp.failure("close_document_safe", doc_name=document, discard_changes=True)
    assert error["code"] == "approval_denied", error
    return {"denied": ["delete_object", "execute_batch delete step", "save overwrite", "close discard"]}


async def allow(mcp):
    document = await make_document(mcp, "ApprovalAllow")
    await mcp.ok("delete_object", doc_name=document, obj_name="Keep")
    assert await objects(mcp, document) == []
    return {"allowed": ["delete_object"]}


async def off(mcp):
    capabilities, _ = await mcp.data("get_capabilities")
    assert capabilities["approval"]["mode"] == "off", capabilities["approval"]
    document = await make_document(mcp, "ApprovalOff")
    await mcp.ok("delete_object", doc_name=document, obj_name="Keep")
    assert await objects(mcp, document) == []
    return {"off": "no question, deletion ran"}


async def mode_all_deny(mcp):
    """Mode `all`: every changing call asks, reads never do; a declined call changes nothing."""
    capabilities, _ = await mcp.data("get_capabilities")
    assert capabilities["approval"]["mode"] == "all", capabilities["approval"]
    await mcp.ok("create_document", name="AllDeny")  # creating a document changes no existing document: no question
    await declined(mcp, "part_box", doc_name="AllDeny", length=5, width=5, height=5, name="Never")
    assert await objects(mcp, "AllDeny") == [], "a declined change must leave the document unchanged"  # reads never ask
    again, _ = await mcp.data("get_capabilities")  # reads keep working while every change is declined
    assert again["approval"]["mode"] == "all"
    return {"all_deny": "changes to an existing document declined, document creation and reads unaffected"}


async def mode_all_allow(mcp):
    document = await make_document(mcp, "AllAllow")
    await mcp.ok("part_box", doc_name=document, length=5, width=5, height=5, name="Second")
    assert await objects(mcp, document) == ["Keep", "Second"]
    await mcp.ok("delete_object", doc_name=document, obj_name="Second")
    assert await objects(mcp, document) == ["Keep"]
    return {"all_allow": "changes and deletion ran after approval"}


async def gate(base):
    results = {}
    results.update(await phase(base, "c7d-deny", PORT, {"FREECAD_MCP_CONFIRM": "destructive", "FREECAD_TEST_CONFIRM": "deny"}, deny))
    results.update(await phase(base, "c7d-allow", PORT + 1, {"FREECAD_MCP_CONFIRM": "destructive", "FREECAD_TEST_CONFIRM": "allow"}, allow))
    results.update(await phase(base, "c7d-off", PORT + 2, {"FREECAD_MCP_CONFIRM": "off", "FREECAD_TEST_CONFIRM": "deny"}, off))
    results.update(await phase(base, "c7d-all-deny", PORT + 3, {"FREECAD_MCP_CONFIRM": "all", "FREECAD_TEST_CONFIRM": "deny"}, mode_all_deny))
    results.update(await phase(base, "c7d-all-allow", PORT + 4, {"FREECAD_MCP_CONFIRM": "all", "FREECAD_TEST_CONFIRM": "allow"}, mode_all_allow))
    results["success"] = True
    return results


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-c7d-gate-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
