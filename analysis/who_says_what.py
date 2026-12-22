"""Count who supplies the year, its meaning and its reading for every record placed in time.

A date on the time axis combines a year with an event the year belongs to. The
graph stores one origin per span, so this audit reads the event separately from
the source field (kp:sourceField) and the wording:

- field: the catalogue uses a property that names the event (created, issued)
- wording: the date string itself names an event ("Drucklegung: 1599")
- pipeline: the property leaves the event open (date, coverage) and the role
  table or field order of pipeline/roles.py and pipeline/timespan.py assigns it

"Catalogue" means the record as the Kulturpool export delivers it. Whether the
institution or the aggregation mapping chose a property is not visible there.
Places are counted the same way, by the rule that assigned the predicate.

Reads the frozen S3 graph, needs no authority record and writes nothing. With
--check it also looks up every counted date string in its raw source field.

Usage: python -X utf8 -m analysis.who_says_what [--check] > result.json
"""

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pipeline.normalise import SAMPLES_DIR, read_sample

GRAPH = Path("data/graph/S3")
RECORDS = 770282
WORKERS = 6
FIELD_NAMES_EVENT = {"created": "creation", "issued": "publication"}
PLAIN_YEAR = {
    "rule:date-year",
    "rule:date-range",
    "rule:date-iso-day",
    "rule:date-iso-month",
}
PLACE_ROLE = {
    "rule:label-prefix-role": "wording",
    "rule:kp-currentlocation-current": "field",
    "rule:provider-spatial-publication": "pipeline",
    "rule:kp-spatial-place": "open",
    "rule:provider-spatial-unassigned": "open",
    "rule:kp-subject-place": "open",
    "rule:kp-coverage-place": "open",
}


def event_source(span: dict) -> str:
    """Name what fixes the event of a primary span: field, wording or pipeline."""
    if "rule:date-role-prefix" in span["kp:qualifiers"]:
        return "wording"
    expected = FIELD_NAMES_EVENT.get(span["kp:sourceField"])
    return "field" if expected == span["kp:timeRole"] else "pipeline"


def year_reading(span: dict) -> str:
    """Tell a year written out in the catalogue from one a rule had to interpret."""
    rules = {span["kp:producer"], *span["kp:qualifiers"]} - {
        "rule:date-coverage-period",
        "rule:date-role-prefix",
    }
    return "written" if rules <= PLAIN_YEAR else "interpreted"


def count_shard(path: Path) -> tuple[Counter, Counter, dict[str, tuple[str, str]]]:
    dates, places, strings = Counter(), Counter(), {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            node = json.loads(line)
            if node.get("@type") != "schema:CreativeWork":
                continue
            provider = node["schema:provider"].removeprefix("kp:collection/")
            span = node["kp:timeSpan"]
            if span:
                field, role = span["kp:sourceField"], span["kp:timeRole"]
                key = (provider, field, role, event_source(span), year_reading(span))
                strings[node["schema:identifier"]] = (field, span["kp:original"])
            else:
                key = (provider, "", node["kp:dateGap"], "none", "none")
            dates[key] += 1
            for statement in node["kp:statements"]:
                rule = statement["kp:producer"]
                # An unknown rule raises, so a new role rule cannot be miscounted.
                places[provider, statement["kp:predicate"], PLACE_ROLE[rule]] += 1
    return dates, places, strings


def missing_strings(strings: dict[str, tuple[str, str]]) -> list[str]:
    """Return records whose counted date string is absent from the raw field it names."""
    pending, failed = dict(strings), []
    for raw in read_sample("S3", SAMPLES_DIR):
        found = pending.pop(raw["kp_id"], None)
        if found is None:
            continue
        field, original = found
        values = raw["content"]["aggregatedCHO"].get(field)
        text = " ".join(json.dumps(values, ensure_ascii=False).split())
        parts = [" ".join(part.split()) for part in original.split(" | ")]
        if not all(json.dumps(p, ensure_ascii=False)[1:-1] in text for p in parts):
            failed.append(raw["kp_id"])
    return failed + list(pending)


def summarise(dates: Counter, places: Counter) -> dict:
    dated = Counter({k: n for k, n in dates.items() if k[3] != "none"})
    by_provider: dict[str, Counter] = {}
    for (provider, *_, source, _), n in dated.items():
        by_provider.setdefault(provider, Counter())[source] += n

    def total(counter: Counter, *index: int) -> dict[str, int]:
        result = Counter()
        for key, n in counter.items():
            result[" / ".join(key[i] for i in index)] += n
        return dict(result.most_common())

    return {
        "records": sum(dates.values()),
        "dated": sum(dated.values()),
        "event_source": total(dated, 3),
        "event_source_by_field_and_role": total(dated, 3, 1, 2),
        "year_reading": total(dated, 4),
        "event_source_by_provider": {
            p: dict(c)
            for p, c in sorted(by_provider.items(), key=lambda x: -x[1].total())
        },
        "undated": total(
            Counter({k: n for k, n in dates.items() if k[3] == "none"}), 2
        ),
        "place_statements": sum(places.values()),
        "place_role_source": total(places, 2, 1),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with raw fields")
    args = parser.parse_args()
    shards = sorted(GRAPH.glob("records-*.jsonld"))
    if not shards:
        sys.exit(f"{GRAPH}: no record shards, build the S3 graph first")
    dates, places, strings = Counter(), Counter(), {}
    with ProcessPoolExecutor(WORKERS) as pool:
        for d, p, s in pool.map(count_shard, shards):
            dates += d
            places += p
            strings |= s
    if sum(dates.values()) != RECORDS:
        sys.exit(f"{GRAPH}: {sum(dates.values())} records, expected {RECORDS}")
    result = summarise(dates, places)
    failed = missing_strings(strings) if args.check else []
    if args.check:
        result["raw_check"] = {"compared": len(strings), "failed": len(failed)}
        result["raw_check_examples"] = failed[:10]
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
