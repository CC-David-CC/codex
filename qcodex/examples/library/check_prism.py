"""Check the extracted Prism workshop, downloads and no-clipboard fallback in Chromium."""

import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path as P

from playwright.sync_api import sync_playwright

if not __debug__:
    raise ValueError("Run with assertions enabled")
base = P(__file__).resolve().parent
archive = base / "desktop/solidcraft/Prism-0.79.zip"
out = base / "screens/prism"
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    with zipfile.ZipFile(archive) as z:
        for f in z.namelist():
            assert (
                f.startswith("Prism/")
                and ".." not in P(f).parts
                and ":" not in f
                and chr(92) not in f
            )
        z.extractall(temp)
    root = P(temp) / "Prism"

    def hashes():
        return {
            p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*")
            if p.is_file()
        }

    initial = hashes()
    chromium = pw.chromium.launch(
        executable_path=os.environ.get("CHROMIUM"),
        headless=True,
        args=[
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-extensions",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--no-first-run",
        ],
    )
    result = []

    def check_width(w, h):
        ctx = chromium.new_context(
            viewport={"width": w, "height": h},
            reduced_motion="reduce",
            accept_downloads=True,
        )
        p = ctx.new_page()
        p.set_default_timeout(15000)
        errors = []
        p.on("pageerror", lambda err: errors.append(str(err)))
        p.on("requestfailed", lambda r: errors.append("failed " + r.url))
        p.on(
            "request",
            lambda r: (
                errors.append("nonlocal " + r.url)
                if not r.url.startswith("file:")
                else None
            ),
        )
        p.add_init_script(
            'Object.defineProperty(navigator,"clipboard",{configurable:true,value:{async writeText(data){window.copied=data}}})'
        )
        p.goto((root / "index.html").as_uri())

        def text(el):
            return p.locator(el).inner_text()

        def fit():
            bad = p.evaluate(
                """()=>[...document.querySelectorAll('body,header,main,.tasks,figure,figcaption,.details,.result,.try,.request,footer,button,table,dl,.ends,details')].filter(el=>el.getBoundingClientRect().width&&el.scrollWidth>el.clientWidth+2).map(el=>[el.tagName,el.id,el.className,el.scrollWidth,el.clientWidth])"""
            )
            assert (
                not bad and p.evaluate("document.documentElement.scrollWidth") <= w
            ), (w, bad)
            assert not errors, errors

        def check(label):
            fit()
            if w in (1320, 360):
                p.evaluate("window.scrollTo(0,0)")
                p.screenshot(path=out / f"{w}-{label}.png", full_page=True)

        def step(id):
            p.click("[data-task=" + id + "]")
            assert p.locator("#" + id).is_visible()
            assert p.locator(".details section:visible").count() == 1
            assert (
                p.locator("[data-task=" + id + "]").get_attribute("aria-pressed")
                == "true"
            )

        def image():
            p.locator("#model").evaluate("img=>img.decode()")
            assert p.locator("#model").evaluate("img=>img.naturalWidth") > 640

        check("start")
        for task, name in {
            "turn": "Turn",
            "fit": "Try-it",
            "inspect": "Inspect",
            "power": "Power",
        }.items():
            step(task)
            expected = (root / (name + ".txt")).read_text().strip()
            assert text("#prompt") == expected
            p.click("#copy")
            p.wait_for_function("s=>window.copied===s", arg=expected)
            p.click("#guided")
            p.wait_for_function(
                "s=>window.copied===s",
                arg=(root / "Guide.txt").read_text().strip() + "\n\n" + expected,
            )
            fit()
            if task == "turn":
                for view in ("iso", "top"):
                    p.click("#" + view)
                    for pos, col in [
                        ("Start", "Vermilion"),
                        ("Forward", "Orchid"),
                        ("Apricot", "Apricot"),
                    ]:
                        p.click("[data-pose=" + pos + "]")
                        image()
                        assert (
                            text("#swatch") == col
                            and col in text("#readout")
                            and col in p.locator("#model").get_attribute("alt")
                        )
                        assert (
                            p.locator("#model").get_attribute("src")
                            == f"Views/{pos}-{view}.png"
                        )
                        fit()
                check("turn")
            if task == "fit":
                assert "0.10 to 0.50" in text("#limits")
                p.click("#solution")
                assert "Meets" in text("#fit-status") and "0.30 to 0.70" in text(
                    "#limits"
                )
                check("fit")
                for d in range(9330, 9371):
                    p.locator("#diameter").fill(str(d))
                    lo, hi = 9400 - d - 20, 9400 - d + 20
                    assert ("Outside" not in text("#fit-status")) == (
                        lo >= 25 and hi <= 75
                    ), (d, lo, hi, text("#fit-status"))
                    assert f"{lo / 100:.2f} to {hi / 100:.2f}" in text("#limits")
                p.click("#original")
                assert "0.10 to 0.50" in text("#limits")
            if task == "inspect":
                assert (
                    not p.locator("#model").is_visible()
                    and p.locator("#section").is_visible()
                )
                assert "94.00" in text("table") and "93.70" in text("table")
                assert p.locator(".views").is_hidden()
                check("section")
            if task == "power":
                image()
                assert "cannot take back" in text("#power-note")
                assert p.locator("#section").is_hidden()
                check("power")
                p.click("#accept")
                assert "No supply warning" in text(
                    "#power-status"
                ) and "Accepted" in text("#route")
                p.click("#reject")
                assert "Rejected" in text("#route")
        p.evaluate(
            '()=>{navigator.clipboard.writeText=async()=>{throw new Error("offline")}}'
        )
        p.click("#guided")
        p.locator("#fallback").wait_for()
        assert p.locator("#fallback").input_value() == p.evaluate("window.copied")
        fit()
        p.click("summary")
        fit()
        links = p.eval_on_selector_all("a[href]", 'a=>a.map(k=>k.getAttribute("href"))')
        for item in links:
            target = root / item
            assert (
                target.resolve().is_relative_to(root)
                and target.is_file()
                and target.stat().st_size
            )
        if w == 1320:
            for link in p.locator("a[download]").all():
                path = link.get_attribute("href")
                with p.expect_download() as dl:
                    link.click()
                assert dl.value.suggested_filename == P(path).name
                assert (
                    hashlib.sha256(dl.value.path().read_bytes()).hexdigest()
                    == initial[path]
                )
        result.append(
            {
                "width": w,
                "height": h,
                "tasks": 4,
                "files": len(links),
                "diameters": 41,
                "views": 6,
                "copies": 8,
            }
        )
        assert not errors, errors
        print("PASS", w, flush=True)
        ctx.close()

    for w, h in [
        (360, 690),
        (1320, 860),
        (320, 600),
        (420, 850),
        (768, 1024),
        (980, 768),
        (1540, 920),
    ]:
        check_width(w, h)
    chromium.close()
    assert hashes() == initial
    (out / "results.json").write_text(json.dumps(result, indent=1))
