"""Private, content-addressed catalogue of managed images and their usages."""
import io
import json
import re
from functools import lru_cache

from PIL import Image, ImageOps

from common import Problem, checked, digest, require, safe

IMAGE = re.compile(r"images/[a-zA-Z0-9_-][a-zA-Z0-9._-]*\.(?:png|jpe?g|webp|gif)", re.I)
UPLOAD = re.compile(r"images/studio-[a-f0-9]{32}\.(?:png|jpg|webp|gif)")
LAB_COVER = re.compile(r"media/ai-lab/(?:anthropic-reference|open-doodles-covers|shared)/[\w-]+\.(?:jpg|png|webp)")
FEATURED = re.compile(r"featured\.(?:png|jpe?g|webp|gif)", re.I)
MAX_IMAGE = 8 * 1024 * 1024
# Retired project mockups with simulated metrics. Renaming must not re-enable them.
RETIRED = {
    "e4e850a78c79d0476971ced328c1d4c93138c8b99288ec52448a6eb4c4e93032",
    "419ffecca78796404ce0bcdbae9af8d18107cd2c580a4165057545b55c7a1e4c",
}


# These case studies have retired featured.png files in the bundle. A reset
# must preserve their approved evidence images even after a cover replacement.
CASE_COVERS = {
    "projects/ai-passage-creator": "images/comparison.webp",
    "projects/zznursing": "images/device-flow.png",
}


def case_cover(key):
    return CASE_COVERS.get(key.split("/", 1)[1], "")


def allowed(data):
    require(digest(data) not in RETIRED, "该概念图含模拟指标，不能用于公开内容。")


def annotations(alt, credit):
    for text in (alt, credit):
        require(isinstance(text, str) and len(text) <= 500 and not re.search(r"[\x00-\x1f]", text),
                "替代文字和来源请使用 500 字以内的单行文字。")
    return alt.strip(), credit.strip()


def validate_upload(data):
    require(len(data) <= MAX_IMAGE, "图片不能超过 8 MB。")
    allowed(data)
    try:
        with Image.open(io.BytesIO(data)) as img:
            ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif"}.get(img.format)
            require(ext and img.width * img.height <= 24000000, "请选择 2400 万像素以内的 JPG、PNG、WebP 或 GIF。")
            if ext == "gif":
                pixels = 0
                for index in range(121):
                    try:
                        img.seek(index)
                    except EOFError:
                        break
                    pixels += img.width * img.height
                    require(index < 120 and pixels <= 48000000, "GIF 最多 120 帧，累计不超过 4800 万像素。")
                    img.load()
            else:
                require(not getattr(img, "is_animated", False), "动态素材请使用 GIF。")
                img.load()
            return ext, img.size
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
        raise Problem("图片已损坏或格式无法识别。")


@lru_cache(maxsize=512)
def inspect(path, stamp, length):
    data = path.read_bytes()
    allowed(data)
    with Image.open(io.BytesIO(data)) as img:
        require(img.width * img.height <= 24000000, "图片尺寸过大。")
        gif = img.format == "GIF"
        if gif:
            validate_upload(data)
        return digest(data), img.size, gif or not getattr(img, "is_animated", False), gif


class Catalog:
    def __init__(self, store):
        self.store = store
        self.paths = {}

    def scan(self):
        from content import image_references
        store = self.store
        items, paths, refs, sources = {}, {}, [], {}
        private = store.private.relative_to(store.repo).as_posix()

        def add(relative, origin, owner="", name=""):
            try:
                path = safe(store.repo, relative)
                if not path.is_file():
                    return
                info = path.stat()
                if info.st_size > MAX_IMAGE:
                    return
                uid, size, reusable, gif = inspect(path, info.st_mtime_ns, info.st_size)
            except (OSError, Problem, ValueError, SyntaxError, Image.DecompressionBombError):
                return
            paths.setdefault(uid, relative)
            sources[relative] = uid
            item = items.setdefault(uid, dict(id=uid, size=size, bytes=info.st_size, reusable=reusable, gif=gif,
                                               name=name or path.name, sources=[], refs=[], alt="", credit=""))
            item["sources"].append(dict(type=origin, path=relative, key=owner))

        for path in sorted(safe(store.private, "images").glob("studio-*")):
            name = "images/" + path.name
            if UPLOAD.fullmatch(name):
                add(private + "/" + name, "local", name=name)

        for path in sorted(store.kit.glob("*")):
            if IMAGE.fullmatch("images/" + path.name):
                add(path.relative_to(store.repo).as_posix(), "kit")

        for key in sorted(store.page_keys()):
            folder = safe(store.repo, "content/" + checked(key))
            default = case_cover(key)
            for path in sorted(folder.glob("featured.*")):
                if FEATURED.fullmatch(path.name):
                    if case_cover(key):
                        continue
                    default = path.name
                    add("content/" + key + "/" + default, "bundle", key)
            for path in sorted(safe(folder, "images").glob("*")):
                name = "images/" + path.name
                if IMAGE.fullmatch(name):
                    add("content/" + key + "/" + name, "bundle", key, name)
            current = store.source_form(key)
            versions = [(current, False)] if current["exists"] else []
            if store.draft(key).exists():
                versions.append((store.load(key), True))
            for form, draft in versions:
                cover = form.get("cover") or form.get("listing_image") or default
                if cover and LAB_COVER.fullmatch(cover) and "assets/" + cover not in sources:
                    add("assets/" + cover, "lab", key)
                use = dict(key=key, title=form["title"], draft=draft)
                if cover:
                    refs.append((key, cover, dict(use, role="封面", alt=form["cover_alt"], credit=form["cover_credit"])))
                descriptions = {}
                try:
                    image_references(form["body"], descriptions)
                except Problem:
                    pass  # An incomplete draft need not prevent browsing other images.
                for name, alt in descriptions.items():
                    refs.append((key, name, dict(use, role="正文", alt=alt, credit="")))

        for key, name, use in refs:
            uid = sources.get(f"content/{key}/{name}")
            if not uid and key.startswith("en/") and not UPLOAD.fullmatch(name):
                uid = sources.get(f"content/zh/{key[3:]}/{name}")
            if not uid and UPLOAD.fullmatch(name):
                uid = sources.get(private + "/" + name)
            if LAB_COVER.fullmatch(name):
                uid = sources.get("assets/" + name)
            if uid:
                item = items[uid]
                item["refs"].append(use)
                for field in ("alt", "credit"):
                    if not item[field]:
                        item[field] = use[field]

        for uid, item in items.items():
            path = safe(store.private, f"metadata/{uid}.json")
            raw = path.read_bytes() if path.is_file() else None
            if raw:
                note = json.loads(raw)
                item.update(alt=note["alt"], credit=note["credit"])
            item["revision"] = digest(raw)
        self.paths = paths
        return list(items.values())

    def resolve(self, uid):
        require(isinstance(uid, str) and uid in self.paths, "素材已失效，请重新打开素材中心。", 404)
        path = safe(self.store.repo, self.paths[uid])
        require(path.is_file() and path.stat().st_size <= MAX_IMAGE, "源图已移除或尺寸无效。", 409)
        data = path.read_bytes()
        require(digest(data) == uid, "源图已更改，请重新打开素材中心。", 409)
        return data

    def thumbnail(self, uid):
        from content import write
        require(uid in self.paths, "素材不存在。", 404)
        cache = safe(self.store.private, f"thumbnails/{uid}.webp")
        if not cache.is_file():
            with Image.open(io.BytesIO(self.resolve(uid))) as image:
                image.thumbnail((480, 320))
                stream = io.BytesIO()
                ImageOps.exif_transpose(image).save(stream, "WEBP", quality=82)
                write(cache, stream.getvalue())
        return cache

    def describe(self, data):
        from content import read, write
        uid = data["id"]
        self.resolve(uid)
        path = safe(self.store.private, f"metadata/{uid}.json")
        require(data.get("revision") == digest(read(path)), "其他窗口已修改素材说明，请重新打开。", 409)
        alt, credit = annotations(data["alt"], data["credit"])
        raw = json.dumps(dict(alt=alt, credit=credit), ensure_ascii=False).encode()
        write(path, raw)
        return dict(revision=digest(raw), alt=alt, credit=credit)
