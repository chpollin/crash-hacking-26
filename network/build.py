"""Build the record network of the knowledge layer (pipeline stage 6): records, entities, relations, hubs.

Script pipeline regime: run from the repository root, never installed; it imports the helpers of
network/survey.py and network/record_graph.py, which share its directory.

Three inputs, each turned into record nodes in the shape of knowledge/data-model.md:
- `--source S0|S1|S2` reads a sample in export form, data/samples/<S>.jsonl (one line {"kp_id", "content": EDM
  aggregation}), and writes to data/network/<S>/ (`export_to_records`).
- no option reads the harvest: the Graz Museum EDM slice (data/graz-museum/records/*.json) and the OPEN search
  documents (data/open/*.jsonl.gz), and writes to data/network/ (`harvest_to_records`).
- `--graph PATH ...` reads data-model records of the pipeline (data/graph/<S>/ or
  tests/fixtures/pipeline/graph-sample.jsonl) and writes to --out.
- `--graph data/graph/<S> --source <S>` is the merged mode for stage 7 (`merged_records`): places and time come
  from the graph with spacetime's statement and entity ids, so kp:evidence and place bases resolve there. Persons,
  themes and field links come from the sample because the graph has no statements for them yet; they get no
  statement id and are cited in kp:sourceValues (record, source field, verbatim).
The first two are interim adapters with institution statements only. The spacetime operator's normalise stage
owns institution statements (knowledge/pipeline.md stage 1).

`project` is generic over data-model records. It writes records.jsonl (the records it read), entities.jsonl,
relations.jsonl, groups.jsonl, correspondence.jsonl, cited.jsonl, hubs.json and summary.json. Relation nodes follow the
section "Relation" of the data model: `kp:basis` is the shared entity id or field value, the statement ids it
rests on go to `kp:evidence` (proposed addition). A key shared by 2..PAIR_MAX records becomes record-record
relations, by PAIR_MAX+1..SPECIFIC records one group node (groups.jsonl) and one record-group relation per
member (`kp:target` kp:group/...), by more than SPECIFIC records a hub entry that is never expanded.

Design decisions and their origin:
- String-only entities are scoped per provider (`kp:<type>/<provider-slug>/<label-slug>`), because the survey
  showed spurious cross-provider string matches; only an authority URI joins across providers.
- Placeholder values (survey.PLACEHOLDERS, record_graph.PLACEHOLDER and UNKNOWN_QUALIFIED) make no statement,
  and entity URIs containing "placeholder" (Wien Museum placeholder#p1) are never used as identity.
- Every rule id the build emits is looked up: relation rules in the producer register of schema/producers.py
  (written as rule:<id>, which stage 7 validates), adapter rules in ADAPTER_RULES; an unknown id fails.
- Output is written in a deterministic order (sorted keys and records), so two runs are byte-identical;
  summary.json differs only in its build date.
- The full pair expansion up to SPECIFIC gave 2.35 million relations (1.2 GB) on the harvest of 2026-11-30;
  hence the group nodes above PAIR_MAX.

Usage: python network/build.py [--source S1] [--limit N] [--graph PATH ...] [--out DIR]
       python network/build.py --graph data/graph/S2 --source S2 --out data/network/S2
"""

from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import math
import re
import sys
import time
import unicodedata
from collections.abc import Iterable, Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the repository root, for schema/
from record_graph import (
    AUTHORITY_HOSTS,
    PLACEHOLDER,
    UNKNOWN_QUALIFIED,
    label_of,
    norm_uri,
    provider_of,
)
from survey import (
    LETTER_WORDS,
    NAME_LIKE,
    SPECIFIC,
    YEAR_SECONDS,
    keys_of,
    letter_edges,
    norm,
    place_like,
    read_jsonl_gz,
    usable,
)

from schema.producers import RELATION_RULES

OPEN = Path("data/open")
GRAZ = Path("data/graz-museum/records")
SAMPLES = Path("data/samples")
OUT = Path("data/network")
GRAZ_SLUG = "graz-museum"
PAIR_MAX = 10
# The "Surname, Forename" subject convention for addressees holds in the Wienbibliothek letters; Wien Museum
# writes comma lists of themes ("Burg, Schloß") and uses "Karte" for maps, which made spurious letter edges.
LETTER_PROVIDERS = frozenset({"wienbibliothek-im-rathaus"})
# Providers whose spatial field names the place of publication or writing (knowledge/plan.md, decision of
# 2026-11-30); the interim adapters give these places the role kp:publicationPlace.
PUBLICATION_PLACE_PROVIDERS = frozenset({"wienbibliothek-im-rathaus"})
# lobid GND records cached by the spacetime stage (data/spacetime/cache/lobid/<gnd id>.json, {"body": {"type"}}).
# The network reads them and never calls lobid itself (CLAUDE.md, API load rule).
LOBID_CACHE = Path("data/spacetime/cache/lobid")
DATE_FIELDS = (
    "created",
    "date",
    "issued",
    "temporal",
)  # order of knowledge/pipeline.md "Time spans"
YEAR = re.compile(r"(?<!\d)(\d{4})(?!\d)")
REFERENCE_FIELDS = ("isRelatedTo", "relation", "isReferencedBy")

# Relation rules: the ids and the relation type each produces come from the producer register
# (schema/producers.py RELATION_RULES), which stage 7 validates kp:rule against; this table only
# describes them, and an id missing from the register fails at import.
RELATION_RULE_NOTES = {
    "rule:same-place": "two records carry a place statement on the same entity or authority URI",
    "rule:same-creator": "two records carry a person statement from the creator field, or in merged mode the same creator value (kp:sourceValues), on the same entity or authority URI",
    "rule:same-subject": "two records carry a theme statement, or a person statement from the subject field, or in merged mode the same subject value (kp:sourceValues), on the same entity or authority URI",
    "rule:part-of": "two records of one provider give the same isPartOf value",
    "rule:stated-reference": "a record names another record of the input in isRelatedTo, relation or isReferencedBy (its isShownAt or Kulturpool URI)",
    "rule:same-digital-object": "two records give the same isShownBy URL",
    "rule:same-collecting-event": "two Preserved Specimen records of one provider name the same collector and the same dateMin",
    "rule:letter-edge": "a letter's creator is the sender and a name-like subject the addressee, kept only when the addressee's surname stands in the title (survey.letter_edges)",
}
if set(RELATION_RULE_NOTES) != set(RELATION_RULES):
    raise ImportError(f"relation rules differ from schema/producers.py: {sorted(set(RELATION_RULE_NOTES) ^ set(RELATION_RULES))}")
# Adapter rules classify the subject and spatial values of the interim adapters before any relation
# exists; they label no node of the graph and are only counted in summary.json.
ADAPTER_RULES = {
    "graz-gnd-entity-type": "a Graz Museum subject concept with a GND exactMatch is a person when its GND entity type is Person, a place when it is PlaceOrGeographicName, otherwise a theme (lobid record from the spacetime cache)",
    "graz-place-subject": "a Graz Museum subject concept without a GND entity type is a place when survey.place_like(label) holds, otherwise a theme",
    "letter-subject-person": "in a letter of a provider in LETTER_PROVIDERS, a name-like subject (Surname, Forename) is a person; other subjects are themes",
    "edm-entity-type": "an EDM subject entity of type Agent is a person, of type Place a place, otherwise a theme",
    "publication-place-provider": "the spatial value of a provider in PUBLICATION_PLACE_PROVIDERS is a kp:publicationPlace, otherwise a kp:place",
    "decade-bin": "a period statement for the decade of dateMin when dateMax - dateMin is at most 10 years",
    "decade-bin-created": "a period statement for the decade of the earliest four-digit year of the first date field when its years lie at most 10 apart",
}
RULES = {**RELATION_RULE_NOTES, **ADAPTER_RULES}
# Relation type of a statement by (predicate, source field); None as field matches every field.
STATEMENT_RELATION = {
    ("kp:place", None): ("kp:samePlace", "same-place"),
    ("kp:depictedPlace", None): ("kp:samePlace", "same-place"),
    ("kp:creationPlace", None): ("kp:samePlace", "same-place"),
    ("kp:currentPlace", None): ("kp:samePlace", "same-place"),
    ("kp:publicationPlace", None): ("kp:samePlace", "same-place"),
    ("kp:person", "creator"): ("kp:sameCreator", "same-creator"),
    ("kp:person", None): ("kp:sameSubject", "same-subject"),
    ("kp:theme", None): ("kp:sameSubject", "same-subject"),
}
LINK_RULE = {
    "kp:sameDigitalObject": "same-digital-object",
    "kp:sameCollectingEvent": "same-collecting-event",
    "kp:partOf": "part-of",
}
LINK_FIELD = {
    "kp:sameDigitalObject": "isShownBy",
    "kp:sameCollectingEvent": "creator/dateMin",
    "kp:partOf": "isPartOf",
}
# Weakest first, the order of kp:origin in knowledge/data-model.md; a relation takes the weakest of its evidence
# and, for every type outside STATED_TYPES, of the rule that matched the key.
ORIGIN_RANK = {"llm-agent": 0, "rule": 1, "authority": 2, "institution": 3}
COARSE_PLACE_LEVELS = frozenset({"country", "region"})
LAYER_PLACE_ROLES = frozenset({"kp:publicationPlace", "kp:currentPlace"})
# Only kp:references is stated by a record itself; every other type is a shared-key match that a rule makes, so
# the rule is part of what the relation rests on (origin at most `rule`, status `proposal`;
# knowledge/relations.md, Reliability).
STATED_TYPES = frozenset({"kp:references"})
# Recommendation of knowledge/relations.md, the default set by principle 6 of knowledge/plan.md until the human
# operator confirms it; summary.json counts what lies outside, and --candidates writes it too. sameCreator joins
# providers only on authority URIs by construction (string entities are provider-scoped). samePlace keeps the place
# roles below country and region level (kp:granularity of the graph's place entity), except publication places,
# which the recommendation keeps a separate layer, and current places, the holding location, which say where an
# object is kept rather than what it shows or where it was made.
RECOMMENDED = {
    "kp:sameCreator": "all",
    "kp:correspondence": "all",
    "kp:samePlace": "place roles below region",
    "kp:partOf": "all",
    "kp:sameCollectingEvent": "all",
    "kp:sameSubject": "within-provider",
    "kp:references": "none",
    "kp:sameDigitalObject": "none",
}
ENTITY_TYPE = {
    "place": "schema:Place",
    "person": "schema:Person",
    "theme": "skos:Concept",
    "period": "kp:Period",
}
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
JSON = {"ensure_ascii": False, "separators": (",", ":")}


def rule(rule_id: str) -> str:
    """The id a registered rule is written with: "rule:<id>" for a relation rule of the producer
    register, the plain id for an adapter rule; an unknown id is a contract violation and fails."""
    if f"rule:{rule_id}" in RELATION_RULES:
        return f"rule:{rule_id}"
    if rule_id not in ADAPTER_RULES:
        raise ValueError(
            f"unregistered rule id {rule_id!r}; register a relation rule in schema/producers.py RELATION_RULES, "
            "an adapter rule in network/build.py ADAPTER_RULES"
        )
    return rule_id


def linkable(value: object) -> bool:
    """False for every value that only says the value is missing or unknown."""
    if not isinstance(value, str) or not usable(value):
        return False
    v = norm(
        value
    )  # norm strips a trailing "(...)", so the qualified form is tested on the raw value
    return (
        not PLACEHOLDER.match(v)
        and not UNKNOWN_QUALIFIED.search(v)
        and not UNKNOWN_QUALIFIED.search(value.strip())
    )


def entity_label(kind: str, value: str) -> str:
    """Entity name of a source value. survey.norm strips a trailing "(...)", which is a role for persons
    ("(Fotograf)") but part of the name for places and themes ("Tummelplatz (Graz)")."""
    return norm(value) if kind == "person" else value.strip()


def slugify(label: str) -> str:
    folded = (
        unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode("ascii")
    )
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-") or "x"


def short_hash(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:16]


def local(term: str) -> str:
    return term.split(":", 1)[-1]


def ts_year(ts: int) -> int:
    """Calendar year of a Kulturpool epoch timestamp (seconds, negative before 1970).

    Exact through datetime; outside datetime's range (before year 1, some Albertina dates) the mean-year
    approximation of survey.year is used, which is exact enough for decade bins there."""
    try:
        return (EPOCH + timedelta(seconds=ts)).year
    except OverflowError:
        return math.floor(1970 + ts / YEAR_SECONDS)


def is_authority(uri: str) -> bool:
    return any(h in uri for h in AUTHORITY_HOSTS)


class Entities:
    """Registry of entity nodes, holding the per-provider label-to-id map that keeps string ids unique."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}
        self._by_label: dict[tuple[str, str, str], str] = {}

    def _add(
        self,
        eid: str,
        kind: str,
        label: str,
        same_as: Iterable[str] = (),
        source_uri: str | None = None,
    ) -> str:
        if eid not in self.nodes:
            node = {"@id": eid, "@type": ENTITY_TYPE[kind], "schema:name": label}
            if source_uri:
                node["kp:sourceUri"] = source_uri
            same = sorted(
                {norm_uri(u) for u in same_as if isinstance(u, str) and is_authority(u)}
            )
            if same:
                node["schema:sameAs"] = [
                    {
                        "@id": u,
                        "kp:origin": "institution",
                        "kp:status": "stated-by-source",
                    }
                    for u in same
                ]
            node["kp:humanVerified"] = False
            self.nodes[eid] = node
        return eid

    def string_entity(self, kind: str, provider: str, label: str) -> str:
        key = (kind, provider, label)
        if key in self._by_label:
            return self._by_label[key]
        eid = f"kp:{kind}/{provider}/{slugify(label)}"
        if (
            eid in self.nodes
        ):  # two labels fold to one slug: the later one gets a stable suffix
            eid = f"{eid}-{short_hash(label)[:6]}"
        self._by_label[key] = eid
        return self._add(eid, kind, label)

    def uri_entity(
        self,
        kind: str,
        provider: str,
        uri: str,
        label: str,
        same_as: Iterable[str] = (),
    ) -> str:
        """Entity named by an institution URI; an authority URI is global, a Graz URN keeps its uuid, others are provider-scoped."""
        if uri.startswith("urn:GrazMuseum"):
            eid = f"kp:{kind}/gm-{uri.rsplit(':', 1)[-1]}"
        elif is_authority(uri):
            eid = f"kp:{kind}/a-{short_hash(norm_uri(uri))[:12]}"
            same_as = [uri, *same_as]
        else:
            eid = f"kp:{kind}/{provider}/i-{short_hash(uri)[:12]}"
        return self._add(eid, kind, label, same_as, uri)

    def period(self, decade: int) -> str:
        eid = f"kp:period/decade-{decade}"
        if eid not in self.nodes:
            self.nodes[eid] = {
                "@id": eid,
                "@type": "kp:Period",
                "schema:name": f"{decade}s",
                "kp:begin": decade,
                "kp:end": decade + 9,
                "kp:humanVerified": False,
            }
        return eid

    def collection(self, slug: str, name: str) -> str:
        eid = f"kp:collection/{slug}"
        if eid not in self.nodes:
            self.nodes[eid] = {
                "@id": eid,
                "@type": "schema:Collection",
                "schema:name": name,
                "kp:aggregator": "Kulturpool",
                "kp:humanVerified": False,
            }
        return eid


# Interim adapters: harvest and export samples to data-model records


def _stmt(
    rid: str, n: int, predicate: str, obj: str, field: str, verbatim: str
) -> dict:
    return {
        "@id": f"kp:stmt/{rid}/{n}",
        "kp:predicate": predicate,
        "kp:object": obj,
        "kp:origin": "institution",
        "kp:status": "stated-by-source",
        "kp:sourceField": field,
        "kp:verbatim": verbatim,
        "kp:humanVerified": False,
    }


def _hash_fields(fields: dict) -> str:
    return hashlib.sha256(
        json.dumps(fields, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _record_node(
    uuid: str,
    title: str,
    provider: str,
    url: str | None,
    preview: str | None,
    rights: str | None,
    content_hash: str,
    retrieved: str | None,
) -> dict:
    """Record node without statements. Interim: the normalise stage owns contentHash and the rights decision."""
    return {
        "@id": f"kp:record/{uuid}",
        "@type": "schema:CreativeWork",
        "schema:identifier": uuid,
        "schema:name": title,
        "schema:provider": f"kp:collection/{provider}",
        "schema:url": url,
        "kp:preview": preview,
        "kp:objectRights": rights,
        "kp:contentHash": content_hash,
        "kp:retrieved": retrieved,
    }


def _is_letter(provider: str, title: str) -> bool:
    return (
        provider in LETTER_PROVIDERS
        and title.split(" ", 1)[0].rstrip(":") in LETTER_WORDS
    )


def _search_period(
    rid: str, n: int, doc: dict, ents: Entities, applied: collections.Counter
) -> dict | None:
    lo, hi = doc.get("dateMin"), doc.get("dateMax")
    if lo is None or hi is None or hi - lo > 10 * YEAR_SECONDS:
        return None
    applied[rule("decade-bin")] += 1
    # sourceField "dateMin/dateMax" mirrors kp:timeSpan and lies outside the statement enum (proposal to coordinator)
    return _stmt(
        rid,
        n,
        "kp:period",
        ents.period(ts_year(lo) // 10 * 10),
        "dateMin/dateMax",
        f"{lo}/{hi}",
    )


def _search_links(
    doc: dict, provider: str, statements: list[dict]
) -> list[tuple[str, str, str, list[str]]]:
    """Explicit links of a search document as (relation type, group key, basis value, evidence statement ids)."""
    links = []
    keys = keys_of(doc)
    for url in sorted(keys.get("same_isShownBy", ())):
        links.append(("kp:sameDigitalObject", url, url, []))
    for event in sorted(keys.get("collecting_event", ())):
        collector, day = event.rsplit("|", 1)
        evidence = [
            s["@id"]
            for s in statements
            if s["kp:sourceField"] == "creator" and norm(s["kp:verbatim"]) == collector
        ]
        key = f"kp:key/collecting-event/{provider}/{slugify(collector)}/{day}"
        links.append(("kp:sameCollectingEvent", key, key, evidence))
    for value in sorted({v.strip() for v in doc.get("isPartOf", []) if linkable(v)}):
        links.append(("kp:partOf", f"{provider}|{value}", value, []))
    return links


def _graz_record(
    path: Path, ents: Entities, applied: collections.Counter
) -> tuple[dict, list, list]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    doc, cho = raw["search"], raw["object"]["metadata"]["aggregatedCHO"]
    ents.collection(GRAZ_SLUG, doc["dataProvider"])
    rec = _search_record_node(doc, GRAZ_SLUG, raw.get("retrieved"))
    rid, stmts = doc["id"], []
    for agent in cho.get("creator", []):
        label = agent["prefLabel"][0]["@value"]
        if linkable(label):
            stmts.append(
                _stmt(
                    rid,
                    len(stmts),
                    "kp:person",
                    ents.uri_entity(
                        "person",
                        GRAZ_SLUG,
                        agent["id"],
                        norm(label),
                        [agent.get("exactMatch")],
                    ),
                    "creator",
                    label,
                )
            )
    for place in cho.get("spatial", []):
        label = place["prefLabel"][0]["@value"]
        if linkable(label):
            stmts.append(
                _stmt(
                    rid,
                    len(stmts),
                    "kp:place",
                    ents.uri_entity(
                        "place",
                        GRAZ_SLUG,
                        place["id"],
                        entity_label("place", label),
                        [place.get("exactMatch")],
                    ),
                    "spatial",
                    label,
                )
            )
    for concept in cho.get("subject", []):
        label = concept["prefLabel"][0]["@value"]
        if not linkable(label):
            continue
        applied[rule("graz-place-subject")] += 1
        kind, predicate = (
            ("place", "kp:place") if place_like(label) else ("theme", "kp:theme")
        )
        stmts.append(
            _stmt(
                rid,
                len(stmts),
                predicate,
                ents.uri_entity(
                    kind,
                    GRAZ_SLUG,
                    concept["id"],
                    entity_label(kind, label),
                    [concept.get("exactMatch")],
                ),
                "subject",
                label,
            )
        )
    period = _search_period(rid, len(stmts), doc, ents, applied)
    if period:
        stmts.append(period)
    rec["kp:statements"] = stmts
    return rec, _search_links(doc, GRAZ_SLUG, stmts), []


def _search_record_node(doc: dict, provider: str, retrieved: str | None) -> dict:
    fields = {
        f: doc.get(f) or []
        for f in ("title", "description", "creator", "subject", "spatial")
    }
    preview = (
        doc.get("previewImage") if doc.get("edmRightsReusePolicy") == "OPEN" else None
    )  # CC BY(-SA) needs attribution logic
    rec = _record_node(
        doc["id"],
        (doc.get("title") or [""])[0],
        provider,
        doc.get("isShownAt"),
        preview,
        doc.get("edmRightsName"),
        _hash_fields(fields),
        retrieved,
    )
    lo, hi = doc.get("dateMin"), doc.get("dateMax")
    if lo is not None and hi is not None:
        rec["kp:timeSpan"] = {
            "kp:begin": ts_year(lo),
            "kp:end": ts_year(hi),
            "kp:origin": "institution",
            "kp:sourceField": "dateMin/dateMax",
        }
    return rec


def _search_record(
    doc: dict, provider: str, ents: Entities, applied: collections.Counter
) -> tuple[dict, list, list]:
    ents.collection(provider, doc.get("dataProvider") or provider)
    rec = _search_record_node(doc, provider, doc.get("_retrieved"))
    rid, stmts = doc["id"], []
    for value in doc.get("creator", []):
        if linkable(value):
            stmts.append(
                _stmt(
                    rid,
                    len(stmts),
                    "kp:person",
                    ents.string_entity("person", provider, norm(value)),
                    "creator",
                    value,
                )
            )
    for value in doc.get("spatial", []):
        if linkable(value):
            stmts.append(
                _stmt(
                    rid,
                    len(stmts),
                    place_role(provider, applied),
                    ents.string_entity("place", provider, entity_label("place", value)),
                    "spatial",
                    value,
                )
            )
    letter = _is_letter(provider, rec["schema:name"])
    for value in doc.get("subject", []):
        if not linkable(value):
            continue
        if letter and NAME_LIKE.match(norm(value)):
            applied[rule("letter-subject-person")] += 1
            stmts.append(
                _stmt(
                    rid,
                    len(stmts),
                    "kp:person",
                    ents.string_entity("person", provider, norm(value)),
                    "subject",
                    value,
                )
            )
        else:
            stmts.append(
                _stmt(
                    rid,
                    len(stmts),
                    "kp:theme",
                    ents.string_entity("theme", provider, entity_label("theme", value)),
                    "subject",
                    value,
                )
            )
    period = _search_period(rid, len(stmts), doc, ents, applied)
    if period:
        stmts.append(period)
    rec["kp:statements"] = stmts
    refs = sorted({norm_uri(str(v)) for v in doc.get("isReferencedBy", []) if v})
    return rec, _search_links(doc, provider, stmts), refs


def harvest_to_records(
    graz_dir: Path,
    open_dir: Path,
    limit: int | None,
    ents: Entities,
    inputs: dict,
    errors: list,
    applied: collections.Counter,
) -> Iterator[tuple[dict, list, list]]:
    """Yield (record, links, references) for the Graz EDM slice, then every OPEN provider file; a record id seen once is skipped."""
    seen: set[str] = set()
    graz_files = sorted(graz_dir.glob("*.json")) if graz_dir.exists() else []
    if limit:
        graz_files = graz_files[:limit]
    for path in graz_files:
        try:
            item = _graz_record(path, ents, applied)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            errors.append({"input": str(path), "error": repr(exc)})
            continue
        seen.add(item[0]["schema:identifier"])
        yield item
    if graz_files:
        inputs[f"{GRAZ_SLUG} (EDM slice)"] = {
            "records": len(graz_files),
            "complete": limit is None,
        }
    for path in sorted(open_dir.glob("*.jsonl.gz")):
        provider = path.name.removesuffix(".jsonl.gz")
        count, skipped, gen = 0, 0, read_jsonl_gz(path, limit)
        while True:
            try:
                doc = next(gen)
            except (
                StopIteration
            ) as stop:  # read_jsonl_gz returns whether it reached a clean end of file
                complete = bool(stop.value)
                break
            if doc.get("id") in seen:
                skipped += 1
                continue
            try:
                item = _search_record(doc, provider, ents, applied)
            except (KeyError, IndexError, TypeError) as exc:
                errors.append(
                    {"input": f"{path}#{count + skipped}", "error": repr(exc)}
                )
                continue
            seen.add(doc["id"])
            count += 1
            yield item
        inputs[path.name] = {
            "records": count,
            "already_read": skipped,
            "complete": complete,
        }


def _as_list(raw: object) -> list:
    return [] if raw is None else raw if isinstance(raw, list) else [raw]


def gnd_kind(entity: dict | None, cache: Path | None = None) -> str | None:
    """Kind of a concept by the entity type of its GND exactMatch, from the cached lobid record; None when the
    concept has no GND link or the record is not cached. Principle 3 of knowledge/plan.md: a role or kind only
    where the data show it, here the authority instead of the label."""
    cache = cache or LOBID_CACHE
    for uri in _as_list((entity or {}).get("exactMatch")):
        if not isinstance(uri, str) or "d-nb.info/gnd/" not in uri:
            continue
        path = cache / f"{uri.rstrip('/').rsplit('/', 1)[-1]}.json"
        if not path.exists():
            return None
        types = set(
            json.loads(path.read_text(encoding="utf-8")).get("body", {}).get("type", [])
        )
        if types & {"Person", "DifferentiatedPerson"}:
            return "person"
        return "place" if "PlaceOrGeographicName" in types else "theme"
    return None


def _export_values(cho: dict, fld: str) -> list[tuple[str, dict | None]]:
    """(label, entity dict or None) per value of an EDM element, one per distinct label; literals and {"@value"} give None."""
    out, labels = [], set()
    for x in _as_list(cho.get(fld)):
        label = label_of(x)
        if not isinstance(label, str) or label in labels:
            continue
        if isinstance(x, str) and x.startswith("http"):
            continue  # a bare URI is no label
        labels.add(label)
        out.append((label, x if isinstance(x, dict) and "id" in x else None))
    return out


def _export_entity(
    ents: Entities, kind: str, provider: str, label: str, entity: dict | None
) -> str:
    uri = entity.get("id") if entity else None
    if (
        not uri or "placeholder" in uri
    ):  # placeholder ids are record-local and never identify an entity
        return ents.string_entity(kind, provider, entity_label(kind, label))
    same = [*_as_list(entity.get("sameAs")), *_as_list(entity.get("exactMatch"))]
    return ents.uri_entity(kind, provider, uri, entity_label(kind, label), same)


def _export_period(
    rid: str, n: int, cho: dict, ents: Entities, applied: collections.Counter
) -> tuple[dict | None, dict | None]:
    """Interim time reading of the export form: four-digit years of the first date field. Stage 3 (timespan) owns this."""
    for fld in DATE_FIELDS:
        for label, _ in _export_values(cho, fld):
            years = [int(y) for y in YEAR.findall(label)]
            if not years:
                continue
            span = {
                "kp:begin": min(years),
                "kp:end": max(years),
                "kp:origin": "institution",
                "kp:sourceField": fld,
            }
            if max(years) - min(years) > 10:
                return None, span
            applied[rule("decade-bin-created")] += 1
            return _stmt(
                rid, n, "kp:period", ents.period(min(years) // 10 * 10), fld, label
            ), span
    return None, None


def export_retrieved(
    headers: Path = Path("data/raw/records_export_full.headers.txt"),
) -> str | None:
    """Retrieval time of the nightly export: the HTTP Date header saved with the download, as ISO 8601 UTC."""
    if not headers.exists():
        return None
    for line in headers.read_text(encoding="utf-8").splitlines():
        if line.lower().startswith("date:"):
            stamp = time.strptime(
                line.split(":", 1)[1].strip(), "%a, %d %b %Y %H:%M:%S GMT"
            )
            return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", stamp)
    return None


def _export_record(
    line: dict,
    ents: Entities,
    applied: collections.Counter,
    retrieved: str | None = None,
) -> tuple[dict, list, list]:
    content = line["content"]
    cho = content["aggregatedCHO"]
    name = provider_of(content)
    provider = slugify(name)
    ents.collection(provider, name)
    rid = line["kp_id"]
    title = next((label for label, _ in _export_values(cho, "title")), "")
    shown_by, shown_at = (
        x.get("id") if isinstance(x, dict) else x
        for x in (content.get("isShownBy"), content.get("isShownAt"))
    )
    rights = content.get("edmRights")
    open_object = isinstance(rights, str) and (
        "publicdomain/mark" in rights or "publicdomain/zero" in rights
    )
    fields = {
        f: [label for label, _ in _export_values(cho, f)]
        for f in ("title", "description", "creator", "subject", "spatial")
    }
    rec = _record_node(
        rid,
        title,
        provider,
        shown_at,
        shown_by if open_object else None,
        rights,
        _hash_fields(fields),
        retrieved,
    )
    stmts: list[dict] = []
    for label, entity in _export_values(cho, "creator"):
        if linkable(label):
            stmts.append(
                _stmt(
                    rid,
                    len(stmts),
                    "kp:person",
                    _export_entity(ents, "person", provider, label, entity),
                    "creator",
                    label,
                )
            )
    for label, entity in _export_values(cho, "spatial"):
        if linkable(label):
            stmts.append(
                _stmt(
                    rid,
                    len(stmts),
                    place_role(provider, applied),
                    _export_entity(ents, "place", provider, label, entity),
                    "spatial",
                    label,
                )
            )
    letter = _is_letter(provider, title)
    for label, entity in _export_values(cho, "subject"):
        if not linkable(label):
            continue
        etype = entity.get("type") if entity else None
        if provider == GRAZ_SLUG and (by_gnd := gnd_kind(entity)):
            applied[rule("graz-gnd-entity-type")] += 1
            kind = by_gnd
        elif provider == GRAZ_SLUG:
            applied[rule("graz-place-subject")] += 1
            kind = "place" if place_like(label) else "theme"
        elif letter and NAME_LIKE.match(norm(label)):
            applied[rule("letter-subject-person")] += 1
            kind = "person"
        elif etype in ("Agent", "Place"):
            applied[rule("edm-entity-type")] += 1
            kind = "person" if etype == "Agent" else "place"
        else:
            kind = "theme"
        stmts.append(
            _stmt(
                rid,
                len(stmts),
                f"kp:{kind}",
                _export_entity(ents, kind, provider, label, entity),
                "subject",
                label,
            )
        )
    period, span = _export_period(rid, len(stmts), cho, ents, applied)
    if span:
        rec["kp:timeSpan"] = span
    if period:
        stmts.append(period)
    rec["kp:statements"] = stmts
    links = []
    if isinstance(shown_by, str) and shown_by:
        links.append(
            (
                "kp:sameDigitalObject",
                shown_by,
                shown_by,
                [_source_ref(f"kp:record/{rid}", "isShownBy", shown_by)],
            )
        )
    for label, _ in _export_values(cho, "isPartOf"):
        if linkable(label):
            links.append(
                (
                    "kp:partOf",
                    f"{provider}|{label.strip()}",
                    label.strip(),
                    [_source_ref(f"kp:record/{rid}", "isPartOf", label)],
                )
            )
    refs = set()
    for fld in REFERENCE_FIELDS:
        for x in _as_list(cho.get(fld)):
            uri = x.get("id") if isinstance(x, dict) else x
            if isinstance(uri, str) and uri.startswith("http"):
                refs.add(norm_uri(uri))
    return rec, links, sorted(refs)


def export_to_records(
    path: Path,
    limit: int | None,
    ents: Entities,
    inputs: dict,
    errors: list,
    applied: collections.Counter,
) -> Iterator[tuple[dict, list, list]]:
    """Yield (record, links, references) for a sample in export form, one JSON object per line."""
    count = 0
    retrieved = export_retrieved()
    with path.open(encoding="utf-8") as fh:
        for i, text in enumerate(fh):
            if limit and count >= limit:
                break
            try:
                item = _export_record(json.loads(text), ents, applied, retrieved)
            except (
                KeyError,
                IndexError,
                TypeError,
                AttributeError,
                json.JSONDecodeError,
            ) as exc:
                errors.append({"input": f"{path}#{i}", "error": repr(exc)})
                continue
            count += 1
            yield item
    inputs[path.name] = {"records": count, "complete": limit is None}


def read_graph(
    paths: list[Path], ents: Entities, inputs: dict, errors: list
) -> Iterator[tuple[dict, list, list]]:
    """Yield data-model records from JSONL shards or directories of them; entity nodes in the same files are registered."""
    files: list[Path] = []
    for p in paths:
        files += (
            sorted(f for f in p.iterdir() if f.suffix in (".jsonl", ".jsonld", ".gz"))
            if p.is_dir()
            else [p]
        )
    records: list[dict] = []
    for f in files:
        opener = gzip.open if f.suffix == ".gz" else open
        n = 0
        with opener(f, "rt", encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                if not line.strip():
                    continue
                try:
                    node = json.loads(line)
                except json.JSONDecodeError as exc:
                    errors.append({"input": f"{f}#{i}", "error": repr(exc)})
                    continue
                if node.get("@type") == "schema:CreativeWork":
                    records.append(node)
                    n += 1
                elif "@id" in node:
                    ents.nodes[node["@id"]] = node
        inputs[str(f)] = {"records": n, "complete": True}
    for rec in (
        records
    ):  # entities only named by statements get a minimal node, named after the verbatim
        for s in rec.get("kp:statements", []):
            obj = s["kp:object"]
            if obj not in ents.nodes:
                kind = local(obj).split("/", 1)[0]
                ents.nodes[obj] = {
                    "@id": obj,
                    "@type": ENTITY_TYPE.get(kind, "kp:Entity"),
                    "schema:name": norm(s["kp:verbatim"]),
                    "kp:humanVerified": False,
                }
        provider = rec.get("schema:provider", "")
        if provider and provider not in ents.nodes:
            ents.collection(provider.split("/", 1)[1], provider.split("/", 1)[1])
        yield rec, [], []


SOURCE_REF = "src:"  # prefix of an evidence token that stands for a source value, not a graph statement
GRAPH_GAP_PREDICATES = (
    "kp:person",
    "kp:theme",
)  # statement kinds the graph does not carry yet


def _source_ref(rid: str, field: str, verbatim: str) -> str:
    return SOURCE_REF + json.dumps([rid, field, verbatim], ensure_ascii=False)


def _graph_period(rec: dict) -> dict | None:
    """Unminted period statement from the graph's time span, when it covers at most ten years."""
    span = rec.get("kp:timeSpan") or {}
    begin, end = span.get("kp:begin"), span.get("kp:end")
    if not isinstance(begin, int) or not isinstance(end, int) or end - begin > 10:
        return None
    return {
        "kp:predicate": "kp:period",
        "kp:object": f"kp:period/decade-{begin // 10 * 10}",
        "kp:origin": span.get("kp:origin", "institution"),
        "kp:status": "stated-by-source"
        if span.get("kp:origin", "institution") == "institution"
        else "proposal",
        "kp:sourceField": "kp:timeSpan",
        "kp:verbatim": span.get("kp:edtf") or f"{begin}/{end}",
    }


def merged_records(
    graph: list[Path],
    source: Path,
    limit: int | None,
    ents: Entities,
    inputs: dict,
    errors: list,
    applied: collections.Counter,
) -> Iterator[tuple[dict, list, list]]:
    """Graph records of stage 7 with their own statement and entity ids, completed from the sample.

    Places and time come only from the graph. Persons, themes and the field links (isPartOf, isShownBy,
    collecting event, references) come from the sample, because the graph has no statements for them yet; they
    get no statement id and are cited by record, source field and value (kp:sourceValues). Periods are derived
    from the graph's kp:timeSpan and cited the same way. Their entity ids stay network ids (proposal to spacetime).
    """
    graph_recs = {
        rec["@id"]: rec for rec, _, _ in read_graph(graph, ents, inputs, errors)
    }
    graph_nodes = set(ents.nodes)
    for rec, links, refs in export_to_records(
        source, limit, ents, inputs, errors, applied
    ):
        g = graph_recs.pop(rec["@id"], None)
        if g is None:
            errors.append(
                {
                    "input": rec["@id"],
                    "error": "record of the sample is missing in the graph",
                }
            )
            continue
        extra = []
        for st in rec["kp:statements"]:
            if st["kp:predicate"] in GRAPH_GAP_PREDICATES:
                extra.append({k: v for k, v in st.items() if k != "@id"})
        period = _graph_period(g)
        if period:
            ents.period(int(period["kp:object"].rsplit("-", 1)[1]))
            extra.append(period)
        merged = dict(g)
        merged["kp:statements"] = list(g.get("kp:statements", [])) + extra
        yield merged, links, refs
    for rid, g in sorted(graph_recs.items()):
        errors.append(
            {"input": rid, "error": "record of the graph is missing in the sample"}
        )
        yield g, [], []
    # Place and collection entities the sample adapter minted are not used: both come from the graph.
    for eid in [
        e
        for e in ents.nodes
        if e.startswith(("kp:place/", "kp:collection/")) and e not in graph_nodes
    ]:
        del ents.nodes[eid]


# Projection over data-model records (stage 6)


def statement_relation(stmt: dict) -> tuple[str, str] | None:
    predicate = stmt["kp:predicate"]
    return STATEMENT_RELATION.get(
        (predicate, stmt.get("kp:sourceField"))
    ) or STATEMENT_RELATION.get((predicate, None))


def place_role(provider: str, applied: collections.Counter) -> str:
    """Role of a spatial statement in the interim adapters; spacetime's normalise stage owns roles in the graph."""
    if provider in PUBLICATION_PLACE_PROVIDERS:
        applied[rule("publication-place-provider")] += 1
        return "kp:publicationPlace"
    return "kp:place"


def _join_key(ents: Entities, eid: str) -> str:
    """Relation key of an entity: its first authority URI when it has one (joins across providers), else its id."""
    same = sorted(s["@id"] for s in ents.nodes.get(eid, {}).get("schema:sameAs", []))
    return same[0] if same else eid


def _correspondence(rec: dict) -> list[tuple[str, str]]:
    """Sender -> addressee entity pairs of a letter, decided by survey.letter_edges on the record's own statements."""
    persons = [s for s in rec["kp:statements"] if s["kp:predicate"] == "kp:person"]
    pseudo = {
        "title": [rec.get("schema:name") or ""],
        "creator": [
            s["kp:verbatim"] for s in persons if s["kp:sourceField"] == "creator"
        ],
        "subject": [
            s["kp:verbatim"] for s in persons if s["kp:sourceField"] == "subject"
        ],
    }
    by_name: dict[tuple[str, str], str] = {}
    for s in persons:
        by_name.setdefault(
            (s["kp:sourceField"], norm(s["kp:verbatim"])), s["kp:object"]
        )
    return [
        (by_name[("creator", a)], by_name[("subject", b)])
        for a, b in letter_edges(pseudo)
    ]


def _write_jsonl(path: Path, rows: Iterable[dict]) -> int:
    n = 0
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, **JSON) + "\n")
            n += 1
    return n


def project(
    stream: Iterable[tuple[dict, list, list]],
    ents: Entities,
    out: Path,
    specific: int = SPECIFIC,
    pair_max: int = PAIR_MAX,
    candidates: bool = False,
) -> dict:
    """Write records, entities, relations, groups, correspondence, hubs; return the summary counts.

    By default only relations inside the recommendation of knowledge/relations.md (RECOMMENDED) are written;
    `candidates` writes every candidate type for measuring. Both count what lies outside the recommendation.

    A key shared by 2..pair_max records becomes record-record relations, by pair_max+1..specific records a group
    node with one record-group relation per member, by more than specific records a hub entry."""
    out.mkdir(parents=True, exist_ok=True)
    groups: dict[tuple[str, str], dict[str, list]] = collections.defaultdict(
        dict
    )  # (relationType, key) -> record -> evidence
    basis_of: dict[tuple[str, str], str] = {}
    key_entities: dict[str, set[str]] = collections.defaultdict(
        set
    )  # authority key -> entities carrying it
    provider_of_rec: dict[str, str] = {}
    letters: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    per_provider: dict[str, collections.Counter] = collections.defaultdict(
        collections.Counter
    )
    stmt_judgement: dict[str, tuple[str, str]] = {}
    stmt_predicate: dict[str, str] = {}
    references: list[tuple[str, str]] = []
    target_of: dict[str, str] = {}  # isShownAt or Kulturpool URI -> record
    with (
        (out / "records.jsonl").open("w", encoding="utf-8", newline="\n") as fh,
        (out / "cited.jsonl").open("w", encoding="utf-8", newline="\n") as cited_fh,
    ):
        for rec, links, refs in stream:
            minted = [st for st in rec.get("kp:statements", []) if "@id" in st]
            fh.write(json.dumps({**rec, "kp:statements": minted}, **JSON) + "\n")
            # Values without a graph statement, cited by record, field and verbatim; same line order as records.jsonl.
            unminted = [st for st in rec.get("kp:statements", []) if "@id" not in st]
            cited_fh.write(
                json.dumps({"@id": rec["@id"], "kp:statements": unminted}, **JSON)
                + "\n"
            )
            rid, prov = rec["@id"], rec.get("schema:provider", "")
            provider_of_rec[rid] = prov
            per_provider[prov]["records"] += 1
            for uri in (
                rec.get("schema:url"),
                f"https://id.kulturpool.at/{rec['schema:identifier']}",
            ):
                if uri:
                    target_of.setdefault(norm_uri(uri), rid)
            references += [(rid, r) for r in refs]
            for s in rec.get("kp:statements", []):
                per_provider[prov][f"statements {s['kp:predicate']}"] += 1
                if "@id" not in s:  # a value the graph has no statement for yet
                    s = {
                        **s,
                        "@id": _source_ref(rid, s["kp:sourceField"], s["kp:verbatim"]),
                    }
                stmt_judgement[s["@id"]] = (s["kp:origin"], s["kp:status"])
                rel = statement_relation(s)
                if rel:
                    join = _join_key(ents, s["kp:object"])
                    key = (
                        f"{s['kp:predicate']}|{join}"
                        if rel[0] == "kp:samePlace"
                        else join
                    )  # places join only within one role
                    groups[(rel[0], key)].setdefault(rid, []).append(s["@id"])
                    basis_of.setdefault((rel[0], key), join)
                    if key != s["kp:object"]:
                        key_entities[key].add(s["kp:object"])
                    stmt_predicate[s["@id"]] = s["kp:predicate"]
            for rtype, key, basis, evidence in links:
                for e in (
                    evidence
                ):  # a field value of the record itself, stated by the institution
                    stmt_judgement.setdefault(e, ("institution", "stated-by-source"))
                groups[(rtype, key)].setdefault(rid, []).extend(evidence)
                basis_of.setdefault((rtype, key), basis)
            for pair in sorted(set(_correspondence(rec))):
                letters[pair].append(rid)
    rule_of = (
        dict(STATEMENT_RELATION.values())
        | LINK_RULE
        | {"kp:references": "stated-reference"}
    )
    by_type: dict[str, collections.Counter] = collections.defaultdict(
        collections.Counter
    )
    hubs: list[dict] = []
    group_rows: list[dict] = []
    emitted: collections.Counter = collections.Counter()
    against: collections.Counter = collections.Counter()

    def judged(rtype: str, evidence: list[str]) -> tuple[str, str]:
        found = [stmt_judgement[s] for s in evidence]
        if rtype not in STATED_TYPES:
            found.append(("rule", "proposal"))
        origin = min(
            (o for o, _ in found), key=ORIGIN_RANK.__getitem__, default="institution"
        )
        status = (
            "stated-by-source"
            if all(st == "stated-by-source" for _, st in found)
            else "proposal"
        )
        return origin, status

    def relation(
        rtype: str, source: str, target: str, basis: str, evidence: list[str]
    ) -> dict:
        origin, status = judged(rtype, evidence)
        cited = [e for e in evidence if e.startswith(SOURCE_REF)]
        evidence = [e for e in evidence if not e.startswith(SOURCE_REF)]
        row = {
            "@id": f"kp:rel/{local(rtype)}/{short_hash(source, target, basis)}",
            "@type": "kp:Relation",
            "kp:relationType": rtype,
            "kp:source": source,
            "kp:target": target,
            "kp:basis": basis,
            "kp:evidence": evidence,
            "kp:origin": origin,
            "kp:rule": rule(rule_of[rtype]),
            "kp:status": status,
            "kp:humanVerified": False,
        }
        if cited:
            row["kp:sourceValues"] = [
                dict(
                    zip(
                        ("kp:record", "kp:sourceField", "kp:verbatim"),
                        json.loads(e[len(SOURCE_REF) :]),
                        strict=True,
                    )
                )
                for e in cited
            ]
        if rtype in LINK_FIELD:
            row["kp:sourceField"] = LINK_FIELD[rtype]
        if rtype == "kp:samePlace" and evidence:
            row["kp:placeRole"] = stmt_predicate[evidence[0]]
        return row

    def relations() -> Iterator[dict]:
        for (rtype, key), members in sorted(groups.items()):
            if len(members) < 2:
                continue
            carriers = sorted(key_entities.get(key, ()))
            basis = (
                carriers[0] if len(carriers) == 1 else basis_of[(rtype, key)]
            )  # an authority URI only when it joins several entities
            if len(members) > specific:
                hubs.append(
                    {
                        "kp:relationType": rtype,
                        "kp:basis": basis,
                        "key": key,  # provider-scoped keys (partOf) are only unique with the provider
                        "kp:entities": carriers or [basis],
                        "schema:name": ents.nodes.get((carriers or [basis])[0], {}).get(
                            "schema:name"
                        ),
                        "records": len(members),
                    }
                )
                continue
            ids = sorted(members)
            providers = {provider_of_rec[r] for r in ids}
            scope = providers.pop() if len(providers) == 1 else "cross-provider"
            role = key.split("|", 1)[0] if rtype == "kp:samePlace" else None
            level = ents.nodes.get(basis, {}).get("kp:granularity")

            def keep(
                cross: bool, n: int, rtype: str = rtype, role=role, level=level
            ) -> bool:
                if recommended(rtype, cross, role, level):
                    emitted[rtype] += n
                    return True
                against[rtype] += n
                if candidates:
                    emitted[rtype] += n
                return candidates

            if len(ids) > pair_max:
                if not keep(scope == "cross-provider", len(ids)):
                    continue
                gid = f"kp:group/{local(rtype)}/{short_hash(rtype, key)}"
                group_rows.append(
                    {
                        "@id": gid,
                        "@type": "kp:RecordGroup",
                        "kp:relationType": rtype,
                        "kp:basis": basis,
                        "kp:size": len(ids),
                        "kp:rule": rule(rule_of[rtype]),
                    }
                )
                by_type[scope][f"{rtype} groups"] += 1
                by_type[scope][f"{rtype} group members"] += len(ids)
                for r in ids:
                    yield relation(rtype, r, gid, basis, members[r])
                continue
            for i, a in enumerate(ids):
                for b in ids[i + 1 :]:
                    if not keep(provider_of_rec[a] != provider_of_rec[b], 1):
                        continue
                    by_type[
                        provider_of_rec[a]
                        if provider_of_rec[a] == provider_of_rec[b]
                        else "cross-provider"
                    ][f"{rtype} pairs"] += 1
                    yield relation(rtype, a, b, basis, members[a] + members[b])
        unresolved = 0
        for source, uri in sorted(set(references)):
            target = target_of.get(uri)
            if target is None or target == source:
                unresolved += 1
                continue
            against["kp:references"] += 1
            if not candidates:
                continue
            emitted["kp:references"] += 1
            by_type[provider_of_rec[source]]["kp:references pairs"] += 1
            yield relation("kp:references", source, target, uri, [])
        by_type["all"]["kp:references unresolved"] = unresolved

    n_rel = _write_jsonl(out / "relations.jsonl", relations())
    _write_jsonl(out / "groups.jsonl", group_rows)
    corr_rows = []
    for (sender, addressee), rids in sorted(letters.items()):
        # Person-person, not record-record: kp:basis lists the letters (records) the edge rests on (proposal to coordinator).
        corr_rows.append(
            {
                "@id": f"kp:rel/correspondence/{short_hash(sender, addressee)}",
                "@type": "kp:Relation",
                "kp:relationType": "kp:correspondence",
                "kp:source": sender,
                "kp:target": addressee,
                "kp:basis": sorted(rids),
                "kp:letters": len(rids),
                "kp:origin": "rule",
                "kp:rule": rule("letter-edge"),
                "kp:status": "proposal",
                "kp:humanVerified": False,
            }
        )
        per_provider[provider_of_rec[rids[0]]]["correspondence edges"] += 1
        per_provider[provider_of_rec[rids[0]]]["correspondence letters"] += len(rids)
    _write_jsonl(out / "correspondence.jsonl", corr_rows)
    _write_jsonl(out / "entities.jsonl", (ents.nodes[k] for k in sorted(ents.nodes)))
    hubs.sort(key=lambda h: (-h["records"], h["kp:relationType"], h["kp:basis"]))
    (out / "hubs.json").write_text(
        json.dumps({"threshold": specific, "hubs": hubs}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return {
        "specific_threshold": specific,
        "pair_max": pair_max,
        "providers": {
            p: dict(sorted(c.items())) for p, c in sorted(per_provider.items())
        },
        "relations_by_provider": {
            p: dict(sorted(c.items())) for p, c in sorted(by_type.items())
        },
        "relations_total": n_rel,
        "groups_total": len(group_rows),
        "relations_bytes": (out / "relations.jsonl").stat().st_size,
        "groups_bytes": (out / "groups.jsonl").stat().st_size,
        "correspondence_edges": len(corr_rows),
        "hubs_by_type": dict(
            sorted(collections.Counter(h["kp:relationType"] for h in hubs).items())
        ),
        "entities": len(ents.nodes),
        "relation_set": {
            "status": "decided: the relation set is the recommendation of knowledge/relations.md "
            "(knowledge/plan.md, Decisions, 2026-11-30, Relations and persons)",
            "written": "all candidates" if candidates else "recommended only",
            "recommendation": RECOMMENDED,
            "emitted": dict(
                sorted(
                    (
                        emitted
                        + collections.Counter({"kp:correspondence": len(corr_rows)})
                    ).items()
                )
            ),
            "outside_recommendation": dict(sorted(against.items())),
        },
    }


def recommended(
    rtype: str, cross: bool, place_role: str | None = None, level: str | None = None
) -> bool:
    """Whether a relation falls inside the recommendation of knowledge/relations.md (RECOMMENDED). `level` is the
    kp:granularity of a place basis; a place without one (string entity, unresolved) is kept."""
    keep = RECOMMENDED.get(rtype, "none")
    if keep == "none":
        return False
    if keep == "within-provider":
        return not cross
    if keep == "place roles below region":
        return place_role not in LAYER_PLACE_ROLES and level not in COARSE_PLACE_LEVELS
    return True


def build(
    out: Path,
    *,
    source: Path | None = None,
    graph: list[Path] | None = None,
    graz_dir: Path = GRAZ,
    open_dir: Path = OPEN,
    limit: int | None = None,
    specific: int = SPECIFIC,
    pair_max: int = PAIR_MAX,
    candidates: bool = False,
) -> dict:
    ents, inputs, errors, applied = Entities(), {}, [], collections.Counter()
    if graph and source:
        mode, stream = (
            "merged",
            merged_records(graph, source, limit, ents, inputs, errors, applied),
        )
    elif graph:
        mode, stream = "graph", read_graph(graph, ents, inputs, errors)
    elif source:
        mode, stream = (
            "export",
            export_to_records(source, limit, ents, inputs, errors, applied),
        )
    else:
        mode, stream = (
            "harvest",
            harvest_to_records(
                graz_dir, open_dir, limit, ents, inputs, errors, applied
            ),
        )
    counts = project(stream, ents, out, specific, pair_max, candidates)
    summary = {
        "mode": mode,
        # UTC date only, so reruns on one day stay byte-identical; the vault's HOME names graph and date.
        "built": datetime.now(timezone.utc).date().isoformat(),
        "source_graph": sorted(
            {(g if g.is_dir() else g.parent).as_posix() for g in graph or []}
        ),
        "inputs": dict(sorted(inputs.items())),
        **counts,
        "adapter_rules_applied": dict(sorted(applied.items())),
        "rules": RULES,
        "errors": errors,
    }
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument(
        "--source",
        help="sample name; reads data/samples/<S>.jsonl and writes data/network/<S>/",
    )
    ap.add_argument(
        "--graph",
        type=Path,
        nargs="+",
        default=None,
        help="data-model JSONL shards or directories to read instead",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=None,
        help="read at most N records per input file (Graz slice: N files)",
    )
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument(
        "--candidates",
        action="store_true",
        help="write every candidate relation type, not only the recommended set (for measuring)",
    )
    args = ap.parse_args()
    started = time.perf_counter()
    source = None
    if args.source:
        source = SAMPLES / f"{args.source}.jsonl"
        if not source.exists():
            raise SystemExit(
                f"{source} is missing; stage 0 (scripts/sample.py) writes the samples"
            )
    out = args.out or (OUT / args.source if args.source else OUT)
    summary = build(
        out,
        source=source,
        graph=args.graph,
        limit=args.limit,
        candidates=args.candidates,
    )
    sys.stdout.reconfigure(encoding="utf-8")
    shown = (
        "inputs",
        "providers",
        "relations_by_provider",
        "relations_total",
        "groups_total",
        "relations_bytes",
        "groups_bytes",
        "correspondence_edges",
        "hubs_by_type",
        "entities",
    )
    print(json.dumps({k: summary[k] for k in shown}, ensure_ascii=False, indent=1))
    print(f"errors: {len(summary['errors'])}; {time.perf_counter() - started:.1f} s")
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
