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
            if len(point) == 3:
                points.append(point)
    require(ids, "Empty DATA section")
    require(not refs - ids, f"Undefined references {sorted(refs-ids)[:10]}")
    return dict(entities=len(ids), types=dict(sorted(counts.items())),
                point_count_3d=len(points), raw_point_bounds=(
                    [list(map(min, zip(*points))), list(map(max, zip(*points)))] if points else None),
                scope="Stored 3D points only. Units and assembly transforms unresolved.")


def nc1(text):
    """Check one axis-aligned rectangular B plate with optional v-face holes."""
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
        if row == "BO" and block == "AK":
            block = row
            continue
        items = row.replace("u", " u ").split()
        require(block and len(items) == (9 if block == "AK" else 6)
                and items[0] == "v" and items[2] == "u", f"Unsupported record on row {index}")
        a, b, *values = [number(t) for t in items[1:2]+items[3:]]
        if block == "AK":
            require(not any(values), "Curves or bevels unsupported")
            points.append((a, b))
        else:
            diameter, depth = values
            r = diameter / 2
            require(depth == 0 and 0 < r < min(a, b, x-a, y-b), "Invalid depth or hole outside plate")
            require(all(dist((a, b), (u, v)) > r+s/2 for u, v, s in holes),
                    "Duplicate, touching or overlapping holes")
            holes.append((a, b, diameter))
    require(len(points) == 5 and points[0] == points[-1] and
            set(points) == {(0, 0), (x, 0), (x, y), (0, y)} and
            all(a == c or b == d for (a, b), (c, d) in zip(points, points[1:])),
            "Expected one closed rectangular contour matching the header")
    require(block != "BO" or holes, "Empty BO block")
    return dict(mark=header[3], grade=header[4], quantity=int(header[5]),
                size_mm=[x, y, thickness], holes_x_y_diameter_mm=holes,
                scope="Rectangular plate subset only. No manufacturing approval.")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=["step", "nc1"])
    cli.add_argument("file", type=Path)
    args = cli.parse_args(argv)
    try:
        with args.file.open("rb") as f:
            raw = f.read(8_388_609)
        require(len(raw) <= 8_388_608, "Input exceeds 8 MiB")
        result = {"step": step, "nc1": nc1}[args.mode](raw.decode("ascii"))
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

