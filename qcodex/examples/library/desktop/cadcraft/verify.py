"""Check this CADCraft exercise offline. Pass your own Shelf-plan.dxf to check it too."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
COUNTS = {"Line": 14, "Polyline": 3, "Text": 8, "Hatch": 1}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def execute(cli, args, folder):
    return subprocess.run([cli, *args], cwd=folder, capture_output=True, text=True, timeout=90)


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


def outline(file):
    """Find the rectangular outline by its actual vertices, without fixed handles."""
    found = []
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
        if len(corners) == 4 and len(set(x for x, _ in corners)) == len(set(y for _, y in corners)) == 2:
            found.append((round(max(xs) - min(xs), 5), round(max(ys) - min(ys), 5)))
    require(found == [(120, 60)], f"Expected one 120 x 60 rectangle, got {found}")
    return found[0]


def check(cli, file, label, folder):
    saved = digest(file)
    info = json.loads(read(cli, ["info", file], folder))
    require(info["counts"] == COUNTS and info["entityCount"] == 26, f"{file.name} object counts changed")
    require(not info["skipped"]["count"], f"{file.name} has unread objects")
    commands = ['getvar {"name":"INSUNITS"}', 'getvar {"name":"MEASUREMENT"}', 'find {"find":"REV"}']
    args = ["run", file]
    for command in commands:
        args.extend(["--cmd", command])
    if file.suffix.lower() == ".dwg":
        args.extend(["--save", folder / "roundtrip.dxf"])
    units, metric, search = map(json.loads, read(cli, args, folder).splitlines())
    require((units["value"], metric["value"]) == (4, 1), f"{file.name} must be in mm")
    require(search["total"] == 1 and search["matches"][0]["snippet"] == label
            and search["matches"][0]["type"] == "Text", f"{file.name} needs one editable {label}")
    dxf = (folder / "roundtrip.dxf") if file.suffix.lower() == ".dwg" else file
    size = outline(dxf)
    require(saved == digest(file), f"{file.name} changed while checking")
    print(f"{file.name}  {size[0]:g} x {size[1]:g} mm  {label}  26 editable objects")


def exercise(cli, candidate=None):
    pdf = HERE / "Shelf.pdf"
    original = digest(pdf)
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        source = temp / "import.dxf"

        def command(page):
            params = {"path": str(pdf), "page": page, "scale": 2, "text": True,
                      "fills": True, "lineweights": True}
            return ["run", "--metric", "--cmd", "pdfimport " + json.dumps(params)]
        first = json.loads(read(cli, [*command(1), "--save", source], temp))
        require(first["imported"] == 26 and first["page"] == 1 and first["pages"] == 2,
                "Unexpected import result")
        print(*first.get("warnings", []), sep="\n")
        check(cli, source, "REV A", temp)
        for name in ["Shelf.dxf", "Shelf-plan.dxf", "Revised.dxf", "Revised.dwg"]:
            check(cli, HERE / "Reference" / name, "REV A" if name == "Shelf.dxf" else "REV B", temp)
        if candidate:
            check(cli, candidate, "REV B", temp)
        scan = execute(cli, [*command(2), "--save", temp / "scan.dxf"], temp)
        require(scan.returncode and "no editable vector content" in scan.stderr
                and not (temp / "scan.dxf").exists(), "Unexpected result for scanned page 2")
        require(original == digest(pdf), "Shelf.pdf changed")
        print("Page 2 identified as a scan. No empty drawing saved. Source PDF unchanged.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="cadcraft-cli", help="Path to cadcraft-cli")
    parser.add_argument("drawing", type=Path, nargs="?", help="Optional result of the revision exercise")
    opts = parser.parse_args()
    cli_path = Path(opts.cli).expanduser()
    exercise(str(cli_path.resolve()) if cli_path.is_file() else opts.cli,
             opts.drawing.resolve() if opts.drawing else None)
