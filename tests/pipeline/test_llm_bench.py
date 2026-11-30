"""Benchmark P1+2: verbatim check, EDTF by rule, judge design and the offline replay of the committed runs."""

from __future__ import annotations

import json

import pytest

from pipeline import _common, extract
from pipeline import llm_bench as bench
from pipeline._common import read_jsonl, write_json, write_jsonl
from pipeline.extract import BOILERPLATE

RUNS = bench.FIXTURE / "runs"
PILOT = _common.REPO / "pipeline" / "frozen" / "deepseek-s2-pilot"


def test_frozen_s2_replay_rejects_source_and_claim_drift(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = list(read_jsonl(PILOT / "sample.jsonl"))
    monkeypatch.setattr(bench, "draw_sample", lambda sample: rows)
    _, runs = extract.llm_runs("S2", replay=PILOT)
    assert len(rows) == 5
    assert len(runs[extract.LLM_MODEL]["items"]) == 24

    with pytest.raises(ValueError, match="belongs to S2-demo, expected S1"):
        extract.llm_runs("S1", replay=PILOT)

    rows[0]["contentHash"] = "different-source-hash"
    with pytest.raises(ValueError, match="frozen sample rows differ"):
        extract.llm_runs("S2", replay=PILOT)
    rows = list(read_jsonl(PILOT / "sample.jsonl"))

    run = runs[extract.LLM_MODEL]
    run["items"][0]["verbatim"] = "different-claim"
    monkeypatch.setattr(bench, "assemble_run", lambda *args: run)
    with pytest.raises(ValueError, match="cached answers differ"):
        extract.llm_runs("S2", replay=PILOT)


def _row(fields: dict, slug: str = "test") -> dict:
    return {"record": "rec-1", "caseGroup": "P1+P2", "providerSlug": slug, "contentHash": "h",
            "fields": {k: v if isinstance(v, list) else [v] for k, v in fields.items() if k != "id"}}  # fmt: skip


def test_fewshot_verbatims_are_spans_of_their_example():
    for example, values in bench.FEWSHOT:
        row = _row(example)
        for value in values:
            _, reason = bench.check_span(row, value["field"], value["verbatim"])
            assert reason is None, (example["id"], value["verbatim"], reason)
            roles = bench.PLACE_ROLES if value["kind"] == "place" else bench.TIME_ROLES
            assert value["role"] in roles and value["concerns"] in bench.CONCERNS


def test_check_span_reasons():
    row = _row({"title": ["Ansicht von Wiener Neustadt", "Graz"], "description": ["Wienerwald bei Baden"]})
    assert bench.check_span(row, "title", "Graz") == ([28, 32], None)
    assert bench.check_span(row, "title", "Wiener Neustadt") == ([12, 27], None)
    assert bench.check_span(row, "description", "Wien")[1] == "not-token-bounded"
    assert bench.check_span(row, "title", "Neustadt\nGraz")[1] == "crosses-list-item"
    assert bench.check_span(row, "title", "Linz")[1] == "not-verbatim-in-field"
    assert bench.check_span(row, "spatial", "Graz")[1] == "unknown-field"
    graz = _row({"description": [BOILERPLATE["graz-museum"] + " Grazer Stadtbild"]}, "graz-museum")
    assert bench.check_span(graz, "description", "Grazer Stadtbild")[1] is None


def test_verify_keeps_spans_and_converts_times_by_rule():
    row = _row({"title": "Porträt aus Prag", "created": "um 1900", "date": "Hallstattzeit"})
    values = [
        {"kind": "place", "verbatim": "Prag", "field": "title", "concerns": "person", "role": "kp:place", "granularity": "settlement", "name": "Prag"},
        {"kind": "time", "verbatim": "um 1900", "field": "created", "concerns": "object", "role": "creation"},
        {"kind": "time", "verbatim": "Hallstattzeit", "field": "date", "concerns": "object", "role": "creation"},
        {"kind": "time", "verbatim": "um 1900", "field": "created", "concerns": "object", "role": "creation"},
        {"kind": "place", "verbatim": "Praha", "field": "title", "concerns": "object", "role": "kp:place"},
        {"kind": "place", "verbatim": "Prag", "field": "title", "concerns": "object", "role": "creation"},
        {"kind": "time", "verbatim": "1900", "field": "created", "concerns": "owner", "role": "creation"},
        "not a value",
    ]  # fmt: skip
    items, rejected = bench.verify(row, values, "llm:m", "kp:run/x")
    assert [i["verbatim"] for i in items] == ["Prag", "um 1900", "Hallstattzeit"]
    assert items[0]["span"] == [12, 16] and items[0]["status"] == "proposal"
    assert items[1]["edtf"] == "1900~" and items[1]["edtfRule"] == "rule:date-approximate"
    assert items[2]["edtf"] is None and items[2]["edtfReason"] == "period-name"
    assert [r["reason"] for r in rejected] == [
        "duplicate",
        "not-verbatim-in-field",
        "unknown-role",
        "unknown-concerns",
        "not-an-object",
    ]


def test_cohen_kappa():
    assert bench.cohen_kappa([("supported", "supported"), ("unsupported", "unsupported")]) == 1.0
    assert bench.cohen_kappa([("supported", "unsupported"), ("unsupported", "supported")]) == -1.0
    assert bench.cohen_kappa([]) is None


@pytest.mark.parametrize("field", [[], {}], ids=["array", "object"])
def test_verify_rejects_non_string_field_and_keeps_next_value(field: list | dict) -> None:
    row = _row({"title": "Graz"})
    good = {"kind": "place", "field": "title", "verbatim": "Graz", "role": "kp:place", "concerns": "object"}
    bad = {**good, "field": field}

    items, rejected = bench.verify(row, [bad, good], "llm:m", "kp:run/x")

    assert [item["sourceField"] for item in items] == ["title"]
    assert rejected == [{"record": "rec-1", "value": bad, "reason": "unknown-field"}]


def test_judges_are_other_model_or_both():
    a, b = bench.MODELS
    row = _row({"title": "Graz Wien Linz"})
    item = {
        "record": "rec-1",
        "caseGroup": "P1+P2",
        "kind": "place",
        "sourceField": "title",
        "concerns": "object",
        "role": "kp:place",
    }
    graz, wien, linz = ({**item, "verbatim": v} for v in ("Graz", "Wien", "Linz"))
    for i in (graz, wien, linz):
        i["itemId"] = bench.item_id(i)
    runs = {a: {"items": [graz, wien]}, b: {"items": [graz]}}
    rule = {**linz, "producer": "rule:gazetteer-text"}
    chosen = {c["item"]["verbatim"]: c for c in bench.judge_assignments(runs, [row], [rule], 100, 100)}
    # A value both models produced has no independent judge: it is not drawn, only counted.
    assert "Graz" not in chosen and list(bench.identical_claims(runs)) == [graz["itemId"]]
    assert chosen["Wien"]["judges"] == [b]
    for claim in chosen.values():
        assert not set(claim["judges"]) & set(claim["producers"])
    assert chosen["Linz"]["judges"] == [a, b] and chosen["Linz"]["origin"] == "rule"


@pytest.fixture(scope="module")
def replay(tmp_path_factory):
    out = tmp_path_factory.mktemp("bench")
    rows = list(read_jsonl(RUNS / "sample.jsonl"))
    rules = list(read_jsonl(RUNS / "rules.jsonl"))
    judged = [
        i for p in (RUNS / "judgements").glob("*.json") for i in json.loads(p.read_text(encoding="utf-8"))["items"]
    ]
    result = bench.build("S1", rows, RUNS / "cache", out, out / "judgements", None, 10_000, 10_000,
                         only_items={i["itemId"] for i in judged}, rules=rules)  # fmt: skip
    return out, result


def test_offline_replay_sends_nothing_and_matches_committed_runs(replay):
    out, result = replay
    assert result["sentThisCall"] == 0 and result["errors"] == []
    index = json.loads((RUNS / "index.json").read_text(encoding="utf-8"))
    assert len(index["runs"]) == 2 and len(index["comparisons"]) == 1
    for entry in index["runs"]:
        committed = json.loads((RUNS / entry["file"]).read_text(encoding="utf-8"))
        rebuilt = json.loads((out / entry["file"]).read_text(encoding="utf-8"))
        assert rebuilt == committed
        assert committed["promptSha256"] == bench.PROMPT_SHA256, "prompt changed: regenerate the fixture"
    for relative_path in [index["rules"], *(entry["judgements"] for entry in index["runs"])]:
        committed_j = json.loads((RUNS / relative_path).read_text(encoding="utf-8"))
        assert json.loads((out / relative_path).read_text(encoding="utf-8")) == committed_j
    assert json.loads((out / "index.json").read_text(encoding="utf-8")) == index


def test_stage_five_replays_the_frozen_s1_time_span(tmp_path, monkeypatch) -> None:
    row = next(read_jsonl(RUNS / "sample.jsonl"))
    record_id = row["record"]
    out = tmp_path / "S1"
    out.mkdir()
    monkeypatch.setattr(_common, "OUT", tmp_path)
    # Use the committed pool row and mark it already placed so this case needs no authority lookup.
    monkeypatch.setattr(bench, "draw_sample", lambda sample: [row])
    write_json(out / "resolution.json", {"test-place": {"isPlace": True, "hasGeo": True}})
    write_jsonl(
        out / "mentions.jsonl",
        [{"id": record_id, "mentions": [{"predicate": "kp:place", "placeKey": "test-place"}]}],
    )
    write_jsonl(out / "records.jsonl", [{"id": record_id, **row["fields"]}])
    write_jsonl(out / "timespans.jsonl", [{"id": record_id, "creation": None, "spans": []}])
    write_jsonl(out / "entities.jsonl", [])
    write_jsonl(out / "places.jsonl", [])

    extract.run("S1", offline=True, llm_cache=RUNS / "cache")

    (result,) = read_jsonl(out / "extract" / "llm-times.jsonl")
    assert result["recordId"] == "aeaa6ee1-66a1-4a94-8383-53c9d88222f7"
    primary = result["primary"]
    assert primary["kp:original"] == "2004"
    assert primary["kp:producer"] == "llm:deepseek-v4.1-flash"
    assert primary["kp:run"] == "kp:run/p12-v1-deepseek-v4.1-flash-S1-f8c434af"
    assert any(
        run["@id"] == primary["kp:run"] and run["kp:producer"] == primary["kp:producer"]
        for run in read_jsonl(out / "runs.jsonl")
    )


def test_committed_runs_hold_only_verbatim_proposals():
    rows = {r["record"]: r for r in read_jsonl(RUNS / "sample.jsonl")}
    index = json.loads((RUNS / "index.json").read_text(encoding="utf-8"))
    for entry in index["runs"]:
        run = json.loads((RUNS / entry["file"]).read_text(encoding="utf-8"))
        assert run["items"], entry["file"]
        for item in run["items"]:
            assert item["status"] == "proposal" and "latitude" not in json.dumps(item)
            text = bench.field_text(rows[item["record"]]["fields"][item["sourceField"]])
            begin, end = item["span"]
            assert text[begin:end] == item["verbatim"]
        judgements = json.loads((RUNS / entry["judgements"]).read_text(encoding="utf-8"))
        for judged in judgements["items"]:
            assert entry["model"] in judged["producers"]
            for verdict in judged["verdicts"]:
                assert verdict["label"] == "LLM judgement" and verdict["verdict"] in (*bench.VERDICTS, None)
