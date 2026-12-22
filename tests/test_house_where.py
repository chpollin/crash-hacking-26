"""Place values copied from the export of 8 December 2026; only the records around them are assembled."""

import unicodedata

import pytest

from analysis.house_where import (
    COORDINATES,
    ROLE_WORDING,
    _alpine_views,
    _collect,
    _house_town,
    _in_house_town,
    _is_province,
    _kept,
    _merge,
    _natural_history,
    _reader,
    _summary,
    _values,
    bare_name,
    is_unknown,
    place_form,
)

COUNTRIES = {
    "Brazil",
    "Costa Rica",
    "Iran",
    "South Africa",
    "Austria",
    "Germany",
    "Spain",
    "Chile",
}
PROVINCES = {
    "Goiás",
    "Minas Gerais",
    "Yazd",
    "Niederösterreich",
    "Wien",
    "Andalucía",
    "Bahia",
}


@pytest.mark.parametrize(
    ("value", "form"),
    [
        ("Wien, Künstlerhaus", "spot"),
        ("Dorotheum, Wien", "spot"),
        ("[Wien 8., Laudongasse 15-19?]", "spot"),
        ("2361 Laxenburg, Johannesplatz 2/4/1", "spot"),
        ("1220 Wien, Donaupark", "spot"),
        ("Österreich, Wien, Döbling, 1190, Peter-Jordan-Straße 82", "spot"),
        ("Grab 82A; Leobersdorf", "spot"),
        ("Auf dem Mühlratz FN", "spot"),
        ("Wien 1., Wiener Urania", "spot"),
        ("Zwischen Ostermiething und St. Radegund", "spot"),
        ("Wien", "town"),
        ("Wien 1.", "town"),
        ("3. Bezirk: Landstraße, Wien", "town"),
        ("Wien 20., Brigittenau", "town"),
        ("1160 und 1170 Wien, Österreich", "town"),
        ("1220 Wien, Österreich", "town"),
        ("Österreich, Wien, Leopoldstadt, 1020", "town"),
        ("Praha 1", "town"),
        ("Gemeinde Reith, Tirol, Österreich", "town"),
        ("Neusiedl am See", "town"),
        ("Au am Leithagebirge", "town"),
        ("Rio de Janeiro", "town"),
        ("Eppan an der Weinstraße", "town"),
        ("Potsdam", "town"),
        ("Radom", "town"),
        ("Tamsweg", "town"),
        ("Schweiz, Romanshorn", "town"),
        ("Groß-Gerungs (Niederösterreich, Österreich)", "town"),
        ("Semmering (Niederösterreich, Österreich)", "region"),
        ("Semmering", "region"),
        ("Diözese Prag", "region"),
        ("Voitsberg (Bezirk)", "region"),
        ("Pinzgau, Salzburg", "region"),
        ("Rhein-Gebiet", "region"),
        ("Hallstätter See", "region"),
        ("Österreich, Kärnten", "region"),
        ("Kalaallit Nunaat (Grönland)", "area"),
        ("Republic of India--Indien", "area"),
        ("Deutschland (Bundesrepublik)", "area"),
        ("World Ocean", "area"),
        ("Europa", "area"),
        ("Online", "other"),
        ("TVKM 28165-11", "other"),
        ("Spitzbergen", "region"),
        ("Entstehungsort unbestimmt (Bayern?)", "region"),
        ("Katholische Kirche", "other"),
        ("TVKM (SFZ): 28167/17, laut Angabe des SFZ Eingang am „24.8.1984“", "other"),
    ],
)
def test_place_form(value: str, form: str) -> None:
    assert place_form(value) == form


def test_role_prefix_is_no_part_of_the_place() -> None:
    assert place_form("Dargestellter Ort: Brasilien") == "area"
    assert place_form("Herstellungsort: Raxalpe") == "region"


@pytest.mark.parametrize(
    ("value", "form"),
    [
        ("Brazil", "area"),
        ("Brazil, Brasilia.", "area"),
        ("Costa Rica, Costa rica", "area"),
        ("South Africa, sine loco", "area"),
        ("Brazil, Goiás, Goyaz.", "region"),
        ("Brazil, Minas Gerais, Minas Geraes.", "region"),
        ("South Africa, Cap b. Sp.", "region"),
        ("Ernstbrunn region | Lower Austria | AUSTRIA", "region"),
        ("Brazil, Bahia, Bras. Jacobina.", "town"),
        ("Costa Rica, Costa rica: San Ramon", "town"),
        ("Ernstbrunn | Lower Austria | AUSTRIA", "town"),
        ("Wien, Österreich", "town"),
        ("Iran, Islamic Republic of, Yazd, Iran, Yazd, Shirkuh Mt.", "region"),
        ("Oman, Z̧ufār, Oman, Dhofar, Wadi Dawkah, 17,338909 N, 54,075930 E", "spot"),
        ("Austria, Niederösterreich, Mödling. Nähe Eichkogel.", "spot"),
        (
            "Gräberfeld / Salzberg / Hallstatt /  Gmunden / Oberösterreich / Österreich",
            "spot",
        ),
        ("cult. [= cultivated]", "other"),
        ("sine loco., Cult.", "other"),
        ("sine loco [Photo]", "other"),
        ("sine loco [probably Brazil]", "area"),
    ],
)
def test_natural_history(value: str, form: str) -> None:
    assert _natural_history(value, COUNTRIES, PROVINCES) == form


def test_second_step_that_repeats_the_country_is_no_province() -> None:
    assert not _is_province("Brasilia", COUNTRIES)
    assert not _is_province("Prope Tarapoto", COUNTRIES)
    assert _is_province("Western Australia", COUNTRIES)
    assert _is_province("Minas Gerais", COUNTRIES)


def test_chain_without_separator() -> None:
    assert _alpine_views("Vorarlberg Rheintal Bregenz") == "town"
    assert _alpine_views("Vorarlberg Montafon Silbertal") == "town"
    assert _alpine_views("Kärnten Drautal Spittal") == "town"
    assert _alpine_views("Vorarlberg Kleinwalsertal") == "region"


def test_unknown_name_is_a_venue_at_esel_and_open_in_charters() -> None:
    venue = _reader("eSel.at", {"Krems"}, set(), set())
    assert [venue(v) for v in ("mumok", "Krems", "Wien 4., Wieden", "Online")] == [
        "spot",
        "town",
        "town",
        "other",
    ]
    charter = _reader("ICARUS", {"Krems"}, set(), set())
    assert [charter(v) for v in ("Weizznberch", "Krems", "Hof zu Schadgraben")] == [
        "other",
        "town",
        "spot",
    ]


@pytest.mark.parametrize(
    "value",
    [
        "o.O.",
        "[S.l.]",
        "unbekannt",
        "sine loco",
        "[...]",
        "Not applicable",
        "Unbekannter Fundort",
        "Entstehungsort unbestimmt",
        "sine loco (unreadable)",
        "Standort unbekannt [sine loco]",
    ],
)
def test_stated_absence(value: str) -> None:
    assert is_unknown(value)


@pytest.mark.parametrize(
    "value",
    [
        "South Africa, sine loco",
        "[Wien?]",
        "[S.l. Wien]",
        "Online",
        "Oed",
        "sine loco [cult.]",
        "Entstehungsort unbestimmt (Bayern?)",
    ],
)
def test_no_absence(value: str) -> None:
    assert not is_unknown(value)


@pytest.mark.parametrize(
    ("value", "named"),
    [
        ("Dargestellter Ort: Wien", True),
        ("Herstellungsort: Innsbruck", True),
        (
            "Hort. Schönbr. [cultivated in Hortus Schoenbrunnensis, Vienna, Austria]",
            True,
        ),
        ("Wien", False),
        ("Stuttgart", False),
        ("Gartenbaukino", False),
    ],
)
def test_role_in_the_wording(value: str, named: bool) -> None:
    assert bool(ROLE_WORDING.search(value)) is named


def test_one_label_per_entity_and_german_before_english() -> None:
    entity = {
        "id": "https://sws.geonames.org/2761369/",
        "lat": "48.20849",
        "long": "16.37208",
        "prefLabel": [
            {"@language": "en", "@value": "Vienna"},
            {"@language": "de", "@value": "Wien"},
        ],
    }
    (value,) = _values({"spatial": [entity]}, "spatial")
    assert (value.label, value.located, value.links) == ("Wien", True, {"GeoNames"})
    twins = [
        {"@language": "de", "@value": "Dargestellter Ort: Wien"},
        {"@language": "en", "@value": "depicted site: Vienna"},
    ]
    assert [v.label for v in _values({"spatial": twins}, "spatial")] == [
        "Dargestellter Ort: Wien"
    ]


def test_labels_that_need_repair() -> None:
    assert (
        _values({"spatial": [{"id": "Judikarien"}]}, "spatial")[0].label == "Judikarien"
    )
    assert (
        _values({"spatial": ["Gu&szlig;hausstrasse 25-29, 1040 Wien"]}, "spatial")[
            0
        ].label
        == "Gußhausstrasse 25-29, 1040 Wien"
    )
    decomposed = unicodedata.normalize("NFD", "Ägypten")
    assert place_form(_values({"spatial": [decomposed]}, "spatial")[0].label) == "area"
    assert bare_name("[Wien?]") == "Wien"


def test_time_span_in_coverage_is_no_place() -> None:
    span = {"id": "x", "type": "TimeSpan", "prefLabel": "1938"}
    assert _values({"coverage": [span]}, "coverage") == []


def test_keeping_place_and_shelfmark() -> None:
    assert _kept(["; C-39975"]) == "shelfmark"
    assert _kept(["43ACC_ONB"]) == "shelfmark"
    assert _kept(["Salzburg Museum"]) == "named"
    assert _kept(None) is None


def _summarise(
    monkeypatch: pytest.MonkeyPatch, house: str, records: list[dict]
) -> dict:
    rows = [{"id": str(i), "house": house, "cho": cho} for i, cho in enumerate(records)]
    monkeypatch.setattr("analysis.house_where.read_part", lambda path: iter(rows))
    tally = _merge([_collect(None)])[house]
    return _summary(house, tally, {"Wien", "Baden"}, place_form)[0]


def test_states_of_a_record(monkeypatch: pytest.MonkeyPatch) -> None:
    result = _summarise(
        monkeypatch,
        "MAK - Museum für angewandte Kunst, Wien",
        [
            {"coverage": ["1900-1905"], "currentLocation": ["MAK"]},
            {"spatial": ["o.O."], "currentLocation": ["MAK"]},
            {"spatial": ["Österreich", "Wien"]},
            {"title": ["Ansicht von Wien"]},
        ],
    )
    assert [result[k] for k in ("filled", "unknown", "aside", "empty")] == [1, 1, 1, 1]
    assert result["forms"] == {"town": 1}
    assert result["meanings"] == {"field": 0, "wording": 0, "open": 1}
    assert result["detail"]["coverage_is_date"] == 1


def test_persons_in_coverage_of_heiligenkreuz_do_not_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _summarise(
        monkeypatch, "Stift Heiligenkreuz", [{"coverage": ["Stift Heiligenkreuz"]}]
    )
    assert (result["filled"], result["empty"]) == (0, 1)


def test_same_name_with_two_identifiers(monkeypatch: pytest.MonkeyPatch) -> None:
    def baden(number: str) -> dict:
        return {
            "spatial": [{"id": f"https://d-nb.info/gnd/{number}", "prefLabel": "Baden"}]
        }

    result = _summarise(
        monkeypatch,
        "Österreichische Nationalbibliothek",
        [baden("4069065-9"), baden("4004168-2")],
    )
    assert result["forms"] == {"town": 1, "region": 1}


def test_town_of_the_house() -> None:
    assert _house_town("Museum Horn", {"Horn", "Museum"}) == {"Horn"}
    assert _house_town("Wienbibliothek im Rathaus", set()) == {"Wien"}
    assert _in_house_town("1. Bezirk: Innere Stadt, Wien", {"Wien"})
    assert not _in_house_town("Wiener Neustadt", {"Wien"})


def test_coordinates_in_the_wording() -> None:
    assert COORDINATES.search(
        "Schneeberg [47°45'40.78\"N, 15°49'28.92\"E, 3000 m, 1000-2000 ms.m.]"
    )
    assert not COORDINATES.search("Parz 564/1; Rohrendorf bei Krems")


def test_empty_german_name_beside_another_language() -> None:
    names = [{"@value": "Liboje", "@language": "sl"}, {"@value": "", "@language": "de"}]
    entity = {
        "id": "https://sws.geonames.org/3196608",
        "type": "Place",
        "prefLabel": names,
    }
    assert [v.label for v in _values({"spatial": [entity]}, "spatial")] == ["Liboje"]


def test_web_address_as_place_is_other_wording() -> None:
    (value,) = _values({"spatial": ["https://twitter.com/@AskACurator"]}, "spatial")
    assert _reader("eSel.at", set(), set(), set())(value.label) == "other"


def test_place_at_the_maker_counts_with_its_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def made(label: str) -> dict:
        return {"contributor": [{"prefLabel": label}], "currentLocation": ["MAK"]}

    records = [
        made("Josef Hoffmann (Entwurf: Wien, 1931)"),
        made("Anonym (Ausführung des abgebildeten Objekts: Böhmen, 18. Jahrhundert)"),
        made("Anonym (Ausführung: 1814-1829)"),
        made("Josef Hoffmann (1870-1956)"),
    ]
    result = _summarise(monkeypatch, "MAK - Museum für angewandte Kunst, Wien", records)
    assert (result["filled"], result["aside"]) == (2, 2)
    assert result["forms"] == {"town": 1, "region": 1}
    assert result["meanings"] == {"field": 0, "wording": 2, "open": 0}
    assert result["detail"]["role_of_depicted_only"] == 1
    assert result["examples"][0]["value"] == "Entwurf: Wien"
    # The brackets of other houses hold names.
    other = _summarise(monkeypatch, "Wien Museum", [made("Loos (auch: Adolf)")])
    assert other["filled"] == 0
