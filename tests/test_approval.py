"""Host tests for the optional approval dialogs (C7d): decision logic only, the Qt dialog is covered by the native test."""

import importlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ADDON_PATH = str(Path(__file__).resolve().parents[1] / "freecad_addon")


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        modules = {"FreeCAD": types.SimpleNamespace(), "FreeCADGui": types.ModuleType("FreeCADGui"),
                   "PySide6": types.SimpleNamespace(QtCore=types.SimpleNamespace())}
        patcher = patch.dict(sys.modules, modules)
        patcher.start()
        self.addCleanup(patcher.stop)
        path_patcher = patch.object(sys, "path", [ADDON_PATH, *sys.path])
        path_patcher.start()
        self.addCleanup(path_patcher.stop)
        self.approval = importlib.import_module("freecad_ai_bridge.approval")
        self.addCleanup(self.approval.set_decider, None)
        self.asked = []

        def decider(description, timeout):
            self.asked.append(description)
            return self.answer

        self.answer = "allow"
        self.approval.set_decider(decider)

    def env(self, **values):
        return patch.dict("os.environ", values, clear=True)

    def test_mode_defaults_to_off_and_unknown_is_fail_safe(self):
        with self.env():
            self.assertEqual(self.approval.mode(), "off")
        for value, expected in (("off", "off"), (" Destructive ", "destructive"), ("ALL", "all"), ("bogus", "destructive")):
            with self.subTest(value=value), self.env(FREECAD_MCP_CONFIRM=value):
                self.assertEqual(self.approval.mode(), expected)

    def test_off_never_asks(self):
        with self.env():
            self.approval.check("freecad_ai_bridge.operations", "delete_object", {"obj_name": "Box"}, True)
        self.assertEqual(self.asked, [])

    def test_destructive_asks_only_for_destructive_calls(self):
        existing = Path(tempfile.mkdtemp()) / "model.FCStd"
        existing.write_bytes(b"x")
        missing = existing.with_name("new.FCStd")
        cases = [
            (("freecad_ai_bridge.operations", "delete_object", {"obj_name": "Box"}), True),
            (("freecad_ai_bridge.document_ops", "delete_objects", {"obj_names": ["A", "B"]}), True),
            (("freecad_ai_bridge.document_ops", "close_document_safe", {"doc_name": "D", "discard_changes": True}), True),
            (("freecad_ai_bridge.document_ops", "close_document_safe", {"doc_name": "D", "discard_changes": False}), False),
            (("freecad_ai_bridge.document_ops", "save_document_safe", {"doc_name": "D", "path": str(existing), "overwrite": True}), True),
            (("freecad_ai_bridge.document_ops", "save_document_safe", {"doc_name": "D", "path": str(missing), "overwrite": True}), False),
            (("freecad_ai_bridge.document_ops", "save_document_safe", {"doc_name": "D", "path": str(existing), "overwrite": False}), False),
            (("freecad_ai_bridge.exchange_ops", "export_model", {"path": str(existing), "overwrite": True}), True),
            (("freecad_ai_bridge.exchange_ops", "export_model", {"path": str(missing), "overwrite": True}), False),
            (("freecad_ai_bridge.view_ops", "export_step", {"path": str(existing)}), True),
            (("freecad_ai_bridge.part_ops", "make_box", {"length": 1}), False),
        ]
        for (module, function, arguments), asks in cases:
            self.asked.clear()
            with self.subTest(function=function, arguments=arguments), self.env(FREECAD_MCP_CONFIRM="destructive"):
                self.approval.check(module, function, arguments, True)
                self.assertEqual(bool(self.asked), asks)

    def test_all_also_asks_for_changing_calls_but_not_for_reads(self):
        with self.env(FREECAD_MCP_CONFIRM="all"):
            self.approval.check("freecad_ai_bridge.part_ops", "make_box", {}, True)
            self.assertEqual(len(self.asked), 1)
            self.approval.check("freecad_ai_bridge.document_ops", "inspect_document", {}, False)
            self.assertEqual(len(self.asked), 1)

    def test_denied_and_timeout_raise_structured_errors(self):
        with self.env(FREECAD_MCP_CONFIRM="destructive"):
            for answer, code in (("deny", "approval_denied"), ("timeout", "approval_timeout")):
                self.answer = answer
                with self.subTest(answer=answer), self.assertRaises(self.approval.BridgeError) as caught:
                    self.approval.check("freecad_ai_bridge.operations", "delete_object", {"obj_name": "Box"}, True)
                self.assertEqual(caught.exception.code, code)

    def test_test_hook_decides_without_dialog(self):
        self.approval.set_decider(None)
        with self.env(FREECAD_MCP_CONFIRM="destructive", FREECAD_TEST_CONFIRM="allow"):
            self.approval.check("freecad_ai_bridge.operations", "delete_object", {"obj_name": "Box"}, True)
        with self.env(FREECAD_MCP_CONFIRM="destructive", FREECAD_TEST_CONFIRM="deny"), self.assertRaises(self.approval.BridgeError) as caught:
            self.approval.check("freecad_ai_bridge.operations", "delete_object", {"obj_name": "Box"}, True)
        self.assertEqual(caught.exception.code, "approval_denied")

    def test_timeout_stays_below_the_gui_timeout(self):
        with self.env():
            self.assertEqual(self.approval.timeout_seconds(), 20.0)
        with self.env(FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS="100"):
            self.assertEqual(self.approval.timeout_seconds(), 25.0)  # default GUI timeout 30 s minus 5 s
        with self.env(FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS="100", FREECAD_MCP_GUI_TIMEOUT_SECONDS="300"):
            self.assertEqual(self.approval.timeout_seconds(), 100.0)
        for bad in ("abc", "0", "-3", "nan"):
            with self.subTest(value=bad), self.env(FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS=bad):
                self.assertEqual(self.approval.timeout_seconds(), 20.0)

    def test_capability_block(self):
        with self.env(FREECAD_MCP_CONFIRM="all"):
            block = self.approval.describe()
        self.assertEqual(block["mode"], "all")
        self.assertIn("approval_denied", block["denial"])
        self.assertTrue(block["destructive_operations"])


if __name__ == "__main__":
    unittest.main()
