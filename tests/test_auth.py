"""Host tests for the opt-in bridge token (docs/archive/CI_PLAN.md A3, docs/CONTRACTS.md "Bridge-Token")."""

import importlib.util
import os
import sys
import threading
import unittest
import xmlrpc.client
from pathlib import Path
from unittest import mock
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
_spec = importlib.util.spec_from_file_location("auth", ROOT / "freecad_addon" / "freecad_ai_bridge" / "auth.py")
auth = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(auth)

from freecad_mcp import connection  # noqa: E402

TOKEN = "k3y-0123456789abcdef-XYZ"
ENV = {auth.TOKEN_ENVIRONMENT: TOKEN}


class GuardedHandler(SimpleXMLRPCRequestHandler):
    """Same guard call as freecad_ai_bridge.rpc_server.RequestHandler.do_POST."""

    rpc_paths = ("/RPC2",)

    def do_POST(self):
        if auth.reject_unauthorized(self):
            return
        super().do_POST()


class TokenRuleTests(unittest.TestCase):
    def test_off_without_token(self):
        for environ in ({}, {auth.TOKEN_ENVIRONMENT: ""}):
            self.assertIsNone(auth.required_token(environ))
            self.assertTrue(auth.is_authorized(None, environ))
            self.assertTrue(auth.is_authorized("anything", environ))
            self.assertIsNone(auth.bearer_header(environ))
            self.assertEqual(auth.describe(environ)["token_required"], False)

    def test_malformed_token_is_an_error_never_a_silent_fallback(self):
        for bad in ("short", "x" * 15, " " + TOKEN, TOKEN + " ", "has space inside-token", "tab\tinside-token-xx", "x" * 513):
            with self.assertRaises(ValueError, msg=repr(bad)) as raised:
                auth.required_token({auth.TOKEN_ENVIRONMENT: bad})
            self.assertNotIn(bad.strip() or "~", str(raised.exception) if len(bad.strip()) > 20 else "")  # long values are not echoed

    def test_authorization_decisions(self):
        self.assertTrue(auth.is_authorized(f"Bearer {TOKEN}", ENV))
        self.assertTrue(auth.is_authorized(f"bearer {TOKEN}", ENV))  # scheme is case-insensitive
        for header in (None, "", TOKEN, f"Basic {TOKEN}", "Bearer ", "Bearer wrong-token-0123456789", f"Bearer {TOKEN}x",
                       f"Bearer  {TOKEN}", f"Bearer {TOKEN[:-1]}", 5):
            self.assertFalse(auth.is_authorized(header, ENV), repr(header))
        self.assertEqual(auth.bearer_header(ENV), f"Bearer {TOKEN}")

    def test_comparison_is_constant_time(self):
        with mock.patch.object(auth.hmac, "compare_digest", wraps=auth.hmac.compare_digest) as compare:
            auth.is_authorized(f"Bearer {TOKEN}", ENV)
        compare.assert_called_once()


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = SimpleXMLRPCServer(("127.0.0.1", 0), requestHandler=GuardedHandler, allow_none=True, logRequests=False)
        cls.server.register_function(lambda: "pong", "ping")
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/RPC2"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_matrix(self):
        def call(client_token, bridge_token):
            # the bridge reads its token per request from the environment; the client sends its own from the same process env,
            # so switch the variable between "sides" by patching auth.required_token for the bridge and the env for the client
            bridge_env = {auth.TOKEN_ENVIRONMENT: bridge_token} if bridge_token else {}
            client_env = {connection.TOKEN_ENVIRONMENT: client_token} if client_token else {}
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop(auth.TOKEN_ENVIRONMENT, None)
                os.environ.update(client_env)
                client = xmlrpc.client.ServerProxy(self.url, transport=connection._TimeoutTransport(5))
                with mock.patch.object(auth, "required_token", lambda environ=None: bridge_env.get(auth.TOKEN_ENVIRONMENT) or None):
                    return client.ping()

        self.assertEqual(call(None, None), "pong")  # default: no token anywhere, unchanged
        self.assertEqual(call(TOKEN, None), "pong")  # a client token is harmless against an open bridge
        self.assertEqual(call(TOKEN, TOKEN), "pong")
        for client_token in (None, "wrong-token-0123456789"):
            with self.assertRaises(xmlrpc.client.ProtocolError) as raised:
                call(client_token, TOKEN)
            self.assertEqual(raised.exception.errcode, 401)
            self.assertNotIn(TOKEN, str(raised.exception))

    def test_connection_reports_auth_failure_without_the_token(self):
        host, port = self.server.server_address
        with mock.patch.object(auth, "required_token", lambda environ=None: TOKEN):
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop(connection.TOKEN_ENVIRONMENT, None)
                client = connection.FreeCADConnection(host=host, port=port, timeout=5)
                self.assertFalse(client.connect())
                self.assertTrue(client.auth_failed)
                with self.assertRaises(ConnectionError) as raised:
                    client.ensure_connected()
                self.assertIn("FREECAD_MCP_TOKEN", str(raised.exception))
                self.assertNotIn(TOKEN, str(raised.exception))
                os.environ[connection.TOKEN_ENVIRONMENT] = TOKEN
                good = connection.FreeCADConnection(host=host, port=port, timeout=5)
                self.assertTrue(good.connect())
                self.assertFalse(good.auth_failed)

    def test_invalid_client_token_is_rejected_before_sending(self):
        with mock.patch.dict(os.environ, {connection.TOKEN_ENVIRONMENT: "short"}):
            with self.assertRaises(ValueError):
                connection.bearer_header()


if __name__ == "__main__":
    unittest.main()
