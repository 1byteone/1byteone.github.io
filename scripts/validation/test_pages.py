"""Run with the studio virtual environment, without network or a full Hugo build."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pages_capacity as cap
import stage_pages as pages


class Fixture(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.source = self.base / "input"
        self.output = self.base / "site"
        self.report = self.base / "report.json"
        self.repo = self.base / "repo"
        self.write("index.html", b"<body>")
        self.manifest = {}

    def write(self, rel, data, root=None):
        path = (root or self.source) / rel
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
        return path

    def candidate(self, key, data=b"png", group="design", mount="assets/"):
        self.write(key, data)
        self.write(mount + key, data, self.repo)
        self.manifest.setdefault(group, {})[mount + key] = sha256(data).hexdigest()

    def stage(self):
        self.write("scripts/pages-workfiles.json", json.dumps(self.manifest).encode(), self.repo)
        return pages.stage(self.source, self.output, self.report, self.repo)


class Stage(Fixture):
    def test_preserves_routes_gallery_dynamic_bitmap_feed_and_source(self):
        work = "media/cyberpunk2077/ui/source/hud-wide-sheet.png"
        self.candidate(work)
        files = ["linear-mirror/index.html", "en/blog/index.xml", "blog/post/featured.png",
                 "media/cyberpunk2077/ui/card-johnny.webp", "media/cyberpunk2077/official/intro.webm",
                 pages.TERMINAL + "termfolio/images/blog/bitmap/catalog/x.png",
                 "media/cyberpunk2077/ui/source/new-sheet.png", "catalog/z.json"]
        for name in files:
            self.write(name, name.encode())
        before = pages.inventory(self.source)
        result = self.stage()
        self.assertEqual(before, pages.inventory(self.source))
        self.assertEqual(result["saved"], 3)
        self.assertEqual(result["copied"], len(files) + 1)
        self.assertEqual((result["html"], result["xml"]), (2, 1))
        self.assertEqual(set(result["excluded"]), {work})
        self.assertFalse((self.output / work).exists())
        for name in files:
            self.assertEqual((self.output / name).read_bytes(), name.encode())

    def test_changed_source_output_and_missing_replacement(self):
        for name in ("a.png", "b.png", "c.png"):
            self.candidate(name)
        self.write("a.png", b"new")
        self.write("assets/b.png", b"changed", self.repo)
        self.write("c.png", b"new")
        self.write("assets/c.png", b"new", self.repo)
        self.candidate("images/theme-center/oil.png", group="preview-sources", mount="static/")
        self.assertEqual(self.stage()["excluded"], {})

    def test_reference_chain_encoded_and_ambiguous_names(self):
        self.write("en/post/index.html", br'<img srcset="../../a%2EPNG 2x"><a href="../map.md">')
        self.write("en/feed.xml", b"<link>../f&#46;png</link>")
        self.write("js/gallery.js", br'let path="..\/img\u002fb\u002Epng"')
        self.write("styles/test.css", b"background:url(../c.jpg?q=2#test)")
        self.candidate("map.md", b"gallery.json")
        self.candidate("gallery.json", b'["d.png","map.md"]')
        for name in ("x/a.png", "y/a.png", "img/b.png", "c.jpg", "d.png", "f.png"):
            self.candidate(name)
        self.assertEqual(len(self.stage()["retained_references"]), 8)

    def test_constructed_image_names(self):
        self.write("app.js", b"let src='/media/cyberpunk2077/official/' + n + '-clean.png'")
        self.candidate("media/cyberpunk2077/official/johnny-clean.png")
        self.assertEqual(self.stage()["excluded"], {})

    def test_bitmap_catalog_is_separate_from_tutorial(self):
        prefix = pages.TERMINAL + "termfolio/"
        tutorial = "images/blog/tutorial/blog-post.png"
        self.write("app.js", b'"/themes/engineer-terminal/termfolio/images/blog/bitmap/catalog/cover.png"')
        self.write("termfolio/public/" + tutorial, b"work", self.repo)
        self.write(prefix + tutorial, b"work")
        self.manifest["tutorial"] = {"termfolio/public/" + tutorial: sha256(b"work").hexdigest()}
        self.assertEqual(set(self.stage()["excluded"]), {prefix + tutorial})

    def test_nested_relative_css_owners_and_different_copy(self):
        css = "css/ai-editorial.css"
        for theme in ("ai-editorial", "oil", "alxian", "bloggpt", "minimal"):
            self.write(f"themes/{theme}/theme-center/index.html", b"center")
            self.write(f"themes/{theme}/{css}", b"other" if theme == "bloggpt" else b"text")
        self.write("themes/minimal/en/index.html", b"<link href='../../oil/css/ai-editorial.css?v=1'>")
        self.write("index.html", b"<link href='/themes/minimal/css/ai-editorial.css'>")
        self.write(f"themes/standalone/{css}", b"text")
        self.assertEqual(set(self.stage()["excluded"]), {f"themes/alxian/{css}"})

    def test_refuses_overlap_overwrite_and_mid_copy_change(self):
        for dest, report in [(self.source / "out", self.report), (self.output, self.source / "log"),
                             (self.output, self.output / "log"), (self.base, self.report),
                             (self.output, self.write("existing", b"original", self.base))]:
            with self.assertRaises(ValueError):
                pages.stage(self.source, dest, report, self.repo)
        def changed(*args):
            self.write("late.png", b"x")
            return {}, {}

        with patch.object(pages, "plan", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "changed"):
                self.stage()
        self.assertFalse(self.report.exists())

    def test_rejects_symlink(self):
        try:
            (self.source / "link").symlink_to(self.source / "index.html")
        except OSError:
            self.skipTest("symlink creation unavailable")
        with self.assertRaisesRegex(ValueError, "link"):
            self.stage()


class Capacity(Fixture):
    def test_real_registry_longest_path_and_search(self):
        for name in ("ai-lab/index.html", "en/ai-lab/index.html", "themes/oil/index.html",
                     "themes/engineer-terminal/emil-pixel-terminal/index.html", "themes/engineer-terminal/termfolio/en/index.html",
                     "themes/bloggpt/index.html", "pagefind/search.pf", "linear-mirror/index.html"):
            self.write(name, b"123")
        report = cap.measure(self.source, cap.REPO / "data/theme_registry.yaml")
        self.assertEqual(len(report["themes"]), 15)
        self.assertEqual(report["themes"]["ai-lab"], 6)
        for key in ("oil", "emil-pixel-terminal", "termfolio", "bloggpt"):
            self.assertEqual(report["themes"][key], 3)
        self.assertEqual(report["themes"][cap.MAIN], 12)
        self.assertEqual(report["pagefind"], 3)
        for key in ("themes", "types", "directories"):
            self.assertEqual(sum(report[key].values()), 30)
        self.assertEqual(report["remaining"], 1_000_000_000 - 30)

    def test_no_fabricated_history_and_growth(self):
        data = dict(bytes=cap.BUDGET, remaining=0, themes={"a": 20 * cap.MIB}, upload_bytes=None)
        cap.compare(data, cap.BASELINE, "fallback")
        self.assertIsNone(data["upload_delta"])
        self.assertIsNone(data["theme_deltas"]["a"])
        self.assertEqual(len(data["alerts"]), 2)
        old = dict(cap.BASELINE, themes={"a": 10 * cap.MIB})
        cap.compare(data, old, "history")
        self.assertEqual(data["theme_deltas"]["a"], 10 * cap.MIB)
        self.assertEqual(len(data["alerts"]), 3)

    def test_history_bound_to_successful_run_and_sha(self):
        old = dict(version=1, sha="abc", run=100, bytes=90, themes={"a": 90}, upload_bytes=12)

        def gh(*args):
            if args[1] == "list":
                self.assertIn("success", args)
                self.assertIn("main", args)
                return '[{"headSha":"abc","databaseId":100}]'
            (Path(args[-1]) / "capacity.json").write_text(json.dumps(old), encoding="utf-8")

        with patch.object(cap, "gh", gh):
            self.assertEqual(cap.previous()[0], old)
            old["sha"] = "unrelated"
            with self.assertRaises(ValueError):
                cap.previous()


if __name__ == "__main__":
    unittest.main()
