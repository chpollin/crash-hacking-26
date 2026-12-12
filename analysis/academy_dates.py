"""Audit the German role labels of the Vienna Academy against its S3 graph.

Run python -m analysis.academy_dates from the repository root (script pipeline).
Match by identifier, independent of graph sharding. Each German prefix counts
once per object. Keep missing German labels distinct from missing source fields.
"""

import gzip
import json
from collections import Counter
from pathlib import Path

PROVIDER = "kp:collection/kunstsammlungen-der-akademie-der-bildenden-kuenste-wien"


def roles(cho: dict) -> set[str]:
    return {
        line.partition(":")[0].strip()
        for value in cho.get("created", [])
        if isinstance(value, dict) and value.get("@language") == "de"
        for line in value["@value"].splitlines()
        if ":" in line
    }


def audit(samples: Path, graph: Path) -> dict:
    (source,) = samples.glob("akademie-der-bildenden-kuenste-core__*.jsonl.gz")
    pending: dict[str, set[str]] = {}
    counts: Counter = Counter()
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            key = record["kp_id"]
            cho = record["content"]["aggregatedCHO"]
            labels = roles(cho)
            if key in pending or (cho.get("created") and not labels):
                raise ValueError(f"Duplicate ID or unexpected date format: {key}")
            pending[key] = labels
            counts.update(labels)
    if not pending:
        raise ValueError(f"No records in {source}")
    outcomes: Counter = Counter()
    multiple = []
    for path in sorted(graph.glob("records-*.jsonld")):
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                if PROVIDER not in line:
                    continue
                node = json.loads(line)
                if node["schema:provider"] != PROVIDER:
                    continue
                key = node["schema:identifier"]
                labels = pending.pop(key)
                spans = node["kp:timeSpans"]
                outcome = (
                    ",".join(s["kp:timeRole"] for s in spans) or node["kp:dateGap"]
                )
                outcomes[f"{len(labels)} roles, {outcome}"] += 1
                if len(labels) > 1:
                    multiple.append(key)
    if pending:
        raise ValueError(f"Unmatched source records: {len(pending)}")
    return {"roles": counts, "outcomes": outcomes, "multiple": sorted(multiple)}


if __name__ == "__main__":
    print(json.dumps(audit(Path("data/samples/S3"), Path("data/graph/S3")), indent=2))
