"""Project cited graph evidence into the flat static site export pipeline.

The graph supplies roles and identity links under knowledge/data-model.md.
Optional stage-one source records supply original values the graph omits,
including invalid date strings. The versioned type table matches source labels
exactly and leaves broad EDM media categories available as raw values.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pipeline.places import clean_label
from pipeline.roles import role_of
from pipeline.timespan import parse_value
from schema.producers import AUTHORITY_URI

MAPPING_PATH = Path(__file__).with_name("workspace_types.json")
_MAPPING = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
MAPPING_VERSION = _MAPPING["version"]
TYPES = _MAPPING["types"]
_TYPE_RULES = {
    (rule["provider"], rule["sourceField"], rule["value"]): rule
    for rule in _MAPPING["rules"]
}

_DATE_FIELDS = ("created", "issued", "date", "temporal", "coverage")
_PLACE_FIELDS = ("spatial", "coverage", "currentLocation")
_PLACE_ROLES = {
    "kp:place": "unknown",
    "kp:depictedPlace": "depicted",
    "kp:creationPlace": "creation",
    "kp:publicationPlace": "publication",
    "kp:currentPlace": "current",
}
_DATE_ROLES = frozenset(
    {"creation", "publication", "depicted", "collecting", "acquisition"}
)
_DATE_OPEN = re.compile(r"(?:^|[/,{])\.\.(?:$|[/,}])")
_EMPTY_PERSON = frozenset(
    {"anonym", "anonymous", "n.n.", "keine angabe", "ohne angabe"}
)
_STATUSES = {
    "stated-by-source": "asserted",
    "confirmed": "confirmed",
    "proposal": "proposed",
    "doubted": "disputed",
}
_ADMITTED = frozenset({"asserted", "confirmed"})
FIELDS = [
    {"id": "date", "label": "Date", "sources": list(_DATE_FIELDS), "role": "any"},
    {
        "id": "place",
        "label": "Place",
        "sources": [*_PLACE_FIELDS, "subject", "title", "description"],
        "role": "any",
    },
    {
        "id": "depictedPlace",
        "label": "Depicted place",
        "sources": ["spatial", "title", "description"],
        "role": "depicted",
    },
    {
        "id": "person",
        "label": "Person",
        "sources": ["creator", "contributor", "subject"],
        "role": "any",
    },
    {
        "id": "objectType",
        "label": "Object type",
        "sources": ["dc:type", "edm:type"],
        "role": "any",
    },
]


def _strings(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value,) if value.strip() else ()
    if isinstance(value, list):
        return tuple(v for v in value if isinstance(v, str) and v.strip())
    return ()


def _status(value: dict) -> str:
    return _STATUSES.get(value.get("kp:status"), "unknown")


def _authority_uri(link: dict) -> str | None:
    uri = link.get("@id")
    return (
        uri.rstrip("/")
        if isinstance(uri, str) and AUTHORITY_URI.fullmatch(uri)
        else None
    )


def _identity(statement: dict, entity: dict) -> tuple[dict, str]:
    """Keep record-local place links separate from the shared entity's links."""
    own = statement.get("kp:reconciliationLink")
    if own:
        uri = _authority_uri(own)
        if uri and any(
            _authority_uri(link) == uri for link in entity.get("schema:sameAs", [])
        ):
            status = _status(own)
            if own.get("kp:coordinateBridge") and status == "asserted":
                status = "proposed"
            return own, status
        return own, "unknown"
    links = [link for link in entity.get("schema:sameAs", []) if _authority_uri(link)]
    if not links:
        return {}, "unknown"
    if entity.get("@type") == "schema:Person" and len(links) == 1:
        # NETWORK-01 keeps person entities provider-scoped with sourced exact matches.
        return links[0], _status(links[0])
    link = next((v for v in links if _status(v) in _ADMITTED), links[0])
    # A shared place node may contain institutional links from other records.
    # The current statement has no corresponding record-local assertion.
    return link, "disputed" if _status(link) == "disputed" else "proposed"


def _coordinates(entity: dict) -> dict:
    geo = entity.get("schema:geo") or {}
    source = geo.get("prov:wasDerivedFrom")
    lat, lon = geo.get("schema:latitude"), geo.get("schema:longitude")
    if (
        geo.get("kp:origin") == "authority"
        and isinstance(source, str)
        and AUTHORITY_URI.fullmatch(source)
        and type(lat) in (int, float)
        and type(lon) in (int, float)
        and -90 <= lat <= 90
        and -180 <= lon <= 180
    ):
        return {"lat": lat, "lon": lon, "coordinateSource": source}
    return {"lat": None, "lon": None, "coordinateSource": None}


def _claim(statement: dict, entity: dict, role: str, *, place: bool) -> dict:
    link, identity_status = _identity(statement, entity)
    canonical = None
    if identity_status != "unknown":
        canonical = entity.get("@id") if place else _authority_uri(link)
    claim = {
        "id": canonical,
        "label": entity.get("schema:name") or statement.get("kp:verbatim"),
        "role": role,
        "status": _status(statement),
        "identityStatus": identity_status,
        "origin": statement.get("kp:origin") or "unknown",
        "review": statement.get("kp:humanVerified") is True,
        "ref": statement.get("@id"),
        "sourceField": statement.get("kp:sourceField"),
        "value": statement.get("kp:verbatim"),
        "producer": statement.get("kp:producer"),
        "run": statement.get("kp:run"),
        "span": statement.get("kp:span"),
        "identity": {
            "uri": link.get("@id"),
            "origin": link.get("kp:origin"),
            "status": identity_status,
            "producer": link.get("kp:producer"),
            "review": link.get("kp:humanVerified") is True,
            "coordinateBridge": link.get("kp:coordinateBridge"),
        },
    }
    if place:
        claim.update(_coordinates(entity if canonical else {}))
    return claim


def _time(span: dict) -> dict | None:
    """Keep invalid and open bounds in the detail evidence, outside the time index."""
    start, end = span.get("kp:begin"), span.get("kp:end")
    edtf = span.get("kp:edtf") or ""
    qualifiers = span.get("kp:qualifiers") or []
    if (
        type(start) is not int
        or type(end) is not int
        or start > end
        or _DATE_OPEN.search(edtf)
        or "rule:date-before" in qualifiers
        or "rule:date-after" in qualifiers
    ):
        return None
    role = span.get("kp:timeRole") or "unknown"
    origin = span.get("kp:origin") or "unknown"
    status = _status(span)
    field = span.get("kp:sourceField")
    if (
        "kp:status" not in span
        and origin == "rule"
        and field in _DATE_FIELDS
        and role in _DATE_ROLES
        and str(span.get("kp:producer", "")).startswith("rule:date-")
    ):
        # Stage 3 parses explicit catalogue dates. The catalogue value and
        # normalization each retain their own origin in the projection.
        status, origin = "asserted", "institution"
    return {
        "start": start,
        "end": end,
        "role": role,
        "raw": span.get("kp:original"),
        "status": status,
        "origin": origin,
        "review": span.get("kp:humanVerified") is True,
        "normalizationOrigin": span.get("kp:origin"),
        "sourceField": field,
        "producer": span.get("kp:producer"),
    }


def _type_evidence(node: dict, provider: str) -> tuple[list[dict], list[dict]]:
    raw = []
    mapped = []
    for field, graph_key in (("edm:type", "kp:edmType"), ("dc:type", "kp:dcType")):
        for value in dict.fromkeys(_strings(node.get(graph_key))):
            entry = {"sourceField": field, "value": value}
            raw.append(entry)
            rule = _TYPE_RULES.get((provider, field, value)) or _TYPE_RULES.get(
                ("*", field, value)
            )
            if rule:
                mapped.append(
                    {
                        **entry,
                        "id": rule["id"],
                        "ruleId": rule["ruleId"],
                        "provider": rule["provider"],
                    }
                )
    return raw, mapped


def _remember(original: dict, field: str, value: str) -> None:
    values = original.setdefault(field, [])
    if value not in values:
        values.append(value)


def _example(examples: dict, key: str, field: str, value: str) -> None:
    examples.setdefault(key, {"sourceField": field, "value": value})


def _source_examples(
    source: dict, provider: str, original: dict, examples: dict
) -> list[str]:
    """Retain supplied source strings, but profile only documented field values."""
    raw_dates = []
    for field in _DATE_FIELDS:
        for value in _strings(source.get("dates", {}).get(field)):
            if field == "coverage" and parse_value(value).parsed is None:
                continue
            _remember(original, field, value)
            raw_dates.append(value)
            if not parse_value(value).placeholder:
                _example(examples, "date", field, value)
    for field in _PLACE_FIELDS:
        for value in _strings(source.get(field)):
            _remember(original, field, value)
            if field == "coverage" and parse_value(value).parsed is not None:
                continue
            cleaned = clean_label(value, field)
            if not cleaned.placeholder:
                _example(examples, "place", field, value)
                predicate, _ = role_of(field, provider, cleaned.prefix)
                if predicate == "kp:depictedPlace":
                    _example(examples, "depictedPlace", field, value)
    for lifespan in source.get("creatorLifespans", []):
        labels = _strings(lifespan.get("label"))
        if labels and _person_label(labels[0]):
            _remember(original, "creator", labels[0])
            _example(examples, "person", "creator", labels[0])
    return raw_dates


def _person_label(value: str) -> bool:
    return (
        value.strip().casefold() not in _EMPTY_PERSON
        and not clean_label(value, "creator").placeholder
    )


def evidence(
    node: dict,
    entities: dict,
    source: dict | None = None,
    *,
    people_source: dict | None = None,
) -> dict:
    """Return one record's exact type membership, field coverage and cited claims."""
    provider = node["schema:provider"].removeprefix("kp:collection/")
    raw_types, type_evidence = _type_evidence(node, provider)
    original, examples = {}, {}
    for entry in raw_types:
        field, value = entry["sourceField"], entry["value"]
        _remember(original, field, value)
        if not parse_value(value).placeholder:
            _example(examples, "objectType", field, value)
    raw_dates = _source_examples(source, provider, original, examples) if source else []
    resolved = {"objectType"} if type_evidence else set()
    dates = node.get("kp:timeSpans") or []
    primary = node.get("kp:timeSpan") or {}
    if primary and primary not in dates:
        dates = [primary, *dates]
    time = _time(primary)
    if time and time["role"] in _DATE_ROLES and time["status"] in _ADMITTED:
        resolved.add("date")
    for span in dates:
        field, value = span.get("kp:sourceField"), span.get("kp:original")
        if field and isinstance(value, str) and value.strip():
            if not source or field not in _DATE_FIELDS:
                _remember(original, field, value)
            if field in _DATE_FIELDS and not parse_value(value).placeholder:
                _example(examples, "date", field, value)
                if not source:
                    raw_dates.append(value)
    places, people = [], []
    for statement in node.get("kp:statements") or []:
        predicate = statement.get("kp:predicate")
        entity = entities.get(statement.get("kp:object")) or {}
        field, value = statement.get("kp:sourceField"), statement.get("kp:verbatim")
        if predicate in _PLACE_ROLES:
            role = _PLACE_ROLES[predicate]
            claim = _claim(statement, entity, role, place=True)
            places.append(claim)
            keys = ("place", "depictedPlace") if role == "depicted" else ("place",)
            is_resolved = claim["lat"] is not None
        elif (
            predicate in {"kp:person", "kp:creator"}
            or entity.get("@type") == "schema:Person"
        ):
            role = statement.get("kp:personRole") or (
                "creator"
                if field == "creator" or predicate == "kp:creator"
                else "unknown"
            )
            claim = _claim(statement, entity, role, place=False)
            people.append(claim)
            keys, is_resolved = ("person",), claim["id"] is not None
        else:
            continue
        if field and isinstance(value, str) and value.strip():
            _remember(original, field, value)
            valid = (
                clean_label(value, field).placeholder is None
                if predicate in _PLACE_ROLES
                else _person_label(value)
            )
            if valid and claim["origin"] == "institution":
                for key in keys:
                    _example(examples, key, field, value)
        if (
            is_resolved
            and claim["status"] in _ADMITTED
            and claim["identityStatus"] in _ADMITTED
        ):
            resolved.update(keys)
    if people_source:
        for field, values in people_source["originalFields"].items():
            for value in values:
                _remember(original, field, value)
        if people_source["example"]:
            examples.setdefault("person", people_source["example"])
        _append_source_people(people, people_source["people"])
        if any(
            claim["id"]
            and claim["status"] in _ADMITTED
            and claim["identityStatus"] in _ADMITTED
            for claim in people
        ):
            resolved.add("person")
    return {
        "types": list(dict.fromkeys(entry["id"] for entry in type_evidence)),
        "typeEvidence": type_evidence,
        "rawTypes": raw_types,
        "fields": list(examples),
        "resolvedFields": [field for field in examples if field in resolved],
        "examples": examples,
        "time": time,
        "timeEvidence": dates,
        "rawDate": " | ".join(dict.fromkeys(raw_dates)) or primary.get("kp:original"),
        "dateGap": node.get("kp:dateGap"),
        "places": places,
        "people": people,
        "originalFields": original,
    }


def _append_source_people(claims: list[dict], source: list[dict]) -> None:
    """Keep distinct source statements and defer to existing graph decisions."""
    keys = ("id", "role", "sourceField", "value")
    seen = {tuple(claim.get(key) for key in keys) for claim in claims}
    for claim in source:
        signature = tuple(claim.get(key) for key in keys)
        if signature not in seen:
            claims.append(claim)
            seen.add(signature)
