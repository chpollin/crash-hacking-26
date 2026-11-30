"""The runner's stage argument accepts the run order of knowledge/pipeline.md, Running."""

import argparse
import json

import pytest

from pipeline.run import STAGES, _stages


def test_stage_lists_of_the_run_order() -> None:
    assert _stages("normalise,places,time,reconcile,extract") == (
        "normalise",
        "places",
        "time",
        "reconcile",
        "extract",
    )
    assert _stages("normalise,places,time,reconcile,extract,build")[-1] == "build"
    assert _stages("build,report") == ("build", "report")
    assert _stages("all") == STAGES and "fixture" not in STAGES
    assert _stages("fixture") == ("fixture",)


def test_unknown_stage_is_refused() -> None:
    with pytest.raises(argparse.ArgumentTypeError, match="network"):
        _stages("build,network")


def test_stage7_swaps_every_graph_file_only_on_commit(tmp_path) -> None:
    from pipeline._common import write_json, write_jsonl
    from pipeline.build import _Shards

    graph = tmp_path / "S0"
    graph.mkdir()
    for name in ("records-0000.jsonld", "entities.jsonld", "relations.jsonld", "runs.jsonld", "summary.json"):
        (graph / name).write_text("old\n", encoding="utf-8")
    failed = _Shards(graph)
    failed.write({"@id": "kp:record/1"})
    write_jsonl(failed.tmp / "entities.jsonld", [{"@id": "kp:place/1"}])
    failed.discard()
    assert all(p.read_text(encoding="utf-8") == "old\n" for p in graph.iterdir())

    shards = _Shards(graph)
    shards.write({"@id": "kp:record/1"})
    write_jsonl(shards.tmp / "entities.jsonld", [{"@id": "kp:place/1"}])
    write_json(shards.tmp / "summary.json", {"records": 1})
    shards.commit()
    assert (graph / "entities.jsonld").read_text(encoding="utf-8") == '{"@id": "kp:place/1"}\n'
    assert json.loads((graph / "summary.json").read_text(encoding="utf-8")) == {"records": 1}
    assert (graph / "relations.jsonld").read_text(encoding="utf-8") == "old\n"  # not rewritten here
    assert not shards.tmp.exists()
