"""Exercise the static portfolio and audio controls without external services."""
import io
import json
import re
import wave
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except ConnectionError:
            pass  # Navigation can cancel pending assets.


def sample():
    """Ten seconds of silence for real media playback and seeking."""
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 1, 8000, 0, "NONE", ""))
        wav.writeframes(bytes([128]) * 80000)
    return data.getvalue()


def check_player(browser, origin, language):
    context = browser.new_context(reduced_motion="reduce")
    page = context.new_page()
    events, errors = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def intercept(route):
        url = route.request.url
        if url.startswith(origin + "/"):
            return route.continue_()
        if route.request.resource_type == "media":
            events.append("media")
            if events.count("media") == 1:
                return route.abort()
            data = sample()
            if route.request.headers.get("range") == "bytes=0-":
                return route.fulfill(status=206, body=data, content_type="audio/wav", headers={
                    "Accept-Ranges": "bytes", "Content-Range": f"bytes 0-{len(data)-1}/{len(data)}"
                })
            return route.fulfill(content_type="audio/wav", body=data)
        if urlsplit(url).hostname == "api.audius.co":
            events.append("chart")
            if language:
                return route.abort()
            # Each genre can overlap with another query. Keep three distinct
            # songs in each region and exercise cross-query deduplication.
            region = "global" if "/trending" in url else "zh"
            tracks = [dict(id=f"{region}{i}", title=f"Test {i}", duration=120) for i in range(3)]
            return route.fulfill(json={"data": tracks}, headers={"Access-Control-Allow-Origin": "*"})
        return route.abort()

    context.route("**/*", intercept)
    page.goto(origin + "/themes/alxian/" + language)
    expect(page.locator("[data-asset-root]").first).to_have_attribute("data-asset-root", "/assets/alxian/")
    play = page.locator("[data-music]")
    expect(play).to_have_attribute("aria-pressed", "false")
    expect(page.locator("[data-track-index]")).to_have_count(10)
    assert not events, events
    play.click()
    expect(page.locator(".alxian-music [role=status]")).to_contain_text("unavailable" if language else "重试")
    expect(play).to_have_attribute("aria-pressed", "false")
    page.locator("[data-music-open]").click()
    modal = page.locator("[data-music-modal]")
    expect(modal.locator("[role=status]")).to_be_visible()
    modal.locator("[data-music-modal-play]").click()
    expect(page.locator("[data-music-total]")).to_have_text("00:10")
    expect(modal.locator("[role=status]")).to_be_hidden()
    expect(page.locator("[data-music-source]")).to_contain_text("unavailable" if language else "Audius")
    expect(page.locator("[data-modal-track-index]")).to_have_count(10 if language else 16)
    expect(page.locator("[data-music-title]")).to_have_text("五哈")
    expect(play).to_have_attribute("aria-pressed", "true")
    modal.locator("[data-music-modal-play]").click()
    expect(play).to_have_attribute("aria-pressed", "false")
    slider = modal.locator("[data-music-modal-progress]")
    slider.press("ArrowRight")
    expect(slider).to_have_attribute("aria-valuenow", re.compile(r"^(?:[5-9][0-9]|100)$"))
    expect(page.locator("[data-music-title]")).to_have_text("五哈")
    modal.locator("[data-music-modal-next]").click()
    expect(page.locator("[data-music-title]")).to_have_text("Song in the sky" if language else "天空中的歌")
    modal.locator("[data-music-modal-prev]").click()
    expect(page.locator("[data-music-title]")).to_have_text("五哈")
    expect(page.locator("[data-music-total]")).to_have_text("00:10")
    expect(play).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Escape")
    expect(modal).to_be_hidden()
    play.click()
    assert events.count("chart") == 4 and not errors, (events, errors)
    context.close()


def check_shared_assets(browser, origin, language):
    """Exercise runtime URLs that are not ordinary img[src] links."""
    page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    base = origin + "/themes/engineer-terminal/emil-pixel-terminal/" + language
    page.goto(base + "about/")
    avatar = page.locator('img[src="/images/engineer-terminal-avatar.png"]').first
    expect(avatar).to_be_visible()
    assert avatar.evaluate("img => img.decode().then(() => img.naturalWidth)") == 1024
    expect(page.locator('a[href="/uploads/resume.pdf"]').first).to_be_visible()
    page.goto(base + "hobby/art/")
    cards = page.locator('[data-ep-work-item][data-work-image^="/images/emil-pixel-terminal/"]')
    assert cards.count() > 1
    preview = page.locator("[data-ep-work-preview]")
    page.keyboard.press("ArrowRight")
    expect(cards.nth(1)).to_have_attribute("aria-pressed", "true")
    expect(preview).to_have_attribute("src", cards.nth(1).get_attribute("data-work-image"))
    assert preview.evaluate("img => img.decode().then(() => img.naturalWidth > 0)")
    cards.first.tap()
    expect(cards.first).to_have_attribute("aria-pressed", "true")
    expect(preview).to_have_attribute("src", cards.first.get_attribute("data-work-image"))
    page.goto(origin + "/themes/ai-pixel-world/" + language + "ai-lab/playground/")
    expect(page.locator("[data-corpus-url]")).to_have_attribute("data-corpus-url", "/data/ai-lab/playground-corpus.json")
    assert not errors, errors
    page.close()


def check_engineering(browser, origin):
    """Exercise real fragment navigation, keyboard, touch and static fallbacks."""
    page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(origin + "/portfolio/")
    expect(page.locator("[data-portfolio='2.1']")).to_be_visible()
    assert page.locator(".pf-cover img").evaluate("img => img.naturalWidth > 0")
    links = page.locator(".pf-index a")
    assert links.count() >= 4
    for link in links.all():
        link.tap()
        expect(link).to_have_attribute("aria-current", "true")
        case = page.locator("[data-case]:visible")
        expect(case).to_have_id(link.get_attribute("href")[1:])
        expect(case.locator(".pf-flow a")).to_have_count(3)
        expect(case.locator(".pf-fork")).to_have_count(3)
        fork = case.locator(".pf-fork").nth(1)
        fork.locator("summary").press("Enter")
        expect(fork.locator("p")).to_be_visible()
        fork.locator("summary").tap()
        expect(fork.locator("p")).to_be_hidden()
        bench = case.locator(".pf-bench")
        result = bench.locator("output")
        control = bench.locator("[name=value]")
        initial = result.text_content()
        assert initial
        run = bench.get_attribute("data-run")
        if run == "rank":
            control.press("Home")
            expect(result).to_contain_text("A 排在前面")
        elif run == "stream":
            expect(result).to_contain_text("B 映射丢失")
            control.select_option("early")
            expect(result).not_to_contain_text("丢失")
        elif run == "stock":
            control.fill("Z")
            expect(control).to_have_attribute("aria-invalid", "true")
            control.fill("aab")
            expect(result).to_contain_text("库存 8")
            expect(result).to_contain_text("跳过")
        elif run == "device":
            control.select_option("132")
            expect(result).to_contain_text("整批 · 信号 9")
            expect(result).to_contain_text("电量 70")
        else:
            raise AssertionError(run)
        bench.locator("button").tap()
        expect(result).to_have_text(initial)
        choices = case.locator(".pf-choices a")
        expect(choices).to_have_count(3)
        for choice in choices.all():
            choice.press("Enter")
            trace = case.locator(".pf-trace:visible")
            expect(trace).to_have_id(choice.get_attribute("href")[1:])
            expect(trace.locator("li")).to_have_count(3)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator('.pf-index a[href="#zznursing"]').tap()
    page.locator('a[href="#zznursing--ordered"]').tap()
    page.locator('a[href="#zznursing--split"]').tap()
    page.go_back()
    expect(page.locator(".pf-trace:visible")).to_have_id("zznursing--ordered")
    page.locator(".pf-bench:visible a").tap()
    expect(page.locator("#service")).to_be_focused()
    expect(page.locator("#service tbody tr")).to_have_count(4)
    expect(page.locator("#service a[download]")).to_have_count(2)
    page.locator("#service summary").tap()
    expect(page.locator("#service li").first).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator(".lib-bottom a[href='#top']").tap()
    page.locator("[data-pf-language]").tap()
    expect(page).to_have_url(origin + "/en/portfolio/#zznursing--ordered")
    expect(page.locator(".pf-trace:visible strong")).to_contain_text("70")
    manager = page.locator("[data-theme-manager]")
    manager.locator("summary").tap()
    manager.locator('[data-theme-visit][data-theme-id="ai-pixel-world"]').first.tap()
    expect(page).to_have_url(origin + "/themes/ai-pixel-world/en/portfolio/#zznursing--ordered")
    case = page.locator("[data-case]:visible")
    expect(case.locator(".pf-note a").first).to_have_attribute("href", "/themes/ai-pixel-world/blog/agent-device-freshness/")
    case.locator(".pf-intro a").tap()
    page.locator("a[href$='portfolio/#zznursing']").first.tap()
    expect(page.locator("[data-case]:visible")).to_have_id("zznursing")
    assert not errors, errors
    page.close()
    static = browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 740})
    static.goto(origin + "/themes/engineer-terminal/termfolio/portfolio/")
    assert static.locator(".pf-trace:visible").count() >= 12
    assert static.locator(".pf-bench:visible").count() == 0
    expect(static.locator("#service .pf-download")).to_be_visible()
    static.locator(".pf-fork summary").first.click()
    expect(static.locator(".pf-fork p").first).to_be_visible()
    assert static.evaluate("document.documentElement.scrollWidth <= innerWidth")
    static.close()


def check_content(browser, origin):
    page = browser.new_page(viewport={"width": 320, "height": 740}, reduced_motion="reduce")
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
    article = "blog/ai-engineering-blog-content-system/"
    for lang in ("", "en/"):
        page.goto(origin + "/" + lang)
        page.set_viewport_size({"width": 1440, "height": 900})
        page.evaluate("document.fonts.ready")
        page.set_viewport_size({"width": 320, "height": 740})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), lang
        assert page.locator("[data-count]").evaluate_all(
            "nodes => nodes.length > 0 && nodes.every(n => n.textContent === n.dataset.count)")
        links = page.locator(".card-actions a:first-child")
        catalog = json.loads(Path("public/catalog", "en.json" if lang else "zh.json").read_text(encoding="utf8"))
        expect(links).to_have_count(len(catalog["projects"]))
        paths = links.evaluate_all("items => items.map(a => a.pathname)")
        assert paths == ["/" + lang + item["path"] for item in catalog["projects"]]
        for path in paths:
            assert path.startswith("/" + lang + "projects/")
            assert page.goto(origin + path).status == 200
            if path.rstrip("/").split("/")[-1] in {"ai-passage-creator", "agricultural-qa-agent", "ecommerce-rag-search", "zznursing"}:
                expect(page.locator("main a[href*='/blob/']").first).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
        page.goto(origin + "/themes/ai-product-studio/" + lang + article)
        toggle = page.locator("[data-aps-menu-toggle]")
        expect(toggle).to_be_in_viewport()
        toggle.click()
        expect(page.locator(".aps-mobile-link").first).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(origin + "/themes/ai-pixel-world/" + lang + article)
        expect(page.locator("[data-rich-image-figure]")).to_have_count(9)
        page.locator(".pw-lang").click()
        expect(page).to_have_url(origin + "/themes/ai-pixel-world/" + ("" if lang else "en/") + article)
    page.goto(origin + "/themes/engineer-terminal/termfolio/" + article)
    expect(page.locator("article img[src*='/images/code-hike.jpg']")).to_have_count(1)
    expect(page.locator(".post-content")).not_to_contain_text("{{<")
    page.locator("a[hreflang=en]").first.click()
    expect(page).to_have_url(origin + "/themes/engineer-terminal/termfolio/en/" + article)
    page.close()


if __name__ == "__main__":
    handler = partial(Handler, directory="public")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            chrome = pw.chromium.launch(channel="chrome")
            for prefix in ("", "en/"):
                check_player(chrome, base, prefix)
                check_shared_assets(chrome, base, prefix)
            check_engineering(chrome, base)
            check_content(chrome, base)
            chrome.close()
            print("Portfolio, translated article and on-demand playback passed")
        finally:
            server.shutdown()
