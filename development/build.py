"""Assemble the local experiment in a new directory outside the repository."""

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT = "0d313e715f521d15e621812895ed3ac878ce1fae"
EARLY = "3eaf1dbdde733d8c023f99985c586532f995818a"


def archive(revision: str, target: Path, *paths: str) -> None:
    with tempfile.TemporaryDirectory() as scratch:
        bundle = Path(scratch) / "site.zip"
        subprocess.run(
            ["git", "archive", "-o", str(bundle), revision, *paths],
            cwd=ROOT,
            check=True,
        )
        with zipfile.ZipFile(bundle) as files:
            files.extractall(target)


def build(out: Path) -> None:
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("Choose a new directory outside the repository")
    data = ROOT / "data/site/full-open/data"
    if not (data / "workspace.json").is_file():
        raise FileNotFoundError("Build the full OPEN workspace first")
    out.mkdir(parents=True)
    pilot = out / "pilot"
    archive(PILOT, pilot)
    early = out / "early"
    archive(
        EARLY + ":site",
        early,
        "index.html",
        "main.js",
        "assets",
        "fonts",
        "geo",
        "shared",
        "vendor",
        "without-place",
    )
    shutil.copytree(pilot / "data", early / "data")
    shutil.copytree(pilot, out, dirs_exist_ok=True)
    workspace = out / "collections"
    for src in (ROOT / "site").rglob("*"):
        if (
            src.suffix
            in {
                ".html",
                ".js",
                ".css",
                ".woff2",
                ".json",
                ".png",
                ".svg",
                ".webp",
                ".txt",
            }
            and src.is_file()
        ):
            dest = workspace / src.relative_to(ROOT / "site")
            if "data" in dest.relative_to(workspace).parts:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
    for src in data.rglob("*.json"):
        dest = workspace / "data" / src.relative_to(data)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    subprocess.run(
        [sys.executable, "-m", "analysis.basel_check", str(out / "basel")],
        cwd=ROOT,
        check=True,
    )
    refine(out)


def refine(out: Path) -> None:
    source = Path(__file__).parent
    template = (out / "pilot/index.html").read_text(encoding="utf-8")
    intro = (source / "intro.html").read_text(encoding="utf-8")
    start = template.index('<div class="start-head">')
    end = template.index('<nav class="tiles"')
    page = template[:start] + intro + template[end:]
    page = page.replace(
        "</head>", '<link rel="stylesheet" href="experiment.css"></head>'
    )
    history = (source / "history.html").read_text(encoding="utf-8")
    page = page.replace(
        '<footer class="start-foot">', history + '<footer class="start-foot">'
    )
    (out / "index.html").write_text(page, encoding="utf-8")
    shutil.copyfile(source / "experiment.css", out / "experiment.css")
    # The pilot unhides the landing page only after the records arrive.
    main = (out / "pilot/main.js").read_text(encoding="utf-8")
    ready = "renderStart(model, views, state);"
    main = main.replace(
        ready, ready + "\n      document.querySelector(':target')?.scrollIntoView();"
    )
    (out / "main.js").write_text(main, encoding="utf-8")
    preview = (out / "pilot/shared/start.js").read_text(encoding="utf-8")
    preview = preview.replace(
        "Find objects by place", "Larger dots show more records at a place."
    )
    preview = preview.replace(
        "See dated objects by place", "Higher points show later decades."
    )
    preview = preview.replace(
        "Compare collections by decade", "Darker cells show more records per decade."
    )
    (out / "shared/start.js").write_text(preview, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
