"""Extract step: dry mode, verbatim verification, the client against a fake.

No test touches the network. The fake client stands in for the OpenAI SDK
object and returns a fixed answer; the record is Graz Museum FOT-00083.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from pipeline import extract
from pipeline.normalise import canonical_record

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline"
SECRET = "sk-test-0123456789-do-not-leak"


@pytest.fixture
def record() -> dict:
    raw = json.loads((FIXTURES / "records" / "FOT-00083.json").read_text(encoding="utf-8"))
    rec, _ = canonical_record(raw["search"], raw["object"]["metadata"]["aggregatedCHO"], raw["retrieved"])
    return rec


def test_payload_drops_boilerplate(record: dict) -> None:
    payload = extract.payload_record(record)
    assert payload["description"].startswith("Die Aufnahme entstand im Juni 1883")


@pytest.mark.parametrize("with_base_url", [False, True])
def test_dry_mode_plans_and_never_writes_key(
    record: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, with_base_url: bool
) -> None:
    monkeypatch.setenv("DHINFRA_API_KEY", SECRET)
    if with_base_url:
        monkeypatch.setenv("DHINFRA_BASE_URL", "http://127.0.0.1:9/v1")
    else:
        monkeypatch.delenv("DHINFRA_BASE_URL", raising=False)
    records_dir = tmp_path / "records"
    records_dir.mkdir()
    (records_dir / "graz-museum.jsonl").write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    monkeypatch.setattr(extract, "OUT", tmp_path)
    monkeypatch.setattr(extract, "EXTRACT_OUT", tmp_path / "extract")

    report = extract.extract("graz-museum", batch_size=10, dry_run=with_base_url)
    assert report["mode"] == "dry" and report["requests"] == 1
    planned = list((tmp_path / "extract").glob("planned-*.jsonl"))
    assert len(planned) == 1
    row = json.loads(planned[0].read_text(encoding="utf-8"))
    assert row["temperature"] == 0 and row["seed"] == 0 and row["records"] == [record["id"]]
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert SECRET not in path.read_text(encoding="utf-8")
    assert SECRET not in json.dumps(report)


def test_verify_keeps_verbatim_and_rejects_others(record: dict) -> None:
    places = [
        {"verbatim": "Schlossberg", "field": "description", "role": "depicted", "granularity": "district"},
        {"verbatim": "Schloßberg", "field": "description", "role": "depicted", "granularity": "district"},
        {"verbatim": "Grazer Stadtbild", "field": "description", "role": "depicted", "granularity": "settlement"},
        {"verbatim": "Albrechtsbrücke", "field": "title", "role": "elsewhere", "granularity": "building"},
    ]
    kept, rejected = extract.verify_places(record, places, "kp:run/test")
    text = "\n".join(record["description"])
    assert [k["verbatim"] for k in kept] == ["Schlossberg"]
    begin, end = kept[0]["span"]
    assert text[begin:end] == "Schlossberg" and begin > len(extract.BOILERPLATE["graz-museum"])
    assert [r["reason"] for r in rejected] == ["not-verbatim-in-field", "only-in-boilerplate", "unknown-role"]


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
    answer = (
        "```json\n"
        + json.dumps(
            {
                "records": [
                    {
                        "id": record["id"],
                        "places": [
                            {
                                "verbatim": "Albrechtsbrücke",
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
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        )
        + "\n```"
    )
    client = FakeClient(answer)
    result = extract.process_batches(client, "test-model", [record], 10, json_schema=True, out=tmp_path)
    assert client.calls[0]["temperature"] == 0 and client.calls[0]["seed"] == 0
    assert client.calls[0]["response_format"]["type"] == "json_schema"
    assert [k["verbatim"] for k in result["kept"]] == ["Albrechtsbrücke"]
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


def test_verify_rejects_value_inside_a_word(record: dict) -> None:
    # "Graz" occurs in the description only inside "Grazer".
    places = [{"verbatim": "Graz", "field": "description", "role": "depicted", "granularity": "settlement"}]
    kept, rejected = extract.verify_places(record, places, "kp:run/test")
    assert not kept and rejected[0]["reason"] in {"not-token-bounded", "only-in-boilerplate"}


def test_build_fails_on_statement_without_run_node(
    record: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pipeline import build

    monkeypatch.setattr(build, "OUT", tmp_path)
    (tmp_path / "records").mkdir()
    (tmp_path / "records" / "graz-museum.jsonl").write_text(
        json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (tmp_path / "resolution-graz-museum.json").write_text("{}", encoding="utf-8")
    (tmp_path / "entities-graz-museum.jsonl").write_text("", encoding="utf-8")
    kept, _ = extract.verify_places(
        record,
        [{"verbatim": "Schlossberg", "field": "description", "role": "depicted", "granularity": "district"}],
        "kp:run/missing",
    )
    (tmp_path / "extract").mkdir()
    (tmp_path / "extract" / "graz-museum.jsonl").write_text(
        json.dumps(kept[0], ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with pytest.raises(SystemExit, match="run without a run node"):
        build.build("graz-museum")
