"""Host tests for opt-in document locks (docs/archive/CI_PLAN.md A2, docs/CONTRACTS.md "Document locks")."""

import ast
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "freecad_addon" / "freecad_ai_bridge"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "freecad_addon"))

_spec = importlib.util.spec_from_file_location("freecad_ai_bridge.locks", BRIDGE / "locks.py")
locks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(locks)

from freecad_mcp import connection, schema  # noqa: E402

CALL = ("freecad_ai_bridge.part_ops", "make_box")


class LockTests(unittest.TestCase):
    def setUp(self):
        locks._reset_for_tests()
        patcher = mock.patch.dict(os.environ, {locks.LOCKS_ENVIRONMENT: "1"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_off_by_default_changes_nothing(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(locks.LOCKS_ENVIRONMENT, None)
            self.assertFalse(locks.enabled())
            locks.enforce(*CALL, json.dumps({"doc_name": "D"}), agent="b")  # no error
            with self.assertRaises(locks.BridgeError) as raised:
                locks.claim("D", "a")
            self.assertEqual(raised.exception.code, "locks_disabled")

    def test_claim_blocks_foreign_writes_but_not_reads(self):
        locks.claim("D", "a", 60)
        with self.assertRaises(locks.BridgeError) as raised:
            locks.enforce(*CALL, json.dumps({"doc_name": "D"}), agent="b")
        error = raised.exception
        self.assertEqual(error.code, "document_locked")
        self.assertEqual(error.references, [{"document": "D"}])
        self.assertEqual(error.diagnostics["owner"], "a")
        self.assertEqual(set(error.diagnostics), {"document", "owner", "since", "expires_at", "requested_by"})
        locks.enforce(*CALL, json.dumps({"doc_name": "D"}), agent="a")  # owner writes
        locks.enforce(*CALL, json.dumps({"doc_name": "Other"}), agent="b")  # unclaimed document stays free
        for read in (("freecad_ai_bridge.document_ops", "inspect_document"), ("freecad_ai_bridge.view_ops", "export_step"),
                     ("freecad_ai_bridge.operations", "list_objects_page")):
            locks.enforce(*read, json.dumps({"doc_name": "D"}), agent="b")
        locks.enforce("freecad_ai_bridge.operations", "create_document", json.dumps({"name": "D"}), agent="b")

    def test_write_without_document_needs_one_while_foreign_claims_exist(self):
        locks.enforce(*CALL, json.dumps({"length": 1}), agent="b")  # no claims: unchanged behaviour
        locks.claim("D", "a")
        with self.assertRaises(locks.BridgeError) as raised:
            locks.enforce("freecad_ai_bridge.view_ops", "undo", json.dumps({}), agent="b")
        self.assertEqual(raised.exception.code, "document_required")
        self.assertEqual(raised.exception.references, [{"document": "D"}])
        locks.enforce("freecad_ai_bridge.view_ops", "undo", json.dumps({}), agent="a")  # the claim owner is not affected
        locks.enforce("freecad_ai_bridge.document_ops", "inspect_document", json.dumps({}), agent="b")  # reads stay free
        locks.enforce("freecad_ai_bridge.operations", "create_document", json.dumps({"name": "N"}), agent="b")
        locks.enforce("freecad_ai_bridge.operations", "execute_batch", json.dumps({"steps": []}), agent="b")  # validated by the batch itself

    def test_save_close_use_name_argument(self):
        locks.claim("D", "a")
        for function in ("save_document", "close_document"):
            with self.assertRaises(locks.BridgeError):
                locks.enforce("freecad_ai_bridge.operations", function, json.dumps({"name": "D"}), agent="b")

    def test_batch_checks_every_step_document_and_preview_is_free(self):
        locks.claim("D2", "a")
        steps = [{"id": "s1", "operation": "part_box", "doc_name": "D1", "arguments": {}},
                 {"id": "s2", "operation": "part_box", "doc_name": "D2", "arguments": {}}]
        with self.assertRaises(locks.BridgeError):
            locks.enforce("freecad_ai_bridge.operations", "execute_batch", json.dumps({"steps": steps, "atomic": False}), agent="b")
        locks.enforce("freecad_ai_bridge.operations", "execute_batch",
                      json.dumps({"steps": steps, "atomic": False, "preview": True}), agent="b")

    def test_extend_release_expiry_and_ownership(self):
        first = locks.claim("D", "a", 10, now=100)
        self.assertFalse(first["extended"])
        again = locks.claim("D", "a", 200, now=105)
        self.assertTrue(again["extended"])
        self.assertEqual(again["since"], first["since"])
        with self.assertRaises(locks.BridgeError):
            locks.claim("D", "b", now=110)
        with self.assertRaises(locks.BridgeError):
            locks.release("D", "b", now=110)
        self.assertEqual(locks.list_locks("b", now=110)["locks"][0]["owner"], "a")
        locks.claim("E", "a", 5, now=200)
        self.assertEqual([item["document"] for item in locks.list_locks("a", now=210)["locks"]], ["D"])  # E expired
        locks.check_write("b", ["E"], now=210)
        self.assertEqual(locks.release("D", "a", now=210), {"document": "D", "released": True})
        self.assertEqual(locks.release("D", "a", now=211), {"document": "D", "released": False})
        locks.check_write("b", ["D"], now=211)

    def test_validation(self):
        for bad in (0, -1, locks.MAX_TTL_SECONDS + 1, 1.5, True):
            with self.assertRaises(locks.BridgeError, msg=bad):
                locks.claim("D", "a", bad)
        with self.assertRaises(locks.BridgeError):
            locks.claim("", "a")
        with self.assertRaises(locks.BridgeError) as raised:
            locks.claim("D", locks.ANONYMOUS)
        self.assertEqual(raised.exception.code, "agent_unidentified")

    def test_anonymous_and_malformed_agents(self):
        locks.claim("D", "a")
        for header in (None, "", "bad id!", "x" * 65, 5):
            self.assertEqual(locks.clean_agent(header), locks.ANONYMOUS)
        locks.set_current_agent(None)
        with self.assertRaises(locks.BridgeError):
            locks.enforce(*CALL, json.dumps({"doc_name": "D"}))  # anonymous caller is blocked like any other agent
        locks.set_current_agent("a")
        locks.enforce(*CALL, json.dumps({"doc_name": "D"}))
        locks.clear_current_agent()
        self.assertEqual(locks.current_agent(), locks.ANONYMOUS)


class ClassificationTests(unittest.TestCase):
    """Every operation of the bridge modules is a read, a session call, or a write that names its document."""

    @staticmethod
    def _functions():
        for path in sorted(BRIDGE.glob("*_ops.py")) + [BRIDGE / "operations.py"]:
            module = path.stem
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in tree.body:
                if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                    names = [a.arg for a in node.args.args + node.args.kwonlyargs]
                    yield module, node.name, names

    def test_lists_name_existing_functions(self):
        existing = {(module, name) for module, name, _ in self._functions()}
        for key in locks.READ_OPERATIONS | locks.SESSION_OPERATIONS | locks.NAME_ARGUMENT_OPERATIONS:
            self.assertIn(key, existing, f"{key} is classified but no longer exists (renamed?)")

    def test_every_write_operation_names_its_document(self):
        for module, name, arguments in self._functions():
            key = (module, name)
            if key in locks.READ_OPERATIONS or key in locks.SESSION_OPERATIONS or key == ("operations", "execute_batch"):
                continue
            expected = "name" if key in locks.NAME_ARGUMENT_OPERATIONS else "doc_name"
            self.assertIn(expected, arguments,
                          f"{module}.{name} is treated as a write but has no '{expected}' argument: classify it in locks.py")


class AgentIdentityTests(unittest.TestCase):
    def test_header_and_agent_id(self):
        with mock.patch.dict(os.environ, {"FREECAD_MCP_AGENT_ID": "planner-1"}):
            self.assertEqual(connection.agent_id(), "planner-1")
        with mock.patch.dict(os.environ, {"FREECAD_MCP_AGENT_ID": "bad id"}):
            with self.assertRaises(ValueError):
                connection.agent_id()
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FREECAD_MCP_AGENT_ID", None)
            generated = connection.agent_id()
            self.assertRegex(generated, r"^agent-[0-9a-f]{12}$")
            self.assertEqual(generated, connection.agent_id())
        self.assertEqual(connection.AGENT_HEADER, locks.AGENT_HEADER)

    def test_transport_sends_the_header(self):
        sent = []

        class Fake:
            def putheader(self, key, value):
                sent.append((key, value))

        with mock.patch.dict(os.environ, {"FREECAD_MCP_AGENT_ID": "writer"}):
            connection._TimeoutTransport(5).send_headers(Fake(), [])
        self.assertIn((locks.AGENT_HEADER, "writer"), sent)


class ToolsetTests(unittest.TestCase):
    def test_coordination_is_opt_in(self):
        self.assertIn("coordination", schema.OPT_IN_TOOLSETS)
        self.assertNotIn("coordination", schema.enabled_toolsets("all"))
        self.assertIn("coordination", schema.enabled_toolsets("all,coordination"))
        for tool in schema.COORDINATION_TOOLS:
            self.assertEqual(schema.toolset_of(tool), "coordination")


if __name__ == "__main__":
    unittest.main()
