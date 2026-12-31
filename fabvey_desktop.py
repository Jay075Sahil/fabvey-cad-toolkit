"""FabVey local CAD viewer."""
import json
import sys
from math import cos, sin, atan2, tau
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QPointF, QThread, Signal
from PySide6.QtGui import QImage, QColor, QPainter, QPolygonF, QPen
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel,
    QMainWindow, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from fabvey_assembly import analyze
from fabvey_cad import inspect, contours
from fabvey_inspect import nc1

FILTER = "CAD files (*.step *.stp *.dxf *.nc1)"


def mesh(shape, triangles):
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopoDS import TopoDS
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location
    BRepMesh_IncrementalMesh(shape, .1, False, .25, False)
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    while faces.More():
        loc = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(TopoDS.Face(faces.Current()), loc)
        if t is None or len(triangles)+t.NbTriangles() > 150000:
            raise ValueError("Missing mesh or preview exceeds 150,000 triangles")
        tr = loc.Transformation()
        vertices = [t.Node(i+1).Transformed(tr).Coord() for i in range(t.NbNodes())]
        for j in range(t.NbTriangles()):
            triangles.append([vertices[i-1] for i in t.Triangle(j+1).Get()])
        faces.Next()


def circle(x, y, r, start=0, sweep=tau):
    return [(x+r*cos(a), y+r*sin(a)) for a in np.linspace(start,start+sweep,129)]


def load(path):
    path = Path(path)
    ext = path.suffix.lower()
    lines, triangles = [], []
    if ext in (".stp", ".step"):
        report = analyze(path, lambda s: mesh(s, triangles))
    elif ext == ".dxf":
        data = inspect(path)
        lines.extend(data["segments"])
        lines.extend(circle(*c) for c in data["circles"])
        for x,y,r,length,a,mid,b in data["arcs"]:
            lines.append(circle(x,y,r,atan2(a[1]-y,a[0]-x),length/r))
        report = {k:len(v) for k,v in data.items()}
        try:
            report.update(contours(path))
        except ValueError as exc:
            report["warning"] = str(exc)
    elif ext == ".nc1":
        with path.open("rb") as f:
            raw = f.read(8388609)
        if len(raw) > 8388608:
            raise ValueError("NC1 exceeds 8 MiB")
        report = nc1(raw.decode("ascii"), on_profile=lines.extend)
        lines.extend(circle(x,y,d/2) for x,y,d in report["holes_x_y_diameter_mm"])
    else:
        raise ValueError("Choose one STEP, DXF or NC1 file")
    return report, lines, triangles


class Reader(QThread):
    ready = Signal(object)

    def run(self):
        try:
            self.ready.emit(load(self.path))
        except Exception as exc:
            self.ready.emit(str(exc) or type(exc).__name__)


class View(QWidget):
    def reset(self):
        self.yaw, self.pitch, self.zoom = -.65, -.95, 1
        self.offset = QPointF()
        self.update()

    def scene(self, lines, triangles):
        self.lines = lines
        self.faces = np.asarray(triangles, dtype=float)
        self.reset()
        if triangles:
            points = self.faces.reshape(-1,3)
            self.faces -= (points.min(0)+points.max(0))/2
            self.radius = max(np.linalg.norm(self.faces, axis=2).max(), 1e-9)
        elif lines:
            points = np.concatenate(lines)
            self.center = (points.min(0)+points.max(0))/2
            self.span = np.maximum(np.ptp(points, axis=0), 1e-9)

    def mousePressEvent(self, e):
        self.last = e.position()

    def mouseMoveEvent(self, e):
        delta = e.position()-self.last
        self.last = e.position()
        if self.faces.size and e.buttons() & Qt.LeftButton:
            self.yaw += delta.x()*.012
            self.pitch += delta.y()*.012
        else:
            self.offset += delta
        self.update()

    def wheelEvent(self, e):
        self.zoom = min(50,max(.05,self.zoom*(1.15 if e.angleDelta().y()>0 else 1/1.15)))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        try:
            w,h = self.width(),self.height()
            p.fillRect(self.rect(), QColor("#101c2c"))
            p.setPen(QColor("#1b2c40"))
            for x in range(0,w,32):
                p.drawLine(x,0,x,h)
            for y in range(0,h,32):
                p.drawLine(0,y,w,y)
            if not self.lines and not self.faces.size:
                p.setPen(QColor("#bdefff"))
                p.drawText(self.rect(), Qt.AlignCenter, "Drop a STEP, DXF or NC1 file here")
                return
            p.translate(QPointF(w/2,h/2)+self.offset)
            p.setRenderHint(QPainter.Antialiasing)
            if self.lines:
                scale = min(np.array([w,h])/self.span)*.86*self.zoom
                p.setPen(QPen(QColor("#54eced"),2))
                for line in self.lines:
                    p.drawPolyline(QPolygonF([QPointF(x,-y) for x,y in (line-self.center)*scale]))
                return
            c,s = cos(self.yaw),sin(self.yaw)
            a,b = cos(self.pitch),sin(self.pitch)
            f = self.faces @ np.array([[c,s*a,s*b],[-s,c*a,c*b],[0,-b,a]])
            normal = np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0])
            light = abs(normal @ [.3,-.45,.8])/np.maximum(np.linalg.norm(normal,axis=1),1e-16)
            scale = min(w,h)*.45*self.zoom/self.radius
            # Resolve visibility per pixel so long triangles cannot hide nearby holes.
            p.resetTransform()
            f[:,:,0] = w/2+self.offset.x()+scale*f[:,:,0]
            f[:,:,1] = h/2+self.offset.y()-scale*f[:,:,1]
            depth = np.full((h,w),-np.inf)
            pixels = np.zeros((h,w,4),dtype=np.uint8)
            low = np.maximum(np.floor(f[:,:,:2].min(axis=1)),0).astype(int)
            high = np.minimum(np.ceil(f[:,:,:2].max(axis=1)),[w,h]).astype(int)
            for tri, intensity, (x0,y0), (x1,y1) in zip(f,light,low,high):
                if x0>=x1 or y0>=y1:
                    continue
                (x,y,z),(u,v,t),(m,n,l) = tri
                det = (u-x)*(n-y)-(m-x)*(v-y)
                if abs(det)<1e-10:
                    continue
                dx = np.arange(x0,x1)[None,:]+.5-x
                dy = np.arange(y0,y1)[:,None]+.5-y
                a = (dx*(n-y)-dy*(m-x))/det
                b = (dy*(u-x)-dx*(v-y))/det
                d = z+a*(t-z)+b*(l-z)
                buf = depth[y0:y1,x0:x1]
                mask = (a>=-1e-8)&(b>=-1e-8)&(a+b<=1.00000001)&(d>buf)
                buf[mask] = d[mask]
                q = int(125*intensity)
                pixels[y0:y1,x0:x1][mask] = [35+q,85+q,119+q,255]
            p.drawImage(0,0,QImage(pixels.data,w,h,w*4,QImage.Format_RGBA8888))
        finally:
            p.end()


class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FabVey CAD Toolkit  /  0.5.0")
        self.setAcceptDrops(True)
        self.resize(1120,710)
        self.setStyleSheet("""
            QWidget {background:#0a1322;color:#edf6ff;font:10pt 'Segoe UI'}
            QPushButton {background:#20334b;padding:9px 16px;border-radius:5px}
            QPushButton:hover {background:#156178}
            QPushButton#open {background:#37e1df;color:#081728;font-weight:bold}
            QPlainTextEdit {background:#152337;border:0;padding:10px;color:#baddf3;font:10pt Consolas}
            QLabel#brand {color:#37e1df;font:bold 19pt 'Segoe UI'}
        """)
        host = QWidget()
        self.setCentralWidget(host)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(18,16,18,16)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        logo = QLabel("FabVey")
        logo.setObjectName("brand")
        bar.addWidget(logo)
        bar.addWidget(QLabel("   CAD TOOLKIT    /    LOCAL INSPECTION"))
        bar.addStretch()
        self.view = View()
        self.view.scene([],[])
        self.report = None
        self.worker = None
        self.status = QLabel("Ready   /   Open trusted local files only")
        for title,action in [("Demo",self.demo),("Fit",self.view.reset),("Save JSON",self.save),
                             ("Open file",self.choose)]:
            btn = QPushButton(title)
            if title=="Open file":
                btn.setObjectName("open")
            btn.clicked.connect(action)
            bar.addWidget(btn)
        layout.addSpacing(8)
        body = QHBoxLayout()
        layout.addLayout(body,1)
        body.addWidget(self.view, 1)
        right = QVBoxLayout()
        body.addLayout(right)
        right.addWidget(QLabel("INSPECTION REPORT"))
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setAcceptDrops(False)
        self.details.setFixedWidth(320)
        self.details.setPlaceholderText("STEP   Assembly and volumes\nDXF     Profile and contour checks\nNC1     Plate and bore clearance")
        right.addWidget(self.details)
        layout.addWidget(self.status)
        layout.addWidget(QLabel("Left drag   Orbit 3D     /     Right drag   Pan     /     Wheel   Zoom          Review only  -  no manufacturing approval"))
        self.status.setTextFormat(Qt.PlainText)

    def demo(self):
        if self.busy():
            return
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
        from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
        part = BRepPrimAPI_MakeBox(140,80,12).Shape()
        for x in (20,120):
            for y in (20,60):
                axis = gp_Ax2(gp_Pnt(x,y,-1),gp_Dir(0,0,1))
                part = BRepAlgoAPI_Cut(part,BRepPrimAPI_MakeCylinder(axis,6,14).Shape()).Shape()
        faces = []
        mesh(part,faces)
        self.file = Path("Synthetic plate")
        self.display((dict(example=True,size_mm=[140,80,12],through_bores=4,diameter_mm=12),[],faces))

    def choose(self):
        path = QFileDialog.getOpenFileName(self,"Open CAD file","",FILTER)[0]
        if path:
            self.open_path(path)

    def save(self):
        if self.report is None:
            self.status.setText("Open a file before saving a report")
            return
        path = QFileDialog.getSaveFileName(self,"Save report","inspection.json","JSON (*.json)")[0]
        if path:
            try:
                if Path(path).suffix.lower() != ".json":
                    raise ValueError("Use a .json filename")
                with open(path,"x",encoding="utf8") as f:
                    f.write(self.details.toPlainText())
                self.status.setText("Saved "+path)
            except (OSError,ValueError) as exc:
                self.status.setText(str(exc))

    def busy(self):
        return self.worker is not None and self.worker.isRunning()

    def dragEnterEvent(self,e):
        urls = e.mimeData().urls()
        if len(urls)==1 and urls[0].isLocalFile() and not self.busy():
            e.acceptProposedAction()

    def dropEvent(self,e):
        urls = e.mimeData().urls()
        if len(urls)==1 and urls[0].isLocalFile() and not self.busy():
            e.acceptProposedAction()
            self.open_path(urls[0].toLocalFile())

    def open_path(self,path):
        if self.busy():
            return
        self.report = None
        self.details.clear()
        self.view.scene([],[])
        self.file = Path(path)
        self.status.setText("Reading "+self.file.name)
        if self.worker:
            self.worker.deleteLater()
        self.worker = Reader(self)
        self.worker.path = self.file
        self.worker.ready.connect(self.display)
        self.worker.start()

    def display(self,result):
        if isinstance(result,str):
            self.status.setText("Cannot inspect "+self.file.name)
            self.details.setPlainText(result)
            return
        self.report, lines, faces = result
        self.view.scene(lines,faces)
        self.details.setPlainText(json.dumps(self.report,indent=2))
        self.status.setText(self.file.name+("   /   Check contours" if "warning" in self.report else "   /   Review"))

    def closeEvent(self,event):
        if self.busy():
            event.ignore()
        else:
            event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("FabVey CAD Toolkit")
    win = Studio()
    win.show()
    if sys.argv[1:2] == ["--smoke-test"]:
        try:
            win.demo()
            if win.view.faces.size == 0 or win.view.grab().isNull():
                return 3
            for file in sys.argv[2:]:
                win.file = Path(file)
                win.display(load(file))
                if win.view.grab().isNull():
                    return 4
            return 0
        except Exception:
            import traceback
            traceback.print_exc()
            return 2
    if len(sys.argv)>1:
        win.open_path(sys.argv[1])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
