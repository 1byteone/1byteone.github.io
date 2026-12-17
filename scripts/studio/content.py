"""Page bundles, private working copies and content-addressed images."""
import base64
import hashlib
import html
import io
import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path

import mistune
import yaml
from PIL import Image

KEY = re.compile(r"(zh|en)/(blog|projects)/([a-z0-9]+(?:-[a-z0-9]+)*)")
IMAGE = re.compile(r"images/[a-zA-Z0-9_-][a-zA-Z0-9._-]*\.(?:png|jpe?g|webp|gif)", re.I)
UPLOAD = re.compile(r"images/studio-[a-f0-9]{32}\.(?:png|jpg|webp)")
RESERVED = re.compile(r"(?:con|prn|nul|aux|com[0-9]|lpt[0-9]|page|index|tags)$")
MAX_IMAGE = 8 * 1024 * 1024


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def require(test, message, status=400):
    if not test:
        raise Problem(message, status)


def checked(key):
    match = KEY.fullmatch(key) if isinstance(key, str) else None
    require(match and len(match[3]) <= 96 and not RESERVED.match(match[3]),
            "网址标识请使用小写英文、数字及单个连字符，最多 96 个字符。")
    return key


def safe(root, relative):
    path = root / relative
    require(path.is_relative_to(root) and ".." not in path.parts and ":" not in relative,
            "不能访问内容目录外的文件。")
    for item in (path, *path.parents):
        require(not item.is_symlink() and not item.is_junction(), "不能通过链接访问内容。")
        if item == root:
            break
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else ""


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


def fields(d):
    result = {}
    for key, size in (("title", 200), ("summary", 1000), ("body", 600000),
                      ("date", 10), ("translationKey", 150), ("role", 160), ("status", 120)):
        val = d.get(key, "")
        require(isinstance(val, str) and len(val) <= size and "\x00" not in val, f"{key} 格式或长度无效。")
        result[key] = val if key == "body" else val.strip()
    for key in ("tags", "tech_stack"):
        tags = d.get(key, [])
        require(isinstance(tags, list) and len(tags) <= 40
                and all(isinstance(t, str) and 0 < len(t.strip()) <= 100 for t in tags), "标签或技术栈无效。")
        result[key] = list(dict.fromkeys(t.strip() for t in tags))
    for flag in ("featured", "picked"):
        result[flag] = d.get(flag) is True
    require(not result["translationKey"] or re.fullmatch(r"[\w./-]+", result["translationKey"]), "译文关联键格式无效。")
    return result


class Store:
    def __init__(self, repo):
        self.repo = Path(repo).resolve()
        self.private = safe(self.repo, ".content-studio")
        self.private.mkdir(exist_ok=True)

    def source(self, key):
        return safe(self.repo, f"content/{checked(key)}/index.md")

    def draft(self, key):
        return safe(self.private, "drafts/" + checked(key).replace("/", "_") + ".json")

    def load(self, key):
        raw = read(self.source(key))
        draft = read(self.draft(key))
        meta, _, body = parse(raw)
        data = fields(dict(meta, body=body, date=str(meta.get("date", date.today()))[:10]))
        data.update(key=key, base=digest(raw), rev="", exists=raw is not None, conflict=False,
                    sourceDraft=bool(meta.get("draft")))
        if draft:
            saved = json.loads(draft)
            data.update(saved, rev=digest(draft), conflict=saved["base"] != digest(raw))
        return data

    def library(self):
        keys = {p.parent.relative_to(self.repo / "content").as_posix()
                for lang in ("zh", "en") for kind in ("blog", "projects")
                for p in (self.repo / "content" / lang / kind).glob("*/index.md")}
        keys.update(p.stem.replace("_", "/") for p in safe(self.private, "drafts").glob("*.json"))
        result = []
        for key in sorted(keys):
            if not KEY.fullmatch(key):
                continue
            data = self.load(key)
            result.append({k: data[k] for k in ("key", "title", "date", "tags", "translationKey",
                                                "exists", "sourceDraft", "featured", "rev", "conflict")})
        return sorted(result, key=lambda d: d["date"], reverse=True)

    def compare(self, d, discard=False):
        current = self.load(d.get("key"))
        require(current["rev"] == d.get("rev"), "另一个窗口已修改草稿，请重新打开。", 409)
        require(discard or (not current["conflict"] and current["base"] == d.get("base")),
                "源文件已变更。请先复制草稿，再放弃本地版本并重新打开。", 409)
        return current

    def save(self, d):
        current = self.compare(d)
        saved = dict(fields({**current, **d}), base=current["base"])
        binary = json.dumps(saved, ensure_ascii=False, sort_keys=True).encode()
        write(self.draft(d["key"]), binary)
        return self.load(d["key"])

    def discard(self, d):
        self.compare(d, discard=True)
        self.draft(d["key"]).unlink(missing_ok=True)

    def upload(self, encoded):
        try:
            binary = base64.b64decode(encoded, validate=True)
            require(len(binary) <= MAX_IMAGE, "图片不能超过 8 MB。")
            with Image.open(io.BytesIO(binary)) as img:
                ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}.get(img.format)
                require(ext and img.width * img.height <= 24000000 and not img.is_animated,
                        "请选择 2400 万像素以内的静态 JPG、PNG 或 WebP。")
                img.load()
                size = img.size
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
            raise Problem("图片已损坏或格式无法识别。")
        name = f"images/studio-{digest(binary)[:32]}.{ext}"
        write(safe(self.private, name), binary)
        return {"name": name, "size": size}

    def image(self, key, name):
        require(IMAGE.fullmatch(name), "图片路径无效。")
        bundle = self.source(key).parent
        path = safe(bundle, name)
        if not path.is_file() and UPLOAD.fullmatch(name):
            path = safe(self.private, name)
        require(path.is_file(), "找不到图片 " + name, 404)
        return path

    def media(self, key):
        result = {}
        for folder in (self.private, self.source(key).parent):
            for path in safe(folder, "images").glob("*"):
                name = "images/" + path.name
                if not IMAGE.fullmatch(name) or not path.is_file():
                    continue
                try:
                    with Image.open(self.image(key, name)) as img:
                        result[name] = dict(name=name, size=img.size, local=folder == self.private)
                except OSError:
                    continue
        return list(result.values())

    def bundle(self, d, preview=False):
        key = checked(d.get("key"))
        form = fields(d)
        raw = read(self.source(key))
        meta, original, _ = parse(raw)
        require(form["title"] and form["body"].strip(), "请填写标题和正文。")
        if raw is None:
            require(not self.source(key).parent.exists() and not safe(self.repo, f"content/{key}.md").exists(),
                    "网址已被现有内容占用，请更换标识。", 409)
        if form["translationKey"]:
            lang, kind, _ = key.split("/")
            for row in self.library():
                if row["key"] == key:
                    continue
                values = {row["translationKey"]}
                if row["rev"] and row["exists"]:
                    values.add(parse(read(self.source(row["key"])))[0].get("translationKey"))
                if form["translationKey"] in values:
                    other_lang, other_kind, _ = row["key"].split("/")
                    require(other_lang != lang and other_kind == kind, "译文关联键与 " + row["key"] + " 冲突。")
        try:
            day = date.fromisoformat(form["date"])
        except ValueError:
            raise Problem("请填写有效日期。")
        require(preview or day <= date.today(), "未来日期不会立即上线，请调整日期或继续保存草稿。")
        changes = {k: form[k] for k in ("title", "summary", "tags", "featured", "date")
                   if k == "tags" or k in meta or form[k] not in ("", [], False)}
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
        header = frontmatter(meta, original, changes)
        text = "---\n" + header + "\n---\n\n" + form["body"]
        if not text.endswith("\n"):
            text += "\n"
        files = {"index.md": text.encode()}
        for name in image_references(form["body"]):
            source = self.image(key, name)
            if not UPLOAD.fullmatch(name):
                continue
            data = source.read_bytes()
            require(name.startswith("images/studio-" + digest(data)[:32]), "图片与原始文件不一致。")
            files[name] = data
        return files


def image_references(body):
    # A filename in prose or a code sample must never publish a private image.
    def walk(tokens):
        for token in tokens:
            if token["type"] == "image":
                name = token["attrs"]["url"].removeprefix("./")
                if name.startswith("images/"):
                    require(IMAGE.fullmatch(name), "文稿图片路径无效。")
                    yield name
            if "children" in token:
                yield from walk(token["children"])

    markdown = mistune.create_markdown(renderer="ast", plugins=["table", "task_lists", "strikethrough"])
    return set(walk(markdown(body)))


class Renderer(mistune.HTMLRenderer):
    def image(self, text, url, title=None):
        if not IMAGE.fullmatch(url):
            return "<em>图片 · " + html.escape(text) + "</em>"
        return super().image(text, "/media/" + self.key + "/" + url, title)

    def link(self, text, url, title=None):
        return "<span class='md-link'>" + text + "</span>"


def render(d):
    renderer = Renderer(escape=True)
    renderer.key = checked(d["key"])
    markdown = mistune.create_markdown(renderer=renderer, plugins=["table", "task_lists", "strikethrough"])
    return markdown(fields(d)["body"])
