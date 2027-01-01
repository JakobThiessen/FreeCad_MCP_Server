"""Host tests of the addon's gear calculations (pure Python, no FreeCAD), against table values and geometric identities."""

import importlib.util
import math
import unittest
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "gear_math", Path(__file__).resolve().parents[1] / "freecad_addon" / "freecad_ai_bridge" / "gear_math.py")
gm = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gm)


class DiameterTests(unittest.TestCase):
    def test_standard_spur_gear(self):
        data = gm.Gear(2, 20).data()
        self.assertEqual((data["pitch_diameter"], data["tip_diameter"], data["root_diameter"]), (40.0, 44.0, 35.0))
        self.assertAlmostEqual(data["base_diameter"], 40 * math.cos(math.radians(20)), places=4)

    def test_helical_gear_uses_the_transverse_module(self):
        data = gm.Gear(2.5, 25, helix_angle=15).data()
        self.assertAlmostEqual(data["pitch_diameter"], 2.5 * 25 / math.cos(math.radians(15)), places=4)
        self.assertAlmostEqual(data["tip_diameter"] - data["pitch_diameter"], 5.0, places=4)

    def test_base_tangent_length_matches_the_table(self):
        # DIN tables, module 1, 20 degrees
        for teeth, k, value in ((20, 3, 7.6604), (32, 4, 10.7806), (40, 5, 13.8448)):
            got_k, got = gm.Gear(1, teeth).span()
            self.assertEqual(got_k, k, teeth)
            self.assertAlmostEqual(got, value, places=3)

    def test_ball_measure_grows_with_profile_shift_and_shrinks_with_backlash(self):
        plain = gm.Gear(2, 24).over_pins(3.5)[1]
        self.assertGreater(gm.Gear(2, 24, x=0.3).over_pins(3.5)[1], plain)
        self.assertLess(gm.Gear(2, 24, backlash=0.1).over_pins(3.5)[1], plain)

    def test_tooth_thickness_with_shift_and_backlash(self):
        gear = gm.Gear(2, 24, x=0.25, backlash=0.08)
        self.assertAlmostEqual(gear.s, math.pi + 2 * 0.25 * 2 * math.tan(math.radians(20)) - 0.08)


class FlankTests(unittest.TestCase):
    def test_flank_runs_from_root_to_tip_and_root_curve_joins_the_involute(self):
        for gear in (gm.Gear(2, 40), gm.Gear(2, 20, helix_angle=20), gm.Gear(3, 12, x=0.4), gm.Gear(1, 100)):
            curve, involute = gear.flank()
            radii = [r for r, _ in curve + involute[1:]]
            self.assertEqual(radii, sorted(radii))
            self.assertAlmostEqual(curve[0][0], gear.rf, places=4)
            self.assertAlmostEqual(curve[-1][0], involute[0][0])
            self.assertAlmostEqual(curve[-1][1], involute[0][1])
            self.assertAlmostEqual(radii[-1], gear.ra)

    def test_undercut_is_detected_and_removed_by_profile_shift(self):
        self.assertTrue(gm.Gear(2, 10).data()["undercut"])
        self.assertFalse(gm.Gear(2, 30).data()["undercut"])
        shifted = gm.Gear(2, 10, x=gm.Gear(2, 10).minimum_shift() + 0.02)
        self.assertFalse(shifted.data()["undercut"])

    def test_invalid_input_is_refused(self):
        for arguments in (dict(module=0, teeth=20), dict(module=2, teeth=4), dict(module=2, teeth=20, x=2),
                          dict(module=2, teeth=20, helix_angle=60), dict(module=2, teeth=40, internal=True, x=0.2)):
            with self.assertRaises(gm.GearError):
                gm.Gear(**arguments)


class PairTests(unittest.TestCase):
    def test_reference_pair(self):
        _a, _b, mesh = gm.pair(2, 20, 40)
        self.assertAlmostEqual(mesh["centre_distance"], 60)
        self.assertAlmostEqual(mesh["transverse_contact_ratio"], 1.635, places=2)

    def test_centre_distance_gives_profile_shifts_that_give_it_back(self):
        _a, _b, mesh = gm.pair(2, 15, 31, centre_distance=47.0)
        again = gm.pair(2, 15, 31, x1=mesh["x1"], x2=mesh["x2"])[2]
        self.assertAlmostEqual(again["centre_distance"], 47.0, places=6)
        self.assertGreater(mesh["x1"], mesh["x2"])

    def test_helical_hands_and_internal_pair(self):
        first, second, _mesh = gm.pair(2, 20, 40, helix_angle=15)
        self.assertEqual(math.degrees(first.beta), -math.degrees(second.beta))
        pinion, ring, mesh = gm.pair(2, 18, 54, internal=True)
        self.assertAlmostEqual(mesh["centre_distance"], 36)
        self.assertTrue(ring.internal)
        with self.assertRaises(gm.GearError):
            gm.pair(2, 20, 24, internal=True)

    def test_strength_estimate_orders_materials_and_loads(self):
        first, second, mesh = gm.pair(2.5, 25, 31, helix_angle=15)
        low = gm.strength(first, second, mesh, 70, 30, "16MnCr5_case_hardened", "16MnCr5_case_hardened")
        high = gm.strength(first, second, mesh, 140, 30, "16MnCr5_case_hardened", "C45_normalized")
        self.assertGreater(low["gears"][0]["root_safety"], high["gears"][0]["root_safety"])
        self.assertGreater(low["gears"][1]["flank_safety"], high["gears"][1]["flank_safety"])
        self.assertTrue(1 < low["gears"][0]["root_safety"] < 10)


if __name__ == "__main__":
    unittest.main()
