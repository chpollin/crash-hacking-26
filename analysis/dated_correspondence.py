"""Measure dated Wienbibliothek correspondence in the full OPEN pipeline inputs.

Run python analysis/dated_correspondence.py from the repository root. This flat
script uses the network builder's literal title match and the date projection's
eligibility rule on the stage-three primary span. It reads no site export.
"""

import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "network"), str(ROOT / "site")]
from network.build import _export_values, _is_letter, linkable  # noqa: E402
from network.survey import letter_edges, norm  # noqa: E402
from workspace_evidence import _time  # noqa: E402


def names(cho: dict, field: str) -> dict[str, str | None]:
    return {
        label: (entity or {}).get("id")
        for label, entity in _export_values(cho, field)
        if linkable(label)
    }


def main() -> None:
    (source,) = (ROOT / "data/samples_all/S3").glob("wien-bibliothek__*.jsonl.gz")
    times = ROOT / "data/spacetime/S3/timespans.jsonl"
    counts = Counter()
    examples = {}
    seen = set()
    candidates = {}
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            rid = row["kp_id"]
            if rid in seen:
                raise ValueError(f"Duplicate raw record {rid}")
            seen.add(rid)
            cho = row["content"]["aggregatedCHO"]
            title = next((v for v, _ in _export_values(cho, "title")), "")
            if not _is_letter("wienbibliothek-im-rathaus", title):
                continue
            counts["letter_titles"] += 1
            writers = names(cho, "creator")
            subjects = names(cho, "subject")
            counts["with_writer"] += bool(writers)
            pairs = set(
                letter_edges(
                    {
                        "title": [title],
                        "creator": list(writers),
                        "subject": list(subjects),
                    }
                )
            )
            if pairs:
                writers = {norm(k): v for k, v in reversed(writers.items())}
                subjects = {norm(k): v for k, v in reversed(subjects.items())}
                candidates[rid] = (title, writers, subjects, pairs)
    counts["raw_provider_records"] = len(seen)
    counts["with_writer_and_recipient"] = len(candidates)
    pair_counts = Counter()
    acceptance = []
    with times.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            rid = row["id"]
            counts["stage_three_rows"] += 1
            if rid not in candidates:
                continue
            title, writers, subjects, pairs = candidates.pop(rid)
            date = _time(row["creation"] or {})
            if not date or date["status"] not in {"asserted", "confirmed"}:
                counts["ineligible_date"] += 1
                continue
            counts["dated"] += 1
            counts["date_role_" + date["role"]] += 1
            recipients = {r for _, r in pairs}
            surnames = {r.split(",")[0] for r in recipients}
            counts["multiple_recipients"] += len(recipients) > 1
            counts["recipients_share_surname"] += len(surnames) < len(recipients)
            counts["multiple_writers"] += len({w for w, _ in pairs}) > 1
            counts["both_gnd_in_at_least_one_pair"] += any(
                "d-nb.info/gnd/" in (writers[w] or "")
                and "d-nb.info/gnd/" in (subjects[r] or "")
                for w, r in pairs
            )
            pair_counts.update(pairs)
            if ("Suttner, Bertha von", "Glücksmann, Heinrich") in pairs and date[
                "start"
            ] <= 1894 <= date["end"]:
                acceptance.append(rid)
            kind = "one" if len(recipients) == 1 else "multiple"
            if len(surnames) < len(recipients):
                kind = "same_surname"
            sample = examples.setdefault(kind, [])
            if len(sample) < 6:
                sample.append(
                    {
                        "id": rid,
                        "title": title,
                        "writers": writers,
                        "recipients": {r: subjects[r] for r in sorted(recipients)},
                        "source_field": row["creation"]["kp:sourceField"],
                        "date": row["creation"]["kp:original"],
                        "range": [date["start"], date["end"]],
                    }
                )
    if candidates:
        raise ValueError(f"{len(candidates)} candidate IDs missing from stage three")
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    print(
        json.dumps(
            {
                "source": source.name,
                "sha256": digest,
                "counts": counts,
                "distinct_label_pairs": len(pair_counts),
                "suttner_to_gluecksmann_1894": sorted(acceptance),
                "examples": examples,
            },
            ensure_ascii=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
