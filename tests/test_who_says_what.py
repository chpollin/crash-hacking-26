"""Spans copied from the S3 graph of 8 December 2026."""

from analysis.who_says_what import event_source, year_reading


def span(field, role, producer, *qualifiers):
    return {
        "kp:sourceField": field,
        "kp:timeRole": role,
        "kp:producer": producer,
        "kp:qualifiers": list(qualifiers),
    }


def test_the_event_comes_from_field_wording_or_pipeline():
    albertina = span("created", "creation", "rule:date-year", "rule:date-uncertain")
    academy = span("created", "creation", "rule:date-year", "rule:date-role-prefix")
    mak = span("coverage", "creation", "rule:date-coverage-period", "rule:date-range")
    specimen = span("date", "collecting", "rule:date-iso-day")
    assert event_source(albertina) == "field"
    assert event_source(academy) == "wording"
    assert event_source(mak) == event_source(specimen) == "pipeline"


def test_a_hedged_year_counts_as_interpreted():
    assert year_reading(span("created", "creation", "rule:date-year")) == "written"
    hedged = span("created", "creation", "rule:date-year", "rule:date-uncertain")
    assert year_reading(hedged) == "interpreted"
