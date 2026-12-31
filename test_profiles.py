import tempfile
import unittest
from pathlib import Path

import ezdxf
from fabvey_cad import contours
from fabvey_inspect import nc1
from test_inspect import plate


def pocket(x):
    points = [(x,20),(x+12,20),(x+12,40),(x,40),(x,20)]
    return "IK\n"+"".join(f"v {a}u {b} 0 0 0 0 0\n" for a,b in points)


class Profiles(unittest.TestCase):
    def read(self, points, closed=True, hole=None):
        d = ezdxf.new(units=4)
        d.modelspace().add_lwpolyline(points, format="xyb", close=closed)
        if hole:
            d.modelspace().add_circle(hole, 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"case.dxf"
            d.saveas(path)
            return contours(path)

    def test_round(self):
        r = self.read([(-10,0,1),(10,0,1)], hole=(0,0))
        self.assertEqual(r["internal_loops"],1)
        self.assertAlmostEqual(r["approximate_area_mm2"],311.018,delta=.1)

    def test_open(self):
        with self.assertRaises(ValueError):
            self.read([(0,0),(10,0),(10,10)],False)

    def test_crossings(self):
        with self.assertRaises(ValueError):
            self.read([(0,0),(10,10),(0,10),(10,0)])
        with self.assertRaises(ValueError):
            self.read([(0,0),(10,0),(10,10)],hole=(5,0))

    def test_pockets(self):
        job = plate.replace("BO",pocket(30)+pocket(50)+"BO")
        report = nc1(job,5)
        self.assertEqual(report["minimum_feature_gap_mm"],5)
        self.assertEqual(report["internal_contours"],2)
        self.assertAlmostEqual(report["net_area_mm2"],9600-480-61*3.14159265,places=5)
        with self.assertRaises(ValueError):
            nc1(job,5.1)

    def test_pocket_conflicts(self):
        for cut in (pocket(24),pocket(108),pocket(30)+pocket(39),pocket(19)):
            with self.assertRaises(ValueError):
                nc1(plate.replace("BO",cut+"BO"))
