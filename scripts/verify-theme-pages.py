"""Smoke-test the actual Pages artifact after preview compaction."""
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path("public")
ORIGIN = "https://1byteone.github.io"
HOME_ANCHORS = {"hero", "projects", "skills", "experience", "blog", "contact"}
# These previews share the root catalog rather than building their own in Hugo.
SHARED_CATALOG = {"ai-lab", "termfolio", "matthewtrent"}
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
        self.artwork = set()
        self.images = set()
        self.nodes = {}
        self.current = set()
        self.reader = None
        self.classes = set()
        self.ids = set()
        self.links = set()
        file = require(path, path)
        if file.exists():
            self.feed(file.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "base" and attrs.get("href"):
            self.base = urljoin(self.base, attrs["href"])
        if "data-theme-current" in attrs:
            self.current.add(attrs["data-theme-current"])
        if tag == "body":
            self.reader = attrs.get("data-reader")
        self.classes.update(attrs.get("class", "").split())
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("href"):
            self.links.add(urljoin(self.base, attrs["href"]))
        if "data-route-node" in attrs:
            self.nodes[attrs["data-route-node"]] = urlsplit(urljoin(self.base, attrs["href"])).path
        if "data-theme-option" in attrs:
            self.options[attrs["data-theme-id"]] = attrs["data-theme-path"]
        if "data-theme-visit" in attrs:
            self.visits.add(attrs["href"])
        if "tc-preview-image" in attrs.get("class", "").split():
            self.covers.add(attrs["src"])
        if tag == "img" and attrs.get("src"):
            self.images.add(urljoin(self.base, attrs["src"]))
        if tag in ("source", "img") and (
            "/ai-minimal-tech/studio" in attrs.get("srcset", "")
            or (self.reader == "ai-pixel-world" and "srcset" in attrs)
            or "data-reader-art" in attrs
        ):
            for candidate in attrs["srcset"].split(","):
                image = candidate.strip().split()[0]
                self.artwork.add(image)
                require(image, self.path)
        if tag == "link" and attrs.get("rel") not in ("stylesheet", "icon", "preload", "modulepreload"):
            return
        for name in ("src", "poster", "href"):
            raw = attrs.get(name, "")
            if not raw or raw.startswith("#"):
                continue
            url = urlsplit(urljoin(self.base, raw))
            if url.hostname == "1byteone.github.io":
                require(url.path, self.path)


# Browsers request this fallback on pages without a theme-specific icon.
require("/favicon.ico", "site icon")

PROJECTS = {
    "ai-passage-creator": ("ai-passage-creator-demo", "comparison.webp"),
    "agricultural-qa-agent": ("agri-qa-assistant", "crop-diagnosis.webp"),
    "ecommerce-rag-search": ("mall-micro-cloud", None),
    "zznursing": ("zznursing", "device-flow.png"),
}
GITHUB = "https://github.com/1byteone/"
ARTICLE = "blog/ai-engineering-blog-content-system/"
def check_journal(home, language):
    lang = "en" if language else "zh"
    manifest = json.loads((ROOT / "journal" / f"{lang}.json").read_text(encoding="utf-8"))
    routes = {item["path"] for item in manifest}
    if not routes or len(routes) != len(manifest) or len({item["id"] for item in manifest}) != len(manifest):
        errors.append(f"{lang}: missing or duplicate journal identities")
    for theme, prefix in [("lzw-archive", home.path), *home.options.items()]:
        folder = ROOT / prefix.strip("/") / "blog"
        actual = {f"blog/{page.parent.name}/" for page in folder.glob("*/index.html")
                  if page.parent.name != "page" and 'http-equiv="refresh"' not in page.read_text(encoding="utf-8")}
        index = folder / "index.html"
        if index.is_file() and "jr-index" in index.read_text(encoding="utf-8"):
            # Check the visible static rows only. Off-page filter templates are inert.
            published = []
            for item in [index, *sorted((folder / "page").glob("*/index.html"))]:
                markup = item.read_text(encoding="utf-8").split("<template", 1)[0]
                if "jr-rows" in markup:
                    rows = markup.split("jr-rows", 1)[1]
                    published.extend(re.findall(r'<h2>\s*<a href="?([^" >]+)', rows))
            if sorted(published) != sorted(prefix + path for path in routes):
                errors.append(f"{prefix}: static pagination skipped or duplicated articles")
        if actual != routes:
            errors.append(f"{prefix}: journal mismatch {sorted(actual ^ routes)}")
        for path in sorted(routes | {"blog/"}):
            page = require(prefix + path, theme)
            if not page.is_file():
                continue
            markup = page.read_text(encoding="utf-8")
            if "<h1" not in markup or 'http-equiv="refresh"' in markup:
                errors.append(f"{page}: missing rendered article or list")
            if theme == "termfolio" and not language:
                if f"/theme-center/?read={path}" not in markup:
                    errors.append(f"{page}: missing return to theme center")
            else:
                for attr, value in [("current", theme), ("content", path)]:
                    if not re.search(rf'data-theme-{attr}="?{re.escape(value)}"?(?:\s|>)', markup):
                        errors.append(f"{page}: missing {attr}={value}")
    print(f"{lang}: checked {len(routes)} published posts in {len(home.options)} themes plus root")


pixel_nodes = None
for language in ("", "en/"):
    home = Page("/" + language)
    check_journal(home, language)
    if home.current != {"lzw-archive"}:
        errors.append(f"{home.path}: expected lzw-archive, got {home.current}")
    for slug, (repo, image) in PROJECTS.items():
        path = "/" + language + "projects/" + slug + "/"
        project = Page(path)
        if ORIGIN + path not in home.links or GITHUB + repo not in project.links:
            errors.append(f"{path}: missing case study or public repository link")
        source_url = re.escape(GITHUB + repo + "/blob/") + r"[0-9a-f]{40}/"
        if not any(re.match(source_url, link) for link in project.links):
            errors.append(f"{path}: expected a source link pinned to a commit")
        if image and f"{ORIGIN}/projects/{slug}/images/{image}" not in project.images:
            errors.append(f"{path}: missing case study image {image}")
        if slug == "ai-passage-creator" and GITHUB + slug + "-ui-comparison" not in project.links:
            errors.append(f"{path}: missing UI comparison")
    article = Page("/" + language + ARTICLE)
    if len([url for url in article.images if url.endswith(".jpg") and ARTICLE in url]) < 9:
        errors.append(f"{article.path}: missing gallery references")
    missing = HOME_ANCHORS - home.ids
    if missing:
        errors.append(f"{home.path}: missing home anchors {sorted(missing)}")
    if len(home.options) < 21:
        errors.append(f"{home.path}: only {len(home.options)} themes")
    if home.options.get("lzw-archive") != "/themes/lzw-archive/" + language:
        errors.append(f"{home.path}: incorrect personal archive route")
    if home.options.get("ai-lab") != "/" + language + "ai-lab/":
        errors.append(f"{home.path}: incorrect lab route")
    tech = "/themes/ai-minimal-tech/" + language
    if home.options.get("ai-minimal-tech") != tech:
        errors.append(f"{home.path}: incorrect minimal tech route")
    for suffix in ("", "blog/", "blog/rag-basic-pipeline/", "projects/", "projects/ecommerce-rag-search/", "404.html"):
        page = Page(tech + suffix)
        if not suffix and len(page.artwork) != 4:
            errors.append(f"{page.path}: expected two sizes of day and night artwork")
        if page.current != {"ai-minimal-tech"} or page.reader != "ai-minimal-tech" or ORIGIN + tech not in page.links:
            errors.append(f"{page.path}: incorrect minimal tech template or home link")
    editorial = "/themes/ai-editorial/" + language
    if home.options.get("ai-editorial") != editorial:
        errors.append(f"{home.path}: incorrect editorial route")
    for suffix, marker in (
        ("", "ed-cover"), ("blog/", "ed-index"), ("projects/", "ed-index"),
        ("tags/", "ed-index"), ("tags/rag/", "ed-index"), ("404.html", "ed-error"),
        ("blog/rag-production-architecture/", "ed-article"),
        ("projects/ecommerce-rag-search/", "ed-article"),
    ):
        page = Page(editorial + suffix)
        if page.current != {"ai-editorial"} or page.reader != "ai-editorial" or marker not in page.classes:
            errors.append(f"{page.path}: incorrect editorial template")
        if ORIGIN + editorial not in page.links:
            errors.append(f"{page.path}: missing return to issue")
        if suffix == "tags/rag/" and (
            ORIGIN + editorial + "blog/rag-production-architecture/" not in page.links
            or any(link.startswith(ORIGIN + editorial + "ai-lab/") for link in page.links)
        ):
            errors.append(f"{page.path}: incorrect editorial tag entries")
        if not suffix and (len(page.artwork) != 8 or "ed-features" not in page.classes):
            errors.append(f"{page.path}: expected cover and three features in two sizes")
    studio = "/themes/ai-product-studio/" + language
    for suffix, target in [
        ("blog/", "blog/page/2/"), ("blog/page/2/", "blog/"), ("tags/", "tags/rag/"),
        ("tags/rag/", "blog/rag-production-architecture/"), ("404.html", "projects/"),
    ]:
        page = Page(studio + suffix)
        if page.current != {"ai-product-studio"} or "aps-catalog" not in page.classes:
            errors.append(f"{page.path}: incorrect studio template")
        if ORIGIN + studio not in page.links or ORIGIN + studio + target not in page.links:
            errors.append(f"{page.path}: missing studio return or content link")
    pixel = "/themes/ai-pixel-world/" + language
    if home.options.get("ai-pixel-world") != pixel:
        errors.append(f"{home.path}: incorrect Pixel Lab route")
    desk = Page(pixel)
    lab_ids = {"pw-corpus", "isles", "lab", "query", "limit", "pw-router", "pw-coding", "topics-heading"}
    if not {"retrieval", "pw-examples", "pw-evidence", "pw-context"} <= desk.ids:
        errors.append(f"{pixel}: missing retrieval comparison. Regenerate data/pixel_similarity.json from this build.")
    if len(desk.artwork) != 18 or not lab_ids <= desk.ids:
        errors.append(f"{pixel}: expected day/night workstation, map, three scenes, two project illustrations and lab tools")
    if len(desk.nodes) != 12 or (pixel_nodes is not None and set(desk.nodes) != pixel_nodes):
        errors.append(f"{pixel}: expected the same twelve learning nodes in both languages")
    pixel_nodes = set(desk.nodes)
    paths = {pixel: "pw-desk", pixel + "404.html": "pw-error"}
    for section in ("blog/", "projects/", "tags/", "tags/rag/"):
        paths[pixel + section] = "pw-index"
    for slug, link in desk.nodes.items():
        if link not in (pixel + "blog/" + slug + "/", pixel + "projects/" + slug + "/"):
            errors.append(f"{pixel}: wrong learning node URL for {slug}")
        paths[link] = "pw-checkpoint"
    for path, marker in paths.items():
        page = Page(path)
        if page.current != {"ai-pixel-world"} or page.reader != "ai-pixel-world" or marker not in page.classes:
            errors.append(f"{path}: incorrect Pixel Lab template")
        if ORIGIN + pixel not in page.links:
            errors.append(f"{path}: missing return to Pixel Lab")
        if path.endswith("tags/rag/") and any(link.startswith(ORIGIN + pixel + "ai-lab/") for link in page.links):
            errors.append(f"{path}: duplicate lab tag entries")
    centers = ["/" + language + "theme-center/"]
    # Derive expected catalogs from registered routes. A directory scan alone
    # would silently skip a preview if its entire catalog failed to build.
    for theme, route in home.options.items():
        preview = Page(route)
        if theme == "ai-lab" and preview.current != {theme}:
            errors.append(f"{route}: wrong theme for saved preferences")
        if theme in SHARED_CATALOG:
            continue
        centers.append(route + "theme-center/")
        blog = Page(route + "blog/")
        if ORIGIN + route not in blog.links:
            errors.append(f"{blog.path}: missing return link to {route}")
    shared_covers = None
    for path in centers:
        catalog = Page(path)
        if shared_covers is None:
            shared_covers = catalog.covers
        if (
            catalog.visits != set(home.options.values())
            or len(catalog.covers) != len(home.options)
            or catalog.covers != shared_covers
        ):
            errors.append(f"{path}: mismatched catalog routes or covers")
    print(f"{home.path}: checked {len(home.options)} previews and {len(centers)} catalogs")

mirror = "/themes/matthewtrent/"
for entry in (mirror, mirror + "en/"):
    index = require(entry, mirror)
    if index.is_file() and 'bannerImgUrl:"https://raw.githubusercontent.com/' in index.read_text(encoding="utf-8"):
        errors.append(f"{entry}: external thumbnail in mirror data")
for asset in ("resume-yang-jinsong.html", "media/gallery-thumb/img-5592.jpg",
              "media/blog-library/article-covers/agriculture-rag.jpg",
              "media/blog-library/article-covers/fastapi-ai-streaming.jpg",
              "media/blog-library/article-covers/java-high-concurrency.jpg",
              "media/blog-library/article-covers/rag-basic-pipeline.jpg"):
    require(mirror + asset, mirror)
for file in ("index.original.html", "index.test-hydrate.html"):
    if (ROOT / mirror[1:] / file).exists():
        errors.append("Unexpected mirror snapshot " + file)
# A path boundary distinguishes the inaccessible repository from its public
# -demo and -ui-comparison siblings, including minified, unquoted hrefs.
private_repo = re.compile(rb'github\.com/1byteone/ai-passage-creator(?:\.git)?(?=[/?#\s"\x27<>]|$)', re.I)
for page in ROOT.rglob("*.html"):
    markup = page.read_bytes()
    if re.search(rb"/projects/(?:ai-passage-creator|zznursing)/featured\.", markup):
        errors.append(f"{page}: concept art contains simulated product metrics")
    if private_repo.search(markup):
        errors.append(f"{page}: private project URL")
    if re.search(rb'href=["\x27]?/en/themes/', markup):
        errors.append(f"{page}: language before preview prefix")
if errors:
    raise SystemExit("\n".join(sorted(set(errors))[:50]))
