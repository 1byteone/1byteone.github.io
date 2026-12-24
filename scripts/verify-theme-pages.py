"""Smoke-test the actual Pages artifact after preview compaction."""
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import yaml

SOURCE = Path(__file__).resolve().parents[1]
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
        self.entries = []
        self.library = None
        self.resource_ids = set()
        self.library_link = None
        self.latest = []
        self.featured = []
        self.originals = []
        self.classes = set()
        self.ids = set()
        self.links = set()
        self.guide_notes = []
        self.sections = []
        self.benches = {}
        file = require(path, path)
        if file.exists():
            self.feed(file.read_text(encoding="utf-8"))

    def handle_endtag(self, tag):
        if tag == "section" and self.sections:
            self.sections.pop()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "base" and attrs.get("href"):
            self.base = urljoin(self.base, attrs["href"])
        if "data-theme-current" in attrs:
            self.current.add(attrs["data-theme-current"])
        if "data-entry" in attrs:
            self.entries.append((attrs["data-entry"], attrs.get("href")))
        if "data-resource-id" in attrs:
            self.resource_ids.add(attrs["data-resource-id"])
        if "data-library-link" in attrs:
            self.library_link = attrs["href"]
        for key, collection in [("data-latest", self.latest), ("data-project-pick", self.featured),
                                ("data-original", self.originals)]:
            if key in attrs:
                collection.append(attrs["href"])
        if tag == "body":
            self.library = attrs.get("data-library")
            self.reader = attrs.get("data-reader")
        self.classes.update(attrs.get("class", "").split())
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "section":
            self.sections.append(attrs.get("id"))
            if "bench" in attrs.get("class", "").split():
                if attrs.get("id") in self.benches:
                    errors.append(f"{self.path}: duplicate experiment {attrs.get('id')}")
                self.benches[attrs.get("id")] = set()
        if tag == "a" and attrs.get("href"):
            link = urljoin(self.base, attrs["href"])
            self.links.add(link)
            if self.sections and self.sections[0] in self.benches:
                self.benches[self.sections[0]].add(link)
        if tag == "li" and attrs.get("id", "").startswith("agent-"):
            self.guide_notes.append((self.sections[-1] if self.sections else None, attrs["id"]))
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
        for name in ("src", "poster", "href", "data-work-image", "data-texture", "data-corpus-url"):
            raw = attrs.get(name, "")
            if not raw or raw.startswith("#"):
                continue
            url = urlsplit(urljoin(self.base, raw))
            if url.hostname == "1byteone.github.io":
                require(url.path, self.path)


# Browsers request this fallback on pages without a theme-specific icon.
require("/favicon.ico", "site icon")
for cover in ("wuha", "tkzdg", "xh"):
    require(f"/assets/alxian/images/{cover}.jpg", "Alxian local playlist")

PROJECTS = {
    "ai-passage-creator": ("ai-passage-creator-demo", "comparison.webp"),
    "agricultural-qa-agent": ("agri-qa-assistant", "crop-diagnosis.webp"),
    "ecommerce-rag-search": ("mall-micro-cloud", None),
    "zznursing": ("zznursing", "device-flow.png"),
}
GITHUB = "https://github.com/1byteone/"
ARTICLE = "blog/ai-engineering-blog-content-system/"
LABS = json.loads((ROOT / "catalog/agent-lab.json").read_text(encoding="utf-8"))
CORPUS = json.loads((ROOT / "catalog/agent-corpus.json").read_text(encoding="utf-8"))
if any(not doc["paragraphs"] or not all(p.strip() for p in doc["paragraphs"]) for doc in CORPUS):
    errors.append("Agent corpus contains empty evidence")


def agent_assignments(notes):
    """Use published paths only. An unassigned note still belongs on the guide."""
    chapters = yaml.safe_load((SOURCE / "data/agent_roadmap.yaml").read_bytes())
    groups = {c["id"]: [] for c in sorted(chapters, key=lambda c: c["weight"])}
    labs, projects = {}, {}
    for route in notes:
        slug = route.split("/")[1]
        source = SOURCE / "content/zh" / route / "index.md"
        meta = yaml.safe_load(source.read_text(encoding="utf-8-sig").split("\n---", 1)[0])
        if meta.get("agent_lab"):
            labs[slug] = meta["agent_lab"]
        if meta.get("agent_project"):
            projects[slug] = meta["agent_project"]
        chapter = meta.get("agent_chapter")
        if chapter:
            groups[chapter].append((meta.get("agent_order", 99999), slug))
    if labs != LABS:
        errors.append("Agent lab catalog disagrees with note front matter")
    ordered = [(chapter, slug) for chapter, rows in groups.items() for _, slug in sorted(rows)]
    return projects, ordered


def check_journal(home, language):
    lang = "en" if language else "zh"
    manifest = json.loads((ROOT / "journal" / f"{lang}.json").read_text(encoding="utf-8"))
    routes = {item["path"] for item in manifest}
    if not routes or len(routes) != len(manifest) or len({item["id"] for item in manifest}) != len(manifest):
        errors.append(f"{lang}: missing or duplicate journal identities")
    if lang == "zh":
        notes = {item["path"]: item["title"] for item in manifest if item["path"].startswith("blog/agent-")}
        projects, ordered = agent_assignments(notes)
        indexed = {"blog/" + doc["slug"] + "/": doc["title"] for doc in CORPUS}
        if indexed != notes or len(indexed) != len(CORPUS):
            errors.append("Agent corpus and published journal differ")
    for theme, prefix in [("lzw-archive", home.path), *home.options.items()]:
        if lang == "zh":
            guide = Page(prefix + "agent-roadmap/")
            lab = Page(prefix + "agent-lab/")
            if lab.current != {theme} or lab.library != theme:
                errors.append(f"{lab.path}: incorrect experiment theme")
            experiments = {"rag", "tools", "agents", "recovery", "trace", "prompt", "cost", "eval", "inference", "stream", "mcp", "flow", "knowledge", "compare", "dag", "monitor",
                           "memory-scope", "cache-scope", "fair-queue", "image-capacity", "device-freshness", "cover-migration", "wasm-fuel"}
            if not set(LABS.values()) <= experiments or set(lab.benches) != experiments:
                errors.append(f"{lab.path}: incomplete experiments")
            for anchor in experiments:
                if anchor not in lab.ids or ORIGIN + lab.path + "#" + anchor not in guide.links:
                    errors.append(f"{lab.path}: missing guide link or experiment {anchor}")
            for slug, scene in LABS.items():
                links = lab.benches.get(scene, set())
                if ORIGIN + prefix + f"blog/{slug}/" not in links:
                    errors.append(f"{lab.path}#{scene}: missing note {slug}")
                if slug in projects and ORIGIN + prefix + f"projects/{projects[slug]}/" not in links:
                    errors.append(f"{lab.path}#{scene}: missing project for {slug}")
            if guide.current != {theme} or guide.library != theme:
                errors.append(f"{guide.path}: incorrect guide theme")
            if sorted(slug for _, slug in guide.guide_notes) != sorted(route.split("/")[1] for route in notes):
                errors.append(f"{guide.path}: missing, duplicated or unpublished Agent notes")
            if [entry for entry in guide.guide_notes if entry[0] != "new"] != ordered:
                errors.append(f"{guide.path}: Agent chapter or reading order disagrees with note front matter")
            for route in notes:
                if ORIGIN + prefix + route not in guide.links:
                    errors.append(f"{guide.path}: missing local article link {route}")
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
            if lang == "zh" and (path == "blog/" or path.startswith("blog/agent-")):
                anchor = "#" + path.split("/")[1] if path != "blog/" else ""
                lab_id = LABS.get(anchor[1:])
                hrefs = set(re.findall(r'<a\b[^>]*?\shref=["\x27]?([^"\x27\s>]+)', markup))
                if lab_id and prefix + "agent-lab/#" + lab_id not in hrefs:
                    errors.append(f"{page}: missing experiment link")
                project = projects.get(anchor[1:])
                if project and prefix + f"projects/{project}/" not in hrefs:
                    errors.append(f"{page}: missing project link {project}")
                if prefix + "agent-roadmap/" + anchor not in markup:
                    errors.append(f"{page}: missing Agent guide link")
            if theme == "termfolio" and not language:
                if f"/theme-center/?read={path}" not in markup:
                    errors.append(f"{page}: missing return to theme center")
            else:
                for attr, value in [("current", theme), ("content", path)]:
                    if not re.search(rf'data-theme-{attr}="?{re.escape(value)}"?(?:\s|>)', markup):
                        errors.append(f"{page}: missing {attr}={value}")
    if lang == "zh":
        count = len(home.options) + 1
        print(f"Agent: verified {count * len(LABS)} note/experiment pairs and {count * len(projects)} project links")
    print(f"{lang}: checked {len(routes)} published posts in {len(home.options)} themes plus root")


CASES = yaml.safe_load((SOURCE / "data/portfolio.yaml").read_bytes())


def check_portfolio(library, theme, prefix, other_prefix, language):
    page = Page(prefix + "portfolio/")
    for asset in ("evidence.json", "portfolio-service.zip"):
        target = "/media/portfolio/" + asset
        if ORIGIN + target not in page.links:
            errors.append(f"{page.path}: missing service download {target}")
        require(target, page.path)
    if "service" not in page.ids or not {"pf-fork", "pf-bench", "pf-report"} <= page.classes:
        errors.append(f"{page.path}: incomplete architecture or report")
    if ORIGIN + page.path not in library.links or ORIGIN + other_prefix + "portfolio/" not in page.links:
        errors.append(f"{page.path}: missing portfolio or translation link")
    if page.current != {theme} or page.library != theme:
        errors.append(f"{page.path}: unexpected portfolio theme")
    for case in CASES:
        slug = case["slug"]
        if ORIGIN + prefix + "projects/" + slug + "/" not in page.links:
            errors.append(f"{page.path}: missing {slug}")
        for scene in case["scenes"]:
            if slug + "--" + scene not in page.ids:
                errors.append(f"{page.path}: missing {slug} scenario {scene}")
        for source in case["sources"]:
            if not any(link.endswith("/blob/" + case["revision"] + "/" + source) for link in page.links):
                errors.append(f"{page.path}: missing pinned link to {source}")
    zh = other_prefix if language else prefix
    for note, project in PORTFOLIO_NOTES.items():
        if project not in {case["slug"] for case in CASES}:
            continue
        if project not in page.ids or ORIGIN + zh + "blog/" + note + "/" not in page.links:
            errors.append(f"{page.path}: missing {project} note {note}")
        if note in LABS and ORIGIN + zh + "agent-lab/#" + LABS[note] not in page.links:
            errors.append(f"{page.path}: missing experiment for {note}")


PORTFOLIO_NOTES, _ = agent_assignments([f"blog/{doc['slug']}/" for doc in CORPUS])


def check_catalog(home, language):
    lang = "en" if language else "zh"
    catalog = json.loads((ROOT / "catalog" / f"{lang}.json").read_text(encoding="utf-8"))
    journal = json.loads((ROOT / "journal" / f"{lang}.json").read_text(encoding="utf-8"))
    if catalog["version"] != 1 or catalog["language"] != lang or catalog["articles"] != journal:
        errors.append(f"{lang}: catalog and journal disagree")
    sections = [nav["id"] for nav in catalog["navigation"]]
    if sorted(sections) != ["articles", "labs", "profile", "projects", "resources"]:
        errors.append(f"{lang}: invalid catalog navigation")
        return
    items = [item for key in sections if key != "profile" for item in catalog[key]]
    ids = [item["id"] for item in items] + [catalog["profile"]["id"]]
    if not all(ids) or len(set(ids)) != len(ids) or not all(it.get("title") for it in items):
        errors.append(f"{lang}: missing or duplicate catalog IDs or empty titles")
    if not all(item.get("title") for item in catalog["navigation"]):
        errors.append(f"{lang}: missing navigation label")
    if not all(catalog["profile"].get(key) for key in ("name", "bio", "role", "email", "github")):
        errors.append(f"{lang}: incomplete public profile")
    for item in catalog["resources"]:
        url = urlsplit(item["url"])
        if url.scheme != "https" or not url.hostname or item["id"] == "resource:":
            errors.append(f"{lang}: invalid resource {item['id']}")
    for item in catalog["labs"]:
        url = urlsplit(item["url"])
        if url.netloc or url.scheme or not url.path.startswith("/") or item["id"] == "demo:":
            errors.append(f"{lang}: invalid lab {item['id']}")
            continue
        require(url.path, item["id"])
        if url.fragment and url.fragment not in Page(url.path).ids:
            errors.append(f"{lang}: missing demo anchor {item['url']}")
    for item in catalog["projects"]:
        if not re.fullmatch(r"projects/[^/?#]+/", item["path"]):
            errors.append(f"{lang}: invalid project path {item['path']}")
        if ORIGIN + home.path + item["path"] not in home.links:
            errors.append(f"{lang}: missing project on archive home {item['id']}")
    other_lang = "zh" if language else "en"
    other = json.loads((ROOT / "catalog" / f"{other_lang}.json").read_text(encoding="utf-8"))
    other_home = Page("/" if language else "/en/")
    missing = [row["path"] for key in ("articles", "projects") for row in other[key]
               if row["id"] not in {item["id"] for item in catalog[key]}]
    picks = [row for row in catalog["projects"] if row["featured"]] or catalog["projects"]
    for theme, prefix in [("lzw-archive", home.path), *home.options.items()]:
        homepage = home if prefix == home.path else Page(prefix)
        if homepage.latest != [prefix + row["path"] for row in journal[:3]]:
            errors.append(f"{prefix}: incorrect latest writing on homepage")
        by_path = {prefix + row["path"]: row["date"] for row in picks}
        if (len(set(homepage.featured)) != len(homepage.featured) or
                [by_path.get(url) for url in homepage.featured] != sorted(by_path.values(), reverse=True)[:2]):
            errors.append(f"{prefix}: incorrect featured projects on homepage")
        page = Page(prefix + "library/")
        other_prefix = other_home.path if prefix == home.path else other_home.options[theme]
        check_portfolio(page, theme, prefix, other_prefix, language)
        if ORIGIN + (other_prefix if language else prefix) + "agent-roadmap/" not in page.links:
            errors.append(f"{page.path}: missing Chinese Agent guide")
        if ORIGIN + (other_prefix if language else prefix) + "agent-lab/" not in page.links:
            errors.append(f"{page.path}: missing Chinese Agent lab")
        if sorted(page.originals) != sorted(other_prefix + path for path in missing):
            errors.append(f"{prefix}: incorrect untranslated content links")
        if page.current != {theme} or page.library != theme or page.library_link != page.path:
            errors.append(f"{page.path}: library lost its theme or language")
        expected = [(it["id"], prefix + it["path"] if "path" in it else it["url"]) for it in items]
        expected.append((catalog["profile"]["id"], None))
        if sorted(page.entries, key=lambda pair: pair[0]) != sorted(expected, key=lambda pair: pair[0]):
            errors.append(f"{page.path}: library differs from published catalog")
        if theme in ("alxian", "bloggpt"):
            resources = Page(prefix + "resource/")
            if resources.resource_ids != {it["id"].split(":", 1)[1] for it in catalog["resources"]}:
                errors.append(f"{prefix}: resource list differs from catalog")
        for item in catalog["projects"]:
            path = item["path"]
            file = require(prefix + path, theme)
            if not file.is_file():
                continue
            markup = file.read_text(encoding="utf-8")
            for attr, value in [("current", theme), ("content", path)]:
                if not re.search(rf'data-theme-{attr}="?{re.escape(value)}"?(?:\s|>)', markup):
                    errors.append(f"{file}: missing {attr}={value}")
    print(f"{lang}: verified {len(ids)} catalog entries and {len(catalog['projects'])} projects "
          f"in {len(home.options)} themes plus root")


pixel_nodes = None
for language in ("", "en/"):
    home = Page("/" + language)
    check_journal(home, language)
    check_catalog(home, language)
    if home.current != {"lzw-archive"}:
        errors.append(f"{home.path}: expected lzw-archive, got {home.current}")
    for slug, (repo, image) in PROJECTS.items():
        path = "/" + language + "projects/" + slug + "/"
        project = Page(path)
        if ORIGIN + home.path + "portfolio/#" + slug not in project.links:
            errors.append(f"{path}: missing engineering case link")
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
    if len(home.options) != 17 or set(home.options) & {"astro-blog", "astro-erudite", "pudding", "miniblog"}:
        errors.append(f"{home.path}: unexpected theme directory {sorted(home.options)}")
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
    gallery = "/themes/engineer-terminal/emil-pixel-terminal/" + language
    for suffix in ("about/", "hobby/art/", "hobby/capes/", "hobby/minecraft-ui/", "hobby/other/"):
        Page(gallery + suffix)
    pixel = "/themes/ai-pixel-world/" + language
    Page(pixel + "ai-lab/playground/")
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
for manifest in (ROOT / "catalog").glob("*.json"):
    if private_repo.search(manifest.read_bytes()):
        errors.append(f"{manifest}: private project URL")
# Search data used to live in the page. Validate its replacement after
# compaction, including articles outside the representative Page() samples.
indexed = re.compile(rb'<script\b[^>]*?\bsrc=["\x27]?(/[^\s"\x27<>]*?js/(?:theme-manager|ai-lab|'
                     rb'engineer-terminal|ai-product-studio)\.(?:zh|en)\.([a-f0-9]{64})\.js)')
bundles = {}
for page in ROOT.rglob("*.html"):
    markup = page.read_bytes()
    for path, digest in indexed.findall(markup):
        bundles[path.decode("utf-8")] = digest.decode("ascii")
    if re.search(rb"/projects/(?:ai-passage-creator|zznursing)/featured\.", markup):
        errors.append(f"{page}: concept art contains simulated product metrics")
    if private_repo.search(markup):
        errors.append(f"{page}: private project URL")
    if re.search(rb'href=["\x27]?/en/themes/', markup):
        errors.append(f"{page}: language before preview prefix")
for path, digest in bundles.items():
    script = require(path, "theme and search index")
    if script.is_file():
        data = script.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            errors.append(f"{path}: script changed after fingerprinting")
        if private_repo.search(data):
            errors.append(f"{path}: private project URL")
if not bundles:
    errors.append("Missing indexed scripts")
print(f"Checked {len(bundles)} theme and search bundles")
if errors:
    raise SystemExit("\n".join(sorted(set(errors))[:50]))
