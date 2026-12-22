"""List every form of the date fields and test what the dates refer to.

The forms come from the raw date strings of S3, so repeated labels in two
languages or two fields count once per field and record. Three tests then use
evidence inside the same record:

- maker: does a year range end in the death year of the named maker, or does the
  maker's label repeat the range together with a role ("Entwurf: Wien, 1814-1829")?
  A control pairs each range with the makers of another record.
- approximate: do years after "um" or "ca." end in 0 or 5 more often than plain
  years, and how far are both from a single year named in the title? A title year
  can name an event, a person or an original, so the distance is no error rate.
- start year: does `date` only repeat the first year of `temporal`?

Usage: python -X utf8 -m analysis.date_readings [--csv FILE] > result.json
"""

import argparse
import csv
import gzip
import json
import random
import re
import sys
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from analysis.case_catalogue import coverage_is_date, date_class, signature
from analysis.eda import values_of

SAMPLES = Path("data/samples/S3")
RECORDS = 770282
WORKERS = 6
FIELDS = ("created", "date", "issued", "temporal", "coverage")
RANGE = re.compile(r"\[?(\d{4})\s*[-/\u2013]\s*(\d{4})\]?$")
LIFE = re.compile(r"(?<!\d)(1[2-9]\d\d)\s*[-\u2013]\s*(1[2-9]\d\d|20[0-2]\d)(?!\d)")
MAKER_ROLE = re.compile(r"\(([^():]+):[^()]*?(\d{4})(?:\s*-\s*(\d{4}))?\)")
APPROXIMATE = re.compile(r"(?:um|ca\.?|circa) ?(\d{4})$", re.IGNORECASE)
DEPICTED = re.compile(r"abgebildet|dargestellt", re.IGNORECASE)
TITLE_YEAR = re.compile(r"(?<!\d)(1[4-9]\d\d|20[0-2]\d)(?!\d)")
LIFE_KEYS = ("prefLabel", "biographicalInformation", "dateOfBirth", "dateOfDeath")


def labels(value: object) -> list[str]:
    return [label for label, _ in values_of(value)] if value else []


def life_dates(label: str, agent: dict | None) -> tuple[int, int] | None:
    """Read the first pair of years from a maker's label or biographical note."""
    notes = {key: agent.get(key) for key in LIFE_KEYS} if agent else {}
    found = LIFE.search(f"{label} {json.dumps(notes, ensure_ascii=False)}")
    return (int(found[1]), int(found[2])) if found else None


def maker_roles(label: str) -> list[tuple[str, int, int]]:
    """Read role and years a catalogue writes into a maker's label."""
    return [
        (role.strip(), int(begin), int(end or begin))
        for role, begin, end in MAKER_ROLE.findall(label)
    ]


def read(path: Path) -> Iterator[tuple[str, dict]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                content = json.loads(line)["content"]
                provider = content["dataProvider"]
                name = provider if isinstance(provider, str) else labels(provider)[0]
                yield name, content["aggregatedCHO"]


def count_file(path: Path) -> tuple[int, Counter, dict, Counter, list]:
    records, forms, examples, tests, ranges = 0, Counter(), {}, Counter(), []
    for provider, cho in read(path):
        records += 1
        dates = {field: labels(cho.get(field)) for field in FIELDS}
        dates["coverage"] = [v for v in dates["coverage"] if coverage_is_date(v)]
        for field, values in dates.items():
            for value in set(values):
                key = (signature(value), field, provider)
                forms[key] += 1
                examples.setdefault(key, value)
        agents = [
            pair
            for field in ("creator", "contributor")
            if cho.get(field)
            for pair in values_of(cho[field])
        ]
        makers = [life for pair in agents if (life := life_dates(*pair))]
        roles = [role for label, _ in agents for role in maker_roles(label)]
        years = set(TITLE_YEAR.findall(" ".join(labels(cho.get("title"))[:1])))
        for field in ("created", "date", "issued", "coverage"):
            values = dates[field]
            if not values:
                continue
            span = RANGE.match(values[0].strip())
            if span:
                begin, end = int(span[1]), int(span[2])
                if field == "coverage" and roles:
                    same = any((b, e) == (begin, end) for _, b, e in roles)
                    tests[provider, "range repeated in maker role", same] += 1
                    named = {r for r, b, e in roles if (b, e) == (begin, end)}
                    if named:
                        # MAK marks roles that belong to the object in a photograph or copy.
                        shown = all(DEPICTED.search(role) for role in named)
                        tests[provider, "only the depicted work", shown] += 1
                    for role in named:
                        tests[provider, "role", role] += 1
                if begin != end and field != "coverage":
                    ranges.append((provider, begin, end, makers))
            for value in values:
                text = value.strip()
                hedged = APPROXIMATE.match(text)
                plain = re.fullmatch(r"(1[4-9]\d\d|20[0-2]\d)", text)
                if not (hedged or plain):
                    continue
                kind, year = ("approximate", hedged) if hedged else ("plain", plain)
                year = int(year[1])
                tests[kind, "last digit", year % 10] += 1
                if len(years) == 1:
                    gap = int(next(iter(years))) - year
                    band = (
                        "same"
                        if gap == 0
                        else "within 5"
                        if abs(gap) <= 5
                        else "title over 20 earlier"
                        if gap < -20
                        else "other"
                    )
                    tests[kind, "title year", band] += 1
        if dates["date"] and dates["temporal"]:
            span = RANGE.match(dates["temporal"][0].strip())
            if span and span[1] != span[2]:
                tests[provider, "date is start", dates["date"][0] == span[1]] += 1
    return records, forms, examples, tests, ranges


def ends_in_death_year(ranges: list, makers: list) -> int:
    pairs = zip(ranges, makers, strict=True)
    return sum(any(end == death for _, death in life) for (_, _, end, _), life in pairs)


def maker_test(ranges: list, provider: str) -> dict:
    known = [r for r in ranges if r[0] == provider and r[3]]
    makers = [r[3] for r in known]
    control = random.Random(3).sample(makers, len(makers))
    offsets = Counter(
        begin - birth
        for _, begin, end, life in known
        for birth, death in life
        if death == end
    )
    return {
        "ranges": sum(r[0] == provider for r in ranges),
        "with_life_dates": len(known),
        "end_is_death_year": ends_in_death_year(known, makers),
        "control_other_makers": ends_in_death_year(known, control),
        "start_minus_birth": dict(offsets.most_common(6)),
    }


def write_forms(path: Path, forms: Counter, examples: dict) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["form", "field", "provider", "values", "reading", "example"])
        for key, n in sorted(forms.items(), key=lambda item: (-item[1], item[0])):
            reading = date_class(examples[key])[0]
            writer.writerow([*key, n, reading, examples[key]])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, help="write the full list of forms")
    args = parser.parse_args()
    records, forms, examples, tests, ranges = 0, Counter(), {}, Counter(), []
    with ProcessPoolExecutor(WORKERS) as pool:
        for n, f, e, t, r in pool.map(count_file, sorted(SAMPLES.glob("*.jsonl.gz"))):
            records += n
            forms += f
            examples = e | examples
            tests += t
            ranges += r
    if records != RECORDS:
        sys.exit(f"{SAMPLES}: {records} records, expected {RECORDS}")
    if args.csv:
        write_forms(args.csv, forms, examples)
    by_form = Counter()
    for (form, _, _), n in forms.items():
        by_form[form] += n
    result = {
        "records": records,
        "values": forms.total(),
        "forms": len(by_form),
        "most_common": by_form.most_common(12),
        "albertina_ranges": maker_test(ranges, "Albertina"),
        "tests": {
            " / ".join(map(str, k)): n for k, n in sorted(tests.items(), key=str)
        },
    }
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
