"""Verify this shelf-plate exercise in temporary copies with SolidCraft CLI."""

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
AREA = 120 * 60 - 2 * math.pi * 6**2
INSPECT = [("sketch.inspect", {"sketch": name}) for name in ("Drawing", "Text")]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def drawing_key(curve):
    require(
        curve.get("type") in {"line", "arc"},
        "This exercise keeps the imported lines and arcs. "
        f"Found {curve.get('type', 'an unknown curve')} instead. Check the DXF import.",
    )

    def xy(field):
        pair = curve.get(field)
        require(
            isinstance(pair, list)
            and len(pair) == 2
            and all(type(n) in (float, int) and math.isfinite(n) for n in pair),
            f"Check the imported curve's {field} coordinates",
        )
        return tuple(round(n, 5) for n in pair)

    key = (curve["type"], xy("start_at"), xy("end_at"))
    if curve["type"] == "arc":
        return key + (xy("center_at"), round(curve["radius"], 5))
    return key


def labels(notes, revision=None):
    rows = []
    for link in notes["links"]:
        require(link["kind"] == "text", "A label is no longer editable text")
        source = link["source"]
        name = source["text"]
        if name == "REV B" and revision:
            name = revision
        rows.append(
            (
                name,
                *[round(v, 5) for v in source["at"]],
                round(source["angle"], 5),
                round(source["height"], 5),
            )
        )
    require(len(rows) == 8, "Expected eight editable text labels")
    return sorted(rows)


def check(cli, folder, inputs):
    log = folder / "results.json"

    def run(*args):
        log.unlink(missing_ok=True)
        result = subprocess.run(
            [cli, *args, "--json-out", log, "--quiet"],
            cwd=folder,
            capture_output=True,
            check=False,
            text=True,
            timeout=120,
        )
        require(
            result.returncode == 0,
            result.stderr or result.stdout or "SolidCraft failed",
        )
        return json.loads(log.read_text(encoding="utf-8"))

    def commands(steps, *options):
        script = folder / "commands.json"
        script.write_text(
            json.dumps(
                {
                    "commands": [
                        {"command": key, "params": params} for key, params in steps
                    ]
                }
            ),
            encoding="utf-8",
        )
        return run(
            "run",
            script,
            "--param-check",
            "strict",
            "--fail-on-missing-fonts",
            "--results",
            *options,
        )

    shutil.copyfile(HERE / "Plan.dxf", folder / "Plan.dxf")
    start = folder / "Imported.sc"
    params = {"path": "Plan.dxf", "name": "Drawing", "plane": "XY", "text_sketch": True}
    report, sketch, notes = commands(
        [("sketch.insert_dxf", params), *INSPECT], "--save", start
    )
    require(report["curves"] == 26 and report["texts"] == 8, "Unexpected DXF import")
    warnings = report.get("warnings", [])
    require(
        len(warnings) == 1 and "1 HATCH" in warnings[0],
        "Review the DXF import warnings",
    )
    require([row[0] for row in labels(notes)].count("REV B") == 1, "Expected one REV B")
    print("DXF   26 curves, 8 labels. SolidCraft skipped one hatch.")
    original = sorted(map(drawing_key, sketch["curves"]))

    def plate_profile(shape):
        profiles = [p for p in shape["profiles"] if abs(p["area_mm2"] - AREA) < 1e-4]
        require(len(profiles) == 1, "Expected one plate with the correct net area")
        return profiles[0]

    material = plate_profile(sketch)
    outlines = [c for c in sketch["curves"] if c["id"] in material["curves"]]
    corners = {(46, 92), (166, 92), (166, 152), (46, 152)}
    require(
        len(outlines) == 4 and {drawing_key(c)[1] for c in outlines} == corners,
        "The 120 × 60 mm outline changed",
    )
    arcs = [drawing_key(c) for c in sketch["curves"] if c["type"] == "arc"]
    require(
        sorted(a[3:] for a in arcs) == [((62, 122), 6)] * 4 + [((150, 122), 6)] * 4,
        "Check the two 12 mm circles",
    )
    helpers = {
        drawing_key(c)
        for c in sketch["curves"]
        if c["type"] == "line" and c not in outlines
    }
    require(len(helpers) == 14, "Expected 14 annotation lines")

    def inspect(name, path):
        geometry, text = commands(INSPECT, "--in", path)
        require(
            len(geometry["curves"]) == len(original),
            f"{name} has {len(geometry['curves'])} curves. The sample has {len(original)}. "
            "Import the DXF directly and keep the original linework.",
        )
        require(geometry["plane"] == sketch["plane"], "Expected the original XY plane")
        require(
            sorted(map(drawing_key, geometry["curves"])) == original, "Linework changed"
        )
        require(
            labels(text) == labels(notes, "REV C"),
            "Check revision, labels and their placement",
        )
        prepared = name != "Review"
        construction = {drawing_key(c) for c in geometry["curves"] if c["construction"]}
        require(
            construction == (helpers if prepared else set()),
            "Incorrect construction lines",
        )
        outer = plate_profile(geometry)
        if prepared:
            require(
                len(geometry["profiles"]) == 3
                and len(outer["hole_pieces"]) == 2
                and all(len(p) == 4 for p in outer["hole_pieces"]),
                "The plate needs two unbroken circular holes",
            )
        state = run("eval", path, "--fail-on-warnings")
        if name == "Plate":
            require(
                state["body_count"] == 1 and state["bodies"][0]["name"] == "Plate",
                "Expected one solid named Plate",
            )
            body = state["bodies"][0]
            require(
                body["closed"]
                and body["face_types"] == {"plane": 6, "cylinder": 2}
                and state["total"]["open_bodies_skipped"] == 0,
                "Check the two cylindrical walls and the six flat faces",
            )
            active = [
                step["type"]
                for step in state["timeline"]
                if not step["suppressed"] and not step["rolled_back"]
            ]
            require(
                active == ["Sketch", "Sketch", "ExtrudeFeature"],
                "Use the existing sketches and a single editable extrusion",
            )
            center = [round(x, 5) for x in body["center_of_mass"]]
            require(
                center[:2] == [106, 122] and abs(center[2]) == 3,
                "Check the placement of the plate and its openings",
            )
            box = state["total"]["bbox"]
            dimensions = [round(b - a, 5) for a, b in zip(box["min"], box["max"])]
            require(
                dimensions == [120, 60, 6]
                and abs(state["total"]["volume_mm3"] - AREA * 6) < 0.001,
                "Check the plate thickness and through holes",
            )
            print(f"Plate   120 × 60 × 6 mm. One body, {AREA * 6:,.3f} mm³.")
        else:
            require(
                state["body_count"] == 0, "The 2D design should have no solid bodies"
            )
            print(
                f"{name}   REV C, 26 curves, 8 labels, {len(construction)} construction lines, {AREA:,.3f} mm²."
            )

    for name, file in inputs.items():
        copy = folder / (name + ".sc")
        shutil.copyfile(file, copy)
        inspect(name, copy)
    (revision,) = [r for r in notes["links"] if r["source"]["text"] == "REV B"]
    revised = folder / "Revised check.sc"
    commands(
        [
            ("sketch.edit", {"sketch": "Text"}),
            ("sketch.edit_text", {"link": revision["id"], "text": "REV C"}),
            ("sketch.finish", {}),
        ],
        "--in",
        start,
        "--save",
        revised,
    )
    print("Independent replay")
    inspect("Review", revised)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="solidcraft-cli")
    names = ("Review", "Prepared", "Plate")
    for name in names:
        parser.add_argument(
            "--" + name.lower(), type=Path, help=f"Check your own {name}.sc"
        )
    args = parser.parse_args()
    inputs = {
        name: (
            getattr(args, name.lower()) or HERE / "Reference" / (name + ".sc")
        ).resolve()
        for name in names
    }
    try:
        originals = {
            p: digest(p)
            for p in [HERE / "Shelf.pdf", HERE / "Plan.dxf", *inputs.values()]
        }
        with tempfile.TemporaryDirectory() as temp:
            check(
                shutil.which(args.cli) or str(Path(args.cli).resolve()),
                Path(temp),
                inputs,
            )
        require(
            all(digest(file) == sha for file, sha in originals.items()),
            "An input file changed",
        )
        print("All originals unchanged.")
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Check failed. {exc}\n")
