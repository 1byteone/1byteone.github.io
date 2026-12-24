"""Check the generated theme/search bundles against a Pages build or live site."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def directory(page):
    return page.locator("[data-theme-manager]").first.locator("[data-theme-option]").evaluate_all(
        "rows => rows.map(row => ({...row.dataset}))"
    )


def check(page, origin, lang):
    def visit(path):
        response = page.goto(origin + path, wait_until="domcontentloaded")
        assert response.status == 200, (path, response.status)

    visit("/" + lang)
    options = directory(page)
    assert len(options) == 17 and len({entry["themeId"] for entry in options}) == len(options)
    visit("/" + lang + "blog/ai-engineering-blog-content-system/")
    assert directory(page) == options
    panel = page.locator("[data-theme-manager]").first
    panel.locator("summary").click()
    panel.locator("[data-theme-quick-search]").fill("pixel")
    star = panel.locator('[data-theme-favorite][data-theme-id="ai-pixel-world"]')
    star.click()
    expect(star).to_have_attribute("aria-pressed", "true")
    expect(star).to_be_focused()
    star.click()
    expect(star).to_have_attribute("aria-pressed", "false")
    page.keyboard.press("Escape")

    for prefix, kind, trigger, field, results in (
        ("/themes/engineer-terminal/", "terminal", None, "[data-palette-input]", "[data-palette-results] a"),
        ("/themes/ai-product-studio/", "studio", None, "[data-aps-search-input]",
         "[data-aps-search-results] a"),
        ("/", "lab", "[data-lab-search-open]", "[data-lab-global-search]", "[data-lab-search-results] a"),
        ("/themes/ai-pixel-world/", "lab", "[data-lab-search-open]", "[data-lab-global-search]",
         "[data-lab-search-results] a"),
    ):
        base = prefix + lang
        visit(base + {"terminal": "tags/ai/", "studio": "", "lab": "ai-lab/"}[kind])
        assert directory(page) == options, page.url
        if trigger:
            page.locator(trigger).first.click()
        else:
            page.keyboard.press("Control+k")
        query = page.locator(field)
        expect(query).to_be_visible()
        query.fill("missing__record_529")
        links = page.locator(results)
        expect(links).to_have_count(0)
        query.fill("RAG")
        expect(links.first).to_be_visible()
        paths = links.evaluate_all("rows => rows.map(a => a.pathname)")
        assert all(path.startswith(base) for path in paths), paths
        if kind == "lab":
            assert base + "ai-lab/benchmarks/evaluation-protocol/" in paths, paths
        assert page.request.get(origin + paths[0]).status == 200, paths[0]
        query.press("Escape")
        expect(query).to_be_hidden()
        print(page.url, len(paths), "results in the expected language and theme", flush=True)


def run(origin):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
            page.set_default_timeout(15000)
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/")
                       and r.request.resource_type not in ("media", "image") else r.abort())
            errors = []
            page.on("pageerror", lambda exc: errors.append([page.url, str(exc)]))
            for lang in ("", "en/"):
                check(page, origin, lang)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin")
    args = parser.parse_args()
    if args.origin:
        run(args.origin.rstrip("/"))
    else:
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory="public")) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                run(f"http://127.0.0.1:{server.server_port}")
            finally:
                server.shutdown()
