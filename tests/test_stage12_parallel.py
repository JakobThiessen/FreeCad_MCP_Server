"""Host tests for the parallel Stage 12 driver (docs/CI_PLAN.md, S12-Laufzeit / F)."""

import importlib.util
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_stage12_parallel", ROOT / "tests" / "run_stage12_parallel.py")
driver = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(driver)


class ParallelDriverTests(unittest.TestCase):
    def test_gate_list_matches_mcp_smoke(self):
        text = (ROOT / "tests" / "mcp_smoke.py").read_text(encoding="utf-8")
        block = text[text.index('checks = [("normal_mode"'):text.index("suite_started = time.monotonic()")]
        names = re.findall(r'\("([A-Za-z0-9_]+)", (?:check_\w+|None)\)', block)
        self.assertEqual(len(names), 25, names)
        self.assertEqual(set(names), set(driver.GATE_SECONDS), "tests/run_stage12_parallel.py GATE_SECONDS drifted from mcp_smoke.py")

    def test_distribution_covers_every_task_once_and_balances(self):
        tasks = [(number, gate) for number in (1, 2) for gate in driver.GATE_SECONDS]
        buckets = driver.distribute(tasks, driver.GATE_SECONDS, 3)
        flat = [task for bucket in buckets for task in bucket["tasks"]]
        self.assertEqual(sorted(flat), sorted(tasks))
        loads = [bucket["load"] for bucket in buckets]
        self.assertLess(max(loads) - min(loads), max(driver.GATE_SECONDS.values()))  # LPT bound: spread below the longest task
        serial = sum(driver.GATE_SECONDS[gate] for _, gate in tasks)
        self.assertLess(max(loads), serial / 3 + max(driver.GATE_SECONDS.values()))

    def test_tasks_option_is_wired_into_the_smoke_runner(self):
        text = (ROOT / "tests" / "mcp_smoke.py").read_text(encoding="utf-8")
        self.assertIn("--stage12-tasks=", text)


if __name__ == "__main__":
    unittest.main()
