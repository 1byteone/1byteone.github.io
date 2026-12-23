"""Offline regression tests. All writes and Git remotes stay in temporary folders."""
import base64
import io
import tempfile
import unittest
import shutil

import yaml
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from content import Problem, Store, checked, parse, render, safe
from publishing import git, verify_target
from server import Studio

ROOT = Path(__file__).resolve().parents[2]
KEY = "zh/blog/studio-test"


def picture(color="red"):
    stream = io.BytesIO()
    Image.new("RGB", (10, 20), color).save(stream, "PNG")
    return base64.b64encode(stream.getvalue()).decode()


class DraftTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        self.store = Store(self.repo)

    def form(self, key=KEY):
        return dict(self.store.load(key), title="测试", body="正文", date="2025-03-01")

    def test_paths_and_slug_collision(self):
        for key in ["../test", "zh/blog/../../file", "zh/blog/con", "en/blog/A", "zh/blog/a:b"]:
            with self.assertRaises(Problem):
                checked(key)
        with self.assertRaises(Problem):
            safe(self.repo, "dir/../draft")
        self.store.source(KEY).parent.mkdir(parents=True)
        with self.assertRaisesRegex(Problem, "占用"):
            self.store.bundle(self.form())

    def test_revisions_and_conflict(self):
        initial = self.form()
        first = self.store.save(initial)
        self.assertFalse(self.store.source(KEY).exists())
        with self.assertRaisesRegex(Problem, "另一个窗口"):
            self.store.save(initial)
        second = self.store.save(dict(first, title="第二版"))
        with self.assertRaises(Problem):
            self.store.discard(first)
        source = self.store.source(KEY)
        source.parent.mkdir(parents=True)
        source.write_bytes(b"---\ntitle: External\n---\nHello")
        self.assertTrue(self.store.load(KEY)["conflict"])
        with self.assertRaises(Problem):
            self.store.save(second)
        self.store.discard(second)
        self.assertEqual(self.store.load(KEY)["title"], "External")

    def test_nested_metadata_and_partial_update(self):
        key = "zh/projects/ai-passage-creator"
        original = (ROOT / "content" / key / "index.md").read_bytes()
        source = self.store.source(key)
        source.parent.mkdir(parents=True)
        source.write_bytes(original)
        initial = self.store.load(key)
        saved = self.store.save(dict(key=key, rev="", base=initial["base"], title="改名"))
        after = parse(self.store.bundle(saved)["index.md"])[0]
        self.assertEqual(after, dict(parse(original)[0], title="改名"))
        self.assertEqual(source.read_bytes(), original)

    def test_existing_pages_round_trip(self):
        (self.repo / "data").mkdir(exist_ok=True)
        for name in ("agent_lab.yaml", "agent_roadmap.yaml"):
            shutil.copyfile(ROOT / "data" / name, self.repo / "data" / name)
        for lang in ("zh", "en"):
            for section in ("projects", "blog"):
                for page in (ROOT / "content" / lang / section).glob("*/index.md"):
                    key = f"{lang}/{section}/{page.parent.name}"
                    original = page.read_bytes().replace(b"\r\n", b"\n")
                    if parse(original)[0].get("draft"):
                        continue
                    source = self.store.source(key)
                    source.parent.mkdir(parents=True)
                    source.write_bytes(original)
                    for name in page.parent.glob("images/*"):
                        if name.is_file():
                            target = source.parent / "images" / name.name
                            target.parent.mkdir(exist_ok=True)
                            target.write_bytes(name.read_bytes())
                    loaded = self.store.load(key)
                    self.assertEqual(self.store.bundle(loaded, preview=True)["index.md"], original, key)

    def test_images_and_escaped_preview(self):
        name = self.store.upload(picture())["name"]
        unused = self.store.upload(picture("blue"))["name"]
        form = dict(self.form(), body=f"![图]({name})\n\n`![代码]({unused})`\n\n<script>alert(0)</script>")
        self.assertEqual(set(self.store.bundle(form)), {"index.md", name})
        self.assertNotIn("<script>", render(form))
        self.assertIn(f"/media/{KEY}/{name}", render(form))
        with self.assertRaises(Problem):
            self.store.upload("YnJva2Vu")
        with self.assertRaises(Problem):
            self.store.bundle(dict(form, body="![图](images/lost.png)"))

    def test_preview_table_alignment_uses_local_css(self):
        table = "| A | B | C | D |\n| :--- | :---: | ---: | --- |\n| a | b | c | <i> |"
        markup = render(dict(self.form(), body=table))
        self.assertNotIn("style=", markup)
        for align in ("left", "center", "right"):
            for tag in ("th", "td"):
                self.assertIn(f'<{tag} class="md-{align}">', markup)
        self.assertIn("<td>&lt;i&gt;</td>", markup)

    def test_translation_and_date(self):
        self.assertEqual(parse(self.store.bundle(self.form())["index.md"])[0]["tags"], [])
        self.store.save(dict(self.form(), translationKey="pair"))
        self.store.bundle(dict(self.form("en/blog/another"), translationKey="pair"))
        for key in ("zh/blog/duplicate", "en/projects/another"):
            with self.assertRaisesRegex(Problem, "冲突"):
                self.store.bundle(dict(self.form(key), translationKey="pair"))
        future = dict(self.form(), date="2999-10-20", picked=True)
        with self.assertRaises(Problem):
            self.store.bundle(future)
        self.assertTrue(parse(self.store.bundle(future, preview=True)["index.md"])[0]["picked"])


    def test_workspace_isolation_and_common_kit(self):
        from media import Catalog
        for bad in ("../other", "test/a", "x:y", "aux", "a" * 33):
            with self.assertRaises(Problem):
                Store(self.repo, bad)
        other = Store(self.repo, "p22")
        self.store.kit.mkdir()
        (self.store.kit / "item.png").write_bytes(base64.b64decode(picture()))
        private = other.upload(picture("green"))
        other.save(dict(self.form(), body=f"![新图]({private['name']})"))
        self.assertFalse(self.store.draft(KEY).exists())
        with self.assertRaises(Problem):
            self.store.image(KEY, private["name"])
        self.assertEqual(len(Catalog(self.store).scan()), 1)
        catalog = Catalog(other)
        rows = catalog.scan()
        self.assertEqual(len(rows), 2)
        item = next(r for r in rows if r["id"] == private["id"])
        self.assertEqual(item["refs"][0]["key"], KEY)
        self.assertEqual(catalog.resolve(item["id"]), base64.b64decode(picture("green")))
        self.assertEqual(next(r for r in rows if r is not item)["sources"][0]["type"], "kit")

    def test_catalog_reuse_dedup_and_notes(self):
        from media import Catalog
        catalog = Catalog(self.store)
        source = self.store.source("zh/blog/first")
        source.parent.mkdir(parents=True)
        source.write_bytes(b"---\ntitle: first\ndate: 2025-01-01\n---\n\nFirst\n")
        data = base64.b64decode(picture())
        (source.parent / "featured.png").write_bytes(data)
        kit = self.store.private / "kit"
        kit.mkdir()
        (kit / "item.png").write_bytes(data)
        unused = self.store.upload(picture("blue"))
        rows = catalog.scan()
        self.assertEqual(len(rows), 2)
        selected = next(r for r in rows if r["refs"])
        self.assertEqual(len(selected["sources"]), 2)
        self.assertEqual(selected["refs"][0]["key"], "zh/blog/first")
        self.assertEqual(next(r for r in rows if not r["refs"])["id"], unused["id"])
        note = dict(selected, alt="插图", credit="Author")
        catalog.describe(note)
        with self.assertRaises(Problem):
            catalog.describe(note)
        self.assertTrue(catalog.thumbnail(selected["id"]).is_file())
        name = self.store.import_image(catalog.resolve(selected["id"]))["name"]
        saved = self.store.save(dict(self.form(), listing_image=name, cover_alt="封面",
                                     cover_credit="YOYO", body=f"![插图]({name})"))
        files = self.store.bundle(saved)
        self.assertEqual(set(files), {"index.md", name})
        self.assertEqual(files[name], data)
        self.assertEqual(parse(files["index.md"])[0]["cover_credit"], "YOYO")
        row = next(r for r in catalog.scan() if r["id"] == selected["id"])
        self.assertEqual(row["credit"], "Author")
        self.assertEqual(sum(r["draft"] for r in row["refs"]), 2)
        self.assertEqual(source.read_bytes().count(b"YOYO"), 0)
        self.assertEqual(set(self.store.bundle(dict(saved, body="no image", listing_image=""))), {"index.md"})

    def test_catalog_ids_paths_and_retired_content(self):
        from media import Catalog
        catalog = Catalog(self.store)
        for slug in ("ai-passage-creator", "zznursing"):
            data = (ROOT / "content/zh/projects" / slug / "featured.png").read_bytes()
            with self.assertRaises(Problem):
                self.store.import_image(data)
            folder = self.store.source(KEY).parent / "images"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "copy.png").write_bytes(data)
            with self.assertRaises(Problem):
                self.store.bundle(dict(self.form(), body="![x](images/copy.png)"))
        for path in ["../", "images/../../a.png", "media/ai-lab/library/file.png", "images/file.svg"]:
            with self.assertRaises(Problem):
                self.store.save(dict(self.form(), listing_image=path))
        img = self.store.upload(picture())
        catalog.scan()
        (self.store.private / img["name"]).write_bytes(b"changed")
        for uid in (img["id"], "../data/site.yaml", "f" * 64):
            with self.assertRaises(Problem):
                catalog.resolve(uid)

    def test_gif_body_only_and_limits(self):
        stream = io.BytesIO()
        frames = [Image.new("RGB", (8, 8), n) for n in range(1, 4)]
        frames[0].save(stream, "GIF", save_all=True, append_images=frames[1:], duration=200, loop=0)
        raw = stream.getvalue()
        name = self.store.import_image(raw)["name"]
        self.assertTrue(name.endswith(".gif"))
        self.assertEqual(self.store.bundle(dict(self.form(), body=f'![hello]({name} "credit")'))[name], raw)
        with self.assertRaises(Problem):
            self.store.bundle(dict(self.form(), listing_image=name, cover_alt="x"))
        stream = io.BytesIO()
        frames[0].save(stream, "GIF", save_all=True, append_images=frames * 42, duration=200)
        with self.assertRaises(Problem):
            self.store.import_image(stream.getvalue())

    def test_lab_image_scope_and_legacy_draft(self):
        key = "zh/ai-lab/experiments/retrieval-evaluation-plan"
        source = self.repo / f"content/{key}.md"
        source.parent.mkdir(parents=True)
        shutil.copy(ROOT / f"content/{key}.md", source)
        doc = self.store.load(key)
        import json
        self.store.draft(key).parent.mkdir(exist_ok=True)
        self.store.draft(key).write_text(json.dumps(dict(base=doc["base"], title="legacy")))
        draft = self.store.load(key)
        self.assertEqual(draft["cover_credit"], doc["cover_credit"])
        name = self.store.upload(picture())["name"]
        files, _ = self.store.plan(dict(draft, cover=name, cover_alt="新图", cover_credit="出处"))
        self.assertEqual(set(files), {f"content/{key}.md", f"content/{key}/{name}"})
        self.assertEqual(parse(files[f"content/{key}.md"])[0]["cover"], name)
        self.assertNotIn(name, source.read_text(encoding="utf8"))

    def test_case_cover_reset_never_exposes_retired_featured(self):
        from history import page_values
        for slug, approved in (("ai-passage-creator", "images/comparison.webp"),
                               ("zznursing", "images/device-flow.png")):
            for language in ("zh", "en"):
                key = f"{language}/projects/{slug}"
                path = Path("content") / key
                shutil.copytree(ROOT / path, self.repo / path)
                source = self.store.source(key)
                source.write_bytes(source.read_bytes().replace(approved.encode(), b"images/custom.png"))
                original = self.store.load(key)
                self.assertEqual(original["defaultListing"], approved)
                reset = dict(original, listing_image="", cover_alt="", cover_credit="")
                self.assertEqual(page_values(key, reset)["listing_image"], approved)
                self.assertEqual(self.store.save(reset)["listing_image"], approved)
                self.assertEqual(parse(self.store.bundle(reset)["index.md"])[0]["listing_image"], approved)
                self.assertTrue(self.store.image(key, approved).is_file())

    def test_bilingual_project_image_and_exclusions(self):
        from media import Catalog
        for language in ("zh", "en"):
            path = Path(f"content/{language}/projects/ai-passage-creator")
            shutil.copytree(ROOT / path, self.repo / path)
        items = Catalog(self.store).scan()
        self.assertEqual([i["name"] for i in items], ["images/comparison.webp"])
        self.assertEqual(len({r["key"] for r in items[0]["refs"]}), 2)
        self.store.check_images("en/projects/ai-passage-creator", self.store.load("en/projects/ai-passage-creator"))
        self.assertTrue(self.store.image("en/projects/ai-passage-creator", "images/comparison.webp").is_file())


def init_fixture(repo, remote):
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Studio Test")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "commit.gpgsign", "false")
    (repo / ".gitignore").write_text("/.content-studio/\n", encoding="utf8")
    tracked = [f"data/{name}.yaml" for name in ("site", "resources", "demos", "theme_registry", "agent_roadmap", "agent_lab")
               if (repo / f"data/{name}.yaml").exists()]
    git(repo, "add", ".gitignore", *tracked)
    git(repo, "commit", "-m", "Initial test fixture")
    git(repo, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    assert Path(git(repo, "remote", "get-url", "--push", "--all", "origin")).resolve() == remote.resolve()
    git(repo, "push", "origin", "main")


class SharedTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve() / "repo"
        self.remote = self.repo.parent / "bare"
        (self.repo / "data").mkdir(parents=True)
        for name in ("resources", "demos", "site", "theme_registry"):
            shutil.copyfile(ROOT / f"data/{name}.yaml", self.repo / f"data/{name}.yaml")
        self.app = Studio(self.repo)
        self.app.preview.build = Mock()
        self.store = self.app.store

    def changed(self, key, **changes):
        d = self.store.load("shared/" + key)
        d["values"].update(changes)
        return d

    def planned(self, d):
        paths, _ = self.store.plan(d)
        self.assertEqual(list(paths), [d["path"]])
        return yaml.safe_load(paths[d["path"]])

    def request(self, saved):
        return dict(saved, **self.app.call("review", saved), confirm=saved["key"])

    def test_lab_library_and_round_trip(self):
        count = 0
        for lang in ("zh", "en"):
            path = Path("content") / lang / "ai-lab"
            shutil.copytree(ROOT / path, self.repo / path)
        for row in self.store.library():
            if not row["key"].startswith("shared/"):
                key = row["key"]
                count += 1
                d = self.store.load(key)
                before = (self.repo / d["path"]).read_bytes().replace(b"\r\n", b"\n")
                self.assertEqual(self.store.plan(d, True)[0], {d["path"]: before})
                changed = dict(d, method="测试", metrics=[{"name": "Recall", "value": "0.9"}])
                after = parse(self.store.plan(changed, True)[0][d["path"]])[0]
                self.assertEqual(after, dict(parse(before)[0], method="测试", metrics=changed["metrics"]))
        self.assertEqual(count, 20)

    def test_lab_new_invalid_and_ambiguous(self):
        key = "en/ai-lab/research/model-eval"
        new = dict(self.store.load(key), title="New", body="Text", research_id="R01", status="planned")
        path = new["path"]
        meta = parse(self.store.plan(new, True)[0][path])[0]
        self.assertEqual((meta["research_id"], meta["lab_category"]), ("R01", "research"))
        for change in (dict(status="draft"), dict(metrics=[{"name": "x"}])):
            with self.assertRaises(Problem):
                self.store.plan(dict(new, **change))
        target = self.repo / path
        target.parent.mkdir(parents=True)
        target.touch()
        (self.repo / f"content/{key}.md").touch()
        with self.assertRaisesRegex(Problem, "地址冲突"):
            self.store.load(key)

    def agent_fixtures(self):
        for name in ("agent_lab", "agent_roadmap"):
            shutil.copyfile(ROOT / f"data/{name}.yaml", self.repo / f"data/{name}.yaml")
        source = Path("content/zh/projects/agricultural-qa-agent/index.md")
        (self.repo / source).parent.mkdir(parents=True)
        shutil.copyfile(ROOT / source, self.repo / source)

    def test_agent_note_changes_are_one_reviewed_bundle(self):
        self.agent_fixtures()
        key = "zh/blog/agent-review"
        d = self.store.load(key)
        payload = dict(d, title="测试专题", body="本地正文", date="2025-02-01", agent_chapter="tools",
                       agent_lab="mcp", agent_order=15, agent_project="agricultural-qa-agent")
        for change in (dict(agent_chapter="hidden"), dict(agent_lab="missing"), dict(agent_order=0),
                       dict(agent_order=True), dict(agent_order=2.5), dict(agent_project="../invalid"),
                       dict(agent_project="unknown")):
            with self.assertRaises(Problem):
                self.store.save({**payload, **change})
        saved = self.store.save(payload)
        files, changes = self.store.plan(saved)
        self.assertEqual(list(files), [d["path"]])
        self.assertEqual(len(changes), 4)
        self.assertFalse(self.store.source(key).exists())
        meta = parse(files[d["path"]])[0]
        self.assertEqual((meta["agent_chapter"], meta["agent_order"], meta["agent_lab"]), ("tools", 15, "mcp"))
        self.store.source(key).parent.mkdir(parents=True)
        self.store.source(key).write_bytes(files[d["path"]])
        self.store.discard(saved)
        after = self.store.save(dict(self.store.load(key), agent_lab="", agent_project=""))
        files, changes = self.store.plan(after)
        self.assertEqual({c["field"] for c in changes}, {"agent_lab", "agent_project"})
        self.assertEqual(parse(files[d["path"]])[0]["agent_lab"], "")

    def test_legacy_prose_restore_keeps_associations(self):
        self.agent_fixtures()
        init_fixture(self.repo, self.remote)
        key = "zh/blog/agent-legacy"
        path = self.store.source(key)
        path.parent.mkdir(parents=True)
        path.write_text("---\ntitle: First\ndate: 2025-02-01\n---\n\nBefore\n", encoding="utf8")
        git(self.repo, "add", "content/zh/blog")
        git(self.repo, "commit", "-m", "Old prose")
        old = git(self.repo, "rev-parse", "HEAD")
        d = dict(self.store.load(key), body="After", agent_chapter="tools", agent_lab="mcp", agent_order=15)
        path.write_bytes(self.store.bundle(d)["index.md"])
        git(self.repo, "add", "content/zh/blog")
        git(self.repo, "commit", "-m", "New prose and assignments")
        request = dict(self.store.load(key), confirm=old)
        request["from"] = old
        self.app.call("restore", request)
        restored = self.store.load(key)
        self.assertEqual(restored["body"].strip(), "Before")
        self.assertEqual((restored["agent_chapter"], restored["agent_lab"], restored["agent_order"]), ("tools", "mcp", 15))

    def test_agent_records_preserve_ids_and_other_scenes(self):
        self.agent_fixtures()
        for key in ("routes/basics", "scenes/wasm-fuel"):
            d = self.changed(key, question="补充问题？")
            before = yaml.safe_load((self.repo / d["path"]).read_bytes())
            rows = self.planned(d)
            changed = [(a, b) for a, b in zip(before, rows) if a != b]
            self.assertEqual(len(changed), 1)
            old, new = changed[0]
            self.assertEqual(new, dict(old, question="补充问题？"))
        with self.assertRaises(Problem):
            self.store.load("shared/scenes/unknown")
        for key, change in [("routes/basics", dict(weight=20)), ("scenes/wasm-fuel", dict(chapter="missing")),
                            ("scenes/wasm-fuel", dict(id="arbitrary")), ("routes/tools", dict(weight=0))]:
            with self.assertRaises(Problem):
                self.store.save(self.changed(key, **change))

    def test_agent_publish_and_restore_are_scoped_to_review(self):
        self.agent_fixtures()
        init_fixture(self.repo, self.remote)
        key = "shared/routes/tools"
        initial = self.store.load(key)
        change = self.changed("routes/tools", weight=12, title="工具协议")
        saved = self.store.save(change)
        request = self.request(saved)
        self.assertEqual(request["files"], ["data/agent_roadmap.yaml"])
        result = self.app.call("publish", request)
        self.assertTrue(result["synced"])
        self.assertEqual(self.store.load(key)["values"]["weight"], 12)
        versions = self.app.call("history", {"key": key})["versions"]
        self.assertEqual(len(versions), 2)
        old = versions[1]["sha"]
        restore = dict(self.store.load(key), confirm=old)
        restore["from"] = old
        self.app.call("restore", restore)
        self.assertEqual(self.store.load(key)["values"], initial["values"])
        self.assertEqual(self.store.source_form(key)["values"]["title"], "工具协议")

    def test_shared_round_trip_and_whitelist(self):
        rows = self.store.library()
        self.assertEqual(len(rows), 12)
        for row in rows:
            d = self.store.load(row["key"])
            self.assertEqual(self.store.plan(d), ({d["path"]: self.store.source(d["key"]).read_bytes()
                                                  .replace(b"\r\n", b"\n")}, []))
        for key in ("site/profile", "site/navigation", "resources/github", "demos/pixel-search"):
            with self.assertRaises(Problem):
                self.store.save(self.changed(key, private="no"))
        self.assertNotIn("qq", self.changed("site/profile")["values"])
        with self.assertRaises(Problem):
            self.store.save(self.changed("resources/github", url="https://example.org/"))
        data = self.planned(self.changed("resources/github", title="代码主页"))
        self.assertNotIn("url", data["items"][1])
        self.assertEqual(data["items"][1]["identity"], "github")

    def test_create_hide_restore(self):
        for group, template in (("resources", "docker"), ("demos", "pixel-agent")):
            new = self.changed(group + "/extra")
            new["values"] = self.changed(group + "/" + template)["values"]
            new["values"]["draft"] = True
            saved = self.store.save(new)
            self.assertFalse(saved["exists"])
            with self.assertRaises(Problem):
                self.store.save(new)
            binary = self.store.plan(saved)[0][saved["path"]]
            self.store.discard(saved)
            (self.repo / new["path"]).write_bytes(binary)
            hidden = self.store.load(new["key"])
            self.assertTrue(hidden["hidden"])
            visible = self.planned(self.changed(group + "/extra", draft=False))
            self.assertFalse(visible["items"][-1]["draft"])
            self.assertEqual(visible["items"][-1]["id"], "extra")

    def test_invalid_links_and_fields(self):
        for url in ("http://test", "https://", "https://user:pass@x", "https://x\\y", "javascript:alert(1)"):
            with self.assertRaises(Problem):
                self.planned(self.changed("resources/docker", url=url))
        for target in ("../", "//example.org/", "https://example.org", "%2e%2e/", "foo\\bar", "?next=//host", "#"):
            with self.assertRaises(Problem):
                self.planned(self.changed("demos/pixel-agent", target=target))
        for key, invalid in (("resources/docker", {"title_en": ""}), ("resources/vue", {"icon": "../a"}),
                             ("demos/pixel-agent", {"theme": "unknown"}), ("site/profile", {"github": "https://a/"}),
                             ("site/profile", {"email": "foo"}), ("site/navigation", {"rows": []})):
            with self.assertRaises(Problem):
                self.planned(self.changed(key, **invalid))
        nav = self.changed("site/navigation")
        nav["values"]["rows"][0]["key"] = nav["values"]["rows"][1]["key"]
        with self.assertRaises(Problem):
            self.planned(nav)

    def test_demo_pages_and_anchors(self):
        (self.repo / "index.html").write_text('<div id="lab"></div>')
        verify_target(self.repo, "/?mode=agent#lab")
        for path in ("/en/", "/#missing", "//outside/", "/../"):
            with self.assertRaises(Problem):
                verify_target(self.repo, path)

    def test_item_scoped_conflict(self):
        saved = self.store.save(self.changed("resources/docker", title="Local"))
        other = self.changed("resources/vue", title="External")
        path = self.repo / other["path"]
        path.write_bytes(self.store.plan(other)[0][other["path"]])
        self.assertFalse(self.store.compare(saved)["conflict"])
        self.assertEqual(self.planned(saved)["items"][3]["title"], "External")
        path.write_text(path.read_text("utf8").replace("Docker", "Changed"), encoding="utf8")
        with self.assertRaises(Problem):
            self.store.save(saved)

    def test_separate_site_drafts_and_one_time_ticket(self):
        init_fixture(self.repo, self.remote)
        old = yaml.safe_load((self.repo / "data/site.yaml").read_bytes())["site"]
        nav = self.changed("site/navigation")
        nav["values"]["rows"].reverse()
        nav = self.store.save(nav)
        profile = self.store.save(self.changed("site/profile", bio="资料更新", github="https://github.com/example"))
        request = self.request(profile)
        self.assertEqual(set(c["field"] for c in request["changes"]), {"bio", "github", "github_label"})
        self.assertTrue(self.app.call("publish", request)["synced"])
        site = yaml.safe_load(git(self.remote, "show", "main:data/site.yaml"))["site"]
        self.assertEqual(site, dict(old, identity=dict(old["identity"], bio="资料更新",
                         github="https://github.com/example", github_label="github.com/example")))
        self.assertEqual(self.store.compare(nav)["rev"], nav["rev"])
        with self.assertRaises(Problem):
            self.app.call("publish", request)
        self.assertTrue(self.app.call("publish", self.request(nav))["synced"])
        after = yaml.safe_load(git(self.remote, "show", "main:data/site.yaml"))["site"]
        self.assertEqual(after, dict(site, navigation=old["navigation"][::-1]))

    def test_changed_file_after_review(self):
        init_fixture(self.repo, self.remote)
        saved = self.store.save(self.changed("resources/docker", title="Update"))
        request = self.request(saved)
        path = self.repo / saved["path"]
        with path.open("a") as f:
            f.write("\n# local edit\n")
        with self.assertRaisesRegex(Problem, "重新核对"):
            self.app.call("publish", request)
        self.assertEqual(git(self.remote, "rev-parse", "main"), request["head"])
        self.assertTrue(self.store.draft(saved["key"]).exists())

    def test_single_lab_exact_scope(self):
        init_fixture(self.repo, self.remote)
        key = "zh/ai-lab/experiments/retrieval-evaluation-plan"
        file = f"content/{key}.md"
        path = self.repo / file
        path.parent.mkdir(parents=True)
        shutil.copy(ROOT / file, path)
        git(self.repo, "add", file)
        git(self.repo, "commit", "-m", "Lab")
        git(self.repo, "push", "origin", "main")
        (path.parent / "private.md").write_text("private")
        saved = self.store.save(dict(self.store.load(key), status="running"))
        result = self.app.call("publish", self.request(saved))
        self.assertEqual(result["files"], [file])
        self.assertEqual(git(self.remote, "diff", "--name-only", "main^", "main"), file)
        self.assertTrue(result["synced"])


    def commit_source(self, key, raw):
        path = self.store.source(key)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(raw)
        git(self.repo, "add", "--", path.relative_to(self.repo).as_posix())
        git(self.repo, "commit", "-m", "Test " + key)
        return git(self.repo, "rev-parse", "HEAD")

    def test_history_draft_restore_and_undo(self):
        init_fixture(self.repo, self.remote)
        page = b"---\ntitle: Old\ndate: 2024-01-01\n---\n\nHello\n"
        first = self.commit_source(KEY, page)
        head = self.commit_source(KEY, page.replace(b"Old", b"Current").replace(b"Hello", b"World"))
        original = self.store.source(KEY).read_bytes()
        local = self.store.save(dict(self.store.load(KEY), title="Private"))
        req = dict(local, **{"from": first, "to": head, "confirm": first})
        history = self.app.call("history", req)
        self.assertEqual([v["sha"] for v in history["versions"]], [head, first])
        changes = self.app.call("compare", req)["changes"]
        self.assertEqual({v["field"] for v in changes}, {"title", "body"})
        self.assertIn("+World\n", next(v for v in changes if v["field"] == "body")["lines"])
        self.assertIn("Private", str(self.app.call("compare", dict(req, to="local"))))
        for bad in ["HEAD", "main:data/site.yaml", "f" * 40, "--all"]:
            with self.assertRaises(Problem):
                self.app.call("restore", {**req, "from": bad, "confirm": bad})
        with self.assertRaises(Problem):
            self.app.call("restore", dict(req, confirm=""))
        restored = self.app.call("restore", req)
        self.assertEqual(restored["title"], "Old")
        self.assertEqual(self.store.source(KEY).read_bytes(), original)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), head)
        self.assertEqual(git(self.repo, "diff", "--cached", "--name-only"), "")
        with self.assertRaises(Problem):
            self.app.call("restore", req)
        undo = dict(restored, confirm=restored["rev"])
        after = self.app.call("undo", undo)
        self.assertEqual(after["rev"], local["rev"])
        self.assertEqual(after["title"], "Private")
        with self.assertRaises(Problem):
            self.app.call("undo", undo)
        self.store.discard(after)
        r = self.app.call("restore", dict(req, rev=""))
        self.app.call("undo", dict(r, confirm=r["rev"]))
        self.assertFalse(self.store.draft(KEY).exists())

    def test_shared_history_filters_other_entries_and_incompatible_versions(self):
        init_fixture(self.repo, self.remote)
        profile, nav = "shared/site/profile", "shared/site/navigation"
        site = self.store.source(profile)
        old = site.read_bytes()
        initial = git(self.repo, "rev-parse", "HEAD")
        obsolete = yaml.safe_load(old)
        del obsolete["site"]["identity"]["bio_en"]
        self.commit_source(profile, yaml.safe_dump(obsolete).encode())
        self.commit_source(profile, old)
        saved_nav = self.changed("site/navigation")
        saved_nav["values"]["rows"].reverse()
        nav_bytes = self.store.plan(saved_nav)[0]["data/site.yaml"]
        nav_sha = self.commit_source(nav, nav_bytes)
        next_profile = self.changed("site/profile", name="changed")
        profile_bytes = self.store.plan(next_profile)[0]["data/site.yaml"]
        latest = self.commit_source(profile, profile_bytes)
        invisible = self.commit_source(profile, profile_bytes.replace(b"mark: YJ", b"mark: private-field"))
        self.assertEqual([v["sha"] for v in self.app.call("history", dict(key=nav))["versions"]], [nav_sha, initial])
        history = self.app.call("history", dict(key=profile))
        self.assertEqual(history["skipped"], 1)
        self.assertEqual(history["versions"][0]["sha"], latest)
        local_nav = self.store.save(self.store.load(nav))
        req = {**self.store.load(profile), "from": initial, "to": "local", "confirm": initial}
        self.assertNotIn("private-field", str(self.app.call("compare", req)))
        restored = self.app.call("restore", req)
        planned = self.planned(restored)["site"]
        self.assertEqual(planned["navigation"], yaml.safe_load(nav_bytes)["site"]["navigation"])
        self.assertEqual(planned["identity"]["mark"], "private-field")
        self.assertEqual(self.store.load(nav)["rev"], local_nav["rev"])
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), invisible)

    def test_history_missing_images_and_conflicts(self):
        init_fixture(self.repo, self.remote)
        header = b"---\ntitle: Old\ndate: 2024-01-01\n---\n\n"
        targets = [self.commit_source(KEY, header + body) for body in
                   [b"![a](images/lost.png)", b"![x](featured.png)", b'{{< rich-image src="images/lost.png" >}}']]
        self.commit_source(KEY, header + b"Latest")
        form = self.store.load(KEY)
        for sha in targets:
            with self.assertRaises(Problem):
                self.app.call("restore", {**form, "from": sha, "confirm": sha})
        self.assertFalse(self.store.draft(KEY).exists())
        self.store.source(KEY).write_bytes(header + b"new source")
        with self.assertRaisesRegex(Problem, "源文件"):
            self.app.call("restore", {**form, "from": targets[0], "confirm": targets[0]})


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve() / "repo"
        self.remote = self.repo.parent / "bare"
        (self.repo / "data").mkdir(parents=True)
        (self.repo / "data/theme_registry.yaml").write_text("themes: []\n")
        init_fixture(self.repo, self.remote)
        self.app = Studio(self.repo)
        self.app.preview.build = Mock()
        self.store = self.app.store
        self.image = self.store.upload(picture())["name"]
        self.store.upload(picture("green"))
        self.saved = self.store.save(dict(self.store.load(KEY), title="测试",
                                         body=f"![图]({self.image})", date="2025-01-01"))
        self.request = dict(self.saved, **self.app.call("review", self.saved), confirm=KEY)

    def publish(self, **changes):
        return self.app.call("publish", dict(self.request, **changes))

    def test_exact_commit_and_one_time_confirmation(self):
        (self.repo / "unrelated").write_text("private")
        result = self.publish()
        self.assertTrue(result["synced"])
        self.assertEqual(result["sha"], git(self.remote, "rev-parse", "refs/heads/main"))
        self.assertEqual(set(git(self.remote, "diff", "--name-only", "main^", "main").splitlines()),
                         {"content/" + KEY + "/" + n for n in ("index.md", self.image)})
        self.assertFalse(self.store.draft(KEY).exists())
        self.assertEqual((self.repo / "unrelated").read_text(), "private")
        with self.assertRaises(Problem):
            self.publish()

    def test_ticket_and_changed_revision(self):
        with self.assertRaises(Problem):
            self.publish(ticket="")
        self.store.save(dict(self.saved, body="new"))
        with self.assertRaises(Problem):
            self.publish()
        self.app.preview.build.assert_not_called()

    def test_staged_changes_block_publish(self):
        (self.repo / "unrelated").write_text("private")
        git(self.repo, "add", "unrelated")
        with self.assertRaisesRegex(Problem, "暂存"):
            self.publish()
        self.assertEqual(git(self.repo, "diff", "--cached", "--name-only"), "unrelated")
        self.assertTrue(self.store.draft(KEY).exists())

    def test_rejected_push_retains_draft_and_source(self):
        git(self.remote, "config", "receive.denyCurrentBranch", "refuse")
        git(self.remote, "config", "core.bare", "false")
        git(self.remote, "symbolic-ref", "HEAD", "refs/heads/main")
        with self.assertRaisesRegex(Problem, "推送未能确认"):
            self.publish()
        self.assertTrue(self.store.draft(KEY).exists())
        self.assertFalse(self.store.source(KEY).exists())
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), self.request["head"])

    def test_local_merge_failure_is_not_reported_as_failed_push(self):
        def fail_merge(repo, *args, **kwargs):
            if args[0] == "merge":
                raise Problem("locked")
            return git(repo, *args, **kwargs)
        with patch("publishing.git", side_effect=fail_merge):
            result = self.publish()
        self.assertFalse(result["synced"])
        self.assertEqual(git(self.remote, "rev-parse", "main"), result["sha"])
        self.assertTrue(self.store.draft(KEY).exists())


if __name__ == "__main__":
    unittest.main()
