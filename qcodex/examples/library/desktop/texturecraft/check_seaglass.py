"""Check the read-only Sea Glass workshop in Chromium with Playwright installed."""

import io
import json
import os
from pathlib import Path
import struct
import tempfile
import zipfile
import zlib

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE / "Sea-Glass"
REF = ROOT / "Reference"


def maps(project):
    with zipfile.ZipFile(project) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def project(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, body in files.items():
            archive.writestr(name, body)
    return buf.getvalue()


def altered_map():
    """Regenerate a valid 16-bit map with only its very last sample off by one."""
    def chunk(name, body):
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))

    head = struct.pack(">IIBBBBB", 256, 256, 16, 0, 0, 0, 0)
    pixels = (b"\x00" + b"\xcc\xcc" * 256) * 256
    body = zlib.compress(pixels[:-1] + b"\xcb")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", body) + chunk(b"IEND", b"")


def variants():
    files = maps(REF / "Frosted.tcraft")
    doc = json.loads(files["project.json"])
    stack = doc["texture_sets"][0]["stack"]
    layer = doc["layers"][str(stack[-1])]
    material = layer["kind"]["Fill"]["link"]
    def swap(name, value):
        return project(dict(files, **{name: value}))

    def resource(key):
        return "resources/" + material["outputs"][key]

    yield "last-pixel", swap(resource("roughness"), altered_map()), "roughness map"
    yield "source", swap("resources/" + material["package"], b"changed"), "source changed"
    amber = maps(REF / "Amber.tcraft")
    other = next(v for n, v in amber.items() if "baseColor" in n and v != files[resource("baseColor")])
    yield "other-color", swap(resource("baseColor"), other), "color map"
    yield "incomplete", project({n: v for n, v in files.items() if n != resource("roughness")}), "missing"
    layer["visible"] = False
    yield "hidden", swap("project.json", json.dumps(doc)), "visible"
    layer["visible"] = True
    material["params"][0]["value"]["v"][0] = .36
    yield "wrong-setting", swap("project.json", json.dumps(doc)), "Use 0.22"
    yield "truncated", (REF / "Frosted.tcraft").read_bytes()[:-20], "archive"


def check(page, width, temp):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda line: errors.append(line.text) if line.type == "error" else None)
    page.set_viewport_size({"width": width, "height": 880})
    page.goto((ROOT / "index.html").as_uri())
    expect(page.get_by_role("heading", name="Sea Glass")).to_be_visible()
    assert page.evaluate("Array.from(document.images).every(i => i.complete && i.naturalWidth === 1440)")
    if os.getenv("SEAGLASS_SHOTS"):
        page.screenshot(path=str(Path(os.environ["SEAGLASS_SHOTS"]) / f"width-{width}.png"), full_page=True)
    slider = page.get_by_role("slider")
    slider.focus()
    slider.press("End")
    expect(slider).to_have_attribute("aria-valuetext", "100% polished, 0% frosted")
    slider.press("Home")
    expect(slider).to_have_attribute("aria-valuetext", "0% polished, 100% frosted")
    slider.press("ArrowRight")
    expect(slider).to_have_value("1")
    page.locator(".help > summary").click()
    expect(page.locator(".help p")).to_be_visible()
    page.locator(".help > summary").click()
    page.locator(".next > summary").click()
    expect(page.locator("#amber")).to_be_visible()
    terms = [line[2:] for line in (ROOT / "README.md").read_text().splitlines() if line.startswith("> ")]
    assert [page.locator("#" + key).inner_text() for key in ["prompt", "amber"]] == terms
    instructions = (ROOT / "Try this.txt").read_text()
    assert terms[0] in instructions
    original = (ROOT / "README.md").read_text().split(chr(96) * 3 + "text\n")[1].splitlines()[0]
    assert original in instructions and original == page.locator("#original").text_content()
    page.locator(".help > summary").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#original")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.evaluate("""() => Object.defineProperty(navigator, "clipboard", {
        configurable: true, value: {writeText: async text => { window.lastCopy = text; }}
    })""")
    for key in ("cmd", "prompt", "original", "both", "amber"):
        page.locator("[data-copy=" + key + "]").click()
        assert page.evaluate("window.lastCopy") == page.locator("#" + key).inner_text()
    page.evaluate("() => delete navigator.clipboard.writeText")
    page.locator("[data-copy=prompt]").click()
    assert page.evaluate("window.getSelection().toString()") == terms[0]
    page.locator("[data-copy=original]").click()
    assert page.evaluate("window.getSelection().toString()") == original
    page.locator(".help > summary").click()
    chooser = page.locator("#files")
    report = page.locator("#report")
    with page.expect_file_chooser() as chosen:
        page.locator("#browse").click()
    chosen.value.set_files([REF / f"{name}.tcraft" for name in ("Frosted", "Polished", "Amber")])
    expect(report).to_contain_text("Both finishes verified")
    expect(report.locator(".done")).to_have_count(4)
    if os.getenv("SEAGLASS_SHOTS"):
        page.screenshot(path=str(Path(os.environ["SEAGLASS_SHOTS"]) / f"result-{width}.png"), full_page=True)
    assert "Amber.tcraft · Amber" in report.inner_text()
    assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    if width == 1280:
        chooser.set_input_files([REF / "Polished.tcraft"] * 2)
        expect(report).to_contain_text("Same finish")
        chooser.set_input_files([REF / "Polished.tcraft"] * 4)
        expect(report).to_contain_text("up to three")
        chooser.set_input_files(ROOT / "SeaGlass.mcraft")
        expect(report).to_contain_text("Choose a .tcraft")
        for name, body, expected in variants():
            file = temp / (name + ".tcraft")
            file.write_bytes(body)
            chooser.set_input_files(file)
            expect(report.locator(".error")).to_contain_text(expected)
            expect(report.locator(".done")).to_have_count(0)
        chooser.set_input_files({"name": "<img src=x>.tcraft", "mimeType": "application/zip", "buffer": b"x"})
        expect(report).to_contain_text("<img src=x>")
        expect(report.locator("img")).to_have_count(0)
        data = page.evaluate_handle("""bytes => {
            const drop = new DataTransfer();
            drop.items.add(new File([Uint8Array.from(bytes)], "Replacement.tcraft"));
            return drop;
        }""", list((REF / "Frosted.tcraft").read_bytes()))
        page.locator("#drop").dispatch_event("drop", {"dataTransfer": data})
        expect(report.locator(".done")).to_contain_text("Replacement.tcraft · Frosted")
    assert not errors, errors


def run():
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        opts = {"headless": True}
        if os.getenv("CHROMIUM"):
            opts["executable_path"] = os.environ["CHROMIUM"]
        browser = pw.chromium.launch(**opts)
        try:
            for width in [1280, 1024, 768, 390, 320]:
                context = browser.new_context(offline=True)
                try:
                    check(context.new_page(), width, Path(folder))
                    print("PASS", width)
                finally:
                    context.close()
        finally:
            browser.close()
    print("PASS all reference projects and negative cases")


if __name__ == "__main__":
    run()
