"""Checks for analysis/undated.py with values taken from the OPEN records.

Run with: python -m pytest tests/data
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))

import undated  # noqa: E402


def test_date_groups() -> None:
    # Musealverein Waidhofen/Ybbs: a day range Kulturpool did not derive
    assert (
        undated.date_group({"created": ["01.01.1900 - 31.12.1900"]})
        == "date not derived"
    )
    assert undated.date_group({"created": ["18. Dezember 1905"]}) == "date not derived"
    assert (
        undated.date_group({"date": ["Hallstattzeit"], "temporal": ["Hallstattzeit"]})
        == "period name only"
    )
    assert undated.date_group({"date": ["undatiert"]}) == "placeholder only"
    assert (
        undated.date_group({"created": ["(Aufnahmedatum, unbekannt)"]})
        == "placeholder only"
    )
    assert undated.date_group({"title": ["Zange"]}) == "no date field"


def test_creator_life_dates_from_biographical_information() -> None:
    cho = {
        "creator": [
            {
                "id": "https://d-nb.info/gnd/13049416X",
                "type": "Agent",
                "prefLabel": ["Carl Schütz"],
                "biographicalInformation": ["Laibach 1745 - 1800 Wien"],
            }
        ]
    }
    assert undated.creator_life(cho) == (True, True)
    assert undated.creator_life({"creator": ["Josef Kainz (1858-1910)"]}) == (
        True,
        False,
    )


def test_inventory_year_ignores_urls() -> None:
    assert undated.inventory_year({"identifier": ["HI 2024 0935"]})
    assert undated.inventory_year({"identifier": ["Foto2013/171/96"]})
    assert not undated.inventory_year(
        {"identifier": ["https://phaidra.univie.ac.at/o:2335865"]}
    )
    assert not undated.inventory_year({"identifier": ["RSM614"]})


def test_year_closing_a_day_date_counts_in_text() -> None:
    # agentic review of DATA-04: "Brief vom 01.12.1970" was missed because a dot preceded the year
    assert undated.has_year_or_century("Brief vom 01.12.1970")
    assert undated.has_year_or_century("Sammelreise 29.X.1961")
    assert not undated.has_year_or_century("Inv. 12/34")
