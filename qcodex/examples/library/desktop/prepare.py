"""Create a local UI from the published ZIP. No network or account access."""

import argparse
import hashlib
import io
import json
import shutil
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from guide_manager import (
    CHECKED_PDF_MANIFEST,
    LINKED_SHA256,
    LINKED_STEPS,
    MANIFEST,
    PRACTICE_ARCHIVE,
    PRACTICE_SHA256,
)
from public_guides import CHECKED_PDF_WORKSHOPS

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "18831eae89498c485fa838e2cdec4cb5b44c9930ec616bb4a61333c41da38072"


def sha(data):
    return hashlib.sha256(data).hexdigest()


# Only ship this variant with a matched editor and CLI that validate PDF
# dimensions before insertion. Older engines accept a numeric scale only.
PDF_SCALE = """Copy the user's paper:model ratio verbatim into printedScale. For a 1:2 plot with a known 120 by 60 mm closed outline, include "printedScale":"1:2","expectedSizeMm":[120,60]. Replace both values with the requested ratio and actual requested width and height in millimetres. Always include expectedSizeMm when a closed outline size is supplied. Omit it when unknown. Never combine printedScale and scale. For paper size or no supplied scale omit printedScale and use "scale":1. For a numeric multiplier use scale only. Never infer scale from printed labels. If the size check fails, stop without saving. Never retry without the check. Look for verifiedSizeMm in the result and independently measure the geometry."""


def checked_pdf_assets(assets):
    """Change the two CAD instructions together, including offline downloads."""
    practice = json.loads(assets["workshops.json"])

    def replace_line(text, prefix, value):
        (prior,) = (s for s in text.splitlines() if s.startswith(prefix))
        return text.replace(prior, value)

    hint = replace_line(
        practice["notes"]["cadcraft"],
        "2. Import once",
        '2. Import once with execute command "pdfimport". In params put the exact filename in path, the requested one-based page in page (default 1), and text, fills and lineweights set to true. '
        + PDF_SCALE
        + " Report warnings and substituted fonts. For an image-only scan, stop without saving. Explain tracing and text recognition.",
    )
    practice["notes"]["cadcraft"] = hint
    practice["paired"] = replace_line(
        practice["paired"], "- scale is the number", "- " + PDF_SCALE
    )
    practice["paired"] = replace_line(
        practice["paired"],
        "4. Save the new DXF",
        '4. Call CADCraft save once, then open the saved DXF. Call inspect_drawing({}) for units and counts. Keep this small. Omit the entities option. Check the changed label with find_text using contains, then check the outline with query_entities({"type":"Polyline","brief":true}). If the size, content or units are wrong, stop. Leave the DXF unchanged. For a SolidCraft request, continue directly with import_dxf. You are finished only after reopening and checking the requested SolidCraft file. Use native tool calls throughout. Never print tool calls in the answer.',
    )
    assets["workshops.json"] = (
        json.dumps(practice, ensure_ascii=False, indent=2) + "\n"
    ).encode()
    with ZipFile(io.BytesIO(assets["Guides.zip"])) as original:
        entries = {n: original.read(n) for n in original.namelist()}
    entries["workshops.json"] = assets["workshops.json"]
    entries["desktop/cadcraft.starter.txt"] = (
        entries["guides/cadcraft.starter.txt"] + b"\n" + hint.encode()
    )
    entries["desktop/cadcraft-solidcraft.txt"] = practice["paired"].encode()
    # Storing this small file makes the pinned digest portable across zlib versions.
    result = io.BytesIO()
    with ZipFile(result, "w") as output:
        for name, content in sorted(entries.items()):
            entry = ZipInfo(name, (2026, 12, 31, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            output.writestr(entry, content)
    assets["Guides.zip"] = result.getvalue()


def ui_assets(*, checked_pdf=False):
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
    if checked_pdf:
        checked_pdf_assets(assets)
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
    return assets


def prepare(*, checked_pdf=False):
    assets = ui_assets(checked_pdf=checked_pdf)
    if checked_pdf and sha(assets["workshops.json"]) != CHECKED_PDF_WORKSHOPS:
        raise ValueError("The PDF import guide does not match this release")
    expected = CHECKED_PDF_MANIFEST if checked_pdf else MANIFEST
    if sha(assets["SHA256SUMS"]) != expected:
        raise ValueError("The prepared UI does not match the desktop release")
    # A standalone guide manager can still be prepared from the public release alone.
    pack = PRACTICE_ARCHIVE.read_bytes() if PRACTICE_ARCHIVE.is_file() else None
    if pack is not None and sha(pack) != PRACTICE_SHA256:
        raise ValueError("The practice pack does not match the desktop release")
    steps = LINKED_STEPS.read_bytes() if pack is not None and LINKED_STEPS.is_file() else None
    if steps is not None and sha(steps) != LINKED_SHA256:
        raise ValueError("The tool steps do not match this desktop release")
    stage = ROOT / "build/desktop"
    if stage.exists() or stage.is_symlink():
        raise FileExistsError(f"Use a fresh build directory for {stage}")
    stage.mkdir(parents=True)
    for name, blob in assets.items():
        p = stage / "manager" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(blob)
    if pack is not None:
        (stage / PRACTICE_ARCHIVE.name).write_bytes(pack)
    if steps is not None:
        (stage / LINKED_STEPS.name).write_bytes(steps)
    for name in ("guide_manager.py", "public_guides.py"):
        shutil.copy2(ROOT / "desktop" / name, stage / name)
    print(f"Prepared {len(assets)} local UI files and the Python launchers at {stage}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--checked-pdf",
        action="store_true",
        help="For CADCraft releases supporting printedScale and expectedSizeMm",
    )
    prepare(checked_pdf=parser.parse_args().checked_pdf)
