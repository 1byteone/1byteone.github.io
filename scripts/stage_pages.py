"""Create a byte-verified Pages copy, excluding only reviewed build inputs."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import posixpath
import re
import stat
from urllib.parse import unquote_to_bytes

REPO = Path(__file__).resolve().parents[1]
TERMINAL = "themes/engineer-terminal/"
# Paths are relative to a Hugo preview. Never drop the owner's local copy.
OWNERS = {
    "css/ai-product-studio.css": "themes/ai-product-studio/",
    "css/emil-pixel-terminal.css": TERMINAL + "emil-pixel-terminal/",
    "css/ai-pixel-world.css": "themes/ai-pixel-world/",
    "css/ai-minimal-tech.css": "themes/ai-minimal-tech/",
    "css/ai-editorial.css": "themes/ai-editorial/",
    "css/minimal-theme.css": "themes/minimal/",
    "css/minimal-tech.css": "themes/minimal/",
    "lzw-archive.css": "themes/lzw-archive/",
    "lzw-archive.js": "themes/lzw-archive/",
}
TEXT = {".html", ".htm", ".css", ".js", ".mjs", ".json", ".xml", ".txt", ".md",
        ".svg", ".webmanifest", ".map", ".rss", ".atom", ".yaml", ".yml", ".csv"}
EXTENSION = re.compile(rb"\.(?:png|jpg|md|json|css|js)\b", re.I)
STEM = re.compile(rb"[\w-]+")
URL = re.compile(rb"[\w./:-]+")
ESCAPE = re.compile(rb"\\(?:u00|x)([0-9a-f]{2})|&#(?:x([0-9a-f]{1,2})|([0-9]{1,3}));", re.I)


def link(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def inventory(root):
    # DirEntry caches file metadata on Windows. Fail on unreadable directories
    # instead of skipping a partially copied tree.
    paths = {}
    pending = [root]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                if entry.is_symlink() or (os.name == "nt" and info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                    raise ValueError(f"Unexpected link in output: {entry.path}")
                if stat.S_ISDIR(info.st_mode):
                    pending.append(entry.path)
                elif stat.S_ISREG(info.st_mode):
                    key = Path(entry.path).relative_to(root).as_posix()
                    paths[key] = (info.st_size, info.st_mtime_ns)
                else:
                    raise ValueError(f"Unexpected special file: {entry.path}")
    return paths


def candidates(root, paths, repo):
    # Restrict duplicate removal to known Hugo preview roots. Never descend
    # into an independent export or infer ownership from a filename alone.
    previews = {key.removesuffix("theme-center/index.html") for key in paths
                if key.startswith("themes/") and key.endswith("/theme-center/index.html")
                and not key.endswith("/en/theme-center/index.html")}
    for prefix in previews:
        for rel, owner in OWNERS.items():
            key, canonical = prefix + rel, owner + rel
            if (not prefix.startswith(owner) and key in paths and canonical in paths
                    and (root / key).read_bytes() == (root / canonical).read_bytes()):
                yield key, "unused-copies"

    # An edited file or a new upload stays public until individually reviewed.
    manifest = json.loads((repo / "scripts/pages-workfiles.json").read_text(encoding="utf-8"))
    for group, files in manifest.items():
        for src, digest in files.items():
            mount, sep, rel = src.partition("/")
            if mount == "termfolio" and rel.startswith("public/images/blog/"):
                rel = TERMINAL + "termfolio/" + rel.removeprefix("public/")
            elif mount not in {"static", "assets"} or not sep:
                raise ValueError(src)
            if ".." in Path(src).parts or Path(rel).is_absolute() or Path(rel).suffix not in {
                    ".jpg", ".png", ".md", ".json"}:
                raise ValueError(src)
            if group == "preview-sources" and rel[:-4] + ".webp" not in paths:
                continue
            original = repo / src
            if not original.is_file() or link(original):
                continue
            data = original.read_bytes()
            normalized = data.replace(b"\r\n", b"\n") if rel.endswith((".md", ".json")) else data
            if sha256(normalized).hexdigest() != digest:
                continue
            prefixes = previews | {""} if group == "design" else {""}
            for prefix in prefixes:
                key = prefix + rel
                if key in paths and (root / key).read_bytes() == data:
                    yield key, group


def unescape(match):
    hex_value = match[1] or match[2]
    value = int(hex_value, 16) if hex_value else int(match[3])
    return bytes([value]) if value < 128 else match[0]


def references(raw, page, names):
    # CSS and script names recur across previews. Resolve explicit relative
    # URLs (including ../ across themes); keep ambiguous and dynamic uses.
    if b"\\" in raw or b"&#" in raw:
        raw = ESCAPE.sub(unescape, raw.replace(b"\\/", b"/"))
    if b"%" in raw:
        raw = unquote_to_bytes(raw)
    # Treat a constructed image URL in a script as a reference to its
    # whole reviewed directory. Bitmap/catalog and other open-ended paths
    # are never candidates in the first place.
    if page.endswith((".js", ".mjs")) or b"${" in raw or b"+" in raw:
        for folder in (b"images/theme-center/", b"media/blog/", b"images/blog/",
                       b"cyberpunk2077/ui/", b"cyberpunk2077/official/"):
            # Termfolio bundles a static list of bitmap/catalog URLs. Those
            # cannot resolve to the sibling tutorial and cover sources.
            if folder == b"images/blog/" and not re.search(rb"images/blog/(?!bitmap/)", raw):
                continue
            if folder in raw and (page.endswith((".js", ".mjs")) or
                                  re.search(re.escape(folder) + rb"""[^<>\s]{0,96}(?:\$\{|['"]\s*\+)""", raw)):
                for targets in names.values():
                    yield from (key for key in targets if folder in key.encode())
    has_base = b"<base " in raw.lower()
    for match in EXTENSION.finditer(raw):
        before = raw[max(0, match.start() - 512):match.start()][::-1]
        stem = STEM.match(before)
        if not stem:
            continue
        name = (stem[0][::-1] + match[0]).lower()
        targets = names.get(name)
        if not targets:
            continue
        if not name.endswith((b".css", b".js")) or has_base:
            yield from targets
            continue
        token = (URL.match(before)[0][::-1] + match[0]).decode("ascii").lower()
        token = re.sub(r"^(?:https?:)?//[^/]+/", "/", token)
        resolved = posixpath.normpath(posixpath.join("/", posixpath.dirname(page.lower()), token))
        for key in targets:
            prefix = key.rsplit("/", 1)[0].removesuffix("/css") + "/"
            if (resolved == "/" + key.lower() or page.startswith(prefix)
                    or b"}" in before[:len(token)] or key.encode() in raw):
                yield key


def plan(root, paths, repo):
    eligible = dict(candidates(root, paths, repo))
    names = defaultdict(list)
    for path in eligible:
        names[Path(path).name.lower().encode()].append(path)
    queue = [key for key in paths if key not in eligible]
    kept = {}
    while queue:
        key = queue.pop()
        if Path(key).suffix.lower() not in TEXT:
            continue
        raw = (root / key).read_bytes()
        for target in references(raw, key, names):
            if target not in kept:
                kept[target] = key
                queue.append(target)
    return {k: v for k, v in eligible.items() if k not in kept}, kept


def stage(source, destination, report, repo=REPO):
    if any(link(p) for p in (source, destination, report)):
        raise ValueError("Refusing linked paths")
    source, destination, report = (p.resolve() for p in (source, destination, report))
    if (not (source / "index.html").is_file() or destination.exists() or report.exists()
            or destination.is_relative_to(source) or report.is_relative_to(source)
            or report.is_relative_to(destination) or destination.is_relative_to(report)):
        raise ValueError("Use an existing site, a new separate destination and a new external report")
    paths = inventory(source)
    excluded, kept = plan(source, paths, repo)
    destination.mkdir(parents=True)
    totals = Counter()
    summary = {"retained_references": kept, "excluded": {}, "bytes_by_group": totals}
    count = Counter()
    copied_bytes = 0
    for key in paths:
        data = (source / key).read_bytes()
        if key in excluded:
            group = excluded[key]
            totals[group] += len(data)
            summary["excluded"][key] = {"group": group, "bytes": len(data), "sha256": sha256(data).hexdigest()}
            continue
        out = destination / key
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as stream:
            stream.write(data)
        if out.read_bytes() != data:
            raise ValueError(f"Staging mismatch: {key}")
        copied_bytes += len(data)
        count[out.suffix] += 1
    if paths != inventory(source):
        raise ValueError("Input changed while staging, discard the partial copy")
    summary.update(copied=len(paths) - len(excluded), html=count[".html"], xml=count[".xml"],
                   copied_bytes=copied_bytes, saved=sum(totals.values()))
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2, sort_keys=True)
    print(f"Verified {summary['copied']} files unchanged including {count['.html']} HTML, {count['.xml']} XML")
    print(f"Staged without {len(excluded)} work files and unused copies, {summary['saved']} bytes saved", dict(totals))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "destination", "report"):
        parser.add_argument(arg, type=Path)
    stage(**vars(parser.parse_args()))
