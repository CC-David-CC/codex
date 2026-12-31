"""Build the offline QCodex catalog without fetching data or calling a model."""

import argparse
import base64
import hashlib
import io
import json
import re
import unicodedata
import zipfile
from pathlib import Path

from workshops import collect

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
STARTERS = "81c01fad5b198cc1bb1ea6486e0fc12e4e269d1ada7c36b01e25c60cefe3b982"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(valid, detail):
    if not valid:
        raise ValueError(detail)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def pack(parts):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as archive:
        for name, data in sorted(parts.items()):
            check(
                not name.startswith("/")
                and ".." not in name.split("/")
                and "\\" not in name
                and ":" not in name,
                name,
            )
            info = zipfile.ZipInfo(name, (2026, 12, 30, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(
                info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=8
            )
    return result.getvalue()


def studio_files(examples):
    # Plain GLB, SC and JSON assets are the single source for both 3D views
    # and file:// downloads. No remote script or file server is needed.
    folder = ASSETS / "studio"
    files = {
        "studio/" + path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }
    models, downloads = {}, {}
    for row in examples:
        if "asset" not in row:
            continue
        key = row["asset"]
        check(re.fullmatch("[A-Za-z]+", key) and key not in models, key)

        def payload(name, key=key):
            data = files[f"studio/{key}/{name}"]
            return base64.b64encode(data).decode("ascii")

        models[key] = [payload(key + ".glb"), payload(f"Compare/{key} changed.glb")]
        downloads[key] = [
            payload(key + ".sc"),
            payload(f"Compare/{key} changed.sc"),
            payload("Build.json"),
        ]
    for file, name, obj in [
        ("meshes", "meshes", models),
        ("downloads", "payloads", downloads),
    ]:
        body = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        files[f"studio/{file}.js"] = f"window.{name}={body};\n".encode()
    return files


def project_bundle(projects):
    """Every project must be safe to extract beside the others on a shared desktop."""
    roots = {}
    for name, data in projects.items():
        folders = set()
        paths = set()
        with zipfile.ZipFile(io.BytesIO(data)) as project:
            for item in project.infolist():
                parts = item.filename.split("/")
                if (
                    len(parts) < 2
                    or item.is_dir()
                    or item.external_attr >> 28 not in (0, 8)
                    or any(
                        not p or p[-1] in " ." or "\\" in p or ":" in p for p in parts
                    )
                ):
                    raise ValueError(
                        f"Unexpected extraction path in {name} ({item.filename})"
                    )
                key = unicodedata.normalize("NFC", item.filename).casefold()
                if key in paths:
                    raise ValueError(
                        f"Duplicate extraction path in {name} ({item.filename})"
                    )
                paths.add(key)
                folders.add(parts[0])
        if len(folders) != 1:
            raise ValueError(f"{name} needs one top-level folder")
        folder = folders.pop()
        key = unicodedata.normalize("NFC", folder).casefold()
        if key in roots:
            raise ValueError(f"{name} and {roots[key]} both extract into {folder}")
        roots[key] = name
    return pack(projects)


def build(manager=False):
    data = json.loads((ASSETS / "snapshot.json").read_bytes())
    data["admin"] = manager
    examples = data["examples"]
    profiles = data["profiles"]
    output = studio_files(examples)
    output["KSU-examples.zip"] = (ASSETS / "KSU-examples.zip").read_bytes()
    check(sha(output["KSU-examples.zip"]) == STARTERS, "Unknown starter archive")
    index = {}
    with zipfile.ZipFile(io.BytesIO(output["KSU-examples.zip"])) as starters:
        for row, profile in zip(examples, profiles, strict=True):
            slug, app = row["profile"], row["name"]
            check(re.fullmatch(r"[a-z]+\.[a-z]+", slug) and slug not in index, slug)
            check(
                (slug, app, row["version"])
                == (profile["id"], profile["app"], profile["release"]),
                slug,
            )
            guide_file = "guides/" + slug + ".txt"
            guide = (ASSETS / guide_file).read_bytes()
            check(
                len(guide) == profile["bytes"] and sha(guide) == profile["sha256"],
                f"Guide changed. Refresh its checks before publishing {slug}",
            )
            for key in ("live", "retry"):
                if key in profile:
                    check(
                        profile[key]["sha256"] == sha(guide), f"Old evidence for {slug}"
                    )
            profile["guide"] = guide.decode("utf-8")
            output[guide_file] = guide
            if "asset" in row:
                root = row["asset"]
                parts = {
                    name.removeprefix("studio/"): value
                    for name, value in output.items()
                    if name.startswith(f"studio/{root}/")
                }
            else:
                root = app
                parts = {
                    name.removeprefix("KSU examples/"): starters.read(name)
                    for name in starters.namelist()
                    if name.startswith(f"KSU examples/{app}/")
                }
            check(
                parts and (not row["source"] or f"{root}/{row['source']}" in parts),
                slug,
            )
            parts[root + "/QCodex guide.txt"] = guide
            archive = pack(parts)
            path = "examples/" + slug + ".zip"
            check(row["file"] == path, path)
            row.update(bytes=len(archive), checksum=sha(archive))
            output[path] = archive
            index[slug] = {
                "application": app,
                "release": profile["release"],
                "sha256": sha(guide),
                "bytes": len(guide),
                "guide": guide_file,
                "package": path,
                "package_sha256": sha(archive),
            }

    check(
        set(index) == {p.stem for p in (ASSETS / "guides").glob("*.txt")},
        "Unlisted guides",
    )
    practice = collect(output)
    output["workshops.json"] = json_bytes(practice)
    output["public.json"] = json_bytes(index)
    output["All-projects.zip"] = project_bundle(
        {
            k.replace("examples/", "Projects/"): v
            for k, v in output.items()
            if k.startswith("examples/")
            or (k.startswith("workshops/") and k.endswith(".zip"))
        }
    )
    # Leave the dated guides unchanged. The desktop examples also show the
    # exact launcher text, including its app-specific additions.
    instructions = {
        k: v
        for k, v in output.items()
        if k in ("public.json", "workshops.json") or k.startswith("guides/")
    }
    instructions["desktop/cadcraft-solidcraft.txt"] = practice["paired"].encode()
    for item in profiles:
        note = practice["notes"].get(item["app"].lower())
        if note:
            instructions[f"desktop/{item['id']}.txt"] = (
                item["guide"] + "\n" + note
            ).encode()
    for item in practice["profiles"]:
        instructions[f"desktop/{item['id']}.txt"] = item["guide"].encode()
    for workshop in practice["workshops"]:
        for task in workshop["tasks"]:
            if task["full"]:
                instructions["desktop/cadcraft-solidcraft-full-request.txt"] = task[
                    "full"
                ].encode()
            if task["example"]:
                key = f"worked-examples/{workshop['id']}/{task['title']}.txt"
                instructions[key] = task["example"].encode()
    output["Guides.zip"] = pack(instructions)
    output["records.json"] = json_bytes(data)
    encoded = json.dumps(output["records.json"].decode(), ensure_ascii=False)
    output["catalog.js"] = (
        f"const RECORDS={encoded};\nconst DATA=JSON.parse(RECORDS);\n".encode()
    )
    output["catalog.js"] += (
        "const PRACTICE=" + json.dumps(practice, ensure_ascii=False) + ";\n"
    ).encode()
    for filename in ("index.html", "app.js", "art.js", "style.css", "workshops.js"):
        output[filename] = (ROOT / "src" / filename).read_bytes()
    output["SHA256SUMS"] = "".join(
        sha(blob) + "  " + name + "\n" for name, blob in sorted(output.items())
    ).encode()
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manager", action="store_true", help="Build the local preferences UI"
    )
    args = parser.parse_args()
    output = build(args.manager)
    mode = "manager" if args.manager else "public"
    folder = ROOT / "build" / mode
    stray = [
        p
        for p in folder.rglob("*")
        if p.is_symlink()
        or p.is_file()
        and p.relative_to(folder).as_posix() not in output
    ]
    check(not stray and not folder.is_symlink(), f"Unexpected content under {folder}")
    for name, blob in output.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(blob)
    archive = pack(
        {"Examples and Prefills/" + name: data for name, data in output.items()}
    )
    target = folder.parent / f"QCodex-{mode}.zip"
    target.write_bytes(archive)
    print(len(output), "files in", folder)
    print(sha(archive), target.name)


if __name__ == "__main__":
    main()
