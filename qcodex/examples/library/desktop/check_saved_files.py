"""Exercise the portable file checker in Chromium without a server or model."""

import argparse
import copy
import io
import json
import math
from pathlib import Path
import struct
from zipfile import ZIP_DEFLATED, ZipFile

from playwright.sync_api import sync_playwright

PACK = Path(__file__).resolve().with_name("practice")


def graphic(data, change):
    """An auto-tween can put a fill and a separate outline inside a graphic."""
    doc = json.loads(data)["document"]
    key = doc["scenes"][0]["timeline"]["layers"][0]["keyframes"][0]
    instance, = key["elements"]
    fill = copy.deepcopy(instance)
    shape = fill["kind"]["Shape"]
    outline = copy.deepcopy(fill)
    shape["stroke"] = None
    outline["kind"]["Shape"]["fill"] = None
    fill["id"], outline["id"] = 110, 111
    frame = {"start": 0, "duration": 1, "elements": [fill, outline]}
    layer = {"visible": True, "keyframes": [frame]}
    symbol = {"kind": "Graphic", "id": 101, "timeline": {"layers": [layer]}}
    instance["kind"] = {"Symbol": {"symbol": 101, "first_frame": 0}}
    doc["library"] = [symbol]
    if change == "missing":
        symbol["id"] = 102
    elif change == "hidden":
        layer["visible"] = False
    elif change == "fill":
        shape["fill"]["Solid"]["g"] = 0.0
    elif change == "target":
        key["motion"]["target"] = fill["id"]
    elif change == "still":
        first, last = key["motion"]["tracks"][0]["keys"]
        last["value"] = first["value"]
    return json.dumps({**json.loads(data), "document": doc}).encode()


def stamps(data, change):
    """Keep the stored paint layer. Change only the independent replay."""
    def alter(raw):
        start = 12 + int.from_bytes(raw[4:12], "little")
        if change == "truncated":
            return raw[:-1]
        packed = bytearray(raw)
        if change == "nonfinite":
            struct.pack_into("<f", packed, start, math.nan)
        elif change == "zero":
            struct.pack_into("<f", packed, start + 12, 0)
        elif change == "back":
            for i in range(start, len(packed), 22):
                x, y, z = struct.unpack_from("<3f", packed, i)
                struct.pack_into("<3f", packed, i, -x, -y, -z)
        elif change == "above":
            # Raise the whole stroke by half a radian and keep it on the sphere.
            for i in range(start, len(packed), 22):
                x, y, z = struct.unpack_from("<3f", packed, i)
                c, s = math.cos(0.5), math.sin(0.5)
                struct.pack_into("<3f", packed, i, x, y * c + z * s, z * c - y * s)
        elif change == "spot":
            for i in range(start + 22, len(packed), 22):
                packed[i:i + 12] = packed[start:start + 12]
        else:
            raise ValueError(change)
        return packed

    result = io.BytesIO()
    with ZipFile(io.BytesIO(data)) as src, ZipFile(result, "w", ZIP_DEFLATED) as dst:
        for name in src.namelist():
            raw = src.read(name)
            dst.writestr(name, alter(raw) if name == "paint_strokes.json" else raw)
    return result.getvalue()


def check(browser):
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: errors.append(r.url) if not r.url.startswith(PACK.as_uri() + "/") else None)
    page.goto((PACK / "index.html").as_uri())
    page.set_default_timeout(5000)
    items = page.evaluate("craftExercises")
    assert len(items) == 17

    def expect(item, mode, files, result, label):
        name = item["id"]
        page.goto((PACK / "index.html").as_uri() + "#" + name + "/" + mode)
        page.wait_for_function("""([app, mode]) =>
            document.getElementById('picker').value === app &&
            document.getElementById(mode).getAttribute('aria-pressed') === 'true'""", arg=[name, mode])
        # Do not reuse feedback from a previous comparison.
        page.locator("#feedback").evaluate("el => el.textContent = ''")
        page.locator("#files").set_input_files(files)
        page.wait_for_function("""() => !document.getElementById('choose').disabled &&
            document.getElementById('feedback').textContent.length > 0""")
        feedback = page.locator("#feedback")
        assert feedback.get_attribute("data-state") == result, (name, mode, label, feedback.inner_text())

    for item in items:
        for mode, other in (("first", "change"), ("change", "first")):
            files = [PACK / f["path"] for f in item[mode]["files"]]
            assert all(p.resolve().is_relative_to(PACK / "files") for p in files)
            expect(item, mode, files, "match", "reference")
            expect(item, other, files, "review", "other exercise")
        if item["id"] not in ("anicraft", "texturecraft"):
            continue
        source, = files
        data = source.read_bytes()
        if item["id"] == "anicraft":
            cases = [(label, graphic(data, label)) for label in (
                "graphic", "missing", "hidden", "fill", "target", "still"
            )]
        else:
            cases = [(label, stamps(data, label)) for label in (
                "truncated", "nonfinite", "zero", "back", "above", "spot"
            )]
        for label, blob in cases:
            payload = {"name": source.name, "mimeType": "application/octet-stream", "buffer": blob}
            expect(item, "change", [payload], "match" if label == "graphic" else "review", label)
    assert not errors, errors[:2]
    page.close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="Path to Chromium if not installed by Playwright")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=parser.parse_args().browser)
        try:
            check(browser)
        finally:
            browser.close()
    print("Verified 34 reference sets, 34 swapped exercises and 12 animation and paint checks.")
