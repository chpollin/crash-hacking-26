"""Closed producer register and the validators of the JSON-LD contract.

Every statement, time span and authority link the pipeline writes is made by
a registered producer. The producer decides the statement's `kp:origin` and
its initial `kp:status`; an unknown producer fails the build, because a value
whose maker is unknown can be counted neither as a source statement nor as a
proposal (ported from Klawiter-Rescue, `pipeline/lib/producers.py`).

Only a registered rule or a person confirms. An LLM agent proposes and never
confirms (knowledge/data-model.md, Statement).

The producer id itself stays out of the JSON-LD output, because the contract
has no field for it; the pipeline keeps it alongside each statement in memory
and passes it to `validate_statement`. Pending data-model proposal:
`kp:producer` on statements, time spans and sameAs entries, so that the rule
that confirmed a link is visible in the graph.

The validators raise `ValueError` with the offending node, so that the build
fails loudly on the first contract violation it meets.
"""

from __future__ import annotations

import re

INSTITUTION = "institution"
AUTHORITY = "authority"
LLM_AGENT = "llm-agent"
RULE = "rule"
PERSON = "person"
CONFIRMING_CLASSES = frozenset({RULE, PERSON})

PRODUCERS = {
    # The Kulturpool search document and the EDM object record of a record.
    "kulturpool:search": INSTITUTION,
    "kulturpool:edm": INSTITUTION,
    # Values read from an authority record (coordinates, sameAs of the record).
    "authority:gnd": AUTHORITY,
    "authority:wikidata": AUTHORITY,
    # Place extraction on the DHinfra cluster (pipeline/extract.py).
    "llm:dhinfra": LLM_AGENT,
    # Time span rules over the institution's own date fields (pipeline/timespan.py).
    "rule:dateMinMax-years": RULE,
    "rule:created-range": RULE,
    "rule:iso-date": RULE,
    # Reconciliation rules (pipeline/reconcile.py).
    "rule:gnd-exact-unique-label": RULE,
    "rule:gnd-type-granularity": RULE,
    "rule:gnd-sameas-wikidata": RULE,
    # A person deciding a statement; recorded as a separate decision node.
    "person:operator": PERSON,
}

# A rule reports the origin of the value it reads: the time span rules only
# convert the institution's own fields, the reconciliation rules adopt an
# authority value.
RULE_ORIGINS = {
    "rule:dateMinMax-years": INSTITUTION,
    "rule:created-range": INSTITUTION,
    "rule:iso-date": INSTITUTION,
    "rule:gnd-exact-unique-label": AUTHORITY,
    "rule:gnd-type-granularity": AUTHORITY,
    # Adopts the Wikidata link a matched GND record states in its own sameAs.
    "rule:gnd-sameas-wikidata": AUTHORITY,
}

ORIGINS = frozenset({INSTITUTION, AUTHORITY, LLM_AGENT})
STATUSES = frozenset({"stated-by-source", "proposal", "doubted", "confirmed"})
PREDICATES = frozenset(
    {
        "kp:depictedPlace",
        "kp:creationPlace",
        "kp:currentPlace",
        "kp:place",
        "kp:person",
        "kp:period",
        "kp:theme",
    }
)
SOURCE_FIELDS = frozenset({"spatial", "title", "description", "subject", "creator"})
GRANULARITIES = frozenset({"country", "region", "settlement", "district", "street", "building", "address"})
OBJECT_PATTERN = re.compile(r"^kp:(place|person|period|theme)/[^\s/]+$")
STMT_PATTERN = re.compile(r"^kp:stmt/[^\s/]+/\d+$")
AUTHORITY_URI = re.compile(
    r"^(https://d-nb\.info/gnd/[0-9X-]+|http://www\.wikidata\.org/entity/Q\d+|https://sws\.geonames\.org/\d+/?)$"
)


def producer_class(pid: str) -> str:
    """The producer class of a producer id, or a ValueError for an unknown one."""
    try:
        return PRODUCERS[pid]
    except KeyError:
        raise ValueError(f"Producer is not registered: {pid!r}") from None


def origin_of(pid: str) -> str:
    """The contract's `kp:origin` for values made by this producer.

    A person makes decisions, not statements, so it has no origin.
    """
    cls = producer_class(pid)
    if cls == RULE:
        return RULE_ORIGINS[pid]
    if cls == PERSON:
        raise ValueError(f"A person's decision has no statement origin: {pid!r}")
    return cls


def may_confirm(pid: str) -> bool:
    """Whether the producer's class confirms rather than proposes."""
    return producer_class(pid) in CONFIRMING_CLASSES


def initial_status(pid: str) -> str:
    """The status a value starts with when this producer makes it.

    The institution states; an LLM agent proposes; a rule that adopts an
    authority value confirms the match; a rule that only converts the
    institution's own field keeps the source's standing. A value read from an
    authority record without a confirming rule stays a proposal.
    """
    cls = producer_class(pid)
    if cls == INSTITUTION:
        return "stated-by-source"
    if cls == RULE:
        return "confirmed" if RULE_ORIGINS[pid] == AUTHORITY else "stated-by-source"
    return "proposal"


def field_text(value: object) -> str:
    """The text of a source field: a list of strings joined by newline.

    Spans and verbatim checks in the validators and in the extract step all
    address this joined form, so both sides use this one function.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return "\n".join(str(item) for item in value)


def _fail(message: str, node: dict) -> None:
    raise ValueError(f"{message}: {node.get('@id', node)!r}")


def _items(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value]


def validate_statement(stmt: dict, record_fields: dict, producer: str) -> None:
    """Reject a statement that breaks the contract in knowledge/data-model.md.

    `record_fields` maps a source field name to its value (string or list of
    strings). `producer` is the internal producer id and is required, so no
    statement passes without a registered maker.

    A non-LLM verbatim must equal one whole item of the field (after strip),
    because the institution states labels, not substrings of them. An LLM
    verbatim must be the text at its span in `field_text`, inside one list
    item and bounded by non-alphanumeric characters, so "ra" in "Graz" or
    "lend" in "Kalender" fails.
    """
    for key in ("@id", "kp:predicate", "kp:object", "kp:origin", "kp:status", "kp:sourceField", "kp:verbatim"):
        if key not in stmt:
            _fail(f"Statement lacks {key}", stmt)
    if not STMT_PATTERN.match(stmt["@id"]):
        _fail("Statement id is not kp:stmt/<uuid>/<n>", stmt)
    if stmt["kp:predicate"] not in PREDICATES:
        _fail(f"Unknown predicate {stmt['kp:predicate']!r}", stmt)
    if not OBJECT_PATTERN.match(stmt["kp:object"]):
        _fail(f"Object is not a kp: entity id {stmt['kp:object']!r}", stmt)
    origin, status = stmt["kp:origin"], stmt["kp:status"]
    if origin not in ORIGINS:
        _fail(f"Unknown origin {origin!r}", stmt)
    if status not in STATUSES:
        _fail(f"Unknown status {status!r}", stmt)
    if stmt["kp:sourceField"] not in SOURCE_FIELDS:
        _fail(f"Unknown sourceField {stmt['kp:sourceField']!r}", stmt)
    if not isinstance(stmt.get("kp:humanVerified"), bool):
        _fail("kp:humanVerified must be a boolean", stmt)
    if not isinstance(producer, str):
        _fail("Statement has no producer", stmt)
    cls = producer_class(producer)
    if cls != PERSON and origin_of(producer) != origin:
        _fail(f"Origin {origin!r} does not match producer {producer!r}", stmt)
    if status == "confirmed" and not may_confirm(producer):
        _fail("Status confirmed without a confirming producer", stmt)
    if stmt["kp:humanVerified"] and cls != PERSON:
        _fail("kp:humanVerified true without a person's decision", stmt)

    value = record_fields.get(stmt["kp:sourceField"])
    verbatim = stmt["kp:verbatim"]
    if not isinstance(verbatim, str) or not verbatim.strip():
        _fail("Verbatim must be a non-empty string", stmt)
    if origin == LLM_AGENT:
        span, run = stmt.get("kp:span"), stmt.get("kp:run")
        if not (isinstance(span, list) and len(span) == 2 and all(isinstance(i, int) for i in span)):
            _fail("llm-agent statement lacks kp:span [begin, end]", stmt)
        if not (isinstance(run, str) and run.startswith("kp:run/")):
            _fail("llm-agent statement lacks kp:run", stmt)
        _check_span(stmt, field_text(value), span, verbatim)
    elif verbatim not in {item.strip() for item in _items(value)}:
        _fail(f"Verbatim {verbatim!r} is not a whole item of source field {stmt['kp:sourceField']!r}", stmt)


def _check_span(stmt: dict, text: str, span: list[int], verbatim: str) -> None:
    begin, end = span
    if not 0 <= begin < end <= len(text) or text[begin:end] != verbatim:
        _fail("Verbatim is not the source text at kp:span", stmt)
    if "\n" in verbatim:
        _fail("Span crosses a list-item boundary", stmt)
    if (begin > 0 and text[begin - 1].isalnum()) or (end < len(text) and text[end].isalnum()):
        _fail("Span is not token-bounded", stmt)


def validate_place(entity: dict) -> None:
    """Reject a place entity that breaks the contract, above all its coordinates.

    Coordinates come only from an authority record: `schema:geo` must carry
    origin `authority` and a `prov:wasDerivedFrom` naming a GND, Wikidata or
    GeoNames URI.
    """
    if entity.get("@type") != "schema:Place":
        _fail("Entity is not a schema:Place", entity)
    if not str(entity.get("@id", "")).startswith("kp:place/"):
        _fail("Place id is not kp:place/<id>", entity)
    if not entity.get("schema:name"):
        _fail("Place lacks schema:name", entity)
    granularity = entity.get("kp:granularity")
    if granularity is not None and granularity not in GRANULARITIES:
        _fail(f"Unknown granularity {granularity!r}", entity)
    if not isinstance(entity.get("kp:humanVerified"), bool):
        _fail("kp:humanVerified must be a boolean", entity)
    for same in entity.get("schema:sameAs", []):
        if not same.get("@id"):
            _fail("sameAs entry lacks @id", entity)
        if same.get("kp:origin") not in ORIGINS:
            _fail(f"sameAs origin {same.get('kp:origin')!r} unknown", entity)
        if same.get("kp:status") not in STATUSES:
            _fail(f"sameAs status {same.get('kp:status')!r} unknown", entity)
        # Only a confirming rule or a person confirms a link, and the pipeline's
        # confirming rules adopt authority values; an institution states, an
        # agent proposes.
        if same["kp:status"] == "confirmed" and same["kp:origin"] != AUTHORITY:
            _fail(f"sameAs confirmed with origin {same['kp:origin']!r}", entity)
        is_urn = same["@id"].startswith("urn:") and same["kp:origin"] == INSTITUTION
        if not (AUTHORITY_URI.match(same["@id"]) or is_urn):
            _fail(f"sameAs id {same['@id']!r} is neither an authority URI nor an institution URN", entity)
    geo = entity.get("schema:geo")
    if geo is None:
        return
    if geo.get("kp:origin") != AUTHORITY:
        _fail("Coordinates without origin authority", entity)
    if not AUTHORITY_URI.match(str(geo.get("prov:wasDerivedFrom", ""))):
        _fail("Coordinates not derived from a GND, Wikidata or GeoNames URI", entity)
    lat, lon = geo.get("schema:latitude"), geo.get("schema:longitude")
    if not (isinstance(lat, int | float) and isinstance(lon, int | float)):
        _fail("Coordinates are not numbers", entity)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        _fail("Coordinates out of range", entity)
