# FabVey CAD Toolkit

Offline geometry checks for fabrication drawings. This standalone project uses synthetic examples and is independent of the SOLIDWORKS add-in.

[Watch the 26-second demo](https://raw.githubusercontent.com/Jay075Sahil/fabvey-cad-toolkit/main/demo/FabVey-v0.5.0.mp4) | [Try the sample files](demo/)

## Desktop preview for Windows x64

[Download FabVey.exe](https://github.com/Jay075Sahil/fabvey-cad-toolkit/releases/download/v0.5.0/FabVey.exe) |
[Release and SHA-256](https://github.com/Jay075Sahil/fabvey-cad-toolkit/releases/tag/v0.5.0) |
[Report a reproducible case](https://github.com/Jay075Sahil/fabvey-cad-toolkit/issues/new/choose)

![Live synthetic four-hole plate in the desktop preview](demo05.png)

1. Download the unsigned portable executable. Compare `Get-FileHash .\FabVey.exe` with SHA256SUMS.txt. If your organization restricts unsigned software, use the source build or ask your administrator.
2. Click **Demo** to try the viewer without providing files. Expect four through holes.
3. Drag with the left button to orbit the solid. Right-drag to pan, use the wheel to zoom, and click **Fit** to reset.
4. Drop one trusted local file onto the viewer or choose **Open file**. STEP solids appear in 3D. DXF contours and supported NC1 plates stay in 2D. The bundled engine uses no cloud service.
5. Choose **Save JSON** and a new filename. Reports may include product names. Remove identifying data before sharing.

The executable extracts its runtime into a temporary folder on startup. Allow time for it to load.
The CPU renderer is intended for small parts and assemblies. Preview tessellation is approximate
and capped at 150,000 triangles. Large files may be slow. A preview is never a machining release.

### Build the desktop app from source

In a fresh Python 3.13 x64 virtual environment on Windows, run:

```powershell
python -m pip install ".[desktop]" pyinstaller==6.22.3
python -m unittest -v
python examples.py
python demo_step.py
python build_desktop.py
Start-Process .\dist\FabVey.exe -ArgumentList "--smoke-test reference.dxf demo.step samples/plate.nc1" -Wait -PassThru
```

The smoke test exits with 0 on success. For development run `fabvey-desktop`.
To report bugs include the version, input type, steps and a synthetic example. No client drawings please.
See [third-party software](THIRD_PARTY.md).

## CLI installation for v0.5.0

Download and extract the [source ZIP](https://github.com/Jay075Sahil/fabvey-cad-toolkit/archive/refs/tags/v0.5.0.zip).
On Windows x64 with Python 3.13 on PATH, run the following in PowerShell in the extracted folder.
The script installs a private Python environment for this toolkit under LocalAppData.
Internet is needed for installation. No administrator access or system PATH change is required.
Choose a fresh folder via FABVEY_INSTALL_DIR for a second install.
To uninstall, remove only that version's environment folder.

```powershell
.\install-windows.cmd
$bin = "$env:LOCALAPPDATA\FabVey-CAD-Toolkit\0.5.0\Scripts"
& "$bin\python.exe" examples.py
& "$bin\fabvey-cad.exe" reference.dxf --contours
& "$bin\fabvey-inspect.exe" nc1 samples/plate.nc1 --min-web 3
& "$bin\fabvey-inspect.exe" assembly "your-assembly.step"
```

The DXF demo should find one outer profile and one inner loop. Share a small synthetic
[issue](https://github.com/Jay075Sahil/fabvey-cad-toolkit/issues/new/choose) if you see a different result.

### What the checks cover

- **Assembly** uses Open Cascade XDE. Install with `python -m pip install ".[assembly]"` on supported platforms (tested with Python 3.13).
  Use trusted self-contained STEP solids only. The report lists the occurrence tree,
  3x4 world transforms, product names, per-definition quantities, global XYZ minima
  followed by maxima in mm, and summed solid volume. Definition IDs are local to one import.
  Overlaps count twice. External references, assembly constraints, exact interference tests,
  material mass and verification of every source entity are outside scope.
- **Contours** checks for open ends, crossings, branches and invalid rings.
  Curves are approximated with up to 0.001 mm chord deviation and coordinates
  snapped to a 0.0000001 mm grid. Tiny gaps or near tangencies may be missed.
  The reported area uses even-odd nesting. Multiple outer profiles are allowed.
- **NC1** accepts closed straight-sided IK loops between AK and BO in the same
  explicit face and datum format. Net area subtracts pockets and bores.
  Optional `--min-web` checks pairwise feature clearance and feature-to-exterior
  distance in mm. It does not check narrow necks within a single contour.
  No default shop clearance is assumed.

## Compare two DXFs

A clipped plate can have the correct length and width and still have its clip and bore on the wrong side. This tool compares coordinates directly, without rotating, shifting or mirroring either file. Results are JSON. Python 3.10+ is required.

From a checkout in a fresh virtual environment:

```sh
python -m pip install --upgrade pip
python -m pip install .
python examples.py
fabvey-cad reference.dxf
fabvey-cad reference.dxf reference.dxf
fabvey-cad reference.dxf mirrored.dxf --tolerance 0.01
```

The last command should exit with **1**. It reports a missing circle at (40, 30) and an extra one at (140, 30), both with radius 6 mm. The clipped edges differ too. The examples refuse to overwrite existing files.

| Exit | Meaning |
| --- | --- |
| 0 | Inspection completed or all supported primitives matched |
| 1 | Differences detected |
| 2 | Invalid input or unsupported geometry |

## What a match means

- Modelspace only, explicit millimetres, XY plane. Supports LINE, CIRCLE, ARC and straight or bulged zero-width LWPOLYLINE. Other entities, including INSERT and text, stop comparison.
- Each arc, segment or circle can match only once. Endpoint order is immaterial. The default 0.01 mm tolerance applies to endpoint distance, circle centre distance and radius difference independently. Arcs also compare counterclockwise start, midpoint, end and arc length. Choose a tolerance appropriate for your review.
- Layer names, colours, path direction and drawing order are ignored. Hidden layers count. Splitting an edge changes the segment list. Circles carry no drilling intent.
- Use small profiles. Candidate searching can be slow for dense drawings. A match does not establish correct units in the original design, closed contours, material, tool paths or machining approval.

## Development

Run `python -m unittest -v`. See [contributing](CONTRIBUTING.md) for reporting a failure and [the roadmap](ROADMAP.md) for planned work.

## STEP and NC1 inspection (v0.5.0)

Run directly from the extracted source archive with Python 3.10 or later.
Install the toolkit first. NC1 checks require Shapely.

```sh
python fabvey_inspect.py step samples/points.step
python fabvey_inspect.py nc1 samples/plate.nc1
```

After installation, replace `python fabvey_inspect.py` with `fabvey-inspect`.
Both commands emit JSON. Exit 0 means the supported checks completed. Exit 2
means an input error, an unsupported feature or a failed check. Use ASCII
files up to 8 MiB. The example files are synthetic and for testing only.

**STEP** expects a single Part 21 DATA section. It counts entity types,
checks duplicate IDs and dangling references, and reports the coordinate
range of stored 3D CARTESIAN_POINT entities. It measures POLYLINE lengths and reports CIRCLE, CYLINDRICAL_SURFACE and SPHERICAL_SURFACE radii by entity ID in raw units. It does not resolve units,
placements, surface extrema, solid topology or assembly transforms. The
sample contains two points and a polyline. Never use raw point bounds
as stock dimensions. This is an inventory tool, not a STEP schema validator.

**NC1** checks the subset illustrated in samples/plate.nc1. It requires
a 24-line header after ST (excluding ** comments), profile code B,
PL thickness * width, zero end cuts, and one closed simple polygonal AK
contour starting at any corner. Gross area is measured before drilling and pocketing. Collinear corners, self-intersections and over 1000 edges or 1000 holes are rejected. All coordinates are in millimetres on
face v with datum u. Optional BO rows must have positive diameters and
zero depth. Circles touching or crossing each other or a boundary fail.
Other faces, arcs, bevels, nonpolygonal pockets and additional operation blocks
are unsupported. No controller simulation, machining allowance, material
certification or manufacturing release is provided.

For a reproducible report include the command, software version and smallest
synthetic example that triggers the issue. Do not submit customer files.

## Basic PowerShell setup without assembly support

From the extracted folder containing pyproject.toml, run these commands.
No activation or execution policy changes are needed.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\fabvey-inspect.exe nc1 samples/plate.nc1
.\.venv\Scripts\fabvey-cad.exe --help
```
