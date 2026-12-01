"""Time span rules (pipeline/timespan.py); every value is a string seen in S1, S2 or S3."""

import pytest

from pipeline.timespan import field_span, parse_value, record_spans
from schema.producers import validate_time_span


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
        "Grönlandreise Rudolf Trebitsch und Gustav Stiasny 1906",
    ],
)
def test_unknown_forms_give_nothing(value: str) -> None:
    result = parse_value(value)
    assert not result.placeholder and result.parsed is None


def test_primary_span_by_role_and_every_span_kept() -> None:
    # created is a placeholder; date gives the creation span, which beats issued's publication span.
    spans = record_spans({"created": ["[ohne Jahresangabe]"], "issued": ["1848"], "date": ["1900"]}, 2026)
    assert spans["creation"]["kp:sourceField"] == "date" and spans["creation"]["kp:timeRole"] == "creation"
    assert [(s["kp:sourceField"], s["kp:timeRole"]) for s in spans["spans"]] == [
        ("date", "creation"),
        ("issued", "publication"),
    ]
    assert spans["skippedReasons"] == ["placeholder:created"]
    # Without a creation field, the publication span is primary; depicted time never is.
    only = record_spans({"issued": ["1848"], "temporal": ["Geschichte 1848"]}, 2026)
    assert only["creation"]["kp:timeRole"] == "publication"
    assert [s["kp:timeRole"] for s in only["spans"]] == ["publication", "depicted"]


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
        (["1912, 2"], "unknown-format:created"),
    ],
)
def test_rejections_are_named(values: list[str], reason: str) -> None:
    span, got, _ = field_span("created", values, 2026)
    assert span is None and got == reason


def test_span_keeps_contract_keys() -> None:
    span, _, _ = field_span("created", ["1883 - 1930"], 2026)
    assert {"kp:begin", "kp:end", "kp:origin", "kp:sourceField"} <= set(span)
    assert span["kp:origin"] == "rule"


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


@pytest.mark.parametrize(
    ("value", "begin", "end"),
    [
        # Albertina: a date wholly in parentheses is a date, not a placeholder.
        ("(1915)", 1915, 1915),
        ("(1. Hälfte 16. Jahrhundert)", 1501, 1550),
    ],
)
def test_parenthesised_dates_parse(value: str, begin: int, end: int) -> None:
    result = parse_value(value)
    assert not result.placeholder and (result.parsed.begin, result.parsed.end) == (begin, end)
    assert "rule:date-bracketed" in result.qualifiers
    assert parse_value("(Herstellungszeit, unbekannt)").placeholder  # Volkskundemuseum


@pytest.mark.parametrize(
    ("value", "begin", "end"),
    [
        ("1400 v. Chr.", -1399, -1399),  # WIFAR created
        ("-1400", -1399, -1399),  # the same year written bare
        ("-100/200", -99, 200),  # WIFAR date beside temporal "100 v. Chr. - 200 n. Chr."
        ("100 v. Chr. - 200 n. Chr.", -99, 200),
        ("2300-800 v. Chr.", -2299, -799),  # the era covers both ends
        ("-0400-1870", -399, 1870),  # MAK coverage
    ],
)
def test_bce_has_one_astronomical_convention(value: str, begin: int, end: int) -> None:
    parsed = parse_value(value).parsed
    assert (parsed.begin, parsed.end) == (begin, end) and parsed.rule == "rule:date-bce"


def test_open_side_is_always_a_qualifier() -> None:
    before, _, _ = field_span("created", ["vor 1883"], 2026)
    assert before["kp:edtf"] == "../1883" and before["kp:begin"] == before["kp:end"] == 1883
    assert "rule:date-before" in before["kp:qualifiers"]
    after, _, _ = field_span("created", ["nach 1822", "1830"], 2026)
    assert "rule:date-after" in after["kp:qualifiers"] and "1822/.." in after["kp:edtf"]


def test_copy_range_gives_the_copy_year_and_wide_ranges_are_flagged() -> None:
    title = "Kopie einer Schale aus Achat mit Deckel und emaillierter Goldfassung (um 1600)"  # MAK
    span = record_spans({"coverage": ["1590-1867"]}, 2026, title=title)["creation"]
    assert (span["kp:begin"], span["kp:end"], span["kp:producer"]) == (1867, 1867, "rule:date-copy-end")
    assert span["kp:original"] == "1590-1867" and "rule:date-coverage-period" in span["kp:qualifiers"]
    wide = record_spans({"coverage": ["1701-1900"]}, 2026, title="Blumenstrauß / Blumenstudie")["creation"]
    assert (wide["kp:begin"], wide["kp:end"]) == (1701, 1900) and "rule:date-wide-range" in wide["kp:qualifiers"]
    narrow = record_spans({"coverage": ["1701-1800"]}, 2026, title=title)["creation"]
    assert narrow["kp:producer"] == "rule:date-coverage-period"


def test_created_equal_to_temporal_is_depicted_time_for_listed_providers() -> None:
    # WIFAR: created and temporal both "100 v. Chr. - 200 n. Chr." (a still's depicted time).
    dates = {"created": ["100 v. Chr. - 200 n. Chr."], "temporal": ["100 v. Chr. - 200 n. Chr."]}
    spans = record_spans(dates, 2026, duplicate_is_depicted=True)
    assert spans["creation"] is None
    assert spans["creationReasons"] == ["created-equals-temporal:created"]
    assert spans["subject"]["kp:timeRole"] == "depicted"
    assert "rule:date-created-equals-temporal" in spans["subject"]["kp:qualifiers"]
    validate_time_span(spans["subject"], "kp:record/x")
    # Salzburg Museum repeats every date in temporal; there the date stays the creation date.
    kept = record_spans({"date": ["1920"], "temporal": ["1920"]}, 2026)
    assert kept["creation"]["kp:begin"] == 1920 and kept["creation"]["kp:timeRole"] == "creation"


def test_issued_is_publication_time() -> None:
    span = record_spans({"issued": ["1848"]}, 2026)["creation"]
    assert span["kp:timeRole"] == "publication"


@pytest.mark.parametrize(
    ("value", "begin", "end", "rule"),
    [
        # DATA-04 parser findings (knowledge/data.md, Records without a date), values from S1-S3.
        ("22003", 1960, 1960, "rule:date-serial-day"),  # Künstlerhaus-Archiv: 28 March 1960
        ("19158", 1952, 1952, "rule:date-serial-day"),
        ("16. Jahrundert", 1501, 1600, "rule:date-century"),
        ("20. Jahrhundet", 1901, 2000, "rule:date-century"),
        ("18 Jh.", 1701, 1800, "rule:date-century"),
        ("20. Jahrhundert.", 1901, 2000, "rule:date-century"),
        ("2.H.20.Jhd.", 1951, 2000, "rule:date-century-part"),
        ("MDCCLXV", 1765, 1765, "rule:date-roman"),
        ("[19]12", 1912, 1912, "rule:date-year"),
        ("~ 1900", 1900, 1900, "rule:date-approximate"),
        ("1960iger Jahre", 1960, 1969, "rule:date-decade"),
        ("10. oder 11. Jahrhundert", 901, 1100, "rule:date-century-range"),
        ("/1791", 1791, 1791, "rule:date-before"),
    ],
)
def test_own_parse_covers_the_data04_forms(value: str, begin: int, end: int, rule: str) -> None:
    parsed = parse_value(value).parsed
    assert (parsed.begin, parsed.end, parsed.rule) == (begin, end, rule)


def test_spans_are_the_rules_reading() -> None:
    span, _, _ = field_span("date", ["22003"], 2026, serial_day=True)
    assert span["kp:origin"] == "rule" and span["kp:edtf"] == "1960-03-28"
    validate_time_span(span, "kp:record/x")


def test_serial_day_only_for_kuenstlerhaus() -> None:
    # S3 Wienbibliothek "19053" (kp_id 846f8326-b6e7-4a8e-a650-46c4ffc47cab) is no serial day;
    # read as one it would give 1952-02-29.
    spans = record_spans({"date": ["19053"]}, 2026)
    assert spans["creation"] is None and spans["dateGap"] == "unreadable"
    assert record_spans({"date": ["19053"]}, 2026, serial_day=True)["creation"]["kp:edtf"] == "1952-02-29"


def test_bce_century_is_before_christ() -> None:
    # Constructed: no BCE century stands in S0-S2; the era group was read from the wrong index.
    parsed = parse_value("3. Jh. v. Chr.").parsed
    assert (parsed.begin, parsed.end) == (-299, -200)
    # A part of a BCE century counts forward from its first year: 300-251 BCE.
    parsed = parse_value("1. Hälfte 3. Jh. v. Chr.").parsed
    assert (parsed.begin, parsed.end, parsed.rule) == (-299, -250, "rule:date-bce")


def test_original_note_gives_a_depicted_span() -> None:
    # Volkskundemuseum S2: "18. Jh. (Vorlage)" on a photograph dates the original it copies.
    spans = record_spans({"created": ["18. Jh. (Vorlage)"]}, 2026)
    assert spans["creation"] is None and spans["dateGap"] == "depicted-only"
    assert spans["spans"][0]["kp:timeRole"] == "depicted"
    assert "rule:date-original-note" in spans["spans"][0]["kp:qualifiers"]
    spans = record_spans({"created": ["1905", "18. Jh. (Vorlage)"]}, 2026)
    assert spans["creation"]["kp:begin"] == 1905 and len(spans["spans"]) == 2


def test_wifar_creation_values_contained_in_temporal_are_depicted() -> None:
    # S2 WIFAR: date "-3050" beside temporal "-3050" and "-2860" ("Serech"): a depicted date.
    dates = {"date": ["-3050"], "temporal": ["-3050", "-2860"]}
    spans = record_spans(dates, 2026, duplicate_is_depicted=True)
    assert spans["creation"] is None and spans["creationReasons"] == ["created-equals-temporal:date"]
    assert record_spans(dates, 2026)["creation"]["kp:begin"] == -3049


@pytest.mark.parametrize(
    ("creator", "begin", "end"),
    [
        ({"label": "Anton Drexler", "values": ["Wien 1858 - 1940 Wien"]}, 1858, 1940),  # Albertina
        ({"label": "x", "values": ["1843", "1918"]}, 1843, 1918),  # Wien Museum begin/end
        ({"label": "x", "values": ["1726-1801"]}, 1726, 1801),  # Nationalbibliothek date
    ],
)
def test_creator_lifespan_is_listed_never_primary(creator: dict, begin: int, end: int) -> None:
    spans = record_spans({}, 2026, creators=[creator])
    assert spans["creation"] is None and spans["dateGap"] == "no-date-given"
    life = spans["spans"][0]
    assert (life["kp:begin"], life["kp:end"], life["kp:timeRole"], life["kp:origin"]) == (begin, end, "lifetime", "rule")
    validate_time_span(life, "kp:record/x")
    # Keltenmuseum states 1328-1803 for a corporate body: no lifetime.
    assert record_spans({}, 2026, creators=[{"label": "x", "values": ["1328", "1803"]}])["spans"] == []


@pytest.mark.parametrize(
    ("dates", "gap"),
    [
        ({"date": ["undatiert"]}, "undated-by-institution"),
        ({"created": ["[ohne Jahresangabe]"]}, "undated-by-institution"),
        ({"date": ["1849 minimum"]}, "unreadable"),
        ({"temporal": ["Geschichte 1848"]}, "depicted-only"),
        ({}, "no-date-given"),
        ({"created": ["1905"]}, None),
    ],
)
def test_date_gap_tells_undated_from_no_date(dates: dict, gap: str | None) -> None:
    assert record_spans(dates, 2026)["dateGap"] == gap
