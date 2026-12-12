"""Regression cases for the December S3 place audit."""

from analysis.place_links import canonical
from analysis.place_roles import classify


def test_basel_and_alexandria_are_one_record_with_two_roles() -> None:
    # 0ed340d7-f050-477f-af4d-316be1bf9c94
    node = {
        "kp:statements": [
            {
                "kp:predicate": role,
                "kp:producer": "rule:label-prefix-role",
                "kp:sourceField": "spatial",
            }
            for role in ("kp:creationPlace", "kp:depictedPlace")
        ],
        "kp:timeSpan": {"kp:begin": 1550, "kp:end": 1550},
        "kp:placedBy": None,
    }
    metrics = classify(node)
    assert {"specific", "noncurrent", "several_roles", "field:spatial"} <= metrics
    assert "specific:primary=True" in metrics
    assert "placed" not in metrics


def test_basel_identifiers_are_distinct() -> None:
    assert canonical("https://sws.geonames.org/2661604/") == "sws.geonames.org/2661604"
    assert canonical("https://sws.geonames.org/2661604/") != canonical(
        "https://sws.geonames.org/7285161/"
    )
