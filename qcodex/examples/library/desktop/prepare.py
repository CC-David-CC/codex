"""Create a local UI from the published ZIP. No network or account access."""

import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZipFile

from guide_manager import MANIFEST

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "971b084f034037bdf2ad00c3f1a40e9211e6d6ba2b8c1d788c394b08c1f8dac1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare():
    # Derive from the same release on every platform, even when deflate
    # implementations produce different bytes for the same asset.
    archive = ROOT / "QCodex-Examples.zip"
    if sha(archive.read_bytes()) != RELEASE:
        raise ValueError("Unrecognized release archive")
    with ZipFile(archive) as z:
        assets = {
            name.removeprefix("Examples and Prefills/"): z.read(name)
            for name in z.namelist()
        }
    entries = json.loads(assets["records.json"])
    entries["admin"] = True
    text = json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    assets["records.json"] = text.encode()
    assets["catalog.js"] = (
        "const RECORDS="
        + json.dumps(text, ensure_ascii=False)
        + ";\nconst DATA=JSON.parse(RECORDS);\n"
        + "const PRACTICE="
        + json.dumps(json.loads(assets["workshops.json"]), ensure_ascii=False)
        + ";\n"
    ).encode()
    assets["SHA256SUMS"] = "".join(
        f"{sha(blob)}  {name}\n"
        for name, blob in sorted(assets.items())
        if name != "SHA256SUMS"
    ).encode()
    if sha(assets["SHA256SUMS"]) != MANIFEST:
        raise ValueError("The prepared UI does not match the desktop release")
    stage = ROOT / "build/desktop"
    if stage.exists() or stage.is_symlink():
        raise FileExistsError(f"Use a fresh build directory for {stage}")
    stage.mkdir(parents=True)
    for name, blob in assets.items():
        p = stage / "manager" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(blob)
    for name in ("guide_manager.py", "public_guides.py"):
        shutil.copy2(ROOT / "desktop" / name, stage / name)
    print(f"Prepared {len(assets)} local UI files and the Python launchers at {stage}")


if __name__ == "__main__":
    prepare()
