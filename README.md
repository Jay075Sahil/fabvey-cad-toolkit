# FabVey CAD Toolkit

Offline geometry checks for fabrication drawings. This standalone project uses synthetic examples and is independent of the SOLIDWORKS add-in.

## Compare two DXFs

A clipped plate can have the correct length and width and still have its clip and bore on the wrong side. This tool compares coordinates directly, without rotating, shifting or mirroring either file. Results are JSON. Python 3.10+ is required.

From a checkout in a fresh virtual environment:

```sh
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

- Modelspace only, explicit millimetres, XY plane. Supports LINE, CIRCLE and straight zero-width LWPOLYLINE. Other entities, including INSERT, ARC and text, stop comparison.
- Each segment or circle can match only once. Endpoint order is immaterial. The default 0.01 mm tolerance applies to endpoint distance, circle centre distance and radius difference independently. Choose a tolerance appropriate for your review.
- Layer names, colours, path direction and drawing order are ignored. Hidden layers count. Splitting an edge changes the segment list. Circles carry no drilling intent.
- Use small profiles. Candidate searching can be slow for dense drawings. A match does not establish correct units in the original design, closed contours, material, tool paths or machining approval.

## Development

Run `python -m unittest -v`. See [contributing](CONTRIBUTING.md) for reporting a failure and [the roadmap](ROADMAP.md) for planned work.
