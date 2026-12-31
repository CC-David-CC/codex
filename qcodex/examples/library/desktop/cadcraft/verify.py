"""Check this CADCraft exercise offline. Pass your own Shelf-plan.dxf to check it too."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COUNTS = {"Line": 14, "Polyline": 3, "Text": 8, "Hatch": 1}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def execute(cli, args, folder):
    return subprocess.run(
        [cli, *args],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )


def read(cli, args, folder):
    result = execute(cli, args, folder)
    require(not result.returncode, result.stderr or result.stdout)
    return result.stdout


def entities(file):
    """Read the entity section of the text DXF in this exercise."""
    lines = file.read_text(encoding="utf-8-sig").splitlines()
    require(len(lines) % 2 == 0, "Incomplete DXF")
    pairs = [(int(k), v) for k, v in zip(lines[::2], lines[1::2])]
    first = pairs.index((2, "ENTITIES")) + 1
    last = pairs.index((0, "ENDSEC"), first)
    groups = []
    for code, text in pairs[first:last]:
        if code == 0:
            groups.append([])
        groups[-1].append((code, text))
    return groups


def outline(file, expected=(120, 60)):
    """Find the rectangular outline by its actual vertices, without fixed handles."""
    found = []
    origins = []
    for group in entities(file):
        if group[0][1] != "LWPOLYLINE":
            continue
        if not int(dict(group).get(70, "0")) & 1:
            continue
        xs = [float(t) for c, t in group if c == 10]
        ys = [float(t) for c, t in group if c == 20]
        if len(xs) != 4 or len(ys) != 4 or any(c == 42 and float(t) for c, t in group):
            continue
        corners = {(round(x, 5), round(y, 5)) for x, y in zip(xs, ys)}
        if (
            len(corners) == 4
            and len({x for x, _ in corners}) == len({y for _, y in corners}) == 2
        ):
            origins.append((min(xs), min(ys)))
            found.append((round(max(xs) - min(xs), 5), round(max(ys) - min(ys), 5)))
    require(
        found == [expected],
        f"Expected one {expected[0]} x {expected[1]} rectangle, got {found}",
    )
    return found[0], origins[0]


def check_openings(cli, dxf, folder, origin, scale):
    """Check this sheet's two round openings from the saved geometry, independently of its labels."""
    centers = []
    radius = 6 * scale
    for row in entities(dxf):
        if row[0][1] != "LWPOLYLINE":
            continue
        bulges = [float(v) for k, v in row if k == 42]
        if not any(bulges):
            continue
        fields = dict(row)
        require(int(fields.get(70, "0")) & 1, "An opening is no longer closed")
        xs = [float(v) for k, v in row if k == 10]
        ys = [float(v) for k, v in row if k == 20]
        require(
            len(xs) == len(ys) == len(bulges) == 4,
            "Each opening needs four quarter arcs",
        )
        vertices = list(zip(xs, ys))
        cx, cy = sum(xs) / 4, sum(ys) / 4
        for i, (x, y) in enumerate(vertices):
            x2, y2 = vertices[(i + 1) % 4]
            cross = (x - cx) * (y2 - cy) - (y - cy) * (x2 - cx)
            dot = (x - cx) * (x2 - cx) + (y - cy) * (y2 - cy)
            require(
                abs(math.hypot(x - cx, y - cy) - radius) < 1e-5,
                f"Expected {2 * radius:g} mm openings. Check the actual geometry and scale.",
            )
            require(
                abs(dot) < 1e-5
                and cross * bulges[0] > 0
                and abs(bulges[i] - math.copysign(math.tan(math.pi / 8), cross)) < 1e-6,
                "Check the curvature and direction of each opening",
            )
        # An arc in a polyline needs both the current handle and a point on that arc.
        require(5 in fields, "The opening has no entity handle")
        params = {"mode": "radius", "handle": fields[5], "point": vertices[0]}
        result = json.loads(
            read(
                cli, ["run", dxf, "--cmd", "measuregeom " + json.dumps(params)], folder
            )
        )
        require(
            abs(result["radius"] - radius) < 1e-5
            and abs(result["diameter"] - 2 * radius) < 1e-5,
            "CADCraft measured an unexpected opening diameter",
        )
        centers.append((round(cx - origin[0], 5), round(cy - origin[1], 5)))
    require(
        sorted(centers) == [(16 * scale, 30 * scale), (104 * scale, 30 * scale)],
        f"Check the locations of both openings. Found {centers}",
    )


def check_words(dxf, revision):
    expected = [
        "SHELF PLATE",
        "DETAIL A",
        "120",
        "120 x 60 mm",
        "2 holes DIA 12",
        "Scale 1:2",
        "WORKSHOP / 01",
        revision,
    ]
    actual = [
        " ".join(dict(row).get(1, "").split())
        for row in entities(dxf)
        if row[0][1] == "TEXT"
    ]
    require(
        sorted(actual) == sorted(expected), "One of the eight editable labels changed"
    )


def check(cli, file, label, folder, scale=1):
    saved = digest(file)
    info = json.loads(read(cli, ["info", file], folder))
    require(
        info["counts"] == COUNTS and info["entityCount"] == 26,
        f"{file.name} object counts changed",
    )
    require(not info["skipped"]["count"], f"{file.name} has unread objects")
    commands = [
        'getvar {"name":"INSUNITS"}',
        'getvar {"name":"MEASUREMENT"}',
        'find {"find":"REV"}',
    ]
    args = ["run", file]
    for command in commands:
        args.extend(["--cmd", command])
    if file.suffix.lower() == ".dwg":
        args.extend(["--save", folder / "roundtrip.dxf"])
    units, metric, search = map(json.loads, read(cli, args, folder).splitlines())
    require((units["value"], metric["value"]) == (4, 1), f"{file.name} must be in mm")
    require(
        search["total"] == 1
        and search["matches"][0]["snippet"] == label
        and search["matches"][0]["type"] == "Text",
        f"{file.name} needs one editable {label}",
    )
    dxf = (folder / "roundtrip.dxf") if file.suffix.lower() == ".dwg" else file
    check_words(dxf, label)
    size, origin = outline(dxf, (120 * scale, 60 * scale))
    check_openings(cli, dxf, folder, origin, scale)
    require(saved == digest(file), f"{file.name} changed while checking")
    print(
        f"{file.name}  {size[0]:g} x {size[1]:g} mm  {label}  26 editable objects, two {12 * scale:g} mm openings"
    )


def exercise(cli, candidate=None, paper=None):
    pdf = HERE / "Shelf.pdf"
    original = digest(pdf)
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        source = temp / "import.dxf"

        def command(page):
            params = {
                "path": str(pdf),
                "page": page,
                "scale": 2,
                "text": True,
                "fills": True,
                "lineweights": True,
            }
            return ["run", "--metric", "--cmd", "pdfimport " + json.dumps(params)]

        first = json.loads(read(cli, [*command(1), "--save", source], temp))
        require(
            first["imported"] == 26 and first["page"] == 1 and first["pages"] == 2,
            "Unexpected import result",
        )
        print(*first.get("warnings", []), sep="\n")
        check(cli, source, "REV A", temp)
        for name in ["Shelf.dxf", "Shelf-plan.dxf", "Revised.dxf", "Revised.dwg"]:
            check(
                cli,
                HERE / "Reference" / name,
                "REV A" if name == "Shelf.dxf" else "REV B",
                temp,
            )
        if candidate:
            check(cli, candidate, "REV B", temp)
        if paper:
            check(cli, paper, "REV A", temp, scale=0.5)
            print(
                "The uncalibrated drawing is at paper size. Its text still shows full-size measurements."
            )
        scan = execute(cli, [*command(2), "--save", temp / "scan.dxf"], temp)
        require(
            scan.returncode
            and "no editable vector content" in scan.stderr
            and not (temp / "scan.dxf").exists(),
            "Unexpected result for scanned page 2",
        )
        require(original == digest(pdf), "Shelf.pdf changed")
        print(
            "Page 2 identified as a scan. No empty drawing saved. Source PDF unchanged."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="cadcraft-cli", help="Path to cadcraft-cli")
    parser.add_argument(
        "drawing", type=Path, nargs="?", help="Optional result of the revision exercise"
    )
    parser.add_argument(
        "--paper",
        type=Path,
        help="Optional page 1 paper-size import with unchanged REV A",
    )
    opts = parser.parse_args()
    cli_path = Path(opts.cli).expanduser()
    try:
        exercise(
            str(cli_path.resolve()) if cli_path.is_file() else opts.cli,
            opts.drawing.resolve() if opts.drawing else None,
            opts.paper.resolve() if opts.paper else None,
        )
    except (
        OSError,
        ValueError,
        IndexError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        parser.exit(1, f"Check failed. {error}\n")
