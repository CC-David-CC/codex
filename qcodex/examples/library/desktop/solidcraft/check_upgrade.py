"""Compare two SolidCraft 0.79 designs in a disposable, project-only Linux session."""

import argparse
import json
import math
import os
import re
import runpy
import shutil
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

PROFILE = Path(__file__).resolve().parent
server = runpy.run_path(str(PROFILE / "check.py"))["server"]
HERE = PROFILE / "upgrade-review"
INPUTS = {
    "Lid.sc": "d9d05b01065e817b9cfcf9db1f163e55a57436a4e9736a6cb285cb1f29f456e8",
    "Cut.sc": "a05c5071fa0370d2804d4a091f07251a4141dfe5c74676f7f4f95da9a86e4a4f",
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def near(actual, expected):
    return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-6)


def design(call, path):
    opened = call("open", path=str(path))
    assert not opened.get("errors")
    key = opened["document_id"]

    def invoke(tool, **args):
        return call(tool, document=key, **args)

    def command(action, **params):
        return invoke("execute", command=action, params=params)

    def inspect(size, faces, warnings):
        view = invoke("inspect_design", sketches=False, timeline="summary")
        assert view["document_id"] == key
        assert view["units"] == "mm"
        assert not any(t.get("error") for t in view["timeline"])
        actual = [t["name"] for t in view["timeline"] if t.get("warning")]
        assert actual == warnings, (actual, warnings)
        (body,) = view["bodies"]
        assert body["closed"] and body["visible"] and body["faces"] == faces
        box = body["bbox"]
        for i in range(3):
            span = box["max"][i] - box["min"][i]
            assert near(span, size[i]) and near(view["bbox_size_mm_xyz"][i], span)
        return body

    return opened, command, inspect, invoke


def check_lid(call, root, *, upgraded, repair):
    opened, run, inspect, invoke = design(call, root / "Lid.sc")
    assert not opened.get("warnings")
    initial = inspect([36.7, 110, 6], 18, ["LidTopRound"] if upgraded else [])
    assert near(initial["volume_mm3"], 23497.933719)
    if not upgraded:
        return
    if repair:
        feature = run("timeline.inspect", feature="LidTopRound")
        (pick,) = feature["definition"]["edges"]
        (old_name,) = feature["pick_names"]["edge_names"]
        edges = run("model.edges", body="Lid", at="LidPlate")["edges"]
        (edge,) = [e for e in edges if math.dist(e["mid"], pick) < 1e-6]
        assert edge["name"] and edge["name"] != old_name
        # This shortcut is only valid on the verified straight segment in Lid.sc.
        assert near(math.dist(edge["start"], edge["end"]), edge["length"])
        assert near(edge["start"][2], initial["bbox"]["max"][2])
        assert near(edge["end"][2], initial["bbox"]["max"][2])
        new = [(a + b) / 2 for a, b in zip(edge["mid"], edge["end"])]
        assert math.dist(pick, new) > 1
        run("timeline.edit", feature="LidTopRound", set={"edges": [new]})
        after = run("timeline.inspect", feature="LidTopRound")
        assert after["pick_names"]["edge_names"] == [edge["name"]]
        inspect([36.7, 110, 6], 18, [])

    run("parameters.change", name="parting_z", expression="wall + pcb_below + pcb_above + 9 mm")
    raised = inspect([36.7, 110, 6], 18, [])
    assert near(raised["volume_mm3"], initial["volume_mm3"])
    assert near(raised["bbox"]["max"][2], initial["bbox"]["max"][2] + 6)
    check_round(run, raised, top=repair)
    if repair:
        run("parameters.change", name="pcb_width", expression="32.7 mm")
        wide = inspect([40.7, 110, 6], 18, [])
        check_round(run, wide, top=True)
        invoke("save", path=str(root / "Top.sc"))


def check_round(run, body, *, top):
    # Four cylindrical corner faces belong to the last fillet in this fixture.
    bounds = body["bbox"]
    mid = (bounds["max"][2] + bounds["min"][2]) / 2
    faces = run("model.faces", body="Lid")["faces"]
    heights = [
        face["centroid"][2]
        for face in faces
        if face.get("name", "").startswith("F45:") and face.get("cylinder")
    ]
    expected = mid + (1 if top else -1) * 6 / math.pi
    assert len(heights) == 4 and all(abs(z - expected) < 0.005 for z in heights)
    assert (body["center_of_mass"][2] < mid) == top


def check_cut(call, root, *, upgraded):
    opened, run, inspect, invoke = design(call, root / "Cut.sc")
    warnings = ["Extrude1"] if upgraded else []
    original = inspect([14, 8, 12], 9, warnings)
    assert near(original["volume_mm3"], 1341.349281)
    if not upgraded:
        assert not opened.get("warnings")
        return
    assert any("9 faces saved" in t and "13 rebuilt" in t for t in opened["warnings"])
    changed = run("timeline.edit", feature="Box1", set={"length": "16 mm"})
    assert any("timeline.use_rebuilt" in w for w in changed["warnings"])
    assert run("timeline.inspect", feature="Box1")["definition"]["length"] == "16 mm"
    hidden = inspect([14, 8, 12], 9, warnings)
    assert near(hidden["volume_mm3"], original["volume_mm3"])
    run("timeline.use_rebuilt", bodies=["Body1"])
    visible = inspect([16, 8, 12], 13, warnings)
    assert near(visible["volume_mm3"], 1533.350915)
    invoke("undo")
    inspect([14, 8, 12], 9, warnings)
    invoke("redo")
    inspect([16, 8, 12], 13, warnings)
    invoke("save", path=str(root / "Rebuilt.sc"))


def run_examples(cli, root, upgraded):
    for name, expected in INPUTS.items():
        assert digest(HERE / name) == expected
        shutil.copyfile(HERE / name, root / name)
    with server(cli, root, "--project-only") as call:
        check_lid(call, root, upgraded=upgraded, repair=False)
        check_cut(call, root, upgraded=upgraded)
    if upgraded:
        with server(cli, root, "--project-only") as call:
            check_lid(call, root, upgraded=True, repair=True)
        with server(cli, root, "--project-only") as call:
            _, run, inspect, _ = design(call, root / "Top.sc")
            check_round(run, inspect([40.7, 110, 6], 18, []), top=True)
            run("parameters.change", name="pcb_width", expression="31.7 mm")
            check_round(run, inspect([39.7, 110, 6], 18, []), top=True)
            _, run, inspect, _ = design(call, root / "Rebuilt.sc")
            cut = inspect([16, 8, 12], 13, ["Extrude1"])
            run("timeline.edit", feature="Box1", set={"length": "15 mm"})
            changed = inspect([15, 8, 12], 13, ["Extrude1"])
            assert near(cut["volume_mm3"] - changed["volume_mm3"], 96)
    for name, expected in INPUTS.items():
        assert digest(HERE / name) == digest(root / name) == expected


def main():
    if not __debug__:
        raise SystemExit("Run Python with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path, help="Trusted solidcraft-cli, 0.79.0 or 0.80.0")
    cli = parser.parse_args().cli.expanduser().resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="solidcraft-upgrade-") as tmp:
        base = Path(tmp).resolve()
        root = base / "Check drawings"
        root.mkdir()
        for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
            folder = base / key.lower()
            folder.mkdir()
            os.environ[key] = str(folder)
        os.environ.update(SOLIDCRAFT_UPDATE_CHECK="0", SOLIDCRAFT_MCP_COMPACT="1")
        version = subprocess.check_output([cli, "--version"], text=True, timeout=30, cwd=root)
        match = re.search(r"\b0\.(?:79|80)\.0\b", version)
        if not match:
            raise SystemExit("This example has expected results for 0.79.0 and 0.80.0 only.")
        upgraded = match[0] == "0.80.0"
        run_examples(cli, root, upgraded)
        print(json.dumps({
            "version": match[0],
            "originals_unchanged": True,
            "cut_and_lid_checked": True,
            "rebuild_and_fillet_trials": upgraded,
        }))


if __name__ == "__main__":
    main()
