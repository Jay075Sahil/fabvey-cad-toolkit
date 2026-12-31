"""Run from a clean toolkit checkout on Windows x64."""
from importlib.metadata import distributions
from pathlib import Path
import sys
import PyInstaller.__main__

site = Path(sys.prefix)/"Lib"/"site-packages"
args = ["--onefile","--windowed","--noupx","--name","FabVey","--noconfirm",
        "--add-binary",str(site/"cadquery_ocp_novtk.libs"/"*.dll")+":cadquery_ocp_novtk.libs",
        "--add-data","LICENSE:licenses/FabVey","--collect-data","ezdxf"]
for dist in distributions():
    for file in dist.files or ():
        if file.name.lower().startswith(("license","copying","notice")) and ".." not in file.parts:
            src = Path(dist.locate_file(file))
            if src.is_file() and src.suffix.lower() in ("",".txt",".md",".rst",".html"):
                args.extend(["--add-data",str(src)+":licenses/"+str(file.parent)])
PyInstaller.__main__.run(args+["fabvey_desktop.py"])
