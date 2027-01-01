"""Host tests for the agent activity log (docs/archive/CI_PLAN.md A4)."""

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "freecad_addon" / "freecad_ai_bridge"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "freecad_addon"))


def _load(name):
    spec = importlib.util.spec_from_file_location(f"freecad_ai_bridge.{name}", BRIDGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


locks = _load("locks")
activity = _load("activity")
PART = "freecad_ai_bridge.part_ops"


class ActivityTests(unittest.TestCase):
    def setUp(self):
        activity._reset_for_tests()

    def test_only_changing_calls_are_logged_with_agent_and_documents(self):
        args = json.dumps({"doc_name": "D", "length": 1})
        self.assertIsNone(activity.record("a", "freecad_ai_bridge.document_ops", "inspect_document", args, "ok"))
        self.assertIsNone(activity.record("a", "freecad_ai_bridge.operations", "create_document", json.dumps({"name": "D"}), "ok"))
        entry = activity.record("agent-a", PART, "make_box", args, "ok", now=0)
        self.assertEqual((entry["agent"], entry["operation"], entry["documents"], entry["status"]),
                         ("agent-a", "part_ops.make_box", ["D"], "ok"))
        self.assertEqual(entry["time"], "1970-01-01T00:00:00+00:00")
        self.assertNotIn("length", json.dumps(entry))  # arguments are not stored
        activity.record("agent-b", "freecad_ai_bridge.operations", "save_document", json.dumps({"name": "E"}), "document_locked")
        result = activity.get()
        self.assertEqual([item["agent"] for item in result["entries"]], ["agent-a", "agent-b"])
        self.assertEqual(result["entries"][1]["documents"], ["E"])
        self.assertEqual(result["entries"][1]["status"], "document_locked")

    def test_batch_documents_job_id_and_malformed_arguments(self):
        steps = [{"id": "s1", "operation": "part_box", "doc_name": "D1", "arguments": {}},
                 {"id": "s2", "operation": "part_box", "doc_name": "D2", "arguments": {}}]
        entry = activity.record("a", "freecad_ai_bridge.operations", "execute_batch", json.dumps({"steps": steps}), "queued", "job-1")
        self.assertEqual(entry["documents"], ["D1", "D2"])
        self.assertEqual(entry["job_id"], "job-1")
        self.assertEqual(activity.record("a", PART, "make_box", "not json", "ok")["documents"], [])

    def test_filter_limit_ring_and_validation(self):
        for index in range(activity.MAX_ENTRIES + 5):
            activity.record("a" if index % 2 else "b", PART, "make_box", json.dumps({"doc_name": "D"}), "ok")
        everything = activity.get(500)
        self.assertEqual((everything["held"], everything["dropped"]), (activity.MAX_ENTRIES, 5))
        self.assertEqual(everything["entries"][-1]["seq"], activity.MAX_ENTRIES + 5)
        only_a = activity.get(3, "a")
        self.assertEqual(len(only_a["entries"]), 3)
        self.assertTrue(all(item["agent"] == "a" for item in only_a["entries"]))
        for bad in (0, 501, 1.5, True, "5"):
            with self.assertRaises(ValueError, msg=bad):
                activity.get(bad)

    def test_lock_error_names_the_requester(self):
        import os
        from unittest import mock
        locks._reset_for_tests()
        with mock.patch.dict(os.environ, {locks.LOCKS_ENVIRONMENT: "1"}):
            locks.claim("D", "owner")
            locks.set_current_agent("intruder")
            try:
                with self.assertRaises(locks.BridgeError) as raised:
                    locks.enforce(PART, "make_box", json.dumps({"doc_name": "D"}))
            finally:
                locks.clear_current_agent()
        self.assertEqual(raised.exception.diagnostics["requested_by"], "intruder")
        self.assertEqual(raised.exception.diagnostics["owner"], "owner")


if __name__ == "__main__":
    unittest.main()
