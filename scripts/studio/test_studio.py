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
        for lang in ("zh", "en"):
            for section in ("blog", "projects"):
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


def init_fixture(repo, remote):
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Studio Test")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "commit.gpgsign", "false")
    (repo / ".gitignore").write_text("/.content-studio/\n", encoding="utf8")
    tracked = [f"data/{name}.yaml" for name in ("site", "resources", "demos", "theme_registry")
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
