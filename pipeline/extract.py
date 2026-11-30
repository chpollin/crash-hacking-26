"""LLM place extraction from title and description, as verbatim-checked proposals.

Input: `data/spacetime/records/<source>.jsonl`. Records with a non-empty title
or description go in batches of N (default 10) as compact field JSON
`{"id", "title", "description"}` to an OpenAI-compatible chat API on the
DHinfra cluster. The model returns places as exact substrings with field,
role (depicted|creation|current|unassigned) and a granularity guess. Roles
stay data; no display rule is encoded here (knowledge/plan.md).

Dry mode (no `DHINFRA_BASE_URL`/`DHINFRA_API_KEY`, or `--dry-run`) writes the
planned requests to `data/spacetime/extract/planned-<run>.jsonl` and an
estimate of characters per record; chars/4 is reported as a rough token
proxy, not a measurement.

Live mode (not exercised in this repository yet) calls the API with
temperature 0 and seed 0, the model from `DHINFRA_MODEL`, a JSON schema
response format when `DHINFRA_JSON_SCHEMA=1`, freezes each record's answer in
`data/spacetime/extract/cache/<key>.json` keyed by record id, contentHash and
prompt hash, writes a run node, and keeps only values that occur verbatim in
the named field. The span is computed by code: first occurrence after a
provider's boilerplate sentence (the Graz Museum descriptions all open with
the same sentence about Leopold Bude, knowledge/data.md), else first
occurrence. Rejections are logged with their reason.

The key is read from the environment, handed to the client constructor and
never written, printed or logged (CLAUDE.md, Rules).
"""

from __future__ import annotations

import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

from pipeline._common import OUT, canonical_json, read_jsonl, sha256_text, write_json, write_jsonl
from schema.producers import field_text

EXTRACT_OUT = OUT / "extract"
FIELDS = ("title", "description")
ROLES = ("depicted", "creation", "current", "unassigned")
GRANULARITY_GUESSES = ("country", "region", "settlement", "district", "street", "building", "address")
ROLE_PREDICATE = {
    "depicted": "kp:depictedPlace",
    "creation": "kp:creationPlace",
    "current": "kp:currentPlace",
    "unassigned": "kp:place",
}
BOILERPLATE = {
    "graz-museum": (
        "Leopold Bude dokumentierte in den letzten beiden Jahrzehnten des 19. Jahrhunderts "
        "fotografisch die Veränderungen im Grazer Stadtbild."
    ),
}

SYSTEM_PROMPT = """You extract place names from cultural heritage records.
Input: a JSON list of records with "id", "title" and "description" (German text).
For every place a record names (country, region, settlement, district, street, square, building, address), return:
- "verbatim": the place name copied character for character from the field, an exact substring, no normalisation, no added words;
- "field": "title" or "description", the field the substring occurs in;
- "role": "depicted" if the object shows the place, "creation" if the object was made there, "current" if the object is kept there, "unassigned" if the text does not say;
- "granularity": one of country, region, settlement, district, street, building, address.
Return only places the text names. Do not infer places, do not add coordinates, do not translate.
Answer with JSON only: {"records": [{"id": "...", "places": [...]}]}."""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "records": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "places": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "verbatim": {"type": "string"},
                                "field": {"enum": list(FIELDS)},
                                "role": {"enum": list(ROLES)},
                                "granularity": {"enum": list(GRANULARITY_GUESSES)},
                            },
                            "required": ["verbatim", "field", "role", "granularity"],
                        },
                    },
                },
                "required": ["id", "places"],
            },
        }
    },
    "required": ["records"],
}
PROMPT_SHA256 = sha256_text(SYSTEM_PROMPT + canonical_json(RESPONSE_SCHEMA))


def boilerplate_end(text: str, provider_slug: str) -> int:
    """Offset where the record-specific text begins (0 without boilerplate)."""
    sentence = BOILERPLATE.get(provider_slug)
    if sentence and text.startswith(sentence):
        return len(sentence)
    return 0


def payload_record(record: dict) -> dict:
    """Compact field JSON for the model; the boilerplate sentence is left out."""
    description = field_text(record["description"])
    start = boilerplate_end(description, record["providerSlug"])
    return {"id": record["id"], "title": field_text(record["title"]), "description": description[start:].strip()}


def cache_key(record: dict, model: str | None) -> str:
    """Frozen-answer key: record id, contentHash, prompt hash and model id."""
    return sha256_text(f"{record['id']}|{record['contentHash']}|{PROMPT_SHA256}|{model or 'unset'}")


def selected(records: list[dict]) -> list[dict]:
    return [r for r in records if field_text(r["title"]).strip() or field_text(r["description"]).strip()]


def batches(records: list[dict], size: int) -> list[list[dict]]:
    return [records[i : i + size] for i in range(0, len(records), size)]


def messages_for(batch: list[dict]) -> list[dict]:
    user = json.dumps([payload_record(r) for r in batch], ensure_ascii=False, separators=(",", ":"))
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def credentials_present() -> bool:
    return bool(os.environ.get("DHINFRA_BASE_URL")) and bool(os.environ.get("DHINFRA_API_KEY"))


def plan(source: str, records: list[dict], batch_size: int, out: Path = EXTRACT_OUT) -> dict:
    """Write the planned requests of a dry run and return the estimate."""
    run_id = f"{source}-{PROMPT_SHA256[:12]}"
    rows, payload_chars = [], []
    model = os.environ.get("DHINFRA_MODEL")
    for n, batch in enumerate(batches(records, batch_size)):
        messages = messages_for(batch)
        payload_chars.extend(len(json.dumps(payload_record(r), ensure_ascii=False)) for r in batch)
        rows.append(
            {
                "run": run_id,
                "batch": n,
                "model": model,
                "temperature": 0,
                "seed": 0,
                "promptSha256": PROMPT_SHA256,
                "records": [r["id"] for r in batch],
                "cacheKeys": [cache_key(r, model) for r in batch],
                "messages": messages,
            }
        )
    path = out / f"planned-{run_id}.jsonl"
    write_jsonl(path, rows)
    per_record = sum(payload_chars) / len(payload_chars) if payload_chars else 0.0
    return {
        "mode": "dry",
        "run": run_id,
        "records": len(records),
        "requests": len(rows),
        "batchSize": batch_size,
        "userCharsPerRecord": round(per_record, 1),
        "systemPromptChars": len(SYSTEM_PROMPT),
        "roughTokensPerRecordCharsDiv4": round((per_record + len(SYSTEM_PROMPT) / batch_size) / 4, 1),
        "planned": path.as_posix(),
    }


def token_bounded_find(text: str, value: str, start: int) -> int:
    """First occurrence at or after start whose neighbours are not letters or
    digits, the same boundary `validate_statement` demands; -1 if none."""
    at = text.find(value, start)
    while at >= 0:
        end = at + len(value)
        if (at == 0 or not text[at - 1].isalnum()) and (end == len(text) or not text[end].isalnum()):
            return at
        at = text.find(value, at + 1)
    return -1


def parse_answer(raw: str) -> dict:
    """The JSON object in a model answer, with Markdown fences stripped."""
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip())
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("answer holds no JSON object")
    return json.loads(text[start : end + 1])


def verify_places(record: dict, places: list, run: str) -> tuple[list[dict], list[dict]]:
    """Keep model values that occur verbatim in their field; span by code."""
    kept, rejected = [], []
    for place in places if isinstance(places, list) else []:
        reason = None
        if not isinstance(place, dict):
            reason = "not-an-object"
        else:
            verbatim, field = place.get("verbatim"), place.get("field")
            if not isinstance(verbatim, str) or not verbatim.strip():
                reason = "empty-verbatim"
            elif field not in FIELDS:
                reason = "unknown-field"
            elif place.get("role") not in ROLES:
                reason = "unknown-role"
            elif "\ufffd" in verbatim or "Ã" in verbatim:
                reason = "mojibake"
        if reason is None:
            text = field_text(record[field])
            start = boilerplate_end(text, record["providerSlug"]) if field == "description" else 0
            at = token_bounded_find(text, verbatim, start)
            if "\n" in verbatim:
                reason = "crosses-list-item"
            elif at < 0:
                if verbatim not in text:
                    reason = "not-verbatim-in-field"
                elif verbatim not in text[start:]:
                    reason = "only-in-boilerplate"
                else:
                    reason = "not-token-bounded"
        if reason:
            rejected.append({"recordId": record["id"], "value": place, "reason": reason, "run": run})
            continue
        guess = place.get("granularity")
        kept.append(
            {
                "recordId": record["id"],
                "verbatim": verbatim,
                "sourceField": field,
                "span": [at, at + len(verbatim)],
                "role": place["role"],
                "granularityGuess": guess if guess in GRANULARITY_GUESSES else None,
                "run": run,
            }
        )
    return kept, rejected


def call_batch(client, model: str, batch: list[dict], json_schema: bool) -> str:
    """One chat request; the raw answer text is returned unparsed."""
    kwargs = {"model": model, "messages": messages_for(batch), "temperature": 0, "seed": 0}
    if json_schema:
        kwargs["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "places", "schema": RESPONSE_SCHEMA},
        }
    response = client.chat.completions.create(**kwargs)
    return response.choices[0].message.content or ""


def process_batches(
    client, model: str, records: list[dict], batch_size: int, json_schema: bool, out: Path = EXTRACT_OUT
) -> dict:
    """Run or replay every batch, freeze answers per record, verify values."""
    started = datetime.now(UTC).isoformat(timespec="seconds")
    run_id = f"dhinfra-{sha256_text(model + PROMPT_SHA256)[:12]}"
    cache_dir = out / "cache"
    kept, rejected, errors = [], [], []
    for batch in batches(records, batch_size):
        todo = [r for r in batch if not (cache_dir / f"{cache_key(r, model)}.json").exists()]
        if todo and client is not None:
            try:
                raw = call_batch(client, model, todo, json_schema)
                answer = parse_answer(raw)
            except Exception as exc:  # foreign call: skip-and-log, never abort the run
                # Only the class name and an HTTP status: an SDK message can quote
                # the base URL or request headers, which must never reach a file.
                errors.append(
                    {
                        "records": [r["id"] for r in todo],
                        "error": type(exc).__name__,
                        "status": getattr(exc, "status_code", None),
                    }
                )
                continue
            by_id = {item.get("id"): item for item in answer.get("records", []) if isinstance(item, dict)}
            for record in todo:
                write_json(
                    cache_dir / f"{cache_key(record, model)}.json",
                    {
                        "recordId": record["id"],
                        "contentHash": record["contentHash"],
                        "promptSha256": PROMPT_SHA256,
                        "model": model,
                        "temperature": 0,
                        "seed": 0,
                        "run": f"kp:run/{run_id}",
                        "raw": raw,
                        "places": (by_id.get(record["id"]) or {}).get("places", []),
                    },
                )
        for record in batch:
            path = cache_dir / f"{cache_key(record, model)}.json"
            if not path.exists():
                continue
            frozen = json.loads(path.read_text(encoding="utf-8"))
            k, r = verify_places(record, frozen["places"], frozen["run"])
            kept.extend(k)
            rejected.extend(r)
    run_node = {
        "@id": f"kp:run/{run_id}",
        "@type": "prov:Activity",
        "kp:model": model,
        "kp:promptSha256": PROMPT_SHA256,
        "kp:temperature": 0,
        "kp:seed": 0,
        "prov:startedAtTime": started,
        "kp:cache": "data/spacetime/extract/cache",
    }
    return {"run": run_node, "kept": kept, "rejected": rejected, "errors": errors}


def extract(source: str, batch_size: int = 10, dry_run: bool = False, offline: bool = False) -> dict:
    records = selected(list(read_jsonl(OUT / "records" / f"{source}.jsonl")))
    if dry_run or not credentials_present():
        return plan(source, records, batch_size, EXTRACT_OUT)
    model = os.environ.get("DHINFRA_MODEL")
    if not model:
        raise SystemExit("FEHLER DHINFRA_MODEL is not set; set it before a live extract run.")
    client = None
    if not offline:
        from openai import OpenAI  # lazy: dry mode and tests run without the SDK

        client = OpenAI(base_url=os.environ["DHINFRA_BASE_URL"], api_key=os.environ["DHINFRA_API_KEY"])
    result = process_batches(
        client, model, records, batch_size, os.environ.get("DHINFRA_JSON_SCHEMA") == "1", EXTRACT_OUT
    )
    write_jsonl(EXTRACT_OUT / f"{source}.jsonl", result["kept"])
    write_jsonl(EXTRACT_OUT / f"rejected-{source}.jsonl", result["rejected"])
    write_jsonl(EXTRACT_OUT / f"runs-{source}.jsonl", [result["run"]])
    return {
        "mode": "live" if client else "offline-replay",
        "records": len(records),
        "kept": len(result["kept"]),
        "rejected": len(result["rejected"]),
        "errors": result["errors"],
    }
