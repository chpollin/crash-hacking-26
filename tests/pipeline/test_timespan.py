"""Time span rules (pipeline/timespan.py); every value is a string seen in S1, S2 or S3."""

import pytest

from pipeline.timespan import field_span, parse_value, record_spans


@pytest.mark.parametrize(
    ("value", "begin", "end", "edtf", "rule"),
    [
        ("1898", 1898, 1898, "1898", "rule:date-year"),
        ("1883 - 1930", 1883, 1930, "1883/1930", "rule:date-range"),
        ("1875/76", 1875, 1876, "1875/1876", "rule:date-range-abbreviated"),
        ("1989-04-16", 1989, 1989, "1989-04-16", "rule:date-iso-day"),
        ("02.11.1925", 1925, 1925, "1925-11-02", "rule:date-german-day"),
        ("März 1955", 1955, 1955, "1955-03", "rule:date-month-name"),
        ("um 1900", 1900, 1900, "1900~", "rule:date-approximate"),
        ("ca 1950", 1950, 1950, "1950~", "rule:date-approximate"),
        ("19. Jh.", 1801, 1900, "1801/1900", "rule:date-century"),
        ("15.-16. Jh.", 1401, 1600, "1401/1600", "rule:date-century-range"),
        ("1. Hälfte 19. Jh.", 1801, 1850, "1801/1850", "rule:date-century-part"),
        (
            "4. Viertel 19. Jh. (Herstellungszeit)",
            1876,
            1900,
            "1876/1900",
            "rule:date-century-part",
        ),
        ("Ende 18. Jh.", 1771, 1800, "1771/1800", "rule:date-century-part"),
        (
            "letztes Drittel des 15. Jahrhunderts",
            1467,
            1500,
            "1467/1500",
            "rule:date-century-part",
        ),
        ("1950er Jahre", 1950, 1959, "195X", "rule:date-decade"),
        ("[1848]", 1848, 1848, "1848", "rule:date-year"),
        ("[s.a. ca. 1848]", 1848, 1848, "1848~", "rule:date-approximate"),
        ("vor 1940 (Aufnahmedatum)", 1940, 1940, "../1940", "rule:date-before"),
        ("nach 1822", 1822, 1822, "1822/..", "rule:date-after"),
        ("draft: um 1830 - 1849", 1830, 1849, "1830~/1849~", "rule:date-approximate"),
        ("1887 (?)", 1887, 1887, "1887?", "rule:date-year"),
        ("100 v. Chr. - 200 n. Chr.", -99, 200, "-0099/0200", "rule:date-bce"),
        ("zwischen 1650 und 1664", 1650, 1664, "1650/1664", "rule:date-range"),
        ("1575-1595; 1584", 1575, 1595, "{1575/1595,1584}", "rule:date-list"),
    ],
)
def test_rules(value: str, begin: int, end: int, edtf: str, rule: str) -> None:
    result = parse_value(value)
    assert not result.placeholder
    assert (
        result.parsed.begin,
        result.parsed.end,
        result.parsed.edtf,
        result.parsed.rule,
    ) == (begin, end, edtf, rule)


@pytest.mark.parametrize(
    "value",
    [
        "[ohne Jahresangabe]",
        "o.J.",
        "[s.a.]",
        "undatiert",
        "photograph: unbekannt",
        "",
        "ohne Datum",
    ],
)
def test_placeholders(value: str) -> None:
    result = parse_value(value)
    assert result.placeholder and result.parsed is None


@pytest.mark.parametrize(
    "value",
    [
        "Hallstattzeit",
        "19158",
        "Grönlandreise Rudolf Trebitsch und Gustav Stiasny 1906",
    ],
)
def test_unknown_forms_give_nothing(value: str) -> None:
    result = parse_value(value)
    assert not result.placeholder and result.parsed is None


def test_field_order_and_fallback() -> None:
    # created is a placeholder, so issued gives the creation span.
    spans = record_spans({"created": ["[ohne Jahresangabe]"], "issued": ["1848"], "date": ["1900"]}, 2026)
    assert spans["creation"]["kp:sourceField"] == "issued"
    assert spans["creation"]["kp:original"] == "1848"
    assert spans["skippedReasons"] == ["placeholder:created"]


def test_temporal_is_subject_time_never_creation() -> None:
    spans = record_spans({"temporal": ["Geschichte 1848"]}, 2026)
    assert spans["creation"] is None
    assert spans["subject"]["kp:sourceField"] == "temporal"
    assert (spans["subject"]["kp:begin"], spans["subject"]["kp:end"]) == (1848, 1848)


def test_mak_coverage_period_and_place_values() -> None:
    span = record_spans({"coverage": ["1701-1800"]}, 2026)["creation"]
    assert span["kp:producer"] == "rule:date-coverage-period" and span["kp:qualifiers"] == ["rule:date-range"]
    # A coverage place label is skipped without counting as an unknown date.
    spans = record_spans({"coverage": ["Wien"]}, 2026)
    assert spans["creation"] is None and spans["unknown"] == {}


def test_akademie_language_duplicates_are_one_span() -> None:
    span, reason, _ = field_span("created", ["Entwurf: 1817 - 1818", "draft: 1817 - 1818"], 2026)
    assert reason is None and span["kp:edtf"] == "1817/1818"


@pytest.mark.parametrize(
    ("values", "reason"),
    [
        (["1930 - 1883"], "begin-after-end:created"),
        (["2031"], "after-export:created"),
        (["2018-13"], "begin-after-end:created"),
        (["1900", "Hallstattzeit"], "unknown-format:created"),
    ],
)
def test_rejections_are_named(values: list[str], reason: str) -> None:
    span, got, _ = field_span("created", values, 2026)
    assert span is None and got == reason


def test_span_keeps_contract_keys() -> None:
    span, _, _ = field_span("created", ["1883 - 1930"], 2026)
    assert {"kp:begin", "kp:end", "kp:origin", "kp:sourceField"} <= set(span)
    assert span["kp:origin"] == "institution"


@pytest.mark.parametrize(
    ("value", "rule", "qualifiers"),
    [
        ("16.-27.1.1928", "rule:date-day-range", ()),
        ("1858-63", "rule:date-range-abbreviated", ()),
        ("1553?", "rule:date-year", ("rule:date-uncertain",)),
        ("[1770-1801]", "rule:date-range", ("rule:date-bracketed",)),
        ("1796 (Erstausgabe 1526)", "rule:date-year", ("rule:date-with-note",)),
        ("Entwurf: 1817 - 1818", "rule:date-range", ("rule:date-role-prefix",)),
        ("vermutlich 1889", "rule:date-year", ("rule:date-phrase", "rule:date-uncertain")),
        ("1790er Jahre", "rule:date-decade", ()),
        ("ca 800 v. Chr.", "rule:date-bce", ()),
        ("1926-04", "rule:date-iso-month", ()),
        ("04.1937", "rule:date-german-month", ()),
    ],
)
def test_classes_have_rules(value: str, rule: str, qualifiers: tuple) -> None:
    result = parse_value(value)
    assert result.parsed.rule == rule and result.qualifiers == qualifiers


def test_period_names_are_counted_not_resolved() -> None:
    result = parse_value("Hallstattzeit")
    assert result.parsed is None and result.period_name


def test_collecting_role() -> None:
    span = record_spans({"date": ["1989-04-16"]}, 2026, "collecting")["creation"]
    assert span["kp:timeRole"] == "collecting"
