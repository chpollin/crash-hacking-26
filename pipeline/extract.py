"""Stage 5: places from title and description, first by a deterministic gazetteer, then by the cluster LLM.

Input: `data/spacetime/<sample>/` records, mentions, resolution and entities of
stages 1 to 4. Only records that are not yet placed take part, where placed
means a place statement in a role other than `kp:currentPlace` whose entity
has authority coordinates. The current place is left out because it mostly
names the holding institution (MAK, Salzburg Museum) or a shelfmark.

Gazetteer (`rule:gazetteer-text`, written to `gazetteer.jsonl`): the names of
the places stage 4 resolved with coordinates at granularity settlement or
finer are searched in title and description, exact case and token-bounded,
outside the Graz Museum boilerplate sentence. A name must have at least four
characters, must not be a placeholder, must not stand for two different
places, and must not be in STOPLIST (place names that are also common German
words, collected from the S1/S2 matches). A GND name with a qualifier,
"Herrengasse (Graz)", is searched as "Herrengasse" and counts only when the
qualifier "Graz" occurs in the same record. A match becomes a statement with
predicate `kp:place`, origin `authority`, status `proposal`, `kp:verbatim`
and `kp:span`; the gazetteer never confirms.

LLM (written only as a plan in dry mode): records still not placed after the
gazetteer, with a non-empty title or description, go in batches of N (default
10) as compact field JSON `{"id", "title", "description"}` to an
OpenAI-compatible chat API on the DHinfra cluster. The model returns places
as exact substrings with field, role (depicted|creation|current|unassigned)
and a granularity guess. Dry mode (no `DHINFRA_BASE_URL`/`DHINFRA_API_KEY`,
or `--dry-run`) writes the planned requests to
`data/spacetime/<sample>/extract/planned-<run>.jsonl` and an estimate of
characters per record; chars/4 is reported as a rough token proxy, not a
measurement.

Live mode (not exercised in this repository yet) calls the API with
temperature 0 and seed 0, the model from `DHINFRA_MODEL`, a JSON schema
response format when `DHINFRA_JSON_SCHEMA=1`, freezes each record's answer in
`data/spacetime/<sample>/extract/cache/<key>.json` keyed by record id,
contentHash, prompt hash and model, writes a run node, and keeps only values
that occur verbatim and token-bounded in the named field. The span is
computed by code: first occurrence after a provider's boilerplate sentence,
else first occurrence. Rejections are logged with their reason.

The key is read from the environment, handed to the client constructor and
never written, printed or logged (CLAUDE.md, Rules).
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from pipeline._common import (
    canonical_json,
    display_path,
    read_jsonl,
    sample_out,
    sha256_text,
    write_json,
    write_jsonl,
)
from schema.producers import field_text

GAZETTEER_GRANULARITIES = frozenset({"settlement", "district", "street", "building", "address"})
MIN_NAME_LENGTH = 4
# Place names that are also common German words or name parts and would match
# wrongly in titles and descriptions; collected from the S1/S2 matches
# (2026-11-30) and kept short on purpose, each entry a reviewed case.
STOPLIST = frozenset(
    {
        "Neubau", "Landstraße", "Wieden", "Mitte", "Ende", "Essen", "Halle", "Kirchen", "Haus", "Berg",
        "Bruck", "Feld", "Stein", "Baden", "Rain", "Eben", "Hall", "Gries", "Weiden", "Zell", "Moos",
        "Lauf", "Brand", "Kappel", "Mark", "Elend", "Bergen", "Mauer", "Graben", "Markt", "Neustadt",
        "Altstadt", "Innere Stadt", "Vorstadt", "Kloster", "Schloss", "Garten", "Stadt", "Land", "Insel",
    }
)  # fmt: skip
GAZETTEER_FIELDS = ("title", "description", "subject")
SAMPLE_SIZE = 100
CONTEXT = 60
QUALIFIED = re.compile(r"^(?P<base>.+?)\s+\((?P<qualifier>[^()]+)\)$")
FIELDS = ("title", "description")
ROLES = ("depicted", "creation", "current", "unassigned")
GRANULARITY_GUESSES = (
    "country",
    "region",
    "settlement",
    "district",
    "street",
    "building",
    "address",
)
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
    return {
        "id": record["id"],
        "title": field_text(record["title"]),
        "description": description[start:].strip(),
    }


def cache_key(record: dict, model: str | None) -> str:
    """Frozen-answer key: record id, contentHash, prompt hash and model id."""
    return sha256_text(f"{record['id']}|{record['contentHash']}|{PROMPT_SHA256}|{model or 'unset'}")


def selected(records: list[dict]) -> list[dict]:
    return [r for r in records if field_text(r["title"]).strip() or field_text(r["description"]).strip()]


def batches(records: list[dict], size: int) -> list[list[dict]]:
    return [records[i : i + size] for i in range(0, len(records), size)]


def messages_for(batch: list[dict]) -> list[dict]:
    user = json.dumps([payload_record(r) for r in batch], ensure_ascii=False, separators=(",", ":"))
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


def credentials_present() -> bool:
    return bool(os.environ.get("DHINFRA_BASE_URL")) and bool(os.environ.get("DHINFRA_API_KEY"))


def plan(sample: str, records: list[dict], batch_size: int, out: Path) -> dict:
    """Write the planned requests of a dry run and return the estimate."""
    run_id = f"{sample}-{PROMPT_SHA256[:12]}"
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
        "userCharsTotal": sum(payload_chars),
        "systemPromptChars": len(SYSTEM_PROMPT),
        "roughTokensPerRecordCharsDiv4": round((per_record + len(SYSTEM_PROMPT) / batch_size) / 4, 1),
        "tokenNote": "chars/4 is a planning proxy, not a measured token count",
        "planned": display_path(path),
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
    kwargs = {
        "model": model,
        "messages": messages_for(batch),
        "temperature": 0,
        "seed": 0,
    }
    if json_schema:
        kwargs["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "places", "schema": RESPONSE_SCHEMA},
        }
    response = client.chat.completions.create(**kwargs)
    return response.choices[0].message.content or ""


def process_batches(
    client,
    model: str,
    records: list[dict],
    batch_size: int,
    json_schema: bool,
    out: Path,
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
        "kp:cache": display_path(cache_dir),
    }
    return {"run": run_node, "kept": kept, "rejected": rejected, "errors": errors}


def placed_records(sample: str) -> tuple[set[str], set[str]]:
    """(records placed with coordinates in a non-current role, records with any non-current place)."""
    out = sample_out(sample)
    resolution = json.loads((out / "resolution.json").read_text(encoding="utf-8"))
    placed, structured = set(), set()
    for row in read_jsonl(out / "mentions.jsonl"):
        for mention in row["mentions"]:
            if mention["predicate"] == "kp:currentPlace" or not mention["placeKey"]:
                continue
            resolved = resolution.get(mention["placeKey"]) or {}
            if not resolved.get("isPlace"):
                continue
            structured.add(row["id"])
            if resolved.get("hasGeo"):
                placed.add(row["id"])
    return placed, structured


def gazetteer_names(sample: str) -> tuple[dict[str, tuple[str, str | None]], dict]:
    """Searchable name -> (place id, required qualifier), and what was left out."""
    out = sample_out(sample)
    entities = {e["@id"]: e for e in read_jsonl(out / "entities.jsonl")}
    resolution = json.loads((out / "resolution.json").read_text(encoding="utf-8"))
    names: dict[str, set[tuple[str, str | None]]] = {}
    skipped: dict = {
        "coarseOrUnknownGranularity": 0,
        "tooShortOrLowercase": 0,
        "stoplist": set(),
        "ambiguous": [],
    }

    def add(name: str, place_id: str) -> None:
        name = " ".join(name.split())
        qualifier = None
        if match := QUALIFIED.match(name):
            name, qualifier = match["base"], match["qualifier"]
        if len(name) < MIN_NAME_LENGTH or not name[:1].isupper():
            skipped["tooShortOrLowercase"] += 1
            return
        if name in STOPLIST:
            skipped["stoplist"].add(name)
            return
        names.setdefault(name, set()).add((place_id, qualifier))

    with_geo = [pid for pid, e in entities.items() if "schema:geo" in e]
    usable = {pid for pid in with_geo if entities[pid].get("kp:granularity") in GAZETTEER_GRANULARITIES}
    skipped["coarseOrUnknownGranularity"] = len(with_geo) - len(usable)
    for pid in sorted(usable):
        add(entities[pid]["schema:name"], pid)
    for row in read_jsonl(out / "places.jsonl"):
        resolved = resolution.get(row["key"]) or {}
        if resolved.get("placeId") in usable and not row["candidateOnly"]:
            add(row["name"], resolved["placeId"])
    result = {}
    for name, targets in sorted(names.items()):
        places = sorted({pid for pid, _ in targets})
        if len(places) > 1:
            skipped["ambiguous"].append(name)
            continue
        qualifiers = {q for _, q in targets}
        # A name known both bare and qualified needs no qualifier.
        result[name] = (
            places[0],
            None if None in qualifiers else sorted(qualifiers)[0],
        )
    skipped["stoplist"] = sorted(skipped["stoplist"])
    return result, skipped


def name_pattern(names: dict) -> re.Pattern | None:
    """One alternation, longest names first, bounded by non-alphanumeric characters
    (the boundary `validate_statement` checks)."""
    if not names:
        return None
    alternation = "|".join(re.escape(n) for n in sorted(names, key=lambda n: (-len(n), n)))
    return re.compile(rf"(?<![^\W_])(?:{alternation})(?![^\W_])")


def gazetteer_sample(sample: str, proposals: list[dict], size: int = SAMPLE_SIZE) -> list[dict]:
    """A deterministic sample of matches for a precision check: the first `size` records by sha256 of the id.

    Each row holds record id, provider, field, verbatim, the matched place and
    its name, and the field text 60 characters either side of the match.
    """
    out = sample_out(sample)
    by_record: dict[str, list[dict]] = {}
    for proposal in proposals:
        by_record.setdefault(proposal["recordId"], []).append(proposal)
    chosen = sorted(by_record, key=sha256_text)[:size]
    wanted = set(chosen)
    records = {r["id"]: r for r in read_jsonl(out / "records.jsonl") if r["id"] in wanted}
    names = {e["@id"]: e["schema:name"] for e in read_jsonl(out / "entities.jsonl")}
    rows = []
    for record_id in chosen:
        record = records[record_id]
        for match in by_record[record_id]:
            text = field_text(record[match["sourceField"]])
            begin, end = match["span"]
            rows.append(
                {
                    "recordId": record_id,
                    "provider": record["provider"],
                    "sourceField": match["sourceField"],
                    "verbatim": match["verbatim"],
                    "placeId": match["placeId"],
                    "placeName": names.get(match["placeId"]),
                    "context": text[max(0, begin - CONTEXT) : end + CONTEXT],
                    "span": match["span"],
                }
            )
    return rows


def gazetteer_run(sample: str, names: dict) -> dict:
    """Run node of the deterministic gazetteer, identified by the hash of its names and settings."""
    settings = {
        "names": {name: list(target) for name, target in sorted(names.items())},
        "stoplist": sorted(STOPLIST),
        "minNameLength": MIN_NAME_LENGTH,
        "granularities": sorted(GAZETTEER_GRANULARITIES),
    }
    digest = sha256_text(canonical_json(settings))
    return {
        "@id": f"kp:run/{sample}-gazetteer-{digest[:12]}",
        "@type": "prov:Activity",
        "kp:producer": "rule:gazetteer-text",
        "kp:model": None,
        "kp:configSha256": digest,
        "prov:startedAtTime": None,
        "kp:cache": None,
    }


def llm_dry_run(sample: str, llm: dict) -> dict:
    """Run node of a dry LLM plan: nothing was sent, the prompt hash names what would be."""
    return {
        "@id": f"kp:run/{llm['run']}",
        "@type": "prov:Activity",
        "kp:producer": "llm:dhinfra",
        "kp:model": None,
        "kp:promptSha256": PROMPT_SHA256,
        "kp:temperature": 0,
        "kp:seed": 0,
        "kp:dryRun": True,
        "kp:plannedRequests": llm["requests"],
        "prov:startedAtTime": None,
        "kp:cache": llm["planned"],
    }


def gazetteer_match(record: dict, names: dict[str, tuple[str, str | None]], pattern: re.Pattern) -> list[dict]:
    """Token-bounded, exact-case matches of gazetteer names in title and description."""
    context = "\n".join(
        [
            *record["title"],
            *record["description"],
            *record["spatial"],
            *record["subject"],
        ]
    )
    found, seen = [], set()
    for field in GAZETTEER_FIELDS:
        text = field_text(record[field])
        start = boilerplate_end(text, record["providerSlug"]) if field == "description" else 0
        # The holding institution's own name ("Volkskundemuseum Wien") names no place of the object.
        own = (
            [(m.start(), m.end()) for m in re.finditer(re.escape(record["provider"]), text)]
            if record["provider"]
            else []
        )
        for match in pattern.finditer(text, start):
            if any(b <= match.start() < e for b, e in own):
                continue
            name = match.group(0)
            place_id, qualifier = names[name]
            if qualifier and token_bounded_find(context, qualifier, 0) < 0:
                continue
            if place_id in seen:
                continue
            seen.add(place_id)
            found.append(
                {
                    "recordId": record["id"],
                    "placeId": place_id,
                    "verbatim": name,
                    "sourceField": field,
                    "span": [match.start(), match.end()],
                    "qualifier": qualifier,
                }
            )
    return found


def run(sample: str, batch_size: int = 10, dry_run: bool = False, offline: bool = False) -> dict:
    """Gazetteer, then the LLM step (a dry plan unless credentials are set) for a sample."""
    out = sample_out(sample)
    extract_out = out / "extract"
    placed, structured = placed_records(sample)
    names, skipped = gazetteer_names(sample)
    pattern = name_pattern(names)
    proposals, gained, still_open, candidates = [], set(), [], 0
    for record in read_jsonl(out / "records.jsonl"):
        if record["id"] in placed:
            continue
        candidates += 1
        matches = gazetteer_match(record, names, pattern) if pattern else []
        proposals.extend(matches)
        if matches:
            gained.add(record["id"])
        else:
            still_open.append(record)
    run_node = gazetteer_run(sample, names)
    for proposal in proposals:
        proposal["run"] = run_node["@id"]
    write_jsonl(out / "gazetteer.jsonl", proposals)
    write_jsonl(out / "gazetteer-sample.jsonl", gazetteer_sample(sample, proposals))
    pending = selected(still_open)
    if dry_run or not credentials_present():
        llm = plan(sample, pending, batch_size, extract_out)
    else:
        llm = _live(sample, pending, batch_size, offline, extract_out)
    runs = [run_node]
    if llm["mode"] == "dry":
        runs.append(llm_dry_run(sample, llm))
    reconcile_run = out / "reconcile-run.json"
    if reconcile_run.exists():
        runs.insert(0, json.loads(reconcile_run.read_text(encoding="utf-8")))
    write_jsonl(out / "runs.jsonl", runs)
    report = {
        "sample": sample,
        "gazetteer": {
            "run": run_node["@id"],
            "names": len(names),
            "namesWithQualifier": sum(1 for _, q in names.values() if q),
            "skipped": skipped,
            "recordsNotPlaced": candidates,
            "recordsNotPlacedWithoutStructuredPlace": candidates - len(structured - placed),
            "proposals": len(proposals),
            "recordsGained": len(gained),
            "recordsGainedWithoutStructuredPlace": len(gained - structured),
            "proposalsByField": dict(Counter(p["sourceField"] for p in proposals).most_common()),
            "sample": display_path(out / "gazetteer-sample.jsonl"),
        },
        "llm": llm,
    }
    write_json(out / "extract-report.json", report)
    return report


def _live(sample: str, records: list[dict], batch_size: int, offline: bool, extract_out: Path) -> dict:
    model = os.environ.get("DHINFRA_MODEL")
    if not model:
        raise SystemExit("FEHLER DHINFRA_MODEL is not set; set it before a live extract run.")
    client = None
    if not offline:
        from openai import OpenAI  # lazy: dry mode and tests run without the SDK

        client = OpenAI(
            base_url=os.environ["DHINFRA_BASE_URL"],
            api_key=os.environ["DHINFRA_API_KEY"],
        )
    result = process_batches(
        client,
        model,
        records,
        batch_size,
        os.environ.get("DHINFRA_JSON_SCHEMA") == "1",
        extract_out,
    )
    write_jsonl(extract_out / "llm.jsonl", result["kept"])
    write_jsonl(extract_out / "rejected.jsonl", result["rejected"])
    write_jsonl(extract_out / "runs.jsonl", [result["run"]])
    return {
        "mode": "live" if client else "offline-replay",
        "sample": sample,
        "records": len(records),
        "kept": len(result["kept"]),
        "rejected": len(result["rejected"]),
        "errors": result["errors"],
    }
