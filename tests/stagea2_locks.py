"""Gate A2 (docs/CI_PLAN.md, docs/CONTRACTS.md "Document locks"): two agents share ONE FreeCAD instance.

    python tests/stagea2_locks.py --freecad "C:/Program Files/FreeCAD 1.1/bin/freecad.exe" [--ports 9931,9932]

Instance 1 runs with FREECAD_MCP_LOCKS=1, instance 2 without. Two MCP server processes with different
FREECAD_MCP_AGENT_ID work on instance 1: reads stay open, a foreign write (single call, batch, job) is document_locked and leaves the model
unchanged, the owner and unclaimed documents stay writable, release and expiry free the document. On instance 2 claiming is
locks_disabled and nothing is blocked. Stops only the processes it started. Exit 0 = pass.
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from mcp import StdioServerParameters
from mcp.client.stdio import stdio_client

import gate_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freecad_mcp.connection import FreeCADConnection, FreeCADRemoteError  # noqa: E402 - sys.path must be set before this import
DOCUMENT = "Shared"


def start_freecad(freecad, port, work, locks):
    work.mkdir(parents=True, exist_ok=True)
    ready = Path(tempfile.gettempdir()) / f"a2-ready-{port}-{os.getpid()}.json"
    ready.unlink(missing_ok=True)
    env = {**os.environ, "FREECAD_TEST_PORT": str(port), "FREECAD_MCP_ALLOW_RAW_PYTHON": "0",
           "FREECAD_TEST_READY": str(ready), "FREECAD_MCP_GUI_TIMEOUT_SECONDS": "300", "FREECAD_MCP_LOCKS": "1" if locks else "0"}
    command = [str(freecad), "-u", str(work / "user.cfg"), "-s", str(work / "system.cfg"),
               str(ROOT / "tests" / "start_bridge.FCMacro")]
    process = subprocess.Popen(command, env=env, cwd=str(work))
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline and not ready.exists():
        if process.poll() is not None:
            raise RuntimeError(f"FreeCAD on port {port} exited early with {process.returncode}")
        time.sleep(1)
    if not ready.exists():
        process.kill()
        raise RuntimeError(f"FreeCAD on port {port} did not become ready")
    time.sleep(0.5)
    return process, json.loads(ready.read_text(encoding="utf-8"))


class Agent:
    def __init__(self, session, name):
        self.session, self.name = session, name

    async def call(self, tool, expect_ok=True, **arguments):
        response = await self.session.call_tool(tool, arguments)
        text = response.content[0].text if response.content else ""
        if response.is_error and gate_client.envelope(response) is None:  # legacy-shaped tools raise; the bridge message still carries the lock owner
            assert not expect_ok, f"{self.name} {tool}: {text}"
            match = re.search(r"claimed by agent '([^']+)' until (\S+);", text)
            assert match, f"{self.name} {tool}: not a lock error: {text}"
            return {"status": "error", "error": {"code": "document_locked", "references": [{"document": DOCUMENT}],
                    "diagnostics": {"document": DOCUMENT, "owner": match.group(1), "since": "", "expires_at": match.group(2)}}}
        data = gate_client.result_of(response)
        assert (not isinstance(data, dict) or data.get("status", "success") == "success") == expect_ok, f"{self.name} {tool} expect_ok={expect_ok}: {text}"
        return data

    async def locked(self, tool, owner, **arguments):
        data = await self.call(tool, expect_ok=False, **arguments)
        assert data["error"]["code"] == "document_locked", data
        assert data["error"]["references"][0]["document"] == DOCUMENT, data
        details = data["error"]["diagnostics"]
        assert details["owner"] == owner and details["document"] == DOCUMENT, data
        assert {"since", "expires_at"} <= set(details), data
        return data

    async def names(self, document=DOCUMENT):
        return json.dumps(gate_client.payload(await self.session.call_tool("list_objects", {"doc_name": document})))


def server_parameters(port, agent_id):
    environment = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1", FREECAD_MCP_PORT=str(port),
                       FREECAD_MCP_ALLOW_RAW_PYTHON="0", FREECAD_MCP_TOOLSETS="all,coordination", FREECAD_MCP_AGENT_ID=agent_id)
    environment.pop("FREECAD_MCP_HOST", None)
    return StdioServerParameters(command=sys.executable, args=["-m", "freecad_mcp.server"], env=environment)


async def scenario_locked(port):
    async with stdio_client(server_parameters(port, "agent-a")) as (ra, wa), stdio_client(server_parameters(port, "agent-b")) as (rb, wb):
        async with gate_client.GateSession(ra, wa) as sa, gate_client.GateSession(rb, wb) as sb:
            await sa.initialize()
            await sb.initialize()
            a, b = Agent(sa, "A"), Agent(sb, "B")
            for agent in (a, b):
                response = await agent.session.call_tool("connect", {})
                assert gate_client.connected(response) and str(port) in gate_client.text_of(response), response
            capabilities = await a.call("get_capabilities")
            assert capabilities["data"]["document_locks"]["enabled"] is True, capabilities
            await a.call("create_document", name=DOCUMENT)
            await a.call("part_box", length=10, width=10, height=10, name="A1", doc_name=DOCUMENT)

            await a.call("claim_document", doc_name=DOCUMENT, ttl_seconds=120)
            listing = (await b.call("get_document_locks"))["data"]["locks"]
            assert [(item["document"], item["owner"]) for item in listing] == [(DOCUMENT, "agent-a")], listing

            # B: reads are open, writes are refused and change nothing
            assert "A1" in await b.names()
            await b.call("inspect_document", doc_name=DOCUMENT)
            await b.locked("part_box", "agent-a", length=5, width=5, height=5, name="B1", doc_name=DOCUMENT)
            await b.locked("undo", "agent-a", doc_name=DOCUMENT)
            await b.locked("delete_object", "agent-a", obj_name="A1", doc_name=DOCUMENT)
            with gate_client.document_omitted("the schema refuses the call before it reaches the bridge"):
                assert gate_client.rejected_by_schema(await sb.call_tool("undo", {}))
            with patch.dict(os.environ, FREECAD_MCP_AGENT_ID="agent-b"):  # a caller that talks to the bridge directly
                try:
                    FreeCADConnection(port=port).call_function("freecad_ai_bridge.view_ops", "undo")
                    raise AssertionError("undo without a document must be refused")
                except FreeCADRemoteError as error:
                    assert error.code == "document_required" and "pass doc_name explicitly" in str(error), error
            await b.locked("execute_batch", "agent-a", atomic=True, steps=[
                {"id": "s1", "operation": "part_box", "doc_name": DOCUMENT, "arguments": {"length": 1, "width": 1, "height": 1}}])
            await b.locked("start_batch_job", "agent-a", atomic=True, steps=[
                {"id": "s1", "operation": "part_box", "doc_name": DOCUMENT, "arguments": {"length": 1, "width": 1, "height": 1}}])
            await b.locked("claim_document", "agent-a", doc_name=DOCUMENT)
            await b.locked("release_document", "agent-a", doc_name=DOCUMENT)
            preview = await b.call("execute_batch", atomic=True, preview=True, steps=[
                {"id": "s1", "operation": "part_box", "doc_name": DOCUMENT, "arguments": {"length": 1, "width": 1, "height": 1}}])
            assert preview["status"] == "success", preview
            after = await b.names()
            assert "A1" in after and "B1" not in after and "s1" not in after, after

            # unclaimed documents and new documents stay free; the owner keeps writing
            await b.call("create_document", name="BDoc")
            await b.call("part_box", length=5, width=5, height=5, name="B2", doc_name="BDoc")
            await a.call("part_box", length=20, width=10, height=10, name="A2", doc_name=DOCUMENT)
            assert (await a.call("claim_document", doc_name=DOCUMENT, ttl_seconds=120))["data"]["extended"] is True

            # release hands the document over
            assert (await a.call("release_document", doc_name=DOCUMENT))["data"]["released"] is True
            await b.call("part_box", length=5, width=5, height=5, name="B3", doc_name=DOCUMENT)
            assert "B3" in await a.names()

            # expiry frees an abandoned claim (no heartbeat)
            await b.call("claim_document", doc_name=DOCUMENT, ttl_seconds=2)
            blocked = await a.call("part_box", expect_ok=False, length=1, width=1, height=1, name="A3", doc_name=DOCUMENT)
            assert blocked["error"]["code"] == "document_locked" and blocked["error"]["diagnostics"]["owner"] == "agent-b", blocked
            await asyncio.sleep(3.5)
            await a.call("part_box", length=1, width=1, height=1, name="A3", doc_name=DOCUMENT)
            assert (await a.call("get_document_locks"))["data"]["locks"] == []

            # A4: the activity log says who changed what, including the refused attempts; reads are not logged
            log = (await a.call("get_activity_log", limit=500))["data"]
            entries = log["entries"]
            assert all(item["agent"] in ("agent-a", "agent-b") for item in entries), entries
            mine = [item for item in entries if item["agent"] == "agent-b" and item["status"] == "document_locked"]
            assert {item["operation"] for item in mine} >= {"part_ops.make_box", "view_ops.undo", "operations.delete_object",
                                                            "operations.execute_batch"}, mine
            assert any(item["agent"] == "agent-b" and item["operation"] == "part_ops.make_box" and item["status"] == "ok"
                       and item["documents"] == ["BDoc"] for item in entries), entries
            assert any(item["agent"] == "agent-a" and item["operation"] == "part_ops.make_box" and item["status"] == "ok"
                       and item["documents"] == [DOCUMENT] for item in entries), entries
            assert not any(item["operation"].endswith(("list_objects", "inspect_document")) for item in entries), entries
            assert any(item["agent"] == "agent-b" and item["operation"] == "view_ops.undo" and item["status"] == "document_required"
                       for item in entries), entries
            queued = [item for item in entries if item["status"] == "queued"]
            assert queued == [] or queued[0]["agent"] == "agent-b", queued  # refused job was never queued
            only_b = (await b.call("get_activity_log", agent="agent-b"))["data"]["entries"]
            assert only_b and all(item["agent"] == "agent-b" for item in only_b), only_b
            assert [item["seq"] for item in entries] == sorted(item["seq"] for item in entries)


async def scenario_plain(port):
    async with stdio_client(server_parameters(port, "agent-a")) as (ra, wa), stdio_client(server_parameters(port, "agent-b")) as (rb, wb):
        async with gate_client.GateSession(ra, wa) as sa, gate_client.GateSession(rb, wb) as sb:
            await sa.initialize()
            await sb.initialize()
            a, b = Agent(sa, "A"), Agent(sb, "B")
            for agent in (a, b):
                assert gate_client.connected(await agent.session.call_tool("connect", {}))
            assert (await a.call("get_capabilities"))["data"]["document_locks"]["enabled"] is False
            await a.call("create_document", name=DOCUMENT)
            denied = await a.call("claim_document", expect_ok=False, doc_name=DOCUMENT)
            assert denied["error"]["code"] == "locks_disabled", denied
            await b.call("part_box", length=5, width=5, height=5, name="B1", doc_name=DOCUMENT)  # nothing is blocked
            assert "B1" in await a.names()


async def run(freecad, ports):
    work = Path(tempfile.mkdtemp(prefix="freecad-a2-"))
    processes = []
    try:
        infos = []
        for port, locks in zip(ports, (True, False)):
            process, info = start_freecad(freecad, port, work / str(port), locks)
            processes.append(process)
            infos.append(info)
        await scenario_locked(ports[0])
        await scenario_plain(ports[1])
        print(f"A2 PASS: document locks on instance {ports[0]} (claim, foreign write/batch/job refused, release, expiry); "
              f"locks off on instance {ports[1]} (locks_disabled, nothing blocked)")
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(30)
                except subprocess.TimeoutExpired:
                    process.kill()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--freecad", required=True, help="path to the freecad (GUI) executable or AppRun")
    parser.add_argument("--ports", default="9931,9932")
    args = parser.parse_args(argv)
    ports = [int(item) for item in args.ports.split(",")]
    assert len(ports) == 2 and ports[0] != ports[1], "two different ports required"
    return asyncio.run(run(Path(args.freecad), ports))


if __name__ == "__main__":
    sys.exit(main())
