"""Isolated Hugo previews and single-bundle fast-forward publication."""
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

import yaml

from content import Problem, checked, read, require, safe


class Preview:
    def __init__(self, store):
        self.store = store
        self.lock = threading.Lock()
        self.temp = None
        self.url = None
        self.page = None
        self.output = None
        self.origin = ""
        registry = yaml.safe_load((store.repo / "data/theme_registry.yaml").read_text(encoding="utf8"))
        self.themes = {t["id"]: t for t in registry["themes"] if t.get("available") and t.get("preview_path")}

    def close(self):
        if self.temp:
            self.temp.cleanup()
            self.temp = None

    def build(self, key, files, theme=None):
        lang, kind, slug = checked(key).split("/")
        require(not theme or theme in self.themes, "主题不存在。")
        require((theme, lang, kind) != ("termfolio", "zh", "blog"), "中文 Termfolio 文章需要 Next.js 完整构建。")
        export = theme in ("matthewtrent", "termfolio", "ai-lab")
        prefix = self.themes[theme]["preview_path"].strip("/") if theme else ""
        env = "production" if not theme or export else prefix.removeprefix("themes/").removeprefix("engineer-terminal/").replace("/", "-")
        require(env == "production" or (self.store.repo / "config" / env).is_dir(), "找不到对应的 Hugo 配置。")
        require(self.lock.acquire(blocking=False), "已有构建正在进行，请稍后再试。", 409)
        try:
            return self._build(key, files, env, prefix if export else "")
        finally:
            self.lock.release()

    def _build(self, key, files, env, export):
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
            for name, data in files.items():
                target = safe(base, "content/" + key + "/" + name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            cmd = [hugo, "--environment", env, "--configDir", str(config), "--destination", str(output),
                   "--baseURL", self.origin + "/", "--minify"]
            if env != "production" or export:
                cmd.extend(["--buildFuture", "--buildDrafts"])
            res = subprocess.run(cmd, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 timeout=150, encoding="utf8", errors="replace")
            if res.returncode:
                raise Problem("Hugo 构建失败，请检查短代码及资源。\n" + res.stdout[-1100:])
            lang, kind, slug = key.split("/")
            parts = ["en"] if lang == "en" else []
            if export:
                parts = ["reader-exports", *([*parts, export] if export == "ai-lab" else [export, *parts])]
            page = output.joinpath(*parts, kind, slug, "index.html")
            require(page.is_file(), "页面未生成。请核对发布日期、过期时间和路由配置。")
            self.close()
            self.temp, self.output, self.page = current, output, page
            self.url = "/" + secrets.token_hex(18) + "/"
            return self.origin + self.url
        except Exception:
            current.cleanup()
            raise


def git(repo, *args, env=None, data=None):
    command = ["git", "-c", "core.quotepath=false", *args]
    process = subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             cwd=repo, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})}, timeout=75)
    if process.returncode:
        # Remote errors can contain credentials or full URLs. Do not send them to the browser.
        raise Problem(f"Git {args[0]} 失败。请检查网络、登录、仓库权限和分支状态。草稿已保留。", 409)
    return process.stdout.decode("utf8").strip()


def publish(store, preview, request):
    """Only the exact saved revision reviewed in the publish dialog may be pushed."""
    d = store.compare(request)
    key = d["key"]
    require(d["rev"] and request.get("confirm") == key, "请确认保存的稿件。")
    files = store.bundle(d)
    repo = store.repo
    folder = "content/" + key + "/"
    head = git(repo, "rev-parse", "HEAD")
    require(head == request.get("head"), "分支已更新，请刷新后重新确认。", 409)

    def preflight():
        require(git(repo, "branch", "--show-current") == "main" and git(repo, "rev-parse", "HEAD") == head,
                "请在已同步的 main 分支发布。", 409)
        require(not git(repo, "diff", "--cached", "--name-only"), "暂存区已有改动，请先处理。", 409)
        require(not git(repo, "status", "--porcelain", "--untracked-files=all", "--", folder),
                "目标目录有外部修改，未覆盖。", 409)
        store.compare(request)

    preflight()
    require(git(repo, "remote", "get-url", "origin") == git(repo, "remote", "get-url", "--push", "--all", "origin"),
            "origin 的读取与推送地址不一致，请检查仓库配置。", 409)
    remote = git(repo, "ls-remote", "--exit-code", "origin", "refs/heads/main").split()[0]
    require(remote == head, "远端 main 与本地不同步，请先同步再发布。", 409)
    paths = {folder + name: data for name, data in files.items()}
    for path, data in paths.items():
        previous = read(safe(repo, path))
        require(previous is None or path.endswith("/index.md") or previous == data, "图片路径已被占用。")
        require(previous is None or git(repo, "ls-files", "--", path), "目标位置存在未跟踪文件。")
    preview.build(key, files)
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
