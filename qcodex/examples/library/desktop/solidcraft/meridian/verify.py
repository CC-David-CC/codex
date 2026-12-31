"""Check a Meridian design by reopening it in SolidCraft 0.78 or later."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compare(actual, expected, label, tolerance=1e-5):
    require(
        isinstance(actual, (float, int))
        and math.isfinite(actual)
        and abs(actual - expected) <= tolerance,
        f"{label} expected {expected:.6f} but found {actual!r}",
    )


def point(actual, expected, label, tolerance=1e-5):
    require(len(actual) == len(expected), label)
    for i, (value, target) in enumerate(zip(actual, expected)):
        compare(value, target, f"{label} coordinate {i + 1}", tolerance)


def length(speed, start, end):
    # Midpoints at 0.05 degree intervals. Derivatives are in mm per degree.
    n = 20 * (end - start)
    return math.fsum(speed(start + (i + 0.5) / 20) for i in range(n)) / 20


def reference(rise):
    d = math.pi / 180
    lead = length(
        lambda t: math.hypot(-24 * t / 360**2, (18 - 12 * (t / 360) ** 2) * d),
        -360,
        0,
    )
    coil = length(
        lambda t: math.hypot(18 * d, rise * d / 8 * math.sin(t * d / 4)),
        0,
        720,
    )
    crown = length(
        lambda t: 18 * d * math.hypot(2 * t / 90, math.sin((90 - t**2 / 90) * d)),
        0,
        90,
    )
    pi = math.pi
    area = pi * 0.9**2
    # Each tuple is the volume in cubic mm, lower Z and upper Z.
    return {
        "Base": (pi * 26**2 * 4, 0, 4),
        "Seat": (pi * 1.6**2 * 1.1, 4, 5.1),
        "Post": (pi * 2**2 * rise / 2, 4, 4 + rise / 2),
        "Inlay": (pi * (23.5**2 - 23**2) * 0.3, 4, 4.3),
        "Sun": (4 * pi * 9**3 / 3, 4 + rise / 2, 22 + rise / 2),
        "Lead": (area * lead, 5.1, 6.9),
        "Rise": (area * coil, 5.1, rise + 6.9),
        "Crown": (area * crown, rise + 5.1, rise + 24.9),
    }


def verify(rows, rise):
    params, spiral, coil, dome, kept, summary = rows
    require(not params["cycles"], "Parameter cycle")
    (driver,) = [p for p in params["parameters"] if p["name"] == "rise"]
    require(driver["unit"] == "mm" and not driver["error"], "Invalid rise")
    compare(driver["value"], rise, "rise")
    for sketch in (spiral, coil, dome):
        require(sketch["status"] == "solved" and not sketch["failing"], sketch["name"])
    point(spiral["world_plane"]["origin"], [0, 0, 6], "Spiral plane")
    (spline,) = spiral["curves"]
    point(spline["points_at"][0], [6, 0], "Spiral start")
    point(spline["points_at"][-1], [18, 0], "Spiral end")
    (wire,) = coil["wires"]
    (cap,) = dome["wires"]
    point(wire["start"], [18, 0, 6], "Coil start")
    point(wire["end"], [18, 0, rise + 6], "Coil end")
    # The dome lives in its own sketch. The move feature lifts its pipe.
    point(cap["start"], [18, 0, 0], "Dome start")
    point(cap["end"], [0, 0, 18], "Dome end")
    expected = reference(rise)
    bodies = {body["name"]: body for body in summary["bodies"]}
    require(len(summary["bodies"]) == summary["body_count"] == 8, "Expected 8 bodies")
    require(bodies.keys() == expected.keys(), f"Unexpected bodies {sorted(bodies)}")
    for name, (volume, low, high) in expected.items():
        body = bodies[name]
        require(body["closed"] is True, f"{name} is open")
        compare(body["volume_mm3"], volume, name + " volume", 0.01)
        compare(body["bbox"]["min"][2], low, name + " bottom", 0.005)
        compare(body["bbox"]["max"][2], high, name + " top", 0.005)
    bounds = summary["total"]["bbox"]
    point(bounds["min"], [-26, -26, 0], "Lower corner", 0.005)
    point(bounds["max"], [26, 26, rise + 24.9], "Upper corner", 0.005)
    measures = {m["name"]: m for m in kept["measurements"]}
    for name, key, body, value in [
        ("Base diameter", "mm", "Base", 52),
        ("Post volume", "mm3", "Post", expected["Post"][0]),
    ]:
        item = measures[name]
        require(item["state"] == "ok" and item["exact"] is True, name)
        require(item["items"][0]["body"] == body, name + " target")
        compare(item[key], value, name)
    return "8 closed bodies, height %.3f mm, post %.3f mm³, base 52 mm" % (
        bounds["max"][2], measures["Post volume"]["mm3"]
    )


CHECKS = [
    ("parameters.list", {}),
    ("sketch.inspect", {"sketch": "Spiral"}),
    ("sketch.inspect", {"sketch": "Coil"}),
    ("sketch.inspect", {"sketch": "Dome"}),
    ("measurement.list", {}),
    ("inspect.measure", {"summary": True}),
]


def run(cli, folder, *args):
    subprocess.run(
        [str(cli), "run", *args, "--param-check", "strict", "--quiet"],
        cwd=folder,
        env=dict(os.environ, SOLIDCRAFT_UPDATE_CHECK="0"),
        check=True,
        timeout=240,
    )


def steps(cli, folder, name, commands, *extra):
    (folder / "Steps.json").write_text(
        json.dumps({"commands": [{"command": c, "params": p} for c, p in commands]}),
        encoding="utf-8",
    )
    receipt = folder / "Results.json"
    receipt.unlink(missing_ok=True)
    run(cli, folder, "Steps.json", "--in", name, "--results", "--json-out", receipt.name, *extra)
    return json.loads(receipt.read_bytes())


def check_file(cli, folder, path, rise, name="Check.sc"):
    target = folder / name
    data = path.read_bytes()
    target.write_bytes(data)
    report = verify(steps(cli, folder, name, CHECKS), rise)
    require(target.read_bytes() == data == path.read_bytes(), "Input changed")
    print(f"PASS {path.name} at {rise:g} mm. {report}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path, help="Path to the SolidCraft CLI")
    parser.add_argument("--design", type=Path, help="Check just this design")
    parser.add_argument("--rise", type=float, default=52, help="Expected rise in mm for --design")
    args = parser.parse_args()
    cli = args.cli.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="meridian-") as work:
        folder = Path(work)
        if args.design:
            require(36 <= args.rise <= 80, "Use a rise from 36 to 80 mm for this exercise")
            check_file(cli, folder, args.design, args.rise)
            return
        check_file(cli, folder, HERE / "Meridian.sc", 40)
        check_file(cli, folder, HERE / "Tall.sc", 52)
        run(cli, folder, str(HERE / "Build.json"), "--save", "Rebuilt.sc")
        check_file(cli, folder, folder / "Rebuilt.sc", 40)
        for rise in (52, 46, 40):
            output = f"Rise-{rise}.sc"
            steps(
                cli, folder, "Check.sc",
                [("parameters.change", {"name": "rise", "expression": f"{rise} mm"})],
                "--save", output,
            )
            check_file(cli, folder, folder / output, rise)


if __name__ == "__main__":
    main()
