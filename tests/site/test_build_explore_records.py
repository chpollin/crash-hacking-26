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


def test_full_open_totals_require_matching_open_s2_snapshot(tmp_path: Path) -> None:
    graph = tmp_path / "graph-s2.jsonl"
    nodes = list(site.nodes([GRAPH]))
    works = [node for node in nodes if "schema:CreativeWork" in site.types(node)]
    context = [node for node in nodes if "schema:CreativeWork" not in site.types(node)]
    graph.write_text(
        "\n".join(json.dumps(node) for node in context + works[:explore.S2_N]),
        encoding="utf-8",
    )
    index = site.build(graph, tmp_path, 10)
    meta = index["meta"]
    rights = sorted(explore.OPEN_RIGHTS)
    names = {slug: row["name"] for slug, row in meta["providers"].items()}
    records = [
        {
            "kp_id": node["schema:identifier"],
            "content": {
                "dataProvider": names[
                    node["schema:provider"].removeprefix("kp:collection/")
                ],
                "edmRights": f"https://{rights[0]}/",
            },
        }
        for node in works[:explore.S2_N]
    ]
    sample_path = tmp_path / "S2.jsonl"
    sample_path.write_text(
        "\n".join(json.dumps(row) for row in records), encoding="utf-8"
    )
    stats_path = tmp_path / "stats.json"
    stats = {
        "open_rights": rights,
        "open_records": len(works),
        "stages": {"S2": len(records), "S3": len(works)},
        "providers": {"Graz Museum": {"open": len(works), "records": len(works) + 1}},
    }
    stats_path.write_text(json.dumps(stats), encoding="utf-8")
    explore.build(graph, tmp_path, stats_path)
    index_path = tmp_path / "bins.json"
    published = index_path.read_bytes()
    providers = json.loads(published)["meta"]["providers"]
    assert providers["graz-museum"]["fullOpenRecords"] == len(works) > len(records)

    stats["selected_rights"] = "all"
    stats_path.write_text(json.dumps(stats), encoding="utf-8")
    with pytest.raises(site.Refused, match="expected stats from the OPEN sampler"):
        explore.build(graph, tmp_path, stats_path)
    del stats["selected_rights"]
    stats_path.write_text(json.dumps(stats), encoding="utf-8")
    sample_path.write_text(
        json.dumps({**records[0], "kp_id": "unrelated"}), encoding="utf-8"
    )
    with pytest.raises(site.Refused, match="graph does not match OPEN S2 record"):
        explore.build(graph, tmp_path, stats_path)
    assert index_path.read_bytes() == published

    explore.build(graph, tmp_path)
    providers = json.loads(index_path.read_bytes())["meta"]["providers"]
    assert all("fullOpenRecords" not in row for row in providers.values())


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
