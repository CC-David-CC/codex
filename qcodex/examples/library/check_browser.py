"""Run browser checks after building the public and manager editions."""

import hashlib
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from desktop.public_guides import desktop_text

root = Path(__file__).resolve().parent
out = root / "screens" / "current"
out.mkdir(parents=True, exist_ok=True)

errors = []
summary = {}


def d(x):
    return hashlib.sha256(x).hexdigest()


def test(browser, mode, width, proof):
    folder = root / "build" / mode
    data = json.loads((folder / "records.json").read_bytes())
    practice = json.loads((folder / "workshops.json").read_bytes())
    key = mode + str(width)
    rec = summary[key] = {
        "status": "running",
        "examples": 0,
        "downloads": 0,
        "retries": 0,
        "screens": [],
        "checked": 0,
    }
    ctx = browser.new_context(
        viewport={"width": width, "height": 880 if width > 650 else 850},
        accept_downloads=True,
        service_workers="block",
        reduced_motion="reduce",
    )
    ctx.route("http://**/*", lambda route: route.abort())
    ctx.route("https://**/*", lambda route: route.abort())
    page = ctx.new_page()
    page.set_default_timeout(4200)
    page.on(
        "console",
        lambda msg: errors.append(msg.text[:142]) if msg.type == "error" else None,
    )
    page.on("pageerror", lambda msg: errors.append(str(msg.stack)[:390]))
    page.add_init_script(
        "Object.defineProperty(navigator,'clipboard',{value:{writeText: async t=>{window.lastCopy=t}}})"
    )

    def shot(n):
        page.screenshot(path=out / (key + "-" + n + ".png"))
        rec["screens"].append(n)

    def fit():
        w = page.evaluate("document.documentElement.scrollWidth")
        assert w <= width, (w, width, page.url)
        if page.locator("dialog").is_visible():
            assert page.locator("dialog").evaluate(
                "el=>el.scrollWidth<=el.clientWidth+1"
            )
        rec["checked"] += 1

    def download(element, h=None):
        with page.expect_download() as dl:
            element.click()
        v = dl.value.path().read_bytes()
        if h:
            assert d(v) == h
        rec["downloads"] += 1
        return v

    def close():
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).not_to_be_visible()

    page.goto((folder / "index.html").as_uri(), wait_until="load")
    shot("home")
    if errors:
        raise RuntimeError(errors[:2])
    expect(page.locator(".card")).to_have_count(len(data["examples"]))
    assert page.locator('[href="#manage"]').count() == int(mode == "manager")
    fit()
    card = page.locator(".card").first
    card.locator(".tap").click()
    fit()
    shot("entry")
    page.locator(".tabs [data-id=guide]").click()
    fit()
    shot("guide")
    page.locator(".tabs [data-id=evidence]").click()
    fit()
    close()
    page.locator('[href="#prefills"]').click()
    expect(page.locator("h1")).to_have_text("Instruction prefills")
    fit()
    shot("prefills")
    page.locator('[href="#results"]').click()
    expect(page.locator("h1")).to_have_text("Test results")
    fit()
    shot("results")
    if mode == "manager":
        page.locator('[href="#manage"]').click()
        expect(page.locator(".manager select")).to_have_count(18)
        page.locator("#pref-SolidCraft").select_option("solidcraft.orbit")
        page.reload()
        expect(page.locator("#pref-SolidCraft")).to_have_value("solidcraft.orbit")
        fit()
        shot("manage")
        selection = json.loads(download(page.locator("[data-action=export]")))[
            "selection"
        ]
        assert (
            selection["SolidCraft"]["id"] == "solidcraft.orbit" and len(selection) == 18
        )
        page.locator("[data-action=reset]").click()
        page.locator("[data-action=resetNow]").click()
        expect(page.locator("#pref-SolidCraft")).to_have_value("solidcraft.starter")
    page.locator('nav [href="#examples"]').click()
    page.locator("#query").fill("nothing matches this")
    expect(page.locator(".empty")).to_be_visible()
    page.locator("[data-action=clear]").click()
    page.locator("#app").select_option("SolidCraft")
    expect(page.locator(".card")).to_have_count(
        sum(x["name"] == "SolidCraft" for x in data["examples"])
    )
    shot("solid")
    page.locator("#app").select_option("")
    page.locator(".quick").first.click()
    page.locator(".chip[data-id=Saved]").click()
    expect(page.locator(".card")).to_have_count(1)
    page.reload()
    expect(page.locator(".quick[aria-pressed=true]")).to_have_count(1)
    page.locator("[data-action=list]").click()
    fit()
    expect(page.locator("tbody tr")).to_have_count(len(data["examples"]))
    page.locator("[data-action=grid]").click()
    if proof:
        for x, p in zip(data["examples"], data["profiles"], strict=True):
            assert p["id"] == x["profile"] and d(p["guide"].encode()) == p["sha256"]
            page.locator('.tap[data-id="' + x["id"] + '"]').click()
            dlg = page.locator("dialog")
            fit()
            assert dlg.locator("#request").inner_text() == x["prompt"]
            dlg.locator("[data-action=copyPrompt]").click()
            assert page.evaluate("window.lastCopy") == x["prompt"]
            downloaded = download(
                dlg.get_by_text("Download project", exact=True), x["checksum"]
            )
            assert downloaded == (folder / x["file"]).read_bytes()
            dlg.locator(".tabs [data-id=guide]").click()
            fit()
            current = desktop_text(p, notes=practice["notes"])
            assert dlg.locator("#instructions").text_content() == current
            dlg.locator("[data-action=copyGuide]").click()
            assert page.evaluate("window.lastCopy") == current
            if current != p["guide"]:
                original = dlg.locator("#recorded-guide")
                original.locator("xpath=..").locator("summary").click()
                assert original.text_content() == p["guide"]
                dlg.locator('[data-id="recorded-guide"]').click()
                assert page.evaluate("window.lastCopy") == p["guide"]
                rec["originals"] = rec.get("originals", 0) + 1
                fit()
            else:
                assert dlg.locator("#recorded-guide").count() == 0
            download(dlg.locator("a[download]"), p["sha256"])
            dlg.locator(".tabs [data-id=evidence]").click()
            fit()
            txt = dlg.inner_text()
            assert "undefined" not in txt and "NaN" not in txt and "Passed" in txt
            rec["retries"] += int("Retry" in txt)
            rec["examples"] += 1
            close()
        assert rec["retries"] == 2
        page.locator('[href="#prefills"]').click()
        page.locator('.chip[data-id="Needs review"]').click()
        expect(page.locator("tbody tr")).to_have_count(2)
        page.locator('.chip[data-id="Reuse measured"]').click()
        expect(page.locator("tbody tr")).to_have_count(len(data["examples"]))
        download(
            page.locator('a[download][href="Guides.zip"]'),
            d((folder / "Guides.zip").read_bytes()),
        )
        download(
            page.locator('a[download][href="All-projects.zip"]'),
            d((folder / "All-projects.zip").read_bytes()),
        )
        assert not errors, errors
    rec["status"] = "pass"
    print(key, rec["examples"], rec["downloads"], rec["checked"], "pass", flush=True)
    ctx.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.environ.get("CHROMIUM"),
        headless=True,
        args=[
            "--disable-background-networking",
            "--disable-extensions",
            "--disable-component-update",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--no-first-run",
            "--disable-breakpad",
            "--disable-crash-reporter",
        ],
        timeout=55000,
    )
    try:
        checks = [
            ("manager", 1440),
            ("manager", 390),
            ("public", 1280),
            ("manager", 320),
            ("manager", 870),
            ("public", 375),
        ]
        for mode, width in checks:
            test(
                browser,
                mode,
                width,
                "--quick" not in sys.argv and width in (1440, 390, 1280, 375),
            )
    finally:
        (out / "proof.json").write_text(
            json.dumps(
                {"browser": browser.version, "results": summary, "errors": errors},
                indent=2,
            )
        )
        browser.close()
