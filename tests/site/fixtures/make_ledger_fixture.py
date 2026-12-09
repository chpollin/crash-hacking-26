"""Build the Provenance view's fixture workspace from eleven real export lines.

FIXTURE, not the Kulturpool holding. `tests/fixtures/pipeline/samples/S1-mini.jsonl`
holds eleven real nightly-export lines from ten providers. This script runs every
pipeline stage on them offline against the frozen authority responses, as
`tests/pipeline/test_reconcile.py` does, and then the workspace export with the
stage-one source records and the raw sample, which the Provenance aggregate needs.
A `kp:StubMarker` node in its own graph file sets the catalogue's `testData`, so
every view labels the build as test data. No count of this build describes the
holding.

Usage: python -X utf8 tests/site/fixtures/make_ledger_fixture.py OUT
Writes OUT/spacetime/, OUT/graph/S1-mini/ and the served export in OUT/data/.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "site"))

import build_workspace  # noqa: E402

from pipeline import (  # noqa: E402
    _common,
    build,
    extract,
    normalise,
    places,
    reconcile,
    timespan,
)
from pipeline.reconcile import Fetcher  # noqa: E402

SAMPLE = "S1-mini"
SAMPLES = REPO / "tests" / "fixtures" / "pipeline" / "samples"
AUTHORITY = REPO / "tests" / "fixtures" / "pipeline" / "authority"
RETRIEVED = "2026-11-26T00:03:20+00:00"
MARKER = {"@id": "kp:stub", "@type": "kp:StubMarker"}


def build_fixture(root: Path) -> dict:
    """Run the offline pipeline and the workspace export under root; return the catalogue."""
    patched = [
        (_common, "OUT", root / "spacetime"),
        (build, "GRAPH_OUT", root / "graph"),
        (build, "NETWORK", root / "network"),
        (build, "SAMPLES", SAMPLES),
    ]
    saved = [(module, name, getattr(module, name)) for module, name, _ in patched]
    cluster = {key: os.environ.pop(key, None) for key in ("DHINFRA_BASE_URL", "DHINFRA_API_KEY")}
    try:
        for module, name, value in patched:
            setattr(module, name, value)
        normalise.run(SAMPLE, SAMPLES, retrieved=RETRIEVED)
        places.run(SAMPLE)
        timespan.run(SAMPLE)
        reconcile.run(SAMPLE, fetcher=Fetcher(cache_root=AUTHORITY, offline=True))
        # An empty LLM cache keeps the run independent of data/benchmark/.
        extract.run(
            SAMPLE,
            offline=True,
            llm_cache=root / "no-llm-cache",
            fetcher=Fetcher(cache_root=AUTHORITY, offline=True),
        )
        build.run(SAMPLE)
    finally:
        for module, name, value in saved:
            setattr(module, name, value)
        os.environ.update({key: value for key, value in cluster.items() if value is not None})
    graph = root / "graph" / SAMPLE
    (graph / "fixture-marker.jsonld").write_text(json.dumps(MARKER) + "\n", encoding="utf-8")
    return build_workspace.build(
        graph,
        root / "data",
        root / "spacetime" / SAMPLE / "records.jsonl",
        SAMPLE,
        samples_dir=SAMPLES,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    catalog = build_fixture(parser.parse_args().out.resolve())
    rows = catalog["collections"]
    print(
        f"FIXTURE {catalog['buildVersion']}, {sum(row['count'] for row in rows)} objects "
        f"in {len(rows)} collections, provenance counts {catalog['ledger']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
