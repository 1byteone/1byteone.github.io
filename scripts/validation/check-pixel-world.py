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
    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except ConnectionError:
            # Switching color or navigating away can cancel a pending image transfer.
            pass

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
    expect(page.locator("#pw-score")).to_be_visible()


def check_experiments(page, home, lang, out):
    query = page.locator("#query")
    results = page.locator("#lab li a")
    page.locator("#lab summary").click()
    page.locator("[data-mode=agent]").click()
    project = "项目 RAG" if lang == "zh" else "project RAG"
    query.fill(project)
    expect(page.locator("#pw-trace")).to_contain_text("search.projects")
    expect(results.first).to_have_attribute("href", urlsplit(home).path + "projects/agricultural-qa-agent/")
    assert all("/projects/" in url for url in results.evaluate_all("links => links.map(a => a.href)"))
    page.select_option("#pw-scope", "blog")
    expect(results).to_have_count(5)
    assert all("/blog/" in url for url in results.evaluate_all("links => links.map(a => a.href)"))
    page.select_option("#pw-scope", "auto")
    query.fill("文章 RAG" if lang == "zh" else "article RAG")
    expect(page.locator("#pw-trace")).to_contain_text("search.blog")
    page.select_option("#limit", "1")
    page.locator("#lab summary").click()
    expect(page.locator("#pw-score")).to_contain_text("= 7")
    page.locator("#lab").screenshot(path=out / f"{lang}-agent.png")
    query.fill("")
    expect(results).to_have_count(0)
    expect(page.locator("#pw-trace")).to_contain_text("stop")
    page.locator("[data-mode=coding]").click()
    expect(page.locator("#pw-coding")).to_be_hidden()
    query.fill("FastAPI")
    prompt = page.locator("#pw-prompt")
    value = prompt.input_value()
    assert value.count(home) == 1 and results.first.inner_text() in value
    page.select_option("#limit", "3")
    assert prompt.input_value().count(home) == 3
    page.locator("#lab").screenshot(path=out / f"{lang}-coding.png")
    # Avoid touching the host clipboard. Exercise success and manual selection.
    page.evaluate("""() => Object.defineProperty(navigator, 'clipboard', {
      value: {writeText: async text => { window.copied = text; }}
    })""")
    page.locator("#pw-copy").click()
    assert page.evaluate("window.copied") == prompt.input_value()
    page.evaluate("() => { navigator.clipboard.writeText = async () => { throw Error('denied'); }; }")
    page.locator("#pw-copy").click()
    expect(prompt).to_be_focused()
    assert prompt.evaluate("p => p.selectionEnd - p.selectionStart === p.value.length")
    query.fill("no-result-99999")
    expect(page.locator("#pw-coding")).to_be_hidden()
    expect(prompt).to_have_value("")
    for topic in ("Agent", "RAG", "FastAPI", "Spring Boot"):
        page.locator(f'[data-query="{topic}"]').click()
        expect(query).to_be_focused()
        expect(query).to_have_value(topic)
        expect(page.locator("[data-mode=search]")).to_have_attribute("aria-pressed", "true")
        expect(results.first).to_be_visible()
    for slug, mode, term in [
        ("projects/agricultural-qa-agent", "agent", project),
        ("blog/fastapi-ai-streaming-api", "coding", "FastAPI"),
        ("blog/rag-retriever-optimization", "search", "RAG"),
    ]:
        page.goto(home + slug + "/")
        page.locator(".pw-experiment a").click()
        expect(query).to_have_value(term)
        expect(page.locator(f"[data-mode={mode}]")).to_have_attribute("aria-pressed", "true")
        expect(results.first).to_be_visible()
    page.goto(home)


def capture(page, out, lang):
    for width, height in [(1440, 900), (768, 1024), (664, 524), (390, 844), (320, 740)]:
        page.set_viewport_size(dict(width=width, height=height))
        for mode in ["day", "night"]:
            color = page.locator("[data-reader-color]")
            expect(color).to_be_visible()
            if color.get_attribute("aria-pressed") != str(mode == "night").lower():
                color.click()
            page.evaluate("window.scrollTo(0,0)")
            page.evaluate("document.fonts.ready")
            page.wait_for_function("""mode => {
                const img = document.querySelector('.pw-station img');
                return img.complete && img.naturalWidth && img.currentSrc.includes('lab-' + mode);
            }""", arg=mode)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (lang, width, mode)
            for selector in [".pw-station a span", ".pw-device", ".pw-mark"]:
                assert page.locator(selector).evaluate_all("""nodes => nodes.length > 0 && nodes.every(n =>
                    n.getBoundingClientRect().width > 0 && getComputedStyle(n).opacity !== '0' &&
                    (n.tagName !== 'IMG' || (n.complete && n.naturalWidth > 0)))""")
            page.screenshot(path=out / f"{lang}-{width}-{mode}.png", animations="disabled")
            for experiment in ("agent", "coding", "search"):
                page.locator(f"[data-mode={experiment}]").click()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, experiment)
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


def check_workstation(page, home):
    page.set_viewport_size(dict(width=1440, height=900))
    page.goto(home)
    for selector, suffix in [(".pw-books", "blog/"), (".pw-servers", "projects/")]:
        page.locator(selector).click()
        expect(page).to_have_url(home + suffix)
        expect(page.locator(".pw-index")).to_be_visible()
        page.goto(home)
    page.locator(".pw-crt").focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(home + "#lab")
    expect(page.locator("#query")).to_be_in_viewport()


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
            page.locator("[data-mode=agent]").tap()
            expect(page.locator("#pw-router")).to_be_visible()
        else:
            expect(page.locator(".pw-topics a")).to_have_count(5)
            expect(page.locator(".pw-projects article h3 a")).to_have_count(2)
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
        page.wait_for_load_state("domcontentloaded")
        page.locator('a.tc-preview-link[data-theme-id="ai-pixel-world"]').click()
        expect(page.locator(".pw-desk")).to_be_visible()
        home = page.url
        assert home == origin + "/themes/ai-pixel-world/" + prefix
        capture(page, out, lang)
        check_workstation(page, home)
        check_lab(page)
        check_experiments(page, home, lang, out)
        page.set_viewport_size(dict(width=320, height=740))
        check_routes(page, home, lang)
        for section in ["blog", "projects", "tags", "tags/rag"]:
            page.goto(home + section + "/")
            page.locator("[data-reader-search] input").fill("no-result-99999")
            expect(page.locator("[data-reader-empty]")).to_be_visible()
            page.locator("[data-reader-empty] button").click()
            expect(page.locator(".pw-index li").first).to_be_visible()
        checks.append(dict(language=lang, widths=[1440, 768, 664, 390, 320], route_nodes=12,
                           color_modes=2, retrieval=True, workstation_links=3, modes=3, topics=4,
                           source_filters=True, clipboard_fallback=True, experiment_links=3))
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
