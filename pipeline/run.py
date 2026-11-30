"""Runner of the Place-and-Time pipeline.

Usage, from the repository root:
    python -m pipeline.run --source graz-museum --stage all
    python -m pipeline.run --source graz-museum --stage reconcile --offline
    python -m pipeline.run --source graz-museum --stage extract --dry-run
    python -m pipeline.run --source graz-museum --stage fixture

Stages: normalise -> reconcile -> extract -> build; `all` runs them in order
(extract in dry mode unless the DHinfra variables are set). `fixture` writes
tests/fixtures/pipeline/graph-sample.jsonl from the built graph and is never
part of `all`. Stage reports go to stdout as JSON; the exit code is 1 when a
stage collected errors.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import build, extract, normalise, reconcile

STAGES = ("normalise", "reconcile", "extract", "build")


def _print(stage: str, report: dict) -> None:
    print(f"==== {stage}")
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=sorted(normalise.READERS), required=True)
    parser.add_argument("--stage", choices=[*STAGES, "all", "fixture"], default="all")
    parser.add_argument("--offline", action="store_true", help="use only the frozen caches, no network")
    parser.add_argument("--dry-run", action="store_true", help="extract writes planned requests only")
    parser.add_argument("--batch-size", type=int, default=10)
    args = parser.parse_args(argv)

    stages = STAGES if args.stage == "all" else (args.stage,)
    failed = False
    for stage in stages:
        if stage == "normalise":
            report = normalise.normalise(args.source)
            failed |= bool(report["errors"] or report["reader"].get("truncated"))
        elif stage == "reconcile":
            report = reconcile.reconcile(args.source, offline=args.offline)
            failed |= bool(report["httpErrors"])
        elif stage == "extract":
            report = extract.extract(args.source, args.batch_size, dry_run=args.dry_run, offline=args.offline)
            failed |= bool(report.get("errors"))
        elif stage == "build":
            report = build.build(args.source)
        else:
            report = build.build_fixture(args.source)
        _print(stage, report)
    if failed:
        print("WARNUNG a stage collected errors; see its report", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
