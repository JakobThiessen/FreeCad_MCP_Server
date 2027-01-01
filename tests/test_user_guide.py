"""Host tests for docs/USER_GUIDE.md (docs/archive/CI_PLAN.md plan B): configuration blocks stay valid and name only real settings."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "docs" / "USER_GUIDE.md").read_text(encoding="utf-8")


def source_text():
    parts = []
    for folder in ("src", "freecad_addon"):
        for path in (ROOT / folder).rglob("*.py"):
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


class UserGuideTests(unittest.TestCase):
    def test_json_blocks_parse_and_use_known_shape(self):
        blocks = re.findall(r"```json\n(.*?)```", GUIDE, re.S)
        self.assertGreaterEqual(len(blocks), 5)
        for block in blocks:
            data = json.loads(block)
            servers = data.get("mcpServers") or data.get("servers")
            self.assertIn("freecad", servers)
            self.assertIn("command", servers["freecad"])
            self.assertIsInstance(servers["freecad"].get("args", []), list)

    def test_environment_variables_exist_in_the_code(self):
        source = source_text()
        for name in sorted(set(re.findall(r"FREECAD_MCP_[A-Z_]+", GUIDE))):
            self.assertIn(name, source, f"{name} is documented but not used in src/ or freecad_addon/")

    def test_tool_names_exist(self):
        server_source = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "src" / "freecad_mcp").rglob("*.py"))
        defined = set(re.findall(r"def ([a-z_0-9]+)\(", server_source))
        mentioned = set(re.findall(r"`([a-z]+(?:_[a-z0-9]+)+)`", GUIDE))
        tools = {name for name in mentioned if name.split("_")[0] in {
            "create", "set", "get", "list", "assembly", "partdesign", "sketch", "techdraw", "mesh", "exchange", "save", "lint",
            "recompute", "add", "resolve", "check", "start", "part"}}
        self.assertGreater(len(tools), 25)
        self.assertEqual(sorted(name for name in tools if name not in defined), [])


if __name__ == "__main__":
    unittest.main()
