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
    "rule:kp-spatial-place",
    "rule:provider-spatial-unassigned",
    "rule:provider-spatial-publication",
    "rule:label-prefix-role",
    "rule:kp-currentlocation-current",
    "rule:kp-coverage-place",
    "rule:kp-subject-place",
    # Granularity guessed from the label alone (pipeline/places.py).
    "rule:label-granularity",
)
# Rules that read a time span from the institution's date strings
# (pipeline/timespan.py). The pipeline parses the fields itself instead of
# Kulturpool's derived dateMin, so the span is the rule's reading: origin rule
# (knowledge/journal.md, 2026-11-30 "Details derived from the principles").
# Form rules name each span; qualifier classes stand in kp:qualifiers.
TIME_RULES = (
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
    "rule:date-roman",
    # Künstlerhaus-Archiv spreadsheet serial day numbers ("22003" is 28 March 1960).
    "rule:date-serial-day",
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
    # A "(Vorlage)" note names the original's date, so the span is the depicted time.
    "rule:date-original-note",
    # A creator's life span from the record's agent (begin/end, date, biographical
    # information): a wide span of role lifetime, never the primary span.
    "rule:creator-lifespan",
)
# Rules that match a place label to an authority record: the link is the
# rule's claim (origin rule, status proposal), never confirmed by the rule.
EXPANSION_RULE = "rule:qualified-place-label"
LABEL_RULES = (
    "rule:gnd-exact-unique-label",
    "rule:vienna-district-gnd",
    # A label with GND homonyms: the candidate in the Land the record text names after the
    # label, then in the provider's Bundesland, then in Austria, then the only one in the map
    # extent (pipeline/reconcile.py, by_region).
    "rule:gnd-provider-region",
    # Among GND homonyms, the one named exactly the label when every other matches only through a
    # qualified name ("Berlin" against "Berlin (Seedorf, Segeberg)"; pipeline/reconcile.py).
    "rule:gnd-unqualified-name",
    EXPANSION_RULE,
)
# The final reconciliation merge can join a municipality to its nested settlement.
MUNICIPAL_UNIT_RULE = "rule:municipal-unit-settlement"
# Rules that judge a link the institution states: the link keeps origin institution and gets
# status doubted (rule:institution-link-doubt, pipeline/reconcile.py: the institution's own
# coordinates or labels contradict the authority record).
LINK_DOUBT_RULES = ("rule:institution-link-doubt",)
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
LLM_PRODUCERS = ("llm:deepseek-v4.1-flash", "llm:glm-5.3-flash")
# Rules on the record's image resources (pipeline/normalise.py, IIIF rule): the
# delivered image service fails its probe, but the institution's manifest declares
# a working service of its own, so the record keeps the manifest alone. It reads
# the institution's values and makes no statement.
IIIF_RULES = ("rule:iiif-manifest-service",)
IMAGE_API_VERSIONS = frozenset({"2", "3"})
# Relation rules of the network step (network/build.py), each with the one
# relation type it may produce (knowledge/data-model.md, Relation). network/build.py
# imports these ids; its adapter rules (graz-gnd-entity-type and others), which
# classify subject values before any relation exists, label no node that stage 7
# validates and stay in its own register. The decade link (same-period) is withdrawn. A relation
# a rule derives from a shared key is the rule's proposal (origin rule, or
# llm-agent when it rests on an LLM statement); only rule:stated-reference
# resolves a link the institution states itself, so kp:references keeps origin
# institution and status stated-by-source.
RELATION_RULES = {
    "rule:same-place": "kp:samePlace",
    "rule:same-creator": "kp:sameCreator",
    "rule:same-subject": "kp:sameSubject",
    "rule:part-of": "kp:partOf",
    "rule:same-digital-object": "kp:sameDigitalObject",
    "rule:same-collecting-event": "kp:sameCollectingEvent",
    "rule:letter-edge": "kp:correspondence",
    "rule:stated-reference": "kp:references",
}
STATED_RELATION_RULES = frozenset({"rule:stated-reference"})

PRODUCERS = {
    # The Kulturpool export (EDM aggregation) and, earlier, its search document.
    "kulturpool:search": INSTITUTION,
    "kulturpool:edm": INSTITUTION,
    # Values read from an authority record (coordinates, sameAs of the record).
    "authority:gnd": AUTHORITY,
    "authority:geonames": AUTHORITY,
    "authority:wikidata": AUTHORITY,
    # LLM values of the P1+2 benchmark runs on the DHinfra cluster, one producer per model
    # (pipeline/llm_bench.py; stage 5 takes deepseek-v4.1-flash, pipeline/extract.py).
    **dict.fromkeys(LLM_PRODUCERS, LLM_AGENT),
    **dict.fromkeys(INSTITUTION_RULES, RULE),
    **dict.fromkeys(TIME_RULES, RULE),
    **dict.fromkeys(LABEL_RULES, RULE),
    MUNICIPAL_UNIT_RULE: RULE,
    **dict.fromkeys(AUTHORITY_RULES, RULE),
    **dict.fromkeys(TEXT_RULES, RULE),
    **dict.fromkeys(LINK_DOUBT_RULES, RULE),
    **dict.fromkeys(RELATION_RULES, RULE),
    **dict.fromkeys(IIIF_RULES, RULE),
    # A person deciding a statement; recorded as a separate decision node.
    "person:operator": PERSON,
}

# A rule reports the origin of the value it reads.
RULE_ORIGINS = {
    **dict.fromkeys(INSTITUTION_RULES, INSTITUTION),
    **dict.fromkeys(TIME_RULES, RULE),
    **dict.fromkeys(LABEL_RULES, RULE),
    MUNICIPAL_UNIT_RULE: RULE,
    **dict.fromkeys(AUTHORITY_RULES, AUTHORITY),
    **dict.fromkeys(TEXT_RULES, RULE),
    **dict.fromkeys(LINK_DOUBT_RULES, INSTITUTION),
    **dict.fromkeys(IIIF_RULES, INSTITUTION),
    **{rule: INSTITUTION if rule in STATED_RELATION_RULES else RULE for rule in RELATION_RULES},
}
# Producers whose statements cite a substring of a text field and so carry kp:span.
SPAN_PRODUCERS = frozenset({*LLM_PRODUCERS, *TEXT_RULES})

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
# Coarseness of a granularity, for kp:within: a place is never coarser than the place it lies in.
LEVEL_RANK = {"address": 0, "building": 0, "street": 1, "district": 2, "settlement": 3, "region": 4, "country": 5}
# What a value is about (knowledge/data-model.md, Statement, kp:concerns).
CONCERNS = frozenset({"object", "depicted_object", "person", "provenance"})
OBJECT_PATTERN = re.compile(r"^kp:(place|person|period|theme)/[^\s/]+$")
# The last segment hashes the statement's content within its record (pipeline/build.py, statement_id).
STMT_HASH_LENGTH = 12
STMT_PATTERN = re.compile(rf"^kp:stmt/[^\s/]+/[0-9a-f]{{{STMT_HASH_LENGTH}}}$")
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
        "kp:producer",
        "kp:concerns",
    ):
        if key not in stmt:
            _fail(f"Statement lacks {key}", stmt)
    if stmt["kp:concerns"] not in CONCERNS:
        _fail(f"Unknown kp:concerns {stmt['kp:concerns']!r}", stmt)
    if not STMT_PATTERN.match(stmt["@id"]):
        _fail("Statement id is not kp:stmt/<uuid>/<content hash>", stmt)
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
    if stmt["kp:producer"] != producer:
        _fail(
            f"kp:producer {stmt['kp:producer']!r} is not the statement's producer {producer!r}",
            stmt,
        )
    if "kp:reconciliationLink" in stmt:
        link = stmt["kp:reconciliationLink"]
        if not isinstance(link, dict) or not AUTHORITY_URI.fullmatch(str(link.get("@id", ""))):
            _fail("kp:reconciliationLink lacks an authority URI", stmt)
        link_producer = link.get("kp:producer")
        if link_producer not in ("kulturpool:edm", *LABEL_RULES):
            _fail(f"Unknown kp:reconciliationLink producer {link_producer!r}", stmt)
        if (link.get("kp:origin"), link.get("kp:status")) != (origin_of(link_producer), initial_status(link_producer)):
            _fail("kp:reconciliationLink origin or status does not match its producer", stmt)
        if link.get("kp:coordinateBridge") not in (None, MUNICIPAL_UNIT_RULE):
            _fail("Unknown kp:coordinateBridge producer", stmt)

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
            if producer_class(producer) != PERSON and origin_of(producer) != same["kp:origin"]:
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
        if not AUTHORITY_URI.match(str(within.get("prov:wasDerivedFrom", ""))):
            _fail(f"kp:within prov:wasDerivedFrom {within.get('prov:wasDerivedFrom')!r} is no authority URI", entity)
    # The institution's own coordinates stand beside authority coordinates only where they
    # conflict (pipeline/reconcile.py); they never become schema:geo.
    institution_geo = entity.get("kp:institutionGeo")
    if institution_geo is not None:
        if institution_geo.get("kp:origin") != INSTITUTION:
            _fail("kp:institutionGeo without origin institution", entity)
        if origin_of(str(institution_geo.get("kp:producer"))) != INSTITUTION:
            _fail("kp:institutionGeo without an institution producer", entity)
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
    """Reject a kp:within link to a place outside `places`, a child coarser than its parent, and
    any cycle in the hierarchy.

    `places` maps the place ids of one graph to their entities; the check
    walks every chain, so a cycle of any length fails. A region within a
    settlement contradicts the levels (knowledge/data-model.md, Entities:
    street within district within settlement within region and country).
    """
    for pid, entity in places.items():
        for within in entity.get("kp:within", []):
            if within["@id"] not in places:
                _fail(f"kp:within target {within['@id']!r} is not an entity of the graph", entity)
            inner, outer = entity.get("kp:granularity"), places[within["@id"]].get("kp:granularity")
            if inner in LEVEL_RANK and outer in LEVEL_RANK and LEVEL_RANK[inner] > LEVEL_RANK[outer]:
                _fail(f"kp:within: a {inner} lies within the finer {outer} {within['@id']!r}", entity)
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


TIME_SPAN_KEYS = frozenset({"kp:begin", "kp:end", "kp:origin", "kp:sourceField", "kp:producer", "kp:concerns"})
# kp:span and kp:run stand on an llm-agent span, as on an llm-agent statement (contract proposal).
TIME_SPAN_EXTRA = frozenset({"kp:edtf", "kp:original", "kp:qualifiers", "kp:timeRole", "kp:span", "kp:run"})
# "lifetime" (a creator's life span) is an addition beyond the contract, proposed to the orchestrator.
TIME_ROLES = frozenset({"creation", "publication", "depicted", "collecting", "lifetime"})


def validate_time_span(span: dict, node_id: str) -> None:
    """Reject a time span that breaks the contract: keys, integer years, order, a registered rule.

    A span names its form rule in `kp:producer`, whose origin must be the
    span's origin; `kp:qualifiers` holds registered rule ids only.
    """
    node = {"@id": node_id}
    if not set(span) >= TIME_SPAN_KEYS or set(span) - TIME_SPAN_KEYS - TIME_SPAN_EXTRA:
        _fail(f"Time span keys {sorted(span)} break the contract", node)
    begin, end = span["kp:begin"], span["kp:end"]
    if type(begin) is not int or type(end) is not int or begin > end:  # bool is an int subclass
        _fail("Time span begin/end are not ordered integers", node)
    if span["kp:origin"] not in ORIGINS:
        _fail(f"Time span origin {span['kp:origin']!r} unknown", node)
    if span.get("kp:timeRole", "creation") not in TIME_ROLES:
        _fail(f"Time span role {span['kp:timeRole']!r} unknown", node)
    if span["kp:concerns"] not in CONCERNS:
        _fail(f"Time span kp:concerns {span['kp:concerns']!r} unknown", node)
    for rule in span.get("kp:qualifiers", []):
        producer_class(rule)
    if origin_of(span["kp:producer"]) != span["kp:origin"]:
        _fail(
            f"Time span producer {span['kp:producer']!r} does not match origin {span['kp:origin']!r}",
            node,
        )
    if span["kp:origin"] == LLM_AGENT:
        where = span.get("kp:span")
        if not (isinstance(where, list) and len(where) == 2 and all(type(i) is int for i in where)):
            _fail("llm-agent time span lacks kp:span [begin, end]", node)
        if not str(span.get("kp:run", "")).startswith("kp:run/") or not span.get("kp:original"):
            _fail("llm-agent time span lacks kp:run or kp:original", node)
    elif "kp:span" in span or "kp:run" in span:
        _fail("kp:span and kp:run stand only on an llm-agent time span", node)


def validate_span_original(
    span: dict, raw_dates: dict[str, list[str]], node_id: str, raw_text: dict | None = None
) -> None:
    """Reject a time span whose kp:original is not what the raw date field states.

    The original joins the field's values with " | " (pipeline/timespan.py), so
    each part must be a value of the raw export field named in kp:sourceField.
    An llm-agent span quotes a span of a date or text field: its original must be
    the field text at kp:span, token-bounded (`raw_text` holds the text fields).
    A life span (sourceField creator) quotes the agent's dates and is checked in
    stage 3 only (shortcut: the raw creator entity is not kept in raw_fields).
    """
    if span.get("kp:origin") == LLM_AGENT:
        field = span["kp:sourceField"]
        value = raw_dates[field] if field in raw_dates else (raw_text or {}).get(field)
        _check_span({"@id": node_id}, field_text(value), span["kp:span"], span["kp:original"])
        return
    if span["kp:sourceField"] == "creator" or "kp:original" not in span:
        return
    values = set(raw_dates.get(span["kp:sourceField"], []))
    original = span["kp:original"]
    if original not in values and not all(part in values for part in original.split(" | ")):
        _fail(f"Time span original {original!r} is not in the raw field {span['kp:sourceField']!r}", {"@id": node_id})


RELATION_KEYS = (
    "@id",
    "@type",
    "kp:relationType",
    "kp:source",
    "kp:target",
    "kp:basis",
    "kp:origin",
    "kp:status",
    "kp:rule",
)
# Bases that name entities the graph does not hold yet (persons, themes): such a
# relation cites the raw values it rests on in kp:sourceValues (data-model.md, Relation).
SOURCE_VALUE_BASES = ("kp:person/", "kp:theme/")
PERSON_ID = re.compile(r"^kp:person/\S+$")


def check_relation_rule(node: dict) -> str:
    """The registered relation rule a relation or group names in kp:rule, or a ValueError.

    Network wrote unprefixed ids ("same-place") before the register; the
    message names the missing prefix so the producing step can switch.
    """
    rule = node.get("kp:rule")
    if not isinstance(rule, str):
        _fail("kp:rule is missing", node)
    if rule not in RELATION_RULES:
        if f"rule:{rule}" in RELATION_RULES:
            _fail(f"kp:rule {rule!r} lacks the prefix 'rule:' (expected 'rule:{rule}')", node)
        _fail(f"kp:rule {rule!r} is not a registered relation rule", node)
    if node.get("kp:relationType") != RELATION_RULES[rule]:
        _fail(f"kp:rule {rule!r} does not produce {node.get('kp:relationType')!r}", node)
    return rule


def validate_relation(relation: dict, node_ids: set[str] | frozenset[str]) -> None:
    """Reject a relation that breaks the contract or points outside the graph.

    `node_ids` holds the record and group ids of the graph the relation joins.
    The rule (kp:rule) must be registered for the relation type. A rule-made
    relation has origin rule or llm-agent and status proposal or doubted; only
    rule:stated-reference gives origin institution and stated-by-source. No
    relation is confirmed yet, because no person has decided one. The basis is
    a string, or for kp:correspondence a list of letter records of the graph;
    a person or theme basis needs kp:sourceValues on records of the graph.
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
    rule = check_relation_rule(relation)
    origin, status = relation["kp:origin"], relation["kp:status"]
    if status == "confirmed":
        _fail("Relation confirmed without a person's decision", relation)
    if rule in STATED_RELATION_RULES:
        if (origin, status) != (INSTITUTION, "stated-by-source"):
            _fail(f"{rule} states a link of the institution: origin institution, status stated-by-source", relation)
    elif origin not in (RULE, LLM_AGENT) or status not in ("proposal", "doubted"):
        _fail(f"A rule-made relation is a proposal with origin rule or llm-agent, not {origin!r}/{status!r}", relation)
    basis = relation["kp:basis"]
    if relation["kp:relationType"] == "kp:correspondence" and isinstance(basis, list):
        if not basis or any(b not in node_ids for b in basis):
            _fail("Correspondence basis names letters outside the graph", relation)
    elif not (isinstance(basis, str) and basis.strip()):
        _fail(f"Relation basis {basis!r} is not a non-empty string", relation)
    elif basis.startswith(SOURCE_VALUE_BASES):
        values = relation.get("kp:sourceValues")
        if not (isinstance(values, list) and values) or any(
            not isinstance(v, dict) or v.get("kp:record") not in node_ids or not v.get("kp:verbatim") for v in values
        ):
            _fail(f"Relation on {basis.split('/')[0]} lacks kp:sourceValues on records of the graph", relation)
    for end in ("kp:source", "kp:target"):
        # A correspondence edge joins writer and addressee (kp:person to kp:person); persons are no
        # graph entities yet, so its ends are person ids and its letters stand in kp:basis.
        if relation["kp:relationType"] == "kp:correspondence" and PERSON_ID.match(str(relation[end])):
            continue
        if relation[end] not in node_ids:
            _fail(f"Relation {end} {relation[end]!r} lies outside the graph", relation)


def may_place(stmt: dict) -> bool:
    """Whether a statement may become kp:placedBy: it concerns the object itself, or it is a
    kp:depictedPlace of a depicted object (knowledge/data-model.md, Statement, kp:concerns)."""
    concerns = stmt.get("kp:concerns")
    return concerns == "object" or (concerns == "depicted_object" and stmt.get("kp:predicate") == "kp:depictedPlace")


# Every record names its source and licence (knowledge/data-model.md, Record;
# knowledge/plan.md, Material): stage 7 refuses a record without them.
RECORD_REQUIRED = ("schema:url", "schema:provider", "kp:objectRightsUri", "kp:metadataRights")
METADATA_RIGHTS = "http://creativecommons.org/publicdomain/zero/1.0/"
CC_LICENCE = re.compile(r"creativecommons\.org/licenses/")
RULE_KINDS = frozenset({"text", "link"})
EDM_TYPES = frozenset({"IMAGE", "TEXT", "SOUND", "VIDEO", "3D"})


def validate_record(node: dict) -> None:
    """Reject a record node without source link, provider, rights or attribution, or with a wrong rule kind.

    `kp:iiifImageApi` stands only beside `kp:iiifService` and is "2" or "3".
    The object-type fields are optional for graphs built before their introduction.

    `kp:attribution` is required for a CC-licensed image. `kp:placementRuleKind`
    stands exactly when `kp:placementOrigin` is rule: "text" when the placing
    statement is a rule's text match, "link" when a rule linked the
    institution's place label to the authority record that gives the coordinate.
    """
    for key in RECORD_REQUIRED:
        if not (isinstance(node.get(key), str) and node[key].strip()):
            _fail(f"Record lacks {key}", node)
    if node["kp:metadataRights"] != METADATA_RIGHTS:
        _fail("kp:metadataRights is not the CC0 URI", node)
    if CC_LICENCE.search(node["kp:objectRightsUri"]) and not node.get("kp:attribution"):
        _fail("CC-licensed image without kp:attribution", node)
    api = node.get("kp:iiifImageApi")
    if api is not None and (api not in IMAGE_API_VERSIONS or not node.get("kp:iiifService")):
        _fail(f"kp:iiifImageApi {api!r} is not 2 or 3 on a record with kp:iiifService", node)
    edm_type = node.get("kp:edmType")
    if edm_type is not None and (not isinstance(edm_type, str) or edm_type not in EDM_TYPES):
        _fail(f"kp:edmType {edm_type!r} is not an EDM type", node)
    dc_types = node.get("kp:dcType", [])
    if not isinstance(dc_types, list) or any(not isinstance(value, str) or not value.strip() for value in dc_types):
        _fail("kp:dcType must be a list of nonblank source strings", node)
    if (node.get("kp:timeSpan") or {}).get("kp:concerns", "object") != "object":
        _fail("The primary kp:timeSpan does not concern the object", node)
    placing = next((s for s in node.get("kp:statements", []) if s["@id"] == node.get("kp:placedBy")), None)
    if placing is not None and not may_place(placing):
        _fail(f"kp:placedBy names a statement that concerns {placing.get('kp:concerns')!r}", node)
    kind = node.get("kp:placementRuleKind")
    if node.get("kp:placementOrigin") != RULE:
        if "kp:placementRuleKind" in node:
            _fail("kp:placementRuleKind on a placement whose origin is not rule", node)
        return
    if kind not in RULE_KINDS:
        _fail(f"kp:placementRuleKind {kind!r} is neither text nor link", node)
    if placing is None or (placing["kp:origin"] == RULE) != (kind == "text"):
        _fail(f"kp:placementRuleKind {kind!r} does not fit the placing statement", node)
