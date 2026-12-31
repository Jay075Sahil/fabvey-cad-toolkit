"""Create a synthetic solid for packaged viewer testing."""
from pathlib import Path
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone

if __name__ == "__main__":
    path = Path("demo.step")
    if path.exists():
        raise FileExistsError(path)
    writer = STEPControl_Writer()
    if writer.Transfer(BRepPrimAPI_MakeBox(10,20,30).Shape(), STEPControl_AsIs) != IFSelect_RetDone:
        raise RuntimeError("Transfer failed")
    if writer.Write(str(path)) != IFSelect_RetDone:
        raise RuntimeError("Write failed")
