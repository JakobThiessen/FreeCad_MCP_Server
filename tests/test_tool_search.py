"""The tool search keeps finding the wanted tool for the fixed task sentences (scripts/measure_tool_search.py)."""

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ToolSearchTests(unittest.TestCase):
    def test_wanted_tool_is_in_the_first_five(self):
        output = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "measure_tool_search.py")],
                                capture_output=True, text=True, check=True, timeout=120).stdout
        hits = {label: int(five) for label, five in re.findall(r"(\w+): first place \d+/\d+, in the first five (\d+)/\d+", output)}
        self.assertGreaterEqual(hits["dev"], 28, output)
        self.assertGreaterEqual(hits["check"], 27, output)


if __name__ == "__main__":
    unittest.main()
