"""Closed producer register and the validators of the JSON-LD contract.

Every statement, time span and authority link the pipeline writes is made by
a registered producer. The producer decides the statement's `kp:origin` and
its initial `kp:status`; an unknown producer fails the build, because a value
whose maker is unknown can be counted neither as a source statement nor as a
proposal (ported from Klawiter-Rescue, `pipeline/lib/producers.py`).

Only a registered rule or a person confirms. An LLM agent proposes and never
confirms (knowledge/data-model.md, Statement).

Each statement names its producer in `kp:producer` (knowledge/data-model.md,
Statement), so the rule that assigned a role or proposed a gazetteer place is
visible in the graph; `validate_statement` checks that it is the producer the
pipeline passes. Time spans name their form rule in `kp:producer` as well, and
sameAs entries name the rule or service that made the link in `kp:producer`.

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
# Rules the human operator has validated and adopted to confirm a kind of
# decision. Empty: no rule confirms its own match (knowledge/data-model.md,
# Statement); a person confirms.
ADOPTED_RULES: frozenset[str] = frozenset()

# Rules that read or classify the institution's own values: the statement or
# span keeps origin `institution` and the source's standing.
INSTITUTION_RULES = (
    # Place roles (pipeline/roles.py).
    "rule:kp-spatial-depicted",
    "rule:provider-spatial-unassigned",
    "rule:provider-spatial-publication",
    "rule:label-prefix-role",
    "rule:kp-currentlocation-current",
    "rule:kp-coverage-place",
    "rule:kp-subject-depicted",
    # Time spans over the institution's date strings (pipeline/timespan.py):
    # form rules (one names each span) and qualifier classes (kp:qualifiers).
    "rule:date-coverage-period",
    "rule:date-century-part",
    "rule:date-century-range",
    "rule:date-century",
    "rule:date-decade",
    "rule:date-bce",
    "rule:date-before",
    "rule:date-after",
    "rule:date-approximate",
    "rule:date-list",
    "rule:date-day-range",
    "rule:date-range-abbreviated",
    "rule:date-range",
    "rule:date-german-day",
    "rule:date-german-month",
    "rule:date-month-name",
    "rule:date-iso-day",
    "rule:date-iso-month",
    "rule:date-year",
    "rule:date-bracketed",
    "rule:date-uncertain",
    "rule:date-with-note",
    "rule:date-role-prefix",
    "rule:date-phrase",
    # A copy's own year from a range wider than 150 years (MAK "1590-1867" on "Kopie ..."),
    # the flag on any other wide range, and the creation field that only repeats temporal.
    "rule:date-copy-end",
    "rule:date-wide-range",
    "rule:date-created-equals-temporal",
    # Granularity guessed from the label alone (pipeline/places.py).
    "rule:label-granularity",
)
# Rules that match a place label to an authority record: the link is the
# rule's claim (origin rule, status proposal), never confirmed by the rule.
LABEL_RULES = (
    "rule:gnd-exact-unique-label",
    "rule:vienna-district-gnd",
)
# Rules that read a value an authority record states (its type, its own sameAs,
# its enclosing place): origin authority, status proposal.
AUTHORITY_RULES = (
    "rule:gnd-type-granularity",
    "rule:geonames-feature-granularity",
    "rule:wikidata-class-granularity",
    # Adopts the Wikidata link a matched GND record states in its own sameAs.
    "rule:gnd-sameas-wikidata",
    # Adopts the one Wikidata item that states a GeoNames id in P1566.
    "rule:geonames-wikidata-p1566",
    # The enclosing place an authority record names (Wikidata P131/P17, GeoNames
    # parentADM, GND superior), for kp:within (pipeline/reconcile.py).
    "rule:authority-within",
)
# Rules that find a place in the record's free text and never confirm. The
# claim that the record concerns the place is the rule's, so the statement
# has origin `rule` and starts as a proposal; the authority supplies only the
# coordinates (knowledge/data-model.md, Statement).
TEXT_RULES = ("rule:gazetteer-text",)

PRODUCERS = {
    # The Kulturpool export (EDM aggregation) and, earlier, its search document.
    "kulturpool:search": INSTITUTION,
    "kulturpool:edm": INSTITUTION,
    # Values read from an authority record (coordinates, sameAs of the record).
    "authority:gnd": AUTHORITY,
    "authority:geonames": AUTHORITY,
    "authority:wikidata": AUTHORITY,
    # Place extraction on the DHinfra cluster (pipeline/extract.py).
    "llm:dhinfra": LLM_AGENT,
    **dict.fromkeys(INSTITUTION_RULES, RULE),
    **dict.fromkeys(LABEL_RULES, RULE),
    **dict.fromkeys(AUTHORITY_RULES, RULE),
    **dict.fromkeys(TEXT_RULES, RULE),
    # A person deciding a statement; recorded as a separate decision node.
    "person:operator": PERSON,
}

# A rule reports the origin of the value it reads.
RULE_ORIGINS = {
    **dict.fromkeys(INSTITUTION_RULES, INSTITUTION),
    **dict.fromkeys(LABEL_RULES, RULE),
    **dict.fromkeys(AUTHORITY_RULES, AUTHORITY),
    **dict.fromkeys(TEXT_RULES, RULE),
}
# Producers whose statements cite a substring of a text field and so carry kp:span.
SPAN_PRODUCERS = frozenset({"llm:dhinfra", *TEXT_RULES})

ORIGINS = frozenset({INSTITUTION, AUTHORITY, RULE, LLM_AGENT})
# Who may state that one place lies within another (knowledge/data-model.md, Entities).
WITHIN_ORIGINS = frozenset({INSTITUTION, AUTHORITY})
STATUSES = frozenset({"stated-by-source", "proposal", "doubted", "confirmed"})
PREDICATES = frozenset(
    {
        "kp:depictedPlace",
        "kp:creationPlace",
        "kp:publicationPlace",
        "kp:currentPlace",
        "kp:place",
        "kp:person",
        "kp:period",
        "kp:theme",
    }
)
# currentLocation and coverage are additions beyond the contract (pending
# data-model proposal): the place roles of SPACETIME-02 read both fields.
SOURCE_FIELDS = frozenset(
    {
        "spatial",
        "title",
        "description",
        "subject",
        "creator",
        "currentLocation",
        "coverage",
    }
)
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
    """Whether the producer confirms: a person, or a rule the operator adopted (ADOPTED_RULES)."""
    return producer_class(pid) == PERSON or pid in ADOPTED_RULES


def initial_status(pid: str) -> str:
    """The status a value starts with when this producer makes it.

    The institution states, and a rule that only converts the institution's
    own field keeps the source's standing. Everything else proposes: an
    authority value, a rule's label match or text match, an LLM agent. No
    rule confirms its own match (knowledge/data-model.md, Statement).
    """
    cls = producer_class(pid)
    if cls == INSTITUTION or (cls == RULE and RULE_ORIGINS[pid] == INSTITUTION):
        return "stated-by-source"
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

    A verbatim of an institution or confirming producer must equal one whole
    item of the field (after strip), because the institution states labels,
    not substrings of them. The verbatim of a span producer (LLM agent,
    gazetteer) must be the text at its span in `field_text`, inside one list
    item and bounded by non-alphanumeric characters, so "ra" in "Graz" or
    "lend" in "Kalender" fails. A `kp:producer` on the statement must name
    the producer itself.
    """
    for key in (
        "@id",
        "kp:predicate",
        "kp:object",
        "kp:origin",
        "kp:status",
        "kp:sourceField",
        "kp:verbatim",
    ):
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
    if status == "proposal" and origin == INSTITUTION:
        _fail("An institution states; its statement is never a proposal", stmt)
    if status == "stated-by-source" and origin != INSTITUTION:
        _fail(f"Only the institution states; origin {origin!r} cannot be stated-by-source", stmt)
    if stmt["kp:humanVerified"] and cls != PERSON:
        _fail("kp:humanVerified true without a person's decision", stmt)
    if "kp:producer" in stmt and stmt["kp:producer"] != producer:
        _fail(
            f"kp:producer {stmt['kp:producer']!r} is not the statement's producer {producer!r}",
            stmt,
        )

    value = record_fields.get(stmt["kp:sourceField"])
    verbatim = stmt["kp:verbatim"]
    if not isinstance(verbatim, str) or not verbatim.strip():
        _fail("Verbatim must be a non-empty string", stmt)
    if origin == LLM_AGENT or producer in SPAN_PRODUCERS:
        span, run = stmt.get("kp:span"), stmt.get("kp:run")
        if not (isinstance(span, list) and len(span) == 2 and all(isinstance(i, int) for i in span)):
            _fail(f"{producer} statement lacks kp:span [begin, end]", stmt)
        if origin == LLM_AGENT and not (isinstance(run, str) and run.startswith("kp:run/")):
            _fail("llm-agent statement lacks kp:run", stmt)
        _check_span(stmt, field_text(value), span, verbatim)
    elif verbatim not in {item.strip() for item in _items(value)}:
        _fail(
            f"Verbatim {verbatim!r} is not a whole item of source field {stmt['kp:sourceField']!r}",
            stmt,
        )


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
        if "kp:producer" in same:
            producer = same["kp:producer"]
            if origin_of(producer) != same["kp:origin"]:
                _fail(
                    f"sameAs producer {producer!r} does not match origin {same['kp:origin']!r}",
                    entity,
                )
            if same["kp:status"] == "confirmed" and not may_confirm(producer):
                _fail(f"sameAs confirmed by non-confirming producer {producer!r}", entity)
        # Only a person or an adopted rule confirms a link; an institution states.
        if same["kp:status"] == "confirmed" and (same["kp:origin"] == INSTITUTION or "kp:producer" not in same):
            _fail(f"sameAs confirmed with origin {same['kp:origin']!r} and no confirming producer", entity)
        if same["kp:status"] == "stated-by-source" and same["kp:origin"] != INSTITUTION:
            _fail(f"sameAs stated-by-source with origin {same['kp:origin']!r}", entity)
        is_urn = same["@id"].startswith("urn:") and same["kp:origin"] == INSTITUTION
        if not (AUTHORITY_URI.match(same["@id"]) or is_urn):
            _fail(
                f"sameAs id {same['@id']!r} is neither an authority URI nor an institution URN",
                entity,
            )
    for within in entity.get("kp:within", []):
        target = str(within.get("@id", ""))
        if not target.startswith("kp:place/") or target == entity["@id"]:
            _fail(f"kp:within target {target!r} is not another kp:place", entity)
        if within.get("kp:origin") not in WITHIN_ORIGINS:
            _fail(f"kp:within origin {within.get('kp:origin')!r} is neither institution nor authority", entity)
        if not within.get("prov:wasDerivedFrom"):
            _fail("kp:within lacks prov:wasDerivedFrom", entity)
    institution_geo = entity.get("kp:institutionGeo")
    if institution_geo is not None:
        if "schema:geo" in entity:
            _fail("kp:institutionGeo beside authority coordinates", entity)
        if institution_geo.get("kp:origin") != INSTITUTION:
            _fail("kp:institutionGeo without origin institution", entity)
        if not all(isinstance(institution_geo.get(k), int | float) for k in ("schema:latitude", "schema:longitude")):
            _fail("kp:institutionGeo coordinates are not numbers", entity)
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


def validate_within(places: dict[str, dict]) -> None:
    """Reject a kp:within link to a place outside `places` and any cycle in the hierarchy.

    `places` maps the place ids of one graph to their entities; the check
    walks every chain, so a cycle of any length fails.
    """
    for pid, entity in places.items():
        for within in entity.get("kp:within", []):
            if within["@id"] not in places:
                _fail(f"kp:within target {within['@id']!r} is not an entity of the graph", entity)
    state: dict[str, int] = {}  # 1 on the current path, 2 done

    def visit(pid: str) -> None:
        state[pid] = 1
        for within in places[pid].get("kp:within", []):
            target = within["@id"]
            if state.get(target) == 1:
                _fail(f"kp:within cycle through {target!r}", places[pid])
            if target not in state:
                visit(target)
        state[pid] = 2

    for pid in sorted(places):
        if pid not in state:
            visit(pid)


TIME_SPAN_KEYS = frozenset({"kp:begin", "kp:end", "kp:origin", "kp:sourceField"})
TIME_SPAN_EXTRA = frozenset({"kp:edtf", "kp:original", "kp:producer", "kp:qualifiers", "kp:timeRole"})
TIME_ROLES = frozenset({"creation", "publication", "depicted", "collecting"})


def validate_time_span(span: dict, node_id: str) -> None:
    """Reject a time span that breaks the contract: keys, integer years, order, a registered rule.

    A span names its form rule in `kp:producer`, whose origin must be the
    span's origin; `kp:qualifiers` holds registered rule ids only.
    """
    node = {"@id": node_id}
    if not set(span) >= TIME_SPAN_KEYS or set(span) - TIME_SPAN_KEYS - TIME_SPAN_EXTRA:
        _fail(f"Time span keys {sorted(span)} break the contract", node)
    begin, end = span["kp:begin"], span["kp:end"]
    if not (isinstance(begin, int) and isinstance(end, int)) or begin > end:
        _fail("Time span begin/end are not ordered integers", node)
    if span["kp:origin"] not in ORIGINS:
        _fail(f"Time span origin {span['kp:origin']!r} unknown", node)
    if span.get("kp:timeRole", "creation") not in TIME_ROLES:
        _fail(f"Time span role {span['kp:timeRole']!r} unknown", node)
    for rule in span.get("kp:qualifiers", []):
        producer_class(rule)
    if "kp:producer" in span and origin_of(span["kp:producer"]) != span["kp:origin"]:
        _fail(
            f"Time span producer {span['kp:producer']!r} does not match origin {span['kp:origin']!r}",
            node,
        )


RELATION_KEYS = (
    "@id",
    "@type",
    "kp:relationType",
    "kp:source",
    "kp:target",
    "kp:origin",
    "kp:status",
)


def validate_relation(relation: dict, node_ids: set[str] | frozenset[str]) -> None:
    """Reject a relation that breaks the contract or points outside the graph.

    `node_ids` holds the record and group ids of the graph the relation joins.
    """
    for key in RELATION_KEYS:
        if key not in relation:
            _fail(f"Relation lacks {key}", relation)
    if relation["@type"] != "kp:Relation":
        _fail("Relation is not a kp:Relation", relation)
    if relation["kp:origin"] not in ORIGINS:
        _fail(f"Relation origin {relation['kp:origin']!r} unknown", relation)
    if relation["kp:status"] not in STATUSES:
        _fail(f"Relation status {relation['kp:status']!r} unknown", relation)
    if relation.get("kp:humanVerified") is True:
        _fail("Relation kp:humanVerified true without a person's decision", relation)
    for end in ("kp:source", "kp:target"):
        if relation[end] not in node_ids:
            _fail(f"Relation {end} {relation[end]!r} lies outside the graph", relation)
