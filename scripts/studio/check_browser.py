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


def check(browser, origin, repo, remote, report, full, shared=False):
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

    if shared:
        check_shared(visit, capture, repo, remote, full)
        assert not errors, errors
        return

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


def check_shared(visit, capture, repo, remote, full):
    """Exercise public record forms without ever contacting a real Git remote."""
    assert Path(git(repo, "remote", "get-url", "--push", "--all", "origin")).resolve() == remote.resolve()
    for w, h in [(1440, 900), (768, 1024), (664, 524), (390, 844)]:
        page = visit(w, h)
        page.click("[data-tab=navigation]")
        page.click("#rows button")
        rows = page.locator("#navRows li")
        expect(rows).to_have_count(5)
        move = rows.nth(1).locator(".up")
        if w < 900:
            move.tap()
        else:
            move.press("Enter")
        expect(rows.first).to_have_attribute("data-key", "labs")
        expect(rows.first.locator(".up")).to_be_disabled()
        expect(rows.first.locator(".down")).to_be_focused()
        capture(page, f"navigation-{w}")
        page.once("dialog", lambda dialog: dialog.accept())
        page.click("#back")
        page.click("[data-tab=profile]")
        page.click("#rows button")
        expect(page.locator("#recordFields [name]")).to_have_count(11)
        capture(page, f"profile-{w}")
        page.click("#back")
        page.click("[data-tab=resources]")
        page.click("#rows button[title*='resources/github']")
        expect(page.locator("#recordFields [name=url]")).to_have_count(0)
        capture(page, f"linked-{w}")
        page.close()
        print(f"Shared layout, keyboard/touch {w} × {h} OK", flush=True)

    page = visit(1440, 900)
    site = repo / "data/site.yaml"
    initial = site.read_bytes()

    def select(tab, term=""):
        page.click(f"[data-tab={tab}]")
        page.fill("#search", term)
        page.click("#rows button")

    def save():
        page.keyboard.press("Control+s")
        expect(page.locator("#saved")).to_contain_text("已保存", timeout=15000)

    def preview(selector, mark, name, language=None):
        if not page.is_visible("#preview"):
            page.click("#showTheme")
        theme = page.locator("#theme")
        expect(theme).to_be_enabled(timeout=390000)
        if language and theme.input_value() != language:
            theme.select_option(language)
            expect(theme).to_be_enabled(timeout=390000)
        assert not page.is_visible("#previewState"), page.inner_text("#previewState")
        frame = page.frame_locator("#frame")
        expect(frame.locator("a[href],script")).to_have_count(0)
        target = frame.locator(selector)
        expect(target).to_contain_text(mark)
        target.scroll_into_view_if_needed()
        capture(page, name)
        print(name, "OK", flush=True)

    select("navigation")
    page.click("#navRows li:nth-child(2) .up")
    page.fill("#navRows li:first-child [name=zh]", "实验工作台")
    page.fill("#navRows li:first-child [name=en]", "Experiments QA")
    save()
    if full:
        preview(".lib-nav a:first-child", "实验工作台", "navigation-preview")
        page.keyboard.press("Escape")
    page.click("#back")
    select("profile")
    page.fill("#recordFields [name=bio]", "隔离资料测试")
    page.fill("#recordFields [name=bio_en]", "Isolated profile QA")
    save()
    if full:
        preview("#studio-focus", "隔离资料测试", "profile-zh")
        preview("#studio-focus", "Isolated profile QA", "profile-en", "en")
        page.click("#preview [data-close]")
    page.click("#publish")
    expect(page.locator("#files")).to_have_text("data/site.yaml")
    expect(page.locator("#changes ins")).to_have_count(2)
    expect(page.locator("#changes")).not_to_contain_text("实验工作台")
    capture(page, "review")
    assert site.read_bytes() == initial
    if full:
        page.click("#confirm")
        expect(page.locator("#result")).to_be_visible(timeout=210000)
        expect(page.locator("#published")).to_contain_text("本地已同步")
        assert git(remote, "diff", "--name-only", "main^", "main") == "data/site.yaml"
        assert "隔离资料测试" in site.read_text("utf8") and "实验工作台" not in site.read_text("utf8")
        page.click("#result [data-close]")
        print("Isolated profile published without navigation OK", flush=True)
    else:
        page.click("#release [data-close]")
        page.click("#back")
    select("navigation")
    expect(page.locator("#navRows li:first-child [name=zh]")).to_have_value("实验工作台")
    expect(page.locator("#warning")).to_be_hidden()
    page.click("#back")

    page.click("[data-tab=resources]")
    page.click("#create")
    expect(page.locator("#lang")).to_be_disabled()
    page.fill("#slug", "qa-source")
    page.click("#newForm .primary")
    for name, value in dict(title="参考资料测试", title_en="QA resource", type="手册", type_en="Manual",
                            description="隔离资源", description_en="Fixture", url="https://example.org/").items():
        page.fill(f"#recordFields [name={name}]", value)
    capture(page, "resource")
    save()
    if full:
        preview("#studio-focus", "参考资料测试", "resource-preview")
        page.click("#preview [data-close]")
    page.check("#recordFields [name=draft]")
    save()
    page.click("#back")
    page.click("[data-language=en]")
    select("resources", "QA resource")
    expect(page.locator("#recordFields [name=draft]")).to_be_checked()
    page.uncheck("#recordFields [name=draft]")
    save()
    page.click("#back")
    select("demos", "pixel-agent")
    page.fill("#recordFields [name=en]", "Agent QA")
    save()
    capture(page, "demo")
    if full:
        preview("#studio-focus", "Agent QA", "demo-preview")
        page.click("#preview [data-close]")
    page.click("#back")
    page.click("[data-language=zh]")
    if full:
        select("labs", "RES-2026-001")
        preview(".al-metadata", "RES-2026-001", "research-preview")
        page.click("#preview [data-close]")
        page.click("#back")
    select("labs", "retrieval-evaluation-plan")
    page.click("#settings")
    expect(page.locator("#filePath")).to_contain_text("retrieval-evaluation-plan.md")
    page.select_option("#labStatus", "running")
    page.click("#addMetric")
    page.fill("#metrics [name=name]", "MRR")
    page.fill("#metrics [name=value]", "0.83")
    capture(page, "lab-settings")
    page.click("#options .primary")
    if full:
        page.click("#body")
        page.keyboard.press("Control+End")
        page.click("#images")
        expect(page.locator("#file")).to_be_enabled()
        page.set_input_files("#file", ROOT / "assets/ai-pixel-world/owl.png")
        page.fill("#alt", "实验记录插图")
        page.click("#insert")
        page.locator("#markdown img").last.evaluate("img => img.decode()")
    save()
    if full:
        preview(".al-metadata", "0.83", "lab-preview")
        frame = page.frame_locator("#frame")
        illustration = frame.get_by_alt_text("实验记录插图")
        illustration.scroll_into_view_if_needed()
        illustration.evaluate("img => img.decode()")
        assert illustration.evaluate("img => img.naturalWidth > 0")
        capture(page, "lab-image")
        page.click("#preview [data-close]")
    page.click("#publish")
    expect(page.locator("#files li")).to_have_count(2 if full else 1)
    if full:
        expect(page.locator("#files")).to_contain_text("/retrieval-evaluation-plan/images/studio-")
    expect(page.locator("#files")).to_contain_text("retrieval-evaluation-plan.md")
    page.click("#release [data-close]")
    page.click("#settings")
    page.click("#translate")
    expect(page.locator("#path")).to_contain_text("en/ai-lab/experiments/retrieval-evaluation-plan")
    page.close()
    print("Shared drafts, editing, review and translation OK", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--shared", action="store_true", help="Run the shared data and AI Lab workflow")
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
                check(browser, admin.origin, repo, remote, args.report, args.full, args.shared)
            finally:
                browser.close()
                admin.shutdown()


if __name__ == "__main__":
    main()
