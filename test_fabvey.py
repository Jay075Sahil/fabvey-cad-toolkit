import tempfile
import unittest
from pathlib import Path
import ezdxf
from examples import plate
from fabvey_cad import compare, inspect, _unmatched


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a = Path(tmp.name) / "a.dxf"
        self.b = self.a.with_name("b.dxf")
        plate(self.a)

    def test_mirrored_clip_and_hole(self):
        plate(self.b, mirror=True)
        diff = compare(self.a, self.b)["differences"]
        self.assertTrue(diff["segments"]["missing"])
        self.assertEqual(diff["circles"]["extra"], [(140, 30, 6)])

    def test_tolerance(self):
        plate(self.b, shift=0.005)
        self.assertTrue(compare(self.a, self.b)["match"])
        self.assertFalse(compare(self.a, self.b, 0.001)["match"])

    def test_duplicate(self):
        d = ezdxf.readfile(self.a)
        d.modelspace().add_circle((40, 30), 6)
        d.saveas(self.b)
        self.assertFalse(compare(self.a, self.b)["match"])

    def test_reversed_and_reordered(self):
        d = ezdxf.new(units=4)
        for a, b in reversed(inspect(self.a)["segments"]):
            d.modelspace().add_line(b, a)
        d.modelspace().add_circle((40, 30), 6)
        d.saveas(self.b)
        self.assertTrue(compare(self.a, self.b, 0)["match"])

    def test_ambiguous_pairing(self):
        result = _unmatched([1, 0], [0, 2], lambda a, b: abs(a-b) <= 1)
        self.assertEqual(result, {"missing": [], "extra": []})

    def test_invalid_tolerance(self):
        for t in [-1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                compare(self.a, self.a, t)

    def test_reject_unsupported(self):
        for kind in ("arc", "units", "bulge", "z", "empty"):
            with self.subTest(kind=kind):
                d = ezdxf.new(units=4)
                m = d.modelspace()
                if kind == "arc":
                    m.add_arc((0, 0), 3, 0, 90)
                if kind == "units":
                    d.units = 1
                    m.add_circle((0, 0), 2)
                if kind == "bulge":
                    m.add_lwpolyline([(0, 0, 1), (5, 0, 0)], format="xyb")
                if kind == "z":
                    m.add_line((0, 0, 1), (5, 0, 1))
                d.saveas(self.b)
                with self.assertRaises(ValueError):
                    inspect(self.b)
