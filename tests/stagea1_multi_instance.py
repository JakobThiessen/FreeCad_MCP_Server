"""Gate A1 (docs/CI_PLAN.md): two agents, two FreeCAD instances, no cross effects.

    python tests/stagea1_multi_instance.py --freecad "C:/Program Files/FreeCAD 1.1/bin/freecad.exe" [--ports 9921,9922]

Starts two isolated FreeCAD GUI processes (own profile, own port, raw Python off) and two MCP server processes that
find their bridge only through FREECAD_MCP_PORT (`connect` without arguments). Both agents work at the same time on a document
with the SAME name; each must see only its own objects, Undo/delete in one must not touch the other, and the FreeCAD
processes must differ. Stops only the processes it started. Exit 0 = pass.
"""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = "Shared"


def start_freecad(freecad, port, work):
    work.mkdir(parents=True, exist_ok=True)
    ready = Path(tempfile.gettempdir()) / f"a1-ready-{port}-{os.getpid()}.json"
    ready.unlink(missing_ok=True)
    env = {**os.environ, "FREECAD_TEST_PORT": str(port), "FREECAD_MCP_ALLOW_RAW_PYTHON": "0",
           "FREECAD_TEST_READY": str(ready), "FREECAD_MCP_GUI_TIMEOUT_SECONDS": "300"}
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


async def agent(name, port, size, results):
    """One MCP server process whose bridge is chosen by FREECAD_MCP_PORT alone."""
    environment = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1",
                       FREECAD_MCP_PORT=str(port), FREECAD_MCP_ALLOW_RAW_PYTHON="0")
    environment.pop("FREECAD_MCP_HOST", None)
    parameters = StdioServerParameters(command=sys.executable, args=["-m", "freecad_mcp.server"], env=environment)
    async with stdio_client(parameters) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()

            async def call(tool, **arguments):
                response = await session.call_tool(tool, arguments)
                text = response.content[0].text if response.content else ""
                assert not response.is_error, f"{name} {tool}: {text}"
                return json.loads(text)

            connected = await session.call_tool("connect", {})  # no arguments: the address comes from FREECAD_MCP_PORT
            text = connected.content[0].text
            assert text.startswith("Connected") and f":{port}" in text, text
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
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(30)
                except subprocess.TimeoutExpired:
                    process.kill()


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
