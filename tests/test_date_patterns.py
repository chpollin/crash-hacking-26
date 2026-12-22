"""Wordings copied from the S3 graph of 8 December 2026."""

import pytest

from analysis.date_patterns import date_form, month_of, spread


def span(begin, end, producer, *qualifiers):
    return {
        "kp:begin": begin,
        "kp:end": end,
        "kp:producer": producer,
        "kp:qualifiers": list(qualifiers),
    }


def test_form_follows_the_wording():
    assert date_form(None) == "none"
    assert date_form(span(1848, 1848, "rule:date-year")) == "year"
    assert date_form(span(1701, 1800, "rule:date-range")) == "range"
    # "um 1870-1880" is hedged first, "1590-1867" on a copy stays a range.
    hedged = span(1870, 1880, "rule:date-range", "rule:date-approximate")
    assert date_form(hedged) == "approximate"
    assert (
        date_form(span(1867, 1867, "rule:date-copy-end", "rule:date-range")) == "range"
    )


def test_month_is_read_from_iso_and_german_dates():
    assert month_of("1996-07-09") == month_of("09.07.1996") == month_of("1996-07") == 7
    assert month_of("1848") is None


def test_an_even_spread_keeps_one_record():
    assert sum(spread(1748, 1815).values()) == pytest.approx(1)
    assert spread(1848, 1848) == {1840: 1}
