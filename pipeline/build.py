"""Stage 7: merge and validate the JSON-LD graph of a sample in the shape of knowledge/data-model.md.

Input: the outputs of stages 1 to 5 in `data/spacetime/<sample>/` (records,
mentions, time spans, resolution, entities, gazetteer proposals and the LLM
values of stage 5 with their places and run node) and the relations of stage 6 in
`data/network/<sample>/relations.jsonl` with their group nodes
(`groups.jsonl`), when that directory exists.

Output, one JSON-LD node per line, under `data/graph/<sample>/`:
- `records-NNNN.jsonld`: record nodes, SHARD_SIZE per shard;
- `entities.jsonld`: the place entities the statements reference, then the
  collection nodes;
- `runs.jsonld`: run nodes of reconcile, gazetteer and LLM runs;
- `relations.jsonld`: relation nodes, then the group nodes they point to;
- `summary.json`: counts per provider and by origin.

Statements: every non-placeholder place value of the institution becomes a
statement with the predicate and rule its role gives (`pipeline/roles.py`),
origin `institution`, status `stated-by-source`; a subject concept only if
stage 4 found it to be a place. Gazetteer matches become proposals with
origin `rule` (the rule claims the place, the authority gives only its
coordinates) and `kp:span`; LLM values proposals with origin
`llm-agent`, the model's `kp:concerns`, `kp:span` and `kp:run`. LLM time spans
join a record without a primary span (`with_llm_times`). Records without any place stay in the
graph with an empty statement list; the institution's seat is never used as
a fallback place (knowledge/plan.md).

Validation (knowledge/pipeline.md, Merge and validation) stops the build on a
statement without origin or with an unregistered producer, a non-verbatim
value, a coordinate without authority origin, a time span off the contract,
or a relation pointing outside the graph. Relations are validated against the
record and group ids of this sample; the network directory is per sample, so
a dangling endpoint is a contract violation, not a sample mismatch.

Each record carries `kp:placedBy`, the statement that positions it (finest
place with authority coordinates; ties institution > authority > rule >
llm-agent; a country never places a record with another place statement),
`kp:placementOrigin`, the weakest origin along statement, place link and
coordinate, and `kp:placementLink`, the URI of the placing statement's
reconciliation link when known, otherwise the place's coordinate link.
`kp:timeSpan` is the primary span (creation, publication or collecting, never
depicted) and `kp:timeSpans` lists every span with its role. Places enter the
graph with their kp:within ancestors; stage 7 also fails on a kp:within link
outside the graph or a cycle, on a verbatim that is not in the raw export line
(`raw_fields`), and on a relation whose evidence or basis does not resolve.

Additions beyond the contract, all pending data-model proposals:
`kp:iiifService`, `kp:iiifImageApi` and `kp:iiifManifest` on records; `@type: kp:Statement` on
statements; `kp:edtf`, `kp:original`, `kp:producer`, `kp:qualifiers` on time
spans; `kp:producer` on sameAs entries; `kp:span` and `kp:run` on llm-agent
time spans; `kp:sourceField` values
`currentLocation` and `coverage`; `kp:institutionGeo` on places; run nodes for
the deterministic gazetteer, reconcile and LLM runs with
`prov:startedAtTime` null (their identity is the hash of their inputs, so
reruns stay identical); collection nodes `kp:collection/<slug>`.
"""

from __future__ import annotations

import json
import shutil
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from pipeline._common import (
    GRAPH_OUT,
    REPO,
    canonical_json,
    display_path,
    read_jsonl,
    sample_out,
    sha256_text,
    write_json,
    write_jsonl,
)
from pipeline.normalise import SAMPLES_DIR, raw_fields, read_sample
from pipeline.reconcile_expansion import FILENAME as EXPANSION_FILENAME
from pipeline.reconcile_expansion import Expansion, for_mention, load_expansion
from pipeline.roles import SPATIAL_PRINTER_MIXED
from schema.producers import (
    LABEL_RULES,
    STMT_HASH_LENGTH,
    check_relation_rule,
    initial_status,
    may_place,
    origin_of,
    validate_place,
    validate_record,
    validate_relation,
    validate_span_original,
    validate_statement,
    validate_time_span,
    validate_within,
)

FIXTURE = REPO / "tests" / "fixtures" / "pipeline" / "graph-sample.jsonl"
SAMPLES = SAMPLES_DIR
NETWORK = REPO / "data" / "network"
SHARD_SIZE = 10_000
# Placement rule (knowledge/plan.md, 2026-11-30): the finest place with
# authority coordinates positions a record, also when an LLM proposed it; ties
# go to the stronger origin, then to statement order. The current place is
# never used, because it names the holding institution (never its seat).
PLACEMENT_GRANULARITY = (
    "building",
    "address",
    "street",
    "district",
    "settlement",
    "region",
    "country",
    None,
)
PLACEMENT_ORIGIN = ("institution", "authority", "rule", "llm-agent")
GAZETTEER_RULE = "rule:gazetteer-text"
# "Values from institution fields default to object" (knowledge/data-model.md, Statement):
# every place statement quotes a field of the institution's record, structured or free text,
# so each takes the default until a reading of the value (benchmark, person) says otherwise.
INSTITUTION_FIELD_CONCERNS = "object"


def _raw_by_record(sample: str) -> Iterator[tuple[str, dict]]:
    """Yield (record id, raw fields) in export order; stage 1 keeps that order."""
    for line in read_sample(sample, SAMPLES):
        yield line["kp_id"], raw_fields(line)


def _raw_for(raw: Iterator[tuple[str, dict]], record_id: str) -> dict | None:
    """Advance the raw iterator to record_id (stage 1 may have skipped broken lines)."""
    for rid, fields in raw:
        if rid == record_id:
            return fields
    return None


def record_fields(record: dict) -> dict:
    return {
        "spatial": record["spatial"],
        "currentLocation": record["currentLocation"],
        "coverage": record["coverage"],
        "subject": record["subject"],
        "title": record["title"],
        "description": record["description"],
    }


def statement_id(record_id: str, stmt: dict, producer: str) -> str:
    """`kp:stmt/<uuid>/<hash>`, a hash of what the statement says within its record.

    A positional id would let a relation built on an older graph cite whatever
    statement now stands at that position; a content id changes whenever the
    predicate, place, field, producer or wording changes, so stage 7 catches
    stale evidence.
    """
    key = [stmt["kp:predicate"], stmt["kp:object"], stmt["kp:sourceField"], producer, stmt["kp:verbatim"]]
    return f"kp:stmt/{record_id}/{sha256_text(canonical_json(key))[:STMT_HASH_LENGTH]}"


def _statements(
    record: dict,
    mentions: list[dict],
    resolution: dict,
    gazetteer: list[dict],
    proposals: list[dict],
    entities: dict[str, dict] | None = None,
    expansion: Expansion | None = None,
) -> list[tuple[dict, str]]:
    """(statement, producer) pairs; the producer is also written to kp:producer."""
    pairs, seen = [], set()
    uuid = record["id"]

    def add(stmt: dict, producer: str) -> None:
        pairs.append(({"@id": statement_id(uuid, stmt, producer), "@type": "kp:Statement", **stmt}, producer))

    for mention in mentions:
        if not mention["placeKey"]:
            continue
        resolved = resolution.get(mention["placeKey"]) or {}
        if expansion:
            resolved = for_mention(record["provider"], mention, expansion) or resolved
        if not resolved.get("isPlace"):
            continue
        verbatim = mention["verbatim"].strip()
        dedup = (resolved["placeId"], mention["predicate"], mention["field"], verbatim)
        if dedup in seen:
            continue
        seen.add(dedup)
        producer = mention["roleRule"]
        entity = (entities or {}).get(resolved["placeId"], {})
        link = reconciliation_link(mention["placeKey"], resolved, entity)
        add(
            {
                "kp:predicate": mention["predicate"],
                "kp:object": resolved["placeId"],
                "kp:origin": origin_of(producer),
                "kp:status": initial_status(producer),
                "kp:sourceField": mention["field"],
                "kp:verbatim": verbatim,
                "kp:producer": producer,
                "kp:concerns": INSTITUTION_FIELD_CONCERNS,
                "kp:humanVerified": False,
                **({"kp:reconciliationLink": link} if link else {}),
            },
            producer,
        )
    for match in gazetteer:
        add(
            {
                "kp:predicate": "kp:place",
                "kp:object": match["placeId"],
                "kp:origin": origin_of(GAZETTEER_RULE),
                "kp:status": initial_status(GAZETTEER_RULE),
                "kp:sourceField": match["sourceField"],
                "kp:verbatim": match["verbatim"],
                "kp:span": match["span"],
                "kp:run": match["run"],
                "kp:producer": GAZETTEER_RULE,
                "kp:concerns": INSTITUTION_FIELD_CONCERNS,
                "kp:humanVerified": False,
            },
            GAZETTEER_RULE,
        )
    for proposal in proposals:
        # The LLM states what its value concerns (knowledge/benchmark.md), so no default applies.
        add(
            {
                "kp:predicate": proposal["predicate"],
                "kp:object": proposal["placeId"],
                "kp:origin": origin_of(proposal["producer"]),
                "kp:status": initial_status(proposal["producer"]),
                "kp:sourceField": proposal["sourceField"],
                "kp:verbatim": proposal["verbatim"],
                "kp:span": proposal["span"],
                "kp:run": proposal["run"],
                "kp:producer": proposal["producer"],
                "kp:concerns": proposal["concerns"],
                "kp:humanVerified": False,
            },
            proposal["producer"],
        )
    return pairs


def placed_by(statements: list[dict], entities: dict[str, dict]) -> str | None:
    """Id of the statement that positions the record (`kp:placedBy`, contract proposal), or None.

    Only a statement that concerns the object (or the depicted object of a
    kp:depictedPlace) may position it (`may_place`). A country never positions
    a record that has any other place statement: a
    country heading ("Österreich" as GND subject in the Wienbibliothek spatial)
    would otherwise stand for a finer place that only lacks coordinates.
    """
    located = [s for s in statements if s["kp:predicate"] != "kp:currentPlace" and may_place(s)]
    finer = any(entities.get(s["kp:object"], {}).get("kp:granularity") != "country" for s in located)
    candidates = [
        (
            PLACEMENT_GRANULARITY.index(entities[s["kp:object"]].get("kp:granularity")),
            PLACEMENT_ORIGIN.index(s["kp:origin"]),
            n,
            s["@id"],
        )
        for n, s in enumerate(statements)
        if s in located
        and "schema:geo" in entities.get(s["kp:object"], {})
        and not (finer and entities[s["kp:object"]].get("kp:granularity") == "country")
    ]
    return min(candidates)[3] if candidates else None


# Decided by the human operator (knowledge/plan.md, Decisions, "Placement origin"):
# the coordinate itself, always from an authority, counts in the weakest-origin
# chain, so a placement by an institution URI counts as authority.
COORDINATE_IN_CHAIN = True
# Origins from strongest to weakest; a placement is as weak as its weakest step.
ORIGIN_STRENGTH = ("institution", "authority", "rule", "llm-agent")
# sameAs entries derived from another link of the same entity (not its identity).
DERIVED_LINK_RULES = frozenset({"rule:gnd-sameas-wikidata", "rule:geonames-wikidata-p1566", "rule:authority-within"})
AUTHORITY_BY_KIND = {
    "gnd": "https://d-nb.info/gnd/",
    "geonames": "https://sws.geonames.org/",
    "wikidata": "http://www.wikidata.org/entity/",
}
AUTHORITY_PREFIXES = tuple(AUTHORITY_BY_KIND.values())


def _norm(uri: str) -> str:
    return uri.rstrip("/") if uri.startswith(AUTHORITY_BY_KIND["geonames"]) else uri


def reconciliation_link(place_key: str, resolved: dict, entity: dict) -> dict | None:
    """Authority URI used by this reconciliation, with the producer of this match."""
    via = resolved.get("via")
    if via != "institution-uri" and via not in LABEL_RULES:
        return None
    producer = "kulturpool:edm" if via == "institution-uri" else via
    links = entity.get("schema:sameAs", [])
    uri = resolved.get("linkUri")
    if uri is None:
        # Older stage outputs record the path but omit the selected authority URI.
        links = [s for s in links if s.get("kp:status") != "doubted"]
        kind, _, local = place_key.partition(":")
        if kind in AUTHORITY_BY_KIND:
            uri = AUTHORITY_BY_KIND[kind] + local
        elif via in LABEL_RULES:
            gnd = [s for s in links if s["@id"].startswith(AUTHORITY_BY_KIND["gnd"])]
            candidates = [s for s in gnd if s.get("kp:producer") == via] or gnd
            if len(candidates) == 1:
                uri = candidates[0]["@id"]
    same = next((s for s in links if uri and _norm(s["@id"]) == _norm(uri)), None)
    if same is None:
        return None
    link = {
        "@id": same["@id"],
        "kp:origin": origin_of(producer),
        "kp:status": initial_status(producer),
        "kp:producer": producer,
    }
    if bridge := resolved.get("coordinateBridge"):
        link["kp:coordinateBridge"] = bridge
    return link


def placement(statement: dict | None, entity: dict | None) -> tuple[str | None, str | None]:
    """(kp:placementOrigin, kp:placementLink) of the statement that positions a record.

    The origin is the weakest along statement -> place link -> coordinate
    (knowledge/data-model.md, Statement). When the placing statement gives its
    own reconciliation link, use that claim before the coordinate's origin.
    Otherwise `kp:placementLink` is the sameAs
    link that supplies the coordinate (the entry whose URI the coordinates
    were derived from), or that URI itself when the entity is the authority
    record. When that link was derived from another link of the entity
    (`rule:gnd-sameas-wikidata`, `rule:geonames-wikidata-p1566`), the
    entity's identity link (its strongest underived authority sameAs entry)
    also enters the chain, since the label reached the coordinate through it.
    The coordinate's own authority origin counts in the chain, as the human
    operator decided (COORDINATE_IN_CHAIN).
    """
    if statement is None or entity is None:
        return None, None
    origins = [statement["kp:origin"], *(["authority"] if COORDINATE_IN_CHAIN else [])]
    links = [s for s in entity.get("schema:sameAs", []) if s["@id"].startswith(AUTHORITY_PREFIXES)]
    source = _norm(entity.get("schema:geo", {}).get("prov:wasDerivedFrom", ""))
    coordinate = next((s for s in links if _norm(s["@id"]) == source), None)
    if link := statement.get("kp:reconciliationLink"):
        origins.append(link["kp:origin"])
        if coordinate and coordinate.get("kp:producer") in DERIVED_LINK_RULES:
            origins.append(coordinate["kp:origin"])
        if bridge := link.get("kp:coordinateBridge"):
            origins.append(origin_of(bridge))
        return max(origins, key=ORIGIN_STRENGTH.index), link["@id"]
    own = [s for s in links if s.get("kp:producer") not in DERIVED_LINK_RULES]
    identity = min(own or links, key=lambda s: (ORIGIN_STRENGTH.index(s["kp:origin"]), s["@id"]), default=None)
    if coordinate:
        origins.append(coordinate["kp:origin"])
    if identity and (coordinate is None or coordinate.get("kp:producer") in DERIVED_LINK_RULES):
        origins.append(identity["kp:origin"])
    link = coordinate["@id"] if coordinate else entity.get("schema:geo", {}).get("prov:wasDerivedFrom")
    return max(origins, key=ORIGIN_STRENGTH.index), link


def time_spans(spans: dict) -> list[dict]:
    """Every span of a record with its role (`kp:timeSpans`); the primary one comes first."""
    return spans.get("spans") or [span for span in (spans.get("creation"), spans.get("subject")) if span]


def rule_kind(statement: dict | None, origin: str | None) -> str | None:
    """kp:placementRuleKind: "text" when a rule found the place in free text, "link" when a
    rule linked the institution's place label to the authority record; None unless the
    placement origin is rule (knowledge/data-model.md, Record)."""
    if origin != "rule" or statement is None:
        return None
    return "text" if statement["kp:origin"] == "rule" else "link"


def record_node(record: dict, spans: dict, statements: list[dict], placed: str | None = None,
                origin: str | None = None, link: str | None = None, kind: str | None = None) -> dict:  # fmt: skip
    node = {
        "@id": f"kp:record/{record['id']}",
        "@type": "schema:CreativeWork",
        "schema:identifier": record["id"],
        "schema:name": " / ".join(record["title"]) or record["identifier"] or record["id"],
        "schema:provider": f"kp:collection/{record['providerSlug']}",
        "schema:url": record["url"],
        "kp:preview": record["preview"],
        "kp:iiifService": record["iiifService"],
        # Image API version of the probed service (pipeline/normalise.py, IIIF rule); contract proposal.
        # Records of a stage-1 output written before the rule carry none.
        "kp:iiifImageApi": record.get("iiifImageApi"),
        "kp:iiifManifest": record["iiifManifest"],
        "kp:objectRights": record["objectRights"],
        "kp:objectRightsUri": record["objectRightsUri"],
        "kp:metadataRights": record["metadataRights"],
        "kp:contentHash": record["contentHash"],
        "kp:retrieved": record["retrieved"],
        "kp:attribution": record["attribution"],
        "kp:timeSpan": spans.get("creation"),
        "kp:timeSpans": time_spans(spans),
        # Why a record has no primary span (pipeline/timespan.py DATE_GAPS); contract proposal.
        "kp:dateGap": spans.get("dateGap") if not spans.get("creation") else None,
        "kp:placedBy": placed,
        "kp:placementOrigin": origin,
        "kp:placementLink": link,
    }
    if kind:
        node["kp:placementRuleKind"] = kind
    node["kp:statements"] = statements
    return node


def _rows(path: Path) -> list[dict]:
    return list(read_jsonl(path)) if path.exists() else []


def with_llm_times(spans: dict, llm: dict | None) -> dict:
    """A record's stage-3 spans with the LLM spans of stage 5 (a record without a primary span only).

    The LLM primary span, if any, becomes kp:timeSpan and leads kp:timeSpans; the other LLM spans follow
    the rule spans.
    """
    if not llm or spans.get("creation"):
        return spans
    primary = llm["primary"]
    others = [s for s in llm["spans"] if s is not primary and s != primary]
    return {**spans, "creation": primary, "spans": [*([primary] if primary else []), *time_spans(spans), *others]}


def _by_record(path: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    if path.exists():
        for row in read_jsonl(path):
            out.setdefault(row["recordId"], []).append(row)
    return out


def _relations(
    sample: str,
    node_ids: set[str],
    statements: dict[str, dict] | None = None,
    entity_ids: set[str] = frozenset(),
    merge: bool = True,
) -> tuple[list[dict], list[dict], dict]:
    """Relations and group nodes of stage 6 for this sample, validated against the graph.

    `statements` maps each statement id of the graph to its statement. Every
    `kp:evidence` statement id and every `kp:basis` that names a graph entity
    (kp:place/, kp:collection/) must resolve in this graph, and the evidence of
    a kp:samePlace relation must state the relation's basis place (in its
    kp:placeRole, when given), or the build fails: a relation built on an
    earlier graph is stale and stage 6 must run again (knowledge/pipeline.md,
    Running). Without a relations
    file, or with `merge` False (the first merge of the run order), the graph
    is built without relations.
    """
    directory = NETWORK / sample
    path = directory / "relations.jsonl"
    if not merge:
        return [], [], {"source": None, "note": "first merge: relations not read (--without-relations)"}
    if not path.exists():
        return (
            [],
            [],
            {
                "source": None,
                "note": f"{display_path(path)} missing; no relations merged",
            },
        )
    groups = list(read_jsonl(directory / "groups.jsonl")) if (directory / "groups.jsonl").exists() else []
    ids = node_ids | {g["@id"] for g in groups}
    for group in groups:
        check_relation_rule(group)
    relations = list(read_jsonl(path))
    # kp:correspondence edges join persons (knowledge/data-model.md, Relation); network writes them apart.
    if (directory / "correspondence.jsonl").exists():
        relations += list(read_jsonl(directory / "correspondence.jsonl"))
    statements = statements or {}
    stale = []
    for relation in relations:
        validate_relation(relation, ids)
        missing = [e for e in relation.get("kp:evidence", []) if e not in statements]
        basis = relation.get("kp:basis")
        if isinstance(basis, str) and basis.startswith(("kp:place/", "kp:collection/")) and basis not in entity_ids:
            missing.append(basis)
        if relation["kp:relationType"] == "kp:samePlace":
            role = relation.get("kp:placeRole")
            missing += [
                f"{e} states {statements[e]['kp:object']} as {statements[e]['kp:predicate']}"
                for e in relation.get("kp:evidence", [])
                if e in statements
                and (statements[e]["kp:object"] != basis or (role and statements[e]["kp:predicate"] != role))
            ]
        if missing:
            stale.append(f"{relation['@id']}: {missing[:3]}")
    if stale:
        raise ValueError(
            f"{len(stale)} relations cite statements or entities outside the graph (stale; rerun the network "
            f"step on this graph): " + "; ".join(stale[:5])
        )
    used = {r["kp:target"] for r in relations} | {r["kp:source"] for r in relations}
    groups = [g for g in groups if g["@id"] in used]
    return (
        relations,
        groups,
        {
            "source": display_path(path),
            "relations": len(relations),
            "groups": len(groups),
            "byType": dict(Counter(r["kp:relationType"] for r in relations).most_common()),
            "byOrigin": dict(Counter(r["kp:origin"] for r in relations).most_common()),
            # Enforced above: every evidence id resolves, so both counts are equal in a built graph.
            "evidenceIds": sum(len(r.get("kp:evidence", [])) for r in relations),
            "evidenceIdsInGraph": sum(e in statements for r in relations for e in r.get("kp:evidence", [])),
        },
    )


class _Shards:
    """Record shards written as the build goes, and the entity, run, relation and summary files written
    after validation, all into a temporary directory that replaces the old graph files only when the
    whole build validates, so a failed build leaves the previous graph intact."""

    def __init__(self, graph: Path) -> None:
        self.graph = graph
        self.tmp = graph / ".records-tmp"
        shutil.rmtree(self.tmp, ignore_errors=True)
        self.tmp.mkdir(parents=True)
        self.count, self.handle = 0, None

    def write(self, node: dict) -> None:
        if self.count % SHARD_SIZE == 0:
            self._close()
            path = self.tmp / f"records-{self.count // SHARD_SIZE:04d}.jsonld"
            self.handle = path.open("w", encoding="utf-8", newline="\n")
        self.handle.write(json.dumps(node, ensure_ascii=False))
        self.handle.write("\n")
        self.count += 1

    def _close(self) -> None:
        if self.handle:
            self.handle.close()
            self.handle = None

    def commit(self) -> None:
        """Swap the new files in: each replaces its namesake atomically, then shards of an earlier,
        larger build are removed, so no moment leaves the graph without its records."""
        self._close()
        if self.count == 0:
            (self.tmp / "records-0000.jsonld").write_text("", encoding="utf-8")
        new = sorted(self.tmp.glob("records-*.jsonld"))
        names = {shard.name for shard in new}
        for path in sorted(self.tmp.iterdir()):
            path.replace(self.graph / path.name)
        for old in self.graph.glob("records-*.jsonld"):
            if old.name not in names:
                old.unlink()
        self.tmp.rmdir()

    def discard(self) -> None:
        self._close()
        shutil.rmtree(self.tmp, ignore_errors=True)


def run(sample: str, with_relations: bool = True) -> dict:
    """Merge the stage outputs of a sample into graph shards and return the summary.

    `with_relations` False builds the first merge of the run order, before the
    network step has built relations on this graph. Records stream through:
    each node is validated, counted for the summary and written to its shard
    at once, so memory holds the places, the statement index (id -> object and
    predicate, for the relation check) and the record ids, never the record
    nodes; a failed build leaves the previous shards in place.
    """
    out = sample_out(sample)
    resolution_path = out / "resolution.json"
    if not resolution_path.exists():
        raise SystemExit(f"ERROR {resolution_path} is missing. Run --stage reconcile first.")
    resolution = json.loads(resolution_path.read_text(encoding="utf-8"))
    entities = {e["@id"]: e for e in read_jsonl(out / "entities.jsonl")}
    gazetteer = _by_record(out / "gazetteer.jsonl")
    proposals = _by_record(out / "extract" / "llm.jsonl")
    # Places the LLM label pass resolved or labelled (stage 5); a place of stage 4 is never replaced.
    for entity in _rows(out / "extract" / "llm-entities.jsonl"):
        entities.setdefault(entity["@id"], entity)
    expansion = load_expansion(out / EXPANSION_FILENAME, resolution, entities)
    llm_times = {row["recordId"]: row for row in _rows(out / "extract" / "llm-times.jsonl")}
    runs = list(read_jsonl(out / "runs.jsonl")) if (out / "runs.jsonl").exists() else []
    run_ids = {r["@id"] for r in runs}
    raw = _raw_by_record(sample)
    graph = GRAPH_OUT / sample
    shards = _Shards(graph)
    summary = _Summary(entities)
    # Stages 2 and 3 write one row per record in the order of records.jsonl.
    rows = zip(
        read_jsonl(out / "records.jsonl"),
        read_jsonl(out / "mentions.jsonl"),
        (with_llm_times(row, llm_times.get(row["id"])) for row in read_jsonl(out / "timespans.jsonl")),
        strict=True,
    )
    try:
        return _merge(sample, with_relations, rows, resolution, gazetteer, proposals, entities, runs, run_ids, raw,
                      shards, summary, graph, expansion)  # fmt: skip
    except BaseException:
        shards.discard()  # any failure leaves the previous graph and no temporary shards
        raise


def _merge(sample: str, with_relations: bool, rows: Iterator, resolution: dict, gazetteer: dict, proposals: dict,
           entities: dict, runs: list[dict], run_ids: set[str], raw: Iterator, shards: _Shards, summary: _Summary,
           graph: Path, expansion: Expansion) -> dict:  # fmt: skip
    """The streaming body of run(): records, places, relations, then the files and the shard swap."""
    statement_ids: dict[str, dict] = {}
    record_ids: set[str] = set()
    violations, used = [], set()
    collections: dict[str, str] = {}
    for record, mention_row, span_row in rows:
        if not record["id"] == mention_row["id"] == span_row["id"]:
            raise SystemExit(f"ERROR stage outputs are out of record order at {record['id']!r}. Rerun stages 2 and 3.")
        node = _record(record, mention_row["mentions"], span_row, resolution, gazetteer, proposals, entities,
                       run_ids, raw, statement_ids, used, violations, expansion)  # fmt: skip
        record_ids.add(node["@id"])
        collections[record["providerSlug"]] = record["provider"]
        summary.add(node)
        shards.write(node)

    # The enclosing places of every referenced place enter the graph with it (kp:within).
    todo = sorted(used)
    while todo:
        for within in entities[todo.pop()].get("kp:within", []):
            if within["@id"] not in used and within["@id"] in entities:
                used.add(within["@id"])
                todo.append(within["@id"])
    places = [entities[pid] for pid in sorted(used)]
    for place in places:
        try:
            validate_place(place)
        except ValueError as exc:
            violations.append(str(exc))
    try:
        validate_within({p["@id"]: p for p in places})
    except ValueError as exc:
        violations.append(str(exc))
    try:
        entity_ids = {p["@id"] for p in places} | {f"kp:collection/{slug}" for slug in collections}
        relations, groups, relation_report = _relations(
            sample, record_ids, statement_ids, entity_ids, merge=with_relations
        )
    except ValueError as exc:
        violations.append(str(exc))
        relations, groups, relation_report = [], [], {}
    if violations:
        raise SystemExit(f"ERROR {len(violations)} contract violations:\n" + "\n".join(violations[:50]))

    collection_nodes = [
        {
            "@id": f"kp:collection/{slug}",
            "@type": "schema:Collection",
            "schema:name": name,
        }
        for slug, name in sorted(collections.items())
    ]
    write_jsonl(shards.tmp / "entities.jsonld", [*places, *collection_nodes])
    write_jsonl(shards.tmp / "runs.jsonld", runs)
    write_jsonl(shards.tmp / "relations.jsonld", [*relations, *groups])
    result = summary.result(sample, places, relation_report)
    write_json(shards.tmp / "summary.json", result)
    shards.commit()
    return result


def _record(record: dict, mentions: list[dict], spans: dict, resolution: dict, gazetteer: dict, proposals: dict,
            entities: dict, run_ids: set[str], raw: Iterator, statement_ids: dict, used: set[str],
            violations: list[str], expansion: Expansion | None = None) -> dict:  # fmt: skip
    """The validated node of one record; its statements enter `statement_ids` and its places `used`.

    A record missing from the raw export sample stops the build at once: the raw iterator has
    then run to its end, and restarting it per record would cost O(n^2) at S3.
    """
    pairs = _statements(
        record, mentions, resolution, gazetteer.get(record["id"], []), proposals.get(record["id"], []), entities
    )
    if (
        expansion
        and any(for_mention(record["provider"], mention, expansion) for mention in mentions)
        and not placed_by([statement for statement, _ in pairs], entities)
    ):
        pairs = _statements(
            record,
            mentions,
            resolution,
            gazetteer.get(record["id"], []),
            proposals.get(record["id"], []),
            entities,
            expansion,
        )
    fields = record_fields(record)
    raw_record = _raw_for(raw, record["id"])
    if raw_record is None:
        raise SystemExit(f"ERROR the raw export sample lacks record {record['id']!r}. Rerun stage 1.")
    for stmt, producer in pairs:
        try:
            validate_statement(stmt, fields, producer)
        except ValueError as exc:
            violations.append(str(exc))
        try:
            validate_statement(stmt, raw_record, producer)
        except ValueError as exc:
            violations.append(f"Raw export: {exc}")
        if stmt["@id"] in statement_ids:
            violations.append(f"Statement id is not unique: {stmt['@id']!r}")
        # Only what the relation check reads, so the index stays small at S3 scale.
        statement_ids[stmt["@id"]] = {"kp:object": stmt["kp:object"], "kp:predicate": stmt["kp:predicate"]}
        if "kp:run" in stmt and stmt["kp:run"] not in run_ids:
            violations.append(f"Statement names a run without a run node: {stmt['@id']!r} {stmt['kp:run']!r}")
        if stmt["kp:object"] not in entities:
            if stmt["kp:origin"] != "llm-agent":
                violations.append(f"Statement object without entity: {stmt['@id']!r} {stmt['kp:object']!r}")
                continue
            # An LLM place not reconciled yet: a bare label entity without coordinates.
            entities[stmt["kp:object"]] = {
                "@id": stmt["kp:object"],
                "@type": "schema:Place",
                "schema:name": stmt["kp:verbatim"],
                "schema:sameAs": [],
                "kp:humanVerified": False,
            }
        used.add(stmt["kp:object"])
    statements = [stmt for stmt, _ in pairs]
    placed = placed_by(statements, entities)
    placing = next((st for st in statements if st["@id"] == placed), None)
    origin, link = placement(placing, entities.get(placing["kp:object"]) if placing else None)
    node = record_node(record, spans, statements, placed, origin, link, rule_kind(placing, origin))
    node["kp:edmType"] = raw_record.get("edmType")
    node["kp:dcType"] = raw_record.get("dcType", [])
    try:
        validate_record(node)
    except ValueError as exc:
        violations.append(str(exc))
    for key in ("schema:url", "kp:preview", "kp:iiifService", "kp:iiifImageApi", "kp:iiifManifest", "kp:attribution"):
        if node[key] is not None and not isinstance(node[key], str):
            violations.append(f"{key} is neither a string nor null: {node['@id']!r}")
    for span in [node["kp:timeSpan"], *node["kp:timeSpans"]]:
        if span:
            try:
                validate_time_span(span, node["@id"])
                validate_span_original(span, raw_record["dates"], node["@id"], raw_record)
            except ValueError as exc:
                violations.append(str(exc))
    return node


ZOOM_LEVELS = {"country": "country", "region": "region", "settlement": "settlement", "district": "district",
               "street": "street/building/address", "building": "street/building/address",
               "address": "street/building/address"}  # fmt: skip


def _levels(node: dict, places: dict[str, dict]) -> set[str]:
    """Zoom levels a record reaches with coordinates, by its own places or their kp:within chain.

    Only places outside kp:currentPlace count, as for the placement.
    """
    reached, todo, seen = set(), [], set()
    todo = [s["kp:object"] for s in node["kp:statements"] if s["kp:predicate"] != "kp:currentPlace"]
    while todo:
        pid = todo.pop()
        if pid in seen or pid not in places:
            continue
        seen.add(pid)
        place = places[pid]
        if "schema:geo" in place and place.get("kp:granularity") in ZOOM_LEVELS:
            reached.add(ZOOM_LEVELS[place["kp:granularity"]])
        todo.extend(w["@id"] for w in place.get("kp:within", []))
    return reached


class _Summary:
    """The build summary, counted record by record so that stage 7 keeps no list of record nodes.

    `places` maps place ids to entities (all of the run, a superset of the
    graph's places); a record's counts read only its own places and their
    kp:within chain.
    """

    def __init__(self, places: dict[str, dict]) -> None:
        self.places = places
        self.records = 0
        self.providers: dict[str, Counter] = {}
        self.origins, self.statuses, self.predicates = Counter(), Counter(), Counter()

    def add(self, node: dict) -> None:
        places = self.places

        def geo(pid: str) -> bool:
            return "schema:geo" in places.get(pid, {})

        def level(pid: str) -> str | None:
            return places.get(pid, {}).get("kp:granularity")

        self.records += 1
        stats = self.providers.setdefault(node["schema:provider"], Counter())
        stmts = node["kp:statements"]
        located = [s for s in stmts if s["kp:predicate"] != "kp:currentPlace"]
        stats["records"] += 1
        stats["withPlace"] += bool(located)
        stats["withPlaceWithCoordinates"] += any(geo(s["kp:object"]) for s in located)
        stats["withCurrentPlaceOnly"] += bool(stmts) and not located
        stats["withTimeSpan"] += bool(node["kp:timeSpan"])
        stats["withDepictedTimeSpanOnly"] += node.get("kp:dateGap") == "depicted-only"
        if node.get("kp:dateGap"):
            stats[f"dateGap:{node['kp:dateGap']}"] += 1
        for origin in {s["kp:origin"] for s in located if geo(s["kp:object"])}:
            stats[f"withCoordinatesBy:{origin}"] += 1
        placing = next((s for s in stmts if s["@id"] == node["kp:placedBy"]), None)
        if placing:
            stats["placed"] += 1
            stats[f"placedBy:{placing['kp:origin']}"] += 1
            stats[f"placementOrigin:{node['kp:placementOrigin']}"] += 1
            if node.get("kp:placementRuleKind"):
                stats[f"placementRuleKind:{node['kp:placementRuleKind']}"] += 1
            slug = node["schema:provider"].removeprefix("kp:collection/")
            if slug in SPATIAL_PRINTER_MIXED and placing["kp:sourceField"] == "spatial":
                stats["placedByPrinterLikePlace"] += placing["kp:verbatim"] not in node["schema:name"]
        for reached in _levels(node, places):
            stats[f"reachesLevel:{reached}"] += 1
        countries = [s for s in located if level(s["kp:object"]) == "country" and geo(s["kp:object"])]
        if countries and any(level(s["kp:object"]) != "country" for s in located):
            stats["countryNotPlacing"] += 1
        stats["previewShown"] += bool(node.get("kp:preview"))
        for stmt in stmts:
            self.origins[stmt["kp:origin"]] += 1
            self.statuses[stmt["kp:status"]] += 1
            self.predicates[stmt["kp:predicate"]] += 1

    def result(self, sample: str, places: list[dict], relation_report: dict) -> dict:
        total = Counter()
        for stats in self.providers.values():
            total.update(stats)
        return {
            "sample": sample,
            "records": self.records,
            "totals": dict(sorted(total.items())),
            "statementsByOrigin": dict(self.origins.most_common()),
            "statementsByStatus": dict(self.statuses.most_common()),
            "statementsByPredicate": dict(self.predicates.most_common()),
            "places": len(places),
            "placesWithCoordinates": sum(1 for p in places if "schema:geo" in p),
            "placesWithWithin": sum(1 for p in places if p.get("kp:within")),
            "placesByGranularity": dict(Counter(p.get("kp:granularity") or "none" for p in places).most_common()),
            "relations": relation_report,
            "byProvider": {slug: dict(sorted(stats.items())) for slug, stats in sorted(self.providers.items())},
            "attribution": (
                "Data: Kulturpool (kulturpool.at) and the holding institutions named in each record; metadata CC0. "
                "Authority data: GND via lobid.org, GeoNames (CC BY 4.0), Wikidata (CC0)."
            ),
        }


def _summary(sample: str, nodes: list[dict], places: list[dict], relation_report: dict) -> dict:
    """The summary of a list of nodes (tests and small graphs); the build counts with _Summary as it streams."""
    summary = _Summary({p["@id"]: p for p in places})
    for node in nodes:
        summary.add(node)
    return summary.result(sample, places, relation_report)


def build_fixture(sample: str = "S0", size: int = 50, path: Path = FIXTURE) -> dict:
    """Pick about `size` built records deterministically and write the fixture.

    Records are sorted by inventory number; a first pass takes each record that
    adds a place not yet covered, preferring ones that reference a place
    without coordinates until three such records are in; a second pass fills up
    in identifier order. Then the referenced places, collections and runs
    follow, in the line order record, place, collection, run.
    """
    graph = GRAPH_OUT / sample
    records = [n for f in sorted(graph.glob("records-*.jsonld")) for n in read_jsonl(f)]
    others = list(read_jsonl(graph / "entities.jsonld"))
    runs = list(read_jsonl(graph / "runs.jsonld"))
    by_id = {n["@id"]: n for n in others}
    identifier = {r["id"]: r["identifier"] or "" for r in read_jsonl(sample_out(sample) / "records.jsonl")}
    records.sort(key=lambda n: identifier.get(n["schema:identifier"], ""))

    def objects(node: dict) -> set[str]:
        return {s["kp:object"] for s in node["kp:statements"]}

    def without_geo(node: dict) -> bool:
        return any("schema:geo" not in by_id[o] for o in objects(node))

    chosen, covered, chosen_ids = [], set(), set()
    for node in records:
        if sum(1 for c in chosen if without_geo(c)) >= 3:
            break
        if without_geo(node) and objects(node) - covered:
            chosen.append(node)
            chosen_ids.add(node["@id"])
            covered |= objects(node)
    for node in records:
        if len(chosen) >= size:
            break
        if node["@id"] not in chosen_ids and objects(node) - covered:
            chosen.append(node)
            chosen_ids.add(node["@id"])
            covered |= objects(node)
    for node in records:
        if len(chosen) >= size:
            break
        if node["@id"] not in chosen_ids:
            chosen.append(node)
            chosen_ids.add(node["@id"])
    chosen.sort(key=lambda n: identifier.get(n["schema:identifier"], ""))
    wanted = covered | {o for c in chosen for o in objects(c)}
    todo = sorted(wanted)
    while todo:  # the kp:within ancestors, so every link of the fixture resolves in it
        for within in by_id[todo.pop()].get("kp:within", []):
            if within["@id"] not in wanted:
                wanted.add(within["@id"])
                todo.append(within["@id"])
    places = [by_id[o] for o in sorted(wanted)]
    collections = sorted({c["schema:provider"] for c in chosen})
    write_jsonl(path, [*chosen, *places, *(by_id[c] for c in collections), *runs])
    return {
        "records": len(chosen),
        "places": len(places),
        "placesWithCoordinates": sum(1 for p in places if "schema:geo" in p),
        "recordsWithPlaceWithoutCoordinates": sum(1 for c in chosen if without_geo(c)),
        "path": display_path(path),
    }
