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


def date_pattern(fields: dict[str, frozenset[str]]) -> str:
    """Compare projected labels first, then year sets. Never infer event identity."""
    if len(set(fields.values())) == 1:
        return "same_labels"
    years = [
        {year for label in labels for year in eda.TEXT_YEAR.findall(label)}
        for labels in fields.values()
    ]
    if not all(years):
        return "incomplete_years"
    if all(y == years[0] for y in years):
        return "same_years"
    if set.intersection(*years):
        return "shared_year"
    return "no_common_year"


def profile(cho: dict) -> list[str]:
    fields = {}
    for key in FIELDS:
        labels = frozenset(
            text.strip() for text, _ in eda.values_of(cho.get(key)) if text.strip()
        )
        if labels:
            fields[key] = labels
    metrics = ["records", *fields]
    if fields:
        metrics.append("label")
    if len(fields) > 1:
        metrics.extend(("multiple_fields", date_pattern(fields)))
    years = eda.text_years(cho)
    if years is not None:
        metrics.append("year")
        if not fields:
            metrics.append("coverage_only_year")
        metrics.append(f"first_year_century:{(years[0] - 1) // 100 + 1}")
    if any(
        eda.classify_place(text)[0] != "placeholder"
        for text, entity in eda.values_of(cho.get("spatial"))
        if not entity or entity.get("type") != "TimeSpan"
    ):
        metrics.append("spatial_label")
        if years:
            metrics.append("spatial_and_year")
    for key in ("dcType", "creator", "subject", "identifier", "isPartOf"):
        if cho.get(key):
            metrics.append(key)
    for kind in {s for s, _ in eda.values_of(cho.get("edmType")) if s}:
        metrics.append(f"medium:{kind}")
    if (
        len(
            {
                item["@language"]
                for item in (cho.get("title") or [])
                if isinstance(item, dict) and item.get("@language")
            }
        )
        > 1
    ):
        metrics.append("multiple_title_languages")
    uris = [
        uri
        for key in ("spatial", "creator", "subject", "dcType")
        for uri in eda.uris_in(cho.get(key))
    ]
    if uris:
        names = eda.vocabularies(uris)
        if names:
            metrics.append("vocabulary")
            metrics.extend(f"vocabulary:{name}" for name in sorted(names))
    return metrics


def provider_mix(counts: dict[str, dict[str, Counter]]) -> dict[str, float]:
    """Full provider rates weighted by each provider's S3 record count, in percent."""
    selected = counts["selected"]
    total = sum(v["records"] for v in selected.values())
    if not total:
        raise ValueError("Empty rights selection")
    expected = Counter()
    for provider, subset in selected.items():
        full = counts["all"][provider]
        for metric, n in full.items():
            expected[metric] += n * subset["records"] / full["records"]
    return {k: 100 * n / total for k, n in expected.items()}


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
        "provider_mix_percent": provider_mix(counts),
    }


if __name__ == "__main__":
    print(json.dumps(build(sample.EXPORT, sample.OUT / "stats.json"), sort_keys=True))
