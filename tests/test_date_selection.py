"""Source examples from Kulturpool, Academy DG-803v and Wien Museum 510351."""

from collections import Counter

from analysis.academy_dates import roles
from analysis.date_pairs import CADASTRE, source_pair
from analysis.date_selection import profile, provider_mix


def test_repeated_labels_are_one_field() -> None:
    cho = {
        "created": [
            {"@value": "printing: 1550", "@language": "en"},
            {"@value": "Drucklegung: 1550", "@language": "de"},
        ]
    }
    assert profile(cho) == [
        "records",
        "created",
        "label",
        "year",
        "first_year_century:16",
    ]
    assert roles(cho) == {"Drucklegung"}


def test_two_roles_in_one_field() -> None:
    cho = {
        "created": [
            {"@value": "Aufnahme: 1881 - 1919\nOriginal: um 1650", "@language": "de"}
        ]
    }
    assert roles(cho) == {"Aufnahme", "Original"}
    assert "multiple_fields" not in profile(cho)


def test_two_fields_are_one_record() -> None:
    assert profile({"created": ["1869"], "date": ["1529"]}) == [
        "records",
        "created",
        "date",
        "label",
        "multiple_fields",
        "no_common_year",
        "year",
        "first_year_century:16",
    ]
    assert profile({}) == ["records"]


def test_repeated_or_nested_periods() -> None:
    report = [{"@value": "1683 - 1684", "@language": "de"}]
    assert "same_labels" in profile({"date": report, "temporal": report})
    assert "shared_year" in profile({"date": ["1822"], "temporal": ["1822-1828"]})
    assert "same_years" in profile({"created": ["1896"], "date": ["um 1896"]})
    assert "incomplete_years" in profile({"created": ["1896"], "date": ["unbekannt"]})


def test_kulm() -> None:
    cho = {
        "date": ["1822"],
        "temporal": [{"@value": "1822-1828", "@language": "de"}],
        "spatial": [
            {"@value": "Gemeinde Kulm, Kaernten, Österreich", "@language": "de"}
        ],
        "edmType": "TEXT",
    }
    assert source_pair(CADASTRE, cho) == "Kaernten | 1822 | 1822-1828"
    assert {"spatial_label", "spatial_and_year", "medium:TEXT"} <= set(profile(cho))


def test_provider_mix() -> None:
    # Provider weights and multiple-field tallies in the December export.
    full = {
        "READ-COOP SCE": Counter(records=20313, multiple_fields=18308),
        "Österreichische Nationalbibliothek": Counter(
            records=676750, multiple_fields=43395
        ),
        "eSel.at": Counter(records=76145, multiple_fields=76117),
    }
    selected = {
        "READ-COOP SCE": Counter(records=6157, multiple_fields=6157),
        "Österreichische Nationalbibliothek": Counter(records=22385),
    }
    rate = provider_mix({"all": full, "selected": selected})
    assert round(rate["multiple_fields"], 6) == 24.471506
