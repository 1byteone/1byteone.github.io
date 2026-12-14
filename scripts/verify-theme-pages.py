"""Smoke-test the actual Pages artifact after preview compaction."""
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path("public")
ORIGIN = "https://1byteone.github.io"
errors = []


def require(url, context):
    path = unquote(urlsplit(url).path)
    file = ROOT / path.lstrip("/")
    if file.is_dir():
        file /= "index.html"
    if not file.is_file() or not file.stat().st_size:
        errors.append(f"{context}: missing {url}")
    return file


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.base = ORIGIN + path
        self.options = {}
        self.visits = set()
        self.covers = set()
        file = require(path, path)
        if file.exists():
            self.feed(file.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "base" and attrs.get("href"):
            self.base = urljoin(self.base, attrs["href"])
        if "data-theme-option" in attrs:
            self.options[attrs["data-theme-id"]] = attrs["data-theme-path"]
        if "data-theme-visit" in attrs:
            self.visits.add(attrs["href"])
        if "tc-preview-image" in attrs.get("class", "").split():
            self.covers.add(attrs["src"])
        if tag == "link" and attrs.get("rel") not in ("stylesheet", "icon", "preload", "modulepreload"):
            return
        for name in ("src", "poster", "href"):
            raw = attrs.get(name, "")
            if not raw or raw.startswith("#"):
                continue
            url = urlsplit(urljoin(self.base, raw))
            if url.hostname == "1byteone.github.io":
                require(url.path, self.path)


for language in ("", "en/"):
    home = Page("/" + language)
    if len(home.options) < 18:
        errors.append(f"{home.path}: only {len(home.options)} themes")
    if home.options.get("ai-lab") != "/" + language + "ai-lab/":
        errors.append(f"{home.path}: incorrect lab route")
    for route in home.options.values():
        Page(route)
    centers = ["/" + language + "theme-center/"]
    for folder in ROOT.glob("themes/**/theme-center/index.html"):
        if folder.parent.parent.name == "en":
            continue
        prefix = "/" + folder.parent.parent.relative_to(ROOT).as_posix() + "/" + language
        centers.append(prefix + "theme-center/")
        Page(prefix + "blog/")
    for path in centers:
        catalog = Page(path)
        if catalog.visits != set(home.options.values()) or len(catalog.covers) != len(home.options):
            errors.append(f"{path}: mismatched catalog routes or covers")
    print(f"{home.path}: checked {len(home.options)} previews and {len(centers)} catalogs")

mirror = "/themes/matthewtrent/"
for asset in ("resume-yang-jinsong.html", "media/gallery-thumb/img-5592.jpg"):
    require(mirror + asset, mirror)
for file in ("index.original.html", "index.test-hydrate.html"):
    if (ROOT / mirror[1:] / file).exists():
        errors.append("Unexpected mirror snapshot " + file)
for page in ROOT.glob("themes/**/*.html"):
    if re.search(rb'href=["\x27]?/en/themes/', page.read_bytes()):
        errors.append(f"{page}: language before preview prefix")
if errors:
    raise SystemExit("\n".join(sorted(set(errors))[:50]))
