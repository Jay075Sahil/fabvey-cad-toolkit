import os
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
if find_spec("PySide6"):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QMimeData, QPoint, Qt, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDropEvent
    from PySide6.QtTest import QTest
    from fabvey_desktop import Studio, load
    from examples import plate


@unittest.skipUnless(find_spec("PySide6") and find_spec("OCP"),"Desktop extra required")
class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.win = Studio()
        self.win.show()
        self.addCleanup(self.win.close)

    def test_orbit(self):
        self.win.demo()
        view = self.win.view
        old = view.grab().toImage()
        QTest.mousePress(view, Qt.LeftButton, pos=QPoint(90,100))
        QTest.mouseMove(view, QPoint(130,170))
        QTest.mouseRelease(view, Qt.LeftButton, pos=QPoint(130,170))
        self.assertNotEqual(view.grab().toImage(),old)
        view.reset()
        self.assertEqual(view.grab().toImage(),old)

    def test_drop_and_clear(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp)/"demo plate.dxf"
            plate(file)
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(file))])
            for event in (QDragEnterEvent,QDropEvent):
                e = event(QPoint(10,10),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
                self.app.sendEvent(self.win,e)
                self.assertTrue(e.isAccepted())
            self.assertTrue(self.win.worker.wait(10000))
            self.app.processEvents()
            self.assertEqual(self.win.report["loops"],2)
            self.win.open_path("bad.xyz")
            self.assertTrue(self.win.worker.wait(10000))
            self.app.processEvents()
            self.assertIsNone(self.win.report)
            self.assertFalse(self.win.view.lines)

    def test_nc1(self):
        report,lines,faces = load(Path(__file__).parent/"samples"/"plate.nc1")
        self.assertEqual(len(lines),3)
        self.assertEqual(report["gross_area_mm2"],9600)
        self.assertFalse(faces)
