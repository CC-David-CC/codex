"""Verify the offline desktop examples, including the copies embedded for local downloads."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import zipfile
import zlib

DESKTOP = Path(__file__).resolve().parent
APPS = {
    name + "craft"
    for name in (
        "ani cad deck design effect fig film grid light material pdf "
        "photo solid sound texture vector word"
    ).split()
}


def require(value, message):
    if not value:
        raise ValueError(message)


def read_constant(path, name):
    marker = f"const {name} = "
    content = path.read_text(encoding="utf-8").partition(marker)[2].strip()
    require(content.endswith(";"), path.name)
    return json.loads(content[:-1])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(folder, archive):
    manifest = folder / "SHA256SUMS"
    hashes = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        require(re.fullmatch(r"[0-9a-f]{64}", digest), "Malformed hash")
        require(re.fullmatch(r"[\w./-]+", name), "Invalid filename")
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, name)
        require(name not in hashes, f"Duplicate file {name}")
        hashes[name] = digest

    paths = list(folder.rglob("*"))
    require(not any(p.is_symlink() for p in paths), "Unexpected link in pack")
    stored = {p.relative_to(folder).as_posix() for p in paths if p.is_file()}
    require(stored == set(hashes) | {"SHA256SUMS"}, "File inventory changed")
    for name, digest in hashes.items():
        require(sha(folder / name) == digest, name)

    cards = read_constant(folder / "catalog.js", "craftExercises")
    require(len(cards) == 17 and {a["id"] for a in cards} == APPS, "App list changed")
    inputs, projects = set(), set()
    for app in cards:
        key = app["id"]
        require(re.fullmatch(r"[a-f0-9]{40}", app["commit"]), key)
        require(app["first"]["prompt"] != app["change"]["prompt"], key)
        first, change = (app[k]["files"] for k in ("first", "change"))
        require([f["name"] for f in first] == [f["name"] for f in change], key)
        require([f["sha256"] for f in first] != [f["sha256"] for f in change], key)
        for section, records in (("input", app["inputs"]), ("first", first), ("change", change)):
            for item in records:
                name = item["path"]
                require(name == f"files/{key}/{section}/{item['name']}", name)
                require(name in hashes and hashes[name] == item["sha256"], name)
                require((folder / name).stat().st_size == item["bytes"], name)
                (inputs if section == "input" else projects).add(name)
    require(len(inputs) == 4 and len(projects) == 40, "Exercise file count")
    require({n for n in hashes if n.startswith("files/")} == inputs | projects, "Orphan file")

    downloads = read_constant(folder / "downloads.js", "practiceCopies")
    previewable = {
        n for n in inputs | projects
        if n.endswith(".sc") or not zipfile.is_zipfile(folder / n)
    }
    require(set(downloads) == previewable, "Offline download inventory")
    for name, encoded in downloads.items():
        original = (folder / name).read_bytes()
        reader = zlib.decompressobj()
        unpacked = reader.decompress(base64.b64decode(encoded, validate=True), len(original) + 1)
        require(reader.eof and not reader.unused_data and unpacked == original, name)

    with zipfile.ZipFile(archive) as z:
        names = {f"Craft Practice/{name}" for name in stored}
        require(len(z.namelist()) == len(names) and set(z.namelist()) == names, "Zip inventory")
        for name in stored:
            item = z.getinfo(f"Craft Practice/{name}")
            require(item.file_size == (folder / name).stat().st_size, name)
            require(z.read(item) == (folder / name).read_bytes(), name)
    print("17 editors, 34 requests, 4 inputs and 40 reference files verified")
    print("SHA-256", sha(archive))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=DESKTOP / "practice")
    parser.add_argument("--archive", type=Path, default=DESKTOP / "Craft-Practice.zip")
    args = parser.parse_args()
    verify(args.folder, args.archive)
