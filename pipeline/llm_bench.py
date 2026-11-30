"""LLM benchmark P1+2: places and times in record text, two models, cross-model judges.

Implements knowledge/benchmark.md (prompts, metrics, run files) on one sample.

Sample (`sample`): the records of a sample stage that fall into the case groups
- P1, places in text: no structured place in a role other than
  `kp:currentPlace` (`placed_records` of stage 5) while title or description
  has text (`no-structured-place`), or a `spatial`/`coverage` value the case
  catalogue classes P1 (`catalogue-p1-place`);
- P2, times in text: a date value the case catalogue classes P2 (letters only,
  unparsed: period, style and epoch names; `catalogue-p2-date`), or no primary
  time span while title or description has text (`no-time-span-with-text`).
The value classes come from `analysis/case_catalogue.py`, the single source of
the class assignment (`place_class`, `date_class`); unparsed date strings with
digits are P5 there and stay out. A record can be in both groups; it then
counts in both. The drawn rows are the candidate pool; the judged sample is
drawn from their values (`judge_assignments`).

Extraction (`extract`): batches of BATCH records go to each model with the
P1+2 prompt; every answer is frozen per record in `data/benchmark/cache/`
keyed by record id, content hash, prompt hash and model, so a rerun (and
`--offline`) sends nothing. Every value is checked verbatim (token-bounded,
inside one list item of the named field, after a provider boilerplate) with
`pipeline.extract.token_bounded_find`; the span is computed by code. Time
values get their EDTF form from `pipeline.timespan.parse_value`, never from
the model. Every value stays status `proposal`.

Judges (`judge`): up to JUDGE_SAMPLE LLM values and RULE_SAMPLE rule values
per case group. An LLM value produced by one model gets one judge, the model
that did not produce it; a rule value (gazetteer match, rule-parsed date) gets
both models. A value both models produced identically (same kind, verbatim,
field, concerns and role) has no independent judge: it is not judged and is
reported as a count without verdict. Judge agreement therefore exists only for
rule values. Verdicts are LLM judgements, estimates that confirm nothing.

The cluster key never leaves `pipeline/dhinfra.py`; errors keep only the
exception class and the HTTP status.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from pipeline._common import (
    REPO,
    canonical_json,
    read_jsonl,
    sample_out,
    sha256_text,
    write_json,
    write_jsonl,
)
from pipeline.dhinfra import Client, DhinfraError, load_env
from pipeline.extract import (
    boilerplate_end,
    parse_answer,
    placed_records,
    token_bounded_find,
)
from pipeline.timespan import parse_value
from schema.producers import field_text

BENCH = REPO / "data" / "benchmark"
FIXTURE = REPO / "tests" / "fixtures" / "benchmark"
MODELS = ("deepseek-v4.1-flash", "glm-5.3-flash")
TEXT_FIELDS = ("title", "description", "subject", "spatial", "coverage", "currentLocation")
DATE_FIELDS = ("created", "issued", "date", "temporal")
FIELDS = TEXT_FIELDS + DATE_FIELDS
KINDS = ("place", "time")
CONCERNS = ("object", "depicted_object", "person", "provenance")
PLACE_ROLES = ("kp:place", "kp:depictedPlace", "kp:creationPlace", "kp:publicationPlace", "kp:currentPlace")
TIME_ROLES = ("creation", "publication", "depicted", "collecting", "lifetime", "acquisition", "birth", "death")
PRIMARY_TIME_ROLES = ("creation", "publication", "collecting")
GRANULARITIES = ("country", "region", "settlement", "district", "street", "building", "address")
VERDICTS = ("supported", "unsupported", "contradicted")
CASE_GROUPS = ("P1", "P2")
BATCH = 10
# glm-5.3-flash cut off answers to ten records at MAX_TOKENS on the first S1 pass; five
# records per request leave room for its reasoning tokens.
MODEL_BATCH = {"glm-5.3-flash": 5}
MAX_TOKENS = 8192
SINGLE_MAX_TOKENS = 4096
JUDGE_BATCH = 12
JUDGE_MAX_TOKENS = 6144
JUDGE_SAMPLE = 100
RULE_SAMPLE = 30
REQUEST_BUDGET = 600
# Per-model request settings. glm-5.3-flash on the cluster reasons despite thinking off
# (probe of 2026-11-30: 4,096 reasoning tokens for one record, cut off); reasoning_effort
# "low" brought one record to about 300. A setting is part of the cache key.
MODEL_SETTINGS = {"glm-5.3-flash": {"reasoning_effort": "low"}}
# Reasons that mean the value is not an exact span of its named field.
VERBATIM_REASONS = frozenset(
    {"empty-verbatim", "unknown-field", "mojibake", "crosses-list-item", "not-verbatim-in-field",
     "only-in-boilerplate", "not-token-bounded"}
)  # fmt: skip

PROMPT_VERSION = "p12-v1"
SYSTEM_PROMPT = """You extract place and time values from records of Austrian museums, libraries and archives (mostly German text).
Input: a JSON list of records. Each has "id" and some of the fields title, description, subject, spatial, coverage, currentLocation, created, issued, date, temporal; a field is a string or a list of strings.
Return every place and every time the record text names, as a list "values". Each value has:
- "kind": "place" or "time".
- "verbatim": the words copied character for character from ONE string of ONE field: an exact substring with the same spelling, case and inflection, no added or dropped words, no normalisation, never across two list items. For a time only the date expression ("um 1900", "April 1937", "1820-1830", "Hallstattzeit").
- "field": the field the verbatim stands in.
- "name" (places only): the place name in its base form for lookup ("Türkischen Tempel" gives "Türkischer Tempel"); the verbatim itself when it is already the base form.
- "concerns": what the value is about: "object" (the object itself: where or when it was made, published or found, or a place a field states for it), "depicted_object" (what the object shows or describes: the building, street, landscape or event in a photograph or print), "person" (a person's birth, death, life span, residence or origin), "provenance" (gift, purchase, sale, inventory entry, former owner, donor).
- "role": for a place one of kp:depictedPlace (the object shows the place), kp:creationPlace (made, taken or written there), kp:publicationPlace (published or printed there, imprint), kp:currentPlace (kept there), kp:place (the text does not say which); for a time one of creation, publication, depicted, collecting, lifetime, acquisition, birth, death.
- "granularity" (places only): country, region, settlement, district, street, building or address.
Rules: return only what the text names; do not infer, translate or add coordinates. Report a value once per field. A place of a person's origin, birth or death ("aus Breslau", "geb. in Prag"), a donor's or seller's address, the seat of an office ("Bischof von Regensburg") or a publisher's imprint is not where the object was made or what it shows: give it the matching concerns and role. Nationality adjectives ("britischen") and the holding institution's own name are no places. Style and period names (Biedermeier, Hallstattzeit) are times. Inventory numbers and dimensions are no times.
Answer with JSON only: {"records": [{"id": "...", "values": [...]}]}, one entry per input record, "values": [] when it names none."""

# Few-shot examples: real S2 records outside S1 (Jüdisches Museum Wien, Richard
# Simoncic-Museum, Salzburg Museum, MAK, Sigmund Freud Museum), fields shortened
# to the ones the example needs. Each verbatim is checked by a test.
FEWSHOT = [
    (
        {"id": "e1", "title": "Fotografie einer Decke aus dem Türkischen Tempel in Wien",
         "description": "Die Fotografie ist Teil der Fotodokumentation des Türkischen Tempels (Synagoge der sephardischen Gemeinde in der Wiener Zirkusgasse), und wurde dem ersten Jüdischen Museum im April 1937 vom Bankier Dr. David Mordechai Halfon geschenkt. Die Fotografien wurden von Oskar Moser angefertigt.",
         "created": "1937"},
        [
            {"kind": "place", "verbatim": "Türkischen Tempel", "field": "title", "name": "Türkischer Tempel", "concerns": "depicted_object", "role": "kp:depictedPlace", "granularity": "building"},
            {"kind": "place", "verbatim": "Wien", "field": "title", "name": "Wien", "concerns": "depicted_object", "role": "kp:depictedPlace", "granularity": "settlement"},
            {"kind": "place", "verbatim": "Wiener Zirkusgasse", "field": "description", "name": "Zirkusgasse, Wien", "concerns": "depicted_object", "role": "kp:depictedPlace", "granularity": "street"},
            {"kind": "time", "verbatim": "April 1937", "field": "description", "concerns": "provenance", "role": "acquisition"},
            {"kind": "time", "verbatim": "1937", "field": "created", "concerns": "object", "role": "creation"},
        ],
    ),
    (
        {"id": "e2", "title": "Porträt von Dr. Leopold Kompert",
         "description": "Fotografie des Schriftstellers und Publizisten Leopold Kompert (1822-1886). Das Objekt wurde dem ersten Jüdischen Museum am 11. März 1906 von der Kultusgemeinde geschenkt. Der Eintrag im Inventarbuch lautet: '1906. 11. März, Dr. Leopold Kompert, geb. 1822 - gest. 1886, Geschenk der Cultusgemeinde Wien'.",
         "created": "um 1900"},
        [
            {"kind": "time", "verbatim": "1822-1886", "field": "description", "concerns": "person", "role": "lifetime"},
            {"kind": "time", "verbatim": "11. März 1906", "field": "description", "concerns": "provenance", "role": "acquisition"},
            {"kind": "place", "verbatim": "Wien", "field": "description", "name": "Wien", "concerns": "provenance", "role": "kp:place", "granularity": "settlement"},
            {"kind": "time", "verbatim": "um 1900", "field": "created", "concerns": "object", "role": "creation"},
        ],
    ),
    (
        {"id": "e3", "title": "Porträt von Moses Montefiore",
         "description": "Porträt des britischen Finanziers Moses Montefiore. Das Objekt wurde dem ersten Jüdischen Museum im November 1933 als Geschenk von Adolf Färber, Wien XXI., Brünnerstr. 9, übereignet.",
         "created": "um 1880"},
        [
            {"kind": "time", "verbatim": "November 1933", "field": "description", "concerns": "provenance", "role": "acquisition"},
            {"kind": "place", "verbatim": "Wien XXI.", "field": "description", "name": "Floridsdorf, Wien", "concerns": "provenance", "role": "kp:place", "granularity": "district"},
            {"kind": "place", "verbatim": "Brünnerstr. 9", "field": "description", "name": "Brünner Straße 9, Wien", "concerns": "provenance", "role": "kp:place", "granularity": "address"},
            {"kind": "time", "verbatim": "um 1880", "field": "created", "concerns": "object", "role": "creation"},
        ],
    ),
    (
        {"id": "e4", "title": "Kinderbuch", "description": "Schneewittchen und die sieben Zwerge Verlag Waldheim-Eberle-Wien",
         "spatial": "Rabensburg"},
        [
            {"kind": "place", "verbatim": "Wien", "field": "description", "name": "Wien", "concerns": "object", "role": "kp:publicationPlace", "granularity": "settlement"},
            {"kind": "place", "verbatim": "Rabensburg", "field": "spatial", "name": "Rabensburg", "concerns": "object", "role": "kp:place", "granularity": "settlement"},
        ],
    ),
    (
        {"id": "e5", "title": "Spinnwirtel (Werkzeug/Textilwerkzeug)",
         "description": "Spinnwirtel aus orangefarbenem feinen Ton, auf der Schauseite konzentrische Winkel eingerissen; Dm. 3,6 cm.",
         "currentLocation": "Salzburg Museum", "date": "Hallstattzeit"},
        [{"kind": "time", "verbatim": "Hallstattzeit", "field": "date", "concerns": "object", "role": "creation"}],
    ),
    (
        {"id": "e6", "title": "Achteckige Vignette des Biedermeiers ein Liebespaar bei einem Baum", "coverage": "1820-1830"},
        [
            {"kind": "time", "verbatim": "Biedermeiers", "field": "title", "concerns": "object", "role": "creation"},
            {"kind": "time", "verbatim": "1820-1830", "field": "coverage", "concerns": "object", "role": "creation"},
        ],
    ),
    (
        {"id": "e7", "title": "\"Sommer 1964 in Schruns Österreich. Bevor wir hierher kamen.\" Irma und Margarethe Csonka", "date": "1964"},
        [
            {"kind": "time", "verbatim": "Sommer 1964", "field": "title", "concerns": "object", "role": "creation"},
            {"kind": "place", "verbatim": "Schruns", "field": "title", "name": "Schruns", "concerns": "depicted_object", "role": "kp:depictedPlace", "granularity": "settlement"},
            {"kind": "place", "verbatim": "Österreich", "field": "title", "name": "Österreich", "concerns": "depicted_object", "role": "kp:depictedPlace", "granularity": "country"},
            {"kind": "time", "verbatim": "1964", "field": "date", "concerns": "object", "role": "creation"},
        ],
    ),
]  # fmt: skip

RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["records"],
    "properties": {"records": {"type": "array", "items": {
        "type": "object", "required": ["id", "values"],
        "properties": {"id": {"type": "string"}, "values": {"type": "array", "items": {
            "type": "object", "required": ["kind", "verbatim", "field", "concerns", "role"],
            "properties": {
                "kind": {"enum": list(KINDS)}, "verbatim": {"type": "string"}, "field": {"enum": list(FIELDS)},
                "name": {"type": "string"}, "concerns": {"enum": list(CONCERNS)},
                "role": {"enum": list(PLACE_ROLES + TIME_ROLES)}, "granularity": {"enum": list(GRANULARITIES)},
            }}}}}}},
}  # fmt: skip


def _compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def system_prompt() -> str:
    """The P1+2 prompt with its few-shot examples, as sent."""
    shots = "\n".join(
        f"Example input: {_compact([inp])}\nExample output: {_compact({'records': [{'id': inp['id'], 'values': out}]})}"
        for inp, out in FEWSHOT
    )
    return f"{SYSTEM_PROMPT}\n\n{shots}"


PROMPT_SHA256 = sha256_text(system_prompt() + canonical_json(RESPONSE_SCHEMA))

JUDGE_VERSION = "judge-v1"
JUDGE_PROMPT = """You check values extracted from the text of cultural heritage records (mostly German). You get the records' fields and a list of claims. Each claim says that a record names a place or a time ("verbatim" in "field"), what the value concerns (object = the object itself; depicted_object = what the object shows or describes; person = a person's birth, death, life or origin; provenance = gift, purchase, inventory, owner, donor) and its role (for places kp:depictedPlace, kp:creationPlace, kp:publicationPlace, kp:currentPlace, kp:place = role not stated; for times creation, publication, depicted, collecting, lifetime, acquisition, birth, death).
For each claim give:
- "verdict": "supported" if the text names this value as a place or time and supports the claimed concerns and role; "contradicted" if the text shows the claim is wrong (the words are no place or time, or the value is about something else, such as a person's birthplace, a donor's address or an imprint claimed as the object's place, or the text gives another role); "unsupported" if the text neither supports nor contradicts the claimed concerns or role.
- "evidence": the words of the record that decide the verdict, copied character for character from one string of one field.
- "evidenceField": that field.
Judge only from the record text, not from what you know. Answer with JSON only: {"verdicts": [{"claim": "<claim id>", "verdict": "...", "evidence": "...", "evidenceField": "..."}]}, one verdict per claim."""
JUDGE_SHA256 = sha256_text(JUDGE_PROMPT)


# Sample


def _catalogue():
    """analysis/case_catalogue.py, the single source of the P1-P5 value classes (a script, not a package)."""
    spec = importlib.util.spec_from_file_location("case_catalogue", REPO / "analysis" / "case_catalogue.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CATALOGUE = _catalogue()


def record_fields(record: dict) -> dict[str, list[str]]:
    """Every field a span can point into, as its list of strings; empty fields left out."""
    fields = {f: list(record[f]) for f in TEXT_FIELDS if any(str(v).strip() for v in record.get(f) or [])}
    for f in DATE_FIELDS:
        values = record["dates"].get(f) or []
        if any(str(v).strip() for v in values):
            fields[f] = list(values)
    return fields


def case_reasons(record: dict, structured: set[str], with_span: set[str]) -> list[str]:
    """The case-group reasons of a record (module docstring), P1 reasons before P2."""
    has_text = bool(field_text(record["title"]).strip() or field_text(record["description"]).strip())
    reasons = []
    if record["id"] not in structured and has_text:
        reasons.append("P1:no-structured-place")
    places = [(v, f) for f in ("spatial", "coverage") for v in record[f] if v.strip()]
    # A coverage value that parses as a date is time (pipeline/places.py, case_catalogue.coverage_is_date).
    if any(CATALOGUE.place_class(v, f)[0] == "P1" for v, f in places
           if not (f == "coverage" and CATALOGUE.coverage_is_date(v))):  # fmt: skip
        reasons.append("P1:catalogue-p1-place")
    dates = [v for values in record["dates"].values() for v in values if v.strip()]
    if any(CATALOGUE.date_class(v)[0] == "P2" for v in dates):
        reasons.append("P2:catalogue-p2-date")
    if record["id"] not in with_span and has_text:
        reasons.append("P2:no-time-span-with-text")
    return reasons


def draw_sample(sample: str) -> list[dict]:
    """Sample rows of every record in a case group, ordered by provider and sha256 of the id."""
    out = sample_out(sample)
    _, structured = placed_records(sample)
    with_span = {row["id"] for row in read_jsonl(out / "timespans.jsonl") if row.get("creation")}
    rows = []
    for record in read_jsonl(out / "records.jsonl"):
        reasons = case_reasons(record, structured, with_span)
        groups = sorted({r.split(":")[0] for r in reasons})
        if not groups:
            continue
        rows.append(
            {
                "record": record["id"],
                "caseGroup": "+".join(groups),
                "caseReasons": reasons,
                "provider": record["provider"],
                "providerSlug": record["providerSlug"],
                "contentHash": record["contentHash"],
                "title": field_text(record["title"]),
                "description": field_text(record["description"]),
                "fields": record_fields(record),
            }
        )
    rows.sort(key=lambda r: (r["providerSlug"], sha256_text(r["record"])))
    return rows


def in_group(row: dict, group: str) -> bool:
    return group in row["caseGroup"].split("+")


# Extraction


def payload(row: dict, local_id: str) -> dict:
    """The record as the model sees it: non-empty fields, boilerplate left out."""
    out: dict = {"id": local_id}
    for name, items in row["fields"].items():
        if name == "description":
            text = field_text(items)
            items = text[boilerplate_end(text, row["providerSlug"]) :].strip().split("\n")
        items = [i for i in items if i.strip()]
        if items:
            out[name] = items[0] if len(items) == 1 else items
    return out


def messages_for(rows: list[dict]) -> list[dict]:
    user = _compact([payload(row, f"r{n + 1}") for n, row in enumerate(rows)])
    return [{"role": "system", "content": system_prompt()}, {"role": "user", "content": user}]


def setting_suffix(model: str) -> str:
    """The model's request settings as part of a cache key; empty for a model without any."""
    return "".join(f"|{k}={v}" for k, v in sorted(MODEL_SETTINGS.get(model, {}).items()))


def cache_key(row: dict, prompt_sha: str, model: str) -> str:
    return sha256_text(f"{row['record']}|{row['contentHash']}|{prompt_sha}|{model}{setting_suffix(model)}")


def cache_path(cache: Path, model: str, key: str) -> Path:
    return cache / model / f"{key}.json"


def batches(rows: list, size: int) -> list[list]:
    return [rows[i : i + size] for i in range(0, len(rows), size)]


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _freeze(cache: Path, model: str, rows: list[dict], result, max_tokens: int, log: list) -> list[dict]:
    """Freeze one answer per record of the request; returns the rows the answer did not cover."""
    batch_id = sha256_text("|".join(r["record"] for r in rows))[:12]
    try:
        answer, error = parse_answer(result.content), None
    except (ValueError, json.JSONDecodeError) as exc:
        answer, error = {}, type(exc).__name__
    by_id = (
        {i.get("id"): i for i in answer.get("records", []) if isinstance(i, dict)} if isinstance(answer, dict) else {}
    )
    missing = []
    for n, row in enumerate(rows):
        entry = by_id.get(f"r{n + 1}")
        values = entry.get("values") if isinstance(entry, dict) else None
        # A record the answer misses is retried alone; a truncated answer is logged, not frozen,
        # so a rerun asks again instead of replaying a cut-off text.
        if values is None and (len(rows) > 1 or result.finish_reason == "length"):
            missing.append(row)
            continue
        write_json(
            cache_path(cache, model, cache_key(row, PROMPT_SHA256, model)),
            {
                "recordId": row["record"], "contentHash": row["contentHash"], "promptVersion": PROMPT_VERSION,
                "promptSha256": PROMPT_SHA256, "model": model, "temperature": 0, "seed": 0, "thinking": False,
                "settings": MODEL_SETTINGS.get(model, {}), "maxTokens": max_tokens, "batch": batch_id, "batchSize": len(rows), "localId": f"r{n + 1}",
                "raw": result.content, "finishReason": result.finish_reason, "promptTokens": result.prompt_tokens,
                "completionTokens": result.completion_tokens, "reasoningTokens": result.reasoning_tokens,
                "seconds": result.seconds, "answeredAt": _now(),
                "values": values if isinstance(values, list) else None, "parseError": error,
            },
        )  # fmt: skip
    log.append({"model": model, "batch": batch_id, "records": len(rows), "missing": len(missing),
                "promptTokens": result.prompt_tokens, "completionTokens": result.completion_tokens,
                "reasoningTokens": result.reasoning_tokens, "seconds": result.seconds,
                "finishReason": result.finish_reason, "raw": result.content if missing else None})  # fmt: skip
    return [] if len(rows) == 1 else missing


def over_budget(client: Client | None, max_requests: int | None) -> bool:
    """True when the client has sent max_requests HTTP requests (retries included) in this call."""
    return client is not None and max_requests is not None and client.requests >= max_requests


def extract_model(rows: list[dict], model: str, client: Client | None, cache: Path, log: list, errors: list,
                  max_requests: int | None = None) -> None:  # fmt: skip
    """Send every uncached batch (client given), retrying uncovered records one by one."""
    for batch in batches(rows, MODEL_BATCH.get(model, BATCH)):
        todo = [r for r in batch if not cache_path(cache, model, cache_key(r, PROMPT_SHA256, model)).exists()]
        if not todo or client is None:
            continue
        if over_budget(client, max_requests):
            errors.append(
                {"model": model, "records": [r["record"] for r in todo], "error": "RequestBudget", "status": None}
            )
            continue
        try:
            result = client.chat(model, messages_for(todo), MAX_TOKENS, **MODEL_SETTINGS.get(model, {}))
            missing = _freeze(cache, model, todo, result, MAX_TOKENS, log)
        except DhinfraError as exc:
            errors.append(
                {"model": model, "records": [r["record"] for r in todo], "error": exc.kind, "status": exc.status}
            )
            missing = todo
        for row in missing:
            if over_budget(client, max_requests):
                errors.append({"model": model, "records": [row["record"]], "error": "RequestBudget", "status": None})
                continue
            try:
                result = client.chat(model, messages_for([row]), SINGLE_MAX_TOKENS, **MODEL_SETTINGS.get(model, {}))
                _freeze(cache, model, [row], result, SINGLE_MAX_TOKENS, log)
            except DhinfraError as exc:
                errors.append({"model": model, "records": [row["record"]], "error": exc.kind, "status": exc.status})
        print(f"  {model}: {len(log)} requests logged", file=sys.stderr, flush=True)


def check_span(row: dict, field: object, verbatim: object) -> tuple[list[int] | None, str | None]:
    """(span, None) when verbatim is a token-bounded span of one list item of the field, else (None, reason)."""
    if not isinstance(verbatim, str) or not verbatim.strip():
        return None, "empty-verbatim"
    if not isinstance(field, str) or field not in row["fields"]:
        return None, "unknown-field"
    if "�" in verbatim or "Ã" in verbatim:
        return None, "mojibake"
    if "\n" in verbatim:
        return None, "crosses-list-item"
    text = field_text(row["fields"][field])
    start = boilerplate_end(text, row["providerSlug"]) if field == "description" else 0
    at = token_bounded_find(text, verbatim, start)
    if at >= 0:
        return [at, at + len(verbatim)], None
    if verbatim not in text:
        return None, "not-verbatim-in-field"
    if verbatim not in text[start:]:
        return None, "only-in-boilerplate"
    return None, "not-token-bounded"


def edtf_of(verbatim: str) -> dict:
    """The rule's EDTF reading of a time verbatim (pipeline/timespan.py), or why there is none."""
    result = parse_value(verbatim)
    if result.parsed:
        p = result.parsed
        return {"edtf": p.edtf, "begin": p.begin, "end": p.end, "edtfRule": p.rule}
    return {
        "edtf": None,
        "edtfReason": "placeholder" if result.placeholder else "period-name" if result.period_name else "unparsed",
    }


def verify(row: dict, values: list, producer: str, run_id: str) -> tuple[list[dict], list[dict]]:
    """Verified items and rejected values of one record's answer."""
    items, rejected, seen = [], [], set()
    for value in values if isinstance(values, list) else []:
        reason, span = None, None
        if not isinstance(value, dict):
            reason = "not-an-object"
        elif value.get("kind") not in KINDS:
            reason = "unknown-kind"
        else:
            span, reason = check_span(row, value.get("field"), value.get("verbatim"))
            roles = PLACE_ROLES if value["kind"] == "place" else TIME_ROLES
            if reason is None and value.get("concerns") not in CONCERNS:
                reason = "unknown-concerns"
            elif reason is None and value.get("role") not in roles:
                reason = "unknown-role"
        if reason is None:
            key = (value["kind"], value["field"], value["verbatim"], value["concerns"], value["role"])
            reason = "duplicate" if key in seen else None
            seen.add(key)
        if reason:
            rejected.append({"record": row["record"], "value": value, "reason": reason})
            continue
        item = {
            "record": row["record"], "caseGroup": row["caseGroup"], "kind": value["kind"],
            "verbatim": value["verbatim"], "sourceField": value["field"], "span": span,
            "concerns": value["concerns"], "role": value["role"], "verbatimCheck": "pass",
            "producer": producer, "run": run_id, "status": "proposal", "authority": None,
        }  # fmt: skip
        if value["kind"] == "place":
            item["name"] = value.get("name") if isinstance(value.get("name"), str) else None
            item["granularity"] = value.get("granularity") if value.get("granularity") in GRANULARITIES else None
        else:
            item.update(edtf_of(value["verbatim"]))
        item["itemId"] = item_id(item)
        items.append(item)
    return items, rejected


def item_id(item: dict) -> str:
    """Identity of a claim: record, kind, field, verbatim, concerns and role."""
    return sha256_text(canonical_json([item["record"], item["kind"], item["sourceField"], item["verbatim"],
                                       item["concerns"], item["role"]]))[:16]  # fmt: skip


def run_id_of(model: str, sample: str) -> str:
    return f"{PROMPT_VERSION}-{model}-{sample}-{PROMPT_SHA256[:8]}"


def assemble_run(rows: list[dict], model: str, sample: str, cache: Path) -> dict:
    """The run file from the frozen answers; records without a frozen answer are listed as missing."""
    run_id = run_id_of(model, sample)
    items, rejected, per_record, missing, batches_seen, answered = [], [], {}, [], {}, []
    for row in rows:
        path = cache_path(cache, model, cache_key(row, PROMPT_SHA256, model))
        if not path.exists():
            missing.append(row["record"])
            continue
        frozen = json.loads(path.read_text(encoding="utf-8"))
        answered.append(frozen["answeredAt"])
        batches_seen[frozen["batch"]] = frozen
        size = frozen["batchSize"]
        per_record[row["record"]] = {
            "tokensIn": round(frozen["promptTokens"] / size, 1) if frozen["promptTokens"] is not None else None,
            "tokensOut": round(frozen["completionTokens"] / size, 1) if frozen["completionTokens"] is not None else None,
            "seconds": round(frozen["seconds"] / size, 2),
            "batch": frozen["batch"], "parseError": frozen["parseError"],
        }  # fmt: skip
        if frozen["values"] is None:
            rejected.append({"record": row["record"], "value": None, "reason": "no-answer-for-record"})
            continue
        k, r = verify(row, frozen["values"], f"llm:{model}", f"kp:run/{run_id}")
        items.extend(k)
        rejected.extend(r)
    return {
        "runId": run_id, "promptVersion": PROMPT_VERSION, "promptSha256": PROMPT_SHA256, "model": model,
        "sample": sample, "setting": {"temperature": 0, "seed": 0, "thinking": False,
                                      **MODEL_SETTINGS.get(model, {}), "batchSize": MODEL_BATCH.get(model, BATCH),
                                      "maxTokens": MAX_TOKENS, "responseFormat": "json_object"},
        "created": min(answered) if answered else None, "records": len(rows), "missing": missing,
        "requests": len(batches_seen),
        "tokens": {"in": sum(b["promptTokens"] or 0 for b in batches_seen.values()),
                   "out": sum(b["completionTokens"] or 0 for b in batches_seen.values()),
                   "reasoning": sum(b.get("reasoningTokens") or 0 for b in batches_seen.values()),
                   "seconds": round(sum(b["seconds"] for b in batches_seen.values()), 1)},
        "items": items, "rejected": rejected, "perRecord": per_record,
        "scores": scores(rows, items, rejected, per_record),
    }  # fmt: skip


def scores(rows: list[dict], items: list[dict], rejected: list[dict], per_record: dict) -> dict:
    """Per case group: records, values, verbatim hit rate, kinds, concerns, EDTF conversions, tokens."""
    out = {}
    for group in CASE_GROUPS:
        ids = {r["record"] for r in rows if in_group(r, group)}
        kept = [i for i in items if i["record"] in ids]
        bad = [r for r in rejected if r["record"] in ids and r["reason"] in VERBATIM_REASONS]
        other = [r for r in rejected if r["record"] in ids and r["reason"] not in VERBATIM_REASONS]
        proposed = len(kept) + len(bad) + len(other)
        times = [i for i in kept if i["kind"] == "time"]
        recs = [per_record[i] for i in ids if i in per_record]
        out[group] = {
            "records": len(ids), "recordsAnswered": len(recs), "proposed": proposed, "kept": len(kept),
            "verbatimFailures": len(bad), "otherRejections": dict(Counter(r["reason"] for r in other)),
            "verbatimHitRate": round((proposed - len(bad) - len(other)) / proposed, 3) if proposed else None,
            "places": len(kept) - len(times), "times": len(times),
            "concerns": dict(Counter(i["concerns"] for i in kept).most_common()),
            "roles": dict(Counter(i["role"] for i in kept).most_common()),
            "timesWithEdtf": sum(1 for i in times if i["edtf"]),
            "tokensInPerRecord": _mean(r["tokensIn"] for r in recs), "tokensOutPerRecord": _mean(r["tokensOut"] for r in recs),
            "precision": None, "recall": None,
        }  # fmt: skip
    return out


def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 1) if values else None


def compare(run_a: dict, run_b: dict, rows: list[dict]) -> dict:
    """Model agreement per case group: Jaccard over (record, kind, field, verbatim), and with concerns and role."""
    by_group = {}
    for group in CASE_GROUPS:
        ids = {r["record"] for r in rows if in_group(r, group)}
        result = {}
        for name, key in (("strict", lambda i: (i["record"], i["kind"], i["sourceField"], i["verbatim"])),
                          ("withConcernsRole", lambda i: (i["record"], i["kind"], i["sourceField"], i["verbatim"], i["concerns"], i["role"]))):  # fmt: skip
            a = {key(i) for i in run_a["items"] if i["record"] in ids}
            b = {key(i) for i in run_b["items"] if i["record"] in ids}
            union = a | b
            result[name] = {"both": len(a & b), "onlyA": len(a - b), "onlyB": len(b - a),
                            "jaccard": round(len(a & b) / len(union), 3) if union else None}  # fmt: skip
        by_group[group] = result
    return {"promptVersion": PROMPT_VERSION, "runA": run_a["runId"], "runB": run_b["runId"], "byCaseGroup": by_group}


# Judges


def rule_items(rows: list[dict], sample: str) -> list[dict]:
    """Rule values of the sample records: gazetteer matches and rule-parsed date values that are verbatim spans."""
    out_dir = sample_out(sample)
    by_id = {r["record"]: r for r in rows}
    items = []
    for match in read_jsonl(out_dir / "gazetteer.jsonl"):
        row = by_id.get(match["recordId"])
        if row is None:
            continue
        span, reason = check_span(row, match["sourceField"], match["verbatim"])
        if reason is None:
            item = {"record": row["record"], "caseGroup": row["caseGroup"], "kind": "place", "verbatim": match["verbatim"],
                    "sourceField": match["sourceField"], "span": span, "concerns": "object", "role": "kp:place",
                    "producer": "rule:gazetteer-text", "status": "proposal"}  # fmt: skip
            item["itemId"] = item_id(item)
            items.append(item)
    for spans in read_jsonl(out_dir / "timespans.jsonl"):
        row = by_id.get(spans["id"])
        if row is None:
            continue
        for s in spans.get("spans") or []:
            field = s.get("kp:sourceField")
            if s.get("kp:origin") != "rule" or field not in DATE_FIELDS + ("coverage",):
                continue
            span, reason = check_span(row, field, s.get("kp:original"))
            if reason is None:
                item = {"record": row["record"], "caseGroup": row["caseGroup"], "kind": "time", "verbatim": s["kp:original"],
                        "sourceField": field, "span": span, "concerns": s.get("kp:concerns", "object"),
                        "role": s["kp:timeRole"], "producer": s["kp:producer"], "status": "proposal", "edtf": s.get("kp:edtf")}  # fmt: skip
                item["itemId"] = item_id(item)
                items.append(item)
    unique = {i["itemId"]: i for i in items}
    return list(unique.values())


def identical_claims(runs: dict[str, dict]) -> dict[str, dict]:
    """Claims every model produced identically: no independent judge exists for them."""
    producers: dict[str, set[str]] = defaultdict(set)
    items = {}
    for model, run in runs.items():
        for item in run["items"]:
            producers[item["itemId"]].add(model)
            items[item["itemId"]] = item
    return {i: items[i] for i, p in producers.items() if len(p) > 1}


def judge_assignments(
    runs: dict[str, dict], rows: list[dict], rules: list[dict], sample_size: int, rule_size: int
) -> list[dict]:
    """The judged sample: up to sample_size LLM claims and rule_size rule claims per case group, each with its judges.

    An LLM claim of one model is judged by the other; a rule claim by both. A claim both models
    produced has no independent judge and is not drawn (`identical_claims` counts them).
    """
    claims: dict[str, dict] = {}
    for model, run in runs.items():
        for item in run["items"]:
            entry = claims.setdefault(
                item["itemId"],
                {"item": {k: v for k, v in item.items() if k not in ("producer", "run")}, "producers": []},
            )
            entry["producers"].append(model)
    groups = {r["record"]: r["caseGroup"].split("+") for r in rows}
    chosen, taken = [], set()

    def draw(pool: dict[str, dict], size: int, origin: str) -> None:
        for group in CASE_GROUPS:
            ids = sorted(
                (i for i, c in pool.items() if group in groups[c["item"]["record"]] and i not in taken), key=sha256_text
            )
            for claim_id in ids[:size]:
                taken.add(claim_id)
                entry = pool[claim_id]
                producers = entry["producers"]
                judges = list(MODELS) if origin == "rule" else [m for m in MODELS if m not in producers]
                chosen.append({"itemId": claim_id, "drawnFor": group, "origin": origin, "producers": sorted(set(producers)),
                               "judges": judges, "item": entry["item"]})  # fmt: skip

    draw({i: c for i, c in claims.items() if len(set(c["producers"])) == 1}, sample_size, "llm")
    draw({i["itemId"]: {"item": i, "producers": [i["producer"]]} for i in rules}, rule_size, "rule")
    return chosen


def judge_cache_key(row: dict, claim: dict, model: str) -> str:
    return sha256_text(
        f"{row['record']}|{row['contentHash']}|{claim['itemId']}|{JUDGE_SHA256}|{model}{setting_suffix(model)}"
    )


def judge_messages(rows: list[dict], claims: list[dict]) -> list[dict]:
    local = {row["record"]: f"r{n + 1}" for n, row in enumerate(rows)}
    body = {
        "records": [payload(row, local[row["record"]]) for row in rows],
        "claims": [
            {"claim": f"c{n + 1}", "record": local[c["item"]["record"]], "kind": c["item"]["kind"], "verbatim": c["item"]["verbatim"],
             "field": c["item"]["sourceField"], "concerns": c["item"]["concerns"], "role": c["item"]["role"]}
            for n, c in enumerate(claims)
        ],
    }  # fmt: skip
    return [{"role": "system", "content": JUDGE_PROMPT}, {"role": "user", "content": _compact(body)}]


def judge_requests(assignments: list[dict], by_id: dict[str, dict], model: str) -> list[list[dict]]:
    """Requests of one judge model: claims grouped by record, packed up to JUDGE_BATCH claims."""
    per_record: dict[str, list[dict]] = defaultdict(list)
    for a in assignments:
        if model in a["judges"]:
            per_record[a["item"]["record"]].append(a)
    packs, current = [], []
    for record in sorted(per_record, key=lambda r: (by_id[r]["providerSlug"], sha256_text(r))):
        claims = per_record[record]
        if current and len(current) + len(claims) > JUDGE_BATCH:
            packs.append(current)
            current = []
        current.extend(claims)
    if current:
        packs.append(current)
    return packs


def run_judges(assignments: list[dict], rows: list[dict], client: Client | None, cache: Path, log: list, errors: list,
               max_requests: int | None = None) -> None:  # fmt: skip
    by_id = {r["record"]: r for r in rows}
    for model in MODELS:
        for pack in judge_requests(assignments, by_id, model):
            todo = [
                a
                for a in pack
                if not cache_path(
                    cache, f"judge-{model}", judge_cache_key(by_id[a["item"]["record"]], a, model)
                ).exists()
            ]
            if not todo or client is None:
                continue
            if over_budget(client, max_requests):
                errors.append(
                    {"judge": model, "claims": [a["itemId"] for a in todo], "error": "RequestBudget", "status": None}
                )
                continue
            records = list({a["item"]["record"]: by_id[a["item"]["record"]] for a in todo}.values())
            try:
                result = client.chat(
                    model, judge_messages(records, todo), JUDGE_MAX_TOKENS, **MODEL_SETTINGS.get(model, {})
                )
            except DhinfraError as exc:
                errors.append(
                    {"judge": model, "claims": [a["itemId"] for a in todo], "error": exc.kind, "status": exc.status}
                )
                continue
            try:
                answer, error = parse_answer(result.content), None
            except (ValueError, json.JSONDecodeError) as exc:
                answer, error = {}, type(exc).__name__
            verdicts = (
                {v.get("claim"): v for v in answer.get("verdicts", []) if isinstance(v, dict)}
                if isinstance(answer, dict)
                else {}
            )
            batch_id = sha256_text("|".join(a["itemId"] for a in todo))[:12]
            truncated = error is not None and result.finish_reason == "length"
            for n, a in enumerate(todo):
                if truncated:  # logged with its raw text below, not frozen, so a rerun asks again
                    break
                row = by_id[a["item"]["record"]]
                write_json(cache_path(cache, f"judge-{model}", judge_cache_key(row, a, model)), {
                    "itemId": a["itemId"], "recordId": row["record"], "contentHash": row["contentHash"],
                    "judgeVersion": JUDGE_VERSION, "judgePromptSha256": JUDGE_SHA256, "model": model, "temperature": 0,
                    "seed": 0, "thinking": False, "settings": MODEL_SETTINGS.get(model, {}), "maxTokens": JUDGE_MAX_TOKENS, "batch": batch_id, "batchSize": len(todo),
                    "localId": f"c{n + 1}", "raw": result.content, "finishReason": result.finish_reason,
                    "promptTokens": result.prompt_tokens, "completionTokens": result.completion_tokens,
                    "reasoningTokens": result.reasoning_tokens, "seconds": result.seconds, "answeredAt": _now(),
                    "verdict": verdicts.get(f"c{n + 1}"), "parseError": error,
                })  # fmt: skip
            log.append({"judge": model, "batch": batch_id, "claims": len(todo), "promptTokens": result.prompt_tokens,
                        "completionTokens": result.completion_tokens, "reasoningTokens": result.reasoning_tokens,
                        "seconds": result.seconds, "finishReason": result.finish_reason,
                        "raw": result.content if truncated else None})  # fmt: skip
            print(f"  judge {model}: {len(log)} requests logged", file=sys.stderr, flush=True)


def read_verdicts(assignments: list[dict], rows: list[dict], cache: Path) -> list[dict]:
    """Each assignment with its frozen verdicts; the evidence span is checked verbatim."""
    by_id = {r["record"]: r for r in rows}
    out = []
    for a in assignments:
        row = by_id[a["item"]["record"]]
        verdicts = []
        for model in a["judges"]:
            path = cache_path(cache, f"judge-{model}", judge_cache_key(row, a, model))
            if not path.exists():
                verdicts.append({"judge": model, "verdict": None, "reason": "not-judged"})
                continue
            frozen = json.loads(path.read_text(encoding="utf-8"))
            v = frozen["verdict"] if isinstance(frozen["verdict"], dict) else {}
            verdict = v.get("verdict") if v.get("verdict") in VERDICTS else None
            evidence, field = v.get("evidence"), v.get("evidenceField")
            span, reason = check_span(row, field, evidence) if isinstance(field, str) else (None, "unknown-field")
            verdicts.append({"judge": model, "verdict": verdict, "evidence": evidence, "evidenceField": field,
                             "evidenceSpan": span, "evidenceCheck": "pass" if reason is None else reason,
                             "judgePromptSha256": frozen["judgePromptSha256"], "label": "LLM judgement"})  # fmt: skip
        out.append({**a, "verdicts": verdicts})
    return out


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[c] * right[c] for c in VERDICTS) / (n * n)
    return round((observed - expected) / (1 - expected), 3) if expected < 1 else None


def verdict_summary(judged: list[dict], rows: list[dict]) -> dict:
    """Per case group: verdict shares and judge agreement on the items with two judges."""
    groups = {r["record"]: r["caseGroup"].split("+") for r in rows}
    out = {}
    for group in CASE_GROUPS:
        mine = [j for j in judged if group in groups[j["item"]["record"]]]
        verdicts = [v["verdict"] for j in mine for v in j["verdicts"] if v["verdict"]]
        pairs = [(j["verdicts"][0]["verdict"], j["verdicts"][1]["verdict"]) for j in mine
                 if j["origin"] == "rule" and len(j["verdicts"]) == 2 and all(v["verdict"] for v in j["verdicts"])]  # fmt: skip
        out[group] = {
            "items": len(mine), "verdicts": len(verdicts),
            "shares": {v: round(verdicts.count(v) / len(verdicts), 3) if verdicts else None for v in VERDICTS},
            "counts": dict(Counter(verdicts)),
            "evidenceCheckFailures": sum(1 for j in mine for v in j["verdicts"] if v.get("evidenceCheck") not in (None, "pass")),
            "twoJudgeItems": len(pairs), "judgeAgreement": round(sum(a == b for a, b in pairs) / len(pairs), 3) if pairs else None,
            "cohenKappa": cohen_kappa(pairs),
        }  # fmt: skip
    return out


def judgement_files(judged: list[dict], runs: dict[str, dict], rows: list[dict], sample: str) -> dict[str, dict]:
    """One judgement file per producing run and one for the rule values."""
    files = {}
    limits = ("An LLM value has one judge, the model that did not produce it; a rule value has two. A value both "
              "models produced identically has no independent judge and stays without verdict (counted in "
              "identicalWithoutVerdict). Judge agreement covers rule values only. Two models of similar training "
              "can share an error; a judge reads only the record text and cannot resolve a homonym; it may favour "
              "fluent answers and may anchor on the claim it sees. Verdicts are LLM judgements and confirm nothing.")  # fmt: skip
    groups = {r["record"]: r["caseGroup"].split("+") for r in rows}
    identical = identical_claims(runs)
    without = {g: sum(1 for i in identical.values() if g in groups[i["record"]]) for g in CASE_GROUPS}
    for model, run in runs.items():
        mine = [j for j in judged if j["origin"] == "llm" and model in j["producers"]]
        files[run["runId"]] = {"runId": run["runId"], "judgeVersion": JUDGE_VERSION, "judgePromptSha256": JUDGE_SHA256,
                               "items": mine, "byCaseGroup": verdict_summary(mine, rows),
                               "identicalWithoutVerdict": without, "limits": limits}  # fmt: skip
    rules = [j for j in judged if j["origin"] == "rule"]
    files[f"rules-{sample}"] = {"runId": f"rules-{sample}", "judgeVersion": JUDGE_VERSION, "judgePromptSha256": JUDGE_SHA256,
                                "items": rules, "byCaseGroup": verdict_summary(rules, rows), "limits": limits}  # fmt: skip
    return files


def add_precision_recall(runs: dict[str, dict], judged: list[dict], rows: list[dict]) -> None:
    """Precision: supported share of a run's judged items (other model's verdict).
    Recall: share of the supported pool (values another producer found, all its verdicts supported) the run also found."""
    groups = {r["record"]: r["caseGroup"].split("+") for r in rows}
    loose = lambda i: (i["record"], i["kind"], i["sourceField"], i["verbatim"])
    for model, run in runs.items():
        found = {loose(i) for i in run["items"]}
        for group in CASE_GROUPS:
            mine = [v["verdict"] for j in judged if j["origin"] == "llm" and model in j["producers"] and group in groups[j["item"]["record"]]
                    for v in j["verdicts"] if v["judge"] != model and v["verdict"]]  # fmt: skip
            pool = {loose(j["item"]) for j in judged if group in groups[j["item"]["record"]]
                    and any(p != model for p in j["producers"])
                    and j["verdicts"] and all(v["verdict"] == "supported" for v in j["verdicts"])}  # fmt: skip
            run["scores"][group]["precision"] = round(mine.count("supported") / len(mine), 3) if mine else None
            run["scores"][group]["judgedN"] = len(mine)
            run["scores"][group]["recall"] = round(len(pool & found) / len(pool), 3) if pool else None
            run["scores"][group]["recallPoolN"] = len(pool)


# Driver


def plan_requests(rows: list[dict], cache: Path) -> dict:
    """Uncached extraction requests per model with a chars/4 token proxy."""
    out = {}
    sys_chars = len(system_prompt())
    for model in MODELS:
        todo = [b for b in batches(rows, MODEL_BATCH.get(model, BATCH))
                if any(not cache_path(cache, model, cache_key(r, PROMPT_SHA256, model)).exists() for r in b)]  # fmt: skip
        user = sum(len(_compact(payload(r, "r1"))) for b in todo for r in b)
        out[model] = {"requests": len(todo), "roughTokensIn": round((user + sys_chars * len(todo)) / 4)}
    return out


def build(sample: str, rows: list[dict], cache: Path, runs_dir: Path, judgements_dir: Path, client: Client | None,
          judge_size: int = JUDGE_SAMPLE, rule_size: int = RULE_SAMPLE, only_items: set[str] | None = None,
          rules: list[dict] | None = None, max_requests: int | None = None) -> dict:  # fmt: skip
    """Extract, judge and write run files; with client None everything replays from the cache.

    `only_items` restricts the judged sample to these claim ids and `rules` replaces the rule
    values read from the stage outputs (both for the committed fixture).
    """
    log, errors = [], []
    planned = plan_requests(rows, cache)
    print(f"planned extraction: {planned}", file=sys.stderr, flush=True)
    for model in MODELS:
        extract_model(rows, model, client, cache, log, errors, max_requests)
    runs = {m: assemble_run(rows, m, sample, cache) for m in MODELS}
    if rules is None:
        rules = rule_items(rows, sample) if (sample_out(sample) / "gazetteer.jsonl").exists() else []
    sent = sum(r["requests"] for r in runs.values())
    by_id = {r["record"]: r for r in rows}
    while True:
        assignments = judge_assignments(runs, rows, rules, judge_size, rule_size)
        if only_items is not None:
            assignments = [a for a in assignments if a["itemId"] in only_items]
        judge_planned = sum(len(judge_requests(assignments, by_id, m)) for m in MODELS)
        if sent + judge_planned <= REQUEST_BUDGET or judge_size <= 10:
            break
        judge_size, rule_size = judge_size - 10, max(10, rule_size - 5)
    print(
        f"planned judges: {judge_planned} requests for {len(assignments)} claims (sample {judge_size}/{rule_size})",
        file=sys.stderr,
        flush=True,
    )
    run_judges(assignments, rows, client, cache, log, errors, max_requests)
    judged = read_verdicts(assignments, rows, cache)
    add_precision_recall(runs, judged, rows)
    for run in runs.values():
        write_json(runs_dir / f"{run['runId']}.json", run)
    for name, content in judgement_files(judged, runs, rows, sample).items():
        write_json(judgements_dir / f"{name}.json", content)
    rel = Path(os.path.relpath(judgements_dir, runs_dir)).as_posix()
    index = {
        "runs": [{"runId": r["runId"], "file": f"{r['runId']}.json", "model": r["model"], "promptVersion": PROMPT_VERSION,
                  "promptSha256": PROMPT_SHA256, "sample": sample, "records": r["records"],
                  "judgements": f"{rel}/{r['runId']}.json"} for r in runs.values()],
        "rules": f"{rel}/rules-{sample}.json",
        "comparisons": [compare(runs[MODELS[0]], runs[MODELS[1]], rows)],
        "acknowledgement": "The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at).",
    }  # fmt: skip
    write_json(runs_dir / "index.json", index)
    if log or errors:
        write_jsonl(runs_dir.parent / f"requests-{_now().replace(':', '')}.jsonl", log + [{"error": e} for e in errors])
    return {"planned": planned, "sentThisCall": len(log), "errors": errors, "judgePlanned": judge_planned,
            "judgeSample": [judge_size, rule_size]}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("sample", "run", "fixture"))
    parser.add_argument("--sample", default="S1")
    parser.add_argument("--offline", action="store_true", help="replay frozen answers only; send nothing")
    parser.add_argument("--limit", type=int, default=None, help="first N sample rows only (smoke test)")
    parser.add_argument(
        "--max-requests",
        type=int,
        default=None,
        help="HTTP requests this call may send, retries included (what REQUEST_BUDGET leaves)",
    )
    args = parser.parse_args(argv)
    sample_file = FIXTURE / "sample.jsonl"
    if args.command == "sample":
        rows = draw_sample(args.sample)
        write_jsonl(sample_file, rows)
        groups = Counter(g for r in rows for g in r["caseGroup"].split("+"))
        print(
            json.dumps(
                {"rows": len(rows), "groups": groups, "reasons": Counter(x for r in rows for x in r["caseReasons"])}
            )
        )
        return 0
    rows = list(read_jsonl(sample_file))[: args.limit]
    if args.command == "fixture":
        return write_fixture(rows, args.sample)
    client = None
    if not args.offline:
        load_env()
        client = Client.from_env()
    result = build(
        args.sample, rows, BENCH / "cache", BENCH / "runs", BENCH / "judgements", client, max_requests=args.max_requests
    )
    print(json.dumps(result, ensure_ascii=False))
    return 0


FIXTURE_RECORDS = 4


def write_fixture(rows: list[dict], sample: str) -> int:
    """Copy a few judged records with their frozen answers into tests/fixtures/benchmark/runs/ and replay them offline.

    Picked are records with a judged LLM value of each model, records with a judged rule value
    first, so the fixture holds two runs, one comparison and judgements with one judge (LLM
    values) and with two (rule values).
    """
    judgements = [json.loads(p.read_text(encoding="utf-8")) for p in (BENCH / "judgements").glob("*.json")]
    judged = [item for j in judgements for item in j["items"]]
    by_id = {r["record"]: r for r in rows}
    origins: dict[str, set[str]] = defaultdict(set)
    for item in judged:
        origins[item["item"]["record"]].add(item["origin"] if item["origin"] == "rule" else item["producers"][0])
    wanted = sorted((r for r, o in origins.items() if r in by_id and o & set(MODELS)),
                    key=lambda r: (-len(origins[r]), sha256_text(r)))  # fmt: skip
    picked = [by_id[r] for r in wanted[:FIXTURE_RECORDS]]
    picked.sort(key=lambda r: (r["providerSlug"], sha256_text(r["record"])))
    target = FIXTURE / "runs"
    for row in picked:
        for model in MODELS:
            key = cache_key(row, PROMPT_SHA256, model)
            write_json(
                cache_path(target / "cache", model, key),
                json.loads(cache_path(BENCH / "cache", model, key).read_text(encoding="utf-8")),
            )
    only = {item["itemId"] for item in judged if item["item"]["record"] in {r["record"] for r in picked}}
    for item in judged:
        if item["itemId"] in only:
            row = by_id[item["item"]["record"]]
            for model in item["judges"]:
                key = judge_cache_key(row, item, model)
                src = cache_path(BENCH / "cache", f"judge-{model}", key)
                if src.exists():
                    write_json(
                        cache_path(target / "cache", f"judge-{model}", key), json.loads(src.read_text(encoding="utf-8"))
                    )
    rules = [i for i in rule_items(picked, sample) if i["itemId"] in only]
    write_jsonl(target / "sample.jsonl", picked)
    write_jsonl(target / "rules.jsonl", rules)
    result = build(sample, picked, target / "cache", target, target / "judgements", None,
                   judge_size=10_000, rule_size=10_000, only_items=only, rules=rules)  # fmt: skip
    print(json.dumps({"records": [r["record"] for r in picked], **result}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
