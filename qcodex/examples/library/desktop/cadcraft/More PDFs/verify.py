"""Recreate the four CADCraft 0.22.1 examples in a temporary folder without a model."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
# Independent expectations for the workshop sheets. Sizes refer to the main rectangle.
CASES = {
    "Both.pdf": ("Bookcase.dxf", 2, 2, 2, (119.9995, 59.9800), "REV C"),
    "Rotate.pdf": ("Turn.dxf", 1, 1, 2, (59.9800, 119.9995), "REV A"),
    "Notes.pdf": ("Notes.dxf", 1, 1, 1, None, "REV C"),
    "Plotted.pdf": ("Outline.dxf", 1, 1, 2, None, None),
}
NAMES = {"TEXT": "Text", "LINE": "Line", "LWPOLYLINE": "Polyline", "HATCH": "Hatch"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def entities(drawing):
    """Read the ENTITIES section of the text DXFs produced by this exercise."""
    lines = drawing.read_text(encoding="utf-8-sig").splitlines()
    check(len(lines) % 2 == 0, "Incomplete DXF")
    pairs = [(int(k), v) for k, v in zip(lines[::2], lines[1::2])]
    start = pairs.index((2, "ENTITIES")) + 1
    records = []
    for k, v in pairs[start:pairs.index((0, "ENDSEC"), start)]:
        if k == 0:
            records.append([])
        records[-1].append((k, v))
    return records


def rectangles(records):
    for record in records:
        if record[0][1] != "LWPOLYLINE" or not int(dict(record).get(70, 0)) & 1:
            continue
        if any(k == 42 and float(v) for k, v in record):
            continue
        x = [float(v) for k, v in record if k == 10]
        y = [float(v) for k, v in record if k == 20]
        if (len(x) == len(y) == len(set(zip(x, y))) == 4
                and len(set(x)) == len(set(y)) == 2
                and all((x[i] == x[i-1]) != (y[i] == y[i-1]) for i in range(4))):
            yield round(max(x) - min(x), 4), round(max(y) - min(y), 4)


def exercise(cli, row):
    source = row["source"]
    saved, page, pages, scale, dimensions, revision = CASES[source]
    pdf = HERE / source
    reference = HERE / "Reference" / saved
    check((row["save"], row["page"], row["scale"]) == (saved, page, scale), "Unexpected case")
    check(digest(pdf) == row["source_sha256"], f"Input changed for {source}")
    check(digest(reference) == row["output_sha256"], f"Reference changed for {saved}")
    request = HERE / "Requests" / (pdf.stem + ".txt")
    check(request.read_text(encoding="utf-8").strip() == row["prompt"], "Request changed")

    with tempfile.TemporaryDirectory(prefix="pdf drawing ") as tmp:
        result = Path(tmp) / saved

        def run(*args):
            proc = subprocess.run([cli, *args], cwd=tmp, capture_output=True,
                                  encoding="utf-8", timeout=90)
            check(proc.returncode == 0, proc.stderr or proc.stdout)
            return proc.stdout

        params = {"path": str(pdf), "page": page, "scale": scale}
        args = ["run", "--metric", "--cmd", "pdfimport " + json.dumps(params)]
        if revision == "REV C":
            # Obtain the current handle from a fresh import, never from the reference file.
            found = json.loads(run(*args, "--cmd", 'find {"find":"REV A"}').splitlines()[-1])
            check(found["total"] == 1 and found["matches"][0]["snippet"] == "REV A",
                  "Expected one editable revision label")
            change = {"handle": found["matches"][0]["handle"], "text": revision}
            args.extend(["--cmd", "textedit " + json.dumps(change)])
        imported = json.loads(run(*args, "--save", result).splitlines()[0])
        check((imported["page"], imported["pages"]) == (page, pages), "Wrong PDF page")
        data = entities(result)
        check(imported["imported"] == len(data), "Object lost when saving")
        check(Counter(e[0][1] for e in data) == row["objects"], "Unexpected object types")
        info = json.loads(run("info", result))
        expected = {NAMES[k]: n for k, n in row["objects"].items()}
        check(info["counts"] == expected and not info["skipped"]["count"], "Reopen failed")
        units, metric = map(json.loads, run(
            "run", result, "--cmd", 'getvar {"name":"INSUNITS"}',
            "--cmd", 'getvar {"name":"MEASUREMENT"}').splitlines())
        check((units["value"], metric["value"]) == (4, 1), "Expected millimetres")
        words = [dict(e)[1] for e in data if e[0][1] == "TEXT"]
        if revision:
            check([s for s in words if s.startswith("REV")] == [revision], "Wrong revision")
            check(any("Ø 12" in word for word in words), "Missing diameter note")
        else:
            check(not words, "Expected outlined letters")
        details = revision or "no editable text"
        if dimensions:
            check(list(rectangles(data)) == [dimensions], "Unexpected size or rotation")
            details += f", {dimensions[0]:.4f} × {dimensions[1]:.4f} mm"
        check(digest(result) == row["output_sha256"], f"{saved} differs from 0.22.1 reference")
        check(digest(pdf) == row["source_sha256"], "Source changed during conversion")
        print(f"{source} → {saved}   {len(data)} objects, {details}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="cadcraft-cli", help="Path to cadcraft-cli")
    options = parser.parse_args()
    binary = Path(options.cli).expanduser()
    rows = json.loads((HERE / "report.json").read_text(encoding="utf-8"))["cases"]
    check(sorted(row["source"] for row in rows) == sorted(CASES), "Incomplete case list")
    for case in rows:
        exercise(str(binary.resolve()) if binary.is_file() else options.cli, case)
