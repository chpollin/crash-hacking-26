"""Check the published house data for its sums and against the figures the documents quote."""

import json
import re
from pathlib import Path

import pytest

from analysis.house_kinds import KINDS, kind_of
from analysis.house_records import QUESTIONS
from analysis.house_view import compact, frequent_ranges

ROOT = Path(__file__).parents[1]
PAGE = json.loads((ROOT / "site/houses/data.json").read_text(encoding="utf-8"))
FINDINGS = (ROOT / "knowledge/field-use-analysis.md").read_text(encoding="utf-8")
HOUSES = PAGE["houses"]
TOTAL = sum(house["n"] for house in HOUSES)


def joint(house: dict, *questions: str) -> int:
    wanted = sum(1 << QUESTIONS.index(question) for question in questions)
    return sum(n for mask, n in enumerate(house["combos"]) if mask & wanted == wanted)


def test_every_record_counts_once() -> None:
    assert len(HOUSES) == 178
    assert TOTAL == 2_662_452
    for house in HOUSES:
        assert sum(house["combos"]) == house["n"], house["full"]
        for question in QUESTIONS:
            answer = house["answers"][question]
            assert sum(answer["states"]) == house["n"], house["full"]
            assert sum(answer["forms"]) == joint(house, question), house["full"]
            if answer["meanings"]:
                assert sum(answer["meanings"]) == answer["states"][0], house["full"]
            assert answer["linked"] <= answer["states"][0], house["full"]


@pytest.mark.parametrize(
    ("label", "questions"),
    [
        ("What", ("what",)),
        ("Who", ("who",)),
        ("Where", ("where",)),
        ("When", ("when",)),
        ("Where and When together", ("where", "when")),
        ("all four together", QUESTIONS),
    ],
)
def test_document_quotes_the_data(label: str, questions: tuple[str, ...]) -> None:
    counts = [joint(house, *questions) for house in HOUSES]
    none = counts.count(0)
    most = sum(
        count * 2 >= house["n"] for count, house in zip(counts, HOUSES, strict=True)
    )
    row = f"| {label} | {sum(counts) / TOTAL:.1%} | {none} | {most} |"
    assert row in FINDINGS


def test_document_quotes_the_open_meanings() -> None:
    for question in ("where", "when"):
        rows = [house["answers"][question] for house in HOUSES]
        assert f"{sum(row['meanings'][2] for row in rows):,}" in FINDINGS
        assert f"{sum(row['states'][0] for row in rows):,}" in FINDINGS


def test_typical_object_has_the_usual_answers_of_its_house() -> None:
    for house in HOUSES:
        typical = house["typical"]
        mask = sum(
            1 << bit for bit, value in enumerate(typical["values"]) if value is not None
        )
        assert house["combos"][mask] == max(house["combos"]), house["full"]
        assert typical["records"] == house["combos"][mask], house["full"]
        assert typical["title"] and all(value != "" for value in typical["values"])


def test_typical_image_may_be_shown() -> None:
    images = [house["typical"]["image"] for house in HOUSES]
    for image in filter(None, images):
        assert image["url"].startswith("https://")
        assert re.search(r"/(zero|mark|licenses/by[a-z-]*)/", image["rights"])
        assert "/licenses/" not in image["rights"] or image["credit"]


def test_every_house_has_a_kind() -> None:
    kinds = {key for key, _en, _de in KINDS}
    assert {house["kind"] for house in HOUSES} == kinds
    assert kind_of("Wien Museum") == "museum"
    assert kind_of("Wienbibliothek im Rathaus") == "library"


def test_ranges_join_all_forms_of_the_same_years() -> None:
    dates = [
        ["range", 1801, 1900, 5],
        ["approximate", 1801, 1900, 2],
        ["year", 1900, 1900, 9],
    ]
    assert frequent_ranges({"dates": dates}) == [[1801, 1900, 7]]


def test_example_stands_at_its_form() -> None:
    example = {
        "form": "b",
        "field": "spatial",
        "value": "Wien",
        "title": "T",
        "id": "1",
    }
    house = {
        "n": 200, "filled": 3, "unknown": 0, "aside": 0, "empty": 197,
        "forms": {"b": 3}, "meanings": {}, "fields": {"spatial": 3, "coverage": 1},
        "linked": {"any": 1, "GND": 1}, "top": [["Wien", 3]], "examples": [example], "detail": {},
    }  # fmt: skip
    row = compact("where", ["a", "b"], house, decided=False)
    assert row["examples"] == [None, ["spatial", "Wien", "T", "1"]]
    assert row["forms"] == [0, 3]
    assert row["fields"] == [["spatial", 3]]
    assert row["meanings"] is None


def test_house_without_answer_is_not_undecided() -> None:
    house = next(house for house in HOUSES if not joint(house, "where"))
    assert house["answers"]["where"]["meanings"] == [0, 0, 0]
    assert all(house["answers"]["what"]["meanings"] is None for house in HOUSES)


def test_houses_on_one_route_name_each_other() -> None:
    for house in HOUSES:
        same = sum(other["route"] == house["route"] for other in HOUSES)
        assert house["companions"] == same - 1, house["full"]
    generic = [
        house["route"]
        for house in HOUSES
        if house["answers"]["what"]["top"][:1]
        and house["answers"]["what"]["top"][0][0] == "Museumsobjekt"
    ]
    assert (len(generic), len(set(generic))) == (52, 2)
