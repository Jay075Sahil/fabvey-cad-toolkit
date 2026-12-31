import unittest
from importlib.util import find_spec
from tempfile import TemporaryDirectory
from pathlib import Path
from fabvey_assembly import analyze


@unittest.skipUnless(find_spec("OCP"), "Install assembly extra")
class Assembly(unittest.TestCase):
    def test_rotated(self):
        self.test_nested(rotated=True)

    def test_nested(self, rotated=False):
        from OCP.TDocStd import TDocStd_Document
        from OCP.TCollection import TCollection_ExtendedString
        from OCP.XCAFDoc import XCAFDoc_DocumentTool
        from OCP.gp import gp_Trsf, gp_Vec, gp_Ax1, gp_Pnt, gp_Dir
        from OCP.TopLoc import TopLoc_Location
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.STEPCAFControl import STEPCAFControl_Writer
        doc = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
        t = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
        part = t.AddShape(BRepPrimAPI_MakeBox(2,3,4).Shape(), False)
        sub, root = t.NewShape(), t.NewShape()
        for parent, child, x in [(sub,part,5),(root,sub,10),(root,sub,30)]:
            tr = gp_Trsf()
            if rotated and x == 30:
                from math import pi
                tr.SetRotation(gp_Ax1(gp_Pnt(),gp_Dir(0,0,1)),pi/2)
            tr.SetTranslationPart(gp_Vec(x,0,0))
            t.AddComponent(parent, child, TopLoc_Location(tr))
        t.UpdateAssemblies()
        with TemporaryDirectory() as folder:
            file = Path(folder)/"nested.step"
            writer = STEPCAFControl_Writer()
            self.assertTrue(writer.Transfer(doc))
            writer.Write(str(file))
            data = analyze(file)
            if find_spec("PySide6"):
                from fabvey_desktop import load
                report, lines, faces = load(file)
                self.assertEqual(len(faces),24)
                self.assertEqual(report["quantities"],data["quantities"])
                self.assertAlmostEqual(max(x for tri in faces for x,y,z in tri),30 if rotated else 37)
        self.assertEqual(list(data["quantities"].values()), [2])
        self.assertEqual(len(data["nodes"]), 5)
        self.assertAlmostEqual(data["summed_volume_mm3"], 48)
        self.assertAlmostEqual(data["bounds_mm"][0], 15)
        self.assertAlmostEqual(data["bounds_mm"][3], 30 if rotated else 37)
        self.assertAlmostEqual(data["bounds_mm"][4], 7 if rotated else 3)
