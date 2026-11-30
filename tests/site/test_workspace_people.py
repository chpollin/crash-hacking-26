"""Verify cited person evidence and conservative authority admission."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "site"))

from workspace_people import project_people


def _raw(**fields: object) -> dict:
    return {"kp_id": "test", "content": {"aggregatedCHO": fields}}


def test_real_catalogue_creator_has_an_asserted_canonical_person() -> None:
    fixture = Path(__file__).resolve().parents[1] / "network" / "fixtures" / "S-mini.jsonl"
    with fixture.open(encoding="utf-8") as handle:
        raw = json.loads(next(handle))
    result = project_people(raw)
    claim = result["people"][0]
    assert claim["id"] == "https://d-nb.info/gnd/11852786X"
    assert claim["identityStatus"] == claim["status"] == "asserted"
    assert claim["role"] == "creator"
    assert claim["label"] == "Albrecht Dürer"
    assert claim["origin"] == "institution"
    assert claim["review"] is False
    assert result["resolved"] is True


def test_names_and_themes_remain_source_values_without_creating_identities() -> None:
    result = project_people(_raw(
        creator="Literal Name",
        contributor={"id": "https://d-nb.info/gnd/123", "type": "Agent", "name": "Company"},
        subject=[
            {"id": "local:theme", "type": "Concept", "prefLabel": "Activity",
             "exactMatch": "https://d-nb.info/gnd/456"},
            {"id": "https://d-nb.info/gnd/789", "type": "Organization", "name": "Workshop",
             "dateOfBirth": "1900"},
        ],
    ))
    assert result["people"] == []
    assert result["resolved"] is False
    assert result["example"] is None
    assert result["originalFields"]["creator"] == ["Literal Name"]
    assert result["originalFields"]["contributor"] == ["Company", "https://d-nb.info/gnd/123"]
    assert result["originalFields"]["subject"] == [
        "Activity", "local:theme", "Workshop", "https://d-nb.info/gnd/789",
    ]


def test_claims_keep_source_roles_and_normalize_only_unambiguous_authorities() -> None:
    result = project_people(_raw(
        contributor={"id": "http://d-nb.info/gnd/123x/", "type": "Agent",
                     "prefLabel": [{"@value": "Catalogue label"}], "dateOfBirth": "1910"},
        subject=[
            {"id": "local:1", "type": "Person", "prefLabel": "Cited person",
             "sameAs": [{"id": "https://www.wikidata.org/entity/Q123"}]},
            {"id": "local:2", "type": "Person", "prefLabel": "Uncertain authority",
             "sameAs": ["http://d-nb.info/gnd/123", "http://d-nb.info/gnd/456"]},
        ],
    ))
    contributor, subject, unresolved = result["people"]
    assert contributor["role"] == "contributor"
    assert contributor["id"] == "https://d-nb.info/gnd/123X"
    assert contributor["identity"]["uri"] == "http://d-nb.info/gnd/123x/"
    assert subject["role"] == "subject"
    assert subject["id"] == "http://www.wikidata.org/entity/Q123"
    assert unresolved["label"] == "Uncertain authority"
    assert unresolved["id"] is None
    assert unresolved["identityStatus"] == "unknown"
