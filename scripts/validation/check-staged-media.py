"""Verify runtime assets next to the reviewed design sources."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(browser, root, shots):
    for lang in ("", "en/"):
        for width, height in ((1440, 900), (390, 844)):
            mobile = width < 760
            page = browser.new_page(viewport={"width": width, "height": height}, has_touch=mobile,
                                    reduced_motion="reduce" if mobile else "no-preference")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("response", lambda r: errors.append((r.url, r.status))
                    if r.url.startswith(root + "/") and r.status >= 400 else None)
            home = root + "/themes/cyberpunk2077/" + lang
            assert page.goto(home).status == 200
            poster = page.locator(".cp77-hero-poster img")
            assert poster.evaluate("img => img.decode().then(() => img.naturalWidth > 0)")
            expected = "hero-mobile.webp" if mobile else "hero-desktop.webp"
            assert poster.evaluate("img => img.currentSrc").endswith(expected)
            video = page.locator("[data-cp77-hero-video]")
            if mobile:
                assert video.evaluate("v => v.paused")
            else:
                page.wait_for_function("document.querySelector('[data-cp77-hero-video]').videoWidth > 0")
            if shots:
                page.screenshot(path=shots / f"cyber-{lang[:2] or 'zh'}-{width}.png")
            page.keyboard.press("Control+k")
            field = page.locator("[data-cp77-search]")
            expect(field).to_be_focused()
            field.fill("RAG")
            expect(page.locator(".cp77-command-result").first).to_be_visible()
            field.press("Escape")
            expect(field).to_be_hidden()
            assert page.locator(".cp77-cover img").count() > 0
            assert page.locator(".cp77-cover img").evaluate_all("""async images => {
                for (const image of images) {image.loading = 'eager'; await image.decode()}
                return images.every(image => image.naturalWidth > 0)
            }""")
            assert page.goto(home + "hobby/").status == 200
            links = page.locator("a[download]").evaluate_all("rows => rows.map(a => a.href)")
            assert len(set(links)) == 8
            assert all(url.startswith(root + "/media/cyberpunk2077/ui/") for url in links)
            assert page.evaluate("""async urls => {
                const images = await Promise.all(urls.map(async url => {
                    const img = new Image(); img.src = url; await img.decode(); return img.naturalWidth
                }))
                return images.every(w => w > 0)
            }""", links)
            assert not errors, errors
            page.close()
            print(f"Checked {home} at {width}px including {len(links)} gallery downloads")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin")
    parser.add_argument("--shots", type=Path)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory="public")) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                chrome = pw.chromium.launch(channel="chrome")
                check(chrome, args.origin or f"http://127.0.0.1:{server.server_port}", args.shots)
                chrome.close()
        finally:
            server.shutdown()
