"""Join the four house analyses into the data of the view site/houses.

Reads data/house-fields/{what,who,where,when}.json with the ids of the answered records
(contract in analysis.house_records), and counts per house how many records answer each
combination of the four questions. Bit 0 stands for what, bit 1 for who, bit 2 for where
and bit 3 for when, so combination 12 is a record with a place and a date alone.

Writes site/houses/data.json for the page and site/houses/houses.csv, the same counts as
a table.

Usage: python -X utf8 -m analysis.house_view
"""

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from analysis.house_kinds import KINDS, SHORT, kind_of
from analysis.house_records import (
    QUESTIONS,
    RESULTS,
    ROUTES,
    STATES,
    check,
    map_parts,
    read_part,
)

TARGET = Path("site/houses")
TOP = 6
RANGES = 5
FIELDS = 4
SHARE_OF_FIELD = 0.01


def slug(name: str) -> str:
    plain = name.lower().translate(
        str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
    )
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def houses_of(path: Path) -> dict[str, str]:
    return {record["id"]: record["house"] for record in read_part(path)}


def combinations() -> dict[str, list[int]]:
    """Count per house the records of each of the sixteen combinations of answers."""
    masks = Counter()
    for bit, question in enumerate(QUESTIONS):
        for name in (RESULTS / f"{question}.ids").read_text(encoding="utf-8").split():
            masks[name] += 1 << bit
    result = defaultdict(lambda: [0] * 16)
    for part in map_parts(houses_of):
        for name, house in part.items():
            result[house][masks[name]] += 1
    return result


def main_routes() -> dict[str, str]:
    """Return per house the pipeline that delivers most of its records to Kulturpool."""
    routes = json.loads(ROUTES.read_text(encoding="utf-8"))
    return {house: max(found, key=found.get) for house, found in routes.items()}


def frequent_ranges(detail: dict) -> list[list]:
    """Return the most frequent ranges as first year, last year, records."""
    counts = Counter()
    for _form, first, last, n in detail["dates"]:
        if first != last:
            counts[first, last] += n
    return [[first, last, n] for (first, last), n in counts.most_common(RANGES)]


def compact(question: str, forms: list[str], house: dict, decided: bool) -> dict:
    """Keep what the page shows of one question in one house.

    `decided` says whether the question has meanings at all. A house without an answer
    then has zeros, so that the page can tell it from a question no rule decides.
    """
    examples = {}
    for example in house["examples"]:
        examples.setdefault(example["form"], example)
    fields = sorted(house["fields"].items(), key=lambda item: -item[1])[:FIELDS]
    row = {
        "states": [house[state] for state in STATES],
        "forms": [house["forms"].get(form, 0) for form in forms],
        "meanings": [
            house["meanings"].get(key, 0) for key in ("field", "wording", "open")
        ]
        if decided
        else None,
        "linked": house["linked"].get("any", 0),
        "vocabularies": sorted(
            ([name, n] for name, n in house["linked"].items() if name != "any" and n),
            key=lambda item: -item[1],
        )[:3],
        "fields": [[name, n] for name, n in fields if n >= SHARE_OF_FIELD * house["n"]],
        "top": house["top"][:TOP],
        "examples": [
            [examples[form][key] for key in ("field", "value", "title", "id")]
            if form in examples
            else None
            for form in forms
        ],
    }
    if question == "when":
        row["ranges"] = frequent_ranges(house["detail"])
    return row


def main() -> None:
    results = {}
    for question in QUESTIONS:
        results[question] = json.loads(
            (RESULTS / f"{question}.json").read_text(encoding="utf-8")
        )
        check(results[question])
    combos = combinations()
    routes = main_routes()
    sizes = Counter(routes.values())
    names = sorted(combos, key=lambda name: (-sum(combos[name]), name))
    houses = []
    for name in names:
        n = sum(combos[name])
        answers = {}
        for bit, (question, result) in enumerate(results.items()):
            house = result["houses"][name]
            joint = sum(
                count for mask, count in enumerate(combos[name]) if mask >> bit & 1
            )
            assert house["n"] == n and house["filled"] == joint, (
                name,
                question,
                house["filled"],
                joint,
            )
            answers[question] = compact(
                question,
                [form["key"] for form in result["forms"]],
                house,
                any(row["meanings"] for row in result["houses"].values()),
            )
        houses.append(
            {
                "id": slug(name),
                "name": SHORT.get(name, name),
                "full": name,
                "kind": kind_of(name),
                "n": n,
                "route": routes[name],
                # Houses on one route can share a system or a mapping.
                "companions": sizes[routes[name]] - 1,
                "combos": combos[name],
                "answers": answers,
            }
        )
    assert len({house["id"] for house in houses}) == len(houses)
    ranges = frequent_ranges(
        {
            "dates": [
                row
                for house in results["when"]["houses"].values()
                for row in house["detail"]["dates"]
            ]
        }
    )
    page = {
        "export": "2026-12-08",
        "kinds": [{"key": key, "en": en, "de": de} for key, en, de in KINDS],
        "forms": {
            question: [
                {key: form[key] for key in ("en", "de")} for form in result["forms"]
            ]
            for question, result in results.items()
        },
        "ranges": ranges,
        "houses": houses,
    }
    TARGET.mkdir(parents=True, exist_ok=True)
    text = json.dumps(page, ensure_ascii=False, separators=(",", ":"))
    (TARGET / "data.json").write_text(text + "\n", encoding="utf-8")
    write_table(houses, results)
    print(
        f"{len(houses)} houses, {sum(house['n'] for house in houses):,} records, {len(text) / 1e6:.1f} MB"
    )


def write_table(houses: list[dict], results: dict) -> None:
    """Write one row per house and question with all counts of the page."""
    states = [*STATES, "named by the field", "named in the wording", "open", "linked"]
    with (TARGET / "houses.csv").open("w", encoding="utf-8", newline="") as handle:
        table = csv.writer(handle)
        table.writerow(
            [
                "house",
                "kind",
                "records",
                "route",
                "question",
                *states,
                "form",
                "records in this form",
            ]
        )
        for house in houses:
            for question, answer in house["answers"].items():
                counts = [
                    *answer["states"],
                    *(answer["meanings"] or ["", "", ""]),
                    answer["linked"],
                ]
                for form, n in zip(
                    results[question]["forms"], answer["forms"], strict=True
                ):
                    table.writerow(
                        [
                            house["full"],
                            house["kind"],
                            house["n"],
                            house["route"],
                            question,
                            *counts,
                            form["en"],
                            n,
                        ]
                    )


if __name__ == "__main__":
    main()
