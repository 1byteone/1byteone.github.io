"""Run with the standard library against small, isolated Hugo output trees."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


spec = importlib.util.spec_from_file_location("compact", Path(__file__).resolve().parents[1] / "compact-previews.py")
sys.dont_write_bytecode = True
compact = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compact)


class PreviewAssets(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = compact.PUBLIC = Path(folder.name).resolve()
        self.themes = compact.THEMES = self.root / "themes"
        self.preview = self.themes / "engineer-terminal"
        self.prefix = "/themes/engineer-terminal"
        self.index = self.write(self.preview, "index.html", "")

    def write(self, base, name, body):
        file = base / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(body, encoding="utf-8")
        return file

    def pair(self, name, local="same"):
        self.write(self.root, name, "same")
        return self.write(self.preview, name, local)

    def apply(self):
        return compact.compact(self.preview, {self.preview})

    def test_url_suffixes_and_idempotence(self):
        pdf = self.pair("uploads/resume.pdf")
        avatar = self.pair("images/engineer-terminal-avatar.png")
        corpus = self.pair("data/ai-lab/playground-corpus.json")
        markup = ('<a href="@/uploads/resume.pdf?v=2#page=1">PDF</a>'
                  '<img src=@/images/engineer-terminal-avatar.png>'
                  '<div data-corpus-url="@/data/ai-lab/playground-corpus.json"></div>')
        self.index.write_text(markup.replace("@", self.prefix), encoding="utf-8")
        self.assertEqual(self.apply(), (3, 12))
        self.assertEqual(self.index.read_text(encoding="utf-8"), markup.replace("@", ""))
        self.assertFalse(any(p.exists() for p in (pdf, avatar, corpus)))
        self.assertEqual(self.apply(), (0, 0))

    def test_distinct_content_or_missing_source_stays_local(self):
        avatar = self.pair("images/engineer-terminal-avatar.png", "diff")
        orphan = self.write(self.preview, "assets/articles/local.png", "only")
        self.index.write_text(f"<img src={self.prefix}/images/engineer-terminal-avatar.png>", encoding="utf-8")
        self.assertEqual(self.apply(), (0, 0))
        self.assertEqual(avatar.read_text(), "diff")
        self.assertTrue(orphan.exists())
        self.assertIn(self.prefix, self.index.read_text())

    def test_dynamic_album_directory_moves_together(self):
        logo = self.pair("assets/alxian/logo.svg")
        cover = self.pair("assets/alxian/images/wuha.jpg", "custom")
        markup = f"<div data-asset-root={self.prefix}/assets/alxian/>"
        self.index.write_text(markup, encoding="utf-8")
        self.assertEqual(self.apply(), (0, 0))
        self.assertTrue(logo.exists())
        self.assertEqual(self.index.read_text(), markup)
        cover.write_text("same", encoding="utf-8")
        self.assertEqual(self.apply(), (2, 8))
        self.assertEqual(self.index.read_text(), "<div data-asset-root=/assets/alxian/>")

    def test_nested_preview_and_its_own_script_survive_parent_pass(self):
        child = self.preview / "emil-pixel-terminal"
        name = "images/emil-pixel-terminal/portfolio/full.gif"
        self.pair(name)
        gif = self.write(child, name, "same")
        nested = self.write(child, "index.html", f'<button data-work-image="{self.prefix}/emil-pixel-terminal/{name}">')
        script = self.pair("js/emil-pixel-terminal.js")
        own = self.write(child, "js/emil-pixel-terminal.js", "same")
        previews = {self.preview, child}
        compact.compact(self.preview, previews)
        self.assertTrue(gif.exists())
        self.assertFalse(script.exists())
        self.assertIn(self.prefix, nested.read_text())
        compact.compact(child, previews)
        self.assertFalse(gif.exists())
        self.assertTrue(own.exists())
        self.assertEqual(nested.read_text(), f'<button data-work-image="/{name}">')

    def test_styles_only_rewrite_shared_dependencies(self):
        self.pair("images/emil-pixel-terminal/cursor/default.png")
        self.pair("fonts/BarlowCondensed-Bold.ttf", "local")
        css = self.write(self.preview, "css/emil-pixel-terminal.css",
                         'url("../images/emil-pixel-terminal/cursor/default.png") '
                         'url(../fonts/BarlowCondensed-Bold.ttf)')
        self.apply()
        self.assertEqual(css.read_text(), 'url("/images/emil-pixel-terminal/cursor/default.png") '
                                          'url(../fonts/BarlowCondensed-Bold.ttf)')

    def test_module_graph_is_indivisible(self):
        entry = self.pair("js/agent-lab/ui.js")
        module = self.pair("js/agent-lab/core.js", "custom")
        self.assertEqual(self.apply(), (0, 0))
        self.assertTrue(entry.exists())
        module.write_text("same", encoding="utf-8")
        self.assertEqual(self.apply(), (2, 8))


if __name__ == "__main__":
    unittest.main()
