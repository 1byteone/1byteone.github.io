"""Page bundles, private working copies and content-addressed images."""
import base64
import html
import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path

import mistune
import yaml

from common import KEY, LABS, RESERVED, SLUG, Problem, checked, digest, require, safe
from media import FEATURED, IMAGE, LAB_COVER, UPLOAD, allowed, annotations, case_cover, validate_upload
from records import Record, agent_rows, shared_keys

AGENT_PREFIX = "zh/blog/agent-"
AGENT_KEYS = ("agent_chapter", "agent_order", "agent_lab", "agent_project")


def agent_options(repo):
    projects = {}
    for folder in safe(repo, "content/zh/projects").glob("*/index.md"):
        name = folder.parent.name
        if not re.fullmatch(SLUG, name):
            continue
        path = safe(repo, f"content/zh/projects/{name}/index.md")
        meta, _, _ = parse(read(path))
        if not meta.get("draft"):
            projects[name] = meta.get("title", name)
    return {
        "agent_chapter": {r["id"]: r["title"] for r in sorted(agent_rows(repo, "routes"), key=lambda r: r["weight"])},
        "agent_lab": {r["id"]: r["title"] for r in agent_rows(repo, "scenes")},
        "agent_project": projects,
    }


def check_agent(repo, form):
    for key, choices in agent_options(repo).items():
        require(not form[key] or form[key] in choices, "关联的章节、实验或项目不存在，请重新选择。")


def read(path):
    return path.read_bytes() if path.is_file() else None


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(data)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def parse(raw):
    if raw is None:
        return {}, "", ""
    match = re.fullmatch(r"---\n(.*?)\n---[ \t]*(?:\n|$)(.*)", raw.decode("utf-8-sig").replace("\r\n", "\n"), re.S)
    require(match, "当前仅支持 YAML 页头的 Markdown 页面。")
    meta = yaml.safe_load(match[1])
    require(isinstance(meta, dict), "页头格式有误。")
    return meta, match[1], match[2].removeprefix("\n")


def frontmatter(meta, original, changes):
    # Replace only edited top-level fields. Preserve other values, comments,
    # ordering and nested properties such as links and content_features.
    lines = original.splitlines()
    if original:
        nodes = yaml.compose(original).value
        for i in reversed(range(len(nodes))):
            key = nodes[i][0].value
            if key not in changes:
                continue
            value = changes.pop(key)
            if str(meta[key]) == str(value):
                continue
            start = nodes[i][0].start_mark.line
            end = nodes[i+1][0].start_mark.line if i+1 < len(nodes) else len(lines)
            while end > start + 1 and (not lines[end-1].strip() or lines[end-1].startswith("#")):
                end -= 1
            lines[start:end] = [f"{key}: {json.dumps(value, ensure_ascii=False)}"]
    lines.extend(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in changes.items())
    return "\n".join(lines)


def parts(key):
    lang, path = checked(key).split("/", 1)
    kind, slug = path.rsplit("/", 1)
    return lang, kind, slug


def fields(d, lab=False, *, page_key=""):
    fallback = case_cover(page_key) if page_key else ""
    result = {}
    if page_key.startswith(AGENT_PREFIX):
        for key in AGENT_KEYS:
            if key == "agent_order":
                value = d.get(key, 100)
                require(type(value) is int and 1 <= value <= 9999, "阅读顺序须为 1–9999 的整数。")
            else:
                value = d.get(key, "")
                require(isinstance(value, str) and (not value or re.fullmatch(SLUG, value)), "无效的专题关联标识。")
            result[key] = value
    for key, size in (("title", 200), ("summary", 1000), ("body", 600000),
                      ("date", 10), ("translationKey", 150), ("role", 160), ("status", 120)):
        val = d.get(key, "")
        require(isinstance(val, str) and len(val) <= size and "\x00" not in val, f"{key} 格式或长度无效。")
        result[key] = val if key == "body" else val.strip()
    cover = d.get("cover" if lab else "listing_image", "")
    require(isinstance(cover, str) and (not cover or IMAGE.fullmatch(cover)
            or lab and LAB_COVER.fullmatch(cover)), "封面路径无效。")
    result["cover" if lab else "listing_image"] = cover or fallback
    result["cover_alt"], result["cover_credit"] = annotations(d.get("cover_alt", ""), d.get("cover_credit", ""))
    for key in ("tags", "tech_stack"):
        tags = d.get(key, [])
        require(isinstance(tags, list) and len(tags) <= 40
                and all(isinstance(t, str) and 0 < len(t.strip()) <= 100 for t in tags), "标签或技术栈无效。")
        result[key] = list(dict.fromkeys(t.strip() for t in tags))
    for flag in ("featured", "picked"):
        result[flag] = d.get(flag) is True
    require(not result["translationKey"] or re.fullmatch(r"[\w./-]+", result["translationKey"]), "译文关联键格式无效。")
    if lab:
        require(result["status"] in ("", "planned", "running", "failed", "archived", "published", "completed"),
                "实验状态无效。")
        for name in ("model", "dataset", "method", "experiment_id", "research_id"):
            value = d.get(name, "")
            require(isinstance(value, str) and len(value) <= 500 and "\x00" not in value, f"{name} 格式无效。")
            result[name] = value.strip()
        metrics = d.get("metrics", [])
        require(isinstance(metrics, list) and len(metrics) <= 40, "最多填写 40 个指标。")
        for row in metrics:
            require(isinstance(row, dict) and set(row) <= {"name", "value", "unit"}
                    and all(isinstance(v, str) and len(v) <= 120 and "\x00" not in v for v in row.values()),
                    "指标格式无效。")
        result["metrics"] = metrics
    return result


class Store:
    def __init__(self, repo, workspace=""):
        self.repo = Path(repo).resolve()
        require(not workspace or (len(workspace) <= 32 and re.fullmatch(SLUG, workspace)
                                  and not RESERVED.match(workspace)), "工作区名称无效。")
        self.workspace = workspace
        self.private = safe(self.repo, ".content-studio" + ("/workspaces/" + workspace if workspace else ""))
        self.private.mkdir(parents=True, exist_ok=True)
        self.kit = safe(self.repo, ".content-studio/kit")

    def source(self, key):
        checked(key)
        if key.startswith("shared/"):
            return safe(self.repo, Record.path(key))
        page = safe(self.repo, f"content/{key}/index.md")
        if "/ai-lab/" in key:
            single = safe(self.repo, f"content/{key}.md")
            if single.is_file():
                require(not page.exists(), f"{key} 同时存在单文件和目录包，请先解决地址冲突。", 409)
                return single
        return page

    def draft(self, key):
        return safe(self.private, "drafts/" + checked(key).replace("/", "_") + ".json")

    def source_form(self, key):
        path = self.source(key)
        if key.startswith("shared/"):
            record = Record(self.repo, key)
            data = record.form()
        else:
            raw = read(path)
            meta, _, body = parse(raw)
            data = fields(dict(meta, body=body, date=str(meta.get("date", date.today()))[:10]), "/ai-lab/" in key, page_key=key)
            data["defaultListing"] = case_cover(key)
            data.update(base=digest(raw), exists=raw is not None, sourceDraft=bool(meta.get("draft")))
        data.update(key=key, path=path.relative_to(self.repo).as_posix(), rev="", conflict=False)
        return data

    def load(self, key):
        data = self.source_form(key)
        draft = read(self.draft(key))
        if draft:
            saved = json.loads(draft)
            data.update(saved, rev=digest(draft), conflict=saved["base"] != data["base"])
        if key.startswith("shared/"):
            Record(self.repo, key).describe(data)
        return data

    def page_keys(self):
        keys = {p.parent.relative_to(self.repo / "content").as_posix()
                for lang in ("zh", "en") for kind in ("blog", "projects")
                for p in (self.repo / "content" / lang / kind).glob("*/index.md")}
        for lang in ("zh", "en"):
            for category in LABS:
                directory = f"{lang}/ai-lab/{category}"
                folder = safe(self.repo, "content/" + directory)
                keys.update(directory + "/" + p.stem for p in folder.glob("*.md") if p.name != "_index.md")
                keys.update(directory + "/" + p.parent.name for p in folder.glob("*/index.md"))
        keys.update(p.stem.replace("_", "/") for p in safe(self.private, "drafts").glob("*.json"))
        return {k for k in keys if KEY.fullmatch(k) and not k.startswith("shared/")}

    def library(self):
        keys = self.page_keys() | set(shared_keys(self.repo))
        keys.update(p.stem.replace("_", "/") for p in safe(self.private, "drafts").glob("shared_*.json"))
        result = []
        for key in sorted(keys):
            if not KEY.fullmatch(key):
                continue
            data = self.load(key)
            if "/ai-lab/" in key:
                labels = [data["experiment_id"], data["research_id"], data["status"]]
                data["tags"] = [v for v in labels if v] + data["tags"]
            if data.get("kind") == "routes":
                data["weight"] = data["values"]["weight"]
            result.append({k: data.get(k) for k in (*AGENT_KEYS, "weight", "key", "title", "title_en", "kind", "hidden", "date", "tags", "translationKey",
                                                "exists", "sourceDraft", "featured", "rev", "conflict")})
        return sorted(result, key=lambda d: d["date"], reverse=True)

    def compare(self, d, discard=False):
        current = self.load(d.get("key"))
        require(current["rev"] == d.get("rev"), "另一个窗口已修改草稿，请重新打开。", 409)
        require(discard or (not current["conflict"] and current["base"] == d.get("base")),
                "源文件已变更。请先复制草稿，再放弃本地版本并重新打开。", 409)
        return current

    def save(self, d, *, undo=None):
        current = self.compare(d)
        key = current["key"]
        if key.startswith("shared/"):
            saved = {"values": Record(self.repo, key).validate(d.get("values"), complete=False)}
        else:
            saved = fields({**current, **d}, "/ai-lab/" in key, page_key=key)
        if key.startswith(AGENT_PREFIX):
            check_agent(self.repo, saved)
        saved["base"] = current["base"]
        if undo is not None:
            saved["undo"] = undo
        binary = json.dumps(saved, ensure_ascii=False, sort_keys=True).encode()
        write(self.draft(d["key"]), binary)
        return self.load(d["key"])

    def discard(self, d):
        self.compare(d, discard=True)
        self.draft(d["key"]).unlink(missing_ok=True)

    def upload(self, encoded):
        try:
            data = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError):
            raise Problem("图片编码无效。")
        return self.import_image(data)

    def import_image(self, data):
        ext, size = validate_upload(data)
        uid = digest(data)
        name = f"images/studio-{uid[:32]}.{ext}"
        target = safe(self.private, name)
        if target.exists():
            require(read(target) == data, "同名素材已被修改。", 409)
        else:
            write(target, data)
        return dict(name=name, id=uid, size=size)

    def image(self, key, name):
        require(not checked(key).startswith("shared/"), "公共条目不支持图片。")
        require(IMAGE.fullmatch(name), "图片路径无效。")
        bundle = safe(self.repo, "content/" + key)
        path = safe(bundle, name)
        if not path.is_file() and UPLOAD.fullmatch(name):
            path = safe(self.private, name)
        elif not path.is_file() and key.startswith("en/"):
            # Hugo merges resources from translated page bundles.
            path = safe(self.repo, f"content/zh/{key[3:]}/{name}")
        require(path.is_file(), "找不到图片 " + name, 404)
        return path

    def check_images(self, key, form, *, restoring=False):
        names = image_references(form["body"], {} if restoring else None, restoring=restoring)
        cover = form.get("cover") or form.get("listing_image")
        if cover:
            require(not cover.lower().endswith(".gif"), "GIF 仅供正文使用，请选择静态封面。")
            if "/ai-lab/" in key:
                require(LAB_COVER.fullmatch(cover) or UPLOAD.fullmatch(cover), "请从素材中心选择实验封面。")
        if cover and LAB_COVER.fullmatch(cover):
            path = safe(self.repo, "assets/" + cover)
            require(path.is_file(), "找不到实验封面，请重新选择。")
            allowed(path.read_bytes())
        elif cover:
            names.add(cover)
        files = {}
        for name in names:
            if FEATURED.fullmatch(name):
                path = safe(self.repo, f"content/{key}/{name}")
                require(path.is_file(), f"此版本引用的 {name} 已不存在，无法恢复。")
                allowed(path.read_bytes())
                continue
            source = self.image(key, name)
            data = source.read_bytes()
            allowed(data)
            if UPLOAD.fullmatch(name):
                ext, _ = validate_upload(data)
                require(name == f"images/studio-{digest(data)[:32]}.{ext}", "图片与原始文件不一致。")
                files[name] = data
        return files

    def plan(self, d, preview=False):
        """Resolve a reviewed set of repository-relative paths on the server."""
        key = checked(d.get("key"))
        if key.startswith("shared/"):
            return Record(self.repo, key).plan(d["values"])
        path = self.source(key).relative_to(self.repo)
        files = self.bundle(d, preview)
        changes = []
        if key.startswith(AGENT_PREFIX):
            before = self.source_form(key)
            after = fields(d, page_key=key)
            changes = [dict(field=k, old=before[k] if before["exists"] else None, new=after[k])
                       for k in AGENT_KEYS if after[k] != before[k] or not before["exists"]]
        # A single-file lab also has a /<slug>/ permalink. Keep its images
        # under that URL without making the sibling lab directory the bundle.
        return {(path.as_posix() if n == "index.md" else f"content/{key}/{n}"): v
                for n, v in files.items()}, changes

    def bundle(self, d, preview=False):
        key = checked(d.get("key"))
        require(not key.startswith("shared/"), "需要 Markdown 文稿。")
        lab = "/ai-lab/" in key
        form = fields(d, lab, page_key=key)
        raw = read(self.source(key))
        meta, original, _ = parse(raw)
        require(form["title"] and form["body"].strip(), "请填写标题和正文。")
        if raw is None:
            require(not self.source(key).parent.exists() and not safe(self.repo, f"content/{key}.md").exists(),
                    "网址已被现有内容占用，请更换标识。", 409)
        lang, kind, _ = parts(key)
        if lab:
            category = kind.split("/")[-1]
            require(raw is None or meta.get("lab_category") == category, "实验目录与 lab_category 不一致。")
            require(all(str(m.get("name", "")).strip() and str(m.get("value", "")).strip()
                        for m in form["metrics"]), "指标需要填写名称和数值。")
        if form["translationKey"]:
            for row in self.library():
                if row["key"] == key or row["key"].startswith("shared/"):
                    continue
                values = {row["translationKey"]}
                if row["rev"] and row["exists"]:
                    values.add(parse(read(self.source(row["key"])))[0].get("translationKey"))
                if form["translationKey"] in values:
                    other_lang, other_kind, _ = parts(row["key"])
                    require(other_lang != lang and other_kind == kind, "译文关联键与 " + row["key"] + " 冲突。")
        try:
            day = date.fromisoformat(form["date"])
        except ValueError:
            raise Problem("请填写有效日期。")
        require(preview or day <= date.today(), "未来日期不会立即上线，请调整日期或继续保存草稿。")
        changes = {k: form[k] for k in ("title", "summary", "tags", "featured", "date")
                   if k == "tags" or k in meta or form[k] not in ("", [], False)}
        if lab:
            if not form["tags"] and "tags" not in meta:
                changes.pop("tags")
            changes["lab_category"] = category
            record_id = "research_id" if category == "research" else "experiment_id"
            for name in (record_id, "status", "model", "dataset", "method", "tech_stack", "metrics"):
                if name in meta or form[name]:
                    changes[name] = form[name]
            if raw is None:
                changes["authors"] = ["me"]
        if key.startswith(AGENT_PREFIX):
            check_agent(self.repo, form)
            for name in AGENT_KEYS:
                if form[name] or name in meta:
                    changes[name] = form[name]
        if "/blog/" in key and (form["picked"] or "picked" in meta):
            changes["picked"] = form["picked"]
        if raw is None and "/blog/" in key:
            changes["authors"] = ["me"]
        if str(meta.get("date", ""))[:10] == form["date"]:
            changes.pop("date")
        if "draft" in meta:
            changes["draft"] = False
        for k in (["translationKey", "role", "tech_stack", "status"] if "/projects/" in key else ["translationKey"]):
            if form[k] or k in meta:
                changes[k] = form[k]
        cover_key = "cover" if lab else "listing_image"
        if form[cover_key] and form[cover_key] not in (meta.get(cover_key), case_cover(key)):
            require(form["cover_alt"], "请填写封面替代文字。")
        for name in (cover_key, "cover_alt", "cover_credit"):
            if form[name] != meta.get(name, ""):
                changes[name] = form[name]
        header = frontmatter(meta, original, changes)
        text = "---\n" + header + "\n---\n\n" + form["body"]
        if not text.endswith("\n"):
            text += "\n"
        # Old pages may rely on shared assets outside a partial checkout.
        check = dict(form)
        if form[cover_key] == meta.get(cover_key) and not UPLOAD.fullmatch(form[cover_key]):
            check[cover_key] = ""
        return {"index.md": text.encode(), **self.check_images(key, check)}


def image_references(body, descriptions=None, *, restoring=False):
    # A filename in prose or a code sample must never publish a private image.
    def walk(tokens):
        for token in tokens:
            if token["type"] == "image":
                name = token["attrs"]["url"].removeprefix("./")
                if restoring and not name.startswith(("images/", "https://", "http://")):
                    require(FEATURED.fullmatch(name), "无法核实旧版图片地址，已保留当前草稿。")
                    yield name
                if name.startswith("images/"):
                    require(IMAGE.fullmatch(name), "文稿图片路径无效。")
                    if descriptions is not None:
                        descriptions[name] = "".join(child.get("raw", "") for child in token.get("children", []))
                    yield name
            if "children" in token:
                yield from walk(token["children"])

    markdown = mistune.create_markdown(renderer="ast", plugins=["table", "task_lists", "strikethrough"])
    names = set(walk(markdown(body)))
    if descriptions is not None:
        for tag in re.findall(r"{{[<%]\s*(?:rich-image|diagram)\s+([^{}]+?)[>%]}}", body):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', tag))
            src = attrs.get("src", "").removeprefix("./")
            if IMAGE.fullmatch(src):
                names.add(src)
                descriptions[src] = attrs.get("alt", "")
    return names


class Renderer(mistune.HTMLRenderer):
    def table_cell(self, text, align=None, head=False):
        # The editor's CSP forbids the Markdown plugin's inline alignment styles.
        tag = "th" if head else "td"
        attr = f' class="md-{align}"' if align in ("left", "center", "right") else ""
        return f"<{tag}{attr}>{text}</{tag}>\n"

    def image(self, text, url, title=None):
        if not IMAGE.fullmatch(url):
            return "<em>图片 · " + html.escape(text) + "</em>"
        return super().image(text, "/media/" + self.key + "/" + url, title)

    def link(self, text, url, title=None):
        return "<span class='md-link'>" + text + "</span>"


def render(d):
    renderer = Renderer(escape=True)
    renderer.key = checked(d["key"])
    require(not renderer.key.startswith("shared/"), "仅支持 Markdown 文稿。")
    markdown = mistune.create_markdown(renderer=renderer, plugins=["table", "task_lists", "strikethrough"])
    return markdown(fields(d)["body"])
