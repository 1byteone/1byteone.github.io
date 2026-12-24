"""Run against a served site root, e.g. python check-case-drills.py http://localhost:8080."""
import sys
from playwright.sync_api import sync_playwright

root = sys.argv[1].rstrip("/")
pixel = root + "/themes/ai-pixel-world/"
terminal = root + "/themes/engineer-terminal/termfolio/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(has_touch=True, reduced_motion="reduce")
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    for lang in ("", "en/"):
        assert page.goto(pixel + lang, wait_until="domcontentloaded").status == 200
        assert page.locator(".pw-trial").count() == 12
        for width in (320, 390, 768, 1440):
            page.set_viewport_size({"width": width, "height": 844})
            for case in page.locator(".pw-drill").all():
                case.locator(":scope > summary").press("Enter")
                for trial in case.locator(".pw-trial").all():
                    trial.locator(":scope > summary").tap()
                    expected = trial.locator("strong").text_content()
                    for button in trial.locator("button").all():
                        button.evaluate("b => b.click()")
                        assert button.get_attribute("aria-pressed") == "true"
                        assert trial.locator(".pw-answer").get_attribute("open") is not None
                        match = "Matches" if lang else "与记录一致"
                        assert (match in trial.locator('[role=status]').inner_text()) == (expected == button.text_content())
                    assert trial.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
                    trial.locator(":scope > summary").press("Enter")
                case.locator(":scope > summary").press("Enter")
            print("Pixel", lang, width, flush=True)
    plain = browser.new_page(java_script_enabled=False)
    plain.goto(pixel, wait_until="domcontentloaded")
    for selector in (".pw-drill", ".pw-trial", ".pw-answer"):
        plain.locator(selector + " > summary").first.click()
    assert plain.locator(".pw-answer strong").first.is_visible()
    assert page.goto(terminal, wait_until="domcontentloaded").status == 200
    prompt = page.locator("input[placeholder*=Agnes]").first
    panel = page.locator('section[aria-label="工程回放"]')

    def command(value):
        prompt.fill(value)
        prompt.press("Enter")

    command("/cases 0")
    page.get_by_text("用法 /cases", exact=False).first.wait_for()
    command("/cases 2 1")
    assert "B 映射丢失" in panel.inner_text()
    records = page.request.get(root + "/catalog/cases.json").json()
    assert len(records) == 4
    for width in (320, 390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 844})
        buttons = panel.locator("button[aria-pressed]")
        for i, record in enumerate(records):
            buttons.nth(i).tap()
            for j, trace in enumerate(record["traces"]):
                buttons.nth(j + 4).tap()
                assert trace["result"] in panel.locator("strong").inner_text()
                assert panel.locator("a").first.get_attribute("href").endswith(record["slug"] + "--" + record["scenes"][j])
                assert panel.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
        print("Termfolio", width, flush=True)
    panel.get_by_text("收起").click()
    assert not panel.count()
    command("/help")
    page.get_by_text("/cases 2 1 ·", exact=False).first.click()
    panel.wait_for()
    assert not errors, errors
    browser.close()
