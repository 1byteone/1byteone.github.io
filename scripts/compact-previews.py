"""Share identical media, fonts and common JS bundles across Hugo previews."""
import filecmp
import re
import shutil
from pathlib import Path

PUBLIC = Path("public").resolve()
THEMES = PUBLIC / "themes"
SHARED = ("media", "blog", "en/blog", "projects", "en/projects", "images/theme-center")
IMAGES = {".png", ".webp", ".jpg", ".jpeg", ".svg", ".gif", ".avif", ".webm", ".mp4"}
TEXT = {".html", ".xml", ".json", ".css", ".js", ".txt"}


def shared_assets(preview):
    # Relative ES imports must follow the entry point. Keep the whole local
    # module graph if even one module differs, is missing or is theme-specific.
    lab = {p.relative_to(PUBLIC) for p in (PUBLIC / "js/agent-lab").glob("*.js")}
    local_lab = {p.relative_to(preview) for p in (preview / "js/agent-lab").glob("*.js")}
    viewer = {Path("js/emil-cape-viewer.js"), Path("js/vendor/three.module.min.js"),
              Path("js/vendor/three.core.min.js")}
    bundles = [viewer, {Path("css/agent-lab.css")}, {Path("css/portfolio.css"), Path("js/portfolio.js")},
               {Path("media/portfolio/replay.py.txt"), Path("media/portfolio/EmitterOrderTest.java.txt")},
               {Path("media/portfolio/evidence.json"), Path("media/portfolio/portfolio-service.zip")}]
    if lab == local_lab and Path("js/agent-lab/ui.js") in lab:
        bundles.append(lab)
    for font in (PUBLIC / "fonts/ai-product-studio").glob("*"):
        if font.suffix in {".woff2", ".ttf"}:
            bundles.append({font.relative_to(PUBLIC)})
    shared = set()
    for paths in bundles:
        if all((PUBLIC / p).is_file() and (preview / p).is_file()
               and filecmp.cmp(PUBLIC / p, preview / p, shallow=False) for p in paths):
            shared.update("/" + p.as_posix() for p in paths)
    return shared


def compact(preview):
    if not preview.resolve().is_relative_to(THEMES) or not (preview / "index.html").is_file():
        raise ValueError(preview)
    # This directory contains the research capture, not the rendered studio.
    if (preview / "linear-mirror").is_dir():
        shutil.rmtree(preview / "linear-mirror")
    shared = shared_assets(preview)
    for directory in SHARED:
        for path in (preview / directory).rglob("*"):
            if path.suffix.lower() not in IMAGES or not path.is_file():
                continue
            rel = path.relative_to(preview)
            original = PUBLIC / rel
            if original.is_file() and filecmp.cmp(original, path, shallow=False):
                shared.add("/" + rel.as_posix())
    for directory, owner in [("assets", "alxian"), ("images/emil-pixel-terminal", "emil-pixel-terminal")]:
        if preview.name != owner and (preview / directory).is_dir():
            shutil.rmtree(preview / directory)
    # Relative cursor URLs in the shared Emil stylesheet resolve from /css/.
    css = preview / "css/emil-pixel-terminal.css"
    if css.exists() and preview.name != "emil-pixel-terminal":
        css.write_text(css.read_text(encoding="utf-8").replace("../images/emil-pixel-terminal/", "/images/emil-pixel-terminal/"), encoding="utf-8")
    prefix = "/" + preview.relative_to(PUBLIC).as_posix()
    pattern = re.compile(re.escape(prefix) + r"""(/(?:en/)?(?:media|blog|projects|images|js|css|fonts)/[^"'\s<>?#)]+)""")
    relative_font = re.compile(r"""\.\.(/fonts/ai-product-studio/[^"'\s<>?#)]+)""")
    for page in preview.rglob("*"):
        if page.suffix not in TEXT or not page.is_file():
            continue
        if any(preview / parent in previews for parent in page.relative_to(preview).parents if parent.parts):
            continue
        text = page.read_text(encoding="utf-8")
        updated = pattern.sub(lambda m: m[1] if m[1] in shared else m[0], text)
        if page.parent == preview / "css" and page.suffix == ".css":
            updated = relative_font.sub(lambda m: m[1] if m[1] in shared else m[0], updated)
        if text != updated:
            page.write_text(updated, encoding="utf-8")
    for url in shared:
        (preview / url[1:]).unlink()


if __name__ == "__main__":
    # Identify Hugo builds by their bilingual theme center, never by searching
    # for arbitrary nested directories called "assets".
    previews = {p.parent.parent for p in THEMES.glob("**/theme-center/index.html")
                if p.parent.parent.name != "en"}
    if not previews:
        raise SystemExit("No Hugo previews found")
    for preview in sorted(previews):
        compact(preview)
