"""Date values copied from the export of 8 December 2026, with the house that writes them."""

import pytest

from analysis.house_when import (
    FIELDS,
    disambiguate,
    form_of,
    read_record,
    restate,
    role_repeats,
)

OENB = "oesterreichische-nationalbibliothek"


def read(field: str, *values: str, house: str = "albertina"):
    return read_record(house, ((field, values),))[0]


def state(house: str = "albertina", **dates: str) -> str:
    given = tuple((field, (dates[field],)) for field in FIELDS if field in dates)
    return read_record(house, given)[2]


@pytest.mark.parametrize(
    ("value", "form", "begin", "end"),
    [
        ("26.06.1956", "day", 1956, 1956),
        ("1926-04", "day", 1926, 1926),
        ("1978-09-22", "day", 1978, 1978),
        ("1944-Juli", "day", 1944, 1944),
        ("4th Nov. 1918", "day", 1918, 1918),
        ("1901.09.08", "day", 1901, 1901),
        ("1954-1-29", "day", 1954, 1954),
        ("19-12-1904", "day", 1904, 1904),
        ("[1960.05.xx]", "day", 1960, 1960),
        ("Skizzenbuch: 14.3.1877 - 14.7.1877", "day", 1877, 1877),
        ("12.07.1905; 20.07.1905", "day", 1905, 1905),
        ("1848", "year", 1848, 1848),
        ("1912-1912", "year", 1912, 1912),
        ("1971/1971", "year", 1971, 1971),
        ("01.01.1829 - 31.12.1829", "year", 1829, 1829),
        ("dat.1890", "year", 1890, 1890),
        ("undatiert (1852?)", "year", 1852, 1852),
        ("Anno M.DC.LXIX", "year", 1669, 1669),
        ("anno III = 1829", "year", 1829, 1829),
        ("1300-99-99", "year", 1300, 1300),
        ("470 v. Chr.", "year", -469, -469),
        ("1780-1880", "range", 1780, 1880),
        ("1970er", "range", 1970, 1979),
        ("19. Jh.", "range", 1801, 1900),
        ("20. Jahrhundert Mitte", "range", 1935, 1965),
        ("1700. Jh", "range", 1700, 1799),
        ("180#", "range", 1800, 1809),
        ("1750 [1749-1751]", "range", 1749, 1751),
        ("2020er", "range", 2020, 2026),
        ("Römische Kaiserzeit (-15-476)", "range", -14, 476),
        ("-298000--16", "range", -297999, -15),
        ("um 1900", "approximate", 1900, 1900),
        ("um 1870-1880", "approximate", 1870, 1880),
        ("c. 1961", "approximate", 1961, 1961),
        ("1900, ca.- 1930, ca.", "approximate", 1900, 1930),
        ("vor 1883", "open", 1883, 1883),
        ("nach 1945", "open", 1945, 1945),
        ("1601-uuuu", "open", 1601, 1601),
        ("[after 30 Apr. 1475]", "open", 1475, 1475),
        ("1529 minimum", "open", 1529, 1529),
        ("ab zweiter Hälfte 18. Jahrhundert", "open", 1751, 1751),
    ],
)
def test_form_and_years(value, form, begin, end):
    reading = read("created", value)
    assert (reading.form, reading.begin, reading.end) == (form, begin, end)


@pytest.mark.parametrize(
    ("value", "form", "begin", "end"),
    [
        ("11/1918", "day", 1918, 1918),
        ("08-1854", "day", 1854, 1854),
        ("10-5.1902", "day", 1902, 1902),
        ("18/19. Jh.", "range", 1701, 1900),
        ("13..", "range", 1300, 1399),
        ("1932, 105 (P 5)", "year", 1932, 1932),
    ],
)
def test_small_figures_are_no_years(value, form, begin, end):
    reading = read("created", value)
    assert (reading.form, reading.begin, reading.end) == (form, begin, end)


def test_leading_hyphen_is_an_open_start_only_where_the_house_writes_it_so():
    library = read("created", "-1978", house=OENB)
    assert (library.form, library.end, library.wording) == ("open", 1978, "-1978")
    assert read("created", "-1903/1904(1904)", house=OENB).form == "open"
    archive = read("temporal", "-1500", house="wifar-wiener-filmarchiv")
    assert (archive.form, archive.begin) == ("year", -1499)
    assert disambiguate("albertina", "Geschichte -1517") == "Geschichte bis 1517"


def test_short_second_year_only_where_the_house_writes_it_so():
    library = read("created", "1809-11", house=OENB)
    assert (library.form, library.begin, library.end) == ("range", 1809, 1811)
    assert read("created", "1806-07").form == "range"
    museum = read("date", "1905-07", house="naturhistorisches-museum-wien")
    assert (museum.form, museum.end) == ("day", 1905)


@pytest.mark.parametrize(
    ("field", "value", "meaning"),
    [
        ("created", "1848", "field"),
        ("issued", "1673-12-15", "field"),
        ("temporal", "1986", "open"),
        ("date", "1912", "open"),
        ("coverage", "1920-1940", "open"),
        ("created", "Entwurf: 1817", "wording"),
        ("created", "vor 1940 (Aufnahmedatum)", "wording"),
        ("date", "Poststempel: Augsburg, 13.01.1987", "wording"),
        ("temporal", "16.01.1981 Sendung WDR", "wording"),
        # "datiert" names no event, a note with its own year dates something else,
        # and "Nachgewiesen" lists the volumes a library holds.
        ("created", "1884 (datiert)", "field"),
        ("created", "1932 (Guss: 1943)", "field"),
        ("created", "um 1600 (Werk vermutlich später umgebaut)", "field"),
        ("issued", "Nachgewiesen: 1776 - 1780", "field"),
    ],
)
def test_who_names_the_event(field, value, meaning):
    assert read(field, value).meaning == meaning


@pytest.mark.parametrize(
    "value",
    ["o. J.", "undatiert", "Unknown Date", "[Erscheinungsdatum nicht ermittelt]", "?"],
)
def test_stated_absence_is_unknown(value):
    assert state(created=value) == "unknown"


@pytest.mark.parametrize(
    ("dates", "expected"),
    [
        ({"temporal": "Hallstattzeit"}, "aside:period"),
        ({"date": "2. Weltkrieg"}, "aside:period"),
        ({"created": "Kreide ca. 145-120 Ma"}, "aside:period"),
        ({"date": "-210000000"}, "aside:period"),
        ({"coverage": "New York City"}, "aside:other"),
        ({"temporal": "Moderne vor 1945"}, "aside:unread"),
        ({"date": "02.01.1913 falsche Angabe"}, "aside:unread"),
        ({"created": "12.03.19219"}, "aside:unread"),
        ({"created": "19053"}, "aside:unread"),
        ({"temporal": "Geschichte 18657"}, "aside:unread"),
        ({"created": "1880-19100"}, "aside:unread"),
        # Two dates for two events: neither is chosen.
        ({"created": "1887/1888, Repro 1930-1950"}, "aside:unread"),
        ({"created": "Aufnahme 1907, Abzug nach 1911"}, "aside:unread"),
        ({}, "empty"),
    ],
)
def test_what_is_no_calendar_date_is_set_aside(dates, expected):
    assert state(**dates) == expected


def test_five_figures_are_a_spreadsheet_day_in_one_archive():
    reading = read("date", "27186", house="kuenstlerhaus-archiv-wien")
    assert (reading.form, reading.begin) == ("day", 1974)


def test_field_order_and_fallback():
    dates = (("created", ("um 1900",)), ("date", ("1890 - 1910",)))
    reading, dated, _ = read_record("kaprun-museum", dates)
    assert (reading.field, reading.form, dated) == (
        "created",
        "approximate",
        ("created", "date"),
    )
    dates = (("created", ("Jungpleistozän",)), ("date", ("-125000 - -19650",)))
    reading, dated, _ = read_record("museum-burg-golling", dates)
    assert (reading.field, reading.begin, dated) == ("date", -124999, ("date",))


def test_several_values_of_one_field():
    joined = read("date", "1683", "1918", house="wien-museum")
    assert (joined.form, joined.begin, joined.end) == ("range", 1683, 1918)
    assert joined.several and not joined.partial
    partial = read("date", "um 1890", "04.04.05", house="wien-museum")
    assert (partial.form, partial.begin, partial.partial) == ("approximate", 1890, True)
    assert not read("created", "draft: 1813", "Entwurf: 1813").several


def test_restate_and_form_keep_doubt_out_of_the_hedge():
    assert restate("vmtl. 20. Jahrhundert") == "vermutlich 20. Jahrhundert"
    assert read("created", "vermutlich 1921").form == "year"
    span = {"kp:edtf": "1700", "kp:original": "1700 (ca.)"}
    assert form_of(span) == "approximate"


def test_label_of_a_maker_explains_only_the_same_years() -> None:
    reading = read("coverage", "1814-1829")
    assert reading.meaning == "open"
    assert role_repeats(reading, ["", "1814-1829"])
    assert not role_repeats(reading, ["1814"])
    assert not role_repeats(reading, [])
