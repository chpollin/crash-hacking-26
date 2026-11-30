"""Checks for the place and date classifiers of analysis/eda.py, with labels taken from the OPEN records.

Run with: python -m pytest tests/data
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))

import eda  # noqa: E402


@pytest.mark.parametrize(
    ("label", "granularity", "role", "bracketed"),
    [
        ("o.O.", "placeholder", None, False),
        ("[S.l.]", "placeholder", None, False),
        ("unbekannt", "placeholder", None, False),
        ("[S l.]", "placeholder", None, False),
        ("o O.", "placeholder", None, False),
        ("Frauenkirchen, Basilika", "building", None, False),
        ("Cornwall", "region", None, False),
        ("[Wien]", "settlement", None, True),
        ("Salzburg", "settlement", None, False),
        ("Hamburg", "settlement", None, False),
        ("Slowakai", "settlement", None, False),
        ("Gemeinde Rennweg, Kaernten, Österreich", "settlement", None, False),
        ("1. Bezirk: Innere Stadt, Wien", "district", None, False),
        (
            "place of manufacture: Wien-Landstraße",
            "district",
            "place of manufacture",
            False,
        ),
        ("Dargestellter Ort: Rom", "settlement", "Dargestellter Ort", False),
        ("Herstellungsort: Brasilien", "country", "Herstellungsort", False),
        ("Wien, Künstlerhaus", "building", None, False),
        ("Kunstsalon Pisko", "building", None, False),
        ("Wien 1., Heldenplatz", "street", None, False),
        ("[Wien 8., Laudongasse 15-19?]", "address", None, True),
    ],
)
def test_classify_place(
    label: str, granularity: str, role: str | None, bracketed: bool
) -> None:
    assert eda.classify_place(label) == (granularity, role, bracketed)


@pytest.mark.parametrize(
    ("text", "cls"),
    [
        ("[ohne Jahresangabe]", "placeholder"),
        ("undatiert", "placeholder"),
        ("2002-04-19", "iso-day"),
        ("1926-04", "iso-month"),
        ("1858-63", "year-range-abbreviated"),
        ("1855", "year"),
        ("1883 - 1930", "year-range"),
        ("1883" + chr(0x2013) + "1930", "year-range"),
        ("[1770-1801]", "bracketed-year-range"),
        ("um 1900", "approximate-year"),
        ("[s.a. ca. 1848]", "approximate-year"),
        ("vor 1883", "after-before"),
        ("26.06.1956", "day-german"),
        ("16.-27.1.1928", "day-range-german"),
        ("26. Juni 1898", "month-name"),
        ("1790er Jahre", "decade"),
        ("2. Hälfte 18. Jahrhundert", "century-part"),
        ("16. - 17. Jahrhundert", "century-range"),
        ("19. Jh.", "century"),
        ("100 v. Chr. - 200 n. Chr.", "bce"),
        ("1796 (Erstausgabe 1526)", "year-with-note"),
        ("Hallstattzeit", "period-name"),
        ("Entwurf: 1817 - 1818", "year-range"),
    ],
)
def test_classify_date(text: str, cls: str) -> None:
    assert eda.classify_date(text) == cls


def test_date_role_is_split_off() -> None:
    assert eda.split_date_role("Entwurf: 1817 - 1818") == ("Entwurf", "1817 - 1818")
    assert eda.split_date_role("16.-27.1.1928") == (None, "16.-27.1.1928")


def test_width_class_and_year() -> None:
    # FOT-00083: 1883-01-01 to 1930-12-31, a 48-year span
    assert eda.civil_year(-2745446400) == 1883
    assert eda.civil_year(-1230854400) == 1930
    assert eda.width_class(-2745446400, -1230854400) == "11-50 y"
    assert eda.width_class(0, 0) == "day"
    # one calendar year: 1 Jan 00:00 to 31 Dec 00:00 of 1970
    assert eda.width_class(0, 364 * 86400) == "≤1 y"


def test_vocabularies_from_nested_links() -> None:
    entity = {
        "id": "https://arche.acdh.oeaw.ac.at/api/94506",
        "sameAs": ["https://sws.geonames.org/2761369/"],
    }
    assert eda.vocabularies(list(eda.uris_in(entity))) == {"ARCHE", "GeoNames"}


def test_licence_class_takes_the_most_restrictive_part() -> None:
    # 21 Akademie records chain CC0 and CC BY in one statement (data/samples_all/stats.json)
    chained = "https://creativecommons.org/publicdomain/zero/1.0/deed.dehttps%3A//creativecommons.org/licenses/by/4.0/deed.de"
    assert eda.licence_class({"edmRights": chained}) == "CC BY"
    assert (
        eda.licence_class(
            {"edmRights": "http://creativecommons.org/publicdomain/mark/1.0/"}
        )
        == "OPEN"
    )
    assert (
        eda.licence_class(
            {"edmRights": "http://creativecommons.org/licenses/by-nc-nd/4.0/"}
        )
        == "other"
    )
