"""Check the replay against the frozen Academy print and its Basel entity."""

import pytest

from analysis.place_replay import field_evidence, replay


def test_basel_candidate_order_and_export_guard():
    statement = {
        "@id": "kp:stmt/0ed340d7-f050-477f-af4d-316be1bf9c94/edbe22d4a309",
        "kp:object": "kp:place/label-basel",
        "kp:verbatim": "Herstellungsort: Basel",
    }
    urls = [
        "https://sws.geonames.org/2661604/",
        "https://sws.geonames.org/7285161/",
        "https://d-nb.info/gnd/4004617-5",
    ]
    entity = {
        "@type": "schema:Place",
        "schema:sameAs": [{"@id": url, "kp:status": "doubted"} for url in urls],
    }
    export = {"uri": urls[0], "status": "disputed"}
    assert replay(statement, entity, export) == (
        "node",
        "sws.geonames.org/2661604",
        "d-nb.info/gnd/4004617-5",
    )
    assert [v["@id"] for v in entity["schema:sameAs"]] == urls
    with pytest.raises(ValueError, match="edbe22d4a309"):
        replay(statement, entity, {**export, "uri": urls[1]})


def test_basel_coverage_uses_another_geonames_host():
    # f2d0e389-7480-42c0-90f8-3a00719f6e8a, coverage
    supplied = {"http://www.geonames.org/7285161"}
    first = "sws.geonames.org/2661604"
    alternate = "sws.geonames.org/7285161"
    candidates = {first, alternate, "d-nb.info/gnd/4004617-5"}
    assert field_evidence(first, supplied, candidates) == "one_other_id"
    assert field_evidence(alternate, supplied, candidates) == "same_id"
    assert field_evidence(first, set(), candidates) == "no_candidate"
