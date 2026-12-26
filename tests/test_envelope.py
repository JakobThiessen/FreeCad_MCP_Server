"""Host tests for the uniform result envelope of version 2.0 (docs/V2_CONTRACT.md, V2c) and the warning about a missing document."""

import asyncio
import inspect
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freecad_mcp import contracts, schema, server  # noqa: E402 - sys.path must be set before this import
from freecad_mcp.connection import FreeCADRemoteError  # noqa: E402 - sys.path must be set before this import

PNG = "iVBORw0KGgo="
COUNT_CODE = """
import asyncio, json, sys
from freecad_mcp import schema, server
tools = [t.model_dump(by_alias=True, mode="json", exclude_none=True) for t in asyncio.run(server.mcp.list_tools())]
json.dump({"tools": tools, "fallback": sorted(schema.DOCUMENT_FALLBACK_TOOLS)}, sys.stdout)
"""
IMAGE_TOOLS = {"screenshot", "capture_view"}
NAMES = {"doc_name": "Doc", "obj_name": "Object", "sketch_name": "Sketch"}


def registry(toolsets):
    done = subprocess.run([sys.executable, "-B", "-c", COUNT_CODE], capture_output=True, text=True, timeout=180, env={
        **os.environ, "PYTHONPATH": str(ROOT / "src"), "FREECAD_MCP_TOOLSETS": toolsets, "PYTHONIOENCODING": "utf-8"}, encoding="utf-8")
    if done.returncode:
        raise AssertionError(done.stderr)
    return json.loads(done.stdout)


def bridge_result(module, function, **arguments):
    if function == "list_objects":
        return [{"name": "Box"}]
    if function in {"get_screenshot", "capture_view"}:
        return {"image_base64": PNG, "width": 1, "height": 1, "format": "png", "reference": {"document": "Doc"}}
    return {"name": "Box", "volume": 0.1, "label": "Gehäuse", "nested": {"list": [1, None, True]}}


def call(tool, **arguments):
    return asyncio.run(server.mcp.call_tool(tool, arguments))


def arguments_of(function, **chosen):
    """Named arguments as the SDK passes them; required ones that do not matter for the result are mocks."""
    found = {}
    for parameter in inspect.signature(function).parameters.values():
        required = parameter.default is inspect.Parameter.empty
        found[parameter.name] = NAMES.get(parameter.name, MagicMock()) if required else parameter.default
    return {**found, **chosen}


def contract_references():
    """Tool -> reference column of the four tables of regular tools in the contract."""
    text = (ROOT / "docs" / "V2_CONTRACT.md").read_text(encoding="utf-8")
    text = text[text.index("### Regelfall"):text.index("### Sonderfaelle")]
    return {tool: reference.strip("`") for tool, reference in re.findall(r"^\| `(\w+)` \| .* \| (`[\w.]+`|Dokument) \|$", text, re.MULTILINE)}


class EnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.every = registry("all,bim,fem,procurement,cam,coordination")
        cls.references = contract_references()

    def check(self, result):
        """The rules every result follows; returns the envelope."""
        found = result.structured_content
        self.assertEqual(set(found), set(contracts.OUTPUT_SCHEMA["required"]))
        self.assertEqual(found["contract_version"], "2.0")
        self.assertEqual(json.loads(result.content[0].text), found)
        self.assertEqual(result.is_error, found["status"] == "error")
        self.assertEqual(found["error"] is None, not result.is_error)
        return found

    def test_registry_count_of_the_contract(self):
        tools = self.every["tools"]
        optional = [t["name"] for t in tools if "doc_name" in t["inputSchema"].get("properties", {})
                    and "doc_name" not in t["inputSchema"].get("required", [])]
        self.assertEqual((len(tools), len(optional)), (275, 119))
        self.assertEqual({t["name"] for t in tools if t.get("outputSchema") != contracts.OUTPUT_SCHEMA}, set())
        self.assertEqual(self.every["fallback"], sorted(optional + ["save_document"]))

    def test_default_tool_list_is_smaller_than_before(self):
        self.assertLessEqual(len(json.dumps(registry("all")["tools"])), 708_925)  # size of 1.x after V2a

    def test_published_schema_describes_the_model(self):
        self.assertEqual(set(contracts.OUTPUT_SCHEMA["properties"]), set(contracts.ContractResponse.model_fields))

    def test_every_regular_tool_keeps_its_data_and_names_the_affected_object(self):
        self.assertEqual(len(self.references), 117)
        targets = {"data.name": {"document": "Doc", "object": "Box"}, "Dokument": {"document": "Doc", "object": None},
                   "obj_name": {"document": "Doc", "object": "Object"}, "sketch_name": {"document": "Doc", "object": "Sketch"}}
        for name, reference in self.references.items():
            function = getattr(server, name)
            with self.subTest(tool=name), patch.object(server._conn, "call_function", side_effect=bridge_result):
                found = self.check(schema._serialized(function)(**arguments_of(function, doc_name="Doc")))
                self.assertEqual(found["data"], bridge_result("", ""))  # exactly the JSON 1.x returned as text
                self.assertEqual((found["references"], found["warnings"]), ([targets[reference]], []))

    def test_every_tool_reports_failures_with_the_details_of_the_bridge(self):
        details = {"code": "object_not_found", "message": "No object Box", "cause": "BridgeError", "state": "unchanged",
                   "references": [{"document": "Doc", "object": "Box"}], "retryable": False, "rollback_error": None}
        failure = FreeCADRemoteError(details["message"], details["code"], details)
        bridge = MagicMock(is_connected=True)
        for method in ("call_function", "execute", "start_job", "get_job", "cancel_job", "get_document_state", "claim_document",
                       "release_document", "get_document_locks", "get_activity_log"):
            getattr(bridge, method).side_effect = failure
        names = [t["name"] for t in self.every["tools"] if t["name"] != "connect"]
        self.assertEqual(len(names), 274)
        for name in names:
            function = getattr(server, name)
            with self.subTest(tool=name), patch.object(server, "_conn", bridge):
                result = schema._serialized(function)(**arguments_of(function))
                found = self.check(result)
                self.assertTrue(result.is_error)
                self.assertEqual({key: found["error"][key] for key in details}, details)
                self.assertEqual((found["references"], found["data"]), (details["references"], None))

    def test_special_tools(self):
        with patch.object(server._conn, "call_function", side_effect=bridge_result):
            self.assertEqual(self.check(call("list_objects", doc_name="Doc"))["data"], {"objects": [{"name": "Box"}]})
            for name in IMAGE_TOOLS:
                result = call(name, doc_name="Doc")
                found = self.check(result)
                self.assertEqual([content.type for content in result.content], ["text", "image"])
                self.assertEqual(result.content[1].data, PNG)
                self.assertNotIn(PNG, result.content[0].text)
                self.assertEqual((found["data"]["width"], found["references"][0]["document"]), (1, "Doc"))
            for name, arguments, references in [("create_document", {"name": "Wish"}, ["Box"]), ("open_document", {"path": "C:/a.FCStd"}, ["Box"]),
                                                ("save_document", {"name": "Box"}, ["Box"]), ("close_document", {"name": "Box"}, [])]:
                found = self.check(call(name, **arguments))
                self.assertEqual([item["document"] for item in found["references"]], references)
                self.assertEqual(found["data"], bridge_result("", ""))
        with patch.object(server._conn, "execute", return_value=42):
            self.assertEqual(self.check(call("execute_python", code="result = 42"))["data"], {"result": 42})

    def test_connection_tools(self):
        with patch.object(server, "_conn", MagicMock(is_connected=False)):
            found = self.check(call("get_status"))
            self.assertEqual(found["data"], {"connected": False, "documents": {}, "active_document": None})
            self.assertIn("Not connected", found["warnings"][0])
        state = {"documents": {"Doc": {}}, "active_document": "Doc"}
        with patch.object(server, "_conn", MagicMock(is_connected=True, get_document_state=lambda: state)):
            self.assertEqual(self.check(call("get_status"))["data"], {"connected": True, **state})
        before = server._conn
        try:
            for connected, rejected, expected in [(True, False, None), (False, False, "Is FreeCAD running"), (False, True, "FREECAD_MCP_TOKEN")]:
                bridge = MagicMock(auth_failed=rejected, connect=lambda: connected, get_version=lambda: "1.1.4")
                with self.subTest(expected=expected), patch.object(server, "FreeCADConnection", return_value=bridge):
                    found = self.check(call("connect", port=1))
                    if expected:
                        self.assertEqual(found["error"]["code"], "transport_error")
                        self.assertIn(expected, found["error"]["message"])
                    else:
                        self.assertEqual(found["data"], {"freecad_version": "1.1.4", "host": "127.0.0.1", "port": 1})
        finally:
            server._conn = before

    def test_failures_without_bridge_details_get_a_code(self):
        for error, code in [(ConnectionError("gone"), "transport_error"), (TimeoutError("slow"), "transport_error"),
                            (ValueError("bad number"), "invalid_arguments"), (json.JSONDecodeError("bad answer", "", 0), "operation_failed"),
                            (KeyError("name"), "operation_failed"), (FreeCADRemoteError("old bridge"), "legacy_error")]:
            with self.subTest(error=error), patch.object(server._conn, "call_function", side_effect=error):
                found = self.check(call("part_box", length=1, width=1, height=1, doc_name="Doc"))
                self.assertEqual((found["error"]["code"], found["error"]["state"]), (code, "unknown"))
                self.assertTrue(found["error"]["message"])

    def test_numbers_that_are_not_finite_become_null_with_a_warning(self):
        with patch.object(server._conn, "call_function", return_value={"name": "Box", "volume": float("nan"), "list": [float("inf"), 1.5]}):
            result = call("part_box", length=1, width=1, height=1, doc_name="Doc")
        found = self.check(result)
        self.assertEqual(found["data"], {"name": "Box", "volume": None, "list": [None, 1.5]})
        self.assertEqual(found["warnings"], [contracts.NON_FINITE_WARNING])

    def test_schema_errors_stay_without_envelope_and_do_not_reach_the_bridge(self):
        with patch.object(server._conn, "call_function") as bridge:
            with self.assertRaises(Exception) as caught:
                call("part_box", length=0, width=1, height=1, doc_name="Doc")
        self.assertIn("validation error", str(caught.exception))
        bridge.assert_not_called()


class MissingDocumentTests(unittest.TestCase):
    """Until V2d the document may still be left out; every such success warns."""

    def test_every_fallback_tool_warns_only_without_document(self):
        self.assertEqual(len(schema.DOCUMENT_FALLBACK_TOOLS), 120)
        for name, parameter in schema.DOCUMENT_FALLBACK_TOOLS.items():
            function = getattr(server, name)
            registered = schema._serialized(function)
            with self.subTest(tool=name), patch.object(server._conn, "call_function", side_effect=bridge_result):
                omitted = registered(**arguments_of(function)).structured_content
                named = registered(**arguments_of(function, **{parameter: "Doc"})).structured_content
                self.assertEqual(omitted["data"], named["data"])
                self.assertEqual(named["warnings"], [])
                self.assertEqual(len(omitted["warnings"]), 1)
                self.assertIn(f"{parameter} was omitted", omitted["warnings"][0])

    def test_failures_do_not_warn(self):
        with patch.object(server._conn, "call_function", side_effect=FreeCADRemoteError("No active document", "document_not_found")):
            self.assertEqual(call("part_box", length=1, width=1, height=1).structured_content["warnings"], [])

    def test_capabilities_announce_the_change(self):
        with patch.object(server._conn, "call_function", return_value={"bridge_api_version": server.EXPECTED_BRIDGE_API_VERSION, "contract_version": "1.0"}):
            data = server.get_capabilities().data
        self.assertEqual(data["contract_version"], "2.0")
        self.assertEqual([item["change"] for item in data["deprecations"]], ["document_required"])
        self.assertEqual(data["deprecations"][0]["affected_tools"], len(schema.DOCUMENT_FALLBACK_TOOLS))


if __name__ == "__main__":
    unittest.main()
