"""Check the public theme switcher in Chrome against a Pages build or the live site."""
import argparse
import json
import re
import time
from pathlib import Path
from runpy import run_path

from playwright.sync_api import expect, sync_playwright

open_theme_center = run_path(str(Path(__file__).with_name("check-journal.py")))["open_theme_center"]
SIZES = [(390, 844), (320, 600), (664, 524), (768, 1024), (1440, 900)]
ARTICLE = "blog/ai-engineering-blog-content-system/"
TERMFOLIO = "/themes/engineer-terminal/termfolio/"


def viewport(page, size):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.evaluate("async () => { for (let i=0; i<3; i++) await new Promise(requestAnimationFrame) }")


def panels(page, origin, out):
    results = []
    for lang in ("", "en/"):
        root = "/" + lang
        page.goto(origin + root + "library/")
        paths = page.locator("[data-theme-option]").evaluate_all("els => els.map(e => e.dataset.themePath)")
        assert paths and len(set(paths)) == len(paths)
        for prefix in [root, *paths]:
            assert page.goto(origin + prefix + "library/").ok
            page.locator("[data-theme-manager] summary").first.tap()
            page.locator("#projects").evaluate("el => el.scrollIntoView({block:'start'})")
            for width, height in SIZES:
                viewport(page, (width, height))
                result = page.locator(".theme-manager-panel").first.evaluate("""el => {
                    const link = el.querySelector('.theme-manager-center-link')
                    const r = el.getBoundingClientRect(), a = link.getBoundingClientRect()
                    return {left:r.left, right:r.right, top:r.top, bottom:r.bottom,
                        hit:link.contains(document.elementFromPoint(a.x+a.width/2, a.y+a.height/2)),
                        documentWidth:document.documentElement.scrollWidth}
                }""")
                result.update(path=prefix + "library/", width=width, height=height)
                results.append(result)
                assert result["hit"] and 0 <= result["left"] < result["right"] <= width, result
                assert 0 <= result["top"] < result["bottom"] <= height and result["documentWidth"] <= width, result
                if width == 390 and prefix.startswith(TERMFOLIO):
                    page.screenshot(path=out / f"termfolio-menu-{lang[:2] or 'zh'}.png")
            page.keyboard.press("Escape")
            viewport(page, SIZES[0])
    (out / "panels.json").write_text(json.dumps(results, indent=2), encoding="utf8")
    print(f"{len(results)} menu checks passed", flush=True)


def previews(page, origin, out):
    for lang in ("", "en/"):
        page.goto(origin + TERMFOLIO + lang + "library/#projects", wait_until="commit")
        manager = page.locator("[data-theme-manager]").first
        manager.locator("summary").tap()
        start = time.monotonic()
        cards = open_theme_center(page, manager, origin + "/" + lang + "theme-center/", "library/", "#projects")
        paths = manager.locator("[data-theme-option]").evaluate_all("els => els.map(e => e.dataset.themePath)")
        links = cards.evaluate_all("els => els.map(e => e.href)")
        assert sorted(links) == sorted([origin + p + "library/#projects" for p in paths] * 2)
        print(f"{lang or 'zh'} {len(links)} reading links ready in {time.monotonic()-start:.2f}s", flush=True)
        images = page.locator("img.tc-preview-image")
        expect(images).to_have_count(len(paths))
        search = page.locator("[data-theme-search]")
        search.fill("matthew")
        match = page.locator('.tc-preview-real[data-theme-id="matthewtrent"] img')
        expect(match).to_be_visible()
        match.scroll_into_view_if_needed()
        page.wait_for_function("img => img.naturalWidth > 0", arg=match.element_handle())
        search.fill("")
        for i in range(images.count()):
            images.nth(i).scroll_into_view_if_needed()
        page.wait_for_function("[...document.querySelectorAll('.tc-preview-image')].every(i => i.naturalWidth > 0)",
                               timeout=60000)
        expect(page.locator("[data-preview-error]")).to_have_count(0)
        page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        page.screenshot(path=out / f"center-{lang[:2] or 'zh'}.png")
        print(f"Loaded {images.count()} previews", flush=True)


def termfolio_remount(page):
    # A streamed Next.js response can leave a hidden copy ahead of the active
    # article until just after the client-side reading link mounts.
    page.evaluate("""() => {
        document.dispatchEvent(new Event("reading:unmount"))
        window.scrollTo({top: 0, behavior: "instant"})
        const stale = document.querySelector("main:not([hidden] *)").cloneNode(true)
        stale.hidden = true
        document.body.prepend(stale)
        document.dispatchEvent(new Event("reading:mount"))
        stale.remove()
    }""")
    button = page.locator("[data-continue-reading]")
    expect(button).to_have_count(1)
    expect(button).to_be_in_viewport()
    expect(button).to_have_attribute("href", re.compile(ARTICLE + r"#resume=3\."))
    print("Termfolio resumed the active article with a hidden duplicate present", flush=True)


def reading(page, origin, out):
    page.goto(origin + "/" + ARTICLE + "#resume=3.150.300")
    for theme in ("termfolio", "ai-pixel-world"):
        page.locator("[data-continue-reading]").tap()
        link = page.locator(f'.tc-preview-link[data-theme-id="{theme}"]')
        expect(link).to_have_attribute("href", re.compile(ARTICLE + r"#resume=3\."))
        link.tap()
        page.wait_for_url("**/" + ARTICLE + "#resume=3.*", wait_until="domcontentloaded")
        expect(page.locator("[data-continue-reading]")).to_be_in_viewport()
        page.evaluate("document.fonts.ready")
        page.screenshot(path=out / f"reader-{theme}.png")
    page.goto(origin + TERMFOLIO + "blog/")
    page.locator("#search-posts").fill("RAG")
    page.locator("main a.group:has(h2)").first.tap()
    expect(page.locator("[data-reading-center]")).to_have_attribute("data-reading-center", ARTICLE)
    page.locator(".post-content h2").nth(2).evaluate("el => el.scrollIntoView({behavior:'instant'})")
    expect(page.locator("[data-continue-reading]")).to_be_visible()
    page.go_back()
    expect(page.locator("#search-posts")).to_have_value("RAG")
    expect(page.locator("[data-continue-reading]")).to_have_count(0)
    print("Reading across themes with images and Next.js history passed", flush=True)
    page.goto(origin + TERMFOLIO + ARTICLE + "#resume=3.150.300")
    expect(page.locator("[data-continue-reading]")).to_be_in_viewport()
    termfolio_remount(page)


def layouts(page, origin, out):
    for lang in ("", "en/"):
        for theme in ("oil", "cyberpunk2077"):
            oil = theme == "oil"
            page.goto(origin + "/themes/" + theme + "/" + lang + ("" if oil else ARTICLE),
                      wait_until="domcontentloaded")
            page.evaluate("document.fonts.ready")
            if oil:
                page.locator("[data-theme-manager] summary").first.tap()
            target = page.locator(".theme-manager-panel" if oil else ".cp77-article-content").first
            for width, height in SIZES:
                viewport(page, (width, height))
                box = target.bounding_box()
                assert page.evaluate("document.documentElement.scrollWidth") <= width, page.url
                assert box and 0 <= box["x"] and box["x"] + box["width"] <= width + 0.25, box
                if oil:
                    assert 0 <= box["y"] and box["y"] + box["height"] <= height + 0.25, box
                elif width < 1000:
                    assert box["width"] > width * 0.84, box
                if width == 390:
                    page.screenshot(path=out / f"{theme}-{lang[:2] or 'zh'}.png")
            viewport(page, SIZES[0])
    print("Oil and Cyberpunk layouts passed at five widths in both languages", flush=True)


def mirror(browser, origin, out, errors):
    for lang in ("", "en/", None):
        page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True,
                                reduced_motion="reduce", java_script_enabled=lang is not None)
        page.on("pageerror", lambda error: errors.append([page.url, str(error)]))
        # The unrelated gallery is large. Keep article covers and all same-site scripts.
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/")
                   and (r.request.resource_type not in ("image", "media") or "article-covers" in r.request.url)
                   else r.abort())
        page.add_init_script("addEventListener('mirror-hydrated', () => window.mirrorReady = true)")
        page.goto(origin + "/themes/matthewtrent/" + (lang or ""), wait_until="domcontentloaded")
        if lang is None:
            expect(page.locator("[data-home-highlights] [data-latest]").first).to_be_visible()
        else:
            page.wait_for_function("window.mirrorReady", timeout=16000)
            feed = page.locator('[aria-labelledby="blog"] [data-home-highlights]')
            expect(feed).to_have_attribute("lang", "en" if lang else "zh")
            page.evaluate("document.fonts.ready")
            feed.evaluate("el => el.scrollIntoView({block:'center', behavior:'instant'})")
            # Cover thumbnails are in the original post list, a sibling of the text-only feed.
            covers = page.locator('[aria-labelledby="blog"] img[src*="article-covers/"]')
            expect(covers.first).to_be_in_viewport()
            decoded = covers.evaluate_all("""async images => {
                const visible = images.filter(img => {
                    const r = img.getBoundingClientRect()
                    return img.checkVisibility({opacityProperty: true, visibilityProperty: true})
                        && r.width && r.height && r.top < innerHeight && r.bottom > 0
                        && r.left < innerWidth && r.right > 0
                })
                await Promise.all(visible.map(img => img.decode()))
                return visible.length
            }""")
            assert decoded > 0, page.url
            print(f"{lang or 'zh'} {decoded} visible covers decoded", flush=True)
            page.screenshot(path=out / f"mirror-{lang[:2] or 'zh'}.png")
            for expected in (("zh", "en") if lang else ("en", "zh")):
                page.locator(".mirror-language-toggle").first.evaluate("el => el.click()")
                expect(feed).to_have_attribute("lang", expected)
            link = feed.locator("[data-latest]" if lang else "[data-project-pick]").first
            href = link.get_attribute("href")
            link.tap()
            expect(page).to_have_url(origin + href)
            expect(page.locator("main h1")).to_be_visible()
        page.close()
    print("Mirror languages, shared links and no-script fallback passed", flush=True)


def check(browser, origin, out):
    errors = []
    page = browser.new_page(viewport={"width": 390, "height": 844}, reduced_motion="reduce", has_touch=True)
    page.set_default_timeout(15000)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/")
               and r.request.resource_type != "media" else r.abort())
    page.on("pageerror", lambda error: errors.append([page.url, str(error)]))
    try:
        previews(page, origin, out)
        panels(page, origin, out)
        layouts(page, origin, out)
        reading(page, origin, out)
        assert not errors, errors
    except Exception:
        print("Failed at", page.url, errors, flush=True)
        page.screenshot(path=out / "failure.png")
        raise
    finally:
        page.close()
    mirror(browser, origin, out, errors)
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome")
        try:
            check(chrome, args.origin.rstrip("/"), args.out)
        finally:
            chrome.close()
