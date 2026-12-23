"""Measure the final expanded site. Store history outside the Pages artifact."""
import argparse
from collections import Counter
from heapq import nlargest
import json
import os
from pathlib import Path
import subprocess
import tempfile

import yaml

from stage_pages import inventory, REPO

MIB = 1024**2
BUDGET = 1_000_000_000
BASELINE = dict(sha="0149e178b5f047a1afd4ffe1d6b432a4180541b9", run=51314143054,
                bytes=886_503_277, upload_bytes=442_911_137)
MAIN = "main+shared"


def routes(registry):
    result = {}
    for theme in yaml.safe_load(registry.read_bytes())["themes"]:
        if not theme.get("available"):
            continue
        for name in ("preview_path", "preview_path_en"):
            if name not in theme and name.endswith("_en"):
                continue
            path = theme[name]
            if not path.startswith("/") or not path.endswith("/") or path == "/" or path in result:
                raise ValueError(f"Invalid or ambiguous theme prefix: {path}")
            result[path] = theme["id"]
    return sorted(result.items(), key=lambda item: -len(item[0]))


def measure(root, registry):
    prefixes = routes(registry)
    themes = Counter({key: 0 for _, key in prefixes})
    types, directories = Counter(), Counter()
    files = inventory(root)
    if "index.html" not in files:
        raise ValueError("Missing homepage")
    for name, (size, _) in files.items():
        owner = next((key for prefix, key in prefixes if ("/" + name).startswith(prefix)), MAIN)
        themes[owner] += size
        types[Path(name).suffix.lower() or "(none)"] += size
        directories[name.split("/", 1)[0] if "/" in name else "/"] += size
    total = sum(themes.values())
    largest = nlargest(15, files, key=lambda name: files[name][0])
    return dict(bytes=total, budget=BUDGET, remaining=BUDGET - total, files=len(files),
                themes=themes, types=types, directories=directories, pagefind=directories["pagefind"],
                largest=[dict(path=k, bytes=files[k][0]) for k in largest])


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True, encoding="utf-8", timeout=45)


def previous():
    # Only trust a report from the most recent successful main deployment.
    runs = json.loads(gh("run", "list", "--workflow", "deploy.yml", "--branch", "main",
                         "--status", "success", "--limit", "1", "--json", "databaseId,headSha"))
    if not runs or runs[0]["headSha"] == BASELINE["sha"]:
        return BASELINE, "第二轮实测基线（无分项历史）"
    run = runs[0]
    with tempfile.TemporaryDirectory() as directory:
        gh("run", "download", str(run["databaseId"]), "-n", "pages-capacity", "-D", directory)
        report = json.loads((Path(directory) / "capacity.json").read_bytes())
    if (report.get("version") != 1 or report["sha"] != run["headSha"]
            or report["run"] != run["databaseId"] or type(report["bytes"]) is not int
            or not 0 < report["bytes"] < BUDGET
            or any(type(size) is not int or size < 0 for size in report["themes"].values())
            or sum(report["themes"].values()) != report["bytes"]
            or (report.get("upload_bytes") is not None and type(report["upload_bytes"]) is not int)):
        raise ValueError("Invalid capacity baseline")
    return report, "上次成功部署"


def compare(data, old, label):
    data["baseline"] = dict(sha=old["sha"], run=old["run"], source=label, bytes=old["bytes"],
                            upload_bytes=old.get("upload_bytes"))
    data["delta"] = data["bytes"] - old["bytes"]
    data["upload_delta"] = (data["upload_bytes"] - old["upload_bytes"]
                            if data.get("upload_bytes") and old.get("upload_bytes") else None)
    alerts = []
    if data["remaining"] <= 0:
        alerts.append("发布目录已达到或超过仓库预算")
    elif data["remaining"] < BUDGET // 10:
        alerts.append("仓库预算余量低于 10%")
    if data["delta"] >= 10 * MIB:
        alerts.append("发布目录增长至少 10 MiB")
    changes = {}
    for key, size in data["themes"].items():
        before = old.get("themes", {}).get(key)
        changes[key] = None if before is None else size - before
        if before is not None and size - before >= max(2 * MIB, before // 5):
            alerts.append(f"{key} 增长至少 2 MiB 且达到 20%")
    data.update(theme_deltas=changes, alerts=alerts)


def mib(value, signed=False):
    if value is None:
        return "—"
    return f"{value / MIB:+.2f}" if signed else f"{value / MIB:.2f}"


def markdown(data):
    ref = data["baseline"]
    lines = [
        "## Pages 发布容量", "",
        f"对照 {ref['source']} · {ref['sha'][:10]} · run {ref['run']}。— 表示无可比数据。", "",
        "| 指标 | MiB | 变化 MiB |", "|---|---:|---:|",
        f"| 展开目录（{data['files']} 文件） | {mib(data['bytes'])} | {mib(data['delta'], True)} |",
        f"| Actions 上传包 | {mib(data['upload_bytes'])} | {mib(data['upload_delta'], True)} |",
        f"| Pagefind（已计入） | {mib(data['pagefind'])} | — |", "",
        f"仓库预算 {BUDGET:,} 字节，余量 {data['remaining']:,} 字节。平台配额另计。",
        f"本次打包排除 {data['excluded_files']} 个文件，合计 {mib(data['saved'])} MiB。", "",
        *[f"- ⚠ {warning}" for warning in data["alerts"]], "",
        "按发布路径归属，共享资源计入 main+shared。", "",
        "| 主站与主题 | MiB | 变化 MiB |", "|---|---:|---:|",
    ]
    for name, size in data["themes"].most_common():
        lines.append(f"| {name} | {mib(size)} | {mib(data['theme_deltas'][name], True)} |")
    for label, key in (("类型", "types"), ("顶层目录", "directories")):
        lines.extend(["", label + " · " + " / ".join(f"{k} {mib(s)} MiB" for k, s in data[key].most_common(6))])
    lines.extend(["", "### 最大文件", ""])
    lines.extend(f"- {mib(o['bytes'])} MiB · `{o['path']}`" for o in data["largest"][:5])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path, help="External folder containing assets.json")
    parser.add_argument("--expected", type=int)
    parser.add_argument("--actions", action="store_true")
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(args.root.resolve()):
        raise ValueError("Keep reports outside the site")
    data = measure(args.root, REPO / "data/theme_registry.yaml")
    stage = json.loads((args.out / "assets.json").read_bytes())
    if args.expected is not None and args.expected != data["bytes"]:
        raise ValueError("Published size changed after the budget check")
    if data["bytes"] != stage["copied_bytes"] + data["pagefind"]:
        raise ValueError("Unexpected change between staging and indexing")
    run = int(os.getenv("GITHUB_RUN_ID", "0"))
    data.update(version=1, run=run, sha=os.getenv("GITHUB_SHA", "local"), upload_bytes=None,
                saved=stage["saved"], excluded_files=len(stage["excluded"]))
    old, label = BASELINE, "第二轮实测基线（本机对照）"
    if args.actions:
        try:
            old, label = previous()
        except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as error:
            print(f"::warning::Capacity history unavailable ({type(error).__name__})")
            old, label = BASELINE, "历史报告不可用，回退第二轮实测基线"
        try:
            result = json.loads(gh("api", f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{run}/artifacts"))
            data["upload_bytes"] = next(a["size_in_bytes"] for a in result["artifacts"] if a["name"] == "github-pages")
        except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError):
            print("::warning::No size available for this Pages upload")
    compare(data, old, label)
    report = markdown(data)
    (args.out / "capacity.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    (args.out / "capacity.md").write_text(report, encoding="utf-8")
    print(report)
    if args.actions:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(report)
        for warning in data["alerts"]:
            print(f"::warning::{warning}")
    if data["remaining"] <= 0:
        raise SystemExit("Pages budget exhausted")


if __name__ == "__main__":
    main()
