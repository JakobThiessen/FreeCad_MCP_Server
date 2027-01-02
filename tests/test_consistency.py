"""Host tests: versions, tool counts and documentation must agree (CI plan stage C2, docs/archive/CI_PLAN.md).

No FreeCAD needed. The numbers in the READMEs are checked against the real tool registry, so a new tool or
a version bump cannot leave stale text behind. (Python 3.10 has no tomllib, so pyproject is read with a regex.)
"""

import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ALL_OPT_INS = "all,bim,fem,procurement,cam"  # the sets the READMEs total up; "coordination" (A2) is documented separately
REGISTRY_TOOLSETS = ALL_OPT_INS + ",coordination,sheetmetal,gear,drivetrain,laser,printing,steelwork,carpentry,woodwork,engine,emotor,valve,springs"


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def _tool_names_with_all_toolsets() -> list[str]:
    code = ("import asyncio, json; from freecad_mcp import server; "
            "print(json.dumps([t.name for t in asyncio.run(server.mcp.list_tools())]))")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=180,
                          env={**os.environ, "FREECAD_MCP_TOOLSETS": REGISTRY_TOOLSETS, "PYTHONPATH": str(SRC)})
    if done.returncode != 0:
        raise AssertionError(done.stderr)
    return json.loads(done.stdout.strip().splitlines()[-1])


class VersionConsistencyTests(unittest.TestCase):
    def test_package_version_matches_readmes_changelog_and_release_notes(self):
        version = re.search(r'^version\s*=\s*"([^"]+)"', _read("pyproject.toml"), re.MULTILINE).group(1)
        self.assertRegex(_read("README.md"), rf"\*\*Status:\*\* Version {re.escape(version)} \(Bridge API ")
        self.assertRegex(_read("README.de.md"), rf"\*\*Stand:\*\* Version {re.escape(version)} \(Bridge-API ")
        self.assertRegex(_read("CHANGELOG.md"), rf"Release {re.escape(version)}\b")
        self.assertTrue((ROOT / "docs" / "releases" / f"RELEASE_{version}.md").is_file(), f"docs/releases/RELEASE_{version}.md missing")
        self.assertIn(f"<version>{version}</version>", _read("package.xml"))  # FreeCAD Addon Manager
        self.assertEqual(_read("server.json").count(f'"version": "{version}"'), 2)  # MCP registry
        self.assertIn("mcp-name: io.github.JakobThiessen/freecad-mcp-server", _read("README.md"))

    def test_bridge_api_version_is_identical_in_host_addon_and_readmes(self):
        from freecad_mcp import server
        contracts = _read("freecad_addon/freecad_ai_bridge/contracts.py")
        addon = re.search(r'^BRIDGE_API_VERSION\s*=\s*"([^"]+)"', contracts, re.MULTILINE).group(1)
        self.assertEqual(server.EXPECTED_BRIDGE_API_VERSION, addon)
        self.assertIn(f"(Bridge API {addon})", _read("README.md"))
        self.assertIn(f"(Bridge-API {addon})", _read("README.de.md"))


class PackagingTests(unittest.TestCase):
    def test_source_package_excludes_local_agent_files(self):
        section = _read("pyproject.toml").split("[tool.hatch.build.targets.sdist]", 1)[1].split("\n[", 1)[0]
        self.assertRegex(section, r'(?m)^exclude\s*=\s*\[[^\]]*"/\.claude"')


class ToolCountDocumentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from freecad_mcp import schema
        cls.schema = schema
        cls.names = _tool_names_with_all_toolsets()

    def count(self, toolsets: str) -> int:
        enabled = self.schema.enabled_toolsets(toolsets)
        return sum(1 for name in self.names if self.schema.toolset_of(name) in enabled)

    def test_registry_has_no_duplicates_and_every_tool_has_a_known_toolset(self):
        self.assertEqual(len(self.names), len(set(self.names)))
        for name in self.names:
            self.assertIn(self.schema.toolset_of(name), self.schema.TOOLSETS, name)

    def test_readme_tool_counts_match_the_registry(self):
        default = self.count("all")
        bim, fem, proc, cam, coord = (self.count(f"all,{x}") - default for x in ("bim", "fem", "procurement", "cam", "coordination"))
        core = self.count("core")
        expected = {
            "README.md": [
                f"{default} tools for documents",
                f"## Available tools ({default} by default; +{bim} BIM tools with `FREECAD_MCP_TOOLSETS=all,bim`; "
                f"+{fem} FEM tools with `all,fem`; +{proc} procurement tools with `all,procurement`; "
                f"+{cam} CAM tools with `all,cam`; +{coord} coordination tools with `all,coordination`)",
                f"{default} default tools",
            ],
            "README.de.md": [
                f"{default} Werkzeuge fuer Dokumente",
                f"{default} Standard-Tools",
                f"## Verfügbare Tools ({default}; +{bim} BIM mit `FREECAD_MCP_TOOLSETS=all,bim`; +{fem} FEM mit `all,fem`; "
                f"+{proc} Beschaffung mit `all,procurement`; +{cam} CAM mit `all,cam`; +{coord} Koordination mit `all,coordination`)",
            ],
            "docs/TOOLSETS.md": [
                f"all {default} tools). The full tool list is about 0.5 MB of schema; `core` alone is {core} tools",
                f"{bim} BIM/Arch tools on top of the {default} ({default + bim} in total; `bim` alone = {self.count('bim')} tools",
                f"adds {fem} FEM tools ({default + fem} in total; `all,bim,fem` = {self.count('all,bim,fem')})",
                f"adds {proc} procurement tools on top of the {default} ({default + proc} in total; "
                f"`procurement` alone = {self.count('procurement')} tools",
                f"`all,bim,fem,procurement` = {self.count('all,bim,fem,procurement')}",
                f"adds {cam} CAM tools ({default + cam} in total; `cam` alone = {self.count('cam')} tools",
                f"`all,bim,fem,procurement,cam` = {self.count(ALL_OPT_INS)}",
            ],
            "docs/TOOLSETS.de.md": [
                f"alle {default} Tools). Die vollstaendige Toolliste ist ca. 0,5 MB Schema; `core` allein sind {core} Tools",
                f"{bim} BIM/Arch-Tools zu den {default} hinzu ({default + bim} insgesamt; Praefix `bim_`",
                f"fuegt {fem} FEM-Tools hinzu ({default + fem} insgesamt; `all,bim,fem` = {self.count('all,bim,fem')})",
                f"fuegt {proc} Beschaffungs-Tools zu den {default} hinzu ({default + proc} insgesamt; "
                f"`procurement` allein = {self.count('procurement')} Tools",
                f"`all,bim,fem,procurement` = {self.count('all,bim,fem,procurement')}",
                f"fuegt {cam} CAM-Tools hinzu ({default + cam} insgesamt; `cam` allein = {self.count('cam')} Tools",
                f"`all,bim,fem,procurement,cam` = {self.count(ALL_OPT_INS)}",
            ],
        }
        for readme, snippets in expected.items():
            text = _read(readme)
            for snippet in snippets:
                with self.subTest(readme=readme, snippet=snippet[:70]):
                    self.assertTrue(snippet in text, f"{readme} lacks: {snippet}")

    def test_counts_of_the_other_opt_in_sets(self):
        default = self.count("all")
        sheet, coordination = self.count("all,sheetmetal"), self.count("all,coordination")
        all_but_sheet = self.count(ALL_OPT_INS + ",coordination")
        every = self.count(REGISTRY_TOOLSETS)
        self.assertGreater(sheet, default)
        for page, snippets in {
            "docs/TOOLSETS.md": [f"({coordination} in total;", f"({sheet} in total;", f"= {every})", f"{all_but_sheet} tools"],
            "docs/TOOLSETS.de.md": [f"({coordination} insgesamt;", f"({sheet} insgesamt;", f"= {every})", f"zusammen {all_but_sheet} Tools"],
            "docs/TOOLS.md": [f"{default} tools by default, {every} with every opt-in set."],
            "docs/TOOLS.de.md": [f"{default} Tools als Standard, {every} mit allen Opt-in-Sets."],
            "docs/MULTI_AGENT.md": [f"{coordination} in total)"],
            "docs/MULTI_AGENT.de.md": [f"`get_activity_log`; {coordination}"],
        }.items():
            for snippet in snippets:
                with self.subTest(page=page, snippet=snippet):
                    self.assertIn(snippet, _read(page))

    def test_skill_count_in_the_readmes(self):
        skills = len(list((SRC / "freecad_mcp" / "skills").glob("*/SKILL.md")))
        for page, snippets in {"README.md": [f"{skills} skills", f"| Skills for the AI | ✅ {skills} |"],
                               "README.de.md": [f"{skills} Skills", f"| Skills für die KI | ✅ {skills} |"],
                               "docs/USER_GUIDE.md": [f"{skills} instructions"],
                               "docs/USER_GUIDE.de.md": [f"{skills} Anleitungen"]}.items():
            for snippet in snippets:
                with self.subTest(page=page, snippet=snippet):
                    self.assertIn(snippet, _read(page))

    def test_tool_reference_is_current(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import generate_tool_docs
        finally:
            sys.path.remove(str(ROOT / "scripts"))
        for language, page in (("en", "docs/TOOLS.md"), ("de", "docs/TOOLS.de.md")):
            self.assertTrue(generate_tool_docs.render(language) == _read(page),
                            f"{page} is out of date: run python scripts/generate_tool_docs.py")

    def test_default_toolset_excludes_every_opt_in_prefix(self):
        default_names = [n for n in self.names if self.schema.toolset_of(n) in self.schema.enabled_toolsets("all")]
        for prefix in ("bim_", "fem_", "cam_", "procurement_"):
            self.assertFalse([n for n in default_names if n.startswith(prefix)], prefix)


class SmokeSubsetTests(unittest.TestCase):
    def test_ci_smoke_tests_exist_in_the_native_suite(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import ci_freecad_smoke
        finally:
            sys.path.remove(str(ROOT / "scripts"))
        defined = set(re.findall(r"^    def (test_\w+)\(self\)", _read("tests/freecad_integration.py"), re.MULTILINE))
        wanted = [name for name in ci_freecad_smoke.DEFAULT_PATTERN.split(",") if name]
        self.assertTrue(wanted)
        self.assertEqual([name for name in wanted if name not in defined], [], "renamed native test in the C4 smoke subset")


class SkillTests(unittest.TestCase):
    def test_every_shipped_skill_is_listed_and_readable(self):
        from typing import get_args

        from freecad_mcp import server
        folders = {path.parent.name for path in (ROOT / "src" / "freecad_mcp" / "skills").glob("*/SKILL.md")}
        self.assertEqual(set(get_args(server.SkillName)), folders)
        listed = server.get_skill().data["skills"]
        self.assertEqual({item["name"] for item in listed}, folders)
        for item in listed:
            self.assertTrue(item["description"] and len(server.get_skill(item["name"]).data["text"]) > 500, item["name"])


if __name__ == "__main__":
    unittest.main()
