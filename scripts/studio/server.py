"""Local-only authoring UI. Run with Python 3.12+ from a trusted checkout."""
import argparse
import json
import mimetypes
import secrets
import subprocess
import threading
import traceback
import webbrowser
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

from common import Problem, checked, require, safe
from content import Store, agent_options, render
from media import Catalog
from history import History
from publishing import Preview, fingerprint, git, publish
from records import ICONS, CATEGORIES

HERE = Path(__file__).resolve().parent
HOST = "127.0.0.1"
ASSETS = {
    "/": HERE / "index.html", "/app.js": HERE / "app.js", "/style.css": HERE / "style.css",
    "/sky.webp": HERE.parents[1] / "assets/media/ai-pixel-world/sky-day.webp",
    "/owl.png": HERE.parents[1] / "assets/ai-pixel-world/owl.png",
    "/mono.woff2": HERE.parents[1] / "static/fonts/ai-product-studio/IBMPlexMono-Medium.woff2",
}


class Studio:
    def __init__(self, repo, workspace=""):
        self.store = Store(repo, workspace)
        self.preview = Preview(self.store)
        self.catalog = Catalog(self.store)
        self.history = History(self.store)
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()
        self.tickets = {}

    def call(self, action, d):
        if action == "library":
            return dict(rows=self.store.library(), agent=agent_options(self.store.repo), icons=ICONS, categories=CATEGORIES, workspace=self.store.workspace,
                        branch=git(self.store.repo, "branch", "--show-current"),
                        head=git(self.store.repo, "rev-parse", "HEAD"),
                        themes={k: t["label_zh"] for k, t in self.preview.themes.items()})
        if action == "load":
            return self.store.load(d["key"])
        if action == "render":
            return {"html": render(d)}
        if action == "preview":
            current = self.store.compare(d)
            files, _ = self.store.plan({**current, **d}, preview=True)
            return {"url": self.preview.build(d["key"], files, d["theme"])}
        with self.lock:
            if action in ("history", "compare", "restore", "undo"):
                return self.history.call(action, d)
            if action == "media":
                return self.catalog.scan()
            if action == "describe":
                return self.catalog.describe(d)
            if action == "reuse":
                return self.store.import_image(self.catalog.resolve(d["id"]))
            if action == "save":
                return self.store.save(d)
            if action == "discard":
                self.store.discard(d)
                return {}
            if action == "upload":
                return self.store.upload(d["image"])
            if action == "review":
                saved = self.store.compare(d)
                require(saved["rev"], "请先保存草稿。")
                files, changes = self.store.plan(saved)
                head = git(self.store.repo, "rev-parse", "HEAD")
                branch = git(self.store.repo, "branch", "--show-current")
                ticket = secrets.token_urlsafe(24)
                if len(self.tickets) >= 32:
                    self.tickets.pop(next(iter(self.tickets)))
                self.tickets[ticket] = ((saved["key"], saved["rev"], head), fingerprint(files))
                return dict(files=sorted(files), changes=changes, head=head, branch=branch, ticket=ticket)
            if action == "publish":
                expected = self.tickets.pop(d.get("ticket"), None)
                require(expected and expected[0] == (d["key"], d["rev"], d["head"]), "请重新核对发布清单。", 409)
                return publish(self.store, self.preview, d, expected[1])
        raise Problem("未知操作。", 404)


def snapshot(view):
    # Preserve typography and layout, but disable active content and navigation.
    page = BeautifulSoup(view.page.read_bytes(), "html.parser", from_encoding="utf8")
    for node in page.select("script, iframe, embed, object, base, meta[http-equiv], link:not([rel~=stylesheet])"):
        node.decompose()
    # Keep draft previews offline, including optional AI Lab math styles.
    for stylesheet in page.select("link[href]"):
        url = urlsplit(stylesheet["href"])
        if (url.scheme or url.netloc) and (url.scheme + "://" + url.netloc) != view.origin:
            stylesheet.decompose()
    for node in page.select("a, area, form, button, input, select, textarea"):
        node.attrs.pop("href", None)
        if node.name not in ("a", "area", "form"):
            node["disabled"] = ""
    if view.focus:
        if view.focus.startswith("#"):
            entry = page.find(id=view.focus[1:])
        else:
            entry = page.find(attrs={"data-entry": view.focus})
        require(entry, "预览找不到对应条目。")
        entry["id"] = "studio-focus"
        entry["style"] = "outline: 2px solid currentColor; outline-offset: 5px; scroll-margin-top: 12vh"
    directory = view.page.parent.relative_to(view.output).as_posix().removeprefix("reader-exports/")
    page.head.insert(0, page.new_tag("base", href=f"/{directory}/"))
    return page.encode("utf8")


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin" if not self.server.reader else "cross-origin")
        if self.server.reader:
            site = self.server.origin
            csp = (f"default-src 'none'; sandbox allow-same-origin; style-src {site} 'unsafe-inline'; "
                   f"font-src {site} data:; img-src {site} data:; frame-ancestors {self.server.admin}")
        else:
            self.send_header("X-Frame-Options", "DENY")
            csp = ("default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; "
                   "form-action 'none'; frame-src " + self.server.studio.preview.origin)
        self.send_header("Content-Security-Policy", csp)
        self.end_headers()
        self.wfile.write(data)

    def file(self, path):
        require(path.is_file(), "文件不存在。", 404)
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix == ".js":
            mime = "text/javascript"
        data = path.read_bytes()
        if self.server.reader and path.name == "oil-theme.css":
            # Use the theme's system fallback while a private draft is open.
            data = b"\n".join(line for line in data.splitlines()
                              if not line.startswith(b"@import url('https://fonts.googleapis.com/"))
        self.reply(data, mime)

    def handle_request(self, post=False):
        require(self.headers.get("Host") == self.server.origin[7:], "无效主机。", 403)
        app = self.server.studio
        path = unquote(urlsplit(self.path).path)
        if self.server.reader:
            view = app.preview
            require(not post and view.page and self.headers.get("Sec-Fetch-Site") != "cross-site",
                    "预览已失效。", 404)
            if path == view.url:
                return self.reply(snapshot(view), "text/html; charset=utf-8")
            if path == "/themes/matthewtrent/fonts/InterVariable.woff2":
                # Pages normally installs this font during the independent mirror build.
                return self.file(HERE.parents[1] / "clones/matthewtrent.me/fonts/InterVariable.woff2")
            file = safe(view.output, path.lstrip("/"))
            require(file.suffix.lower() in (".css", ".woff2", ".woff", ".ttf", ".webp", ".png",
                                            ".jpg", ".jpeg", ".svg", ".gif", ".avif"), "仅限预览资源。", 404)
            return self.file(file)
        if post:
            require(path.startswith("/api/") and self.headers.get("Origin") == self.server.origin
                    and self.headers.get("X-Studio") == app.token
                    and self.headers.get_content_type() == "application/json", "请刷新工作室页面。", 403)
            length = int(self.headers.get("Content-Length", 0))
            require(0 < length <= 12 * 1024 * 1024, "请求过大。", 413)
            data = json.loads(self.rfile.read(length))
            require(isinstance(data, dict), "请求格式无效。")
            result = app.call(path[5:], data)
            return self.reply(json.dumps(result, ensure_ascii=False).encode(), "application/json")
        if path == "/":
            return self.reply(ASSETS[path].read_bytes().replace(b"STUDIO_TOKEN", app.token.encode()), "text/html; charset=utf-8")
        if path in ASSETS:
            return self.file(ASSETS[path])
        if path.startswith("/gif/"):
            data = app.catalog.resolve(path[5:])
            require(data.startswith((b"GIF89a", b"GIF87a")), "只支持 GIF 动图。")
            return self.reply(data, "image/gif")
        if path.startswith("/thumb/"):
            return self.file(app.catalog.thumbnail(path[7:]))
        if path.startswith("/media/"):
            key, _, name = path[7:].rpartition("/images/")
            return self.file(app.store.image(checked(key), "images/" + name))
        raise Problem("找不到页面。", 404)

    def dispatch(self, post):
        try:
            return self.handle_request(post)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Problem as exc:
            status, msg = exc.status, str(exc)
        except (ValueError, KeyError, TypeError):
            status, msg = 400, "请检查输入格式。"
        except subprocess.TimeoutExpired:
            status, msg = 504, "操作超时。若正在发布，请先核对 GitHub 的提交记录。"
        except Exception:
            traceback.print_exc()
            status, msg = 500, "操作未完成，详情请查看本机工作室日志。"
        self.reply(json.dumps({"error": msg}).encode(), "application/json", status)

    def do_GET(self):
        self.dispatch(False)

    def do_POST(self):
        self.dispatch(True)

    def log_message(self, *args):
        pass


@contextmanager
def servers(repo, port=0, workspace=""):
    app = Studio(repo, workspace)
    with ThreadingHTTPServer((HOST, port), Handler) as admin, ThreadingHTTPServer((HOST, 0), Handler) as reader:
        for server in (admin, reader):
            server.studio = app
            server.origin = f"http://{HOST}:{server.server_port}"
            server.reader = server is reader
        reader.admin = admin.origin
        app.preview.origin = reader.origin
        threading.Thread(target=reader.serve_forever, daemon=True).start()
        try:
            yield admin
        finally:
            reader.shutdown()
            app.preview.close()


def serve(repo, port, launch=False, workspace=""):
    with servers(repo, port, workspace) as admin:
        print(f"YOYO Studio  {admin.origin}/", flush=True)
        if launch:
            webbrowser.open(admin.origin)
        admin.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=4176)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--workspace", default="", help="Isolate private drafts, uploads and history backups")
    args = parser.parse_args()
    serve(HERE.parents[1], args.port, args.open, args.workspace)
