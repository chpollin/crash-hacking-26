"""Compare date evidence before and after the aggregation rights filter.

Run python -m analysis.date_selection from the repository root (script pipeline).
Stream the export without extracting files. Count each property once per record,
independently of repeated labels. Use the existing year heuristic separately:
coverage can mean space, and an explicit placeholder still occupies a field.
Reject incomplete runs before printing the JSON report.
"""

import hashlib
import json
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

from analysis import eda
from scripts import sample

FIELDS = ("created", "date", "issued", "temporal")


def profile(cho: dict) -> list[str]:
    fields = [
        key
        for key in FIELDS
        if any(label.strip() for label, _ in eda.values_of(cho.get(key)))
    ]
    metrics = ["records", *fields]
    if fields:
        metrics.append("label")
    if len(fields) > 1:
        metrics.append("multiple_fields")
    if eda.text_years(cho) is not None:
        metrics.append("year")
        if not fields:
            metrics.append("coverage_only_year")
    return metrics


def build(archive: Path, stats: Path) -> dict:
    expected = json.loads(stats.read_text(encoding="utf-8"))["providers"]
    counts: dict[str, dict[str, Counter]] = {
        group: defaultdict(Counter) for group in ("all", "selected")
    }
    with archive.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            if not member.isfile() or not member.name.endswith(".jsonl"):
                continue
            stream = tar.extractfile(member)
            if stream is None:
                raise ValueError(member.name)
            for number, line in enumerate(stream, 1):
                try:
                    record = json.loads(line)
                    content = record["content"]
                    provider = (
                        sample.text(content.get("dataProvider"))
                        or record.get("institution_id")
                        or "unknown"
                    )
                    metrics = profile(content["aggregatedCHO"])
                    counts["all"][provider].update(metrics)
                    if sample.is_open(content.get("edmRights")):
                        counts["selected"][provider].update(metrics)
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    raise ValueError(f"{member.name} line {number}: {exc}") from exc
    for group, key in (("all", "records"), ("selected", "open")):
        actual = {p: c["records"] for p, c in counts[group].items()}
        if actual != {p: v[key] for p, v in expected.items() if v[key]}:
            raise ValueError(f"{group} differs from {stats}, check the snapshot")
    return {
        "sha256": digest,
        "totals": {k: sum(v.values(), Counter()) for k, v in counts.items()},
        "providers": counts,
    }


if __name__ == "__main__":
    print(json.dumps(build(sample.EXPORT, sample.OUT / "stats.json"), sort_keys=True))
