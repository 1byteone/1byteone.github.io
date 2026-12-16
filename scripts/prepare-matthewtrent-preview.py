#!/usr/bin/env python3
"""Prepare the captured Matthew Trent mirror for a Pages sub-path preview.

The capture is intentionally kept outside Hugo's static directory so it can
still be opened directly at http://127.0.0.1:8766/. CI copies it into the
generated site and rewrites root-relative URLs to the preview prefix.
"""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path


TEXT_EXTENSIONS = {
    ".css",
    ".html",
    ".js",
    ".json",
    ".svg",
    ".txt",
    ".webmanifest",
    ".xml",
}

# Only publish the personalized landing page and its runtime. Article and
# project links use the canonical Hugo pages, including in the English entry.
RUNTIME_DIRS = {"_app", "api", "media", "sfx", "songs", "fonts", "images", "cdn-cgi"}
ENTRY_FILES = {
    "index.html", "resume-yang-jinsong.html", "apple-touch-icon.png",
    "favicon.ico", "site.webmanifest", "evolution.js", "mirror-polish.js",
    "mirror-home-content.js", "mirror-radio.js", "mirror-radio.css", "mirror-language-fix.js",
}


# Keep the capture's scrollable rail and thin markers, expanding only the
# buttons around them. Scope the overrides to the mirror, outside its bundles.
PREVIEW_STYLE = """<style>
html, body { overflow-x: clip; }
.ed3-article__toc .ed3-article__toc-line {
  box-sizing: border-box;
  min-width: 24px;
  min-height: 24px;
}
.ed3-article__toc .ed3-article__toc-line:focus-visible {
  outline: 2px solid currentColor;
  outline-offset: -2px;
}
.ed3 button.ed3-link,
.ed3 button.ed3__section-tabs__tab,
.ed3 button.ed3-evo__version-label {
  min-height: 24px;
}
/* Keep the controls above the photo layer while the gallery resizes. */
.ed3 .ed3__section-tabs > button.ed3__section-tabs__tab,
.ed3 .expand-section-actions > button.ed3-link {
  position: relative;
  z-index: 12;
  min-height: 32px;
}
/* The drifting cards use layer 10 and can cross the summary on resize. */
.polaroid-life .polaroid-life__column > .polaroid-life__hero { z-index: 11 !important; }
/* A card can drift outside the clipped stage. Center it while tabbing,
   then let the gallery handle zoom and pointer dragging as usual. */
.pdrift:not(.pdrift--focused) .pdrift__card:focus-visible {
  left: 50% !important;
  top: 50% !important;
  transform: translate(-50%, -50%) !important;
  z-index: 951 !important;
  outline: 3px solid var(--ed3-ink, #202020);
  outline-offset: 3px;
  transition: none;
}
/* The capture forces all .ed3-link elements inline with !important. */
.ed3 .ed3__tldr-copy > a.ed3__tldr-text--link {
  display: inline-block !important;
  min-height: 24px;
}
</style>"""


def _path_pattern(prefix: str) -> re.Pattern[str]:
    escaped_prefix = re.escape(prefix.lstrip("/"))
    # Requiring a path separator, extension, query, fragment, or string end
    # after the first segment avoids mistaking a regex closing slash such as
    # ``/g`` for a root URL.
    return re.compile(
        rf"(?<![A-Za-z0-9+_./:-])/(?![/>])(?!{escaped_prefix})"
        rf"(?=[A-Za-z0-9_.~:-]+(?:/|[.?#]|$))"
    )


def _rewrite_js(value: str, prefix: str) -> str:
    """Rewrite URLs in JS strings while preserving regex literals/comments."""

    path_pattern = _path_pattern(prefix)
    output: list[str] = []
    index = 0
    length = len(value)
    previous_kind = "start"

    def regex_allowed() -> bool:
        return previous_kind in {
            "start",
            "(",
            "[",
            "{",
            "=",
            ":",
            ",",
            ";",
            "!",
            "&",
            "|",
            "?",
            "~",
            "^",
            ">",
            "word:return",
            "word:case",
            "word:throw",
            "word:else",
            "word:do",
            "word:typeof",
            "word:void",
            "word:delete",
            "word:yield",
            "word:await",
        }

    while index < length:
        char = value[index]
        if char in "'\"`":
            quote = char
            end = index + 1
            escaped = False
            while end < length:
                current = value[end]
                if escaped:
                    escaped = False
                elif current == "\\":
                    escaped = True
                elif current == quote:
                    end += 1
                    break
                end += 1
            literal = value[index:end]
            output.append(path_pattern.sub(prefix, literal))
            previous_kind = "string"
            index = end
            continue

        if char == "/" and index + 1 < length and value[index + 1] == "/":
            end = value.find("\n", index + 2)
            if end == -1:
                end = length
            output.append(value[index:end])
            index = end
            previous_kind = "comment"
            continue

        if char == "/" and index + 1 < length and value[index + 1] == "*":
            end = value.find("*/", index + 2)
            end = length if end == -1 else end + 2
            output.append(value[index:end])
            index = end
            previous_kind = "comment"
            continue

        if char == "/" and regex_allowed():
            end = index + 1
            in_class = False
            escaped = False
            while end < length:
                current = value[end]
                if escaped:
                    escaped = False
                elif current == "\\":
                    escaped = True
                elif current == "[":
                    in_class = True
                elif current == "]":
                    in_class = False
                elif current == "/" and not in_class:
                    end += 1
                    while end < length and value[end].isalpha():
                        end += 1
                    break
                elif current in "\r\n":
                    break
                end += 1
            output.append(value[index:end])
            index = end
            previous_kind = "regex"
            continue

        if char.isspace():
            output.append(char)
            index += 1
            continue

        if char.isalpha() or char in "_$":
            end = index + 1
            while end < length and (value[end].isalnum() or value[end] in "_$"):
                end += 1
            word = value[index:end]
            output.append(word)
            previous_kind = f"word:{word}" if word in {
                "return", "case", "throw", "else", "do", "typeof", "void", "delete", "yield", "await"
            } else "word"
            index = end
            continue

        output.append(char)
        previous_kind = char
        index += 1

    return "".join(output)


def _rewrite_css(value: str, prefix: str) -> str:
    path_pattern = _path_pattern(prefix)
    rewritten = re.sub(
        r"(\burl\(\s*)([\"']?)(/[^\"')\s]+)",
        lambda match: f"{match.group(1)}{match.group(2)}{path_pattern.sub(prefix, match.group(3))}",
        value,
        flags=re.IGNORECASE,
    )
    return re.sub(
        r"([\"'])(/[^\"']+)",
        lambda match: f"{match.group(1)}{path_pattern.sub(prefix, match.group(2))}",
        rewritten,
    )


def _rewrite_html(value: str, prefix: str) -> str:
    parts: list[str] = []
    cursor = 0
    block_pattern = re.compile(r"<(script|style)\b[^>]*>(.*?)</\1\s*>", re.IGNORECASE | re.DOTALL)
    path_pattern = _path_pattern(prefix)
    for match in block_pattern.finditer(value):
        outside = value[cursor : match.start()]
        outside = re.sub(
            r"([\"'])(/[^\"']+)",
            lambda item: f"{item.group(1)}{path_pattern.sub(prefix, item.group(2))}",
            outside,
        )
        parts.append(outside)
        block_type = match.group(1).lower()
        content = match.group(2)
        opening = match.group(0)[: match.start(2) - match.start()]
        # Script/style tags are matched as blocks, so their root-relative
        # attributes must be rewritten separately from their contents.
        opening = re.sub(
            r'(["\'])(/[^"\']+)',
            lambda item: f"{item.group(1)}{path_pattern.sub(prefix, item.group(2))}",
            opening,
        )
        parts.append(opening)
        parts.append(_rewrite_js(content, prefix) if block_type == "script" else _rewrite_css(content, prefix))
        parts.append(match.group(0)[match.end(2) - match.start() :])
        cursor = match.end()
    tail = value[cursor:]
    tail = re.sub(
        r"([\"'])(/[^\"']+)",
        lambda item: f"{item.group(1)}{path_pattern.sub(prefix, item.group(2))}",
        tail,
    )
    parts.append(tail)
    return "".join(parts)


def rewrite_root_urls(value: str, prefix: str, extension: str = "") -> str:
    """Prefix local root URLs without changing JavaScript regex literals."""

    if extension == ".js":
        return _rewrite_js(value, prefix)
    if extension == ".css":
        return _rewrite_css(value, prefix)
    if extension == ".html":
        return _rewrite_html(value, prefix)
    path_pattern = _path_pattern(prefix)
    return re.sub(
        r"([\"'`])(/[^\"'`]+)",
        lambda match: f"{match.group(1)}{path_pattern.sub(prefix, match.group(2))}",
        value,
    )


def copy_preview(source: Path, destination: Path, prefix: str) -> int:
    if not source.is_dir():
        raise FileNotFoundError(f"Mirror source does not exist: {source}")
    if not prefix.startswith("/") or not prefix.endswith("/"):
        raise ValueError("prefix must start and end with '/'")

    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    copied = 0

    for item in source.rglob("*"):
        relative = item.relative_to(source)
        target = destination / relative

        if relative.parts[0] not in RUNTIME_DIRS and relative.as_posix() not in ENTRY_FILES:
            continue
        if relative.parts[:3] == ("media", "external", "raw.githubusercontent.com"):
            continue

        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue

        target.parent.mkdir(parents=True, exist_ok=True)
        if item.suffix.lower() in TEXT_EXTENSIONS:
            text = item.read_text(encoding="utf-8", errors="surrogateescape")
            text = rewrite_root_urls(text, prefix, item.suffix.lower())
            if relative.as_posix() in ENTRY_FILES:
                text = text.replace('href="#about"', 'href="#main-content"').replace('href="#writing"', 'href="#blog"')
                text = text.replace(prefix + "projects/", "/projects/")
                text = text.replace(prefix + "rss.xml", "/index.xml")
            if relative.name == "index.html":
                text = text.replace("<head>", "<head>" + PREVIEW_STYLE, 1)
                # Hydration can recreate thumbnails after the mirror has
                # personalized the DOM. Use the local artwork in its data too.
                covers = {
                    "libs.jpg": "agriculture-rag",
                    "pi2.JPG": "fastapi-ai-streaming",
                    "brain.jpg": "java-high-concurrency",
                }
                text = re.sub(
                    r'bannerImgUrl:"https://raw\.githubusercontent\.com/mattrltrent/random_assets/[^"]*/([^/"]+)"',
                    lambda m: f'bannerImgUrl:"{prefix}media/blog-library/article-covers/{covers.get(m[1], "rag-basic-pipeline")}.jpg"',
                    text,
                )
            if item.suffix == ".js":
                text = text.replace("Matthew Trent | Software Engineer | Portfolio & Blog", "Jinsong Yang · AI and Backend Engineering")
                text = text.replace(
                    "Matthew Trent is a software engineer in San Francisco and founding member of technical staff at Sorce (YC F25). Projects, experience, and technical writing.",
                    "Jinsong Yang builds AI applications and Java backend systems in Nanchang, China.",
                )
                text = text.replace(prefix + "__data.json", "/__data.json")
                text = re.sub(re.escape(prefix) + r"""api/spotify/now-playing(?=["'?`])""", prefix + "api/spotify/now-playing/index.json", text)
                # The capture ships thumbnails only. Expanded photos use the same files.
                text = text.replace(prefix + "media/gallery/", prefix + "media/gallery-thumb/")
            target.write_text(text, encoding="utf-8")
        else:
            shutil.copy2(item, target)
        copied += 1

    # Keep the theme-center English preview URL valid without copying the
    # capture's separate English export (which only contains redirects and
    # several dozen megabytes of duplicate routes). The mirror's own language
    # switch remains available because this entry starts it in English.
    root_index = destination / "index.html"
    english_index = destination / "en" / "index.html"
    english_index.parent.mkdir(parents=True, exist_ok=True)
    english = root_index.read_text(encoding="utf-8")
    english = english.replace('<base href="./"/>', '', 1)
    english = english.replace('<html lang="zh-CN"', '<html lang="en"', 1)
    english = english.replace(
        "<head>",
        f'<head><base href="{prefix}">' + "<script>try{localStorage.setItem('mirror-language','en')}catch(_){}</script>",
        1,
    )
    english = english.replace("<title>杨劲松 · AI 应用与后端工程</title>", "<title>Jinsong Yang · AI and Backend Engineering</title>")
    english = english.replace('href="#', 'href="' + prefix + 'en/#')
    english = english.replace(f'href="{prefix}blog/', f'href="{prefix}en/blog/').replace('href="/projects/', 'href="/en/projects/')
    english_index.write_text(english, encoding="utf-8")
    # The captured runtime can replace the entire body during hydration.
    # Keep a static fallback, then mount the same feed below the blog heading.
    for language, page in [("zh", root_index), ("en", english_index)]:
        fragment = destination.parent.parent / "catalog" / f"mirror-{language}.html"
        if fragment.is_file():
            digest = fragment.read_text(encoding="utf-8")
            assets = (
                '<link rel="stylesheet" href="/css/theme-manager.css">'
                '<noscript><style>html.mirror-pending body { visibility: visible !important }</style></noscript>'
                '<script defer src="/js/mirror-highlights.js"></script>'
            )
            html = page.read_text(encoding="utf-8").replace("</head>", assets + "</head>", 1)
            html = html.replace("</body>", digest + "</body>", 1)
            page.write_text(html, encoding="utf-8")
    copied += 1

    # The capture includes an offline stream payload, not a live Spotify API.
    player = destination / "api/spotify/now-playing"
    if (player / "stream").is_file():
        shutil.copyfile(player / "stream", player / "index.json")
    # Keep already shared preview links usable without publishing stale captures.
    for route in ["projects"]:
        for page in (source / route).glob("*/index.html"):
            if page.parent.name == "a":
                continue
            path = f"{route}/{page.parent.name}"
            if (destination.parent.parent / path / "index.html").is_file():
                write_redirect(destination / path, "/" + path + "/")
        write_redirect(destination / route, "/" + route + "/")
    return copied


def write_redirect(folder: Path, path: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(
        f'<!doctype html><html lang="zh"><meta charset="utf-8"><title>杨劲松</title>'
        f'<meta http-equiv="refresh" content="0;url={path}"><a href="{path}">继续阅读</a></html>',
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--prefix", default="/themes/matthewtrent/")
    args = parser.parse_args()

    copied = copy_preview(args.source, args.destination, args.prefix)
    print(f"Prepared Matthew Trent preview: {copied} files -> {args.destination}")


if __name__ == "__main__":
    main()
