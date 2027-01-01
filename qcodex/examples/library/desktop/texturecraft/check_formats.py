"""Check native TextureCraft and MaterialCraft file handling using the Sea Glass fixtures.

Pass paths to trusted texturecraft-cli and materialcraft-cli executables, in that order.
Uses JSON lines over local pipes. No QCodex client, model or desktop profile is needed.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

SOURCE = Path(__file__).resolve().with_name("Sea-Glass")
PROJECTS = ("Polished.tcraft", "Frosted.tcraft", "Amber.tcraft")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(texture, material, root):
    env = dict(os.environ)
    for key in ("HOME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR", "XDG_CACHE_HOME",
                "MATERIALCRAFT_DATA_DIR", "TEXTURECRAFT_DATA_DIR", "CRAFT_MCP_DIR"):
        folder = root / key
        folder.mkdir(mode=0o700)
        env[key] = str(folder)
    env["MATERIALCRAFT_CLI"] = str(material)
    project = root / "work"
    project.mkdir()
    calls = []

    def native(binary, *steps):
        args = [binary]
        if binary == texture:
            args.append("--no-prefs")
        args += ["serve", "--read-root", project, "--write-root", project]
        request = "".join(json.dumps(dict(id=i, method=method, params=params)) + "\n"
                          for i, (method, params, _) in enumerate(steps))
        result = subprocess.run(args, text=True, input=request, cwd=project, env=env,
                                stdout=subprocess.PIPE, timeout=90, check=True)
        replies = [json.loads(row) for row in result.stdout.splitlines()]
        assert len(replies) == len(steps)
        for index, (reply, (method, params, expected)) in enumerate(zip(replies, steps)):
            assert reply["id"] == index
            assert reply["ok"] is expected, (method, params, reply.get("error"))
            if not expected:
                assert reply.get("error")
            calls.append({"app": binary.name, "method": method, "path": params.get("path"), "accepted": expected})
        return [reply.get("result") for reply in replies]

    for file in [SOURCE / "SeaGlass.mcraft", *[SOURCE / "Reference" / name for name in (*PROJECTS, "Amber.mcmat")]]:
        shutil.copyfile(file, project / file.name)

    def attempt(method, path, expected=True):
        return method, {"path": path}, expected

    # Make the native smart material in the temporary folder from a checked project.
    native(texture, attempt("project.open", "Frosted.tcraft"), attempt("material.save", "Teal.tcmat"))
    fingerprints = {file.name: digest(file) for file in project.iterdir()}
    assert set(fingerprints) == {*PROJECTS, "SeaGlass.mcraft", "Amber.mcmat", "Teal.tcmat"}
    for index, name in enumerate(sorted(fingerprints)):
        linked = name.endswith((".mcraft", ".mcmat"))
        package, = native(material, attempt("package.open", name, linked))
        direct, = native(texture, attempt("project.open", name, name in PROJECTS))
        if name in PROJECTS:
            assert direct["mesh"]["source"] == "builtin:sphere"
            fills = [layer["fill"]["link"] for layer in direct["layers"] if layer.get("fill", {}).get("link")]
            assert len(fills) == 1 + int(name == "Amber.tcraft")
            continue
        if linked:
            assert package["graph"]["exposed"][0]["id"] == "wear"
        saved = f"Import-{index}.tcraft"
        _, loaded, state, _ = native(
            texture,
            ("command.run", {"id": "project.new", "params": {"mesh": "sphere", "resolution": 256}}, True),
            attempt("material.load", name),
            ("session.inspect", {}, True),
            attempt("project.save", saved),
        )
        assert state["selectedLayer"] == loaded["layer"]
        # Each native() call starts another process. No open project state survives between them.
        again, = native(texture, attempt("project.open", saved))
        assert again["layers"] == state["layers"]
        if linked:
            package_name = state["layers"][0]["fill"]["link"]["package"]
            with zipfile.ZipFile(project / saved) as archive:
                assert archive.read("resources/" + package_name) == (project / name).read_bytes()
    assert all(digest(project / name) == sha for name, sha in fingerprints.items())
    return {
        "binaries": {file.name: digest(file) for file in (texture, material)},
        "files": fingerprints, "calls": calls, "accepted": sum(row["accepted"] for row in calls),
        "expectedRejections": sum(not row["accepted"] for row in calls),
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("texturecraft", type=Path)
    parser.add_argument("materialcraft", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="Sea Glass ") as folder:
        print(json.dumps(check(args.texturecraft.resolve(strict=True), args.materialcraft.resolve(strict=True),
                               Path(folder).resolve()), indent=2))
