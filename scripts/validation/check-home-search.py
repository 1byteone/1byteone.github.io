"""Check the real generated index in the document language used by visitors."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(browser, origin):
    for prefix in ("/", "/en/"):
        page = browser.new_page()
        page.route("**/*", lambda route: route.continue_() if route.request.resource_type == "document"
                   or route.request.url.startswith(origin + "/pagefind/") else route.abort())
        assert page.goto(origin + prefix, wait_until="domcontentloaded").status == 200
        lang = page.locator("html").get_attribute("lang")
        result = page.evaluate("""async () => {
            const engine = await import('/pagefind/pagefind.js');
            const matches = await engine.search('RAG');
            return matches.results.length;
        }""")
        assert result > 1, (prefix, lang, result)
        assert page.goto(origin + prefix + "blog/", wait_until="domcontentloaded").status == 200
        assert page.locator("html").get_attribute("lang") == lang, (prefix, lang)
        print(prefix, lang, result, "RAG matches")
        page.close()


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
