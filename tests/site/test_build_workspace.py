"""Verify publication, grouping, and ID resolution for the workspace export."""

from __future__ import annotations

import json
import sys
from hashlib import sha256
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "site"))
import build_workspace as workspace  # noqa: E402
import workspace_search  # noqa: E402


def _write(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _read(out: Path, name: str) -> dict | list:
    return json.loads((out / name).read_bytes())


def _graph(tmp_path: Path) -> tuple[Path, list[dict]]:
    graph = tmp_path / "workspace-test.jsonl"
    nodes = [
        {"@id": "kp:stub", "@type": "kp:StubMarker"},
        {"@id": "kp:collection/a", "@type": "schema:Collection", "schema:name": "A"},
        {
            "@id": "kp:place/graz",
            "@type": "schema:Place",
            "schema:name": "Graz",
            "schema:sameAs": [
                {
                    "@id": "https://sws.geonames.org/2778067/",
                    "kp:origin": "institution",
                    "kp:status": "stated-by-source",
                },
            ],
            "schema:geo": {
                "schema:latitude": 47.07,
                "schema:longitude": 15.43,
                "kp:origin": "authority",
                "prov:wasDerivedFrom": "https://sws.geonames.org/2778067/",
            },
        },
    ]
    for identifier in ("A1", "A2", "A3"):
        nodes.append(
            {
                "@id": f"kp:record/{identifier}",
                "@type": "schema:CreativeWork",
                "schema:identifier": identifier,
                "schema:name": identifier,
                "schema:provider": "kp:collection/a",
                "schema:url": f"https://example.test/{identifier}",
                "kp:objectRightsUri": "https://creativecommons.org/publicdomain/zero/1.0/",
                "kp:metadataRights": "https://creativecommons.org/publicdomain/zero/1.0/",
                "kp:dateGap": "no-date-given",
                "kp:retrieved": "2026-11-26T00:03:20+00:00",
            }
        )
    _write(graph, nodes)
    return graph, nodes


def test_full_index_resolves_nonplaced_objects_and_survives_failed_rebuild(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    graph, nodes = _graph(tmp_path)
    out = tmp_path / "data"
    monkeypatch.setattr(workspace, "INDEX_SIZE", 2)
    monkeypatch.setattr(workspace, "DETAIL_SIZE", 1)

    manifest = workspace.build(graph, out)
    provider = manifest["collections"][0]
    assert manifest["testData"] is True
    assert provider["count"] == 3
    assert provider["typeCounts"] == {"undetermined": 3}
    proposal_index = _read(out, provider["proposalIndex"])
    assert proposal_index == {
        "buildVersion": manifest["buildVersion"],
        "schemaVersion": 1,
        "collectionId": "a",
        "records": {},
    }
    ids = {
        identifier: address
        for path in manifest["ids"].values()
        for identifier, address in _read(out, path)["objects"].items()
    }
    expected = {"A1": ["a", 0], "A2": ["a", 0], "A3": ["a", 1]}
    assert ids == expected
    detail_pages = {"A1": 0, "A2": 1, "A3": 2}

    for identifier, (_, page) in ids.items():
        index = _read(out, provider["index"][page])
        assert index["buildVersion"] == manifest["buildVersion"]
        assert index["encoding"] == "tuple-v1" and index["collectionId"] == "a"
        packed = next(item for item in index["objects"] if item[0] == identifier)
        row = dict(zip(workspace.INDEX_FIELDS, packed, strict=True))
        assert not row["places"] and row["time"] is None
        assert row["detail"] == detail_pages[identifier]
        detail = _read(out, provider["details"][row["detail"]])
        assert detail["buildVersion"] == manifest["buildVersion"]
        assert (
            detail["objects"][identifier]["sourceUrl"]
            == f"https://example.test/{identifier}"
        )

    paths = [
        *manifest["ids"].values(),
        *manifest["search"]["pages"],
        *manifest["search"]["terms"].values(),
        manifest["search"]["suggestions"],
        *provider["index"],
        *provider["details"],
        provider["candidates"],
        provider["proposalIndex"],
    ]
    original = {name: (out / name).read_bytes() for name in ["workspace.json", *paths]}
    for name in paths:
        assert Path(name).stem.endswith(f"-{sha256(original[name]).hexdigest()[:32]}")

    assert workspace.build(graph, out) == manifest
    assert {name: (out / name).read_bytes() for name in original} == original
    _write(graph, [*nodes, nodes[-1]])
    with pytest.raises(workspace.site.Refused, match="1 records failed"):
        workspace.build(graph, out)
    assert {name: (out / name).read_bytes() for name in original} == original
    assert _read(out, "workspace-errors.json") == [
        {"id": "A3", "error": "duplicate Kulturpool identifier"},
    ]


def test_search_uses_the_same_release_and_indexes_original_fields(
    tmp_path: Path,
) -> None:
    graph, nodes = _graph(tmp_path)
    record = nodes[-3]
    record["schema:name"] = "Die Krone"
    record["schema:identifier"] = "d3fe59b8-1ad7-4c10-9296-932bf77f60f3"
    source = tmp_path / "source.jsonl"
    _write(graph, nodes)
    _write(
        source,
        [
            {
                "id": record["schema:identifier"],
                "identifier": "Inv. 123",
                "title": ["Die Krone", "Kaiserkrone"],
                "subject": ["Goldschmiedekunst"],
                "description": ["Hier wird Kaiser Karl der Große in Wien erwähnt."],
                "creatorLifespans": [{"label": ["Münster, Anna"]}],
            },
            {"id": "A2"},
            {"id": "A3"},
        ],
    )
    out = tmp_path / "data"

    manifest = workspace.build(graph, out, source)
    search = manifest["search"]
    assert search["count"] == manifest["collections"][0]["count"] == 3
    page = _read(out, search["pages"][0])
    assert page["buildVersion"] == manifest["buildVersion"] and page["start"] == 0
    row = page["objects"][0]
    assert row == [
        record["schema:identifier"],
        "a",
        "Die Krone",
        ["undetermined"],
        None,
        None,
        ["Münster, Anna"],
        ["Goldschmiedekunst"],
        ["Hier wird Kaiser Karl der Große in Wien erwähnt."],
        ["Inv. 123"],
        False,
        False,
        ["Kaiserkrone"],
    ]
    for token in (
        row[0],
        "krone",
        "kaiserkrone",
        "munster",
        "goldschmiedekunst",
        "grosse",
        "karl der grosse",
        "wien",
        "123",
    ):
        shard = _read(out, search["terms"][workspace_search._bucket(token)])
        assert shard["buildVersion"] == manifest["buildVersion"]
        assert shard["terms"][token] == [0]
    direct = search["direct"]["wien"]
    assert direct["count"] == 1
    assert len(direct["pages"]) == 1
    direct_shard = _read(out, direct["pages"][0])
    assert direct_shard == {
        "buildVersion": manifest["buildVersion"],
        "term": "wien",
        "start": 0,
        "objects": [row],
    }
    assert "karl der grosse" in search["aliases"]["carolus magnus"]
    prefixes = _read(out, search["prefixes"][workspace_search._bucket("ka")])
    assert prefixes["buildVersion"] == manifest["buildVersion"]
    assert "kaiserkrone" in prefixes["words"]
    assert "karls des grossen" in search["aliases"]["carolus magnus"]
    suggestions = _read(out, search["suggestions"])
    assert suggestions["buildVersion"] == manifest["buildVersion"]
    assert {"Münster, Anna", "Kaiserkrone"} <= set(suggestions["labels"])
    details = _read(out, manifest["collections"][0]["details"][0])
    assert details["objects"][row[0]]["people"] == []


def test_source_records_are_checked_before_publishing(tmp_path: Path) -> None:
    graph, _ = _graph(tmp_path)
    source = tmp_path / "source.jsonl"
    _write(source, [{"id": "A2"}])
    out = tmp_path / "data"
    with pytest.raises(workspace.site.Refused, match="source order or ID disagrees"):
        workspace.build(graph, out, source)
    assert not (out / "workspace.json").exists()


def test_search_plot_counts_follow_default_place_and_time_evidence() -> None:
    place = {
        "id": "test-place",
        "role": "depicted",
        "status": "asserted",
        "identityStatus": "asserted",
        "lat": 47.07,
        "lon": 15.43,
    }
    time = {"start": 1900, "end": 1910, "status": "asserted"}
    row = {
        "id": "A1",
        "collectionId": "a",
        "title": None,
        "types": ["undetermined"],
        "places": [place],
        "time": time,
    }
    detail = {"people": [], "originalFields": {}}
    for fields, expected in (
        ({}, [True, True]),
        ({"time": None}, [True, False]),
        ({"time": {**time, "status": "proposed"}}, [True, False]),
        ({"places": [{**place, "identityStatus": "proposed"}]}, [False, False]),
        ({"places": [{**place, "role": "publication"}]}, [False, False]),
    ):
        projected = workspace_search.project({**row, **fields}, detail, None, None)
        assert projected[10:12] == expected


def test_coverage_denominator_requires_the_same_graph_and_provider_counts(
    tmp_path: Path,
) -> None:
    graph, _ = _graph(tmp_path)
    path = tmp_path / "bins.json"
    rows = [{"id": "a", "count": 3}]
    meta = {
        "source": str(graph),
        "stub": False,
        "records": 3,
        "providers": {"a": {"records": 3, "fullOpenRecords": 10}},
    }
    path.write_text(json.dumps({"meta": meta}), encoding="utf-8")
    assert workspace._coverage(path, graph, rows, False) == {
        "coverageScope": "open-sample",
        "fullOpenRecords": 10,
    }
    assert rows[0]["fullOpenRecords"] == 10
    meta["providers"]["a"]["records"] = 2
    path.write_text(json.dumps({"meta": meta}), encoding="utf-8")
    with pytest.raises(workspace.site.Refused, match="coverage index does not match"):
        workspace._coverage(path, graph, rows, False)


def test_candidate_and_profile_counts_group_distinct_objects() -> None:
    claim = {
        "id": "kp:place/graz",
        "label": "Graz",
        "status": "asserted",
        "identityStatus": "asserted",
        "origin": "institution",
        "review": False,
        "role": "depicted",
        "ref": "s1",
    }
    data = workspace.Collection()
    values = {"fields": ["place", "place"], "resolvedFields": ["place", "place"]}
    row = {
        "id": "A1",
        "types": ["photo", "print"],
        "places": [claim, {**claim, "ref": "s2"}],
        "people": [],
        "time": None,
    }
    data.candidates(row, values)
    data.candidates({**row, "id": "A2", "places": [claim]}, values)
    assert data.profile.present["place"] == 2
    assert data.profile.resolved["place"] == 2
    assert data.types == {"photo": 2, "print": 2}
    assert len(data.matches) == 1
    match = next(iter(data.matches.values()))
    assert match["count"] == 2
    assert len(match["claims"]) == 1
    assert match["claims"][0]["ref"] == "s1"
