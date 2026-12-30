"""Verify the companion archive. Pass an optional trusted desktop CLI for a live replay."""

import argparse
import base64
import csv
import hashlib
import io
import json
import math
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "SolidCraft-Workshop.zip"
EXPECTED = "030391e36295671ec7405a558f0fac4edd44df050b96576cad25af0d83843a5e"


def check(test, what):
    if not test:
        raise ValueError(what)


def verify_archive():
    blob = ARCHIVE.read_bytes()
    check(hashlib.sha256(blob).hexdigest() == EXPECTED, "Unexpected archive revision")
    with ZipFile(io.BytesIO(blob)) as z:
        files = {name.removeprefix("Workshop/"): z.read(name) for name in z.namelist()}
    hashes = files.pop("SHA256SUMS").decode().splitlines()
    check(len(hashes) == len(files) == 21, "Incomplete file list")
    for line in hashes:
        digest, name = line.split("  ", 1)
        check(hashlib.sha256(files[name]).hexdigest() == digest, name)
    for project in ["Shuttle", "Span"]:
        name = project + "-guide.txt"
        check(files[name] == (ROOT / name).read_bytes(), name)
    data = json.loads(
        files["data.js"]
        .decode()
        .split("const workshop=", 1)[1]
        .strip()
        .removesuffix(";")
    )
    check(len(data["files"]) == 12, "Missing downloads")
    for name, value in data["files"].items():
        check(base64.b64decode(value, validate=True) == files[unquote(name)], name)
    poses = list(csv.DictReader(io.StringIO(files["Projects/Study.csv"].decode())))
    check(len(poses) == 361, "One degree per step")
    check(len(data["plot"]) == 73, "One trace point per five degrees")
    for step, row in enumerate(poses):
        check(
            int(row["degrees"]) == step
            and abs(float(row["time_s"]) - step / 90) < 1e-8,
            "Study clock",
        )
        theta = math.radians(step)
        x = 16 * math.cos(theta) + math.sqrt(72**2 - (16 * math.sin(theta)) ** 2)
        for version in ["077", "078"]:
            check(
                abs(float(row["carriage_x_mm_" + version]) - x) < 1e-6,
                f"Carriage at {step} degrees",
            )
            check(
                row["pairs_checked_" + version] == "4"
                and row["interferences_" + version] == "0",
                "Interference record",
            )
        if step % 5 == 0:
            sample = data["plot"][step // 5]
            check(
                sample["step"] == step and abs(sample["x"] - x) < 1e-6,
                "Sample position",
            )
            check(
                abs(float(row["trace_x_mm_077"]) - x) < 1e-6
                and abs(float(row["velocity_x_mm_s_077"]) - sample["speed"]) < 1e-6,
                "Native trace",
            )
    print(
        "Verified 21 files, 12 downloads, 361 recorded poses per version and 73 trace samples."
    )
    return files


def replay(cli, folder, files):
    for name in ("Shuttle.sc", "Quarter turn.sc", "Span.sc", "recipe.json"):
        (folder / name).write_bytes(files["Projects/" + name])

    def run(*args):
        subprocess.run(
            [str(cli), "run", *args, "--param-check", "strict", "--quiet"],
            cwd=folder,
            check=True,
            timeout=240,
        )

    def commands(design, steps, save=None):
        params = [{"command": name, "params": values} for name, values in steps]
        (folder / "steps.json").write_text(
            json.dumps({"commands": params}), encoding="utf-8"
        )
        receipt = folder / "results.json"
        receipt.unlink(missing_ok=True)
        run(
            "steps.json",
            "--in",
            design,
            "--results",
            "--json-out",
            receipt.name,
            *(["--save", save] if save else []),
        )
        response = json.loads(receipt.read_bytes())
        check(len(response) == len(params), "Result count")
        return response

    def check_x(record, x):
        box = record["bodies"][0]["bbox"]
        check(abs((box["min"][0] + box["max"][0]) / 2 - x) < 1e-6, "World X position")

    def check_pose(name):
        (position,) = commands(name, [carriage])
        check_x(position, math.sqrt(72**2 - 16**2))

    carriage = ("occurrence.properties", {"occurrence": "Carriage:1"})
    run("recipe.json", "--save", "Rebuilt.sc")
    for index, source in enumerate(["Shuttle.sc", "Rebuilt.sc"]):
        output = f"Pose-{index}.sc"
        first, bom, joints, study, played, clear, after = commands(
            source,
            [
                carriage,
                ("assembly.bom", {}),
                ("joint.list", {"summary": True}),
                ("motion.list", {}),
                ("motion.play", {"study": "One revolution", "step": 90, "quiet": True}),
                ("inspect.interference", {"budget_s": 60}),
                carriage,
            ],
            save=output,
        )
        check_x(first, 88)
        check(
            bom["total_occurrences"] == 4
            and len(bom["rows"]) == 4
            and all(r["count"] == 1 for r in bom["rows"]),
            "Assembly parts",
        )
        check(
            not joints["errors"]
            and not joints["conflicts"]
            and sorted(j["type"] for j in joints["joints"])
            == ["revolute"] * 3 + ["slider"],
            "Joint solution",
        )
        check(
            study["studies"][0]["steps"] == 360
            and not played["conflicts"]
            and not played["stopped_by_contact"]
            and not played["stopped_by_loop"],
            "Study playback",
        )
        check(
            clear["checked"] == 4
            and not any(
                clear[k]
                for k in (
                    "budget_exceeded",
                    "count",
                    "skipped_pairs",
                    "pairs_not_checked",
                )
            ),
            "Quarter-turn interference",
        )
        check_x(after, math.sqrt(72**2 - 16**2))
        check_pose(output)
    check_pose("Quarter turn.sc")
    print(
        "Verified starting and rebuilt assemblies, joints, quarter turns, clearance and reopened copies."
    )
    open_drawing = ("drawing.open", {"drawing": "Span"})
    (opened,) = commands("Span.sc", [open_drawing])
    sheet = opened["sheets"][0]
    check(sheet["size_mm"] == [420, 297], "A3 sheet")
    dim_ids = sheet["views"][0]["dimensions"]
    check(len(dim_ids) == 3, "Three dimension IDs")
    calls = [("drawing.dimension.inspect", {"dimension": key}) for key in dim_ids]
    result = commands(
        "Span.sc",
        [
            open_drawing,
            *calls,
            ("drawing.check", {"sheet": sheet["id"]}),
            (
                "drawing.export",
                {"sheet": sheet["id"], "format": "pdf", "path": "Checked.pdf"},
            ),
        ],
    )
    dims, report, exported = result[1:-2], result[-2], result[-1]
    check(
        sorted(round(r["value"], 6) for r in dims) == [44, 60, 112]
        and all(r["status"] == "ok" and r["exact"] for r in dims),
        "Drawing dimensions",
    )
    check(
        not report["findings"]
        and len(report["coverage"]) == 3
        and all(r["state"] == "covered" for r in report["coverage"]),
        "Drawing checks",
    )
    check(
        len(exported["dimensions"]) == 3
        and all(r["status"] == "ok" and r["drawn"] for r in exported["dimensions"]),
        "PDF dimensions",
    )
    pdf = (folder / "Checked.pdf").read_bytes()
    check(pdf.startswith(b"%PDF-") and len(pdf) == exported["bytes"], "PDF file")
    for name in ["Shuttle.sc", "Quarter turn.sc", "Span.sc"]:
        check(
            (folder / name).read_bytes() == files["Projects/" + name],
            name + " was modified",
        )
    print(
        "Verified the A3 sheet, three dimensions, feature coverage, PDF export and unchanged originals."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "cli", nargs="?", type=Path, help="Path to an installed SolidCraft desktop CLI"
    )
    args = parser.parse_args()
    files = verify_archive()
    if args.cli:
        with tempfile.TemporaryDirectory(prefix="solidcraft-workshop-") as folder:
            replay(args.cli.absolute(), Path(folder), files)


if __name__ == "__main__":
    main()
