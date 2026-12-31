"""Compare flat, millimetre DXF geometry in the original drawing frame."""
import argparse
import json
import math
from pathlib import Path

import ezdxf
from ezdxf.lldxf.const import DXFError

__version__ = "0.2.0"


def xy(v):
    point = (float(v[0]), float(v[1]))
    if not all(map(math.isfinite, point)):
        raise ValueError("Non-finite coordinate")
    return point


def inspect(path):
    """Read every supported modelspace entity, including hidden layers."""
    doc = ezdxf.readfile(path)
    if doc.units != 4:
        raise ValueError("Explicit millimetre units required ($INSUNITS = 4)")
    segments, circles = [], []
    for entity in doc.modelspace():
        d = entity.dxf
        kind = entity.dxftype()
        if tuple(d.get("extrusion", (0, 0, 1))) != (0, 0, 1) or d.get("thickness", 0):
            raise ValueError("Expected XY geometry without extrusion or thickness")
        if kind == "CIRCLE":
            if d.center.z or not math.isfinite(d.radius) or d.radius <= 0:
                raise ValueError("Invalid or elevated circle")
            circles.append((*xy(d.center), float(d.radius)))
            continue
        if kind == "LINE":
            if d.start.z or d.end.z:
                raise ValueError("Elevated line")
            pairs = [(xy(d.start), xy(d.end))]
        elif kind == "LWPOLYLINE":
            if d.elevation or d.const_width or len(entity) < 2:
                raise ValueError("Elevated, wide or incomplete polyline")
            vertices = []
            for x, y, start, end, bulge in entity.get_points("xyseb"):
                if start or end or bulge:
                    raise ValueError("Widths and arc bulges are unsupported")
                vertices.append(xy((x, y)))
            if entity.closed:
                vertices.append(vertices[0])
            pairs = zip(vertices, vertices[1:])
        else:
            raise ValueError(f"Unsupported entity {kind} on layer {d.layer}")
        for a, b in pairs:
            if a == b:
                raise ValueError("Zero-length segment")
            segments.append(tuple(sorted((a, b))))
    if not segments and not circles:
        raise ValueError("Empty modelspace")
    return {"segments": sorted(segments), "circles": sorted(circles)}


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

    diff = {key: _unmatched(a[key], b[key], test)
            for key, test in (("segments", edge), ("circles", circle))}
    return {"match": not any(any(group.values()) for group in diff.values()),
            "tolerance_mm": tolerance, "differences": diff}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path, nargs="?")
    parser.add_argument("--tolerance", type=float, default=0.01, metavar="MM")
    args = parser.parse_args(argv)
    try:
        result = (compare(args.reference, args.candidate, args.tolerance)
                  if args.candidate else inspect(args.reference))
    except (ValueError, OSError, DXFError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result.get("match", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())

