"""Verify Apply through the browser, restart the server and read back the launcher settings."""

import os
import tempfile
import threading
import tomllib
from pathlib import Path
from unittest.mock import patch

import guide_manager as manager
import public_guides as guides
from playwright.sync_api import expect, sync_playwright

out = Path(__file__).resolve().parents[1] / "screens/desktop"
out.mkdir(parents=True, exist_ok=True)


def check_guide_change(page, server):
    """Switch guides directly while the first dialog is still open."""
    for app in ("deckcraft", "wordcraft"):
        key = app + ".starter"
        page.goto(server.url + "#prefills/" + key)
        item = server.items[key]
        public = page.locator("dialog #instructions")
        expect(public).to_have_text(item["guide"])
        native = page.locator("dialog #native-guide")
        expect(native).to_have_count(1)
        assert native.text_content() == guides.desktop_text(item)
    # The old dialog's close event is queued until the next frame. Check the
    # visible controls once that event has had time to run.
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    page.locator('dialog [data-action="tab"][data-id="task"]').click()
    expect(page.locator("dialog #request")).to_be_visible()
    path = manager.practice_page(server.practice)
    link = page.locator(f'dialog a[href="{path}#wordcraft/first"]')
    if server.practice:
        expect(link).to_be_visible()
        with page.context.expect_page() as opened:
            link.click()
        exercise = opened.value
        try:
            expect(exercise.locator("#picker")).to_have_value("wordcraft")
            exercise.locator("#change").click()
            expect(exercise.locator("#change")).to_have_attribute("aria-pressed", "true")
            assert exercise.evaluate("window.opener === null")
            if path == "practice/linked.html":
                check_request_copy(exercise)
            else:
                expect(exercise.locator("#steps")).to_have_count(0)
        finally:
            exercise.close()
    else:
        expect(link).to_have_count(0)
    page.keyboard.press("Escape")
    expect(page.locator("#detail")).not_to_be_visible()


def check_request_copy(page):
    """Exercise both buttons without touching the desktop clipboard."""
    page.evaluate(
        """() => Object.defineProperty(navigator, 'clipboard', {
          value: {writeText: async text => { window.lastCopy = text; }}
        })"""
    )
    page.locator("#copy").click()
    short = page.locator("#request").text_content()
    assert page.evaluate("lastCopy") == short
    page.locator("#steps summary").click()
    page.locator("#copy-steps").click()
    long = page.evaluate("lastCopy")
    assert long.startswith(short + "\n\n")
    assert "1. create_document " in long and "Trail journal" in long
    assert "Field notes" not in long
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#first").click()
    expect(page.locator("#first")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#steps")).not_to_have_attribute("open", "")
    expect(page.locator("#steps-status")).to_be_empty()


def verify(browser, width):
    with (
        tempfile.TemporaryDirectory() as home,
        patch.dict(
            os.environ,
            {
                "XDG_CONFIG_HOME": home,
                "XDG_DATA_HOME": home,
                "CODEX_HOME": home,
                "QCODEX_GUIDE": "",
            },
        ),
    ):
        ctx = browser.new_context(
            viewport={"width": width, "height": 830}, accept_downloads=True
        )
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "console",
            lambda msg: errors.append(msg.text[:130]) if msg.type == "error" else None,
        )
        for attempt in range(2):
            with manager.LocalView() as server:
                worker = threading.Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    if not attempt:
                        check_guide_change(page, server)
                    page.goto(server.url + "#manage", wait_until="load")
                    expect(page.locator(".manager select")).to_have_count(18)
                    apply = page.locator('[data-action="apply"]')
                    expect(apply).to_be_visible()
                    assert (
                        apply.evaluate("b => getComputedStyle(b).backgroundColor")
                        == "rgb(186, 244, 140)"
                    )
                    pair = page.locator(".pair-setting")
                    expect(pair.locator(".tag")).to_have_text("Pair enabled")
                    pair.locator("button").click()
                    preview = page.locator("dialog #work-guide")
                    expect(preview).to_be_visible()
                    active = guides.workflow_options(["cadcraft", "solidcraft"], [])
                    assert (
                        preview.text_content()
                        == tomllib.loads(active[1])["developer_instructions"]
                    )
                    page.keyboard.press("Escape")
                    pick = page.locator("#pref-SolidCraft")
                    word = page.locator("#pref-WordCraft")
                    if attempt == 0:
                        expect(pick).to_have_value("solidcraft.starter")
                        pick.select_option("solidcraft.orbit")
                        word.select_option("off")
                        expect(pick).to_have_value("solidcraft.orbit")
                        assert not guides.config_path().exists()
                    else:
                        expect(pick).to_have_value("solidcraft.orbit")
                        expect(word).to_have_value("off")
                        with page.expect_download() as downloaded:
                            page.locator('[data-action="export"]').click()
                        assert guides.read_profile(
                            downloaded.value.path(), server.items
                        ) == guides.load(server.items)
                        for key in guides.WORKSHOP_GUIDES:
                            pick.select_option(key)
                            expect(pick).to_have_value(key)
                            page.locator(
                                f'[data-action="guide"][data-id="{key}"]'
                            ).click()
                            expected = server.items[key]["guide"]
                            expect(preview).to_be_visible()
                            assert preview.text_content() == expected
                            page.keyboard.press("Escape")
                            with page.expect_response(
                                server.url + "preferences"
                            ) as saved:
                                apply.click()
                            assert saved.value.status == 204
                            page.reload(wait_until="load")
                            expect(pick).to_have_value(key)
                            assert (
                                tomllib.loads(
                                    guides.launch_options("solidcraft", [])[1]
                                )["developer_instructions"]
                                == expected
                            )
                            assert guides.launch_options("wordcraft", []) == []
                        page.locator('[data-action="reset"]').click()
                        page.locator('[data-action="resetNow"]').click()
                    with page.expect_response(server.url + "preferences") as response:
                        apply.click()
                    assert response.value.status == 204
                    assert (
                        page.evaluate("document.documentElement.scrollWidth") <= width
                    )
                    if not attempt:
                        assert guides.launch_options("wordcraft", []) == []
                        assert (
                            "Orbit.sc"
                            in tomllib.loads(
                                guides.launch_options("solidcraft", [])[1]
                            )["developer_instructions"]
                        )
                        page.screenshot(path=out / f"manager-{width}.png")
                    else:
                        assert guides.load(server.items) == guides.defaults(
                            server.items
                        )
                    assert not errors, errors
                finally:
                    server.shutdown()
                    worker.join(5)
        ctx.close()
        print(width, "pass", flush=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.environ.get("CHROMIUM"),
        headless=True,
        args=[
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--no-first-run",
            "--disable-gpu",
        ],
    )
    for w in (1440, 860, 390, 320):
        verify(browser, w)
    browser.close()
