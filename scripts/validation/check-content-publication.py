"""Build a temporary bilingual site to exercise publication and translation rules."""
import os
import shutil
import subprocess
import tempfile
from datetime import date, timedelta
from pathlib import Path

from bs4 import BeautifulSoup


def fixtures(content):
    yesterday = date.today() - timedelta(days=1)
    for lang in ("zh", "en"):
        for section in ("blog", "projects"):
            for key, extra in {
                "single": "",
                "paired": f"translationKey: check-shared-{section}",
                "draft": "draft: true",
                "scheduled": "publishDate: 2099-01-01",
                "expired": "expiryDate: 2020-01-01",
            }.items():
                name = f"check-{key}-{lang}"
                bundle = content / lang / section / name
                bundle.mkdir()
                (bundle / "index.md").write_text(
                    f'---\ntitle: "{section} {name}"\ndate: {yesterday}\nfeatured: true\n'
                    f'tags: [Agent]\nsummary: "Temporary test entry"\n{extra}\n---\n## Test\n\nSample.\n',
                    encoding="utf8",
                )


def page(directory):
    return BeautifulSoup((directory / "index.html").read_text(encoding="utf8"), "html.parser")


def verify(dest, prefix, lang):
    folder, other, opposite = ("", "en", "en/") if lang == "zh" else ("en/", "zh", "")
    root = dest / folder
    library = page(root / "library")
    for section in ("blog", "projects"):
        assert page(root / section / f"check-single-{lang}").select_one("[data-translation-note]")
        assert not page(root / section / f"check-paired-{lang}").select_one("[data-translation-note]")
        for status in ("draft", "scheduled", "expired"):
            assert not (root / section / f"check-{status}-{lang}").exists()
            assert f"check-{status}-" not in str(library)

    def originals(doc, home):
        actual = {a["href"] for a in doc.select("[data-original]") if "/check-" in a["href"]}
        expected = {f"/{home}{kind}/check-single-{other}/" for kind in ("blog", "projects")}
        assert actual == expected, (actual, expected)

    originals(library, prefix + opposite)
    if not prefix:
        for path in ("ai-lab/", "themes/matthewtrent/", "themes/engineer-terminal/termfolio/"):
            def localized(part):
                return part + path if path == "ai-lab/" else path + part
            originals(page(dest / "reader-exports" / localized(folder) / "library"), localized(opposite))
    print(f"{prefix or 'root'} {lang}: originals, paired slugs, draft, scheduled and expired entries passed")


def check(base):
    config = base / "config"
    content = base / "content"
    shutil.copytree("config", config)
    shutil.copytree("content", content)
    languages = config / "_default/languages.yaml"
    text = languages.read_text(encoding="utf8")
    assert text.count("contentDir: content/") == 2
    languages.write_text(text.replace("contentDir: content/", f"contentDir: {content.as_posix()}/"), encoding="utf8")
    fixtures(content)
    for env, prefix in (("production", ""), ("ai-pixel-world", "themes/ai-pixel-world/")):
        dest = base / "output" / env
        subprocess.run(["hugo.exe" if os.name == "nt" else "hugo", "--minify", "--configDir", str(config),
                        "--environment", env, "--destination", str(dest),
                        "--baseURL", "https://1byteone.github.io/" + prefix], check=True)
        for lang in ("zh", "en"):
            verify(dest, prefix, lang)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="blog-publication-") as temp:
        check(Path(temp).resolve())
