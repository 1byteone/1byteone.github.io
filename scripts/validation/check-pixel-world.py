"""Check the bilingual Pixel Lab in a built Pages tree with Chrome and Playwright."""
import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check_lab(page):
    query = page.locator("#query")
    results = page.locator("#lab li")
    page.keyboard.press("Control+k")
    expect(query).to_be_focused()
    expect(results).to_have_count(3)
    page.select_option("#limit", "1")
    expect(results).to_have_count(1)
    page.fill("#query", "RAG RAG")
    first = results.first.inner_text()
    page.fill("#query", "rag")
    assert first == results.first.inner_text()
    page.select_option("#limit", "5")
    expect(results).to_have_count(5)
    page.fill("#query", "<script>no-match</script>")
    expect(results).to_have_count(0)
    page.locator(".pw-samples button").nth(1).click()
    expect(query).to_have_value("Agent")
    page.locator("#lab button[type=submit]").click()
    expect(results.first).to_be_visible()
    assert results.first.locator("a").get_attribute("href").startswith(urlsplit(page.url).path)
    page.locator("#lab summary").click()
    expect(page.locator("#lab details p")).to_be_visible()


def capture(page, out, lang):
    for width, height in [(1440, 900), (768, 1024), (664, 524), (390, 844), (320, 740)]:
        page.set_viewport_size(dict(width=width, height=height))
        for mode in ["day", "night"]:
            color = page.locator("[data-reader-color]")
            if color.get_attribute("aria-pressed") != str(mode == "night").lower():
                color.click()
            page.evaluate("window.scrollTo(0,0)")
            page.evaluate("document.fonts.ready")
            page.wait_for_function("""mode => {
                const img = document.querySelector('.pw-station img');
                return img.complete && img.naturalWidth && img.currentSrc.includes('lab-' + mode);
            }""", arg=mode)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (lang, width, mode)
            page.screenshot(path=out / f"{lang}-{width}-{mode}.png", animations="disabled")
            page.locator(".pw-header a[href$='#isles']").click()
            page.wait_for_function("""mode => {
                const img = document.querySelector('.pw-art img');
                return img.complete && img.naturalWidth && img.currentSrc.includes('sky-' + mode);
            }""", arg=mode)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if width in (390, 1440):
                page.screenshot(path=out / f"{lang}-map-{width}-{mode}.png", animations="disabled")
            page.locator("#isles > summary").click()
            page.evaluate("window.scrollTo(0,0)")


def check_routes(page, home, lang):
    page.locator(".pw-header a[href$='#isles']").click()
    expect(page.locator(".pw-map a")).to_have_count(12)
    for i in range(3):
        route = page.locator(".pw-map details").nth(i)
        route.locator("summary").click()
        page.locator(".pin").nth(i).click()
        expect(route).to_have_js_property("open", True)
        expect(page).to_have_url(home + "#" + route.get_attribute("id"))
        links = route.locator("a").evaluate_all("links => links.map(a => a.href)")
        assert len(links) == 4
        for target in links:
            assert page.goto(target).status == 200
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), target
            button = page.locator("[data-node]")
            expect(button).to_have_count(1)
            button.click()
            expected = "true" if lang == "zh" else "false"
            expect(button).to_have_attribute("aria-pressed", expected)
            page.reload()
            expect(button).to_have_attribute("aria-pressed", expected)
            page.locator(".pw-lang").click()
            expect(button).to_have_attribute("aria-pressed", expected)
        page.goto(home + "#isles")
        expect(route.locator(".pw-progress")).to_have_text("4 / 4" if lang == "zh" else "0 / 4")
    expect(page.locator(".pw-total output")).to_have_text("12 / 12" if lang == "zh" else "0 / 12")


def check_fallbacks(browser, origin):
    home = origin + "/themes/ai-pixel-world/"
    for javascript in [True, False]:
        mobile = browser.new_context(java_script_enabled=javascript, is_mobile=True, has_touch=True,
                                     viewport=dict(width=390, height=844), color_scheme="dark")
        page = mobile.new_page()
        if javascript:
            page.add_init_script("Object.defineProperty(window, 'localStorage', {get(){throw Error('blocked')}})")
            page.route("**/*.webp", lambda route: route.abort())
        page.goto(home)
        expect(page.locator(".pw-desk h1")).to_be_visible()
        if javascript:
            expect(page.locator("[data-reader-color]")).to_have_attribute("aria-pressed", "true")
            expect(page.locator(".pw-station")).to_be_hidden()
        page.locator("#isles > summary").tap()
        page.locator(".pin-agent").tap()
        expect(page.locator("#agent a").first).to_be_visible()
        expect(page.locator(".pw-map a")).to_have_count(12)
        page.locator("#agent a").first.tap()
        expect(page.locator(".pw-prose")).to_be_visible()
        if javascript:
            page.locator("[data-node]").tap()
            expect(page.locator(".pw-checkpoint [role=status]")).to_contain_text("保存失败")
            expect(page.locator("[data-node]")).to_have_attribute("aria-pressed", "false")
        mobile.close()


def run(browser, origin, out):
    errors = []
    context = browser.new_context(color_scheme="light")
    context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.set_default_timeout(30000)
    expect.set_options(timeout=15000)
    checks = []
    for lang, prefix in [("zh", ""), ("en", "en/")]:
        page.goto(origin + "/" + prefix)
        expect(page.locator("[data-theme-manager]").first).to_have_attribute("data-theme-current", "lzw-archive")
        page.locator("[data-theme-manager] summary").first.click()
        page.locator(".theme-manager-center-link").first.click()
        page.locator('a.tc-preview-link[data-theme-id="ai-pixel-world"]').click()
        expect(page.locator(".pw-desk")).to_be_visible()
        home = page.url
        assert home == origin + "/themes/ai-pixel-world/" + prefix
        capture(page, out, lang)
        check_lab(page)
        check_routes(page, home, lang)
        for section in ["blog", "projects", "tags", "tags/rag"]:
            page.goto(home + section + "/")
            page.locator("[data-reader-search] input").fill("no-result-99999")
            expect(page.locator("[data-reader-empty]")).to_be_visible()
            page.locator("[data-reader-empty] button").click()
            expect(page.locator(".pw-index li").first).to_be_visible()
        checks.append(dict(language=lang, widths=[1440, 768, 664, 390, 320], route_nodes=12,
                           color_modes=2, retrieval=True))
        print(lang, "passed", flush=True)

    page.goto(origin + "/theme-center/")
    favorite = page.locator('.tc-card [data-theme-favorite][data-theme-id="ai-pixel-world"]')
    favorite.click()
    page.reload()
    expect(favorite).to_have_attribute("aria-pressed", "true")
    page.locator('.tc-card [data-theme-set-default][data-theme-id="ai-pixel-world"]').click()
    page.goto(origin + "/", wait_until="commit")
    expect(page.locator(".pw-desk")).to_be_visible()
    page.locator(".pw-header a[href$='#isles']").focus()
    page.keyboard.press("Enter")
    expect(page.locator(".pin").first).to_be_visible()
    page.locator(".pin").first.focus()
    expect(page.locator(".pin").first).to_be_focused()
    page.keyboard.press("Enter")
    expect(page).to_have_url(origin + "/themes/ai-pixel-world/#java")
    assert not errors, errors
    context.close()
    check_fallbacks(browser, origin)
    checks.append(dict(favorite_reload=True, default_redirect=True, keyboard=True, touch=True,
                       no_script_links=12, system_dark=True, blocked_storage=True, failed_images=True))
    (out / "checks.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("public-checks/pixel-world"))
    parser.add_argument("--origin", help="Test an existing server instead of public/")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory="public")) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                chrome = pw.chromium.launch(channel="chrome")
                run(chrome, args.origin or f"http://127.0.0.1:{server.server_port}", args.out)
                chrome.close()
        finally:
            server.shutdown()
