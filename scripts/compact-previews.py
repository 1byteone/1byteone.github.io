"""Share identical media, fonts and common JS bundles across Hugo previews."""
import filecmp
import re
import shutil
from pathlib import Path

PUBLIC = Path("public").resolve()
THEMES = PUBLIC / "themes"
SHARED = ("media", "blog", "en/blog", "projects", "en/projects", "images/theme-center",
          "images/ai-lab", "images/emil-pixel-terminal", "assets")
IMAGES = {".png", ".webp", ".jpg", ".jpeg", ".svg", ".gif", ".avif", ".webm", ".mp4"}
TEXT = {".html", ".xml", ".json", ".css", ".js", ".txt"}

# These standalone files ship with every Hugo build. Keep each theme's own
# URLs and the shared runtime loaders (theme-manager, pixel-retrieval, etc.).
THEME_FILES = {
    "alxian": ("alxian-theme", "alxian-pages"),
    "bloggpt": ("bloggpt-theme", "bloggpt-ui-lab"),
    "oil": ("oil-theme", "oil-content"),
    "cyberpunk2077": ("cyberpunk2077",),
    "engineer-terminal": ("engineer-terminal",),
    "astro-tui-portfolio": ("astro-tui",),
    "emil-pixel-terminal": ("emil-pixel-terminal", "emil-work-gallery"),
    "ai-product-studio": ("ai-product-studio", "linear-contract"),
    "ai-lab": ("ai-lab",),
}


def identical(preview, relative):
    original, local = PUBLIC / relative, preview / relative
    return (original.is_file() and local.is_file() and not local.is_symlink()
            and filecmp.cmp(original, local, shallow=False))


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
    for name in ("images/engineer-terminal-avatar.png", "images/ai-lab-mark.svg",
                 "uploads/resume.pdf", "data/ai-lab/playground-corpus.json"):
        bundles.append({Path(name)})
    for owner, names in THEME_FILES.items():
        if preview.name != owner:
            for name in names:
                bundles.append({Path(f"js/{name}.js")})
                # Keep stylesheets with relative font or cursor dependencies
                # until their individual URLs have been resolved below.
                if name not in {"emil-pixel-terminal", "ai-product-studio"}:
                    bundles.append({Path(f"css/{name}.css")})
    for font in (PUBLIC / "fonts").rglob("*"):
        if font.suffix in {".woff2", ".ttf"}:
            bundles.append({font.relative_to(PUBLIC)})
    shared = set()
    for paths in bundles:
        if all(identical(preview, p) for p in paths):
            shared.update("/" + p.as_posix() for p in paths)
    return shared


def compact(preview, previews):
    if not preview.resolve().is_relative_to(THEMES) or not (preview / "index.html").is_file():
        raise ValueError(preview)
    # This directory contains the research capture, not the rendered studio.
    if (preview / "linear-mirror").is_dir():
        shutil.rmtree(preview / "linear-mirror")
    shared = shared_assets(preview)
    # The music player builds cover names at runtime. Its directory and
    # data-asset-root must move together, including files absent from the HTML.
    dynamic = "assets/alxian"
    player = {p.relative_to(preview) for p in (preview / dynamic).rglob("*") if p.is_file()}
    aliases = set()
    if player and all(identical(preview, p) for p in player):
        shared.update("/" + p.as_posix() for p in player)
        aliases.add("/" + dynamic + "/")
    for directory in SHARED:
        for path in (preview / directory).rglob("*"):
            if path.suffix.lower() not in IMAGES or not path.is_file():
                continue
            rel = path.relative_to(preview)
            if rel not in player and identical(preview, rel):
                shared.add("/" + rel.as_posix())
    prefix = "/" + preview.relative_to(PUBLIC).as_posix()
    pattern = re.compile(re.escape(prefix) + r"""(/(?:en/)?(?:media|blog|projects|images|assets|uploads|data|js|css|fonts)/[^"'\s<>?#)]+)""")
    relative_asset = re.compile(r"""\.\.(/(?:fonts|images/emil-pixel-terminal)/[^"'\s<>?#)]+)""")

    def rewrite(match):
        url = match[1]
        if "&" in url and url.partition("&")[0] in shared:
            return url
        if url.endswith(",") and url[:-1] in shared:
            return url
        return url if url in shared or url in aliases else match[0]

    saved = sum((preview / url[1:]).stat().st_size for url in shared)
    for page in preview.rglob("*"):
        if page.suffix not in TEXT or not page.is_file():
            continue
        if any(preview / parent in previews for parent in page.relative_to(preview).parents if parent.parts):
            continue
        if "/" + page.relative_to(preview).as_posix() in shared:
            continue
        text = page.read_text(encoding="utf-8")
        updated = pattern.sub(rewrite, text)
        if page.parent == preview / "css" and page.suffix == ".css":
            updated = relative_asset.sub(rewrite, updated)
        if text != updated:
            page.write_text(updated, encoding="utf-8")
    for url in shared:
        (preview / url[1:]).unlink()
    return len(shared), saved


if __name__ == "__main__":
    # Identify Hugo builds by their bilingual theme center, never by searching
    # for arbitrary nested directories called "assets".
    previews = {p.parent.parent for p in THEMES.glob("**/theme-center/index.html")
                if p.parent.parent.name != "en"}
    if not previews:
        raise SystemExit("No Hugo previews found")
    totals = [compact(preview, previews) for preview in sorted(previews)]
    print(f"Shared assets: {sum(n for n, _ in totals)} identical files, "
          f"{sum(size for _, size in totals)} bytes across {len(previews)} previews")
