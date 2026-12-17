"""Offline regression tests. All writes and Git remotes stay in temporary folders."""
import base64
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from content import Problem, Store, checked, parse, render, safe
from publishing import git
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
    git(repo, "add", ".gitignore", "data/theme_registry.yaml")
    git(repo, "commit", "-m", "Initial test fixture")
    git(repo, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    assert Path(git(repo, "remote", "get-url", "--push", "--all", "origin")).resolve() == remote.resolve()
    git(repo, "push", "origin", "main")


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
