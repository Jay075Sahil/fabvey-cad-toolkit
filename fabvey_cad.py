"""Compare flat, millimetre DXF geometry in the original drawing frame."""
import argparse
import json
import math
from pathlib import Path

import ezdxf
from ezdxf.lldxf.const import DXFError

__version__ = "0.5.0"


def xy(v):
    point = (float(v[0]), float(v[1]))
    if not all(map(math.isfinite, point)):
        raise ValueError("Non-finite coordinate")
    return point


def arc(center, start, end, radius):
    sweep = (end-start) % math.tau
    if not 0 < sweep < math.tau or radius <= 0 or not math.isfinite(radius*sweep):
        raise ValueError("Invalid arc")
    x, y = xy(center)
    def point(t):
        return xy((x+radius*math.cos(t), y+radius*math.sin(t)))
    return (x, y, float(radius), radius*sweep, point(start),
            point(start+sweep/2), point(end))


def inspect(path):
    """Read every supported modelspace entity, including hidden layers."""
    doc = ezdxf.readfile(path)
    if doc.units != 4:
        raise ValueError("Explicit millimetre units required ($INSUNITS = 4)")
    segments, circles, arcs = [], [], []
    for entity in doc.modelspace():
        d = entity.dxf
        kind = entity.dxftype()
        if tuple(d.get("extrusion", (0, 0, 1))) != (0, 0, 1) or d.get("thickness", 0):
            raise ValueError("Expected XY geometry without extrusion or thickness")
        if kind == "ARC":
            if d.center.z:
                raise ValueError("Elevated arc")
            arcs.append(arc(d.center, math.radians(d.start_angle),
                            math.radians(d.end_angle), d.radius))
            continue
        if kind == "CIRCLE":
            if d.center.z or not math.isfinite(d.radius) or d.radius <= 0:
                raise ValueError("Invalid or elevated circle")
            circles.append((*xy(d.center), float(d.radius)))
            continue
        if kind == "LINE":
            if d.start.z or d.end.z:
                raise ValueError("Elevated line")
            pairs = [(xy(d.start), xy(d.end), 0)]
        elif kind == "LWPOLYLINE":
            if d.elevation or d.const_width or len(entity) < 2:
                raise ValueError("Elevated, wide or incomplete polyline")
            vertices, bulges = [], []
            for x, y, start, end, bulge in entity.get_points("xyseb"):
                if start or end or not math.isfinite(bulge):
                    raise ValueError("Invalid width or bulge")
                bulges.append(float(bulge))
                vertices.append(xy((x, y)))
            if entity.closed:
                vertices.append(vertices[0])
            elif bulges[-1]:
                raise ValueError("Unconnected final bulge")
            pairs = zip(vertices, vertices[1:], bulges)
        else:
            raise ValueError(f"Unsupported entity {kind} on layer {d.layer}")
        for a, b, bulge in pairs:
            if a == b:
                raise ValueError("Zero-length segment")
            if bulge:
                arcs.append(arc(*ezdxf.math.bulge_to_arc(a, b, bulge)))
                continue
            segments.append(tuple(sorted((a, b))))
    if not segments and not circles and not arcs:
        raise ValueError("Empty modelspace")
    return {"segments": sorted(segments), "circles": sorted(circles), "arcs": sorted(arcs)}


def _unmatched(left, right, near):
    # Find a maximum one-to-one matching by augmenting paths. A nearest-only
    # search can reuse a single hole or strand a valid neighbouring match.
    owner = {}
    for root in range(len(left)):
        queue, via, seen = [root], {root: None}, set()
        for i in queue:
            for j, item in enumerate(right):
                if j in seen or not near(left[i], item):
                    continue
                seen.add(j)
                if j not in owner:
                    while True:
                        owner[j] = i
                        if via[i] is None:
                            break
                        i, j = via[i]
                    break
                if owner[j] not in via:
                    via[owner[j]] = (i, j)
                    queue.append(owner[j])
            else:
                continue
            break
    used = set(owner.values())
    return {"missing": [v for i, v in enumerate(left) if i not in used],
            "extra": [v for j, v in enumerate(right) if j not in owner]}


def compare(reference, candidate, tolerance=0.01):
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Tolerance must be finite and nonnegative")
    a, b = inspect(reference), inspect(candidate)

    def edge(u, v):
        return any(all(math.dist(p, q) <= tolerance for p, q in zip(u, order))
                   for order in (v, v[::-1]))

    def circle(u, v):
        return math.dist(u[:2], v[:2]) <= tolerance and abs(u[2]-v[2]) <= tolerance

    def curved(u, v):
        return (circle(u, v) and abs(u[3]-v[3]) <= tolerance
                and all(math.dist(p, q) <= tolerance for p, q in zip(u[4:], v[4:])))

    diff = {key: _unmatched(a[key], b[key], test)
            for key, test in (("segments", edge), ("circles", circle), ("arcs", curved))}
    return {"match": not any(any(group.values()) for group in diff.values()),
            "tolerance_mm": tolerance, "differences": diff}


def contours(path):
    from shapely import LineString, MultiLineString, Polygon, line_merge, set_precision
    data = inspect(path)
    edges = list(data["segments"])

    def curve(x, y, r, start, sweep):
        # Limit chord sagitta to 0.001 mm. Keep the matching grid much finer.
        angle = 2*math.acos(max(0, 1-0.001/r))
        if not angle or sweep/angle > 100000:
            raise ValueError("Excessive curve resolution")
        n = max(16, math.ceil(sweep/angle))
        return [(x+r*math.cos(start+sweep*i/n), y+r*math.sin(start+sweep*i/n))
                for i in range(n+1)]

    for x,y,r,length,a,mid,b in data["arcs"]:
        pts = curve(x,y,r,math.atan2(a[1]-y,a[0]-x),length/r)
        pts[0], pts[-1] = a,b
        edges.append(pts)
    for x,y,r in data["circles"]:
        pts = curve(x,y,r,0,math.tau)
        pts[-1] = pts[0]
        edges.append(pts)
    lines = [set_precision(LineString(e), 1e-7, mode="pointwise") for e in edges]
    if any(e.length == 0 for e in lines):
        raise ValueError("Collapsed edge")
    merged = line_merge(MultiLineString(lines))
    loops = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
    if not loops or any(not line.is_ring for line in loops) or not merged.is_simple:
        raise ValueError("Open, branching, overlapping or crossing contours")
    polys = [Polygon(line) for line in loops]
    if any(not p.is_valid or not p.area for p in polys):
        raise ValueError("Invalid contour")
    depths = [sum(other.contains(p) for other in polys if other is not p) for p in polys]
    return dict(loops=len(polys), outer_profiles=depths.count(0),
                internal_loops=sum(d % 2 for d in depths),
                approximate_area_mm2=sum((-1)**d*p.area for d,p in zip(depths,polys)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path, nargs="?")
    parser.add_argument("--tolerance", type=float, default=0.01, metavar="MM")
    parser.add_argument("--contours", action="store_true")
    args = parser.parse_args(argv)
    if args.contours and args.candidate:
        parser.error("--contours takes a single drawing")
    try:
        result = (compare(args.reference, args.candidate, args.tolerance)
                  if args.candidate else (contours if args.contours else inspect)(args.reference))
    except (ValueError, OSError, DXFError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result.get("match", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())

