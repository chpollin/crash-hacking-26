"""Checks for the helpers of analysis/time_place_detail.py, with values taken from the OPEN records.

Run with: python -m pytest tests/data
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))

import time_place_detail as tpd  # noqa: E402


def test_years_ignore_issue_numbers_and_role_prefixes() -> None:
    assert tpd.years_of("1.1807,1 - 3.1809,118") == [1807, 1809]
    assert tpd.years_of("Entwurf: 1817 - 1818") == [1817, 1818]
    assert tpd.years_of("[ohne Jahresangabe]") == []


def test_gap_classes() -> None:
    # WIFAR "Stephansdom - Riesentor": created 1880, date 1800
    assert tpd.gap_class((1880, 1880), (1800, 1800)) == "gap >50 y"
    assert tpd.gap_class((1883, 1930), (1889, 1889)) == "overlap"
    assert tpd.gap_class((1892, 1892), (1900, 1900)) == "gap 1-10 y"


def test_clean_label() -> None:
    assert tpd.clean_label("Dargestellter Ort: Granada") == ("Granada", ["role prefix"])
    assert tpd.clean_label("[Wien?]") == (
        "Wien",
        ["cataloguer brackets", "question mark"],
    )
    assert tpd.clean_label("Wien, Künstlerhaus") == (
        "Wien, Künstlerhaus",
        ["comma hierarchy"],
    )


def test_hierarchy_shape() -> None:
    assert tpd.hierarchy_shape("Wien, Künstlerhaus") == "settlement, then finer part"
    assert (
        tpd.hierarchy_shape("Gemeinde Reith, Tirol, Österreich")
        == "place, then region or country"
    )


def test_description_date_patterns() -> None:
    text = (
        "Die Aufnahme entstand im Dezember 1888 oder März 1889 und zeigt den Durchgang"
    )
    found = [
        (kind, int(m.group(m.lastindex)))
        for kind, rx in tpd.DESC_DATE
        for m in rx.finditer(text)
    ]
    assert ("month", 1888) in found
    assert ("month", 1889) in found
    assert any(
        kind == "day"
        for kind, rx in tpd.DESC_DATE
        for _ in rx.finditer("Ausstellungsdauer: 16.03.1912-16.06.1912")
    )
