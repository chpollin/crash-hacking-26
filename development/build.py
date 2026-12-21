"""Assemble the local experiment in a new directory outside the repository."""

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

if __package__:
    from . import cards, navigation, regional
    from .combine import combine
    from .versions import install
else:
    import cards
    import navigation
    import regional
    from combine import combine
    from versions import install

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


def build(out: Path, offline: Path | None = None) -> None:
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
    if offline is not None:
        shutil.copytree(offline, out / "offline")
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
    if (out / "offline/index.html").exists():
        history = history.replace(
            "  </ol>",
            """    <li>
      <h3><a href="offline/?view=map">December places in the local cache</a></h3>
      <p>Only six collections appear in this reconstruction. Two account for most of the records. The distribution reflects which authority records were available locally.</p>
      <small>Compare the <a href="offline/?view=cube&amp;open=geonames-2761367">Vienna records</a> with the <a href="offline/">selection counts</a>. A record can mention several places. The map uses the place selected by the pipeline.</small>
    </li>
  </ol>""",
        )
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
    combine(out)
    previous = out / "combined"
    if not previous.exists():
        # Capture the previous edition before applying the regional layout.
        shutil.copytree(out / "pilot", previous)
        for name in (
            "experiment.css",
            "main.js",
            "shared/start.js",
            "geo/cube.js",
            "shared/app.js",
            "shared/inspect.js",
            "shared/timeline.js",
            "shared/timeline.css",
            "shared/filterbar.js",
        ):
            shutil.copyfile(out / name, previous / name)
        previous_page = (out / "index.html").read_text(encoding="utf-8")
        previous_page = previous_page.replace(
            'href="#development"', 'href="/#development"'
        )
        previous_page = (
            previous_page[: previous_page.index('<section class="story"')]
            + previous_page[previous_page.index('<footer class="start-foot">') :]
        )
        previous_page = previous_page.replace('href="#about"', 'href="/#about"')
        (previous / "index.html").write_text(previous_page, encoding="utf-8")
    shutil.copyfile(out / "pilot/shared/panel.js", out / "shared/panel.js")
    navigation.install(out)
    cards.install(out)
    regional.install(out)
    install(out, archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--offline", type=Path, help="Local December map export")
    args = parser.parse_args()
    build(args.output, args.offline)
