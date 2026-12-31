# Can you spot the missing edge?

[Watch the 26-second MP4](https://raw.githubusercontent.com/Jay075Sahil/fabvey-cad-toolkit/main/demo/FabVey-v0.5.0.mp4) or [download the clip](FabVey-v0.5.0.mp4).

The silent demo uses the v0.5.0 viewer with a scripted camera and synthetic data. All inputs are linked below. The STEP, DXF and NC1 examples represent different parts.

| Time | Try it | Expected result |
| --- | --- | --- |
| 0:00 | Orbit [drilled-plate.step](drilled-plate.step) | Four through holes in a 140 x 80 x 12 mm solid |
| 0:07 | Inspect [reference.dxf](reference.dxf) | One outer loop and one circular inner loop |
| 0:12 | Inspect [open-edge.dxf](open-edge.dxf) | The left edge is missing. The viewer reports a contour warning. |
| 0:17 | Inspect [plate.nc1](../samples/plate.nc1) | Two bores. Inspection only, no machine validation. |
| 0:22 | Click Demo | A synthetic plate appears without opening any file. |

![Open DXF example showing an absent left edge and a contour warning](open-edge.png)

## Reproduce the DXF check

From the project root after [installation](../README.md), run these separately.

```sh
fabvey-cad demo/reference.dxf --contours
fabvey-cad demo/open-edge.dxf --contours
```

Expected exit codes are 0 and 2 respectively. Both files have the same overall dimensions.
If your result differs, please [share a minimal synthetic example](https://github.com/Jay075Sahil/fabvey-cad-toolkit/issues/new/choose) with the exporter, units and expected result. Please keep client drawings private.
