"""Run Chrome against an isolated Hugo site and a disposable local Git remote."""
import argparse
import os
import shutil
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from publishing import git
from server import servers
from test_studio import ROOT, KEY, init_fixture


def check(browser, origin, repo, remote, report, full):
    errors = []

    def visit(w, h):
        page = browser.new_page(viewport=dict(width=w, height=h), has_touch=w < 900)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        page.goto(origin)
        page.wait_for_selector("#rows button")
        return page

    def capture(page, name):
        page.evaluate("() => document.fonts.ready")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        if report:
            page.screenshot(path=report / (name + ".png"))

    for w, h in [(1440, 900), (768, 1024), (664, 524), (390, 844)]:
        page = visit(w, h)
        capture(page, f"library-{w}")
        page.click("#next")
        expect(page.locator("#pages")).to_contain_text("2 /")
        page.click("#prev")
        page.click("[data-language=en]")
        page.fill("#search", "ai-passage-creator")
        expect(page.locator("#rows button")).to_have_count(1)
        page.click("[data-language=zh]")
        page.fill("#search", "ai-engineering-blog-content-system")
        row = page.locator("#rows button").first
        row.tap() if w < 900 else row.click()
        page.wait_for_selector("#body")
        if w > 720:
            page.wait_for_selector("#markdown p")
        capture(page, f"editor-{w}")
        page.click("#settings")
        page.keyboard.press("Escape")
        page.click("#body")
        page.keyboard.press("End")
        page.keyboard.type("edited")
        page.once("dialog", lambda dialog: dialog.dismiss())
        page.click("#back")
        expect(page.locator("#editor")).to_be_visible()
        page.close()
        print(f"{w} × {h} OK", flush=True)

    page = visit(1440, 900)
    assert page.request.post(origin + "/api/library", data={}).status == 403
    page.click("#create")
    page.fill("#slug", KEY.split("/")[-1])
    page.click("#newForm .primary")
    page.fill("#title", "从工具调用到结果验证")
    page.fill("#summary", "记录一次 Agent 工具调用的最小实验。")
    page.fill("#body", "## 实验设计\n\n验证工具输入与输出。\n\n[文档](https://example.org)")
    page.click("#images")
    expect(page.locator("#file")).to_be_enabled()
    page.set_input_files("#file", ROOT / "assets/ai-pixel-world/owl.png")
    page.fill("#alt", "工作室像素猫头鹰")
    page.wait_for_selector("#thumbs img")
    capture(page, "media")
    page.click("#insert")
    page.keyboard.press("Control+s")
    expect(page.locator("#saved")).to_contain_text("已保存")
    page.locator("#markdown img").evaluate("img => img.decode()")
    page.click("#settings")
    page.click("#translate")
    expect(page.locator("#path")).to_contain_text("en/blog/")
    page.click("#back")
    page.click("[data-language=zh]")
    page.click("[data-tab=drafts]")
    page.fill("#search", KEY)
    page.click("#rows button")
    expect(page.locator("#title")).to_have_value("从工具调用到结果验证")
    assert not (repo / "content" / KEY).exists()

    def preview(themes):
        if not page.is_visible("#preview"):
            page.click("#showTheme")
        selector = page.locator("#theme")
        expect(selector).to_be_enabled(timeout=170000)
        for theme in themes:
            if selector.input_value() != theme:
                selector.select_option(theme)
                expect(selector).to_be_enabled(timeout=170000)
            assert not page.is_visible("#previewState"), page.inner_text("#previewState")
            frame = page.frame_locator("#frame")
            expect(frame.locator("script, a[href]")).to_have_count(0)
            expect(frame.locator("body")).to_contain_text("验证工具输入与输出")
            img = frame.get_by_alt_text("工作室像素猫头鹰")
            expect(img).to_be_visible()
            img.scroll_into_view_if_needed()
            img.evaluate("img => img.decode()")
            assert img.evaluate("img => img.naturalWidth") > 0
            assert frame.locator("body").evaluate("el => el.ownerDocument.styleSheets.length") > 0
            frame.locator("body").evaluate("async () => {await document.fonts.ready; window.scrollTo(0,0)}")
            capture(page, "preview-" + theme)
            print(theme, "OK", flush=True)
        page.click("#device [data-width=mobile]")
        assert page.locator("#frame").evaluate("el => el.clientWidth") == 390
        capture(page, "mobile-" + themes[-1])
        page.click("#preview [data-close]")

    themes = ["lzw-archive", "ai-pixel-world", "ai-lab"]
    if full:
        page.click("#showTheme")
        expect(page.locator("#theme")).to_be_enabled(timeout=170000)
        expect(page.locator("#theme option[value=termfolio]")).to_be_disabled()
        themes = page.locator("#theme option:enabled").evaluate_all("opts => opts.map(o => o.value)")
    preview(themes)
    page.click("#publish")
    expect(page.locator("#files li")).to_have_count(2)
    capture(page, "release")
    assert Path(git(repo, "remote", "get-url", "--push", "--all", "origin")).resolve() == remote.resolve()
    page.click("#confirm")
    expect(page.locator("#result")).to_be_visible(timeout=170000)
    assert git(repo, "rev-parse", "HEAD") == git(remote, "rev-parse", "main")
    paths = git(remote, "diff", "--name-only", "main^", "main").splitlines()
    assert len(paths) == 2 and all(p.startswith("content/" + KEY + "/") for p in paths), paths
    print("Offline publication OK", paths, flush=True)
    page.click("#result [data-close]")
    if full:
        page.click("[data-tab=all]")
        page.fill("#search", "ai-passage-creator")
        page.click("#rows button")
        page.click("#settings")
        expect(page.locator("#tech_stack")).to_have_value("Spring Boot 3, Spring AI Alibaba, MyBatis Flex, Redis, SSE, ThreadPoolTaskExecutor, Pexels")
        page.keyboard.press("Escape")
        page.fill("#body", "验证工具输入与输出")
        page.click("#images")
        page.locator("#thumbs button[data-name*='studio-']").first.click()
        page.fill("#alt", "工作室像素猫头鹰")
        page.click("#insert")
        preview(["termfolio"])
        page.once("dialog", lambda dialog: dialog.accept())
        page.click("#back")
        page.click("#create")
        page.select_option("#lang", "en")
        page.fill("#slug", "studio-test")
        page.click("#newForm .primary")
        page.fill("#title", "Tool checks")
        page.fill("#body", "验证工具输入与输出")
        page.click("#images")
        page.click("#thumbs button")
        page.fill("#alt", "工作室像素猫头鹰")
        page.click("#insert")
        preview(["termfolio"])
    page.close()
    assert not errors, errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    if args.report:
        args.report.mkdir(parents=True, exist_ok=True)
    os.environ["PATH"] = str(ROOT / "node_modules/.bin") + os.pathsep + os.environ["PATH"]
    with tempfile.TemporaryDirectory(prefix="studio-qa-") as temp:
        repo, remote = Path(temp) / "repo", Path(temp) / "test.git"
        repo.mkdir()
        for name in ("content", "config", "assets", "static", "layouts", "data", "i18n"):
            shutil.copytree(ROOT / name, repo / name)
        for name in ("go.mod", "go.sum", "hugoblox.yaml", "package.json", "package-lock.json"):
            shutil.copy(ROOT / name, repo / name)
        init_fixture(repo, remote)
        with servers(repo) as admin, sync_playwright() as pw:
            threading.Thread(target=admin.serve_forever, daemon=True).start()
            browser = pw.chromium.launch(channel="chrome")
            try:
                check(browser, admin.origin, repo, remote, args.report, args.full)
            finally:
                browser.close()
                admin.shutdown()


if __name__ == "__main__":
    main()
