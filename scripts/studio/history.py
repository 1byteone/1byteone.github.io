"""Read-only history of editable fields on the local main branch."""
import difflib
import json
import re

import yaml

from common import Problem, checked, digest, require, safe
from content import AGENT_KEYS, AGENT_PREFIX, fields, parse, read, write
from publishing import git
from records import Record


def page_values(key, data):
    form = fields(data, "/ai-lab/" in key, page_key=key)
    if "/blog/" not in key:
        form.pop("picked")
    if "/projects/" not in key:
        form.pop("role")
    if "/blog/" in key:
        form.pop("status")
        form.pop("tech_stack")
    if "/ai-lab/" in key:
        form.pop("experiment_id" if "/research/" in key else "research_id")
    return form


def diff(before, after):
    changes = []
    for name in before:
        if before[name] == after[name]:
            continue
        if name == "body":
            lines = list(difflib.unified_diff(before[name].splitlines(keepends=True),
                                              after[name].splitlines(keepends=True), n=2, lineterm=""))
            changes.append(dict(field=name, lines=lines[2:]))
        else:
            changes.append(dict(field=name, old=before[name], new=after[name]))
    return changes


class History:
    def __init__(self, store):
        self.store = store
        self.cache = {}

    def versions(self, key):
        # The request never supplies a Git ref, object expression or path.
        repo = self.store.repo
        path = self.store.source(checked(key)).relative_to(repo).as_posix()
        tip = git(repo, "rev-parse", "--verify", "refs/heads/main")
        is_shared = key.startswith("shared/")
        record = Record(repo, key) if is_shared else None
        # Before 2.3 the association belonged to a different file. Restoring old
        # prose should not silently detach a note from the current curriculum.
        current = self.store.source_form(key) if key.startswith(AGENT_PREFIX) else {}
        cache_key = (tip, key, path, record.linked if record else None, current.get("base"))
        if cache_key in self.cache:
            return self.cache[cache_key]
        log = git(repo, "log", "--first-parent", "--no-renames", "--diff-filter=AM", "-n", "100",
                  "--format=%H%x09%cI%x09%s", tip, "--", path)
        versions = {}
        skipped = 0
        last = None
        for line in reversed(log.splitlines()):
            sha, date, *title = line.split("\t", 2)
            require(re.fullmatch("[0-9a-f]{40,64}", sha), "无法读取版本记录。")
            try:
                raw = git(repo, "show", sha + ":" + path, strip=False)
                require(len(raw) <= 2000000, "历史文件过大。")
                if is_shared:
                    row = Record(repo, key, snapshot=raw)
                    if row.original is None:
                        last = None
                        continue
                    values = record.validate(row.values())
                else:
                    meta, _, body = parse(raw.encode())
                    values = page_values(key, dict(meta, body=body, date=str(meta["date"])[:10]))
                    if current and not any(k in meta for k in AGENT_KEYS):
                        values.update({k: current[k] for k in AGENT_KEYS})
                # A file commit may change a different entry or only a private field.
                if values == last:
                    continue
                versions[sha] = (dict(sha=sha, date=date, title=title[0][:200] if title else ""), values)
                last = values
            except (Problem, yaml.YAMLError, KeyError, ValueError, TypeError, AttributeError, IndexError):
                skipped += 1
                last = None
        if len(self.cache) >= 8:
            self.cache.pop(next(iter(self.cache)))
        self.cache[cache_key] = (versions, skipped)
        return versions, skipped

    def call(self, action, d):
        key = checked(d.get("key"))
        if action == "undo":
            return self.undo(self.store.compare(d), d)
        versions, skipped = self.versions(key)
        if action == "history":
            doc = self.store.load(key)
            return dict(versions=[meta for meta, _ in reversed(versions.values())],
                        skipped=skipped, base=doc["base"], rev=doc["rev"], conflict=doc["conflict"])
        source = d.get("from")
        require(isinstance(source, str) and source in versions, "该条目没有此历史版本。", 404)
        values = versions[source][1]
        current = self.store.compare(d)
        local = current["values"] if key.startswith("shared/") else page_values(key, current)
        if action == "compare":
            target = d.get("to")
            require(isinstance(target, str) and (target == "local" or target in versions), "无效的对照版本。")
            return dict(changes=diff(values, local if target == "local" else versions[target][1]),
                        restorable=values != local)
        require(action == "restore" and d.get("confirm") == source and values != local,
                "请核对要恢复的版本和当前草稿。")
        if key.startswith("shared/"):
            payload = dict(current, values=values)
        else:
            # Never retrieve binary blobs from history or silently publish missing files.
            self.store.check_images(key, values, restoring=True)
            payload = {**current, **values}
        old = read(self.store.draft(key))
        require(digest(old) == current["rev"], "草稿已变更，请刷新。", 409)
        if old:
            write(self.backup(key, current["rev"]), old)
        return self.store.save(payload, undo=dict(rev=current["rev"], sha=source))

    def backup(self, key, rev):
        require(re.fullmatch("[0-9a-f]{64}", rev), "无效的备份编号。")
        return safe(self.store.private, "backups/" + checked(key).replace("/", "_") + "/" + rev + ".json")

    def undo(self, current, request):
        key = current["key"]
        undo = current.get("undo")
        require(undo and request.get("confirm") == current["rev"], "没有可撤回的恢复操作。", 409)
        if undo["rev"]:
            data = read(self.backup(key, undo["rev"]))
            require(data and digest(data) == undo["rev"] and json.loads(data)["base"] == current["base"],
                    "找不到完整的草稿备份。", 409)
            write(self.store.draft(key), data)
        else:
            self.store.discard(current)
        return self.store.load(key)
