"""Verify that the static projection preserves distinctions in graph provenance."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "site"))

from workspace_evidence import evidence  # noqa: E402

VIENNA = "kp:place/gnd-4066009-6"
GND = "https://d-nb.info/gnd/4066009-6"


def _record(**fields: object) -> dict:
    return {"schema:provider": "kp:collection/example", "kp:edmType": "IMAGE", **fields}


def _place() -> tuple[dict, dict]:
    link = {
        "@id": GND,
        "kp:origin": "institution",
        "kp:status": "stated-by-source",
        "kp:producer": "kulturpool:edm",
    }
    return {
        VIENNA: {
            "@id": VIENNA,
            "@type": "schema:Place",
            "schema:name": "Wien",
            "schema:sameAs": [link],
            "schema:geo": {
                "schema:latitude": 48.21,
                "schema:longitude": 16.37,
                "kp:origin": "authority",
                "prov:wasDerivedFrom": GND,
            },
        }
    }, link


def _statement(**fields: object) -> dict:
    return {
        "@id": "kp:stmt/example/a",
        "kp:predicate": "kp:depictedPlace",
        "kp:object": VIENNA,
        "kp:origin": "institution",
        "kp:status": "stated-by-source",
        "kp:sourceField": "spatial",
        "kp:verbatim": "Dargestellter Ort: Wien",
        **fields,
    }


def test_preview_does_not_make_an_image_a_photo() -> None:
    plain = evidence(_record(**{"kp:preview": "https://example.test/a.jpg"}), {})
    assert plain["types"] == []
    assert plain["rawTypes"] == [{"sourceField": "edm:type", "value": "IMAGE"}]
    typed = evidence(
        _record(**{"kp:dcType": ["Foto", "Fotografie", "Brief", "Karton"]}), {}
    )
    assert typed["types"] == ["photo", "letter"]
    assert [row["id"] for row in typed["typeEvidence"]] == ["photo", "photo", "letter"]
    assert typed["originalFields"]["dc:type"][-1] == "Karton"


def test_institutional_place_claim_does_not_promote_its_identity() -> None:
    entities, link = _place()
    proposal = _statement(
        **{
            "kp:reconciliationLink": {
                **link,
                "kp:status": "proposal",
                "kp:origin": "rule",
                "kp:producer": "rule:gnd-exact-unique-label",
            }
        }
    )
    unlinked = _statement()
    direct = _statement(**{"kp:reconciliationLink": link})
    for statement, state in (
        (proposal, "proposed"),
        (unlinked, "proposed"),
        (direct, "asserted"),
    ):
        projected = evidence(_record(**{"kp:statements": [statement]}), entities)
        place = projected["places"][0]
        assert place["status"] == "asserted"
        assert place["role"] == "depicted"
        assert place["identityStatus"] == state
        assert place["coordinateSource"] == GND
        assert ("depictedPlace" in projected["resolvedFields"]) == (state == "asserted")
        assert (
            projected["examples"]["depictedPlace"]["value"] == statement["kp:verbatim"]
        )


def test_rejected_unparsed_and_open_dates_keep_source_wording() -> None:
    source = {"dates": {"created": ["undatiert", "vor 1912", "nach dem Kriegsende"]}}
    span = {
        "kp:begin": 1900,
        "kp:end": 1911,
        "kp:timeRole": "creation",
        "kp:sourceField": "created",
        "kp:origin": "rule",
        "kp:edtf": "../1912",
        "kp:original": "vor 1912",
        "kp:producer": "rule:date-before",
    }
    record = _record(**{"kp:timeSpan": span})
    out = evidence(record, {}, source)
    assert out["time"] is None
    assert out["timeEvidence"] == [span]
    assert out["rawDate"] == "undatiert | vor 1912 | nach dem Kriegsende"
    assert out["examples"]["date"]["value"] == "vor 1912"
    assert "date" not in out["resolvedFields"]
    assert (
        "date"
        not in evidence(_record(), {}, {"dates": {"created": ["[o. J.]"]}})["fields"]
    )


def test_catalogue_date_and_normalization_keep_distinct_origins() -> None:
    span = {
        "kp:begin": 1910,
        "kp:end": 1912,
        "kp:timeRole": "creation",
        "kp:sourceField": "created",
        "kp:origin": "rule",
        "kp:edtf": "1910/1912",
        "kp:original": "1910\u20131912",
        "kp:producer": "rule:date-year-range",
    }
    out = evidence(_record(**{"kp:timeSpan": span}), {})
    assert out["time"]["status"] == "asserted"
    assert out["time"]["origin"] == "institution"
    assert out["time"]["normalizationOrigin"] == "rule"
    assert out["time"]["review"] is False
    assert out["resolvedFields"] == ["date"]
    disputed = evidence(
        _record(**{"kp:timeSpan": {**span, "kp:status": "doubted"}}), {}
    )
    assert disputed["time"]["status"] == "disputed"
    assert disputed["resolvedFields"] == []


def test_person_needs_authority_and_roles_follow_evidence() -> None:
    person = "kp:person/example/jane-doe"
    person_entity = {
        "@id": person,
        "@type": "schema:Person",
        "schema:name": "Jane Doe",
        "schema:sameAs": [
            {"@id": GND, "kp:status": "stated-by-source", "kp:origin": "institution"}
        ],
    }
    creator = _statement(
        **{
            "kp:predicate": "kp:person",
            "kp:object": person,
            "kp:sourceField": "creator",
            "kp:verbatim": "Jane Doe",
        }
    )
    subject = {**creator, "kp:sourceField": "subject"}
    record = _record(**{"kp:statements": [creator, subject]})
    qualified = evidence(record, {person: person_entity})
    assert [(claim["id"], claim["role"]) for claim in qualified["people"]] == [
        (GND, "creator"),
        (GND, "unknown"),
    ]
    unresolved = evidence(record, {person: {**person_entity, "schema:sameAs": []}})
    assert all(claim["id"] is None for claim in unresolved["people"])
