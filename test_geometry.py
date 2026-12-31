from test_inspect import step, nc1, model, plate
import tempfile
import unittest
from pathlib import Path
import ezdxf
from fabvey_cad import compare


def contour(vertices):
    rows = "".join(f"v {x}u {y} 0 0 0 0 0\n" for x,y in vertices)
    return plate.split("AK")[0]+"AK\n"+rows+"BO"+plate.split("BO")[1]


class Geometry(unittest.TestCase):
    def test_lengths(self):
        self.assertAlmostEqual(step(model)["polyline_lengths"]["3"], (122**2+77**2+64)**.5)

    def test_radii(self):
        extra = "#4=CIRCLE('',#5,5.);#5=AXIS2_PLACEMENT_3D('',#1,$,$);"
        self.assertEqual(step(model.replace("DATA;", "DATA;"+extra))["radii"], {"4": 5})

    def test_wrong_reference(self):
        with self.assertRaises(ValueError):
            step(model.replace("#1,#2", "#1,#3"))

    def test_bulge_and_mirror(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.dxf", Path(tmp)/"b.dxf"
            doc = ezdxf.new(units=4)
            doc.modelspace().add_arc((0,0), 5, 0, 180)
            doc.saveas(a)
            for x, bulge, same in [(5,1,True), (-5,-1,True), (5,-1,False), (5,2,False)]:
                doc = ezdxf.new(units=4)
                doc.modelspace().add_lwpolyline([(x,0,bulge),(-x,0,0)], format="xyb")
                doc.saveas(b)
                self.assertEqual(compare(a,b)["match"], same)

    def test_notch(self):
        poly = [(0,0),(120,0),(120,80),(60,80),(60,40),(40,40),(40,80),(0,80),(0,0)]
        for order in (poly, poly[::-1]):
            self.assertEqual(nc1(contour(order))["gross_area_mm2"], 8800)
        for x in (50,66,64):
            with self.assertRaises(ValueError):
                nc1(contour(poly).replace("85u", f"{x}u"))

    def test_crossing(self):
        with self.assertRaisesRegex(ValueError, "Self-intersecting"):
            nc1(contour([(0,0),(120,80),(120,0),(0,80),(0,0)]))
