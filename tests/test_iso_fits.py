"""ISO 286 limit deviations against published table values (micrometres)."""
import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "iso_fits", Path(__file__).resolve().parents[1] / "freecad_addon" / "freecad_ai_bridge" / "iso_fits.py")
iso_fits = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(iso_fits)


class IsoFits(unittest.TestCase):
    def test_table_values(self):
        for size, fit, upper, lower in (
                (20, "H7", 21, 0), (32, "H7", 25, 0), (90, "H7", 35, 0), (120, "h6", 0, -22), (10, "H8", 22, 0), (10.001, "H8", 27, 0),
                (70, "k6", 21, 2), (20, "k6", 15, 2), (6, "m6", 12, 4), (8, "g6", -5, -14), (25, "f7", -20, -41), (30, "d9", -65, -117),
                (25, "K7", 6, -15), (25, "M7", 0, -21), (60, "N7", -9, -39), (25, "P7", -14, -35), (6, "P7", -8, -20), (3, "N7", -4, -14),
                (50, "js6", 8, -8), (12, "JS9", 21.5, -21.5), (25, "G7", 28, 7), (40, "E9", 112, 50), (400, "H11", 360, 0)):
            found = [round(value * 1000, 3) for value in iso_fits.deviations(size, fit)]
            self.assertEqual(found, [upper, lower], (size, fit))

    def test_refused(self):
        for size, fit in ((20, "H"), (20, "Z7"), (20, "H4"), (20, "H77"), (600, "H7"), (0, "H7"), (20, "P9"), (300, "M6"), (20, "k9"), (20, "")):
            with self.assertRaises(ValueError, msg=(size, fit)):
                iso_fits.deviations(size, fit)


if __name__ == "__main__":
    unittest.main()
