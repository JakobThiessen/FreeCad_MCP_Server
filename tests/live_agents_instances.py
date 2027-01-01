"""Gate A1 (docs/archive/CI_PLAN.md): two agents, two FreeCAD instances, no cross effects.

    python tests/live_agents_instances.py --freecad "C:/Program Files/FreeCAD 1.1/bin/freecad.exe" [--ports 9921,9922]

Starts two isolated FreeCAD GUI processes (own profile, own port, raw Python off) and two MCP server processes that
find their bridge only through FREECAD_MCP_PORT (`connect` without arguments). Both agents work at the same time on a document
with the SAME name; each must see only its own objects, Undo/delete in one must not touch the other, and the FreeCAD
processes must differ. Stops only the processes it started. Exit 0 = pass.
"""

import argparse
import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from mcp import StdioServerParameters
from mcp.client.stdio import stdio_client

import freecad_instance  # noqa: E402
import freecad_process
import gate_client

ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = "Shared"


def start_freecad(freecad, port, work):
    env = {**os.environ, "FREECAD_MCP_ALLOW_RAW_PYTHON": "0", "FREECAD_MCP_GUI_TIMEOUT_SECONDS": "300"}
    return freecad_instance.start(freecad, port, work, env)


async def agent(name, port, size, results):
    """One MCP server process whose bridge is chosen by FREECAD_MCP_PORT alone."""
    environment = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1",
                       FREECAD_MCP_PORT=str(port), FREECAD_MCP_ALLOW_RAW_PYTHON="0")
    environment.pop("FREECAD_MCP_HOST", None)
    parameters = StdioServerParameters(command=sys.executable, args=["-m", "freecad_mcp.server"], env=environment)
    async with stdio_client(parameters) as (reader, writer):
        async with gate_client.GateSession(reader, writer) as session:
            await session.initialize()

            async def call(tool, **arguments):
                response = await session.call_tool(tool, arguments)
                assert not gate_client.failed(response), f"{name} {tool}: {response.content}"
                return gate_client.payload(response)

            connected = await session.call_tool("connect", {})  # no arguments: the address comes from FREECAD_MCP_PORT
            text = gate_client.text_of(connected)
            assert gate_client.connected(connected) and str(port) in text, text
            await call("create_document", name=DOCUMENT)
            made = []
            for index in range(1, 6):  # interleaves with the other agent on purpose
                box = await call("part_box", length=size * index, width=size, height=size,
                                 name=f"{name}Box{index}", doc_name=DOCUMENT)
                made.append(box)
                await asyncio.sleep(0)
            listing = json.dumps(await call("list_objects", doc_name=DOCUMENT))
            results[name] = {"listing": listing, "created": len(made), "mid": None}
            await call("undo", doc_name=DOCUMENT)  # removes only this agent's last box
            await call("delete_object", obj_name=f"{name}Box1", doc_name=DOCUMENT)
            results[name]["after"] = json.dumps(await call("list_objects", doc_name=DOCUMENT))


async def run(freecad, ports):
    work = Path(tempfile.mkdtemp(prefix="freecad-a1-"))
    processes = []
    try:
        infos = []
        for port in ports:
            process, info = start_freecad(freecad, port, work / str(port))
            processes.append(process)
            infos.append(info)
        assert infos[0]["pid"] != infos[1]["pid"], infos
        results = {}
        await asyncio.gather(agent("AgentA", ports[0], 10, results), agent("AgentB", ports[1], 20, results))
        for name, other in (("AgentA", "AgentB"), ("AgentB", "AgentA")):
            own = results[name]
            assert own["created"] == 5, own
            assert all(f"{name}Box{i}" in own["listing"] for i in range(1, 6)), own["listing"]
            assert other not in own["listing"] and other not in own["after"], f"{name} sees {other}: {own}"
            assert f"{name}Box5" not in own["after"], f"undo did not remove {name}Box5: {own['after']}"
            assert f"{name}Box1" not in own["after"], f"delete did not remove {name}Box1: {own['after']}"
            assert all(f"{name}Box{i}" in own["after"] for i in (2, 3, 4)), own["after"]
        print("A1 PASS: two agents, two FreeCAD instances, same document name, no cross effects "
              f"(pids {infos[0]['pid']}, {infos[1]['pid']}; ports {ports[0]}, {ports[1]})")
        return 0
    finally:
        for process in processes:
            freecad_process.stop(process)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--freecad", required=True, help="path to the freecad (GUI) executable or AppRun")
    parser.add_argument("--ports", default="9921,9922")
    args = parser.parse_args(argv)
    ports = [int(item) for item in args.ports.split(",")]
    assert len(ports) == 2 and ports[0] != ports[1], "two different ports required"
    return asyncio.run(run(Path(args.freecad), ports))


if __name__ == "__main__":
    sys.exit(main())
