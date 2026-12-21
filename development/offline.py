"""Build a separate December S3 geographic subset with the flat script pipeline."""

import argparse
import json
import shutil
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from development.build import PILOT, ROOT, archive
from pipeline import _common, build, reconcile


def select(source: Path, stage: Path) -> dict:
    """Keep whole records with any georeferenced mention. Stage 7 chooses placements."""
    resolution = json.loads((stage / "resolution.json").read_text(encoding="utf-8"))
    keys = {key for key, row in resolution.items() if row.get("hasGeo")}
    selected = total = 0
    with ExitStack() as stack:
        names = ["mentions.jsonl", "records.jsonl", "timespans.jsonl"]
        inputs = [stack.enter_context((source / name).open("rb")) for name in names]
        outputs = [stack.enter_context((stage / name).open("xb")) for name in names]
        for rows in zip(*inputs, strict=True):
            total += 1
            if any(m.get("placeKey") in keys for m in json.loads(rows[0])["mentions"]):
                selected += 1
                for stream, row in zip(outputs, rows, strict=True):
                    stream.write(row)
    if not selected:
        raise ValueError("The offline cache produced no geographic candidates")
    return {"total": total, "selected": selected}


def graph(out: Path) -> None:
    stage = out / "S3"
    source = _common.OUT / "S3"
    counts = select(source, stage)
    _common.write_json(out / "counts.json", counts)
    run = json.loads((stage / "reconcile-run.json").read_text(encoding="utf-8"))
    _common.write_jsonl(stage / "runs.jsonl", [run])
    with (
        patch.object(_common, "OUT", out),
        patch.object(build, "GRAPH_OUT", out / "graph"),
    ):
        build.run("S3", with_relations=False)


def publish_local(out: Path) -> None:
    """Use only the pilot's static assets. Rebuild all record files from the subset."""
    site = out / "www"
    archive(
        PILOT,
        site,
        "assets",
        "explore",
        "fonts",
        "geo",
        "shared",
        "vendor",
        "main.js",
        "index.html",
    )
    for script, extra in [
        ("build_site_data", ["--detail-packs"]),
        ("build_explore_records", []),
    ]:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "site" / f"{script}.py"),
                "--graph",
                "graph/S3",
                "--out",
                "www/data",
                *extra,
            ],
            cwd=out,
            check=True,
        )
    verify_records(out)
    label_subset(out)


def verify_records(out: Path) -> None:
    """Check that the dated bins and residual Explore shards partition the selection."""
    expected = {row["id"] for row in _common.read_jsonl(out / "S3/mentions.jsonl")}
    for folder in ("bins", "explore-records"):
        for path in (out / "www/data" / folder).glob("*.json"):
            for record in json.loads(path.read_text(encoding="utf-8"))["records"]:
                if record["id"] not in expected:
                    raise ValueError(f"Unexpected or duplicate record in {path.name}")
                expected.remove(record["id"])
    if expected:
        raise ValueError(f"{len(expected)} selected records missing in the export")


def label_subset(out: Path) -> None:
    site = out / "www"
    index = site / "data/bins.json"
    payload = json.loads(index.read_text(encoding="utf-8"))
    meta = payload["meta"]
    counts = json.loads((out / "counts.json").read_text(encoding="utf-8"))
    summary = json.loads((out / "graph/S3/summary.json").read_text(encoding="utf-8"))
    if not (
        counts["selected"] == summary["records"] == meta["records"]
        and summary["totals"]["placed"]
        == meta["placed"] + meta["composition"]["placeOnly"]
        and meta["placed"] > 0
    ):
        raise ValueError("The sampled rows, graph and site disagree")
    meta["source"] = "December S3 offline geographic subset"
    index.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    page = site / "index.html"
    note = (
        f"Of {counts['total']:,} December records, {counts['selected']:,} mention a place "
        "for which the local authority cache supplies coordinates. "
        f"The cube shows {meta['placed']:,} dated records before filtering. "
        f"Another {meta['composition']['placeOnly']:,} have a placement but no date. "
        "This selection reflects cache coverage and excludes the rest of the collection."
    )
    html = page.read_text(encoding="utf-8").replace(
        "Found in Space and Time", "December subset"
    )
    html = html.replace(
        '<p class="start-sub">(by a team of AI agents)</p>',
        f'<p class="start-sub">{note}</p>',
    )
    html = html.replace(" (by a team of AI agents)", "")
    html = html.replace("<p>Metadata:", f"<p>{note}</p><p>Metadata:")
    page.write_text(html, encoding="utf-8")


def reconstruct(out: Path) -> None:
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("Choose a new scratch directory outside the repository")
    out.mkdir(parents=True)
    stage = out / "S3"
    stage.mkdir()
    shutil.copyfile(_common.OUT / "S3/places.jsonl", stage / "places.jsonl")
    with patch.object(_common, "OUT", out):
        reconcile.run("S3", offline=True)
    graph(out)
    publish_local(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    reconstruct(parser.parse_args().output.resolve())
