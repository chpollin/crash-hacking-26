"""Runner of the Place-and-Time pipeline over the export samples.

Usage, from the repository root:
    python -m pipeline.run --source S1 --stage all
    python -m pipeline.run --source S2 --stage all --offline
    python -m pipeline.run --source S2 --stage extract --offline --llm-replay pipeline/frozen/deepseek-s2-pilot
    python -m pipeline.run --source S3 --stage normalise,places,time
    python -m pipeline.run --source S3 --stage correspondence
    python -m pipeline.run --source S0 --stage fixture

`--source` is a sample (S0, S1, S2, S3; `graz-museum` is an alias of S0).
Stages in order: normalise (1), places (2), time (3), reconcile (4),
extract (5, gazetteer, then the frozen LLM values of the benchmark run; sends no LLM request),
build (7, data/graph/<sample>/), report (measurement). `all` runs them in
order; `--stage` also takes a comma-separated list. `correspondence` is an
opt-in role proposal review export. `fixture` writes
tests/fixtures/pipeline/graph-sample.jsonl from the built S0 graph and is
never part of `all`. Stage reports go to stdout as JSON; the exit code is 1
when a stage collected errors.

Run order with the network step (knowledge/pipeline.md, Running): the first
merge runs without relations, because stage 7 fails on relations whose
evidence cites statements of an earlier graph.
    python -m pipeline.run --source S1 --stage normalise,places,time,reconcile,extract
    python -m pipeline.run --source S1 --stage build --without-relations
    python network/build.py --graph data/graph/S1 --source S1 --out data/network/S1
    python network/check_relations.py --graph data/graph/S1 --network data/network/S1
    python -m pipeline.run --source S1 --stage build,report
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import (
    build,
    correspondence_roles,
    extract,
    measure,
    normalise,
    places,
    reconcile,
    timespan,
)

STAGES = ("normalise", "places", "time", "reconcile", "extract", "build", "report")
# Keys whose lists can be long; the runner prints their length only.
LONG_KEYS = frozenset(
    {
        "providers",
        "byProvider",
        "placeholders",
        "topUnresolved",
        "unknownFormats",
        "outsideMapExtent",
    }
)


def _print(stage: str, report: dict) -> None:
    short = {
        k: (f"<{len(v)} entries>" if k in LONG_KEYS and isinstance(v, list | dict) else v) for k, v in report.items()
    }
    print(f"==== {stage}")
    print(json.dumps(short, ensure_ascii=False, indent=2))


def _stages(value: str) -> tuple[str, ...]:
    if value == "all":
        return STAGES
    chosen = tuple(v.strip() for v in value.split(","))
    unknown = [v for v in chosen if v not in (*STAGES, "correspondence", "fixture")]
    if unknown:
        raise argparse.ArgumentTypeError(f"unknown stage(s): {', '.join(unknown)}")
    return chosen


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=normalise.SOURCES, required=True)
    parser.add_argument("--stage", type=_stages, default=STAGES)
    parser.add_argument("--offline", action="store_true", help="use only the frozen caches, no network")
    parser.add_argument(
        "--llm-replay",
        type=Path,
        action="append",
        help="directory containing sample.jsonl, run.json and the frozen LLM cache (repeatable)",
    )
    parser.add_argument(
        "--without-relations",
        action="store_true",
        help="build without reading data/network/<sample>/ (first merge, before the network step)",
    )
    args = parser.parse_args(argv)
    sample = normalise.canonical_sample(args.source)
    replay = tuple(path.resolve() for path in args.llm_replay) if args.llm_replay else None

    failed = False
    for stage in args.stage:
        if stage == "normalise":
            report = normalise.run(sample)
            failed |= bool(report["errors"])
        elif stage == "places":
            report = places.run(sample)
        elif stage == "time":
            report = timespan.run(sample)
        elif stage == "reconcile":
            report = reconcile.run(sample, offline=args.offline)
            failed |= bool(report["httpErrors"])
        elif stage == "extract":
            try:
                report = extract.run(sample, offline=args.offline, llm_replay=replay)
            except (OSError, ValueError, KeyError) as exc:
                if replay is None:
                    raise
                parser.error(f"cannot replay frozen LLM run: {exc}")
            failed |= bool(report["llm"].get("labelCascade", {}).get("httpErrors"))
        elif stage == "correspondence":
            report = correspondence_roles.run(sample)
        elif stage == "build":
            report = build.run(sample, with_relations=not args.without_relations)
        elif stage == "report":
            report = measure.run(sample)
        else:
            report = build.build_fixture(sample)
        _print(stage, report)
    if failed:
        print("WARNING a stage collected errors. See its report.", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
