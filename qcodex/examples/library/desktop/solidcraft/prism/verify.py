"""Check Prism in a fresh SolidCraft 0.79+ process without saving over any design."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SWATCHES = [
    "Vermilion",
    "Apricot",
    "Citron",
    "Fern",
    "Lagoon",
    "Marine",
    "Iris",
    "Orchid",
]
WHEEL = {"Dial", "Track", "Button", "Grip", *SWATCHES}
FIXED = {"Case", "Hub", "Shoulder", "Bezel", "Index", "Pivot"}
CASES = {
    "start": (93.7, False, 0, "Vermilion"),
    "fit": (93.5, False, 0, "Vermilion"),
    "turn": (93.7, True, 45, "Apricot"),
    "forward": (93.7, False, 45, "Orchid"),
    "both": (93.5, True, 45, "Apricot"),
}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def near(value, expected, label, tolerance=1e-5):
    require(
        type(value) in (float, int)
        and math.isfinite(value)
        and abs(value - expected) <= tolerance,
        f"{label} expected {expected:.6g}, got {value!r}",
    )


def vector(row, expected, label):
    require(len(row) == len(expected), f"{label} dimension")
    for i, (value, wanted) in enumerate(zip(row, expected)):
        near(value, wanted, f"{label} [{i}]")


def by_name(rows, names, label):
    index = {row["name"]: row for row in rows}
    require(len(index) == len(rows) and set(index) == names, label)
    return index


def circle(loop, diameter):
    angles = []
    for segment in loop["segments"]:
        require(segment["type"] == "arc", "Expected analytic arcs")
        vector(segment["center"], [0, 0], "Concentric section")
        near(2 * segment["radius"], diameter, "Section diameter")
        angles.append(abs(segment["sweep"]))
    near(sum(angles), math.tau, "One complete circle")


def verify(rows, case):
    dial, reverse, angle, selected = CASES[case]
    (
        drivers,
        saved,
        assembly,
        wheel,
        measure,
        info,
        datums,
        study,
        cut,
        wall,
        motion,
        contact,
        recovery,
    ) = rows
    require(not info["unsaved"], "Reopening changed the drawing")
    params = by_name(
        [p for p in drivers["parameters"] if p["source"] == "user"],
        {"well", "dial", "wall"},
        "Three driving dimensions",
    )
    require(not drivers["cycles"], "Cyclic dimensions")
    for name, value in (("well", 94), ("dial", dial), ("wall", 3)):
        row = params[name]
        require(not row["error"] and row["unit"] == "mm", name)
        near(row["value"], value, name)

    bodies = by_name(measure["bodies"], WHEEL | FIXED, "18 unique bodies")
    require(all(b["closed"] for b in bodies.values()), "Open body")
    by_name(wheel["bodies"], WHEEL, "12 moving bodies")
    require(
        not assembly["errors"]
        and not assembly["conflicts"]
        and not assembly["floating"],
        "Assembly status",
    )
    (joint,) = assembly["joints"]
    require(
        joint["name"] == "Select"
        and joint["type"] == "revolute"
        and not joint["suppressed"],
        "Select joint",
    )
    require(joint.get("reverse", False) is reverse, "Select direction")
    require(
        joint["b"] == wheel["occurrence"] and joint["a"] in assembly["fixed"],
        "Stand and wheel",
    )
    freedoms = {item["occurrence"]: item["dof"] for item in assembly["dof"]}
    require(
        freedoms[joint["b"]] == 1 and sum(freedoms.values()) == 1,
        "One degree of freedom",
    )
    (value,) = joint["values"]
    require(value["unit"] == "deg", "Joint angles use degrees")
    near(value["value"], angle, "Positive drive")
    offset = -angle if reverse else angle
    rotation = wheel["placement"]["in_parent"]
    vector(rotation["position"], [0, 0, 0], "Wheel translation")
    theta = math.radians(offset)
    s, c = math.sin(theta), math.cos(theta)
    for actual, goal in zip(
        rotation["matrix"], [[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0]]
    ):
        vector(actual, goal, "Wheel orientation")
    for i, name in enumerate(SWATCHES):
        theta = math.radians(45 * i + offset)
        box = bodies[name]["bbox"]
        center = [(a + b) / 2 for a, b in zip(box["min"], box["max"])]
        vector(center, [32 * math.cos(theta), 32 * math.sin(theta), 13.4], name)
        if name == selected:
            vector(center[:2], [32, 0], "Selected swatch")
    vector(bodies["Index"]["bbox"]["min"], [42, -4.1, 14.6], "Pointer tip")
    vector(bodies["Index"]["bbox"]["max"], [48.6, 4.1, 15.55], "Pointer base")

    expected = {
        "Case": math.pi * (50**2 * 14 - 47**2 * 11),
        "Dial": math.pi * ((dial / 2) ** 2 - 4.25**2) * 4.5,
    }
    readings = by_name(
        saved["measurements"], {"Dial volume", "Case volume"}, "Saved volumes"
    )
    for name, identity, occurrence in (
        ("Dial", 57, joint["b"]),
        ("Case", 58, joint["a"]),
    ):
        v = readings[name + " volume"]
        require(
            v["id"] == identity
            and v["exact"]
            and v["value"] == "volume"
            and v["state"] == "ok",
            name + " measurement",
        )
        (item,) = v["items"]
        require(
            item["body"] == name
            and item["state"] == "ok"
            and item["occurrence"] == [occurrence],
            name + " reference",
        )
        near(v["mm3"], expected[name], name + " saved volume")
        near(bodies[name]["volume_mm3"], expected[name], name + " geometric volume")

    require(not cut["unmeasured"] and len(cut["bodies"]) == 2, "Section completeness")
    rings = {row["body"]: row["planes"] for row in cut["bodies"]}
    for name, inner, outer in (("Case", 94, 100), ("Dial", 8.5, dial)):
        (plane,) = rings[name]
        vector(plane["frame"]["origin"], [0, 0, 10], "Cut height")
        vector(plane["frame"]["normal"], [0, 0, 1], "Cut plane")
        (region,) = plane["regions"]
        (hole,) = region["holes"]
        circle(region["outer"], outer)
        circle(hole, inner)
        near(
            region["area"], math.pi * (outer**2 - inner**2) / 4, name + " section area"
        )
    require(wall["body"] == "Case" and wall["exact"], "Wall probe")
    near(wall["thickness_mm"], 3, "Wall thickness")
    (system,) = datums["systems"]
    (datum,) = system["datums"]
    require(
        datum["letters"] == "A"
        and datum["status"] == "resolved"
        and not datums["unresolved"],
        "Datum A",
    )
    require(
        len(system["frames"]) == len(set(system["frames"])) == 2, "Two distinct frames"
    )

    clearance = 94 - dial
    low = (94 - 0.08) - (dial + 0.12)
    high = (94 + 0.08) - (dial - 0.12)
    fits = low >= 0.25 and high <= 0.75
    (test,) = study["measures"]
    require(
        test["id"] == "clearance" and test["reading"] == "diametral", "Diametral study"
    )
    near(test["nominal"], clearance, "Nominal clearance")
    near(test["worst_case"]["lower"], low, "Lower limit")
    near(test["worst_case"]["upper"], high, "Upper limit")
    require(
        study["satisfied"] is fits
        and test["status"] == ("met" if fits else "violated"),
        "Tolerance result",
    )
    require(
        contact["checked"] == 18 and not contact["budget_exceeded"],
        "Interference scan incomplete",
    )
    for key in ("count", "skipped_pairs", "pairs_not_checked"):
        require(contact[key] == 0, "Interference scan " + key)
    require(motion["feasible"] and motion["within_continuous"], "Motor limits")
    require(motion["instants"] == 11, "Output count")
    near(motion["duration_s"], 0.5, "Motor duration")
    (axis,) = motion["axes"]
    require(
        axis["joint"] == joint["id"] and axis["feasible"] and axis["within_continuous"],
        "Motor on Select",
    )
    energy = 1e6 * motion["supply"]["rejected_j"]
    require(
        math.isfinite(energy) and energy > 0 and motion["supply"]["regeneration"],
        "Unabsorbed braking energy",
    )
    require(motion["warnings"], "Missing simulation cautions")
    require(recovery["feasible"] and recovery["within_continuous"], "Recovery trial")
    (recovered,) = recovery["axes"]
    recovered_notes = recovery.get("warnings", [])
    winding = axis["heat"]["energy_j"]
    for name, reading in (("with", recovered), ("without", axis)):
        near(reading["energy"]["returned_j"] * 1e6, energy, f"Energy {name} recovery")
        near(
            reading["energy"]["copper_loss_j"] * 1e6,
            winding * 1e6,
            f"Winding loss {name} recovery",
        )
        near(reading["heat"]["energy_j"] * 1e6, winding * 1e6, f"Heat {name} recovery")
        near(
            reading["rms_current_a"] ** 2 * 3 * 0.5 * 1e6,
            winding * 1e6,
            "Winding energy by I²Rt",
        )
    near(recovery["supply"]["rejected_j"] * 1e6, 0, "No rejected power with recovery")
    near(recovery["supply"]["returned_j"] * 1e6, energy, "Recovered energy")
    near(motion["supply"]["returned_j"] * 1e6, 0, "Rejection trial")
    near(motion["supply"]["drawn_j"] * 1e6, winding * 1e6 + energy, "Energy balance")
    require(
        len(motion["warnings"]) == len(recovered_notes) + 1,
        "Only the regeneration warning changes",
    )
    require(
        all(w in motion["warnings"] for w in recovered_notes),
        "Unrelated warning changed",
    )
    require(bool(recovered_notes) == bool(angle), "Check simulation start position")
    return {
        "case": case,
        "bodies": len(bodies),
        "pointer": selected,
        "diameter_mm": dial,
        "clearance_mm": [round(low, 2), round(high, 2)],
        "meets_limits": fits,
        "volumes_mm3": {k: round(v, 2) for k, v in expected.items()},
        "measurement_ids": [57, 58],
        "braking_energy_not_absorbed_uJ": round(energy, 3),
        "winding_heat_uJ": round(winding * 1e6, 3),
        "energy_drawn_uJ": round(motion["supply"]["drawn_j"] * 1e6, 3),
        "accepted_with_recovery_uJ": round(recovery["supply"]["returned_j"] * 1e6, 3),
        "simulation_notes": motion["warnings"],
        "recovery_notes": recovered_notes,
    }


def run(cli, folder, *args):
    return subprocess.run(
        [str(cli), "run", *map(str, args), "--param-check", "strict", "--quiet"],
        cwd=folder,
        check=True,
        env=dict(os.environ, SOLIDCRAFT_UPDATE_CHECK="0"),
        timeout=300,
        capture_output=True,
    )


def check_file(cli, folder, path, case):
    original = path.read_bytes()
    target = folder / "Read.sc"
    target.write_bytes(original)
    out = folder / "Report.json"
    out.unlink(missing_ok=True)
    run(
        cli,
        folder,
        HERE / "Checks.json",
        "--in",
        target,
        "--results",
        "--json-out",
        out,
    )
    report = verify(json.loads(out.read_bytes()), case)
    require(
        target.read_bytes() == original == path.read_bytes(), "Source bytes changed"
    )
    report.update(file=path.name, sha256=hashlib.sha256(original).hexdigest())
    return report


def make(cli, folder, source, ops, name):
    recipe = folder / "Edit.json"
    recipe.write_text(
        json.dumps({"commands": [{"command": c, "params": p} for c, p in ops]}),
        encoding="utf-8",
    )
    output = folder / name
    run(cli, folder, recipe, "--in", source, "--save", output)
    return output


def run_suite(cli, folder):
    starter = HERE / "Prism.sc"
    entries = [
        check_file(cli, folder, starter, "start"),
        check_file(cli, folder, HERE / "Reference/Ready.sc", "fit"),
        check_file(cli, folder, HERE / "Reference/Apricot.sc", "turn"),
    ]
    # Rebuild the workshop from commands and check it independently of the saved examples.
    base = folder / "Rebuilt.sc"
    run(cli, folder, HERE / "Build.json", "--save", base)
    entries.append(check_file(cli, folder, base, "start"))
    dim = ("parameters.change", {"name": "dial", "expression": "93.5 mm"})
    turn = ("joint.drive", {"joint": "Select", "value": 45, "quiet": True})
    reverse = ("joint.edit", {"joint": "Select", "reverse": True, "quiet": True})
    for case, steps in (
        ("fit", [dim]),
        ("forward", [turn]),
        ("turn", [reverse, turn]),
        ("both", [dim, reverse, turn]),
    ):
        result = make(cli, folder, base, steps, case + ".sc")
        entries.append(check_file(cli, folder, result, case))
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "cli", type=Path, help="Path to solidcraft-cli or solidcraft-cli.exe"
    )
    parser.add_argument(
        "--design", type=Path, help="Check one saved drawing, leaving it unchanged"
    )
    parser.add_argument(
        "--case", choices=tuple(CASES), help="Expected state of --design"
    )
    args = parser.parse_args()
    if bool(args.design) != bool(args.case):
        parser.error("Use --design and --case together")
    cli = args.cli.resolve(strict=True)
    try:
        with tempfile.TemporaryDirectory(prefix="Prism test ") as temp:
            folder = Path(temp)
            if args.design:
                reports = [check_file(cli, folder, args.design, args.case)]
            else:
                reports = run_suite(cli, folder)
    except subprocess.CalledProcessError as err:
        parser.error(
            err.stderr.decode(errors="replace").strip()
            or f"SolidCraft exited with code {err.returncode}"
        )
    except (ValueError, KeyError, TypeError, IndexError) as err:
        parser.error(f"Prism verification stopped at {err}")
    print(json.dumps({"passed": len(reports), "checks": reports}, indent=2))


if __name__ == "__main__":
    main()
