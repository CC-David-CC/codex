"""Cross-check this two-bend design, its flat drawing and the bend table."""

import argparse
import csv
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PI = math.pi
HOLES = [(24, 46, 6), (82, 46, 6), (140, 46, 6)]
FOLDS = [3 - PI / 2, 89 + PI / 2]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected, label, tolerance=1e-5):
    check(math.isclose(float(actual), expected, rel_tol=0, abs_tol=tolerance),
          f"{label} expected {expected:.8f}, found {actual}")


def vector(actual, expected, label):
    check(len(actual) == len(expected), label)
    for i, (x, y) in enumerate(zip(actual, expected)):
        close(x, y, f"{label} coordinate {i + 1}")


def depth(rail):
    # Neutral radius = 1 + 0.5 × 2. The two 90 degree bends use pi each.
    return 92 - 6 + 2 * (rail - 3 + PI)


def volume(rail):
    return 2 * (164 * depth(rail) - 3 * PI * 6**2)


def verify_folded(rows, rail):
    params, summary, flat = rows
    (p,) = [x for x in params["parameters"] if x["name"] == "rail"]
    check(p["unit"] == "mm" and not p["error"] and not params["cycles"], "Rail parameter")
    close(p["value"], rail, "Rail")
    (body,) = summary["bodies"]
    check(body["closed"] and body["name"] == "Cove", "Closed sheet")
    vector(body["bbox"]["min"], [0, 0, 0], "Folded minimum")
    vector(body["bbox"]["max"], [164, 92, rail], "Folded maximum")
    close(body["volume_mm3"], volume(rail), "Folded volume", 0.001)
    check(flat["body"] == "Cove" and flat["rule"] == "Cove 2", "Sheet rule")
    close(flat["thickness"], 2, "Thickness")
    close(flat["k_factor"], 0.5, "K factor")
    vector(flat["flat_size_mm"], [164, depth(rail), 2], "Blank")
    holes = sorted([*s["circle"]["center"], s["circle"]["radius"]] for s in flat["cutout_shapes"])
    check(len(holes) == 3 and len(flat["cutouts"]) == 3, "Hole count")
    for actual, expected in zip(holes, HOLES):
        vector(actual, expected, "Cutout")
    check(len(flat["bends"]) == 2, "Bend count")
    for b, y in zip(sorted(flat["bends"], key=lambda e: e["start"][1]), FOLDS):
        check(b["direction"] == "up", "Fold direction")
        for key, expected in [("angle_deg", 90), ("length", 164), ("radius", 1), ("allowance", PI)]:
            close(b[key], expected, key)
        vector(sorted([b["start"][0], b["end"][0]]), [0, 164], "Bend X")
        vector([b["start"][1], b["end"][1]], [y, y], "Bend Y")


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    check(len(rows) == 2, "CSV must contain two bends")
    for i, row in enumerate(sorted(rows, key=lambda r: int(r["bend"]))):
        check(row["direction"] == "up" and row["body"] == "Cove" and row["rule"] == "Cove 2", "CSV labels")
        for key, value in [
            ("bend", i + 1), ("angle_deg", 90), ("included_angle_deg", 90),
            ("allowance_mm", PI), ("thickness_mm", 2), ("length_mm", 164),
            ("k_factor", 0.5), ("radius_mm", 1), ("start_y_mm", FOLDS[i]),
            ("end_y_mm", FOLDS[i]),
        ]:
            close(row[key], value, "CSV " + key)
        vector(sorted([float(row["start_x_mm"]), float(row["end_x_mm"])]), [0, 164], "CSV X")


def entities(path):
    # This small reader is specific to the flat text DXFs in this exercise.
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    check(len(lines) % 2 == 0, "Missing DXF value")
    pairs = [(int(k), v) for k, v in zip(lines[::2], lines[1::2])]
    start = pairs.index((2, "ENTITIES")) + 1
    end = pairs.index((0, "ENDSEC"), start)
    result = []
    for key, value in pairs[start:end]:
        if key == 0:
            result.append({})
        if key in (0, 8, 10, 20, 30, 11, 21, 31, 40):
            check(key not in result[-1], "Repeated geometry field")
            result[-1][key] = value if key in (0, 8) else float(value)
    return result


def drawing(path, rail):
    holes, outline, bends = [], [], []
    for e in entities(path):
        close(e.get(30, 0), 0, "Drawing plane")
        if (e[0], e[8]) == ("CIRCLE", "CUT"):
            holes.append([e[10], e[20], e[40]])
            continue
        check(e[0] == "LINE" and e[8] in ("OUTLINE", "BEND_UP"), "Layer or entity")
        close(e.get(31, 0), 0, "Drawing plane")
        target = outline if e[8] == "OUTLINE" else bends
        target.append(sorted([(e[10], e[20]), (e[11], e[21])]))
    check((len(holes), len(outline), len(bends)) == (3, 4, 2), "Expected three holes and six lines")
    for actual, expected in zip(sorted(holes), HOLES):
        vector(actual, expected, "DXF circle")
    low, high = 46 - depth(rail) / 2, 46 + depth(rail) / 2
    corners = [(0, low), (164, low), (164, high), (0, high)]
    edges = [sorted([corners[i - 1], corners[i]]) for i in range(4)]
    for actual, expected in zip(sorted(outline), sorted(edges)):
        for a, b in zip(actual, expected):
            vector(a, b, "DXF perimeter")
    for actual, y in zip(sorted(bends), FOLDS):
        vector(actual[0], [0, y], "DXF bend start")
        vector(actual[1], [164, y], "DXF bend end")


def run(exe, folder, *args):
    result = subprocess.run(
        [str(exe), *args], cwd=folder, check=True, capture_output=True,
        text=True, encoding="utf-8", timeout=240,
        env=dict(os.environ, SOLIDCRAFT_UPDATE_CHECK="0", CADCRAFT_UPDATE_CHECK="0"),
    )
    return result.stdout


def cad_check(cli, dxf, rail, folder):
    def info(file):
        data = json.loads(run(cli, folder, "info", str(file)))
        check(data["counts"] == {"Circle": 3, "Line": 6}, "CADCraft object counts")
        check(data["skipped"]["count"] == 0, "Unread objects")
        a, b = data["extents"]
        vector(a, [0, 46 - depth(rail) / 2], "CADCraft minimum")
        vector(b, [164, 46 + depth(rail) / 2], "CADCraft maximum")

    info(dxf)
    out = folder / "Reopened.dxf"
    response = run(
        cli, folder, "run", str(dxf),
        "--cmd", 'getvar {"name":"INSUNITS"}',
        "--cmd", 'getvar {"name":"MEASUREMENT"}',
        "--save", str(out),
    )
    units = [json.loads(line)["value"] for line in response.splitlines() if line.startswith("{")]
    check(units == [4, 1], "Expected metric millimetres")
    info(out)
    drawing(out, rail)


def step(cli, folder, input_file, commands, output=None):
    records = [{"command": command, "params": params} for command, params in commands]
    (folder / "Steps.json").write_text(json.dumps({"commands": records}), encoding="utf-8")
    out = folder / "Report.json"
    out.unlink(missing_ok=True)
    run(
        cli, folder, "run", "Steps.json", "--in", str(input_file),
        "--param-check", "strict", "--quiet", "--results", "--json-out", out.name,
        *(["--save", output] if output else []),
    )
    answers = json.loads(out.read_bytes())
    check(len(answers) == len(records), "Incomplete command sequence")
    return answers


def evaluate(root, name, rail, solid, cad):
    files = {suffix: root / f"{name}.{suffix}" for suffix in ("sc", "dxf", "csv")}
    original = {p: p.read_bytes() for p in files.values()}
    drawing(files["dxf"], rail)
    table(files["csv"])
    with tempfile.TemporaryDirectory(prefix="cove-") as env:
        work = Path(env)
        if solid:
            source = work / files["sc"].name
            source.write_bytes(original[files["sc"]])
            query = [
                ("parameters.list", {}),
                ("inspect.measure", {"summary": True}),
                ("sheet.flat_pattern", {"body": "Cove"}),
                ("sheet.export_dxf", {"body": "Cove", "path": "Fresh.dxf"}),
                ("sheet.export_bend_table", {"body": "Cove", "path": "Fresh.csv"}),
            ]
            answers = step(solid, work, source, query)
            verify_folded(answers[:3], rail)
            drawing(work / "Fresh.dxf", rail)
            table(work / "Fresh.csv")
        if cad:
            cad_check(cad, files["dxf"], rail, work)
    check(all(path.read_bytes() == raw for path, raw in original.items()), "Input changed")
    print(f"PASS {name} at {rail:g} mm. Blank 164 × {depth(rail):.6f} mm, 3 holes and 2 bends")


def rebuild(solid, cad):
    with tempfile.TemporaryDirectory(prefix="cove-rebuild-") as env:
        work = Path(env)
        run(solid, work, "run", str(HERE / "Build.json"), "--param-check", "strict",
            "--quiet", "--save", "New.sc")
        for h in (18, 26, 22):
            name = f"Rail-{h}"
            step(solid, work, "New.sc", [
                ("parameters.change", {"name": "rail", "expression": f"{h} mm"}),
                ("sheet.export_dxf", {"path": name + ".dxf", "body": "Cove"}),
                ("sheet.export_bend_table", {"path": name + ".csv", "body": "Cove"}),
            ], name + ".sc")
            evaluate(work, name, h, solid, cad)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solid", type=Path, help="Path to the SolidCraft CLI")
    parser.add_argument("--cad", type=Path, help="Path to the CADCraft CLI")
    parser.add_argument("--result", type=Path, help="Check another .sc and matching .csv and .dxf")
    parser.add_argument("--rail", type=float, default=26, help="Expected rail height for --result")
    args = parser.parse_args()
    solid = args.solid.resolve(strict=True) if args.solid else None
    cad = args.cad.resolve(strict=True) if args.cad else None
    if args.result:
        check(args.result.suffix == ".sc", "Use a .sc file")
        evaluate(args.result.resolve().parent, args.result.stem, args.rail, solid, cad)
    else:
        evaluate(HERE, "Cove", 18, solid, cad)
        evaluate(HERE, "High", 26, solid, cad)
        if solid:
            rebuild(solid, cad)
    if not solid:
        print("SolidCraft checks skipped. Supply --solid to verify the folded body and regenerate outputs.")
    if not cad:
        print("CADCraft checks skipped. Supply --cad to reopen and resave the drawing.")


if __name__ == "__main__":
    main()
