"""Generate two synthetic profiles with identical extents and opposite hands."""
from pathlib import Path
import ezdxf


def plate(path, mirror=False, shift=0):
    doc = ezdxf.new("R2010", units=4)
    view = doc.modelspace()
    corners = [(0, 0), (180, 0), (180, 60), (160, 80), (0, 80)]
    view.add_lwpolyline([(180-x if mirror else x, y) for x, y in corners], close=True)
    view.add_circle((140 if mirror else 40+shift, 30), radius=6)
    if Path(path).exists():
        raise FileExistsError(path)
    doc.saveas(path)


if __name__ == "__main__":
    plate("reference.dxf")
    plate("mirrored.dxf", mirror=True)
