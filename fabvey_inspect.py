"""Read-only, deliberately narrow CAD inspection tools."""
import argparse
from collections import Counter
import json
from math import dist, isfinite
from pathlib import Path
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(text):
    require(re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?", text),
            f"Invalid numeric field {text[:40]!r}")
    value = float(text)
    require(isfinite(value), "Non-finite number")
    return value


def step(text):
    """Inventory a single Part 21 DATA section, in stored coordinates."""
    # Replace strings before inspecting references. Semicolons and # in a
    # product name must never terminate records or create false references.
    pattern = r"'(?:[^']|'')*'|/\*.*?\*/"
    clean = re.sub(pattern, lambda m: "''" if m[0][0] == "'" else " ", text, flags=re.S)
    require("/*" not in clean and "'" not in clean.replace("''", ""), "Unclosed comment or string")
    rows = [r.strip() for r in clean.upper().split(";")]
    require(rows[:2] == ["ISO-10303-21", "HEADER"] and
            rows[-3:] == ["ENDSEC", "END-ISO-10303-21", ""] and
            rows.count("DATA") == 1 and rows.count("ENDSEC") == 2, "Unsupported STEP structure")
    i = rows.index("DATA")
    require(rows[i-1] == "ENDSEC" and any(re.match(r"FILE_SCHEMA\s*\(", r)
                                         for r in rows[2:i]), "Missing STEP header")
    ids, refs, counts, points = set(), set(), Counter(), []
    coords, paths, radii = {}, {}, {}
    for row in rows[i+1:-3]:
        match = re.fullmatch(r"#(\d+)\s*=\s*([A-Z0-9_]*)\s*\((.*)\)", row, re.S)
        require(match, "Malformed entity record")
        key, kind, body = match.groups()
        require(int(key) not in ids, f"Duplicate entity #{key}")
        ids.add(int(key))
        refs.update(map(int, re.findall(r"#(\d+)", body)))
        counts[kind or "COMPLEX"] += 1
        if kind == "CARTESIAN_POINT":
            xyz = re.fullmatch(r"\s*''\s*,\s*\(([^()]*)\)\s*", body)
            require(xyz, f"Malformed point #{key}")
            point = [number(v.strip()) for v in xyz[1].split(",")]
            require(len(point) in (2, 3), f"Unsupported point dimension #{key}")
            coords[int(key)] = point
            if len(point) == 3:
                points.append(point)
        elif kind == "POLYLINE":
            require(re.fullmatch(r"\s*''\s*,\s*\(\s*#\d+(?:\s*,\s*#\d+)+\s*\)\s*", body),
                    "Invalid polyline")
            paths[key] = list(map(int, re.findall(r"#(\d+)", body)))
        elif kind in ("CIRCLE", "CYLINDRICAL_SURFACE", "SPHERICAL_SURFACE"):
            radius = number(body.rsplit(",", 1)[-1].strip())
            require(radius > 0, "Invalid radius")
            radii[key] = radius
    require(ids, "Empty DATA section")
    require(not refs - ids, f"Undefined references {sorted(refs-ids)[:10]}")
    lengths = {}
    for key, path in paths.items():
        require(all(i in coords for i in path), "Expected point reference")
        pts = [coords[i] for i in path]
        require(len(set(map(len, pts))) == 1, "Mixed coordinate dimensions")
        lengths[key] = sum(dist(a, b) for a, b in zip(pts, pts[1:]))
        require(isfinite(lengths[key]), "Length overflow")
    return dict(polyline_lengths=lengths, radii=radii, entities=len(ids), types=dict(sorted(counts.items())),
                point_count_3d=len(points), raw_point_bounds=(
                    [list(map(min, zip(*points))), list(map(max, zip(*points)))] if points else None),
                scope="Stored coordinates only. Units and assembly transforms unresolved.")


def nc1(text, min_web=0, on_profile=None):
    """Check one polygonal B plate with optional v-face holes."""
    require(isfinite(min_web) and min_web >= 0, "Invalid minimum web")
    pockets = []
    lines = [r.strip() for r in text.splitlines() if not r.strip().startswith("**")]
    require(lines and lines[0] == "ST" and lines[-1] == "EN", "Expected ST and final EN")
    header = lines[1:25]
    require(len(header) == 24 and all(header[:8]) and header[7] == "B", "Expected 24 fields and plate B")
    require(header[5].isdigit() and int(header[5]) > 0, "Invalid quantity")
    dims = [number(t) for t in header[8:20]]
    x, y, thickness = dims[0], dims[1], dims[4]
    require(0 < thickness < min(x, y) and max(x, y) <= 100000, "Invalid plate dimensions")
    require(not any(dims[j] for j in (2, 3, 5, 8, 9, 10, 11))
            and min(dims[6:8]) >= 0, "Unsupported stock or end cuts")
    require(re.fullmatch(r"PL\s*\d+(?:\.\d+)?\s*[*Xx]\s*\d+(?:\.\d+)?", header[6]),
            "Expected PL thickness * width")
    require([number(v.strip()) for v in re.split("[*Xx]", header[6][2:])] == [thickness, y],
            "Profile conflicts with header")
    block, points, holes = None, [], []
    for index, row in enumerate(lines[25:-1], 26):
        if row == "AK" and block is None:
            block = row
            continue
        if row == "IK" and block in ("AK", "IK"):
            block = row
            pockets.append([])
            continue
        if row == "BO" and block in ("AK", "IK"):
            block = row
            continue
        items = row.replace("u", " u ").split()
        require(block and len(items) == (9 if block != "BO" else 6)
                and items[0] == "v" and items[2] == "u", f"Unsupported record on row {index}")
        a, b, *values = [number(t) for t in items[1:2]+items[3:]]
        if block != "BO":
            require(not any(values), "Curves or bevels unsupported")
            (points if block == "AK" else pockets[-1]).append((a,b))
        else:
            require(len(holes) < 1000, "Too many holes")
            diameter, depth = values
            r = diameter / 2
            require(depth == 0 and 0 < r < min(a, b, x-a, y-b), "Invalid depth or hole outside plate")
            require(all(dist((a, b), (u, v)) > r+s/2 for u, v, s in holes),
                    "Duplicate, touching or overlapping holes")
            holes.append((a, b, diameter))
    require(4 <= len(points) <= 1001 and points[0] == points[-1], "Invalid closure or count")
    for axis, size in zip(zip(*points), (x, y)):
        require(min(axis) == 0 and max(axis) == size, "Header extent mismatch")
    edges = list(zip(points, points[1:]))
    def side(a, b, p):
        return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])

    for i, (a, b) in enumerate(edges):
        require(abs(side(points[i-1 if i else -2], a, b)) > 1e-9,
                "Degenerate or collinear corner")
        for j in range(i+2, len(edges)):
            if i == 0 and j == len(edges)-1:
                continue
            c, d = edges[j]
            if any(max(min(u,v), min(w,z)) > min(max(u,v), max(w,z))
                   for u,v,w,z in zip(a,b,c,d)):
                continue
            require(side(a,b,c)*side(a,b,d) > 0 or side(c,d,a)*side(c,d,b) > 0,
                    "Self-intersecting contour")
    for u, v, diameter in holes:
        inside = False
        for (a,b), (c,d) in edges:
            dx, dy = c-a, d-b
            t = max(0, min(1, ((u-a)*dx+(v-b)*dy)/(dx*dx+dy*dy)))
            require(dist((u,v), (a+t*dx,b+t*dy)) > diameter/2 + 1e-9, "Hole hits edge")
            if (b > v) != (d > v) and u < a+(v-b)*dx/dy:
                inside = not inside
        require(inside, "Hole outside contour")
    area = abs(sum(a*d-b*c for (a,b),(c,d) in edges))/2
    require(block != "BO" or holes, "Empty BO block")
    from shapely import Point, Polygon
    from math import pi
    outer = Polygon(points)
    cuts = []
    gaps = []
    require(sum(map(len,pockets)) <= 5000, "Too many internal vertices")
    for loop in pockets:
        require(len(loop) >= 4 and loop[0] == loop[-1] and
                len(set(loop[:-1])) == len(loop)-1, "Invalid IK closure or vertex")
        cut = Polygon(loop)
        require(cut.is_valid and cut.area > 0 and outer.contains(cut), "Invalid IK polygon")
        gaps.append(outer.boundary.distance(cut))
        gaps.extend(cut.distance(other) for other in cuts)
        cuts.append(cut)
    for i,(u,v,d) in enumerate(holes):
        center = Point(u,v)
        gaps.append(center.distance(outer.boundary)-d/2)
        gaps.extend(center.distance(cut)-d/2 for cut in cuts)
        gaps.extend(dist((u,v),(a,b))-(d+diam)/2 for a,b,diam in holes[:i])
    gap = min(gaps, default=None)
    require(gap is None or (gap > 1e-9 and gap >= min_web), "Insufficient clearance")
    net = area - sum(c.area for c in cuts) - sum(pi*(d/2)**2 for _,_,d in holes)
    if on_profile:
        on_profile([points] + pockets)
    return dict(net_area_mm2=net, minimum_feature_gap_mm=gap, internal_contours=len(cuts),
                gross_area_mm2=area, mark=header[3], grade=header[4], quantity=int(header[5]),
                size_mm=[x, y, thickness], holes_x_y_diameter_mm=holes,
                scope="Polygonal plate subset only. No manufacturing approval.")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=["step", "nc1", "assembly"])
    cli.add_argument("file", type=Path)
    cli.add_argument("--min-web", type=float, default=None)
    args = cli.parse_args(argv)
    if args.mode != "nc1" and args.min_web is not None:
        cli.error("--min-web applies only to nc1")
    try:
        if args.mode == "assembly":
            from fabvey_assembly import analyze
            result = analyze(args.file)
        else:
            with args.file.open("rb") as f:
                raw = f.read(8_388_609)
            require(len(raw) <= 8_388_608, "Input exceeds 8 MiB")
            text = raw.decode("ascii")
            result = step(text) if args.mode == "step" else nc1(text, args.min_web or 0)
        output = json.dumps(result, indent=2, allow_nan=False)
    except Exception as exc:
        message = "Install the assembly extra" if isinstance(exc, ImportError) and args.mode == "assembly" else str(exc)
        print(json.dumps({"error": message}))
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
