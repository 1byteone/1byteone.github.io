"""Compact Hugo RSS output without changing any parsed text, links or metadata."""
import re
from pathlib import Path
from xml.etree import ElementTree as ET


# Do not match examples inside existing CDATA, comments or processing instructions.
DESCRIPTION = re.compile(
    rb"<!\[CDATA\[.*?\]\]>|<!--.*?-->|<\?.*?\?>|<description>([^<]*)</description>", re.S
)


def encode(match):
    text = match[1]
    if not text or b"&" not in text or b"&#" in text:
        return match[0]
    # Decode XML's five predefined entities exactly once. HTML entities inside
    # escaped article markup must still be present when an RSS client reads it.
    raw = (text.replace(b"&lt;", b"<").replace(b"&gt;", b">")
           .replace(b"&quot;", b'"').replace(b"&apos;", b"'").replace(b"&amp;", b"&"))
    if b"]]>" in raw or len(raw) + 12 >= len(text):
        return match[0]
    return b"<description><![CDATA[" + raw + b"]]></description>"


def parsed(data):
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    return ET.tostring(ET.fromstring(data, parser=parser), encoding="utf-8")


def compact(data):
    if b"<!DOCTYPE" in data or b"<rss " not in data[:256]:
        return data
    result = DESCRIPTION.sub(encode, data)
    if result != data and parsed(data) != parsed(result):
        raise ValueError("RSS document changed after parsing")
    return result


def run(root):
    feeds = changed = saved = 0
    for path in root.rglob("index.xml"):
        if path.is_symlink() or not path.is_file():
            continue
        data = path.read_bytes()
        if b"<rss " not in data[:256]:
            continue
        feeds += 1
        try:
            result = compact(data)
        except (ValueError, ET.ParseError) as exc:
            raise ValueError(f"{path}: {exc}") from exc
        if result != data:
            path.write_bytes(result)
            changed += 1
            saved += len(data) - len(result)
    print(f"Full-text RSS: {changed} of {feeds} feeds compacted, {saved} bytes saved")
    return feeds, changed, saved


if __name__ == "__main__":
    total, _, _ = run(Path("public"))
    if not total:
        raise SystemExit("No Hugo RSS feeds found")
