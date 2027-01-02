"""Shaft calculation against textbook cases (no FreeCAD)."""

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "freecad_addon"))

from freecad_ai_bridge import drivetrain_math as dm  # noqa: E402

PLAIN = [{"diameter": 30, "length": 200}]
SUPPORTS = [{"position": 0}, {"position": 200}]
INERTIA = math.pi * 30 ** 4 / 64


class Beam(unittest.TestCase):
    def test_load_in_the_middle(self):
        result = dm.analyse(PLAIN, SUPPORTS, [{"type": "force", "position": 100, "fx": 1000}], chamfer=0)
        for bearing in result["bearings"]:
            self.assertAlmostEqual(bearing["force_N"][0], -500, places=6)
        self.assertAlmostEqual(result["maximum_deflection"]["mm"], 1000 * 200 ** 3 / (48 * dm.E_STEEL * INERTIA), places=5)
        self.assertAlmostEqual(result["bearings"][0]["slope_mrad"], 1000 * 1000 * 200 ** 2 / (16 * dm.E_STEEL * INERTIA), places=2)
        middle = next(r for r in result["sections"] if r["position"] == 100)
        self.assertAlmostEqual(middle["bending_moment_Nm"], 50, places=3)

    def test_overhung_load(self):
        # cantilever end: F a^2 (l + a) / (3 E I)
        result = dm.analyse([{"diameter": 30, "length": 150}], [{"position": 0}, {"position": 100}],
                            [{"type": "force", "position": 150, "fy": -800}], chamfer=0)
        self.assertAlmostEqual(result["bearings"][0]["force_N"][1], -400, places=6)
        self.assertAlmostEqual(result["bearings"][1]["force_N"][1], 1200, places=6)
        self.assertAlmostEqual(result["loads"][0]["deflection_mm"], 800 * 50 ** 2 * 150 / (3 * dm.E_STEEL * INERTIA), places=5)

    def test_helical_gear_forces_and_balance(self):
        loads = dm.resolve_loads([{"type": "gear", "position": 60, "module": 2, "teeth": 30, "helix_angle": 20,
                                   "angle": 0, "torque_nm": 50}, {"type": "torque", "position": 0}], 200)
        gear, coupling = loads
        self.assertAlmostEqual(coupling["torque_nm"], -50)
        radius = 2 * 30 / math.cos(math.radians(20)) / 2
        tangential = 50000 / radius
        self.assertAlmostEqual(gear["force"][1], tangential, places=6)
        self.assertAlmostEqual(gear["force"][0], -tangential * math.tan(math.radians(20)) / math.cos(math.radians(20)), places=6)
        self.assertAlmostEqual(gear["force"][2], -tangential * math.tan(math.radians(20)), places=6)
        supports = [{"position": 10, "fixed": True}, {"position": 150, "fixed": False}]
        ra, rb = dm.reactions(loads, supports)
        self.assertAlmostEqual(ra[2], -gear["force"][2], places=6)
        self.assertEqual(rb[2], 0.0)
        # equilibrium about the origin, including the couple of the axial force
        points = loads + [{"position": 10, "force": ra, "moment": [0, 0]}, {"position": 150, "force": rb, "moment": [0, 0]}]
        self.assertAlmostEqual(sum(-p["position"] * p["force"][1] + p["moment"][0] for p in points), 0, places=4)
        self.assertAlmostEqual(sum(p["position"] * p["force"][0] + p["moment"][1] for p in points), 0, places=4)

    def test_open_torque_is_reported(self):
        with self.assertRaisesRegex(dm.ShaftError, "add up to"):
            dm.resolve_loads([{"type": "torque", "position": 0, "torque_nm": 5}], 100)


class Parts(unittest.TestCase):
    def test_bearing_life(self):
        entry = dm.bearing_life("6204", 2000, 0, 1500)
        self.assertAlmostEqual(entry["life_million_revolutions"], (13500 / 2000) ** 3, places=1)
        self.assertAlmostEqual(entry["life_hours"], (13500 / 2000) ** 3 * 1e6 / 90000, delta=1)
        combined = dm.bearing_life("6204", 2000, 1000, 1500)
        self.assertGreater(combined["equivalent_load_N"], 2000)
        chosen = dm.select_bearings(20, 3000, 0, 1000, 1200)
        self.assertEqual(chosen["recommended"], "6204")

    def test_features_and_limits(self):
        segments = [{"diameter": 20, "length": 20}, {"diameter": 25, "length": 60}]
        shaft = dm.Shaft(segments, [{"type": "keyway", "position": 30, "length": 30},
                                    {"type": "circlip_groove", "position": 10, "side": "before"}])
        self.assertEqual((shaft.features[0]["width"], shaft.features[0]["depth"]), (8, 4.0))
        self.assertEqual(shaft.features[1]["groove_diameter"], 19.0)
        with self.assertRaisesRegex(dm.ShaftError, "within one segment"):
            dm.Shaft(segments, [{"type": "keyway", "position": 10, "length": 30}])
        with self.assertRaisesRegex(dm.ShaftError, "radius"):
            dm.Shaft([{"diameter": 20, "length": 20, "radius": 4}, {"diameter": 25, "length": 60}])

    def test_notches_lower_the_safety(self):
        plain = dm.section_safety(25, 0, 100000, 80, "C45_quenched_tempered", None, 1.0)
        notched = dm.section_safety(25, 0, 100000, 80, "C45_quenched_tempered", ("keyway",), 1.0)
        shoulder = dm.section_safety(25, 0, 100000, 80, "C45_quenched_tempered", ("shoulder", 25, 30, 0.6), 1.0)
        self.assertLess(notched["fatigue_safety"], plain["fatigue_safety"])
        self.assertLess(shoulder["fatigue_safety"], plain["fatigue_safety"])
        self.assertTrue(1.2 < shoulder["notch_factor_bending"] < 2.6, shoulder)


if __name__ == "__main__":
    unittest.main()
