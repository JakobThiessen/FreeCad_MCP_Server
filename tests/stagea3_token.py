"""Gate A3 (docs/CI_PLAN.md, docs/CONTRACTS.md "Bridge-Token"): opt-in shared secret between MCP server and bridge.

    python tests/stagea3_token.py --freecad "C:/Program Files/FreeCAD 1.1/bin/freecad.exe" [--ports 9961,9962]

Instance 1 starts with FREECAD_MCP_TOKEN, instance 2 without. MCP server processes: no token / wrong token against instance 1 cannot
connect and say why (the message never contains a token); the right token connects and models; no token against instance 2 keeps
working (default unchanged) and a token sent to the open instance is harmless. No tool result may contain the token, and
get_capabilities reports authentication.token_required. Stops only the processes it started. Exit 0 = pass.
"""

import argparse
import asyncio
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from mcp import StdioServerParameters
from mcp.client.stdio import stdio_client

import gate_client

ROOT = Path(__file__).resolve().parents[1]


def start_freecad(freecad, port, work, token):
    work.mkdir(parents=True, exist_ok=True)
    ready = Path(tempfile.gettempdir()) / f"a3-ready-{port}-{os.getpid()}.json"
    ready.unlink(missing_ok=True)
    env = {**os.environ, "FREECAD_TEST_PORT": str(port), "FREECAD_MCP_ALLOW_RAW_PYTHON": "0", "FREECAD_TEST_READY": str(ready),
           "FREECAD_MCP_GUI_TIMEOUT_SECONDS": "300"}
    env.pop("FREECAD_MCP_TOKEN", None)
    if token:
        env["FREECAD_MCP_TOKEN"] = token
    command = [str(freecad), "-u", str(work / "user.cfg"), "-s", str(work / "system.cfg"), str(ROOT / "tests" / "start_bridge.FCMacro")]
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
    return process


def parameters(port, token):
    environment = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1", FREECAD_MCP_PORT=str(port),
                       FREECAD_MCP_ALLOW_RAW_PYTHON="0")
    environment.pop("FREECAD_MCP_HOST", None)
    environment.pop("FREECAD_MCP_TOKEN", None)
    if token:
        environment["FREECAD_MCP_TOKEN"] = token
    return StdioServerParameters(command=sys.executable, args=["-m", "freecad_mcp.server"], env=environment)


async def scenario(port, token, expect_connect, secrets_to_hide, label):
    texts = []
    async with stdio_client(parameters(port, token)) as (reader, writer):
        async with gate_client.GateSession(reader, writer) as session:
            await session.initialize()
            response = await session.call_tool("connect", {})
            connected = gate_client.text_of(response)
            texts.append(connected)
            if not expect_connect:
                assert not gate_client.connected(response) and "Failed" in connected and "FREECAD_MCP_TOKEN" in connected, f"{label}: {connected}"
                # other tools must refuse with the same reason and must not model anything
                response = await session.call_tool("create_document", {"name": "Nope"})
                texts.append(response.content[0].text if response.content else "")
                assert response.is_error and "FREECAD_MCP_TOKEN" in texts[-1], f"{label}: {texts[-1]}"
            else:
                assert gate_client.connected(response), f"{label}: {connected}"
                response = await session.call_tool("create_document", {"name": "Tok"})
                assert not response.is_error, response.content
                box = await session.call_tool("part_box", {"length": 10, "width": 10, "height": 10, "name": "B", "doc_name": "Tok"})
                assert not box.is_error, box.content
                capabilities = await session.call_tool("get_capabilities", {})
                texts.append(capabilities.content[0].text)
                data = gate_client.payload(capabilities)
                assert data["authentication"]["token_required"] is (port == PORTS[0]), data["authentication"]
                status = await session.call_tool("get_status", {})
                texts.append(status.content[0].text)
    joined = "\n".join(texts)
    for secret in secrets_to_hide:
        assert secret not in joined, f"{label}: a token appeared in tool output"


PORTS = [0, 0]


async def run(freecad, ports):
    PORTS[:] = ports
    work = Path(tempfile.mkdtemp(prefix="freecad-a3-"))
    token = secrets.token_urlsafe(24)
    wrong = secrets.token_urlsafe(24)
    processes = []
    try:
        processes.append(start_freecad(freecad, ports[0], work / "secured", token))
        processes.append(start_freecad(freecad, ports[1], work / "open", None))
        hide = [token, wrong]
        await scenario(ports[0], None, False, hide, "secured/no token")
        await scenario(ports[0], wrong, False, hide, "secured/wrong token")
        await scenario(ports[0], "short", False, hide + ["short"], "secured/malformed token")
        await scenario(ports[0], token, True, hide, "secured/right token")
        await scenario(ports[1], None, True, hide, "open/no token")
        await scenario(ports[1], token, True, hide, "open/token sent anyway")
        print(f"A3 PASS: secured instance {ports[0]} (no/wrong/malformed token refused with a clear message, right token works, "
              f"no token in any output); open instance {ports[1]} unchanged")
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
    parser.add_argument("--ports", default="9961,9962")
    args = parser.parse_args(argv)
    ports = [int(item) for item in args.ports.split(",")]
    assert len(ports) == 2 and ports[0] != ports[1], "two different ports required"
    return asyncio.run(run(Path(args.freecad), ports))


if __name__ == "__main__":
    sys.exit(main())
