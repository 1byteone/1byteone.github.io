"""Item-scoped views and checked, minimal edits to shared Hugo YAML."""
import json
import re
from copy import deepcopy
from urllib.parse import urlsplit

import yaml

from common import Problem, checked, digest, require, safe

PROFILE = ("name", "name_en", "role", "role_en", "bio", "bio_en", "location", "location_en",
           "skills", "github", "email")
SECTIONS = {"projects", "labs", "resources", "articles", "profile"}
ICONS = ("site.svg", "github.svg", "vue.svg", "docs.svg")
CATEGORIES = ("tool", "frontend", "ai")
RESOURCE = ("title", "title_en", "description", "description_en", "type", "type_en", "category", "icon")
DEMO = ("zh", "en", "theme", "target")
TARGET = re.compile(r"(?:[a-zA-Z0-9_-]+/)*(?:\?[\w-]+=[\w.+-]+(?:&[\w-]+=[\w.+-]+)*)?(?:#[\w-]+)?", re.ASCII)


def themes(repo):
    registry = yaml.safe_load(safe(repo, "data/theme_registry.yaml").read_bytes())
    return {t["id"]: t for t in registry["themes"] if t.get("available") and t.get("preview_path")}


AGENT_FILES = {"routes": "data/agent_roadmap.yaml", "scenes": "data/agent_lab.yaml"}
AGENT_FIELDS = {"routes": ("title", "weight", "question", "intro", "exercise"),
                "scenes": ("title", "chapter", "project", "question", "intro", "action", "takeaway")}


def agent_rows(repo, group):
    path = safe(repo, AGENT_FILES[group])
    return yaml.safe_load(path.read_bytes()) if path.is_file() else []


def shared_keys(repo):
    for group in AGENT_FILES:
        for item in agent_rows(repo, group):
            yield checked(f"shared/{group}/{item['id']}")
    if safe(repo, "data/site.yaml").is_file():
        yield "shared/site/profile"
        yield "shared/site/navigation"
    for kind in ("resources", "demos"):
        path = safe(repo, f"data/{kind}.yaml")
        if path.is_file():
            for item in yaml.safe_load(path.read_bytes())["items"]:
                yield checked(f"shared/{kind}/{item['id']}")


def scalar(value, field, complete, size=200):
    invalid = r"[\x00-\x09\x0b-\x1f\x7f]" if field.startswith(("description", "bio")) else r"[\x00-\x1f\x7f]"
    require(isinstance(value, str) and len(value) <= size and not re.search(invalid, value),
            f"{field} 格式无效或超过 {size} 字符。")
    require(not complete or value.strip(), f"请填写 {field}。")
    return value.strip()


def check_url(url):
    try:
        parts = urlsplit(url)
        valid = (url.startswith("https://") and parts.hostname and parts.username is None
                 and not re.search(r"[\s\\]", url) and "%" not in parts.netloc
                 and parts.port != 0)
    except ValueError:
        valid = False
    require(valid, "请填写不含账号或密码的完整 HTTPS 网址。")


def dump(value):
    # JSON values are valid flow-style YAML, even for dates and yes/no strings.
    return json.dumps(value, ensure_ascii=False)


def node_at(node, name):
    matches = [v for k, v in node.value if k.value == name]
    require(len(matches) == 1, f"数据字段 {name} 缺失或重复。")
    return matches[0]


def patch_mapping(text, node, changes):
    edits = []
    for key, value in changes.items():
        if any(k.value == key for k, _ in node.value):
            n = node_at(node, key)
            edits.append((n.start_mark.index, n.end_mark.index, dump(value)))
        else:
            require(not node.flow_style, "无法安全添加行内字段。")
            last = node.value[-1][1].end_mark.index
            end = text.find("\n", last)
            pos = end if end >= 0 else len(text)
            edits.append((pos, pos, "\n" + " " * node.start_mark.column + key + ": " + dump(value)))
    for start, end, replacement in sorted(edits, reverse=True):
        text = text[:start] + replacement + text[end:]
    return text


class Record:
    @staticmethod
    def path(key):
        require(checked(key).startswith("shared/"), "不是公共数据。")
        group = key.split("/")[1]
        return AGENT_FILES.get(group, f"data/{group}.yaml")

    def __init__(self, repo, key, *, snapshot=None):
        self.repo, self.key = repo, key
        self.file = self.path(key)
        self.text = safe(repo, self.file).read_text(encoding="utf8") if snapshot is None else snapshot
        self.source = yaml.safe_load(self.text)
        _, group, self.slug = key.split("/")
        self.kind = self.slug if group == "site" else group
        self.linked = False
        if group == "site":
            self.field = "identity" if self.kind == "profile" else "navigation"
            self.original = self.source["site"][self.field]
        else:
            items = self.source if group in AGENT_FILES else self.source["items"]
            by_id = {item["id"]: i for i, item in enumerate(items)}
            require(len(items) == len(by_id), f"{self.file} 有重复 ID。", 409)
            self.index = by_id.get(self.slug)
            if group in AGENT_FILES:
                require(self.index is not None, "未注册的学习路线或交互实验。", 404)
            self.original = items[self.index] if self.index is not None else None
            self.linked = self.kind == "resources" and (self.original or {}).get("identity") == "github"

    def values(self):
        data = self.original or {}
        if self.kind in AGENT_FIELDS:
            return {k: data[k] for k in AGENT_FIELDS[self.kind]}
        if self.kind == "navigation":
            return {"rows": [{k: row[k] for k in ("key", "zh", "en")} for row in data]}
        if self.kind == "profile":
            return {k: data[k] for k in PROFILE}
        if self.kind == "resources":
            result = {k: data.get(k, "") for k in RESOURCE}
            if not self.linked:
                result["url"] = data.get("url", "")
            if not data:
                result.update(icon=ICONS[0], category=CATEGORIES[0])
        else:
            result = {k: data.get(k, "") for k in DEMO}
        result["draft"] = data.get("draft", False)
        return result

    def form(self):
        return dict(values=self.values(), kind=self.kind, linked=self.linked,
                    base=digest(dump(self.original).encode()) if self.original is not None else "",
                    exists=self.original is not None, sourceDraft=False,
                    date="", translationKey="", featured=False)

    def describe(self, data):
        v = data["values"]
        if self.kind in AGENT_FILES:
            title, en, tags = v["title"], v["title"], [self.slug, v.get("project", ""), v.get("chapter", "")]
        elif self.kind == "navigation":
            title, en, tags = "公共目录导航", "Library navigation", [r["zh"] for r in v["rows"]]
        elif self.kind == "profile":
            title, en, tags = v["name"], v["name_en"], v["skills"]
        elif self.kind == "resources":
            title, en, tags = v["title"], v["title_en"], [v["type"], v["type_en"], v["category"]]
        else:
            title, en, tags = v["zh"], v["en"], [v["theme"], v["target"]]
        data.update(title=title or self.slug, title_en=en or self.slug, tags=tags, hidden=v.get("draft", False))

    def validate(self, values, complete=True):
        require(isinstance(values, dict) and values.keys() == self.values().keys(), "公共字段缺失或超出允许范围。")
        if self.kind == "navigation":
            rows = values["rows"]
            require(isinstance(rows, list) and len(rows) == len(SECTIONS)
                    and all(isinstance(r, dict) and r.keys() == {"key", "zh", "en"}
                            and isinstance(r["key"], str) for r in rows)
                    and {r["key"] for r in rows} == SECTIONS, "导航必须保留五个分区，每个分区仅出现一次。")
            return {"rows": [dict(key=r["key"], zh=scalar(r["zh"], "中文名称", complete, 40),
                                  en=scalar(r["en"], "英文名称", complete, 60)) for r in rows]}
        result = {}
        for key, value in values.items():
            if key == "weight":
                require(type(value) is int and 1 <= value <= 9999, "章节排序须为 1–9999 的整数。")
                result[key] = value
            elif key == "draft":
                require(isinstance(value, bool), "显示状态无效。")
                result[key] = value
            elif key == "skills":
                require(isinstance(value, list) and len(value) <= 40 and (value or not complete), "请填写 1–40 项技能。")
                result[key] = list(dict.fromkeys(scalar(v, "技能", True, 80) for v in value))
            else:
                size = 2000 if key in ("intro", "exercise", "takeaway") or key.startswith(("description", "bio", "url")) else 200
                result[key] = scalar(value, key, complete, size)
        if self.kind == "scenes":
            require(result["chapter"] in {r["id"] for r in agent_rows(self.repo, "routes")}, "实验所选章节不存在。")
        if self.kind == "routes":
            require(not any(r["weight"] == result["weight"] and r["id"] != self.slug for r in self.source),
                    "该章节排序已占用，请在相邻编号之间选择。")
        if self.kind == "profile" and complete:
            require(re.fullmatch(r"https://github\.com/[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/?", result["github"]),
                    "请填写 GitHub 个人主页，例如 https://github.com/username。")
            require(re.fullmatch(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", result["email"]), "请填写有效的公开邮箱。")
        if self.kind == "resources":
            require(result["category"] in CATEGORIES and result["icon"] in ICONS, "资源类别或图标无效。")
            if not self.linked and result["url"]:
                check_url(result["url"])
        if self.kind == "demos":
            if result["theme"]:
                require(result["theme"] in themes(self.repo), "请选择注册表中可用的主题。")
            require(TARGET.fullmatch(result["target"]), "Demo 仅支持站内相对目录、查询参数和锚点。")
        return result

    def plan(self, values):
        values = self.validate(values)
        source = deepcopy(self.source)
        tree = yaml.compose(self.text)
        text = self.text
        before = self.values()
        changes = {k: v for k, v in values.items() if v != before[k] or self.original is None}
        if self.kind in AGENT_FILES:
            source[self.index].update(changes)
            text = patch_mapping(text, tree.value[self.index], changes)
        elif self.kind == "navigation":
            old = {r["key"]: r for r in self.original}
            rows = [{**old[r["key"]], **r} for r in values["rows"]]
            source["site"]["navigation"] = rows
            nodes = node_at(node_at(tree, "site"), "navigation").value
            for i in reversed(range(len(nodes))):
                if rows[i] != self.original[i]:
                    n = nodes[i]
                    text = text[:n.start_mark.index] + dump(rows[i]) + text[n.end_mark.index:]
        elif self.kind == "profile":
            if "github" in changes and "github_label" in self.original:
                changes["github_label"] = changes["github"].removeprefix("https://").rstrip("/")
                before["github_label"] = self.original["github_label"]
            source["site"]["identity"].update(changes)
            text = patch_mapping(text, node_at(node_at(tree, "site"), "identity"), changes)
        elif self.original is None:
            item = {"id": self.slug, **values}
            source["items"].append(item)
            text = text.rstrip("\n") + "\n  - " + "\n    ".join(k + ": " + dump(v) for k, v in item.items()) + "\n"
        else:
            source["items"][self.index].update(changes)
            text = patch_mapping(text, node_at(tree, "items").value[self.index], changes)
        try:
            require(yaml.safe_load(text) == source, "修改超出当前条目，已阻止写入。")
        except yaml.YAMLError:
            raise Problem("数据文件格式无法安全修改。")
        diff = [dict(field=k, old=before.get(k) if self.original else None, new=v) for k, v in changes.items()]
        return {self.file: text.encode()}, diff
