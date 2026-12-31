# FabVey CAD Toolkit

Offline geometry checks for fabrication drawings. This standalone project uses synthetic examples and is independent of the SOLIDWORKS add-in.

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

## STEP and NC1 inspection (v0.3.0)

Run directly from the extracted source archive with Python 3.10 or later.
These two commands use only the standard library.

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
contour starting at any corner. Gross area excludes no holes. Collinear corners, self-intersections and over 1000 edges or 1000 holes are rejected. All coordinates are in millimetres on
face v with datum u. Optional BO rows must have positive diameters and
zero depth. Circles touching or crossing each other or a boundary fail.
Other faces, arcs, bevels, internal contours and additional operation blocks
are unsupported. No controller simulation, machining allowance, material
certification or manufacturing release is provided.

For a reproducible report include the command, software version and smallest
synthetic example that triggers the issue. Do not submit customer files.

## Windows PowerShell setup

From the extracted folder containing pyproject.toml, run these commands.
No activation or execution policy changes are needed.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\fabvey-inspect.exe nc1 samples/plate.nc1
.\.venv\Scripts\fabvey-cad.exe --help
```
