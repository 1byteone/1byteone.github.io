"""Publish the source bundle once, checking measured inputs against this checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "examples/portfolio-service"
sys.path.insert(0, str(SERVICE))
sys.dont_write_bytecode = True
import measure  # noqa: E402


def sources():
    files = [SERVICE / name for name in ("README.md", "pom.xml", "measure.py")]
    for directory in ("main/java", "test/java"):
        files.extend(sorted((SERVICE / "src" / directory).rglob("*.java")))
    for path in ("schema.sql", "application.properties", "static/index.html"):
        files.append(SERVICE / "src/main/resources" / path)
    return {p.relative_to(SERVICE).as_posix(): p.read_bytes().replace(b"\r\n", b"\n") for p in files}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true", help="refresh the public report from a new local run")
    args = parser.parse_args()
    measure.TARGET = SERVICE / "target"
    passed, _ = measure.tests()
    files = sources()
    hashes = {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}
    published = ROOT / "static/media/portfolio/evidence.json"
    path = measure.TARGET / "evidence.json" if args.record else published
    data = json.loads(path.read_text(encoding="utf-8"))
    if args.record:
        data["sources"] = hashes
    if data["sources"] != hashes or data["tests"] != passed:
        raise ValueError("Source or test changes require a fresh benchmark")
    if (data["warmup"], data["count"], data["concurrency"]) != (measure.WARMUP, measure.COUNT, 1):
        raise ValueError("Unexpected benchmark parameters")
    if set(data["runs"]) != set(measure.INPUTS):
        raise ValueError("Unexpected benchmark series")
    for name, row in data["runs"].items():
        samples = row["samples_ms"]
        if (row["input"] != measure.INPUTS[name] or len(samples) != measure.COUNT
                or any(v is None or v <= 0 for v in samples)
                or not measure.summary(samples).items() <= row.items()):
            raise ValueError("Invalid sample series: " + name)
    bundle = published.with_name("portfolio-service.zip")
    if args.record:
        published.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
        with zipfile.ZipFile(bundle, "w") as archive:
            for name, body in files.items():
                archive.writestr(zipfile.ZipInfo("portfolio-service/" + name), body, zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(bundle) as archive:
        expected = {"portfolio-service/" + name: body for name, body in files.items()}
        if archive.namelist() != list(expected) or any(archive.read(p) != raw for p, raw in expected.items()):
            raise ValueError("The published source bundle is stale")
    print(f"{len(passed)} tests, {len(files)} source files, ZIP {bundle.stat().st_size} bytes")


if __name__ == "__main__":
    main()
