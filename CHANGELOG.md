# Changelog

## 0.5.0

- Add a Windows desktop viewer with a synthetic plate demo, 3D STEP orbit, DXF and NC1 profile display, drag-and-drop and JSON export.
- Test nested STEP mesh placement, orbit reset and invalid input handling.
- Package a portable Windows executable and publish a SHA-256 checksum after smoke tests.

## 0.4.0

- Inspect nested STEP solid assemblies using the optional Open Cascade backend.
- Check DXF loops, NC1 internal polygons, net area and feature clearance.
- Install on Windows from the extracted source using install-windows.cmd.

## 0.3.0

- Measure STEP polylines and inventory analytic radii.
- Compare DXF arcs and bulged edges.
- Check NC1 simple polygons and bore clearance.
- Add installation tests on Windows and Linux.

## 0.2.0 (first GitHub release)

- Added a standalone STEP inventory with reference and point checks.
- Added a restricted NC1 plate checker with contour and hole checks.
- Included synthetic STEP and NC1 samples and six new regression tests.
- Retained the DXF comparator and its seven regression tests.

No machine approval or production files are included.
