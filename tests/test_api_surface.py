"""Host tests for the FreeCAD API surface snapshots (CI plan stage C3, docs/archive/CI_PLAN.md). No FreeCAD needed.

Snapshots live in tests/api_surface/freecad-<version>.json and are written by
``freecadcmd scripts/freecad_api_snapshot.py``. New FreeCAD version: write its snapshot, run
``python scripts/compare_api_snapshots.py <baseline> <new>``, review every lost item, then record it in
accepted_differences.json (with a reason) or fix the addon.
"""

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from api_surface_lib import compare, scan_source  # noqa: E402

SNAPSHOT_DIR = ROOT / "tests" / "api_surface"
BASELINE = "1.1.4"  # reference runtime; other versions are compared against it


def _snapshots():
    return {p.stem.split("-", 1)[1]: json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(SNAPSHOT_DIR.glob("freecad-*.json"))}


class ApiSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshots = _snapshots()
        cls.accepted = json.loads((SNAPSHOT_DIR / "accepted_differences.json").read_text(encoding="utf-8"))

    def test_snapshots_exist_for_reference_and_newest_verified_version(self):
        self.assertIn(BASELINE, self.snapshots)
        self.assertIn("26.3.0", self.snapshots)
        for version, data in self.snapshots.items():
            self.assertEqual(data["freecad_version"], version)

    def test_snapshots_cover_everything_the_addon_source_names(self):
        types, attrs = scan_source(ROOT)
        for version, data in self.snapshots.items():
            with self.subTest(version=version):
                self.assertEqual(sorted(set(types) - set(data["types"])), [],
                                 "addon names new object types: rerun scripts/freecad_api_snapshot.py")
                for module, names in attrs.items():
                    recorded = set(data["modules"].get(module, {}).get("used", []))
                    self.assertEqual(sorted(set(names) - recorded), [],
                                     f"addon uses new {module} attributes: rerun scripts/freecad_api_snapshot.py")

    def test_every_object_type_the_addon_creates_exists_in_every_snapshot(self):
        # Types missing in the baseline are known noise (created differently or not as plain objects).
        baseline = self.snapshots[BASELINE]["types"]
        for version, data in self.snapshots.items():
            lost = [t for t, e in baseline.items() if e["exists"] and not data["types"].get(t, {}).get("exists")]
            self.assertEqual(lost, [], f"FreeCAD {version} lost object types")

    def test_differences_to_baseline_are_all_reviewed(self):
        for version, data in self.snapshots.items():
            if version == BASELINE:
                continue
            report = compare(self.snapshots[BASELINE], data)
            accepted = self.accepted.get(f"{BASELINE}->{version}", {})
            for kind, items in report.items():
                for item in items:
                    reason = accepted.get(kind, {}).get(item, "")
                    with self.subTest(version=version, kind=kind, item=item):
                        self.assertTrue(reason.strip(), f"unreviewed API difference {kind}: {item}")

    def test_accepted_differences_are_not_stale(self):
        for pair, kinds in self.accepted.items():
            if pair.startswith("_"):
                continue
            old, new = pair.split("->")
            report = compare(self.snapshots[old], self.snapshots[new])
            for kind, items in kinds.items():
                for item in items:
                    self.assertIn(item, report.get(kind, []), f"accepted but no longer different: {item}")

    def test_obsolete_enum_marker_is_handled_in_source(self):
        # The snapshot shows 26.3 renamed an enum choice to '?TwoAngles'; the addon must keep its guard.
        bridge = ROOT / "freecad_addon/freecad_ai_bridge"
        text = "".join((bridge / f"partdesign_{part}.py").read_text(encoding="utf-8") for part in ("ops", "support"))
        self.assertTrue(re.search(r'"TwoAngles" in feature\.getEnumerationsOfProperty\("Type"\)', text))


if __name__ == "__main__":
    unittest.main()
