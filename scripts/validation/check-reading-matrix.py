"""Verify every registered theme in a browser against a built or deployed journal."""
import argparse
import json
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from runpy import run_path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

Quiet = run_path(str(Path(__file__).with_name("check-journal.py")))["Quiet"]
ARTICLE = "blog/ai-engineering-blog-content-system/"


def visit(page, url):
    response = page.goto(url, wait_until="domcontentloaded")
    assert response.status == 200, (url, response.status)


def width(page):
    return page.evaluate("document.documentElement.scrollWidth")


def home(page, origin, prefix, latest):
    visit(page, origin + prefix)
    feed = page.locator("[data-home-highlights]").first
    if "matthewtrent" in prefix:
        page.wait_for_function("window.mirrorReady")
        expect(page.locator('[aria-labelledby="blog"] [data-home-highlights]')).to_be_visible()
    elif "emil-pixel-terminal" in prefix:
        page.locator('[popovertarget="ep-updates"]').tap()
    elif "termfolio" not in prefix:
        if "bloggpt" in prefix and page.locator("[data-sidebar-toggle]:visible").count():
            page.locator("[data-sidebar-toggle]:visible").first.tap()
        page.locator("[data-theme-manager] summary:visible").first.tap()
    expect(feed).to_be_visible()
    posts = feed.locator("[data-latest]")
    projects = feed.locator("[data-project-pick]")
    expect(posts).to_have_count(len(latest))
    expect(projects.first).to_be_visible()
    assert posts.evaluate_all("a => a.map(n => n.pathname)") == [prefix + path for path in latest]
    assert all(path.startswith(prefix + "projects/") for path in projects.evaluate_all("a => a.map(n => n.pathname)"))
    for link in (posts.first, projects.first):
        link.tap(trial=True)
    return width(page)


def listing(page, origin, prefix, rows):
    visit(page, origin + prefix + "blog/?tag=RAG&page=2#q=RAG")
    expect(page.locator(".jr-query, [data-reader-search] input, #search-posts").first).to_have_value("RAG")
    expect(page.locator('main [aria-current="page"]').first).to_have_text("2")
    links = page.locator(".jr-row h2 a, [data-reader-row] a, main a.group:has(h2)")
    expect(links).to_have_count(len(rows))
    paths = links.evaluate_all("els => els.map(a => a.pathname)")
    assert paths == [prefix + path for path in rows], paths
    return width(page)


def resume(page, origin, prefix, chapter):
    visit(page, origin + prefix + ARTICLE + "#resume=3.150.300")
    button = page.locator("[data-continue-reading]")
    expect(button).to_be_in_viewport(ratio=1)
    page.wait_for_function("""expected => {
        const headings = [...document.querySelectorAll('main h2,main h3')].filter(h =>
            !h.closest('aside,nav,[data-theme-manager]') && h.getBoundingClientRect().top <= 145);
        return headings.at(-1)?.textContent.trim().startsWith(expected);
    }""", arg=chapter)
    button.tap(trial=True)
    assert page.evaluate("localStorage.getItem('ai-engineering-theme-default-v2')") is None
    return width(page)


def run(browser, origin, report):
    errors, results = [], []
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, reduced_motion="reduce")
    # The main journal smoke test covers images. Keep the full route sweep lightweight.
    ctx.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/")
              and route.request.resource_type not in ("image", "media") else route.abort())
    ctx.add_init_script("addEventListener('mirror-hydrated', () => window.mirrorReady = true)")
    ctx.set_default_timeout(16000)
    page = ctx.new_page()
    page.on("pageerror", lambda error: errors.append([page.url, str(error)[:300]]))
    for lang, root in (("zh", "/"), ("en", "/en/")):
        journal = ctx.request.get(origin + "/journal/" + lang + ".json").json()
        latest = [row["path"] for row in journal[:3]]
        rows = [row["path"] for row in journal if "rag" in [t.lower() for t in row["tags"] or []]][7:14]
        assert rows, "Select a tag with at least two pages of results"
        visit(page, origin + root + ARTICLE)
        chapter = page.locator(".jr-prose h2, .jr-prose h3").nth(2).text_content().strip()[:24]
        prefixes = [root] + page.locator("[data-theme-option]").evaluate_all("els => els.map(a => a.dataset.themePath)")
        assert len(set(prefixes)) == len(prefixes) and len(prefixes) > 1
        for prefix in prefixes:
            result = {"path": prefix, "chapter": chapter}
            results.append(result)
            for check, value in ((home, latest), (listing, rows), (resume, chapter)):
                try:
                    measured = check(page, origin, prefix, value)
                    result[check.__name__] = measured
                    assert measured <= 390, f"horizontal overflow at {measured}px"
                except Exception as exc:
                    errors.append([prefix, check.__name__, str(exc)[:300]])
                    print(errors[-1], flush=True)
            if report:
                report.write_text(json.dumps({"checks": results, "errors": errors}, ensure_ascii=False, indent=2), encoding="utf8")
        print(f"{lang} checked {len(prefixes)} homes, filtered lists and reading positions", flush=True)
    ctx.close()
    if errors:
        raise SystemExit(f"{len(errors)} failures: {errors[:5]}")
    print(f"Passed {len(results) * 3} page checks with no uncaught browser errors")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory="public")) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome")
                run(browser, args.origin or f"http://127.0.0.1:{server.server_port}", args.report)
                browser.close()
        finally:
            server.shutdown()
