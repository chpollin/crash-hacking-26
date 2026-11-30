"""Stage 5: places from title, description and subject, first by a deterministic gazetteer, then by the cluster LLM.

Input: `data/spacetime/<sample>/` records, mentions, resolution and entities of
stages 1 to 4. Only records that are not yet placed take part, where placed
means a place statement in a role other than `kp:currentPlace` whose entity
has authority coordinates. The current place is left out because it mostly
names the holding institution (MAK, Salzburg Museum) or a shelfmark.

Gazetteer (`rule:gazetteer-text`, written to `gazetteer.jsonl`): the names of
the places stage 4 resolved with coordinates at granularity settlement or
finer are searched in title, description and subject, exact case and
token-bounded, outside the Graz Museum boilerplate sentence. A name must have
at least four characters, must not be a placeholder, must not stand for two
different places, and must not be in STOPLIST (place names that are also
common German words, collected from the S1/S2 matches). A GND name with a
qualifier, "Herrengasse (Graz)", is searched as "Herrengasse" and counts only
when the qualifier "Graz" occurs in the same record. A building without such
a qualifier ("Künstlerhaus", a GeoNames building) takes as qualifier the
nearest resolved settlement of the sample within BUILDING_RADIUS_KM of its
authority coordinates, so the Vienna "Künstlerhaus" needs "Wien" in the
record; a building with no settlement nearby is not searched.

A match is dropped (and counted by reason in the report) when its context
shows it does not place the object; the patterns come from the agentic reviews of
the S2 gazetteer sample (2026-11-30: 20 false positives in 106 matches, then 8 in
42 further matches), generalised to the class each false match stands for:
- `district-name`: "Wien Umgebung" is a district, not Wien;
- `compound-part`: the second part of a hyphen compound ("Hessen-Darmstadt");
- `person-origin`: "aus/von <Ort>" in a portrait title, "geb./gest. ... in
  <Ort>", "<Ort> geboren", a place after a titled person ("Prof. Eduard
  Novotny, Wien"), an office held at a place ("Bischof Lupus von Regensburg",
  "Lord Mayor of London") and "<Name>, aus <Ort>";
- `quoted-title`: inside a quoted work title ("Eine Nacht in Venedig", „…“,
  "…", »…«), unless the quote opens the field value or is marked
  "(Originaltitel)", which is the object's own title;
- `imprint`: publisher and printer phrases, also after "in" and across the
  "//" separators of a description ("Verlag Franz Schemm in Nürnberg", "Druck //
  Leopold Türkel, Wien", "gedr. in Prag"), a periodical before the place unless
  "in/zu/bei" follows it ("Illustrirte Frauen-Zeitung, Berlin"), plate and edition
  numbers after it ("Josef Weinberger Leipzig (1897, Plattennummer 888)"), and
  citations: a description's "<Ort>[, ]<Jahr>" closing a clause ("Karl Baedeker:
  Konstantinopel … Leipzig, 1905.", "Weinberger, Wien 1899."), "Amsterdam o. J.";
- `provenance`: a place inside or after the name of a holding or owning body
  ("Schatzkammer zu Wien", "Staatl. Kunstsammlungen Dresden", "Israelitischen
  Kultusgemeinde Wien") and donation, purchase and restitution phrases
  ("Geschenk von …", "bei J. M. in London gekauft", "… restituiert");
- `theatre-an-der-wien`: "Theater an der Wien" names the river, not the city;
- `style-reference`: "im Stil von Pompeji";
- `conditional-name`: a name in CONDITIONAL_NAMES whose required context is
  missing ("Münster" is also the common noun for a minster);
- `land-not-city`: a Land name (LAND_NAMES) after a territory word ("des Landes
  Salzburg", "Erzstifft Salzburg") or after a place it qualifies: "Saalfelden,
  Salzburg", "Marktgemeinde St. Veit im Pongau, Salzburg", "St. Johann im Pongau
  (Salzburg)", "(Pinzgau, Salzburg)".
A qualifier counts also as adjective ("Wiener Secession"), unless the adjective
opens another known place name ("Wiener Neustadt").
Within one field value the most specific match wins: a match is dropped when
a finer match stands in the same value ("Wien I, Hofburg" keeps the Hofburg),
and a place after "bei" is dropped when another place precedes it ("Schloss
Laxenburg bei Wien"). A match becomes a statement with predicate `kp:place`,
origin `rule` (the rule claims the place; the authority supplies only the
coordinates), status `proposal`, `kp:verbatim` and `kp:span`; the gazetteer
never confirms.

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
import math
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
# Finest first; a match is dropped when a finer one stands in the same field value.
FINENESS = ("address", "building", "street", "district", "settlement")
BUILDING_RADIUS_KM = 15.0
# Land names that after "<place>, " or "<place> (" name the state, not the city.
LAND_NAMES = frozenset(
    {"Salzburg", "Tirol", "Kärnten", "Steiermark", "Vorarlberg", "Burgenland", "Niederösterreich", "Oberösterreich"}
)
# Names that are also common nouns: they match only with the context given here.
# "Münster" in "Freiburg im Breisgau, Münster und Mainz" is the minster (S2 agentic review).
CONDITIONAL_NAMES = {"Münster": re.compile(r"^\s*(?:\(\s*Westf|/\s*Westf|in Westf|i\.\s?W\.)")}
PORTRAIT = re.compile(r"\b(?:Porträt|Portrait|Bildnis|Brustbild)", re.IGNORECASE)
LIFE_EVENT = re.compile(
    r"\b(?:geb\.|geboren|gest\.|gestorb\.|gestorben|verst\.|verstorben)[^;()\n]{0,40}?\b(?:in|zu)\s+$"
)
TITLED_PERSON = re.compile(r"\b(?:Prof\.|Dr\.|Dir\.)\s[^,;()\n]{2,40},\s*$")
# An office held at a place names the person's seat, not the object's place:
# "Bischof Lupus von Regensburg", "Bürgermeister von Wien", "Lord Mayor of London".
# "in" is left out, because "Empfang Kaiser Franz Joseph I. in Wien" is the event's place.
OFFICE = re.compile(
    r"\b(?:Bischof|Erzbischof|Fürstbischof|Bürgermeister|Mayor|Präsident|Oberjurist|Rabbiner|Oberrabbiner|"
    r"Herzog|Herzogin|Graf|Gräfin|Abt)\b[^,;()\n]{0,30}?\s(?:von|of|zu)\s+$"
)
# A person named before "aus <Ort>": "H.Simon, aus Breslau" gives the person's origin.
NAMED_ORIGIN = re.compile(r"[A-ZÄÖÜ][\w.]+,\s*aus\s+$")
QUOTES = re.compile(r'„[^“”"\n]*[“”"]|“[^”\n]*”|»[^«\n]*«|«[^»\n]*»|"[^"\n]*"')
# Publisher and printer words make the following place an imprint, also after
# "in" ("Verlag Franz Schemm in Nürnberg", "Universal Edition in London").
PRINTER = re.compile(r"[Vv]erlag|\bDruck\b|\bDruckerei|[Bb]uchdruck|gedruckt|\bgedr\.|\bEdition\b|[Hh]erausgegeben")
# A territory word before a Land name makes it the state: "des Landes Salzburg",
# "des Hochen Erzstifft Salzburg", "Hochfürst: Salzburg".
TERRITORY = re.compile(r"\b(?:Land(?:es)?|Erzstif+t\w*|Hochstif+t\w*|Erzbistums?|Herzogtums?|Fürstentums?|Hochf\w*[.:]?)\s+$")
# A periodical before a place is an imprint, but "Zeitung ...: Der Brand in Wien"
# names what an illustration shows, so after "in", "zu" or "bei" the place stays.
PERIODICAL = re.compile(r"Society|Zeitung|Zeitschrift|Journal")
# Plate and edition numbers after a place mark a music imprint:
# "Josef Weinberger Leipzig (1897, Plattennummer 888)", "Universal Edition (London, nach 1952, UE 946 L W)".
PLATE_NUMBER = re.compile(r"(?:Platten|Verlags)-?(?:nummer|nr)|\bUE\s?\d", re.IGNORECASE)
# A bibliographic "<Ort> <Jahr>" closing a citation in a description: "Leipzig, 1905.",
# "Weinberger, Wien 1899.", "Leipzig und Winterthur 1778.", "München-Basel-Wien 1970",
# "Antwerpen 1576–1587.", "Wien 1911.Tafel 101", "Augsburg 1908, 1 Bd.". The year must
# close the clause, so "Wien 1945 und 1946" on a banknote and the title "Florenz 1598,
# anlässlich ..." (titles are not searched for this) stay.
IMPRINT_YEAR = re.compile(
    r"^(?:[-–][A-ZÄÖÜ][\w.]*)*(?:\s+(?:und|u\.)\s+[A-ZÄÖÜ][\w.]*)?,?\s+1[4-9]\d\d(?:\s?[-–/]\s?1?\d{2,3})?"
    r"(?:\s*(?:[.;|)\]]|$)|,\s*(?:\d|S\.|Bd\.|Nr\.|Kopf|Taf)|\.?Tafel)"
)
# A place inside or after the name of a holding or owning body; the word may end a
# compound ("Staatl. Kunstsammlungen Dresden", "Israelitischen Kultusgemeinde Wien").
HOLDING = re.compile(
    r"(?i:museums?|múzeum|muzéum|gallery|galerie|pinakothek|sammlung|sammlungen|schatzkammer|"
    r"domschatz|bibliothek|archiv|kultusgemeinde)\b[^,;()\n]{0,25}?(?:,\s*|\s+(?:in|zu|aus)\s+|\s+)$"
    r"|\bIKG\s+$"
)
PROVENANCE = re.compile(
    r"Geschenk|geschenkt|Spende|gestiftet|Nachlass|(?:an|ge)kauft|erworben|Auktion|Auction|übereignet|restituiert"
)
# A citation: "Amsterdam o. J.", or a year after the place where a page, number or
# volume follows or precedes ("Bd. 2, München 1624, S. 29"); an event "Florenz 1598" stays.
CITATION_AFTER = re.compile(r"^,?\s+(?:o\.\s?J\.|1[4-9]\d\d\b,?\s*(?:S\.|Nr\.|Seite|Bd\.|Taf))")
CITATION_BEFORE = re.compile(r"\b(?:Bd\.|Vol\.|Seite|Aufl\.|Nr\.)")
MUNICIPALITY = re.compile(r"(?:Markt|Stadt)?[Gg]emeinde\s+[^,;()\n]{1,40}?[,(]\s*$")
# Labels before a quote that is the object's own title or inscription.
OWN_TEXT_LABEL = re.compile(r"(?:Originaltitel|Titel|datiert|Aufschrift|Beschriftung|Inschrift)\s*:?\s*$")
WINDOW = 60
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
    """Keep model values that occur verbatim in their field; span by code.

    A repeated value (same role, field and verbatim) is dropped as `duplicate`:
    its span and statement id would be the same, and stage 7 refuses a
    statement id twice.
    """
    kept, rejected, seen = [], [], set()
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
        if reason is None and (place["role"], field, verbatim) in seen:
            reason = "duplicate"
        if reason:
            rejected.append({"recordId": record["id"], "value": place, "reason": reason, "run": run})
            continue
        seen.add((place["role"], field, verbatim))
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
            except Exception as exc:  # noqa: BLE001 - foreign call: skip-and-log, never abort the run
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


def _km(a: dict, b: dict) -> float:
    """Great-circle distance in km between two schema:geo nodes."""
    lat1, lon1 = math.radians(a["schema:latitude"]), math.radians(a["schema:longitude"])
    lat2, lon2 = math.radians(b["schema:latitude"]), math.radians(b["schema:longitude"])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def building_qualifier(entity: dict, settlements: list[dict]) -> str | None:
    """Name of the nearest settlement within BUILDING_RADIUS_KM of a building, or None.

    Ties go to the name in sort order, so the result does not depend on file order.
    """
    near = [(round(_km(entity["schema:geo"], s["schema:geo"]), 3), s["schema:name"]) for s in settlements]
    near = [n for n in near if n[0] <= BUILDING_RADIUS_KM]
    return min(near)[1] if near else None


def gazetteer_names(sample: str) -> tuple[dict[str, tuple[str, str | None, str]], dict]:
    """Searchable name -> (place id, required qualifier, granularity), and what was left out."""
    out = sample_out(sample)
    entities = {e["@id"]: e for e in read_jsonl(out / "entities.jsonl")}
    resolution = json.loads((out / "resolution.json").read_text(encoding="utf-8"))
    names: dict[str, set[tuple[str, str | None]]] = {}
    skipped: dict = {
        "coarseOrUnknownGranularity": 0,
        "tooShortOrLowercase": 0,
        "stoplist": set(),
        "ambiguous": [],
        "buildingWithoutSettlement": set(),
    }
    with_geo = [pid for pid, e in entities.items() if "schema:geo" in e]
    # Only places the sample's own labels resolved to: an enclosing place
    # materialised for kp:within ("Inner city") is no name the records use.
    resolved_ids = {r["placeId"] for r in resolution.values() if r.get("placeId")}
    usable = {
        pid for pid in with_geo if entities[pid].get("kp:granularity") in GAZETTEER_GRANULARITIES and pid in resolved_ids
    }
    settlements = [
        entities[pid]
        for pid in sorted(with_geo)
        if entities[pid].get("kp:granularity") == "settlement" and pid in resolved_ids
    ]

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
        entity = entities[place_id]
        if qualifier is None and entity.get("kp:granularity") == "building":
            # A building name is a homonym across cities ("Künstlerhaus" in Wien and
            # Salzburg); it counts only beside the settlement it stands in.
            qualifier = building_qualifier(entity, settlements)
            if qualifier is None or qualifier in name:
                if qualifier is None:
                    skipped["buildingWithoutSettlement"].add(name)
                    return
                qualifier = None  # "Künstlerhaus Wien" carries its settlement itself
        names.setdefault(name, set()).add((place_id, qualifier))

    skipped["coarseOrUnknownGranularity"] = len(with_geo) - len(usable)
    rows = [row for row in read_jsonl(out / "places.jsonl")
            if (resolution.get(row["key"]) or {}).get("placeId") in usable and not row["candidateOnly"]]  # fmt: skip
    # Stage 4 drops a qualifier that repeats the enclosing place from the display name
    # ("Herrengasse" within Graz); a label the records qualify keeps its qualifier here.
    qualified = {(resolution[row["key"]]["placeId"], m["base"]) for row in rows if (m := QUALIFIED.match(row["name"]))}
    for pid in sorted(usable):
        if (pid, entities[pid]["schema:name"]) not in qualified:
            add(entities[pid]["schema:name"], pid)
    for row in rows:
        add(row["name"], resolution[row["key"]]["placeId"])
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
            None if None in qualifiers else min(qualifiers),
            entities[places[0]]["kp:granularity"],
        )
    skipped["stoplist"] = sorted(skipped["stoplist"])
    skipped["buildingWithoutSettlement"] = sorted(skipped["buildingWithoutSettlement"])
    return result, skipped


def known_place_names(sample: str) -> frozenset[str]:
    """Every place name of the sample, resolved or not, for the `land-not-city` test."""
    out = sample_out(sample)
    found = {e["schema:name"] for e in read_jsonl(out / "entities.jsonl")}
    found |= {row["name"] for row in read_jsonl(out / "places.jsonl")}
    return frozenset(QUALIFIED.sub(r"\g<base>", n) for n in found)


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


CONTEXT_PATTERNS = (
    PORTRAIT, LIFE_EVENT, TITLED_PERSON, OFFICE, NAMED_ORIGIN, QUOTES, PRINTER, PERIODICAL, PLATE_NUMBER,
    IMPRINT_YEAR, HOLDING, PROVENANCE, CITATION_AFTER, CITATION_BEFORE, OWN_TEXT_LABEL, MUNICIPALITY, TERRITORY,
    *CONDITIONAL_NAMES.values(),
)  # fmt: skip


def gazetteer_run(sample: str, names: dict) -> dict:
    """Run node of the deterministic gazetteer, identified by the hash of its names and settings."""
    settings = {
        "names": {name: list(target) for name, target in sorted(names.items())},
        "stoplist": sorted(STOPLIST),
        "minNameLength": MIN_NAME_LENGTH,
        "granularities": sorted(GAZETTEER_GRANULARITIES),
        # The context rules are part of the run's identity: a changed pattern is a new run.
        "contextRules": [p.pattern for p in CONTEXT_PATTERNS],
        "landNames": sorted(LAND_NAMES),
        "buildingRadiusKm": BUILDING_RADIUS_KM,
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


def _clause_before(text: str, begin: int, item_start: int, breaks: str = ";(/|") -> str:
    """Up to WINDOW characters before a match, cut at the last clause break of its field value.

    A closed bracket is no break ("Verlag von R Lechner (Wilh. Müller) Wien"), so
    brackets are masked before the break is searched.
    """
    before = text[max(item_start, begin - WINDOW) : begin]
    masked = re.sub(r"\([^()]*\)", lambda m: " " * len(m[0]), before)
    cut = max(masked.rfind(c) for c in breaks)
    return before[cut + 1 :] if cut >= 0 else before


def _quoted(text: str, begin: int, item_start: int, item_end: int) -> bool:
    """Whether the match lies inside a quoted work title of its field value.

    A quote that opens the value, follows "Originaltitel:", "datiert" or a
    similar label, or is followed by "(Originaltitel)" is the object's own
    title or inscription, which names what it shows, and does not count.
    """
    item = text[item_start:item_end]
    for quote in QUOTES.finditer(item):
        a, b = quote.start() + item_start, quote.end() + item_start
        if a < begin and b > begin:
            own = (
                not item[: quote.start()].strip()
                or OWN_TEXT_LABEL.search(item[: quote.start()])
                or re.match(r"\s*\(Originaltitel\)", item[quote.end() :])
            )
            return not own
    return False


def skip_reason(
    text: str, begin: int, end: int, name: str, field: str, known: frozenset[str] = frozenset()
) -> str | None:
    """Why a gazetteer match does not place the object, or None (reasons in the module docstring)."""
    item_start = text.rfind("\n", 0, begin) + 1
    item_end = text.find("\n", end)
    item_end = len(text) if item_end < 0 else item_end
    item = text[item_start:item_end]
    before, after = text[item_start:begin], text[end:item_end]
    clause = _clause_before(text, begin, item_start)
    if re.match(r"[\s-]*Umgebung\b", after):
        return "district-name"
    if before.endswith("-") and before[:-1][-1:].isalpha():
        return "compound-part"
    if name == "Wien" and before.endswith("an der "):
        return "theatre-an-der-wien"
    if name in CONDITIONAL_NAMES and not CONDITIONAL_NAMES[name].match(after):
        return "conditional-name"
    if (
        (re.search(r"\b(?:aus|von)\s+$", before) and PORTRAIT.search(item))
        or LIFE_EVENT.search(clause)
        or re.match(r"\s+(?:geboren|gestorben)\b", after)
        or TITLED_PERSON.search(clause)
        or OFFICE.search(clause)
        or NAMED_ORIGIN.search(before)
    ):
        return "person-origin"
    if _quoted(text, begin, item_start, item_end):
        return "quoted-title"
    sentence_start = not before.strip() or re.search(r"\.\s+$", before)
    # A printer's or publisher's word reaches over the "//" field separators of a
    # description ("Druck // Leopold Türkel, Wien"), so slashes do not cut its clause.
    wide = _clause_before(text, begin, item_start, ";(|")
    if (
        (field == "description" and sentence_start and re.match(r"\s?:\s", after))
        or PRINTER.search(wide)
        or (PERIODICAL.search(clause) and not re.search(r"\b(?:in|zu|bei)\s+$", before))
        or PLATE_NUMBER.search(re.split(r"[;|]", after, maxsplit=1)[0][:WINDOW])
        or (
            field == "description"
            and IMPRINT_YEAR.match(after)
            and not re.search(r"\b(?:in|im|zu|bei|aus|nach|von|vor|über|um)\s+$", before)
        )
        or (
            re.search(r"[,.]\s+$", before)
            and (CITATION_AFTER.match(after) or (CITATION_BEFORE.search(clause) and re.match(r",?\s+1[4-9]\d\d\b", after)))
        )
    ):
        return "imprint"
    if HOLDING.search(clause) or PROVENANCE.search(clause) or PROVENANCE.search(after[:WINDOW].split(".")[0]):
        return "provenance"
    if re.search(r"\bim\s+Stile?\s+(?:von|aus)\s+$", before):
        return "style-reference"
    if name in LAND_NAMES and _land_after_place(before, known):
        return "land-not-city"
    return None


def _land_after_place(before: str, known: frozenset[str]) -> bool:
    """Whether a Land name follows a place it qualifies, and so names the state.

    A territory word (TERRITORY); "Saalfelden, Salzburg" (a known place before the comma);
    "Marktgemeinde St. Veit im Pongau, Salzburg" (a municipality of any length);
    "(Pinzgau, Salzburg)" (inside a bracket after a place); "St. Johann im Pongau
    (Salzburg)" (a bracket after a capitalised word, the last of a multi-word name).
    """
    if TERRITORY.search(before):
        return True
    tail = before.rstrip()
    if not tail.endswith((",", "(")):
        return False
    words = re.sub(r"[(),.]", " ", tail).split()
    last = words[-1] if words else ""
    if tail.endswith("("):
        return last[:1].isupper()
    open_bracket = tail.rfind("(") > tail.rfind(")")
    return last in known or bool(MUNICIPALITY.search(before)) or (open_bracket and last[:1].isupper())


def qualifier_present(context: str, qualifier: str, known: frozenset[str] = frozenset()) -> bool:
    """Whether a record names the qualifier of a gazetteer name, as a word or as adjective.

    The adjective counts ("Wiener Secession", "Grazer Burg"), unless it opens the
    name of another place the sample knows: "Wiener Neustadt" does not name Wien.
    """
    if token_bounded_find(context, qualifier, 0) >= 0:
        return True
    adjective = qualifier + "er"
    at = token_bounded_find(context, adjective, 0)
    while at >= 0:
        following = re.match(r"\s+([A-ZÄÖÜ]\w*)", context[at + len(adjective) :])
        if not (following and f"{adjective} {following[1]}" in known):
            return True
        at = token_bounded_find(context, adjective, at + 1)
    return False


def _most_specific(found: list[dict], text_of: dict[str, str]) -> tuple[list[dict], int]:
    """Drop matches with a finer match, or an earlier match before "bei", in the same field value."""
    kept, dropped = [], 0
    by_item: dict[tuple[str, int], list[dict]] = {}
    for match in found:
        text = text_of[match["sourceField"]]
        by_item.setdefault((match["sourceField"], text.rfind("\n", 0, match["span"][0])), []).append(match)
    for matches in by_item.values():
        finest = min(FINENESS.index(m["granularity"]) for m in matches)
        first = min(m["span"][0] for m in matches)
        for match in matches:
            text = text_of[match["sourceField"]]
            near = re.search(r"\bbei\s+$", text[: match["span"][0]]) and match["span"][0] > first
            if FINENESS.index(match["granularity"]) > finest or near:
                dropped += 1
            else:
                kept.append(match)
    return kept, dropped


def gazetteer_match(
    record: dict,
    names: dict[str, tuple[str, str | None, str]],
    pattern: re.Pattern,
    known: frozenset[str] = frozenset(),
    skipped: Counter | None = None,
) -> list[dict]:
    """Token-bounded, exact-case matches of gazetteer names in title, description and subject.

    `skipped` counts the matches dropped by context (skip_reason) and by the
    most-specific rule.
    """
    skipped = Counter() if skipped is None else skipped
    context = "\n".join(
        [
            *record["title"],
            *record["description"],
            *record["spatial"],
            *record["subject"],
        ]
    )
    candidates, text_of = [], {}
    for field in GAZETTEER_FIELDS:
        text = text_of[field] = field_text(record[field])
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
            place_id, qualifier, level = names[name]
            if qualifier and not qualifier_present(context, qualifier, known):
                continue
            if reason := skip_reason(text, match.start(), match.end(), name, field, known):
                skipped[reason] += 1
                continue
            candidates.append(
                {
                    "recordId": record["id"],
                    "placeId": place_id,
                    "verbatim": name,
                    "sourceField": field,
                    "span": [match.start(), match.end()],
                    "qualifier": qualifier,
                    "granularity": level,
                }
            )
    kept, dropped = _most_specific(candidates, text_of)
    skipped["less-specific"] += dropped
    found, seen = [], set()
    for match in kept:
        if match["placeId"] in seen:
            continue
        seen.add(match["placeId"])
        del match["granularity"]
        found.append(match)
    return found


def run(sample: str, batch_size: int = 10, dry_run: bool = False, offline: bool = False) -> dict:
    """Gazetteer, then the LLM step (a dry plan unless credentials are set) for a sample."""
    out = sample_out(sample)
    extract_out = out / "extract"
    placed, structured = placed_records(sample)
    names, skipped = gazetteer_names(sample)
    known = known_place_names(sample)
    pattern = name_pattern(names)
    dropped: Counter = Counter()
    proposals, gained, still_open, candidates = [], set(), [], 0
    for record in read_jsonl(out / "records.jsonl"):
        if record["id"] in placed:
            continue
        candidates += 1
        matches = gazetteer_match(record, names, pattern, known, dropped) if pattern else []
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
            "namesWithQualifier": sum(1 for _, q, _ in names.values() if q),
            "matchesDropped": dict(sorted(dropped.items())),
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
