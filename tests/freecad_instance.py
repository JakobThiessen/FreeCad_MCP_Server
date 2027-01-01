"""Start a FreeCAD GUI with the bridge of this checkout and wait until it really answers.

One place for what the live tests used to do themselves. The instance runs ``start_bridge.FCMacro``; it counts as ready only
when the macro has finished *and* the bridge answers ``ping``. Stop the returned process with ``freecad_process.stop``.
"""

import json
import os
import tempfile
import time
import xmlrpc.client
from pathlib import Path

import freecad_process

MACRO = Path(__file__).resolve().parent / "start_bridge.FCMacro"


class _Transport(xmlrpc.client.Transport):
    def __init__(self, token):
        super().__init__()
        self.token = token

    def send_headers(self, connection, headers):
        super().send_headers(connection, headers)
        if self.token:
            connection.putheader("Authorization", f"Bearer {self.token}")

    def make_connection(self, host):
        connection = super().make_connection(host)
        connection.timeout = 10
        return connection


def start(freecad, port, work, env, timeout=240, **process_options):
    """Start an instance on ``port`` with the profile in ``work``; returns (process, ready information).

    ``env`` is the complete environment; the port and the ready file are added here. FREECAD_MCP_TOKEN in it is also used for
    the readiness ping. Raises RuntimeError and stops the process if the bridge does not come up.
    """
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    ready = Path(tempfile.mkdtemp(prefix="freecad-ready-")) / "ready.json"  # the macro only writes inside TEMP
    env = {**env, "FREECAD_TEST_PORT": str(port), "FREECAD_TEST_READY": str(ready)}
    command = [str(freecad), "-u", str(work / "user.cfg"), "-s", str(work / "system.cfg"), str(MACRO)]
    process = freecad_process.start(command, env=env, cwd=str(work), **process_options)
    proxy = xmlrpc.client.ServerProxy(f"http://127.0.0.1:{port}/RPC2", transport=_Transport(env.get("FREECAD_MCP_TOKEN")))
    information, last = None, "the macro did not finish"
    try:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"FreeCAD on port {port} exited early with {process.returncode}")
            if information is None and ready.exists():
                try:
                    information = json.loads(ready.read_text(encoding="utf-8"))
                except ValueError:
                    pass  # still being written
                if information and "error" in information:
                    raise RuntimeError(information["error"])
            if information is not None:
                try:
                    if proxy.ping() == "pong":
                        return process, information
                except (OSError, xmlrpc.client.Error) as error:
                    last = f"{type(error).__name__}: {error}"
            time.sleep(0.5)
        raise RuntimeError(f"FreeCAD on port {port} did not become ready within {timeout} s ({last})")
    except BaseException:
        freecad_process.stop(process)
        raise
    finally:
        ready.unlink(missing_ok=True)
        try:
            ready.parent.rmdir()
        except OSError:
            pass
