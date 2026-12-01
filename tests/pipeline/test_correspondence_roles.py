import json

import pytest

from pipeline.correspondence_roles import claims, file_digest, validate_export
from pipeline.run import _stages


def person(name: str, identifier: str) -> dict:
    return {"type": "Agent", "id": identifier, "prefLabel": [name]}


def test_correspondence_stage_is_opt_in() -> None:
    assert "correspondence" not in _stages("all")
    assert _stages("correspondence") == ("correspondence",)
    assert _stages("time,correspondence") == ("time", "correspondence")


def record(title: str, provider: str = "Wienbibliothek im Rathaus") -> dict:
    return {
        "kp_id": "test-letter",
        "content": {
            "dataProvider": provider,
            "aggregatedCHO": {
                "title": [title],
                "creator": [
                    person("Swoboda, Rudolf", "https://d-nb.info/gnd/138583595")
                ],
                "subject": [
                    person("Swoboda, Josef", "https://d-nb.info/gnd/1025825330"),
                    person("Swoboda, Josefa", "https://d-nb.info/gnd/1025825721"),
                ],
            },
        },
    }


def test_group_keeps_distinct_role_proposals_and_shared_record() -> None:
    result = claims(
        record("Briefe an Josef und Josefa Swoboda"),
        "urn:test:snapshot",
        "urn:test:run",
    )
    assert [n["kp:predicate"]["@id"] for n in result] == [
        "kp:writer",
        "kp:addressee",
        "kp:addressee",
    ]
    assert {n["kp:status"] for n in result} == {"proposal"}
    assert len({n["@id"] for n in result}) == 3
    assert {n["kp:subject"]["@id"] for n in result} == {
        "https://id.kulturpool.at/test-letter/cho"
    }
    assert result[0]["kp:roleBasis"] == "catalogue-creator-proxy"
    assert result[1]["kp:object"]["kp:suppliedIdentifier"].endswith("1025825330")
    assert result[2]["kp:object"]["kp:suppliedIdentifier"].endswith("1025825721")
    shared = [item["prov:wasDerivedFrom"]["oa:hasSelector"] for item in result[1:]]
    assert shared[0] == shared[1]
    assert all(selector["@id"] for selector in shared[0])


def test_direction_and_first_name_control() -> None:
    result = claims(
        record("Brief von Rudolf Swoboda an Josefa Swoboda", "Other"),
        "urn:test:snapshot",
        "urn:test:run",
    )
    assert [n["kp:object"]["schema:name"] for n in result] == [
        "Swoboda, Rudolf",
        "Swoboda, Josefa",
    ]
    assert not claims(
        record("Brief über Josefa Swoboda"), "urn:test:snapshot", "urn:test:run"
    )
    result = claims(record("Brief an Unbekannt"), "urn:test:snapshot", "urn:test:run")
    assert [n["kp:predicate"]["@id"] for n in result] == ["kp:writer"]


def test_read_back_rejects_broken_role_evidence(tmp_path) -> None:
    source = tmp_path / "source.jsonl"
    row = record("Briefe an Josef und Josefa Swoboda")
    source.write_text(json.dumps(row) + "\n", encoding="utf-8")
    digests = {source.name: file_digest(source)}
    run = "urn:test:run"
    result = claims(row, "urn:sha256:" + digests[source.name], run)
    target = tmp_path / "claims.jsonl"
    target.write_text("\n".join(map(json.dumps, result)) + "\n", encoding="utf-8")
    assert validate_export(target, [source], digests, run, 3) == 3
    result[0]["prov:wasDerivedFrom"]["oa:hasSelector"][0]["oa:exact"] = "Broken"
    target.write_text("\n".join(map(json.dumps, result)) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid record"):
        validate_export(target, [source], digests, run, 3)
