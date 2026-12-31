"""Rebuild the scan exercise offline with the three Craft CLIs. Only accepts this fixture."""

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import tempfile

from verify import HERE, digest, entities, read, require


SOURCE = "b8f2525a48441b136bb8c1d5170ef603f4eaf6f6d5ad86bb76dea88ba458471b"

# These regions were checked by eye on the shelf drawing. The strokes spelling
# the labels would otherwise sit on top of the new editable OCR characters.
LABEL_BOXES = [
    [[8, 193], [350, 224]],     # heading
    [[30, 3], [351, 40]],       # footer, excluding the small filled swatch
    [[187, 77], [351, 167]],    # notes
    [[96, 60], [116, 84]],      # dimension
]


def cad_commands(cad, folder, commands, output=None):
    args = ["run", "--metric"]
    for name, params in commands:
        args.extend(["--cmd", f"{name} {json.dumps(params)}"])
    if output:
        args.extend(["--save", output])
    return list(map(json.loads, read(cad, args, folder).splitlines()))


def inspect_trace(cad, file, folder):
    info = json.loads(read(cad, ["info", file], folder))
    require(not info["skipped"]["count"], "Some trace entities could not be opened")
    drawings = entities(file)
    counts = Counter(dict(g)[8] for g in drawings)
    require(counts["Trace_review"] > 10 and counts["OCR_review"] >= 6, "Check both layers")
    require(counts["OCR_review"] == info["counts"].get("Text"), "Check text recovery")
    outlines = []
    labels = []
    for group in drawings:
        fields = dict(group)
        if fields[0] == "TEXT":
            labels.append(fields[1])
        if fields[0] != "LWPOLYLINE" or not int(fields[70]) & 1:
            continue
        xs = [float(v) for c, v in group if c == 10]
        ys = [float(v) for c, v in group if c == 20]
        width, height = max(xs) - min(xs), max(ys) - min(ys)
        if abs(width - 120) < 1 and abs(height - 60) < 1:
            outlines.append((width, height))
    require(len(outlines) == 1, "Check traced outline bounds")
    require("REV A" in labels and "SHELF PLATE" in labels and "?" not in labels, "Check OCR labels")
    width, height = outlines[0]
    print(f"{file.name}  {counts['Trace_review']} traced objects  {len(labels)} text fragments")
    print(f"Trace bounds approximately {width:.3f} x {height:.3f} mm. Check the corners and hole profiles.")
    return counts, labels


def rebuild(pdf, vec, cad, folder):
    source = HERE / "Shelf.pdf"
    require(digest(source) == SOURCE, "This exercise uses label locations specific to the supplied Shelf.pdf")
    status = json.loads(read(pdf, ["run", "ocr_status"], folder))
    require(any(e["id"] == "ocrs" and e["available"] for e in status["engines"]),
            "Install PDFCraft's matching ocrs models to rebuild the example. You can open Reference/Trace.dxf directly.")

    # Work from the raster page alone. No drawing coordinates come from the vector page.
    read(pdf, ["extract", source, "--pages", "2", "--out", "Scan.pdf"], folder)
    require(not read(pdf, ["text", "Scan.pdf"], folder).strip(), "Expected an image-only page")
    read(pdf, ["render", "Scan.pdf", "--page", "1", "--dpi", "170", "--out", "Ink.jpg"], folder)
    trace = {"preset": "Outline", "params": {"threshold": 158, "noise": 3, "strokeWidth": 14,
                                            "paths": 75, "snapCurvesToLines": True}}
    read(vec, ["--safe-mode", "run", "--in", "Ink.jpg", "--cmd", "select.all", "--cmd",
               "imageTrace.makeAndExpand", "--params", json.dumps(trace), "--export", "Outline.dxf"], folder)

    workflow = [
        {"tool": "doc_open", "args": {"path": "Scan.pdf"}},
        {"tool": "ocr_recognize", "args": {"doc": 1, "pages": [1], "output_mode": "editable",
                                          "out": "Letters.pdf", "dpi": 300, "engine": "ocrs"}},
    ]
    (folder / "ocr.json").write_text(json.dumps(workflow), encoding="utf-8")
    report = json.loads(read(pdf, ["run", "--script", "ocr.json", "--report"], folder))
    require(report["ok"], "OCR failed")
    text = report["steps"][-1]["result"][0]["pages"][0]["text"]
    print("Raw OCR", text)
    require("REV A" in text and "2 holes" in text and "120 x 60 mm" in text, "Review OCR before proceeding")

    base = [("import", {"path": "Outline.dxf", "scale": 2})]
    regions = [("select", {"window": bounds}) for bounds in LABEL_BOXES]
    wire, *areas = cad_commands(cad, folder, base + regions)
    require(all(area["selected"] for area in areas), "Check label positions on the trace")
    duplicated = [h for area in areas for h in area["handles"]]
    retained = [h for h in wire["handles"] if h not in duplicated]
    require(retained and len(duplicated) == len(set(duplicated)), "Unexpected selection overlap")

    commands = base + [
        ("erase", {"handles": duplicated}),
        ("layer.new", {"name": "Trace_review", "color": 8}),
        ("properties.set", {"handles": retained, "layer": "Trace_review", "color": "ByLayer"}),
        ("pdfimport", {"path": "Letters.pdf", "page": 1, "scale": 2, "text": True}),
        ("find", {"find": "?"}),
    ]
    result = cad_commands(cad, folder, commands)
    require(result[0]["handles"] == wire["handles"], "Import handles changed between passes")
    bogus = result[-1]["matches"]
    # The swatch at lower left was mistaken for a question mark. Keep its traced shape.
    if bogus:
        require(len(bogus) == 1 and bogus[0]["snippet"] == "?", "Review ambiguous punctuation")
        commands.append(("erase", {"handles": [bogus[0]["handle"]]}))
    commands.append(("layer.set", {"name": "PDF_Text", "newName": "OCR_review", "color": 4}))
    saved = folder / "Trace.dxf"
    final = cad_commands(cad, folder, commands, saved)
    require(final[:len(result)] == result, "The import or selections changed between passes")
    require(inspect_trace(cad, saved, folder) == inspect_trace(cad, HERE / "Reference/Trace.dxf", folder),
            "The rebuilt result differs from the checked sample")
    require(digest(source) == SOURCE, "Source changed")
    return saved


def locate(name):
    path = shutil.which(str(Path(name).expanduser()))
    if not path:
        raise ValueError(f"Cannot find {name}. Supply its full path.")
    return str(Path(path).resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for program in ("cad", "pdf", "vector"):
        parser.add_argument("--" + program, default=program + "craft-cli")
    parser.add_argument("--out", type=Path, help="Optional new DXF path. Existing files are preserved.")
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result = rebuild(locate(opts.pdf), locate(opts.vector), locate(opts.cad), Path(tmp))
        if opts.out:
            require(opts.out.suffix.lower() == ".dxf", "Choose a new .dxf path")
            with opts.out.open("xb") as output:
                output.write(result.read_bytes())
