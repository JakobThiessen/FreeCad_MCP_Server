"""Robustness of the host connection against a fake bridge, no FreeCAD needed (CI plan stage C5, docs/archive/CI_PLAN.md).

A real XML-RPC server in a thread plays the FreeCAD addon: slow answers, dropped connections, garbage replies,
restarts, large and unusual payloads, concurrent callers. The contract under test (AGENTS.md): a timeout means
unknown outcome and is never retried blindly; a lost bridge is reported, not hung on; the next call after a
failure works again.
"""

import json
import socket
import socketserver
import threading
import time
import unittest
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

from freecad_mcp.connection import FreeCADConnection, FreeCADRemoteError

_local = threading.local()


class _Handler(SimpleXMLRPCRequestHandler):
    rpc_paths = ("/RPC2",)

    def do_POST(self):
        _local.handler = self
        super().do_POST()

    def log_message(self, *args):  # keep test output quiet
        pass


class _Server(socketserver.ThreadingMixIn, SimpleXMLRPCServer):
    daemon_threads = True
    allow_reuse_address = True


class FakeBridge:
    """Minimal bridge: ping/get_version plus execute_function with behaviours selected by function name."""

    def __init__(self, port=0):
        self.calls = []  # (function, args) of every execute_function request that reached the server
        self._lock = threading.Lock()
        self.server = _Server(("127.0.0.1", port), requestHandler=_Handler, logRequests=False, allow_none=True)
        self.port = self.server.server_address[1]
        self.server.register_function(lambda: "pong", "ping")
        self.server.register_function(lambda: "1.1.4", "get_version")
        self.server.register_function(self._execute_function, "execute_function")
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    def _execute_function(self, module, function, args_json):
        args = json.loads(args_json)
        with self._lock:
            self.calls.append((function, args))
        if function == "slow":
            time.sleep(args.get("seconds", 2))
        elif function == "drop":
            _local.handler.connection.close()  # connection lost mid-request, no reply
            raise RuntimeError("dropped")
        elif function == "garbage":
            return "this is not json"
        elif function == "error":
            return json.dumps({"error": "boom", "error_details": {"message": "boom", "code": "kernel_error"}})
        elif function == "echo_delayed":
            time.sleep(args.get("delay", 0.01))
        return json.dumps({"result": args})

    def calls_to(self, function):
        return [c for c in self.calls if c[0] == function]

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


class ConnectionRobustnessTests(unittest.TestCase):
    def setUp(self):
        self.bridge = FakeBridge()
        self.addCleanup(self._stop_bridge)
        self.conn = FreeCADConnection(port=self.bridge.port, timeout=0.6)

    def _stop_bridge(self):
        try:
            self.bridge.stop()
        except Exception:
            pass

    def test_round_trip_keeps_unusual_and_large_payloads_intact(self):
        payloads = {
            "umlauts": "Gehäuse Größe ÄÖÜ ß µm Ø25",
            "quotes_newlines": 'a "b" \'c\'\nzeile2\t<xml> &amp; ]]>',
            "unicode": "emoji \U0001F527 and \u0000-free control \x1f",
            "large": "x" * 1_000_000,
            "nested": {"list": [1, 2.5, None, True, {"k": "v"}]},
        }
        for name, payload in payloads.items():
            with self.subTest(payload=name):
                self.assertEqual(self.conn.call_function("m", "echo", value=payload), {"value": payload})

    def test_timeout_raises_once_and_is_never_retried(self):
        started = time.monotonic()
        with self.assertRaises(OSError):  # socket.timeout / TimeoutError
            self.conn.call_function("m", "slow", seconds=3)
        self.assertLess(time.monotonic() - started, 2.5)
        self.assertEqual(len(self.bridge.calls_to("slow")), 1, "a timed-out call must not be sent again")
        self.assertEqual(self.conn.call_function("m", "echo", value=1), {"value": 1})  # next call works

    def test_unreachable_bridge_reports_connection_error_quickly(self):
        self.bridge.stop()
        started = time.monotonic()
        with self.assertRaises(ConnectionError):
            self.conn.call_function("m", "echo")
        self.assertLess(time.monotonic() - started, 3)

    def test_reconnects_after_bridge_restart_on_same_port(self):
        self.assertEqual(self.conn.call_function("m", "echo", value="a"), {"value": "a"})
        port = self.bridge.port
        self.bridge.stop()
        with self.assertRaises(ConnectionError):
            self.conn.call_function("m", "echo", value="down")
        self.bridge = FakeBridge(port=port)
        self.addCleanup(self._stop_bridge)
        self.assertEqual(self.conn.call_function("m", "echo", value="b"), {"value": "b"})

    def test_connection_dropped_mid_request_raises_and_next_call_recovers(self):
        with self.assertRaises(Exception):
            self.conn.call_function("m", "drop")
        self.assertEqual(len(self.bridge.calls_to("drop")), 1, "a dropped call must not be replayed")
        self.assertEqual(self.conn.call_function("m", "echo", value=2), {"value": 2})

    def test_non_json_reply_is_an_error_not_a_hang_or_silent_success(self):
        with self.assertRaises(ValueError):
            self.conn.call_function("m", "garbage")
        self.assertEqual(self.conn.call_function("m", "echo", value=3), {"value": 3})

    def test_structured_bridge_error_keeps_code_and_connection_stays_usable(self):
        with self.assertRaises(FreeCADRemoteError) as caught:
            self.conn.call_function("m", "error")
        self.assertEqual(caught.exception.code, "kernel_error")
        self.assertEqual(self.conn.call_function("m", "echo", value=4), {"value": 4})

    def test_concurrent_callers_each_get_their_own_answer(self):
        # The MCP server shares one connection between worker threads; replies must never cross.
        results, errors = {}, []

        def worker(index):
            try:
                for step in range(10):
                    token = f"{index}-{step}"
                    reply = self.conn.call_function("m", "echo_delayed", token=token, delay=0.005)
                    results[token] = reply["token"]
            except Exception as exc:  # noqa: BLE001 - collected and asserted below
                errors.append(f"worker {index}: {type(exc).__name__}: {exc}")

        self.conn.timeout = 10
        self.conn.connect()
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 80)
        self.assertTrue(all(key == value for key, value in results.items()))

    def test_connected_state_is_visible_from_other_threads(self):
        # get_status asks is_connected directly; the MCP SDK may run it in a different worker thread than connect.
        self.assertTrue(self.conn.connect())
        seen = []
        thread = threading.Thread(target=lambda: seen.append(self.conn.is_connected))
        thread.start()
        thread.join(30)
        self.assertEqual(seen, [True])
        fresh = FreeCADConnection(host=self.conn.host, port=self.conn.port, timeout=5)
        self.assertFalse(fresh.is_connected)  # never connected: still reported as not connected


class ConnectFailureReasonTests(unittest.TestCase):
    def test_nobody_listening(self):
        bridge = FakeBridge()
        port = bridge.port
        bridge.server.shutdown()
        bridge.server.server_close()
        connection = FreeCADConnection(port=port, timeout=5)
        self.assertFalse(connection.connect())
        self.assertIn("refused", connection.failure)  # on Windows the refusal takes about 2 s

    def test_listening_but_not_answering(self):
        silent = socket.create_server(("127.0.0.1", 0))  # accepts into the backlog, never answers
        self.addCleanup(silent.close)
        connection = FreeCADConnection(port=silent.getsockname()[1], timeout=0.3)
        self.assertFalse(connection.connect())
        self.assertIn("busy or blocked", connection.failure)
        with self.assertRaises(ConnectionError) as caught:
            connection.ensure_connected()
        self.assertIn("busy or blocked", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
