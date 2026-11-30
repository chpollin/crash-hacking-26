"""Time span rules (pipeline/timespan.py); values follow the Kulturpool fields."""

import pytest

from pipeline.timespan import time_span, year_of_seconds


def test_negative_seconds_before_1970() -> None:
    # dateMin/dateMax of Graz Museum FOT-00083, "1883 - 1930".
    assert year_of_seconds(-2745446400) == 1883
    assert year_of_seconds(-1230854400) == 1930
    span, producer, reason = time_span({"dateMin": -2745446400, "dateMax": -1230854400}, 2026)
    assert span == {"kp:begin": 1883, "kp:end": 1930, "kp:origin": "institution", "kp:sourceField": "dateMin/dateMax"}
    assert producer == "rule:dateMinMax-years" and reason is None


@pytest.mark.parametrize(
    ("doc", "expected", "field"),
    [
        ({"created": ["1883 - 1930"]}, (1883, 1930), "created"),
        ({"date": ["2018-02-27"]}, (2018, 2018), "date"),
        ({"date": ["2018-02"]}, (2018, 2018), "date"),
        ({"date": ["2018", "2019"]}, (2018, 2019), "date"),
        ({"temporal": ["1900"]}, (1900, 1900), "temporal"),
    ],
)
def test_fallback_patterns(doc: dict, expected: tuple, field: str) -> None:
    span, _, reason = time_span(doc, 2026)
    assert reason is None
    assert (span["kp:begin"], span["kp:end"]) == expected and span["kp:sourceField"] == field


@pytest.mark.parametrize(
    ("doc", "reason"),
    [
        ({}, "absent"),
        ({"created": ["um 1900"]}, "unknown-format:created"),
        ({"created": ["1930 - 1883"]}, "begin-after-end"),
        ({"date": ["2031"]}, "after-retrieval"),
        ({"date": ["2018-13"]}, "unknown-format:date"),
    ],
)
def test_rejections_are_named(doc: dict, reason: str) -> None:
    span, producer, got = time_span(doc, 2026)
    assert span is None and producer is None and got == reason


def test_title_years_are_never_read() -> None:
    span, _, reason = time_span({"title": ["Carabus auratus Linnaeus, 1758"], "description": ["1758"]}, 2026)
    assert span is None and reason == "absent"


def test_years_before_common_era() -> None:
    # 0001-01-01T00:00Z is -62135596800; one second earlier is 1 BCE (year 0).
    assert year_of_seconds(-62135596800) == 1
    assert year_of_seconds(-62135596801) == 0
