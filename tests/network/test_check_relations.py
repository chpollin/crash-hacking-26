"""Check the merged record export even when there are no legitimate relations."""

import json
from pathlib import Path

import pytest
from check_relations import check


@pytest.mark.parametrize(
    ("graph_ids", "network_ids", "failures"),
    [
        (["a", "b"], ["b", "a"], {}),
        (["a", "b"], ["a"], {"records.jsonl missing graph record": 1}),
        (["a", "b"], ["a", "a", "b"], {"records.jsonl duplicate record": 1}),
        (["a", "a", "b"], ["a", "b"], {"graph duplicate record": 1}),
    ],
)
def test_merged_record_coverage(
    tmp_path: Path, graph_ids: list[str], network_ids: list[str], failures: dict[str, int]
) -> None:
    graph = tmp_path / "graph"
    graph.mkdir()
    network = tmp_path / "network"
    network.mkdir()
    for path, ids in (
        (graph / "records-0000.jsonld", graph_ids),
        (network / "records.jsonl", network_ids),
    ):
        path.write_text(
            "".join(
                json.dumps({"@id": f"kp:record/{record_id}"}) + "\n"
                for record_id in ids
            ),
            encoding="utf-8",
        )
    (graph / "entities.jsonld").touch()
    (network / "relations.jsonl").touch()

    assert check(graph, network) == {"relations": {}, "failures": failures}
