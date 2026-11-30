"""The shared fixture tests/fixtures/pipeline/graph-sample.jsonl against the contract.

The fixture is mandatory: network and cube operators build on it, so a
missing file fails rather than skips.
"""

import json
from pathlib import Path

from pipeline.normalise import canonical_record
from schema.producers import (
    validate_place,
    validate_record,
    validate_statement,
    validate_time_span,
    validate_within,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline"
RECORD_KEYS = {
    "@id",
    "@type",
    "schema:identifier",
    "schema:name",
    "schema:provider",
    "schema:url",
    "kp:preview",
    "kp:objectRights",
    "kp:objectRightsUri",
    "kp:metadataRights",
    "kp:contentHash",
    "kp:retrieved",
    "kp:attribution",
    "kp:timeSpan",
    "kp:statements",
    # Pending data-model proposals, see pipeline/build.py.
    "kp:timeSpans",
    "kp:placedBy",
    "kp:placementOrigin",
    "kp:placementLink",
    "kp:iiifService",
    "kp:iiifImageApi",
    "kp:iiifManifest",
    "kp:dateGap",
}
# Present only on a placement whose origin is rule (knowledge/data-model.md, Record).
OPTIONAL_RECORD_KEYS = {"kp:placementRuleKind"}


def load() -> list[dict]:
    path = FIXTURES / "graph-sample.jsonl"
    assert path.exists(), "mandatory fixture graph-sample.jsonl is missing"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_line_order_and_shapes() -> None:
    nodes = load()
    order = {
        "schema:CreativeWork": 0,
        "schema:Place": 1,
        "schema:Collection": 2,
        "prov:Activity": 3,
    }
    ranks = [order[n["@type"]] for n in nodes]
    assert ranks == sorted(ranks)
    records = [n for n in nodes if n["@type"] == "schema:CreativeWork"]
    assert 40 <= len(records) <= 60
    for record in records:
        assert RECORD_KEYS <= set(record) <= RECORD_KEYS | OPTIONAL_RECORD_KEYS
        assert record["@id"] == f"kp:record/{record['schema:identifier']}"
        validate_record(record)
        if record["kp:timeSpan"]:
            validate_time_span(record["kp:timeSpan"], record["@id"])
        assert record["kp:placedBy"] is None or record["kp:placedBy"] in {s["@id"] for s in record["kp:statements"]}


def test_every_place_validates_and_every_object_resolves() -> None:
    nodes = load()
    places = {n["@id"]: n for n in nodes if n["@type"] == "schema:Place"}
    collections = {n["@id"] for n in nodes if n["@type"] == "schema:Collection"}
    for place in places.values():
        validate_place(place)
    for record in (n for n in nodes if n["@type"] == "schema:CreativeWork"):
        assert record["schema:provider"] in collections
        by_field: dict[str, list[str]] = {}
        for stmt in record["kp:statements"]:
            by_field.setdefault(stmt["kp:sourceField"], []).append(stmt["kp:verbatim"])
        for stmt in record["kp:statements"]:
            assert stmt["kp:object"] in places, stmt["kp:object"]
            validate_statement(stmt, by_field, stmt["kp:producer"])
    assert any("schema:geo" not in p for p in places.values())


def test_verbatim_against_raw_records() -> None:
    """Statements of the fixture records whose export lines are frozen in samples/S0-fixture.jsonl."""
    nodes = {n["@id"]: n for n in load()}
    lines = (FIXTURES / "samples" / "S0-fixture.jsonl").read_text(encoding="utf-8").splitlines()
    assert lines, "raw fixture lines are missing"
    for line in lines:
        record, _ = canonical_record(json.loads(line), "2026-11-26T00:03:20+00:00")
        node = nodes[f"kp:record/{record['id']}"]
        assert node["kp:contentHash"] == record["contentHash"]
        fields = {
            k: record[k]
            for k in (
                "spatial",
                "currentLocation",
                "coverage",
                "subject",
                "title",
                "description",
            )
        }
        for stmt in node["kp:statements"]:
            validate_statement(stmt, fields, stmt["kp:producer"])


def test_within_links_resolve_in_the_fixture() -> None:
    places = {n["@id"]: n for n in load() if n["@type"] == "schema:Place"}
    validate_within(places)
    assert any(p.get("kp:within") for p in places.values())
