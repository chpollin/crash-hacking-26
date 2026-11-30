"""The static model companion preserves primary and review dispositions."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "site"))
import build_model_records as model_records
from build_site_data import Refused

RUN = "kp:run/frozen-example"
MODEL = "example-model"


def _jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


@pytest.fixture
def inputs(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Two minimal records exercise an undated withholding and a primary time."""
    pilot = tmp_path / "pilot"
    pilot.mkdir()
    sample = [
        {"record": uid, "fields": {"title": ["Calendar 1965"]}}
        for uid in ("no-year", "year")
    ]
    _jsonl(pilot / "sample.jsonl", sample)
    items = [
        {
            "itemId": uid,
            "record": uid,
            "kind": "time",
            "role": "creation",
            "concerns": "object",
            "sourceField": "title",
            "span": [9, 13],
            "verbatim": "1965",
            "producer": f"llm:{MODEL}",
            "run": RUN,
            "status": "proposal",
            "edtf": "1965",
            "begin": 1965,
            "end": 1965,
        }
        for uid in ("no-year", "year")
    ]
    (pilot / "run.json").write_text(
        json.dumps(
            {
                "model": MODEL,
                "runId": "frozen-example",
                "items": items,
                "records": 2,
                "requests": [
                    {"private": "request details outside the public export schema"}
                ],
            }
        ),
        encoding="utf-8",
    )
    (pilot / "review.json").write_text(
        json.dumps([{"itemId": "no-year", "reason": "Title names the coverage year."}]),
        encoding="utf-8",
    )
    time = {
        "kp:begin": 1965,
        "kp:end": 1965,
        "kp:run": RUN,
        "kp:origin": "llm-agent",
        "kp:span": [9, 13],
        "kp:original": "1965",
        "kp:sourceField": "title",
        "kp:timeRole": "creation",
        "kp:concerns": "object",
    }
    graph = tmp_path / "graph.jsonl"
    nodes = [{"@id": RUN, "@type": "prov:Activity", "kp:model": MODEL}]
    nodes += [
        {
            "@id": f"kp:record/{uid}",
            "@type": "schema:CreativeWork",
            "schema:identifier": uid,
            "schema:name": "Calendar 1965",
            "schema:provider": "kp:collection/provider",
            "kp:statements": [],
            "schema:url": f"https://example.org/{uid}",
            "kp:objectRightsUri": "https://creativecommons.org/licenses/by/4.0/",
            "kp:metadataRights": "https://creativecommons.org/publicdomain/zero/1.0/",
            "kp:timeSpan": primary,
        }
        for uid, primary in (("no-year", None), ("year", time))
    ]
    _jsonl(graph, nodes)
    out = tmp_path / "site"
    out.mkdir()
    (out / "bins.json").write_text('{"meta":{"records":2},"bins":[]}', encoding="utf-8")
    return graph, pilot, out


def test_write_keeps_cube_counts_and_redacts_run_internals(
    inputs: tuple[Path, Path, Path],
) -> None:
    graph, pilot, out = inputs
    result = model_records.build(graph, pilot, out)
    withheld, primary = result["records"]
    assert withheld["y"] is None and withheld["placement"] is None
    assert withheld["modelEvidence"][0]["disposition"] == "withheld"
    assert (
        withheld["modelEvidence"][0]["reviewReason"] == "Title names the coverage year."
    )
    assert primary["y"] == 1965 and primary["timeEvidence"]["model"] == MODEL
    assert primary["modelEvidence"][0]["disposition"] == "primary"
    assert json.loads((out / "bins.json").read_bytes()) == {
        "meta": {"records": 2, "modelRecords": model_records.FILENAME},
        "bins": [],
    }
    payload = out / model_records.FILENAME
    previous = payload.read_bytes()
    assert b"requests" not in previous and b"private" not in previous
    model_records.build(graph, pilot, out)
    assert payload.read_bytes() == previous


def test_mismatched_frozen_span_leaves_index_untouched(
    inputs: tuple[Path, Path, Path],
) -> None:
    graph, pilot, out = inputs
    run_path = pilot / "run.json"
    run = json.loads(run_path.read_bytes())
    run["items"][0]["span"] = [8, 12]
    run_path.write_text(json.dumps(run), encoding="utf-8")
    index = out / "bins.json"
    previous = index.read_bytes()
    with pytest.raises(Refused, match="does not quote"):
        model_records.build(graph, pilot, out)
    assert index.read_bytes() == previous
    assert not (out / model_records.FILENAME).exists()


def test_two_runs_preserve_a_withheld_place(inputs: tuple[Path, Path, Path]) -> None:
    graph, pilot, out = inputs
    extension = pilot.with_name("extension")
    extension.mkdir()
    run_id = "kp:run/frozen-extension"
    uid = "portrait"
    item = {
        "itemId": uid,
        "record": uid,
        "kind": "place",
        "role": "kp:depictedPlace",
        "concerns": "depicted_object",
        "sourceField": "title",
        "span": [21, 28],
        "verbatim": "Venedig",
        "producer": f"llm:{MODEL}",
        "run": run_id,
        "status": "proposal",
    }
    title = "Rosa in Eine Nacht Venedig"
    item["span"] = [title.index("Venedig"), len(title)]
    _jsonl(extension / "sample.jsonl", [{"record": uid, "fields": {"title": [title]}}])
    (extension / "run.json").write_text(
        json.dumps(
            {"model": MODEL, "runId": "frozen-extension", "items": [item], "records": 1}
        ),
        encoding="utf-8",
    )
    (extension / "review.json").write_text(
        json.dumps([{"itemId": uid, "reason": "The title quotes the operetta."}]),
        encoding="utf-8",
    )
    nodes = [json.loads(line) for line in graph.read_bytes().splitlines()]
    nodes.extend(
        [
            {"@id": run_id, "@type": "prov:Activity", "kp:model": MODEL},
            {
                **nodes[1],
                "@id": f"kp:record/{uid}",
                "schema:identifier": uid,
                "schema:name": title,
            },
        ]
    )
    _jsonl(graph, nodes)

    result = model_records.build(graph, (pilot, extension), out)
    assert result["runs"] == [
        {"run": RUN, "model": MODEL},
        {"run": run_id, "model": MODEL},
    ]
    assert [record["id"] for record in result["records"]] == ["no-year", "year", uid]
    assert result["records"][-1]["modelEvidence"][0]["disposition"] == "withheld"
    assert result["records"][-1]["placement"] is None

    with pytest.raises(Refused, match="appears more than once"):
        model_records.build(graph, (pilot, pilot), out)
