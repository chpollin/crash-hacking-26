"""Count the patterns in the recorded dates of S3 for a report with figures.

Each record counts once, through its primary time span in the graph, unless a
figure says otherwise. The form of a date follows its wording:

- approximate and open ("um 1900", "vor 1883") before any other form
- day or month, single year, range, and none for a record without a usable date

A range on a copy ("1590-1867") stays a range here, although the pipeline places
it at its end year. Field use, maker dates and title years come from the raw
records. The counts describe what is recorded and do not judge it.

Usage: python -X utf8 -m analysis.date_patterns > date-patterns.json
"""

import json
import random
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from analysis.case_catalogue import coverage_is_date
from analysis.date_readings import (
    APPROXIMATE,
    FIELDS,
    RANGE,
    RECORDS,
    SAMPLES,
    TITLE_YEAR,
    WORKERS,
    labels,
    life_dates,
    read,
)
from analysis.eda import values_of

GRAPH = Path("data/graph/S3")
FORMS = ("day", "year", "range", "approximate", "open", "none")
DAY_RULES = {
    "rule:date-iso-day",
    "rule:date-iso-month",
    "rule:date-german-day",
    "rule:date-german-month",
    "rule:date-month-name",
    "rule:date-day-range",
}
OPEN_RULES = {"rule:date-before", "rule:date-after"}
ISO_MONTH = re.compile(r"(\d{4})-(\d\d)(?:-\d\d)?$")
GERMAN_MONTH = re.compile(r"(?:\d{1,2}\.\s?)?(\d{1,2})\.\s?(\d{4})$")
TYPE_HOUSES = {"albertina", "wien-museum"}
DECADES = range(1450, 2030, 10)


def date_form(span: dict | None) -> str:
    """Name the form of a primary span by the rules that read its wording."""
    if not span:
        return "none"
    rules = {span["kp:producer"], *span["kp:qualifiers"]}
    if "rule:date-approximate" in rules:
        return "approximate"
    if rules & OPEN_RULES:
        return "open"
    if rules & DAY_RULES:
        return "day"
    copied_range = "rule:date-copy-end" in rules
    return "range" if copied_range or span["kp:begin"] != span["kp:end"] else "year"


def month_of(text: str) -> int | None:
    iso, german = ISO_MONTH.match(text), GERMAN_MONTH.match(text)
    month = int(iso[2]) if iso else int(german[1]) if german else 0
    return month if 1 <= month <= 12 else None


def spread(begin: int, end: int) -> dict[int, float]:
    """Divide one record evenly over the years of its range, summed per decade."""
    weight = 1 / (end - begin + 1)
    result = Counter()
    for year in range(begin, end + 1):
        result[year // 10 * 10] += weight
    return result


def count_graph(path: Path) -> dict[str, Counter]:
    c = {
        name: Counter()
        for name in (
            "house_form",
            "century_form",
            "begin",
            "end",
            "even",
            "house_decade",
            "year",
            "year_house",
            "approximate_year",
            "length",
            "range",
            "value",
            "month",
            "type_form",
        )
    }
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            node = json.loads(line)
            if node.get("@type") != "schema:CreativeWork":
                continue
            house = node["schema:provider"].removeprefix("kp:collection/")
            span = node["kp:timeSpan"]
            form = date_form(span)
            c["house_form"][house, form] += 1
            if house in TYPE_HOUSES:
                kind = (node["kp:dcType"] or ["-"])[0]
                c["type_form"][house, kind, form] += 1
            if not span:
                continue
            begin, end, text = span["kp:begin"], span["kp:end"], span["kp:original"]
            written = RANGE.match(text)
            if form == "range" and written:
                begin, end = int(written[1]), int(written[2])
            c["century_form"][(begin - 1) // 100 + 1, form] += 1
            c["begin"][begin // 10 * 10] += 1
            c["end"][end // 10 * 10] += 1
            c["even"].update(spread(begin, end))
            for decade in range(begin // 10 * 10, end + 1, 10):
                c["house_decade"][house, decade] += 1
            hedged = APPROXIMATE.match(text.strip("[] "))
            if form == "year":
                c["year"][begin] += 1
                c["year_house"][begin, house] += 1
            elif form == "approximate" and hedged:
                c["approximate_year"][int(hedged[1])] += 1
            elif form == "range":
                c["length"][end - begin] += 1
                c["range"][begin, end] += 1
            elif form == "day" and (month := month_of(text)):
                c["month"][house, month] += 1
            if form != "year":
                c["value"][house, text] += 1
    return c


def count_raw(path: Path) -> tuple[Counter, Counter, Counter, list]:
    use, agree, title, ranges = Counter(), Counter(), Counter(), []
    for provider, cho in read(path):
        dates = {field: labels(cho.get(field)) for field in FIELDS}
        dates["coverage"] = [v for v in dates["coverage"] if coverage_is_date(v)]
        filled = [field for field in FIELDS if any(v.strip() for v in dates[field])]
        use[provider, "records"] += 1
        for field in filled:
            use[provider, field] += 1
        for i, first in enumerate(filled):
            for second in filled[i + 1 :]:
                same = set(dates[first]) == set(dates[second])
                agree[provider, first, second, "same" if same else "different"] += 1
        years = set(TITLE_YEAR.findall(" ".join(labels(cho.get("title"))[:1])))
        for text in dates["created"] + dates["date"] + dates["issued"]:
            hedged = APPROXIMATE.match(text.strip())
            plain = re.fullmatch(r"(1[4-9]\d\d|20[0-2]\d)", text.strip())
            if len(years) == 1 and (hedged or plain):
                gap = int((hedged or plain)[1]) - int(next(iter(years)))
                title["approximate" if hedged else "year", gap] += 1
        if provider == "Albertina" and dates["created"]:
            written = RANGE.match(dates["created"][0].strip())
            if written and written[1] != written[2]:
                agents = [
                    pair
                    for field in ("creator", "contributor")
                    if cho.get(field)
                    for pair in values_of(cho[field])
                ]
                lives = [life for pair in agents if (life := life_dates(*pair))]
                if lives:
                    ranges.append((int(written[1]), int(written[2]), lives))
    return use, agree, title, ranges


def nearest(year: int, candidates: list[int]) -> int:
    return min((year - c for c in candidates), key=abs)


def life_gaps(ranges: list) -> dict[str, Counter]:
    """Compare range ends with the nearest life dates, own and shuffled makers."""
    lives = [r[2] for r in ranges]
    shuffled = random.Random(3).sample(lives, len(lives))
    result = {}
    for name, makers in (("own", lives), ("shuffled", shuffled)):
        pairs = list(zip(ranges, makers, strict=True))
        result[f"end_death_{name}"] = Counter(
            nearest(end, [d for _, d in life]) for (_, end, _), life in pairs
        )
        result[f"begin_birth_{name}"] = Counter(
            nearest(begin, [b + 20 for b, _ in life]) + 20
            for (begin, _, _), life in pairs
        )
    return result


def table(counter: Counter) -> list[list]:
    rows = [[*(k if isinstance(k, tuple) else (k,)), n] for k, n in counter.items()]
    return sorted(rows, key=lambda row: (-row[-1], str(row)))


def main() -> int:
    graph: dict[str, Counter] = {}
    use, agree, title, ranges = Counter(), Counter(), Counter(), []
    with ProcessPoolExecutor(WORKERS) as pool:
        shards = sorted(GRAPH.glob("records-*.jsonld"))
        files = sorted(SAMPLES.glob("*.jsonl.gz"))
        graph_parts, raw_parts = (
            pool.map(count_graph, shards),
            pool.map(count_raw, files),
        )
        for part in graph_parts:
            for name, counter in part.items():
                graph.setdefault(name, Counter()).update(counter)
        for u, a, t, r in raw_parts:
            use += u
            agree += a
            title += t
            ranges += r
    dated = sum(n for (_, form), n in graph["house_form"].items() if form != "none")
    for name, expected in (
        ("house_form", RECORDS),
        ("century_form", dated),
        ("begin", dated),
        ("end", dated),
        ("even", dated),
    ):
        if abs(sum(graph[name].values()) - expected) > 0.5:
            sys.exit(
                f"{name}: {sum(graph[name].values())} records, expected {expected}"
            )
    if sum(n for (_, field), n in use.items() if field == "records") != RECORDS:
        sys.exit(f"{SAMPLES}: record count differs from the graph")
    graph["even"] = Counter({k: round(v, 1) for k, v in graph["even"].items()})
    result = {"records": RECORDS, "dated": dated, "ranges_with_life": len(ranges)}
    limits = {"range": 900, "value": 40, "year_house": 400, "type_form": 400}
    for name, counter in graph.items():
        result[name] = table(counter)[: limits.get(name)]
    result |= {"use": table(use), "agree": table(agree), "title": table(title)}
    result |= {name: table(counter) for name, counter in life_gaps(ranges).items()}
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
