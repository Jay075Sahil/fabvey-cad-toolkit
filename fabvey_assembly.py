"""Single-file STEP assembly inspection via Open Cascade XDE."""
from collections import Counter
from pathlib import Path


def analyze(path, on_shape=None):
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.TDocStd import TDocStd_Document
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDF import TDF_Label
    from OCP.collections import Sequence_TDF_Label as TDF_LabelSequence
    from OCP.TDataStd import TDataStd_Name
    from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool as T
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopAbs import TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    path = Path(path).resolve(strict=True)
    doc = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    reader = STEPCAFControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.Transfer(doc):
        raise ValueError("STEP import failed")
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    roots = TDF_LabelSequence()
    tool.GetFreeShapes(roots)
    nodes, counts = [], Counter()
    box = Bnd_Box()

    def limits(b):
        v = b.Get()
        return [v.Xmin, v.Ymin, v.Zmin, v.Xmax, v.Ymax, v.Zmax]

    def name(label):
        attr = TDataStd_Name()
        if label.FindAttribute(TDataStd_Name.GetID_s(), attr):
            return attr.Get().ToExtString()
        return ""

    def visit(label, parent, location, depth):
        if depth > 100 or len(nodes) >= 50000:
            raise ValueError("Assembly depth or occurrence limit")
        occurrence = name(label)
        if T.IsReference_s(label):
            location = location.Multiplied(T.GetLocation_s(label))
            target = TDF_Label()
            if not T.GetReferredShape_s(label, target):
                raise ValueError("Unresolved component")
            label = target
        tr = location.Transformation()
        idx = len(nodes)
        node = dict(id=idx, parent=parent, occurrence=occurrence, product=name(label),
                    definition=label.Tag(), world_transform=[
                        [tr.Value(i,j) for j in range(1,5)] for i in range(1,4)])
        nodes.append(node)
        if T.IsAssembly_s(label):
            children = TDF_LabelSequence()
            T.GetComponents_s(label, children)
            if not children.Length():
                raise ValueError("Empty assembly")
            for i in range(1, children.Length()+1):
                visit(children.Value(i), idx, location, depth+1)
            return
        shape = T.GetShape_s(label)
        if shape.IsNull() or not BRepCheck_Analyzer(shape).IsValid():
            raise ValueError(f"Invalid shape at occurrence {idx}")
        shape = shape.Moved(location)
        if on_shape:
            on_shape(shape)
        bounds = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, bounds, False, False)
        box.Add(bounds)
        solids = TopExp_Explorer(shape, TopAbs_SOLID)
        volumes = []
        while solids.More():
            props = GProp_GProps()
            BRepGProp.VolumeProperties_s(solids.Current(), props)
            if props.Mass() <= 0:
                raise ValueError("Nonpositive solid volume")
            volumes.append(props.Mass())
            solids.Next()
        if not volumes:
            raise ValueError(f"No solid at occurrence {idx}")
        counts[label.Tag()] += 1
        node.update(bounds_mm=limits(bounds), solids=len(volumes), volume_mm3=sum(volumes))

    for i in range(1, roots.Length()+1):
        visit(roots.Value(i), None, TopLoc_Location(), 0)
    if not counts:
        raise ValueError("No components")
    return dict(nodes=nodes, quantities=dict(counts), bounds_mm=limits(box),
                summed_volume_mm3=sum(n.get("volume_mm3", 0) for n in nodes))
