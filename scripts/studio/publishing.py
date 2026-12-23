"""Isolated Hugo previews and item-scoped fast-forward publication."""
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

import yaml
from bs4 import BeautifulSoup
from urllib.parse import urlsplit

from common import Problem, digest, require, safe
from content import parts, read
from records import themes


def fingerprint(files):
    return tuple(sorted((path, digest(data)) for path, data in files.items()))


def environment(theme):
    path = theme["preview_path"].strip("/").removeprefix("themes/")
    return path.removeprefix("engineer-terminal/").replace("/", "-")


def verify_target(root, url):
    link = urlsplit(url)
    require(not link.scheme and not link.netloc and link.path.startswith("/") and "\\" not in url,
            "Demo 目标必须是站内页面。")
    page = safe(root, link.path.lstrip("/") + "index.html")
    require(page.is_file(), f"未生成 Demo 页面 {link.path}，请核对双语入口。")
    if link.fragment:
        html = BeautifulSoup(page.read_bytes(), "html.parser", from_encoding="utf8")
        require(html.find(id=link.fragment), f"Demo 页面缺少锚点 {url}。")


def verify_catalog(base, kind, slug):
    data = base / "data"
    record = None
    if kind in ("resources", "demos"):
        rows = yaml.safe_load((data / f"{kind}.yaml").read_bytes())["items"]
        record = next(r for r in rows if r["id"] == slug)
    site = yaml.safe_load((data / "site.yaml").read_bytes())["site"]
    registry = themes(base)
    for lang in ("zh", "en"):
        catalog = json.loads((base / f"public/catalog/{lang}.json").read_bytes())
        suffix = "_en" if lang == "en" else ""
        if kind == "site":
            if slug == "navigation":
                expected = [dict(id=r["key"], title=r[lang]) for r in site["navigation"]]
                require(catalog["navigation"] == expected, "导航预览未应用本次修改。")
            else:
                for k in ("name", "role", "bio", "location", "skills", "github", "email"):
                    field = k if k in ("skills", "github", "email") else k + suffix
                    require(catalog["profile"][k] == site["identity"][field], "个人资料预览不一致。")
            continue
        group, prefix = ("labs", "demo") if kind == "demos" else ("resources", "resource")
        matches = [r for r in catalog[group] if r["id"] == prefix + ":" + slug]
        if record.get("draft"):
            require(not matches, "隐藏条目仍出现在目录中。")
            continue
        require(len(matches) == 1, "双语目录缺少条目或 ID 重复。")
        row = matches[0]
        if kind == "resources":
            url = site["identity"]["github"] if record.get("identity") == "github" else record["url"]
            expected = dict(title=record["title" + suffix], type=record["type" + suffix],
                            summary=record["description" + suffix], url=url, category=record["category"])
            require(all(row[k] == v for k, v in expected.items()), "资源预览不一致。")
        else:
            theme = registry[record["theme"]]
            home = theme["preview_path"]
            if lang == "en":
                home = theme.get("preview_path_en") or home + "en/"
            require(row["title"] == record[lang] and row["url"] == home + record["target"],
                    "Demo 预览入口不一致。")
    return record


class Preview:
    def __init__(self, store):
        self.store = store
        self.lock = threading.Lock()
        self.temp = None
        self.url = None
        self.page = None
        self.output = None
        self.origin = ""
        self.themes = themes(store.repo)
        self.focus = None

    def close(self):
        if self.temp:
            self.temp.cleanup()
            self.temp = None

    def build(self, key, files, theme=None):
        lang, kind, slug = parts(key)
        if kind in ("routes", "scenes"):
            require(theme in (None, "zh"), "工程专题仅提供中文预览。")
        if lang == "shared":
            require(theme in (None, "zh", "en"), "请选择中文或英文目录。")
            lang, theme = theme or "zh", None
        if kind.startswith("ai-lab/"):
            require(theme in (None, "ai-lab"), "实验正文请使用 AI Lab 预览。")
            theme = None
        require(not theme or theme in self.themes, "主题不存在。")
        require((theme, lang, kind) != ("termfolio", "zh", "blog"), "中文 Termfolio 文章需要 Next.js 完整构建。")
        export = theme in ("matthewtrent", "termfolio", "ai-lab")
        prefix = self.themes[theme]["preview_path"].strip("/") if theme else ""
        env = "production" if not theme or export else environment(self.themes[theme])
        require(env == "production" or (self.store.repo / "config" / env).is_dir(), "找不到对应的 Hugo 配置。")
        require(self.lock.acquire(blocking=False), "已有构建正在进行，请稍后再试。", 409)
        try:
            return self._build(key, files, env, prefix if export else "", lang)
        finally:
            self.lock.release()

    def _build(self, key, files, env, export, lang):
        repo = self.store.repo
        hugo = shutil.which("hugo.exe" if os.name == "nt" else "hugo")
        require(hugo, "请先安装 Hugo Extended，并加入 PATH。")
        current = tempfile.TemporaryDirectory(prefix="yoyo-studio-")
        base = Path(current.name).resolve()
        try:
            content = base / "content"
            config = base / "config"
            output = base / "public"
            shutil.copytree(repo / "content", content)
            shutil.copytree(repo / "config", config)
            for file in config.rglob("languages.yaml"):
                source = file.read_text(encoding="utf8")
                file.write_text(source.replace("contentDir: content/", f"contentDir: {content.as_posix()}/"), encoding="utf8")
            shared = key.startswith("shared/")
            if shared:
                shutil.copytree(repo / "data", base / "data")
                for module in config.rglob("module.yaml"):
                    with module.open("a", encoding="utf8") as stream:
                        stream.write(f"\n  - source: {(base / 'data').as_posix()}\n    target: data\n")
            for name, data in files.items():
                target = safe(base, name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            def build(environment_name, destination, path="/", drafts=False):
                cmd = [hugo, "--environment", environment_name, "--configDir", str(config),
                       "--destination", str(destination), "--baseURL", self.origin + path, "--minify"]
                if drafts:
                    cmd.extend(["--buildFuture", "--buildDrafts"])
                res = subprocess.run(cmd, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     timeout=180, encoding="utf8", errors="replace")
                if res.returncode:
                    raise Problem("Hugo 构建失败，请检查短代码及资源。\n" + res.stdout[-1100:])

            build(env, output, drafts=bool(env != "production" or export))
            _, kind, slug = parts(key)
            folders = ["en"] if lang == "en" else []
            focus = None
            if kind in ("routes", "scenes"):
                section = "agent-roadmap" if kind == "routes" else "agent-lab"
                page = output / section / "index.html"
                focus = "#" + slug
                require(page.is_file(), "未生成专题页面。")
                html = BeautifulSoup(page.read_bytes(), "html.parser", from_encoding="utf8")
                block = html.find("section", id=slug)
                records = yaml.safe_load((base / self.store.source(key).relative_to(repo)).read_bytes())
                row = next(r for r in records if r["id"] == slug)
                title = block.h2.get_text() if block and block.h2 else ""
                require(title.split() == row["question"].split(), "专题预览与编辑内容不一致。")
            elif shared:
                row = verify_catalog(base, kind, slug)
                page = output.joinpath(*folders, "library", "index.html")
                if kind == "site":
                    focus = "author:me" if slug == "profile" else None
                elif not row.get("draft"):
                    focus = ("demo:" if kind == "demos" else "resource:") + slug
                    if kind == "demos":
                        demo = themes(base)[row["theme"]]
                        prefix = demo["preview_path"]
                        root = output
                        if row["theme"] in ("matthewtrent", "termfolio"):
                            root = output / "reader-exports"
                        elif row["theme"] != "ai-lab":
                            name = environment(demo)
                            require((config / name).is_dir(), "找不到 Demo 主题的 Hugo 配置。")
                            build(name, safe(output, prefix.strip("/")), prefix)
                        for home in (prefix, demo.get("preview_path_en") or prefix + "en/"):
                            verify_target(root, home + row["target"])
            else:
                if export:
                    folders = ["reader-exports", *([*folders, export] if export == "ai-lab" else [export, *folders])]
                page = output.joinpath(*folders, kind, slug, "index.html")
            require(page.is_file(), "页面未生成。请核对发布日期、过期时间和路由配置。")
            self.close()
            self.temp, self.output, self.page = current, output, page
            self.focus = focus
            self.url = "/" + secrets.token_hex(18) + "/"
            anchor = "#studio-focus" if focus else "#resources" if kind == "resources" else "#labs" if kind == "demos" else ""
            return self.origin + self.url + anchor
        except Exception:
            current.cleanup()
            raise


def git(repo, *args, env=None, data=None, strip=True):
    command = ["git", "-c", "core.quotepath=false", *args]
    process = subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             cwd=repo, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})}, timeout=75)
    if process.returncode:
        # Remote errors can contain credentials or full URLs. Do not send them to the browser.
        raise Problem(f"Git {args[0]} 失败。请检查网络、登录、仓库权限和分支状态。草稿已保留。", 409)
    output = process.stdout.decode("utf8")
    return output.strip() if strip else output


def publish(store, preview, request, reviewed):
    """Only the exact saved revision reviewed in the publish dialog may be pushed."""
    d = store.compare(request)
    key = d["key"]
    require(d["rev"] and request.get("confirm") == key, "请确认保存的稿件。")
    paths, _ = store.plan(d)
    require(fingerprint(paths) == reviewed, "发布内容已变更，请重新核对。", 409)
    repo = store.repo
    target = d["path"]
    scope = ["content/" + key + "/"] if target.endswith("/index.md") else list(paths)
    head = git(repo, "rev-parse", "HEAD")
    require(head == request.get("head"), "分支已更新，请刷新后重新确认。", 409)

    def preflight():
        require(git(repo, "branch", "--show-current") == "main" and git(repo, "rev-parse", "HEAD") == head,
                "请在已同步的 main 分支发布。", 409)
        require(not git(repo, "diff", "--cached", "--name-only"), "暂存区已有改动，请先处理。", 409)
        require(not git(repo, "status", "--porcelain", "--untracked-files=all", "--", *scope),
                "目标目录有外部修改，未覆盖。", 409)
        store.compare(request)

    preflight()
    require(git(repo, "remote", "get-url", "origin") == git(repo, "remote", "get-url", "--push", "--all", "origin"),
            "origin 的读取与推送地址不一致，请检查仓库配置。", 409)
    remote = git(repo, "ls-remote", "--exit-code", "origin", "refs/heads/main").split()[0]
    require(remote == head, "远端 main 与本地不同步，请先同步再发布。", 409)
    for path, data in paths.items():
        previous = read(safe(repo, path))
        require(previous is None or path == target or previous == data, "图片路径已被占用。")
        require(previous is None or git(repo, "ls-files", "--", path), "目标位置存在未跟踪文件。")
    preview.build(key, paths)
    # Build the commit against HEAD in a temporary index. No working files
    # or staged edits are changed if the push is rejected or times out.
    with tempfile.TemporaryDirectory(prefix="studio-index-") as temp:
        env = {"GIT_INDEX_FILE": str(Path(temp) / "index")}
        git(repo, "read-tree", head, env=env)
        for path, data in paths.items():
            blob = git(repo, "hash-object", "-w", "--stdin", data=data)
            git(repo, "update-index", "--add", "--cacheinfo", "100644", blob, path, env=env)
        tree = git(repo, "write-tree", env=env)
        changed = set(git(repo, "diff", "--name-only", head, tree).splitlines())
        require(changed and changed <= set(paths), "没有可发布的变化，或文件超出范围。")
        sha = git(repo, "commit-tree", tree, "-p", head, "-m", "Publish " + key)
    preflight()
    try:
        git(repo, "push", "origin", sha + ":refs/heads/main")
    except (Problem, subprocess.TimeoutExpired):
        raise Problem(f"推送未能确认。请先核对远端 main 是否包含 {sha[:12]}，勿重复发布。草稿已保留。", 409)
    # A user could edit the worktree during the network request. Never reset it.
    synced = False
    try:
        preflight()
        git(repo, "merge", "--ff-only", sha)
        if store.load(key)["rev"] == d["rev"]:
            store.draft(key).unlink(missing_ok=True)
            synced = True
    except (Problem, OSError, subprocess.TimeoutExpired):
        pass
    return dict(sha=sha, synced=synced, files=sorted(changed))
