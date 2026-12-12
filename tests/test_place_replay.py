"""Check the replay and its dataset join against the Academy print's Basel entry."""

import gzip
import json
from pathlib import Path

import pytest

from analysis._place_audit import BUILD, load_entities, matched_sources
from analysis.place_replay import field_evidence, replay

PRINT = "0ed340d7-f050-477f-af4d-316be1bf9c94"
BASEL = "kp:place/label-basel"
STMT = {
    "@id": f"kp:stmt/{PRINT}/edbe22d4a309",
    "kp:object": BASEL,
    "kp:verbatim": "Herstellungsort: Basel",
    "kp:sourceField": "spatial",
}
URLS = [
    "https://sws.geonames.org/2661604/",
    "https://sws.geonames.org/7285161/",
    "https://d-nb.info/gnd/4004617-5",
]
ENTITY = {
    "@id": BASEL,
    "@type": "schema:Place",
    "schema:sameAs": [{"@id": url, "kp:status": "doubted"} for url in URLS],
}
IDENTITY = {"uri": URLS[0], "status": "disputed"}


def test_basel_candidate_order_and_export_guard() -> None:
    assert replay(STMT, ENTITY, IDENTITY) == (
        "node",
        "sws.geonames.org/2661604",
        "d-nb.info/gnd/4004617-5",
    )
    assert [v["@id"] for v in ENTITY["schema:sameAs"]] == URLS
    with pytest.raises(ValueError, match="edbe22d4a309"):
        replay(STMT, ENTITY, {**IDENTITY, "uri": URLS[1]})


def test_basel_coverage_uses_another_geonames_host() -> None:
    # f2d0e389-7480-42c0-90f8-3a00719f6e8a, coverage
    supplied = {"http://www.geonames.org/7285161"}
    first = "sws.geonames.org/2661604"
    alternate = "sws.geonames.org/7285161"
    candidates = {first, alternate, "d-nb.info/gnd/4004617-5"}
    assert field_evidence(first, supplied, candidates) == "one_other_id"
    assert field_evidence(alternate, supplied, candidates) == "same_id"
    assert field_evidence(first, set(), candidates) == "no_candidate"


@pytest.mark.parametrize("damaged", [None, "wording", "duplicate source"])
def test_frozen_join_checks_wording_and_source_multiplicity(
    tmp_path: Path, damaged: str | None
) -> None:
    """Project the print's Basel statement, then corrupt one join input."""
    graph = tmp_path / "graph/S3"
    graph.mkdir(parents=True)
    (graph / "entities.jsonld").write_text(json.dumps(ENTITY), encoding="utf-8")
    (graph / "records-0000.jsonld").write_text(
        json.dumps({"schema:identifier": PRINT, "kp:statements": [STMT]}),
        encoding="utf-8",
    )
    site = tmp_path / "site/full-open/data"
    site.mkdir(parents=True)
    (site / "workspace.json").write_text(
        json.dumps(
            {"buildVersion": BUILD, "collections": [{"details": ["detail.json"]}]}
        ),
        encoding="utf-8",
    )
    detail = {
        "ref": STMT["@id"],
        "sourceField": "spatial",
        "value": "Basel" if damaged == "wording" else STMT["kp:verbatim"],
        "identity": IDENTITY,
    }
    (site / "detail.json").write_text(
        json.dumps(
            {
                "buildVersion": BUILD,
                "objects": {PRINT: {"id": PRINT, "places": [detail]}},
            }
        ),
        encoding="utf-8",
    )
    cho = {"spatial": [{"@value": STMT["kp:verbatim"], "@language": "de"}]}
    sample = tmp_path / "samples/S3/academy.jsonl.gz"
    sample.parent.mkdir(parents=True)
    line = json.dumps({"kp_id": PRINT, "content": {"aggregatedCHO": cho}}) + "\n"
    with gzip.open(sample, "wt", encoding="utf-8") as handle:
        handle.write(line * (2 if damaged == "duplicate source" else 1))
    joined = matched_sources(tmp_path, load_entities(tmp_path))
    if damaged:
        error = "wording differs" if damaged == "wording" else "duplicate or unexported"
        with pytest.raises(ValueError, match=error):
            list(joined)
    else:
        (row,) = list(joined)
        assert row[:2] == (PRINT, cho)
        (place,) = row[2]
        assert place.ref == STMT["@id"]
        assert place.selection == replay(STMT, ENTITY, IDENTITY)
