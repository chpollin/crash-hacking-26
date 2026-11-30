"""The shared fixture tests/fixtures/pipeline/graph-sample.jsonl against the contract.

The fixture is mandatory: network and cube operators build on it, so a
missing file fails rather than skips.
"""

import json
from pathlib import Path

from pipeline.normalise import canonical_record
from schema.producers import validate_place, validate_statement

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
    "kp:contentHash",
    "kp:timeSpan",
    "kp:statements",
    # Pending data-model proposal, see pipeline/build.py.
    "kp:retrieved",
}
PRODUCER_OF_ORIGIN = {"institution": "kulturpool:edm", "llm-agent": "llm:dhinfra"}


def load() -> list[dict]:
    path = FIXTURES / "graph-sample.jsonl"
    assert path.exists(), "mandatory fixture graph-sample.jsonl is missing"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_line_order_and_shapes() -> None:
    nodes = load()
    order = {"schema:CreativeWork": 0, "schema:Place": 1, "schema:Collection": 2, "prov:Activity": 3}
    ranks = [order[n["@type"]] for n in nodes]
    assert ranks == sorted(ranks)
    records = [n for n in nodes if n["@type"] == "schema:CreativeWork"]
    assert 40 <= len(records) <= 60
    for record in records:
        assert set(record) == RECORD_KEYS
        assert record["@id"] == f"kp:record/{record['schema:identifier']}"
        span = record["kp:timeSpan"]
        assert span is None or set(span) == {"kp:begin", "kp:end", "kp:origin", "kp:sourceField"}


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
            validate_statement(stmt, by_field, PRODUCER_OF_ORIGIN[stmt["kp:origin"]])
    assert any("schema:geo" not in p for p in places.values())


def test_verbatim_against_raw_records() -> None:
    """Statements of the fixture records whose raw file is frozen alongside."""
    nodes = {n["@id"]: n for n in load()}
    raw_files = sorted((FIXTURES / "records").glob("*.json"))
    assert raw_files, "raw fixture records are missing"
    for path in raw_files:
        raw = json.loads(path.read_text(encoding="utf-8"))
        record, _ = canonical_record(raw["search"], raw["object"]["metadata"]["aggregatedCHO"], raw["retrieved"])
        node = nodes[f"kp:record/{record['id']}"]
        assert node["kp:contentHash"] == record["contentHash"]
        fields = {k: record[k] for k in ("spatial", "subject", "title", "description")}
        for stmt in node["kp:statements"]:
            validate_statement(stmt, fields, PRODUCER_OF_ORIGIN[stmt["kp:origin"]])
