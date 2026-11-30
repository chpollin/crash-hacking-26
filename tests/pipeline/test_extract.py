"""Extract step: gazetteer, dry mode, verbatim verification, the client against a fake.

No test touches the network. The fake client stands in for the OpenAI SDK
object and returns a fixed answer. Records are real export lines from
tests/fixtures/pipeline/samples/S1-mini.jsonl (Graz Museum, Jüdisches Museum).
"""

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from pipeline import extract
from pipeline.normalise import canonical_record

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline" / "samples" / "S1-mini.jsonl"
SECRET = "sk-test-0123456789-do-not-leak"


def _record(institution: str) -> dict:
    for line in SAMPLES.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["institution_id"] == institution:
            return canonical_record(row, "2026-11-26T00:03:20+00:00")[0]
    raise AssertionError(institution)


@pytest.fixture
def record() -> dict:
    return _record("graz-museum")


def test_payload_drops_boilerplate(record: dict) -> None:
    payload = extract.payload_record(record)
    assert payload["description"].startswith("Die Aufnahme entstand im Dezember 1888")


def _names(*pairs: tuple[str, str]) -> tuple[dict, re.Pattern]:
    names = {name: (pid, None, "settlement") for name, pid in pairs}
    return names, extract.name_pattern(names)


def test_gazetteer_is_token_bounded_and_skips_boilerplate(record: dict) -> None:
    # "Graz" occurs only inside "Grazer", and only in the boilerplate sentence.
    names, pattern = _names(("Graz", "kp:place/gnd-4021912-4"), ("Neutorgasse", "kp:place/x"))
    found = [f for f in extract.gazetteer_match(record, names, pattern) if f["sourceField"] != "subject"]
    assert [f["verbatim"] for f in found] == ["Neutorgasse"]
    text = "\n".join(record["description"])
    begin, end = found[0]["span"]
    assert text[begin:end] == "Neutorgasse" and begin > len(extract.BOILERPLATE["graz-museum"])


def test_gazetteer_qualifier_must_co_occur(record: dict) -> None:
    names = {"Neutorgasse": ("kp:place/x", "Linz", "street")}
    assert extract.gazetteer_match(record, names, extract.name_pattern(names)) == []
    names = {"Neutorgasse": ("kp:place/x", "Graz", "street")}  # "Graz" is a spatial value of the record
    assert len(extract.gazetteer_match(record, names, extract.name_pattern(names))) == 1


def test_gazetteer_ignores_the_holding_institution_name() -> None:
    record = _record("juedisches-museum-der-stadt-wien")
    record = {**record, "description": ["Geschenk an das " + record["provider"] + "."]}
    names, pattern = _names(("Wien", "kp:place/gnd-4066009-6"))
    found = extract.gazetteer_match(record, names, pattern)
    assert [f["sourceField"] for f in found] == ["title"]  # "Palästina und Wien" in the title only


def test_stoplist_holds_common_words() -> None:
    assert {"Neubau", "Landstraße"} <= extract.STOPLIST


def test_dry_mode_plans_and_never_writes_key(record: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DHINFRA_API_KEY", SECRET)
    monkeypatch.setenv("DHINFRA_BASE_URL", "http://127.0.0.1:9/v1")
    report = extract.plan("S1-mini", [record], 10, tmp_path / "extract")
    assert report["mode"] == "dry" and report["requests"] == 1
    planned = list((tmp_path / "extract").glob("planned-*.jsonl"))
    row = json.loads(planned[0].read_text(encoding="utf-8"))
    assert row["temperature"] == 0 and row["seed"] == 0 and row["records"] == [record["id"]]
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert SECRET not in path.read_text(encoding="utf-8")
    assert SECRET not in json.dumps(report)


def test_verify_keeps_verbatim_and_rejects_others(record: dict) -> None:
    places = [
        {
            "verbatim": "Neutorgasse",
            "field": "description",
            "role": "depicted",
            "granularity": "street",
        },
        {
            "verbatim": "Neutorgaße",
            "field": "description",
            "role": "depicted",
            "granularity": "street",
        },
        {
            "verbatim": "Grazer Stadtbild",
            "field": "description",
            "role": "depicted",
            "granularity": "settlement",
        },
        {
            "verbatim": "Joanneumgarten",
            "field": "title",
            "role": "elsewhere",
            "granularity": "building",
        },
    ]
    kept, rejected = extract.verify_places(record, places, "kp:run/test")
    assert [k["verbatim"] for k in kept] == ["Neutorgasse"]
    assert [r["reason"] for r in rejected] == [
        "not-verbatim-in-field",
        "only-in-boilerplate",
        "unknown-role",
    ]


def test_verify_rejects_value_inside_a_word(record: dict) -> None:
    places = [
        {
            "verbatim": "Graz",
            "field": "description",
            "role": "depicted",
            "granularity": "settlement",
        }
    ]
    kept, rejected = extract.verify_places(record, places, "kp:run/test")
    assert not kept and rejected[0]["reason"] in {
        "not-token-bounded",
        "only-in-boilerplate",
    }


class FakeClient:
    """Stands in for openai.OpenAI; records the request and returns a fixed answer."""

    def __init__(self, answer: str) -> None:
        self.calls: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self._answer = answer

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self._answer))])


def test_process_batches_with_fake_client(record: dict, tmp_path: Path) -> None:
    places = [
        {
            "verbatim": "Joanneumgarten",
            "field": "title",
            "role": "depicted",
            "granularity": "building",
        },
        {
            "verbatim": "Wien",
            "field": "description",
            "role": "current",
            "granularity": "settlement",
        },
    ]
    answer = "```json\n" + json.dumps({"records": [{"id": record["id"], "places": places}]}) + "\n```"
    client = FakeClient(answer)
    result = extract.process_batches(client, "test-model", [record], 10, json_schema=True, out=tmp_path)
    assert client.calls[0]["temperature"] == 0 and client.calls[0]["seed"] == 0
    assert client.calls[0]["response_format"]["type"] == "json_schema"
    assert [k["verbatim"] for k in result["kept"]] == ["Joanneumgarten"]
    assert result["rejected"][0]["reason"] == "not-verbatim-in-field"
    assert result["run"]["kp:promptSha256"] == extract.PROMPT_SHA256
    # The answer is frozen: a replay without a client gives the same result.
    replay = extract.process_batches(None, "test-model", [record], 10, json_schema=True, out=tmp_path)
    assert replay["kept"] == result["kept"] and len(client.calls) == 1


def test_cache_key_includes_model(record: dict) -> None:
    assert extract.cache_key(record, "model-a") != extract.cache_key(record, "model-b")


def test_client_error_message_is_not_stored(record: dict, tmp_path: Path) -> None:
    class Leaky(Exception):
        status_code = 401

    def fail(**_kwargs):
        raise Leaky(f"401 for http://127.0.0.1:9/v1 with key {SECRET}")

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fail)))
    result = extract.process_batches(client, "test-model", [record], 10, json_schema=False, out=tmp_path)
    assert result["errors"] == [{"records": [record["id"]], "error": "Leaky", "status": 401}]
    assert SECRET not in json.dumps(result)


def test_gazetteer_reads_subject_labels(record: dict) -> None:
    # The Graz Museum subject "... (Graz)" names the settlement in its qualifier.
    names, pattern = _names(("Graz", "kp:place/gnd-4021912-4"))
    found = extract.gazetteer_match(record, names, pattern)
    assert [f["sourceField"] for f in found] == ["subject"]
