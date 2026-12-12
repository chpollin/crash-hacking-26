"""Join selected date and temporal pairs to the local graph by Kulturpool ID.

Run python -m analysis.date_pairs from the repository root (script pipeline).
Compare original arrays before projection. Count graph roles independently.
The cadastral region is the penultimate comma-separated place component in
this export. Reject a changed source shape instead of guessing its meaning.
"""

import gzip
import json
from collections import Counter
from pathlib import Path

from analysis.eda import plain

CADASTRE = "readcoop-franzi"
PROVIDERS = (CADASTRE, "salzburg-museum-gmbh", "keltenmuseum-hallein-core")


def source_pair(provider: str, cho: dict) -> str:
    if provider != CADASTRE:
        return "identical" if cho["date"] == cho["temporal"] else "different"
    (year,) = cho["date"]
    (period,) = cho["temporal"]
    (location,) = cho["spatial"]
    parts = plain(location).rsplit(", ", 2)
    if len(parts) != 3:
        raise ValueError(f"Unexpected cadastral location: {location}")
    return f"{parts[1]} | {year} | {plain(period)}"


def audit(samples: Path, graph: Path) -> dict:
    pending = {}
    counts = {p: Counter() for p in PROVIDERS}
    for provider in PROVIDERS:
        (source,) = samples.glob(f"{provider}__*.jsonl.gz")
        with gzip.open(source, "rt", encoding="utf-8") as stream:
            for line in stream:
                record = json.loads(line)
                key = record["kp_id"]
                if key in pending:
                    raise ValueError(f"Duplicate source ID {key}")
                pending[key] = (
                    provider,
                    source_pair(provider, record["content"]["aggregatedCHO"]),
                )
    seen = set()
    for path in sorted(graph.glob("records-*.jsonld")):
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                node = json.loads(line)
                key = node["schema:identifier"]
                if key not in pending:
                    continue
                if key in seen:
                    raise ValueError(f"Duplicate graph ID {key}")
                seen.add(key)
                provider, pair = pending[key]
                roles = sorted(
                    f"{s['kp:sourceField']}={s['kp:timeRole']}"
                    for s in node["kp:timeSpans"]
                    if s["kp:sourceField"] in ("date", "temporal")
                )
                primary = node.get("kp:timeSpan") or {}
                year = primary.get("kp:begin") if provider == CADASTRE else ""
                counts[provider][
                    f"{pair} | {','.join(roles) or 'no pair spans'} | {year}".strip(
                        " |"
                    )
                ] += 1
    if len(seen) != len(pending) or not all(counts.values()):
        raise ValueError("Missing source or graph records")
    return counts


if __name__ == "__main__":
    print(json.dumps(audit(Path("data/samples/S3"), Path("data/graph/S3")), indent=2))
