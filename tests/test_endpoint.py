"""Host tests for the per-agent bridge endpoint (docs/archive/CI_PLAN.md, A1)."""

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
_spec = importlib.util.spec_from_file_location("endpoint", ROOT / "freecad_addon" / "freecad_ai_bridge" / "endpoint.py")
endpoint = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(endpoint)

from freecad_mcp import connection  # noqa: E402


class EndpointTests(unittest.TestCase):
    def test_addon_defaults_and_overrides(self):
        self.assertEqual(endpoint.resolve_endpoint(environ={}), ("127.0.0.1", 9875))
        self.assertEqual(endpoint.resolve_endpoint("127.0.0.1", 9000, environ={}), ("127.0.0.1", 9000))
        self.assertEqual(endpoint.resolve_endpoint("127.0.0.1", 9000, environ={"FREECAD_MCP_PORT": "9911"}),
                         ("127.0.0.1", 9911))
        self.assertEqual(endpoint.resolve_endpoint(environ={"FREECAD_MCP_HOST": "localhost", "FREECAD_MCP_PORT": " 9912 "}),
                         ("localhost", 9912))

    def test_invalid_port_is_an_error_not_a_fallback(self):
        for bad in ("abc", "0", "70000", "-1"):
            with self.assertRaises(ValueError, msg=bad):
                endpoint.resolve_endpoint(environ={"FREECAD_MCP_PORT": bad})

    def test_server_connection_follows_the_environment(self):
        old = {key: connection.os.environ.get(key) for key in ("FREECAD_MCP_HOST", "FREECAD_MCP_PORT")}
        try:
            connection.os.environ.pop("FREECAD_MCP_HOST", None)
            connection.os.environ.pop("FREECAD_MCP_PORT", None)
            self.assertEqual(connection.default_endpoint(), ("127.0.0.1", 9875))
            self.assertEqual(connection.FreeCADConnection().url, "http://127.0.0.1:9875/RPC2")
            connection.os.environ["FREECAD_MCP_PORT"] = "9921"
            self.assertEqual(connection.FreeCADConnection().url, "http://127.0.0.1:9921/RPC2")
            self.assertEqual(connection.FreeCADConnection(port=9999).url, "http://127.0.0.1:9999/RPC2")
            connection.os.environ["FREECAD_MCP_PORT"] = "nope"
            with self.assertRaises(ValueError):
                connection.default_endpoint()
        finally:
            for key, value in old.items():
                if value is None:
                    connection.os.environ.pop(key, None)
                else:
                    connection.os.environ[key] = value


if __name__ == "__main__":
    unittest.main()
