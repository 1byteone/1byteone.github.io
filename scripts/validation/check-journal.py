"""Exercise static blog routes and cross-theme reading in the Pages artifact."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlsplit
import argparse
import re

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # A navigation can interrupt lazy image downloads.

    def log_message(self, *args):
        pass


def open_theme_center(page, manager, center, content, suffix=""):
    manager.locator(".theme-manager-center-link").click()
    # Wait for the destination document, not a matching link on the old page.
    page.wait_for_url(center + "?**", wait_until="domcontentloaded")
    assert parse_qs(urlsplit(page.url).query).get("read") == [content], page.url
    cards = page.locator("[data-theme-catalog] a[data-theme-visit]")
    expect(cards.first, page.url).to_have_attribute("href", re.compile(".+" + re.escape(content + suffix) + "$"))
    images = page.locator(".tc-preview-image").evaluate_all("imgs => imgs.map(img => img.loading)")
    assert images[:3] == ["eager"] * 3 and images[3:] == ["lazy"] * (len(images) - 3), images
    return cards


def check_agent_lab(page, origin):
    page.goto(origin + "/agent-lab/")
    expect(page.locator("#rag .lab-result")).to_contain_text("0.01626124")
    page.locator("#rag [name=year]").select_option("2023")
    expect(page.locator("#rag .lab-result")).to_contain_text("没有符合条件")
    page.locator("#rag [type=reset]").tap()
    expect(page.locator("#rag .lab-result tr").nth(2).locator("td").last).to_have_text("B")
    page.locator('.lab-nav a[href="#tools"]').tap()
    expect(page.locator("#tools .lab-result")).to_contain_text("0%")
    page.locator("#tools [data-all]").tap()
    expect(page.locator("#tools .lab-result h3")).to_contain_text("10 / 10")
    page.locator("#tools [name=reply]").fill("{")
    page.locator("#tools [type=submit]").tap()
    expect(page.locator("#tools .lab-result")).to_contain_text("响应 JSON 格式错误")
    page.locator('.lab-nav a[href="#agents"]').tap()
    page.locator("#agents [name=timeout]").check()
    page.locator("#agents [data-all]").tap()
    expect(page.locator("#agents .lab-result")).to_contain_text("p7、p8、p9")
    page.locator('.lab-nav a[href="#recovery"]').tap()
    for key, count in (("attempt", 2), ("stable", 1)):
        page.locator("#recovery [name=key]").select_option(key)
        page.locator("#recovery [type=submit]").tap()
        expect(page.locator("#recovery .lab-result")).to_contain_text("已宕机")
        page.locator("#recovery [type=submit]").tap()
        expect(page.locator("#recovery td")).to_have_text(["2 次", f"{count} 封", f"回执 #{count}"])
    page.locator('.lab-nav a[href="#trace"]').tap()
    page.locator("#trace [data-all]").tap()
    expect(page.locator("#trace .lab-result h3")).to_contain_text("2 / 4")
    page.locator('.lab-nav a[href="#cost"]').tap()
    expect(page.locator("#cost .lab-result h3")).to_contain_text("22.95")
    page.locator("#cost [name=rounds]").fill("1")
    expect(page.locator("#cost .lab-result")).to_contain_text("多花 2.25")
    page.locator('.lab-nav a[href="#eval"]').tap()
    expect(page.locator("#eval .lab-result h3")).to_have_text("拦截 · B 答对 7 / 8")
    page.locator("#eval tr.miss a").tap()
    expect(page.locator("#prompt [name=question]")).to_have_value("下雨后番茄怎么了")
    page.locator("#prompt [data-all]").tap()
    page.locator('#prompt .lab-result a[href="#eval"]').tap()
    expect(page.locator("#eval .lab-result h3")).to_have_text("通过 · B 答对 8 / 8")
    page.locator('.lab-nav a[href="#inference"]').tap()
    page.locator("#inference [data-import]").tap()
    page.locator("#inference [type=submit]").tap()
    expect(page.locator("#inference .lab-result")).to_contain_text("规则演练 · 诊断")
    page.locator('.lab-nav a[href="#stream"]').tap()
    page.locator("#stream [name=ending]").select_option("drop")
    page.locator("#stream [type=submit]").tap()
    expect(page.locator("#stream .lab-result")).to_contain_text("未收到完成信号")
    page.locator('.lab-nav a[href="#mcp"]').tap()
    page.locator("#mcp [data-discover]").tap()
    expect(page.locator("#mcp .lab-result")).to_contain_text("2 页 / 2 个工具")
    page.locator("#mcp [name=args]").fill('{"article_id":"12","version":4}')
    page.locator("#mcp [type=submit]").tap()
    expect(page.locator("#mcp .lab-result")).to_contain_text("正整数")
    page.locator("#mcp [name=tool]").select_option("check_weather")
    page.locator("#mcp [type=submit]").tap()
    expect(page.locator("#mcp .lab-result")).to_contain_text("降雨概率 0%")
    page.locator('.lab-nav a[href="#flow"]').tap()
    page.locator("#flow .flow-actions button").first.tap()
    page.locator("#flow [name=fault]").check()
    page.locator("#flow [data-all]").tap()
    expect(page.locator("#flow .lab-result")).to_contain_text("检查中断")
    page.locator("#flow [data-all]").tap()
    expect(page.locator("#flow .lab-result")).to_contain_text("引用记录 B")
    page.locator('.lab-nav a[href="#knowledge"]').tap()
    page.locator("#knowledge [type=submit]").tap()
    expect(page.locator("#knowledge .evidence a").first).to_have_attribute("href", "/blog/agent-empty-cursor/")
    page.locator("#knowledge [name=query]").fill("nothingmatches987")
    page.locator("#knowledge [type=submit]").tap()
    expect(page.locator("#knowledge .lab-result")).to_contain_text("没有匹配")
    page.locator("#knowledge [name=query]").fill("上下文压缩")
    page.locator("#knowledge [type=submit]").tap()
    expect(page.locator("#knowledge .evidence a").first).to_be_visible()
    # New/edited notes deliberately fall back to BM25 until the offline rebuild.
    if page.locator("#knowledge .rank-flow button").count() == 4:
        expect(page.locator("#knowledge .lab-result")).to_contain_text("自定义")
        page.locator("#knowledge [data-key=bm25]").tap()
        expect(page.locator("#knowledge [name=strategy]")).to_have_value("bm25")
        page.locator("#knowledge [data-all]").tap()
        expect(page.locator("#knowledge .ir-metrics tbody tr")).to_have_count(4)
        page.locator("#knowledge .ir-toggle button").last.tap()
        expect(page.locator("#knowledge .ir-ranks tbody tr")).to_have_count(7)
        page.locator("#knowledge .ir-ranks button").first.tap()
        expect(page.locator("#knowledge .lab-result")).to_contain_text("离线编码")
    else:
        expect(page.locator("#knowledge .lab-result")).to_contain_text("索引过期")
    page.locator("#knowledge [type=reset]").tap()
    expect(page.locator("#knowledge [name=strategy]")).to_have_value("rerank")
    page.locator('.lab-nav a[href="#compare"]').tap()
    page.locator("#compare [name=suite]").select_option("full")
    page.locator("#compare [type=submit]").tap()
    expect(page.locator("#compare .lab-result")).to_contain_text("7/8")
    page.locator('.lab-nav a[href="#dag"]').tap()
    page.locator("#dag [name=preset]").select_option("early")
    page.locator("#dag [data-node=limit]").tap()
    page.locator("#dag [data-node=filter]").tap()
    page.locator("#dag [type=submit]").tap()
    expect(page.locator("#dag .lab-result")).to_contain_text("检测到环")
    page.locator("#dag [data-edges] button").last.tap()
    page.locator("#dag [type=submit]").tap()
    expect(page.locator("#dag .lab-result")).to_contain_text("交稿引用 · B")
    page.locator('.lab-nav a[href="#monitor"]').tap()
    page.locator("#monitor [name=state]").select_option("failed")
    expect(page.locator("#monitor .run-log")).to_contain_text("DAG 画布 · 失败")
    page.locator("#monitor [data-clear]").tap()
    expect(page.locator("#monitor .lab-result")).to_contain_text("还没有运行记录")
    for scene, setting, value, expected in (
        ("memory-scope", "policy", "snapshot", "撤销后 · 平实"),
        ("cache-scope", "scope", "version", "读错 0 / 4"),
        ("fair-queue", "count", "4", "乙部少等 3 秒"),
        ("image-capacity", "slots", "3", "8、8、8 秒"),
        ("device-freshness", "strategy", "time", "6 / 6 通过"),
        ("cover-migration", "repair", "fresh", "分歧 0 份"),
        ("wasm-fuel", "count", "41", "合计 82 件"),
    ):
        page.locator(f'.lab-nav a[href="#{scene}"]').tap()
        bench = page.locator(f"#{scene}")
        control = bench.locator(f"[name={setting}]")
        if scene == "wasm-fuel":
            control.fill(value)
        else:
            control.select_option(value)
        bench.locator("[type=submit]").tap()
        expect(bench.locator(".lab-result")).to_contain_text(expected)
        bench.locator("[type=reset]").tap()
        expect(bench.locator(".lab-result")).not_to_contain_text(expected)
    page.locator('.lab-nav a[href="#recovery"]').tap()
    page.locator("[data-theme-manager] summary").tap()
    cards = open_theme_center(page, page.locator("[data-theme-manager]"), origin + "/theme-center/",
                              "agent-lab/", "#recovery")
    cards.and_(page.locator('[data-theme-id="termfolio"]')).first.tap()
    page.locator('#recovery a[href*="/blog/agent-resume-receipt/"]').tap()
    expect(page.locator("[data-continue-reading]")).to_be_attached()
    page.get_by_role("link", name="动手复现本篇实验").tap()
    expect(page).to_have_url(origin + "/themes/engineer-terminal/termfolio/agent-lab/#recovery")
    expect(page.locator("#recovery button[type=submit]")).to_be_visible()


def check_early_links(browser, origin):
    """The native links must work even if every external script is still pending."""
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.set_default_timeout(15000)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/")
               and r.request.resource_type in ("document", "stylesheet") else r.abort())
    for lang in ("", "en/"):
        root = origin + "/" + lang
        # A slow reader stylesheet must not leave a clickable link without its fragment.
        pending = []
        stylesheet = "**/css/reading-context.css"
        page.route(stylesheet, lambda route: pending.append(route), times=1)
        with page.expect_request(stylesheet):
            page.goto(origin + "/themes/engineer-terminal/termfolio/" + lang + "library/#projects", wait_until="commit")
        manager = page.locator("[data-theme-manager]").first
        try:
            manager.locator("summary").click()
            expect(manager.locator(".theme-manager-center-link")).to_have_attribute("href", re.compile("#projects$"))
            assert len(pending) == 1
        finally:
            for route in pending:
                route.continue_()
        cards = open_theme_center(page, manager, root + "theme-center/", "library/", "#projects")
        options = manager.locator("[data-theme-option]").evaluate_all("els => els.map(e => e.dataset.themePath)")
        for path, suffix in (("library/", "#projects"), ("blog/", "?tag=RAG&page=2#q=RAG"),
                             ("blog/ai-engineering-blog-content-system/", "#resume=3.150.300")):
            if path != "library/":
                page.goto(root + "theme-center/?read=" + path + suffix.replace("?", "&"))
            links = cards.evaluate_all("els => els.map(e => e.href)")
            assert sorted(links) == sorted([origin + prefix + path + suffix for prefix in options] * 2), links
    page.close()
    print("Bilingual catalog links preserve sections, filters and chapters without external scripts")


def check_library(page, origin, lang):
    root = "/" + lang
    manager = page.locator("[data-theme-manager]").first
    page.goto(origin + root + "blog/")
    manager.locator("summary").tap()
    manager.locator("[data-library-link]").tap()
    expect(page).to_have_url(origin + root + "library/")
    field = page.locator("#lookup")
    field.fill("no-match__catalog-test")
    expect(page.locator("[data-no-results]")).to_be_visible()
    expect(page.locator("[data-entry]:visible")).to_have_count(0)
    page.locator("button[type=reset]").click()
    expect(field).to_be_focused()
    expect(page.locator("#projects")).to_be_visible()
    field.fill("FastAPI LangGraph")
    case = "projects/agricultural-qa-agent/"
    link = page.locator(f'[data-entry="/{case[:-1]}"]')
    expect(link).to_be_visible()
    link.press("Enter")
    expect(page).to_have_url(origin + root + case)
    manager.locator("summary").tap()
    manager.locator('[data-theme-visit][data-theme-id="termfolio"]').first.tap()
    term = origin + "/themes/engineer-terminal/termfolio/" + lang
    expect(page).to_have_url(term + case)
    expect(page.locator("main h1")).to_be_visible()
    page.locator(".jr-back").click()
    expect(page).to_have_url(term + "library/#projects")
    expect(page.locator("#projects")).to_be_in_viewport()
    manager.locator("summary").tap()
    # Reproduce a late anchor scroll while the fixed menu is already open.
    page.locator("#projects").evaluate("el => el.scrollIntoView({ block: 'start' })")
    expect(manager.locator("summary")).not_to_be_in_viewport()
    expect(manager.locator(".theme-manager-center-link")).to_be_in_viewport(ratio=1)
    open_theme_center(page, manager, origin + root + "theme-center/", "library/", "#projects")
    for mode in ["search", "agent", "coding"]:
        page.goto(origin + root + "library/#labs")
        page.locator(f'[data-entry="demo:pixel-{mode}"]').tap()
        expect(page).to_have_url(origin + "/themes/ai-pixel-world/" + lang + f"?mode={mode}#lab")
        expect(page.locator(f'[data-mode="{mode}"]')).to_have_attribute("aria-pressed", "true")
    assert page.evaluate("localStorage.getItem('ai-engineering-theme-default-v2')") is None


def check_reading_state(page, origin, lang):
    root = origin + "/" + lang
    pixel = origin + "/themes/ai-pixel-world/" + lang
    manager = page.locator("[data-theme-manager]").first
    switch = manager.locator('[data-theme-visit][data-theme-id="ai-pixel-world"]').first
    page.goto(root + "library/")
    page.locator("#lookup").fill("FastAPI LangGraph")
    manager.locator("summary").tap()
    switch.tap()
    expect(page.locator("#lookup")).to_have_value("FastAPI LangGraph")
    assert not urlsplit(page.url).query and urlsplit(page.url).fragment == "q=FastAPI+LangGraph", page.url
    expect(page.locator('[data-entry="/projects/agricultural-qa-agent"]')).to_be_visible()
    page.locator('.lib-nav a[href*="section=projects"]').tap()
    expect(page.locator("#projects")).to_be_in_viewport()
    expect(page.locator("#lookup")).to_have_value("FastAPI LangGraph")
    manager.locator("summary").tap()
    open_theme_center(page, manager, pixel + "theme-center/", "library/", "#q=FastAPI+LangGraph&section=projects")
    page.locator('.tc-preview-link[data-theme-id="lzw-archive"]').tap()
    expect(page.locator("#lookup")).to_have_value("FastAPI LangGraph")
    expect(page.locator("#projects")).to_be_in_viewport()
    page.locator("button[type=reset]").click()
    expect(page).to_have_url(origin + "/themes/lzw-archive/" + lang + "library/")

    page.goto(root + "blog/page/2/")
    first = page.locator(".jr-row h2 a").first.inner_text()
    manager.locator("summary").tap()
    switch.tap()
    expect(page).to_have_url(pixel + "blog/?page=2")
    expect(page.locator("[data-reader-row] a").first).to_have_text(first)
    page.locator(".reading-filter select").select_option("RAG")
    page.locator("[data-reader-search] input").fill("RAG")
    manager.locator("summary").tap()
    manager.locator(".theme-manager-center-link").tap()
    target = page.locator('.tc-preview-link[data-theme-id="lzw-archive"]')
    expect(target).to_have_attribute("href", re.compile(r"blog/\?tag=RAG#q=RAG$"))
    target.tap()
    expect(page.locator(".jr-query")).to_have_value("RAG")
    expect(page.locator(".jr-filter")).to_have_value("RAG")

    article = "blog/ai-engineering-blog-content-system/"
    page.goto(root + article)
    page.locator(".jr-prose h2").nth(2).evaluate(
        "h => scrollBy({top:h.getBoundingClientRect().top-100,behavior:'instant'})")
    page.locator("[data-continue-reading]").tap()
    target = page.locator('.tc-preview-link[data-theme-id="ai-pixel-world"]')
    expect(target).to_have_attribute("href", re.compile(article + r"#resume=\d+\.\d+\.\d+$"))
    target.tap()
    page.wait_for_url(pixel + article + "#resume=*", wait_until="domcontentloaded")
    page.wait_for_function("""() => {
        const h = document.querySelectorAll('.pw-prose h2')[2];
        return h && Math.abs(h.getBoundingClientRect().top - 100) < 75;
    }""")
    assert page.evaluate("localStorage.getItem('ai-engineering-theme-default-v2')") is None


def check(browser, origin):
    check_early_links(browser, origin)
    errors = []
    # A static export can be read weeks later and outside the build timezone.
    archive = browser.new_page(timezone_id="America/Los_Angeles")
    archive.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
    archive.on("pageerror", lambda error: errors.append(str(error)))
    archive.clock.set_fixed_time("2030-01-01T01:00:00Z")
    archive.goto(origin + "/themes/engineer-terminal/termfolio/blog/#q=RAG")
    # Next can briefly keep a hidden copy while hydrating. Check the control
    # available to a reader, and ensure the duplicate is gone after mount.
    search = archive.get_by_role("searchbox", name="搜索文章", exact=True)
    expect(search).to_have_count(1)
    expect(search).to_have_value("RAG")
    archive.wait_for_load_state("networkidle")
    expect(archive.locator("#search-posts")).to_have_count(1)
    archive.close()
    assert not errors, errors
    context = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce",
                                  has_touch=True, permissions=["clipboard-read", "clipboard-write"])
    context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)

    def visit(path):
        assert page.goto(origin + path).status == 200, path
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path

    check_agent_lab(page, origin)
    visit("/agent-roadmap/")
    page.locator('.map-nav a[href="#tools"]').tap()
    expect(page.locator(".map-chapter:visible")).to_have_count(1)
    field = page.locator("#find-note")
    field.fill("no-match__guide-test")
    expect(page.locator("[data-map-empty]")).to_be_visible()
    page.locator(".map-tools button").tap()
    expect(field).to_be_focused()
    field.fill("MCP")
    expect(page.locator("#agent-mcp-arguments")).to_be_visible()
    manager = page.locator("[data-theme-manager]").first
    manager.locator("summary").tap()
    cards = open_theme_center(page, manager, origin + "/theme-center/", "agent-roadmap/", "#q=MCP&section=tools")
    cards.first.click()
    expect(page.locator("#find-note")).to_have_value("MCP")
    expect(page.locator("#tools")).to_be_visible()
    expect(page.locator("#basics")).to_be_hidden()

    # Exercise the client after Next has loaded, including the theme prefix.
    terminal = "/themes/engineer-terminal/termfolio/"
    visit(terminal + "blog/")
    page.get_by_role("link", name="Agent 工程专题").tap()
    expect(page).to_have_url(origin + terminal + "agent-roadmap/")
    page.locator("#agent-mcp-arguments a").tap()
    expect(page.locator("[data-continue-reading]")).to_be_attached()
    page.get_by_role("link", name="Agent 工程专题").tap()
    expect(page).to_have_url(origin + terminal + "agent-roadmap/#agent-mcp-arguments")
    expect(page.locator("#agent-mcp-arguments")).to_be_in_viewport()

    for lang in ("", "en/"):
        check_library(page, origin, lang)
        check_reading_state(page, origin, lang)
        article = "blog/ai-engineering-blog-content-system/"
        root = "/" + lang
        visit(root + article)
        manager = page.locator("[data-theme-manager]").first
        manager.locator("summary").tap()
        links = manager.locator("[data-theme-visit]")
        expected = manager.locator("[data-theme-option]").evaluate_all(
            "items => items.map(item => item.dataset.themePath)")
        paths = links.evaluate_all("items => items.map(link => link.pathname)")
        assert sorted(paths) == sorted(path + article for path in expected), paths
        manager.locator("[data-theme-quick-search]").fill("pixel")
        manager.locator('[data-theme-visit][data-theme-id="ai-pixel-world"]').click()
        expect(page).to_have_url(origin + "/themes/ai-pixel-world/" + lang + article)
        expect(page.locator("[data-rich-image-figure]")).to_have_count(9)
        manager.locator("summary").click()
        center = origin + "/themes/ai-pixel-world/" + lang + "theme-center/"
        cards = open_theme_center(page, manager, center, article)
        assert set(cards.evaluate_all("items => items.map(a => a.pathname)")) == {p + article for p in expected}
        visit(root + "theme-center/?read=../outside/")
        assert set(cards.evaluate_all("items => items.map(a => a.pathname)")) == set(expected)
        assert page.evaluate("localStorage.getItem('ai-engineering-theme-default-v2')") is None

        for prefix in ["/", "/themes/lzw-archive/"]:
            blog = prefix + lang + "blog/"
            visit(blog)
            rows = page.locator(".jr-row")
            assert rows.first.bounding_box()["y"] < 360
            total = page.locator(".jr-count b").inner_text()
            visit(blog + "?tag=rag")
            count = int(page.locator(".jr-count b").inner_text())
            assert count > 0
            assert rows.evaluate_all("rows => rows.every(row => JSON.parse(row.dataset.tags).some(t => t.toLowerCase()==='rag'))")
            page.locator(".jr-filter").select_option("")
            expect(page.locator(".jr-count b")).to_have_text(total)
            page.go_back()
            expect(page.locator(".jr-count b")).to_have_text(str(count))
            visit(blog + "?tag=missing-tag-for-check")
            expect(page.locator(".jr-empty")).to_be_visible()
            page.locator(".jr-empty a").click()
            expect(rows.first).to_be_visible()
            visit(blog + "?page=2")
            first = rows.first.locator("h2 a").get_attribute("href")
            visit(blog + "page/2/")
            expect(rows.first.locator("h2 a")).to_have_attribute("href", first)
            page.locator(".jr-filter").select_option("RAG")
            page.locator(".jr-filter").select_option("")
            expect(page.locator(".jr-pages a").first).to_have_attribute("aria-current", "page")
            page.go_back()
            page.go_back()
            expect(rows.first.locator("h2 a")).to_have_attribute("href", first)
            visit(prefix + lang + article)
            page.locator(".jr-toc summary").tap()
            page.locator(".jr-toc a").first.click()
            assert urlsplit(page.url).fragment
            page.locator("[data-rich-code-copy]").first.click()
            copied = page.evaluate("navigator.clipboard.readText()")
            assert "def retrieve" in copied and "&#34;" not in copied and "&gt;" not in copied
            page.locator("[data-rich-image-link]").first.click()
            expect(page.locator(".rich-lightbox")).to_be_visible()
            page.keyboard.press("Escape")
            if prefix != "/":
                visit(prefix + lang + "logs/")
                page.keyboard.press("Control+k")
                expect(page.locator("[data-palette-input]")).to_be_focused()
                page.keyboard.press("Escape")
                expect(page.locator("[data-command-palette]")).to_be_hidden()
    assert not errors, errors
    context.close()

    offline = browser.new_context(java_script_enabled=False, viewport={"width": 320, "height": 740})
    page = offline.new_page()
    for blog in ["/blog/", "/themes/lzw-archive/en/blog/"]:
        visit(blog)
        page.locator(".jr-pages a").nth(1).click()
        expect(page).to_have_url(origin + blog + "page/2/")
        expect(page.locator(".jr-row h2 a").first).to_be_visible()
    visit("/library/")
    expect(page.locator("form[role=search]")).to_be_hidden()
    page.locator(".lib-nav a[href='#resources']").click()
    expect(page.locator("#resources a").first).to_be_in_viewport()
    visit("/agent-roadmap/")
    expect(page.locator(".map-tools form")).to_be_hidden()
    page.locator('.map-nav a[href="#tools"]').click()
    expect(page.locator("#tools h2")).to_be_in_viewport()
    expect(page.locator("#agent-intake")).to_be_visible()
    offline.close()
    print("Library search, theme filters, reading position, projects, experiments, copy, keyboard, touch and static pagination passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory="public")) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome")
                check(browser, args.origin or f"http://127.0.0.1:{server.server_port}")
                browser.close()
        finally:
            server.shutdown()
