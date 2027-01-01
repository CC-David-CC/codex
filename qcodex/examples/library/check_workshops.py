"""Open both local catalogs, exercise all practice tasks and verify actual downloads."""

import hashlib
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "screens/workshops"


def check(browser, name, width, full):
    site = ROOT / "build" / name
    data = json.loads((site / "workshops.json").read_text(encoding="utf-8"))
    catalog = json.loads((site / "records.json").read_text(encoding="utf-8"))
    examples = {row["id"]: row["guide"] for row in catalog["profiles"]}
    fixed = {row["id"]: row for row in data["profiles"]}
    assert len(fixed) == 4
    url = (site / "index.html").as_uri()
    ctx = browser.new_context(
        viewport={"width": width, "height": 900},
        reduced_motion="reduce",
        accept_downloads=True,
        service_workers="block",
    )
    failures = []
    ctx.route("http://**/*", lambda route: route.abort())
    ctx.route("https://**/*", lambda route: route.abort())
    page = ctx.new_page()
    page.set_default_timeout(12000)
    page.on("pageerror", lambda err: failures.append(str(err)))
    page.on(
        "console",
        lambda msg: failures.append(msg.text[:130]) if msg.type == "error" else None,
    )
    page.add_init_script(
        "Object.defineProperty(navigator,'clipboard',{value:{writeText: async t=>{window.lastCopy=t}}})"
    )
    key = f"{name}-{width}"
    audit = {"tasks": 0, "downloads": 0, "copies": 0, "layouts": 0}

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth") <= width, (
            key,
            "page",
        )
        if dlg.is_visible():
            assert dlg.evaluate("(e)=>e.scrollWidth<=e.clientWidth+1"), (
                key,
                "dialog",
                dlg.locator("h2").text_content(),
            )
        audit["layouts"] += 1

    def download(which, entry):
        with page.expect_download() as pending:
            which.click()
        payload = pending.value.path().read_bytes()
        assert hashlib.sha256(payload).hexdigest() == entry["sha256"]
        assert payload == (site / entry["file"]).read_bytes()
        audit["downloads"] += 1

    def copy(target, expected):
        part = dlg.locator("#" + target)
        assert part.text_content() == expected
        page.evaluate("window.lastCopy=null")
        dlg.locator('[data-action="copyPractice"][data-id="' + target + '"]').click()
        assert page.evaluate("window.lastCopy") == expected
        audit["copies"] += 1

    def close():
        page.keyboard.press("Escape")
        expect(dlg).not_to_be_visible()

    def shot(label):
        page.screenshot(path=OUT / f"{key}-{label}.png")

    dlg = page.locator("dialog")
    page.goto(url + "#examples/workshops")
    work = page.locator(".work")
    expect(work).to_have_count(9)
    expect(page.locator(".card")).to_have_count(0)
    fit()
    shot("list")
    if full:
        for item in data["workshops"]:
            slug = item["id"]
            show = page.locator('[data-action="workshop"][data-id="' + slug + '"]')
            download(
                show.locator("xpath=ancestor::article").locator("a[download]"), item
            )
            show.click()
            expect(dlg.locator("h2")).to_have_text(item["title"])
            download(dlg.locator('a[download][href$=".zip"]'), item)
            for i, task in enumerate(item["tasks"]):
                if i:
                    dlg.locator(
                        '[data-action="workTask"][data-id="' + str(i) + '"]'
                    ).click()
                fit()
                if slug == "pdf-sketch" and not i:
                    shot("paired")
                assert task["check"] in dlg.inner_text()
                copy("work-command", task["command"])
                copy("work-request", task["prompt"])
                dlg.locator("details").first.locator("summary").click()
                profile = task["profile"]
                if key_id := task.get("guide"):
                    meta = fixed[key_id]
                    guide = meta["guide"]
                    assert (
                        task["command"] == f"QCODEX_GUIDE={key_id} qcodex --app solid"
                    )
                    assert meta["workshop"] == slug
                    download(
                        dlg.locator('a[download][href$=".txt"]'),
                        {"sha256": meta["sha256"], "file": f"guides/{key_id}.txt"},
                    )
                    page.evaluate("window.lastCopy=null")
                    dlg.locator('[data-action="copyWorkshop"]').click()
                    assert (
                        page.evaluate("window.lastCopy")
                        == guide + "\n\n" + task["prompt"]
                    )
                    audit["copies"] += 1
                    if slug == "solidcraft-atlas" and i == 0:
                        shot("atlas")
                elif profile == "pair":
                    guide = data["paired"]
                else:
                    guide = (
                        examples[profile.lower() + ".starter"]
                        + "\n"
                        + data["notes"][profile.lower()]
                    )
                copy("work-guide", guide)
                if task["full"]:
                    panel = dlg.locator("#full-menu")
                    panel.locator("summary").click()
                    copy(
                        "full-command",
                        "qcodex --apps cad,solid --full-tools --headless",
                    )
                    copy("full-request", task["full"])
                    fit()
                if task["example"]:
                    dlg.locator("details").nth(1).locator("summary").click()
                    copy("work-example", task["example"])
                fit()
                audit["tasks"] += 1
            close()
        assert audit["tasks"] == 23
    query = page.locator("#query")
    query.fill("pdf 12 mm")
    expect(work).to_have_count(3)
    query.fill("")
    query.fill("prism energy")
    expect(work).to_have_count(1)
    query.fill("atlas 505")
    expect(work).to_have_count(1)
    query.fill("")
    page.locator("#app").select_option("SolidCraft")
    expect(work).to_have_count(7)
    page.locator('[data-action="list"]').click()
    fit()
    page.locator('[data-action="mark"][data-id="pdf-sketch"]').click()
    page.locator('.chip[data-id="Saved"]').click()
    expect(work).to_have_count(1)
    page.locator("nav a[href='#prefills']").click()
    page.locator('.chip[data-id="Workshops"]').click()
    expect(work).to_have_count(9)
    fit()
    page.locator(".work-name").first.click()
    fit()
    close()
    page.goto(url + "#examples/pdf-sketch")
    expect(dlg.locator("#work-guide")).to_have_text(data["paired"])
    fit()
    close()
    if name == "manager":
        page.locator("nav [href='#manage']").click()
        for key_id, meta in fixed.items():
            page.locator("#pref-SolidCraft").select_option(key_id)
            page.locator('[data-action="guide"][data-id="' + key_id + '"]').click()
            expect(dlg.locator("#work-guide")).to_be_visible()
            assert dlg.locator("#work-guide").text_content() == meta["guide"]
            fit()
            close()
        page.locator("#pref-SolidCraft").select_option("solidcraft.orbit")
        page.locator("#pref-CADCraft").select_option("off")
        expect(page.locator(".pair-setting .tag")).to_have_text("Pair off")
        page.locator(".pair-setting button").click()
        assert dlg.locator("details").first.evaluate("(el)=>el.open")
        assert "turned off" in dlg.inner_text()
        dlg.locator('[data-action="workTask"][data-id="1"]').click()
        dlg.locator("summary").first.click()
        copy(
            "work-guide",
            examples["solidcraft.orbit"] + "\n" + data["notes"]["solidcraft"],
        )
        close()
        page.locator("#pref-CADCraft").select_option("cadcraft.starter")
        expect(page.locator(".pair-setting .tag")).to_have_text("Pair enabled")
        fit()
    assert not failures, (key, failures)
    ctx.close()
    print(key, audit, flush=True)
    return audit


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    proof = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM"),
            headless=True,
            args=[
                "--disable-dev-shm-usage",
                "--disable-background-networking",
                "--disable-extensions",
                "--disable-component-update",
            ],
        )
        try:
            for mode, width, full in [
                ("manager", 1440, True),
                ("public", 390, True),
                ("manager", 320, True),
                ("public", 1280, True),
                ("manager", 860, False),
                ("public", 650, False),
                ("manager", 1101, False),
                ("public", 375, False),
            ]:
                proof[f"{mode}-{width}"] = check(browser, mode, width, full)
        finally:
            browser.close()
    (OUT / "proof.json").write_text(
        json.dumps(proof, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
