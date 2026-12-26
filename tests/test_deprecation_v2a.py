"""Host tests for the 1.x announcement of version 2.0 (docs/V2_CONTRACT.md, V2a): calls without a document warn, others stay as they are."""

import asyncio
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freecad_mcp import schema, server  # noqa: E402 - sys.path must be set before this import
from freecad_mcp.connection import FreeCADRemoteError  # noqa: E402 - sys.path must be set before this import

PNG = "iVBORw0KGgo="
COUNT_CODE = """
import asyncio, json
from freecad_mcp import schema, server
tools = [t.model_dump(by_alias=True) for t in asyncio.run(server.mcp.list_tools())]
def props(t, key): return (t.get(key) or {}).get("properties", {})
other = [t["name"] for t in tools if "contract_version" not in props(t, "outputSchema")]
optional = [t["name"] for t in tools if "doc_name" in props(t, "inputSchema") and "doc_name" not in t["inputSchema"].get("required", [])]
print(json.dumps([len(tools), len(other), sorted(optional), sorted(schema.DOCUMENT_FALLBACK_TOOLS)]))
"""


def bridge_result(module, function, **arguments):
    if function == "list_objects":
        return [{"name": "Box"}]
    if function == "get_screenshot":
        return {"image_base64": PNG, "width": 1, "height": 1, "format": "png"}
    return {"name": "Box", "volume": 0.1, "label": "Gehäuse"}


def call(tool, **arguments):
    return asyncio.run(server.mcp.call_tool(tool, arguments))


class DocumentWarningTests(unittest.TestCase):
    def test_registry_count_of_the_contract(self):
        done = subprocess.run([sys.executable, "-B", "-c", COUNT_CODE], capture_output=True, text=True, timeout=180, env={
            **os.environ, "PYTHONPATH": str(ROOT / "src"), "FREECAD_MCP_TOOLSETS": "all,bim,fem,procurement,cam,coordination"})
        self.assertEqual(done.returncode, 0, done.stderr)
        total, other, optional, fallback = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertEqual((total, other, len(optional)), (275, 127, 119))
        self.assertEqual(fallback, sorted(optional + ["save_document"]))

    def test_every_fallback_tool_warns_without_document_and_is_unchanged_with_it(self):
        import inspect
        self.assertEqual(len(schema.DOCUMENT_FALLBACK_TOOLS), 120)
        for name, parameter in schema.DOCUMENT_FALLBACK_TOOLS.items():
            raw = getattr(server, name)
            registered = schema._serialized(raw)
            arguments = {p.name: MagicMock() if p.default is inspect.Parameter.empty else p.default
                         for p in inspect.signature(raw).parameters.values()}
            with self.subTest(tool=name), patch.object(server._conn, "call_function", side_effect=bridge_result) as bridge:
                plain, warned = raw(**arguments), registered(**arguments)
                self.assertEqual(bridge.call_args_list[0], bridge.call_args_list[1])  # the bridge call itself does not change
                self.assertIn(f"{parameter} was omitted", str(warned))
                if name not in {"list_objects", "screenshot"}:
                    payload = json.loads(warned)
                    self.assertIn("2.0", payload.pop("deprecation_warning"))
                    self.assertEqual(payload, json.loads(plain))
                arguments[parameter] = "Doc"
                plain, silent = raw(**arguments), registered(**arguments)
                if name == "screenshot":
                    self.assertEqual((type(silent), silent.data), (type(plain), plain.data))
                else:
                    self.assertEqual(silent, plain)

    def test_wire_format_of_object_list_and_image_results(self):
        with patch.object(server._conn, "call_function", side_effect=bridge_result):
            box = call("part_box", length=1, width=1, height=1)
            self.assertEqual(len(box.content), 1)
            self.assertIn("deprecation_warning", json.loads(box.content[0].text))
            self.assertEqual(box.structured_content, {"result": box.content[0].text})

            listing, listing_named = call("list_objects"), call("list_objects", doc_name="Doc")
            self.assertEqual(json.loads(listing.content[0].text), [{"name": "Box"}])  # still a list for existing callers
            self.assertEqual(listing.content[0].text, listing_named.content[0].text)
            self.assertEqual(listing.structured_content, listing_named.structured_content)
            self.assertIn("doc_name was omitted", listing.content[1].text)
            self.assertEqual(len(listing_named.content), 1)

            image, image_named = call("screenshot"), call("screenshot", doc_name="Doc")
            self.assertEqual(image.content[0], image_named.content[0])
            self.assertEqual((image.content[0].type, image.content[1].type, len(image_named.content)), ("image", "text", 1))

            self.assertIn("name was omitted", json.loads(call("save_document").content[0].text)["deprecation_warning"])
            self.assertNotIn("deprecation_warning", call("save_document", name="Doc").content[0].text)

    def test_errors_and_tools_without_fallback_do_not_warn(self):
        with patch.object(server._conn, "call_function", side_effect=FreeCADRemoteError("No active document", "document_not_found")):
            with self.assertRaises(Exception) as caught:
                call("part_box", length=1, width=1, height=1)
        self.assertNotIn("omitted", str(caught.exception))
        for name in ("create_document", "open_document", "close_document", "connect", "get_status", "get_capabilities", "capture_view"):
            self.assertNotIn(name, schema.DOCUMENT_FALLBACK_TOOLS)

    def test_capabilities_announce_both_changes(self):
        with patch.object(server._conn, "call_function", return_value={"bridge_api_version": server.EXPECTED_BRIDGE_API_VERSION}):
            report = server.get_capabilities().data["deprecations"]
        self.assertEqual([item["change"] for item in report], ["document_required", "uniform_results"])
        self.assertEqual({item["removed_in"] for item in report}, {"2.0.0"})
        self.assertEqual(report[0]["affected_tools"], len(schema.DOCUMENT_FALLBACK_TOOLS))


if __name__ == "__main__":
    unittest.main()
