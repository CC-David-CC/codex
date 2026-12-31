"""Reopen Atlas in SolidCraft 0.78 and verify the mechanism without editing the source."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import BadZipFile, ZipFile

HOME = Path(__file__).resolve().parent
SOURCE_HASH = "3b80b67fff55caf9132808e45b02719f14999b54dc1c7f26881ae6a8224ef579"
NAMES = ("Maps", "Prints")
PARTS = ("Index:1", "Index:2")
BOM = {"Case": 1, "Shelf": 11, "Divider": 90, "Index": 2, "Tray": 98}
ORIENTATION = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(got, expected, label, tolerance=1e-5):
    require(math.isclose(got, expected, abs_tol=tolerance, rel_tol=0),
            f"{label} expected {expected}, found {got}")


def vector(got, expected, label, tolerance=1e-5):
    require(len(got) == len(expected), f"{label} has the wrong number of coordinates")
    for coordinate, value in zip(got, expected):
        close(coordinate, value, label, tolerance)


def command(name, **parameters):
    return {"command": name, "params": parameters}


def check_readback(exe, folder, filename, steps, save=None):
    """Each sequence uses a separate CLI process and a fresh read of the file."""
    data = folder / "Steps.json"
    report = folder / "Report.json"
    report.unlink(missing_ok=True)
    data.write_text(json.dumps({"commands": steps}), encoding="utf-8")
    process = subprocess.run(
        [exe, "run", data.name, "--in", filename, "--param-check", "strict",
         "--quiet", "--results", "--json-out", report.name,
         *(["--save", save] if save else [])],
        cwd=folder, capture_output=True, timeout=210, check=False,
    )
    if process.returncode:
        raise ValueError(process.stderr.decode(errors="replace")[-700:] or "SolidCraft refused the design")
    results = json.loads(report.read_bytes())
    require(isinstance(results, list) and len(results) == len(steps), "Incomplete SolidCraft response")
    return results


def placement_grid():
    placements = {"Case:1": (0, 0, 0)}
    for i in range(11):
        placements[f"Shelf:{i+1}"] = (0, 0, 70*i)
    for i in range(90):
        row, column = divmod(i, 9)
        placements[f"Divider:{i+1}"] = (100*column, 0, 70*row)
    trays = 0
    for cell in range(100):
        if cell in (44, 45):
            continue
        row, column = divmod(cell, 10)
        trays += 1
        placements[f"Tray:{trays}"] = (100*column, 0, 70*row)
    placements.update({"Index:1": (0, 0, 0), "Index:2": (100, 0, 0)})
    return placements


GRID = placement_grid()


def expected_box(name, travel):
    category, index = name.split(":")
    if category == "Index":
        offset = travel[int(index)-1]
        x = 412 if index == "1" else 512
        return (x, -14-offset, 315), (x+92, 149-offset, 377)
    raise ValueError(f"Not an index drawer {name}")


def check_box(box, expected, label):
    for key, corner in zip(("min", "max"), expected):
        vector(box[key], corner, label + " " + key, 0.05)


def check_geometry(measures, travel):
    """Check the world bounds of all 505 solids including the 98 fixed drawers."""
    require(measures["body_count"] == len(measures["bodies"]) == 505, "Expected 505 bodies")
    dimensions = {
        "Case": {"Left": ((0, 0, 28), (8, 154, 734)),
                 "Right": ((1008, 0, 28), (1016, 154, 734)),
                 "Back": ((0, 154, 28), (1016, 160, 734)),
                 "Plinth": ((12, 12, 0), (1004, 142, 28))},
        "Shelf": {"Shelf board": ((8, 0, 28), (1008, 154, 34))},
        "Divider": {"Partition": ((106, 0, 34), (110, 154, 98))},
    }
    for kind, x, z in (("Tray", 12, 35), ("Index", 412, 315)):
        dimensions[kind] = {
            kind + " bin": ((x+1, 3, z+3), (x+91, 149, z+59)),
            kind + " face": ((x, -2, z), (x+92, 3, z+62)),
            kind + " pull": ((x+38, -14, z+11), (x+54, -2, z+27)),
            kind + " label": ((x+22, -3, z+39), (x+70, -2, z+52)),
        }
    actual = {b["name"]: b for b in measures["bodies"]}
    require(len(actual) == 505, "Duplicate body names")
    for occurrence, origin in GRID.items():
        kind, number = occurrence.split(":")
        x, y, z = origin
        if kind == "Index":
            y = -travel[int(number)-1]
        for base, corners in dimensions[kind].items():
            key = base if number == "1" else f"{base} ({occurrence})"
            body = actual.pop(key)
            require(body["closed"], f"Open solid {key}")
            expected = [(a+x, b+y, c+z) for a, b, c in corners]
            check_box(body["bbox"], expected, key)
    require(not actual, "Unexpected solids")
    # The entire sliding path fits in the union of these translated bounds.
    # For each moving body, extend Y to cover all legal joint positions.
    boxes = []
    for body in measures["bodies"]:
        label = body["name"]
        group = 0
        low, high = list(body["bbox"]["min"]), list(body["bbox"]["max"])
        if label.startswith("Index "):
            group = 2 if label.endswith("(Index:2)") else 1
            low[1] += travel[group-1] - 96
            high[1] += travel[group-1]
        boxes.append((group, label, low, high))
    for group, name, low, high in boxes:
        if not group:
            continue
        for other, label, lo, hi in boxes:
            if group == other:
                continue
            separation = max(max(lo[i]-high[i], low[i]-hi[i]) for i in range(3))
            require(separation >= 1-1e-5, f"Check swept clearance between {name} and {label}")


def check_joints(joints, measurements, travel):
    require(not any(joints[key] for key in ("conflicts", "errors", "floating", "links")),
            "Unexpected joint error, ungrounded chain or coupling")
    require(joints["summary"]["by_type"] == {"rigid": 199, "slider": 2},
            "Expected 199 rigid joints and two sliders")
    by_name = {j["name"]: j for j in joints["joints"]}
    require(set(by_name) == set(NAMES), "The two drawer joints changed")
    free = {d["occurrence"]: d["dof"] for d in joints["dof"]}
    require(free == {part["occurrence"]: 1 for part in measurements},
            "Exactly two drawers should move, with one free axis each")
    for i, (name, part) in enumerate(zip(NAMES, measurements)):
        j = by_name[name]
        require(j["type"] == "slider" and j["a"] in joints["fixed"]
                and j["b"] == part["occurrence"] and not j["suppressed"],
                f"{name} is attached to the wrong part")
        require(part["name"] == PARTS[i], f"{name} drawer name changed")
        vector(j["offset_axis_world"], (0, -1, 0), name + " axis")
        value, = j["values"]
        vector(value["limits"], (0, 96), name + " travel limits")
        require(value["unit"] == "mm", "Expected millimetres")
        close(value["value"], travel[i], name + " travel")
        check_box(part["total"]["bbox"], expected_box(PARTS[i], travel), name)


def check_study(study):
    require(study["steps"] == 24 and len(study["samples"]) == 25, "Expected 25 poses")
    for k, frame in enumerate(study["samples"]):
        close(frame["step"], k, "Study step")
        require(not frame["stopped_by_contact"] and not frame["stopped_by_loop"],
                "Study stopped early")
        # A triangular ramp with a six-step hold, shifted by six steps on the right.
        left = max(0, min(k, 6, 18-k)) * 16
        right = max(0, min(k-6, 6, 24-k)) * 16
        expected = dict(GRID, **{"Index:1": (0, -left, 0), "Index:2": (100, -right, 0)})
        require(len(frame["positions"]) == 202, "Study lost an occurrence")
        for p in frame["positions"]:
            name, pose = p["occurrence"], p["pose"]
            vector(pose["origin"], expected.pop(name), f"{name} at step {k}")
            for axis, direction in zip("xyz", ORIENTATION):
                vector(pose[axis], direction, f"{name} orientation at step {k}")
        require(not expected, "Incomplete motion study")


def check_clearance(checks):
    for check, pair_count in zip(checks, (12, 1)):
        require(check["clear"] and not check["collisions"] and not check["truncated"]
                and check["stopped_at"] is None and check["samples"] == 25
                and check["pairs"] == pair_count, f"Incomplete collision check {check}")


def query_joints():
    return [command("joint.list", summary=True, moving_only=True, dof_free_only=True),
            *(command("occurrence.properties", occurrence=name) for name in PARTS)]


def read_features(path):
    with ZipFile(path) as archive:
        entry = archive.getinfo("document.json")
        require(entry.file_size < 8 * 1024 * 1024, "Unexpected Atlas document size")
        return json.loads(archive.read(entry))["features"]


def check_history(folder, filename, timeline, travel):
    # Save in the editor adds a position capture. An MCP save can store the
    # same pose without a capture. Keep every modeling step in either case.
    original = read_features(folder / "Atlas.sc")
    features = read_features(folder / filename)
    require(len(original) == 30 and features[:30] == original, "Original modeling steps changed")
    require(len(timeline) == len(features), "Unexpected number of history entries")
    for step, item in zip(features[30:], timeline[30:]):
        require(step["type"] == "capture_position" and item["type"] == "CapturePositionFeature",
                "Unexpected modeling step after the cabinet")
        poses = {pose["joint"]: pose["values"] for pose in step["joints"]}
        require(len(step["joints"]) == 2 and set(poses) == {437, 438}, "Unexpected captured joints")
        for joint in (437, 438):
            require(len(poses[joint]) == 1 and 0 <= poses[joint][0] <= 96, "Capture outside the stops")
    if len(features) > 30:
        vector((poses[437][0], poses[438][0]), travel, "Last captured drawer position")


def inspect_file(exe, folder, filename, travel):
    near = ["Case:1", "Shelf:5", "Shelf:6", "Divider:40", "Divider:41", "Divider:42"]
    queries = [
        command("document.inspect", measure=False),
        command("assembly.bom"),
        command("inspect.measure", summary=True),
        *query_joints(),
        command("motion.export", study="Lookup", samples=25),
        command("motion.interference", study="Lookup", occurrences=list(PARTS),
                against=near, budget_s=80),
        command("motion.interference", study="Lookup", occurrences=[PARTS[0]],
                against=[PARTS[1]], budget_s=80),
    ]
    for index, joint in enumerate(NAMES):
        queries.append(command("inspect.sweep_clearance", joint=joint, occurrence=PARTS[index],
                               against=near + [PARTS[1-index]], clearance=2.5,
                               **{"from": 0, "to": 96, "step": 8}))
    rows = check_readback(exe, folder, filename, queries)
    info, bill, measures, joints, left, right, study, *clearance = rows
    require(len(info["bodies"]) == 505, "Model structure changed")
    check_history(folder, filename, info["timeline"], travel)
    for item in info["timeline"]:
        require(not any(item[key] for key in ("error", "warning", "rolled_back", "suppressed")),
                f"Review feature {item['name']}")
    counts = {r["definition"]: r["count"] for r in bill["rows"]}
    require(counts == BOM and len(bill["rows"]) == 5, "Bill of materials changed")
    check_geometry(measures, travel)
    check_joints(joints, [left, right], travel)
    check_study(study)
    check_clearance(clearance[:2])
    for index, sweep in enumerate(clearance[2:]):
        gaps = {pair["b"]: pair["min_clearance"] for pair in sweep["pairs"]}
        require(sweep["steps"] == 13 and len(gaps) == 4 and
                all(pair["unchecked_steps"] == 0 for pair in sweep["pairs"]),
                "Missing clearance measurements")
        for n in (5, 6):
            close(gaps[f"Shelf board (Shelf:{n})"], 1, "Shelf gap")
        for n in (40+index, 41+index):
            close(gaps[f"Partition (Divider:{n})"], 2, "Divider gap")
    print(f"PASS  {filename}   Maps {travel[0]:g} mm   Prints {travel[1]:g} mm   "
          "202 placements   505 closed solids   25 poses   13 collision pairs")


def exercise(exe, folder, reference, target):
    commands, expected = [], []
    current = [0, 0]
    # Force the two ends of each slider while the other drawer is at a different stop.
    for index, amount in [(0, 125), (1, 123), (0, -12), (1, -18), (0, 72)]:
        commands.extend([command("joint.drive", joint=NAMES[index], value=amount, quiet=True),
                         *query_joints(), command("inspect.measure", summary=True)])
        current[index] = max(0, min(96, amount))
        expected.append(tuple(current))
    rows = check_readback(exe, folder, reference, commands, save=target)
    for i, travel in enumerate(expected):
        drive, joints, left, right, measures = rows[i*5:i*5+5]
        require(drive["moved"] and not drive["conflicts"] and not drive["errors"],
                "Slider did not move")
        check_joints(joints, [left, right], travel)
        check_geometry(measures, travel)
    print("PASS  Both stops on each slider and 200 stationary placements after each move")
    inspect_file(exe, folder, target, expected[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solid", default="solidcraft-cli", help="Path to solidcraft-cli 0.78")
    parser.add_argument("--source", type=Path, default=HOME / "Atlas.sc")
    parser.add_argument("--result", type=Path, help="Check this saved file instead of the supplied reference")
    parser.add_argument("--maps", type=float, default=72, help="Expected Maps travel in your result")
    parser.add_argument("--prints", type=float, default=0, help="Expected Prints travel in your result")
    args = parser.parse_args()
    exe = shutil.which(args.solid)
    require(exe, "Supply the path to solidcraft-cli 0.78 with --solid")
    exe = str(Path(exe).absolute())
    require(all(0 <= v <= 96 for v in (args.maps, args.prints)), "Use travel from 0 to 96 mm")
    source = args.source
    result = args.result or HOME / "Maps-72.sc"
    inputs = {p: p.read_bytes() for p in (source, result)}
    require(hashlib.sha256(inputs[source]).hexdigest() == SOURCE_HASH, "The starter file has changed")
    with tempfile.TemporaryDirectory(prefix="atlas-check-") as temp:
        folder = Path(temp)
        (folder / "Atlas.sc").write_bytes(inputs[source])
        (folder / "Result.sc").write_bytes(inputs[result])
        inspect_file(exe, folder, "Atlas.sc", (0, 0))
        exercise(exe, folder, "Atlas.sc", "Reopened.sc")
        inspect_file(exe, folder, "Result.sc", (args.maps, args.prints))
    require(all(p.read_bytes() == b for p, b in inputs.items()), "One of the input files changed")
    print("PASS  Source checksum and both input files unchanged")


if __name__ == "__main__":
    try:
        main()
    except (BadZipFile, KeyError, OSError, ValueError, TypeError, subprocess.TimeoutExpired) as error:
        raise SystemExit(f"Check failed. {error}") from error
