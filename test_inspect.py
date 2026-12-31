import unittest
from pathlib import Path
from fabvey_inspect import step, nc1

root = Path(__file__).parent / "samples"
model = (root / "points.step").read_text()
plate = (root / "plate.nc1").read_text()


class InspectionTests(unittest.TestCase):
    def test_point_inventory(self):
        report = step(model.replace("#2=", "/* #600; */ #2="))
        self.assertEqual(report["raw_point_bounds"], [[-2, 3, 0], [120, 80, 8]])
        self.assertEqual(report["entities"], 3)

    def test_references(self):
        for old, new in [("#2=", "#1="), ("#1,#2", "#1,#9")]:
            with self.assertRaises(ValueError):
                step(model.replace(old, new))

    def test_bad_points(self):
        for value in ["NaN", "1E999", "1,2", ""]:
            with self.assertRaises(ValueError):
                step(model.replace("1.2E2", value))

    def test_truncated(self):
        for f, text in [(step, model), (nc1, plate)]:
            with self.assertRaises(ValueError):
                f(text[:-5])

    def test_plate(self):
        result = nc1(plate)
        self.assertEqual(result["size_mm"], [120, 80, 8])
        self.assertEqual(result["holes_x_y_diameter_mm"], [(20, 25, 10), (85, 55, 12)])

    def test_bad_plate(self):
        for before, after in [("PL8", "PL9"), ("120u", "125u"), ("BO", "IK"),
                              ("20u 25", "4u 25"), ("85u 55", "21u 25"),
                              ("v 85", "o 85"), ("10 0", "10 2"),
                              ("120u 80 0", "120u 80 3"), ("B\n", "L\n"),
                              ("v 0u 0 0 0 0 0 0\nBO", "BO")]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                nc1(plate.replace(before, after))
