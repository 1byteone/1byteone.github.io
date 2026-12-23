"""Shared validation and filesystem boundaries for local content."""
import hashlib
import re

LABS = ("experiments", "research", "benchmarks")
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
KEY = re.compile(rf"(?:zh|en)/(?:blog|projects|ai-lab/(?:{'|'.join(LABS)}))/{SLUG}"
                 rf"|shared/(?:(?:resources|demos|routes|scenes)/{SLUG}|site/(?:profile|navigation))")
RESERVED = re.compile(r"(?:con|prn|nul|aux|com[0-9]|lpt[0-9]|page|index|tags)$")


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def require(test, message, status=400):
    if not test:
        raise Problem(message, status)


def checked(key):
    match = KEY.fullmatch(key) if isinstance(key, str) else None
    require(match and len(key.split("/")[-1]) <= 96 and not RESERVED.match(key.split("/")[-1]),
            "网址标识请使用小写英文、数字及单个连字符，最多 96 个字符。")
    return key


def safe(root, relative):
    path = root / relative
    require(path.is_relative_to(root) and ".." not in path.parts and ":" not in relative,
            "不能访问内容目录外的文件。")
    for item in (path, *path.parents):
        require(not item.is_symlink() and not item.is_junction(), "不能通过链接访问内容。")
        if item == root:
            break
    return path


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else ""
