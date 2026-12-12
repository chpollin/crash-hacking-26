"""Source examples from Kulturpool, Academy DG-803v and Wien Museum 510351."""

from analysis.academy_dates import roles
from analysis.date_selection import profile


def test_repeated_labels_are_one_field() -> None:
    cho = {
        "created": [
            {"@value": "printing: 1550", "@language": "en"},
            {"@value": "Drucklegung: 1550", "@language": "de"},
        ]
    }
    assert profile(cho) == ["records", "created", "label", "year"]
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
        "year",
    ]
    assert profile({}) == ["records"]
