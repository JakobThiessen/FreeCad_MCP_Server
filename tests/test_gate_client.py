"""The shared gate client must read 1.x and 2.0 results alike and refuse calls without a document (docs/V2_CONTRACT.md, V2b)."""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from mcp import ClientSession
from mcp.types import CallToolResult, TextContent

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import gate_client  # noqa: E402
from freecad_mcp import server  # noqa: E402
from freecad_mcp.schema import DOCUMENT_FALLBACK_TOOLS  # noqa: E402

ERROR = {"code": "object_not_found", "message": "missing", "cause": "", "references": [], "retryable": False, "state": "unchanged",
         "rollback_error": None, "diagnostics": None}


def legacy(value, error=False):
    text = value if isinstance(value, str) else json.dumps(value)
    return CallToolResult(content=[TextContent(type="text", text=text)], structured_content=None if error else {"result": text}, is_error=error)


def contract(data=None, error=None, version="2.0"):
    found = {"contract_version": version, "status": "error" if error else "success", "data": data, "references": [], "warnings": [], "error": error}
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(found))], structured_content=found,
                          is_error=version == "2.0" and error is not None)


class ResultFormats(unittest.TestCase):
    """1.x results still occur when stage12c_operations runs the old host package."""

    def test_success_data_is_the_same_in_both_formats(self):
        for data, *variants in (({"name": "Box"}, legacy({"name": "Box"}), contract({"name": "Box"}, version="1.0"), contract({"name": "Box"})),
                                ([{"name": "Box"}], legacy([{"name": "Box"}]), contract({"objects": [{"name": "Box"}]})),
                                ([], legacy([]), contract({"objects": []})),
                                ({"reference": {}, "objects": []}, contract({"reference": {}, "objects": []}))):
            for variant in variants:
                self.assertFalse(gate_client.failed(variant))
                self.assertEqual(gate_client.payload(variant), data)

    def test_errors_are_recognized_in_both_formats(self):
        for variant in (contract(error=ERROR, version="1.0"), contract(error=ERROR)):
            self.assertTrue(gate_client.failed(variant))
            self.assertFalse(gate_client.rejected_by_schema(variant))
            self.assertEqual(gate_client.result_of(variant)["error"]["code"], "object_not_found")
            with self.assertRaises(AssertionError):
                gate_client.payload(variant)
        self.assertTrue(gate_client.failed(legacy("FreeCAD error: length must be positive", error=True)))

    def test_schema_error_stays_without_an_envelope(self):
        self.assertTrue(gate_client.rejected_by_schema(legacy("1 validation error for part_box", error=True)))

    def test_is_error_must_match_the_contract_version(self):
        for version, status, is_error in (("1.0", "error", True), ("2.0", "error", False), ("2.0", "success", True)):
            found = {"contract_version": version, "status": status, "data": None}
            with self.assertRaises(AssertionError):
                gate_client.envelope(CallToolResult(content=[], structured_content=found, is_error=is_error))

    def test_connect_and_status_in_both_formats(self):
        for variant, ok in ((legacy("Connected to FreeCAD 1.1.4 at 127.0.0.1:9876"), True), (contract({"port": 1}), True),
                            (legacy("Failed to connect to FreeCAD"), False), (contract(error=ERROR), False)):
            self.assertEqual(gate_client.connected(variant), ok)
        for variant, ok in ((legacy({"documents": {}}), True), (contract({"connected": True}), True),
                            (legacy("Not connected to FreeCAD."), False), (contract({"connected": False}), False)):
            self.assertEqual(gate_client.bridge_connected(variant), ok)


class DocumentGuard(unittest.IsolatedAsyncioTestCase):
    def session(self):
        session = gate_client.GateSession.__new__(gate_client.GateSession)
        session._document_parameters = {"part_box": "doc_name", "save_document": "name"}
        return session

    async def test_guard_covers_exactly_the_tools_with_a_fallback(self):
        found = gate_client.document_parameters(await server.mcp.list_tools())
        self.assertTrue(found)
        self.assertLessEqual(set(found), set(DOCUMENT_FALLBACK_TOOLS))
        self.assertEqual(found["save_document"], "name")
        self.assertNotIn("inspect_document", found)

    async def test_call_without_document_is_refused_before_it_is_sent(self):
        with patch.object(ClientSession, "call_tool", AsyncMock(return_value=legacy({}))) as sent, \
                patch.dict("os.environ", {"FREECAD_GATE_DOCUMENT_LOG": ""}):
            for tool, arguments in (("part_box", {"length": 1}), ("part_box", {"doc_name": None}), ("save_document", {"doc_name": "A"})):
                with self.assertRaisesRegex(AssertionError, "requires the document"):
                    await self.session().call_tool(tool, arguments)
            sent.assert_not_awaited()
            await self.session().call_tool("part_box", {"doc_name": "A"})
            await self.session().call_tool("get_status", {})
            with gate_client.document_omitted("test of the fallback"):
                await self.session().call_tool("part_box", {})
            self.assertEqual(sent.await_count, 3)
            with self.assertRaises(AssertionError):
                await self.session().call_tool("part_box", {})


if __name__ == "__main__":
    unittest.main()
