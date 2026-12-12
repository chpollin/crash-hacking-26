"""Source projections of the Basel records in S3, retaining relevant field order."""

from itertools import permutations

from analysis.value_selection import select, source_paths, source_value

FIRST = "sws.geonames.org/2661604"
OTHER = "sws.geonames.org/7285161"
NODE = (FIRST, OTHER, "d-nb.info/gnd/4004617-5")


def test_print_does_not_inherit_a_shared_id() -> None:
    # 0ed340d7-f050-477f-af4d-316be1bf9c94
    field = [
        {"@value": v}
        for v in (
            "place of manufacture: Basel",
            "Herstellungsort: Basel",
            "depicted site: Alexandria",
            "Dargestellter Ort: Alexandria",
        )
    ]
    source = source_value({"spatial": field}, "spatial", "Herstellungsort: Basel")
    assert select(source, NODE) == ("ambiguous_value", None)
    assert source_paths({"spatial": field}, "spatial", source)["value_path"] is None
    literal = source_value({"spatial": field[1]}, "spatial", "Herstellungsort: Basel")
    assert select(literal, NODE) == ("no_id", None)
    assert source_paths({"spatial": field[1]}, "spatial", literal) == {
        "value_path": ["content", "aggregatedCHO", "spatial"],
        "identifier_paths": [],
    }


def test_concert_uses_only_supported_identifiers() -> None:
    # 392e6bee-d783-4de0-8241-14a68b05f8c5
    item = {
        "id": "https://arche.acdh.oeaw.ac.at/api/41070",
        "prefLabel": [{"@value": "Basel", "@language": "en"}],
        "sameAs": [
            "https://id.acdh.oeaw.ac.at/maechtekongresse/place/loc.29",
            "https://sws.geonames.org/2661604/",
        ],
    }
    source = source_value({"spatial": [item]}, "spatial", "Basel")
    assert source[1] == 0
    assert select(source, NODE) == ("disputed", FIRST)
    assert source_paths({"spatial": [item]}, "spatial", source) == {
        "value_path": ["content", "aggregatedCHO", "spatial", 0],
        "identifier_paths": [
            {
                "path": ["content", "aggregatedCHO", "spatial", 0, "sameAs", 1],
                "uri": item["sameAs"][1],
                "normalized": FIRST,
            }
        ],
    }
    assert select(source, (OTHER,)) == ("outside_node", None)
    # Adversarial duplicate and conflict confined to the test.
    duplicate = source_value({"spatial": [item, "Basel"]}, "spatial", "Basel")
    assert select(duplicate, NODE) == ("ambiguous_value", None)
    conflict = {**item, "exactMatch": "http://www.geonames.org/7285161"}
    assert select(
        source_value({"spatial": conflict}, "spatial", "Basel"), (FIRST,)
    ) == ("multiple_ids", None)


def test_basel_coverage_retains_index_and_raw_spelling() -> None:
    # f2d0e389-7480-42c0-90f8-3a00719f6e8a
    values = [
        {"type": "Place", "prefLabel": name, "id": "http://www.geonames.org/" + code}
        for name, code in zip(
            ("Appenzell", "Paris", "Troyes", "Basel"),
            ("2661740", "2988506", "6453634", "7285161"),
            strict=True,
        )
    ]
    source = source_value({"coverage": values}, "coverage", "Basel")
    assert source == ("unique", 3, (("http://www.geonames.org/7285161", OTHER),))
    assert source_paths({"coverage": values}, "coverage", source) == {
        "value_path": ["content", "aggregatedCHO", "coverage", 3],
        "identifier_paths": [
            {
                "path": ["content", "aggregatedCHO", "coverage", 3, "id"],
                "uri": "http://www.geonames.org/7285161",
                "normalized": OTHER,
            }
        ],
    }
    for order in permutations(NODE):
        assert select(source, order) == ("disputed", OTHER)
