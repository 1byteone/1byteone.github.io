import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compact_rss


def feed(body):
    return (b'<?xml version="1.0" encoding="utf-8"?><rss version="2.0" xmlns:atom="urn:atom">'
            b'<channel><atom:link href="https://example.org/?a=1&amp;b=2"/>'
            b'<item><guid>A</guid><description>' + body + b'</description></item>'
            b'<item><guid>B</guid><description>short</description></item></channel></rss>')


ARTICLE = '&lt;p title=&quot;中文&quot;&gt;&amp;lt; &amp;amp; &amp;#39; &apos; 📝&lt;/p&gt;'.encode()


class FullTextRSS(unittest.TestCase):
    def test_preserves_text_entities_and_metadata(self):
        before = feed(ARTICLE)
        after = compact_rss.compact(before)
        self.assertLess(len(after), len(before))
        self.assertIn(b"<![CDATA[", after)
        self.assertEqual(ET.fromstring(after).findtext(".//description"),
                         """<p title="中文">&lt; &amp; &#39; ' 📝</p>""")
        self.assertEqual(compact_rss.parsed(before), compact_rss.parsed(after))
        self.assertEqual(compact_rss.compact(after), after)

    def test_skip_unsafe_or_larger_replacements(self):
        for body in (ARTICLE + b"]]&gt;", ARTICLE + b"&#13;", b"&lt;", b"<b>text</b>", b""):
            with self.subTest(body=body):
                self.assertEqual(compact_rss.compact(feed(body)), feed(body))

    def test_literal_examples_in_cdata_comments_and_processing_instructions(self):
        example = b"<description>" + ARTICLE + b"</description>"
        for body in (b"<![CDATA[" + example + b"]]>", b"<!--" + example + b"-->",
                     b"<?sample " + example + b"?>"):
            self.assertEqual(compact_rss.compact(feed(body)), feed(body))

    def test_ignores_non_rss_and_custom_entities(self):
        for body in (b"<sitemap>" + ARTICLE + b"</sitemap>", b"<!DOCTYPE rss>" + feed(ARTICLE)):
            self.assertEqual(compact_rss.compact(body), body)

    def test_comparison_guards_write(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "index.xml"
            path.write_bytes(feed(ARTICLE))
            with patch.object(compact_rss, "encode", return_value=b"<description>lost</description>"):
                with self.assertRaisesRegex(ValueError, "index.xml"):
                    compact_rss.run(path.parent)
            self.assertEqual(path.read_bytes(), feed(ARTICLE))

    def test_nested_feed_and_second_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "themes/example/en/blog/index.xml"
            path.parent.mkdir(parents=True)
            path.write_bytes(feed(ARTICLE))
            (root / "index.xml").write_bytes(b"<sitemap/>")
            (root / "post.html").write_bytes(feed(ARTICLE))
            size = path.stat().st_size
            stats = compact_rss.run(root)
            self.assertEqual(stats, (1, 1, size - path.stat().st_size))
            self.assertEqual(compact_rss.run(root), (1, 0, 0))
            self.assertEqual((root / "post.html").read_bytes(), feed(ARTICLE))


if __name__ == "__main__":
    unittest.main()
