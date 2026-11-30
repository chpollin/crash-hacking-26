"""Explore companion records cover the aggregate-only part of the site fixture."""

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "site"))
import build_explore_records as explore
import build_site_data as site

GRAPH = Path(__file__).parent / "fixtures" / "graph-stub.jsonl"


def test_supplement_counts_without_replacing_model_pointer(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    tmp_path = tmp_path_factory.mktemp("xp")
    nodes = list(site.nodes([GRAPH]))
    date_only, place_only, neither, *_ = [
        node for node in nodes if "schema:CreativeWork" in site.types(node)
    ]
    date_only["kp:placedBy"] = None
    date_only["kp:timeSpan"].setdefault(
        "kp:original", str(date_only["kp:timeSpan"]["kp:begin"])
    )
    place_only["kp:timeSpan"] = None
    neither["kp:placedBy"] = neither["kp:timeSpan"] = None
    graph = tmp_path / "with-unmapped.jsonl"
    graph.write_text("\n".join(json.dumps(node) for node in nodes), encoding="utf-8")
    index = site.build(graph, tmp_path, 10)
    index_path = tmp_path / "bins.json"
    index["meta"]["modelRecords"] = "model-records.json"
    index_path.write_text(json.dumps(index), encoding="utf-8")
    bins = {path: path.read_bytes() for path in (tmp_path / "bins").glob("*.json")}
    mapped_ids = {
        row["id"] for content in bins.values() for row in json.loads(content)["records"]
    }

    counts = explore.build(graph, tmp_path)
    updated = json.loads(index_path.read_bytes())
    pointers = updated["meta"].pop("exploreRecords")
    assert updated == index
    assert counts == index["meta"]["composition"]

    rows = []
    for provider, relative in pointers.items():
        assert relative.startswith("explore-records/")
        payload = json.loads((tmp_path / relative).read_bytes())["records"]
        assert all(row["provider"] == provider for row in payload)
        rows.extend(payload)
    supplement_ids = {row["id"] for row in rows}
    placement = next(
        row["placement"] for row in rows if row["id"] == place_only["schema:identifier"]
    )
    statement = next(
        s
        for s in site.place_statements(place_only)
        if s["@id"] == place_only["kp:placedBy"]
    )
    assert placement["verbatim"] == statement["kp:verbatim"]
    assert placement["link"]["uri"] == place_only["kp:placementLink"]
    assert mapped_ids.isdisjoint(supplement_ids)
    assert len(supplement_ids) == len(rows)
    assert len(mapped_ids | supplement_ids) == index["meta"]["records"]
    assert Counter(
        (row["placement"] is not None, row["y"] is not None) for row in rows
    ) == {
        (False, True): counts["dateOnly"],
        (True, False): counts["placeOnly"],
        (False, False): counts["neither"],
    }
    assert all(
        row["url"] and row["kp"].endswith(row["id"]) and row["title"] for row in rows
    )
    assert (
        next(row for row in rows if row["y"] is not None)["timeOriginal"]
        == date_only["kp:timeSpan"]["kp:original"]
    )
    assert all(path.read_bytes() == content for path, content in bins.items())
    previous = index_path.read_bytes()
    explore.build(graph, tmp_path)
    assert index_path.read_bytes() == previous


def test_wrong_aggregate_refuses_without_publishing(tmp_path: Path) -> None:
    index = site.build(GRAPH, tmp_path, 10)
    index["meta"]["records"] += 1
    index_path = tmp_path / "bins.json"
    previous = json.dumps(index).encode("utf-8")
    index_path.write_bytes(previous)
    with pytest.raises(site.Refused, match="record composition"):
        explore.build(GRAPH, tmp_path)
    assert index_path.read_bytes() == previous
    assert not (tmp_path / "explore-records").exists()


def test_object_type_memberships_cover_each_record_once(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    tmp_path = tmp_path_factory.mktemp("types")
    nodes = list(site.nodes([GRAPH]))
    dated, date_only, place_only, neither, *_ = [
        node for node in nodes if "schema:CreativeWork" in site.types(node)
    ]
    dated.update(
        {
            "kp:edmType": "IMAGE",
            "kp:dcType": ["Fotografie", "Glasnegativ", "Fotografie"],
        }
    )
    date_only.update(
        {"kp:placedBy": None, "kp:edmType": "TEXT", "kp:dcType": ["Brief"]}
    )
    place_only.update(
        {"kp:timeSpan": None, "kp:edmType": None, "kp:dcType": ["Objekt"]}
    )
    neither.update({"kp:placedBy": None, "kp:timeSpan": None, "kp:edmType": "IMAGE"})
    graph = tmp_path / "typed.jsonl"
    graph.write_text("\n".join(json.dumps(node) for node in nodes), encoding="utf-8")
    index = site.build(graph, tmp_path, 10)
    assert "objectTypes" not in index["meta"]
    explore.build(graph, tmp_path)

    index_path = tmp_path / "bins.json"
    meta = json.loads(index_path.read_bytes())["meta"]
    sidecar = json.loads((tmp_path / meta["objectTypes"]).read_bytes())
    assert sidecar["version"] == 1
    rows = {row[0]: row for row in sidecar["rows"]}
    assert len(sidecar["rows"]) == len(rows) == meta["records"]
    mapped, date, place, missing = (
        rows[node["schema:identifier"]]
        for node in (dated, date_only, place_only, neither)
    )
    assert mapped[2] is not None and mapped[3] is not None
    assert mapped[8:10] == ["IMAGE", ["Fotografie", "Glasnegativ"]]
    assert date[2] is not None and date[3:8] == [None, None, None, None, 0]
    assert date[8:10] == ["TEXT", ["Brief"]]
    assert place[2:4] == [None, None] and place[4] is not None
    assert place[8:10] == [None, ["Objekt"]]
    assert missing[2:8] == [None, None, None, None, None, 0]
    assert missing[8:10] == ["IMAGE", []]
    detail = json.loads((tmp_path / f"bins/{mapped[3]}.json").read_bytes())["records"]
    record = next(row for row in detail if row["id"] == mapped[0])
    assert [record["edmType"], record["dcTypes"]] == mapped[8:10]
    for membership in (date, place, missing):
        slug = meta["providerOrder"][membership[1]]
        source = tmp_path / meta["exploreRecords"][slug]
        details = json.loads(source.read_bytes())["records"]
        record = next(row for row in details if row["id"] == membership[0])
        assert [record["edmType"], record["dcTypes"]] == membership[8:10]

    previous = index_path.read_bytes()
    explore.build(graph, tmp_path)
    assert index_path.read_bytes() == previous

    bin_path = tmp_path / f"bins/{mapped[3]}.json"
    stale = json.loads(bin_path.read_bytes())
    next(row for row in stale["records"] if row["id"] == mapped[0])["dcTypes"] = []
    bin_path.write_text(json.dumps(stale), encoding="utf-8")
    with pytest.raises(site.Refused, match="disagree with bin details"):
        explore.build(graph, tmp_path)
    assert index_path.read_bytes() == previous
