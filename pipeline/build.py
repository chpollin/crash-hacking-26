"""Stage 7: merge and validate the JSON-LD graph of a sample in the shape of knowledge/data-model.md.

Input: the outputs of stages 1 to 5 in `data/spacetime/<sample>/` (records,
mentions, time spans, resolution, entities, gazetteer proposals and, after a
live run, LLM proposals with their run node) and the relations of stage 6 in
`data/network/<sample>/relations.jsonl` with their group nodes
(`groups.jsonl`), when that directory exists.

Output, one JSON-LD node per line, under `data/graph/<sample>/`:
- `records-NNNN.jsonld`: record nodes, SHARD_SIZE per shard;
- `entities.jsonld`: the place entities the statements reference, then the
  collection nodes;
- `runs.jsonld`: run nodes of LLM runs (empty while extract runs dry);
- `relations.jsonld`: relation nodes, then the group nodes they point to;
- `summary.json`: counts per provider and by origin.

Statements: every non-placeholder place value of the institution becomes a
statement with the predicate and rule its role gives (`pipeline/roles.py`),
origin `institution`, status `stated-by-source`; a subject concept only if
stage 4 found it to be a place. Gazetteer matches become proposals with
origin `rule` (the rule claims the place, the authority gives only its
coordinates) and `kp:span`; LLM values proposals with origin
`llm-agent`, `kp:span` and `kp:run`. Records without any place stay in the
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
coordinate, and `kp:placementLink`, the sameAs link that supplies the
coordinate (`placement`).
`kp:timeSpan` is the primary span (creation, publication or collecting, never
depicted) and `kp:timeSpans` lists every span with its role. Places enter the
graph with their kp:within ancestors; stage 7 also fails on a kp:within link
outside the graph or a cycle, on a verbatim that is not in the raw export line
(`raw_fields`), and on a relation whose evidence or basis does not resolve.

Additions beyond the contract, all pending data-model proposals:
`kp:iiifService` and `kp:iiifManifest` on records; `@type: kp:Statement` on
statements; `kp:edtf`, `kp:original`, `kp:producer`, `kp:qualifiers` on time
spans; `kp:producer` on sameAs entries; `kp:sourceField` values
`currentLocation` and `coverage`; `kp:institutionGeo` on places; run nodes for
the deterministic gazetteer, reconcile and dry LLM runs with
`prov:startedAtTime` null (their identity is the hash of their inputs, so
reruns stay identical); collection nodes `kp:collection/<slug>`.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from pipeline._common import (
    GRAPH_OUT,
    REPO,
    display_path,
    read_jsonl,
    sample_out,
    slugify,
    write_json,
    write_jsonl,
)
from pipeline.extract import ROLE_PREDICATE
from pipeline.normalise import SAMPLES_DIR, raw_fields, read_sample
from pipeline.roles import SPATIAL_PRINTER_MIXED
from schema.producers import (
    initial_status,
    origin_of,
    validate_place,
    validate_relation,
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
LLM_PRODUCER = "llm:dhinfra"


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


def _statements(
    record: dict,
    mentions: list[dict],
    resolution: dict,
    gazetteer: list[dict],
    proposals: list[dict],
) -> list[tuple[dict, str]]:
    """(statement, producer) pairs; the producer is also written to kp:producer."""
    pairs, seen = [], set()
    uuid = record["id"]

    def add(stmt: dict, producer: str) -> None:
        # Stable id: statements are made in mention order, then gazetteer, then LLM order.
        pairs.append(
            (
                {
                    "@id": f"kp:stmt/{uuid}/{len(pairs) + 1}",
                    "@type": "kp:Statement",
                    **stmt,
                },
                producer,
            )
        )

    for mention in mentions:
        if not mention["placeKey"]:
            continue
        resolved = resolution.get(mention["placeKey"]) or {}
        if not resolved.get("isPlace"):
            continue
        verbatim = mention["verbatim"].strip()
        dedup = (resolved["placeId"], mention["predicate"], mention["field"], verbatim)
        if dedup in seen:
            continue
        seen.add(dedup)
        producer = mention["roleRule"]
        add(
            {
                "kp:predicate": mention["predicate"],
                "kp:object": resolved["placeId"],
                "kp:origin": origin_of(producer),
                "kp:status": initial_status(producer),
                "kp:sourceField": mention["field"],
                "kp:verbatim": verbatim,
                "kp:producer": producer,
                "kp:humanVerified": False,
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
                "kp:humanVerified": False,
            },
            GAZETTEER_RULE,
        )
    for proposal in proposals:
        add(
            {
                "kp:predicate": ROLE_PREDICATE[proposal["role"]],
                "kp:object": f"kp:place/label-{slugify(proposal['verbatim'])}",
                "kp:origin": origin_of(LLM_PRODUCER),
                "kp:status": initial_status(LLM_PRODUCER),
                "kp:sourceField": proposal["sourceField"],
                "kp:verbatim": proposal["verbatim"],
                "kp:span": proposal["span"],
                "kp:run": proposal["run"],
                "kp:producer": LLM_PRODUCER,
                "kp:humanVerified": False,
            },
            LLM_PRODUCER,
        )
    return pairs


def placed_by(statements: list[dict], entities: dict[str, dict]) -> str | None:
    """Id of the statement that positions the record (`kp:placedBy`, contract proposal), or None.

    A country never positions a record that has any other place statement: a
    country heading ("Österreich" as GND subject in the Wienbibliothek spatial)
    would otherwise stand for a finer place that only lacks coordinates.
    """
    located = [s for s in statements if s["kp:predicate"] != "kp:currentPlace"]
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


# Pending decision of the human operator: whether the coordinate itself (always
# from an authority) counts in the weakest-origin chain. True makes a placement
# by an institution URI count as authority; provisional.
COORDINATE_IN_CHAIN = True
# Origins from strongest to weakest; a placement is as weak as its weakest step.
ORIGIN_STRENGTH = ("institution", "authority", "rule", "llm-agent")
# sameAs entries derived from another link of the same entity (not its identity).
DERIVED_LINK_RULES = frozenset({"rule:gnd-sameas-wikidata", "rule:geonames-wikidata-p1566", "rule:authority-within"})
AUTHORITY_PREFIXES = ("https://d-nb.info/gnd/", "https://sws.geonames.org/", "http://www.wikidata.org/entity/")


def _norm(uri: str) -> str:
    return uri.rstrip("/") if uri.startswith(AUTHORITY_PREFIXES[1]) else uri


def placement(statement: dict | None, entity: dict | None) -> tuple[str | None, str | None]:
    """(kp:placementOrigin, kp:placementLink) of the statement that positions a record.

    The origin is the weakest along statement -> place link -> coordinate
    (knowledge/data-model.md, Statement). `kp:placementLink` is the sameAs
    link that supplies the coordinate (the entry whose URI the coordinates
    were derived from), or that URI itself when the entity is the authority
    record. When that link was derived from another link of the entity
    (`rule:gnd-sameas-wikidata`, `rule:geonames-wikidata-p1566`), the
    entity's identity link (its strongest underived authority sameAs entry)
    also enters the chain, since the label reached the coordinate through it.
    Whether the coordinate's own authority origin counts in the chain is a
    pending decision of the human operator (COORDINATE_IN_CHAIN).
    """
    if statement is None or entity is None:
        return None, None
    links = [s for s in entity.get("schema:sameAs", []) if s["@id"].startswith(AUTHORITY_PREFIXES)]
    own = [s for s in links if s.get("kp:producer") not in DERIVED_LINK_RULES]
    identity = min(own or links, key=lambda s: (ORIGIN_STRENGTH.index(s["kp:origin"]), s["@id"]), default=None)
    source = _norm(entity.get("schema:geo", {}).get("prov:wasDerivedFrom", ""))
    coordinate = next((s for s in links if _norm(s["@id"]) == source), None)
    origins = [statement["kp:origin"], *(["authority"] if COORDINATE_IN_CHAIN else [])]
    if coordinate:
        origins.append(coordinate["kp:origin"])
    if identity and (coordinate is None or coordinate.get("kp:producer") in DERIVED_LINK_RULES):
        origins.append(identity["kp:origin"])
    link = coordinate["@id"] if coordinate else entity.get("schema:geo", {}).get("prov:wasDerivedFrom")
    return max(origins, key=ORIGIN_STRENGTH.index), link


def time_spans(spans: dict) -> list[dict]:
    """Every span of a record with its role (`kp:timeSpans`); the primary one comes first."""
    return spans.get("spans") or [span for span in (spans.get("creation"), spans.get("subject")) if span]


def record_node(record: dict, spans: dict, statements: list[dict], placed: str | None = None,
                origin: str | None = None, link: str | None = None) -> dict:  # fmt: skip
    return {
        "@id": f"kp:record/{record['id']}",
        "@type": "schema:CreativeWork",
        "schema:identifier": record["id"],
        "schema:name": " / ".join(record["title"]) or record["identifier"] or record["id"],
        "schema:provider": f"kp:collection/{record['providerSlug']}",
        "schema:url": record["url"],
        "kp:preview": record["preview"],
        "kp:iiifService": record["iiifService"],
        "kp:iiifManifest": record["iiifManifest"],
        "kp:objectRights": record["objectRights"],
        "kp:contentHash": record["contentHash"],
        "kp:retrieved": record["retrieved"],
        "kp:attribution": record["attribution"],
        "kp:timeSpan": spans.get("creation"),
        "kp:timeSpans": time_spans(spans),
        "kp:placedBy": placed,
        "kp:placementOrigin": origin,
        "kp:placementLink": link,
        "kp:statements": statements,
    }


def _by_record(path: Path) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    if path.exists():
        for row in read_jsonl(path):
            out.setdefault(row["recordId"], []).append(row)
    return out


def _relations(
    sample: str,
    node_ids: set[str],
    statement_ids: set[str] = frozenset(),
    entity_ids: set[str] = frozenset(),
    merge: bool = True,
) -> tuple[list[dict], list[dict], dict]:
    """Relations and group nodes of stage 6 for this sample, validated against the graph.

    Every `kp:evidence` statement id and every `kp:basis` that names a graph
    entity (kp:place/, kp:collection/) must resolve in this graph, or the
    build fails: a relation built on an earlier graph is stale and stage 6
    must run again (knowledge/pipeline.md, Running). Without a relations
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
    relations = list(read_jsonl(path))
    stale = []
    for relation in relations:
        validate_relation(relation, ids)
        missing = [e for e in relation.get("kp:evidence", []) if e not in statement_ids]
        basis = relation.get("kp:basis")
        if isinstance(basis, str) and basis.startswith(("kp:place/", "kp:collection/")) and basis not in entity_ids:
            missing.append(basis)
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
            # Evidence ids are the network's own; they match this graph only once
            # stage 6 is rebuilt from it (network/build.py --graph), so they are counted, not enforced.
            "evidenceIds": sum(len(r.get("kp:evidence", [])) for r in relations),
            "evidenceIdsInGraph": sum(e in statement_ids for r in relations for e in r.get("kp:evidence", [])),
        },
    )


def run(sample: str, with_relations: bool = True) -> dict:
    """Merge the stage outputs of a sample into graph shards and return the summary.

    `with_relations` False builds the first merge of the run order, before the
    network step has built relations on this graph.
    """
    out = sample_out(sample)
    resolution_path = out / "resolution.json"
    if not resolution_path.exists():
        raise SystemExit(f"FEHLER {resolution_path} missing; run --stage reconcile first.")
    resolution = json.loads(resolution_path.read_text(encoding="utf-8"))
    entities = {e["@id"]: e for e in read_jsonl(out / "entities.jsonl")}
    mentions = {row["id"]: row["mentions"] for row in read_jsonl(out / "mentions.jsonl")}
    spans = {row["id"]: row for row in read_jsonl(out / "timespans.jsonl")}
    gazetteer = _by_record(out / "gazetteer.jsonl")
    proposals = _by_record(out / "extract" / "llm.jsonl")
    runs = []
    for path in (out / "runs.jsonl", out / "extract" / "runs.jsonl"):
        if path.exists() and (path.parent == out or proposals):
            runs.extend(read_jsonl(path))
    run_ids = {r["@id"] for r in runs}
    statement_ids: set[str] = set()

    nodes, violations, used = [], [], set()
    raw = _raw_by_record(sample)
    collections: dict[str, str] = {}
    for record in read_jsonl(out / "records.jsonl"):
        pairs = _statements(
            record, mentions.get(record["id"], []), resolution, gazetteer.get(record["id"], []),
            proposals.get(record["id"], []),
        )  # fmt: skip
        fields = record_fields(record)
        raw_record = _raw_for(raw, record["id"])
        if raw_record is None:
            violations.append(f"Record not in the raw export sample: {record['id']!r}")
            raw = _raw_by_record(sample)
        for stmt, producer in pairs:
            try:
                validate_statement(stmt, fields, producer)
            except ValueError as exc:
                violations.append(str(exc))
            try:
                if raw_record is not None:
                    validate_statement(stmt, raw_record, producer)
            except ValueError as exc:
                violations.append(f"Raw export: {exc}")
            if stmt["@id"] in statement_ids:
                violations.append(f"Statement id is not unique: {stmt['@id']!r}")
            statement_ids.add(stmt["@id"])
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
        node = record_node(record, spans.get(record["id"], {}), statements, placed, origin, link)
        for key in (
            "schema:url",
            "kp:preview",
            "kp:iiifService",
            "kp:iiifManifest",
            "kp:attribution",
        ):
            if node[key] is not None and not isinstance(node[key], str):
                violations.append(f"{key} is neither a string nor null: {node['@id']!r}")
        for span in [node["kp:timeSpan"], *node["kp:timeSpans"]]:
            if span:
                try:
                    validate_time_span(span, node["@id"])
                except ValueError as exc:
                    violations.append(str(exc))
        collections[record["providerSlug"]] = record["provider"]
        nodes.append(node)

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
            sample, {n["@id"] for n in nodes}, statement_ids, entity_ids, merge=with_relations
        )
    except ValueError as exc:
        violations.append(str(exc))
        relations, groups, relation_report = [], [], {}
    if violations:
        raise SystemExit(f"FEHLER {len(violations)} contract violations:\n" + "\n".join(violations[:50]))

    graph = GRAPH_OUT / sample
    for old in graph.glob("records-*.jsonld"):
        old.unlink()  # stale shards of an earlier, larger build
    for n, start in enumerate(range(0, max(len(nodes), 1), SHARD_SIZE)):
        write_jsonl(graph / f"records-{n:04d}.jsonld", nodes[start : start + SHARD_SIZE])
    collection_nodes = [
        {
            "@id": f"kp:collection/{slug}",
            "@type": "schema:Collection",
            "schema:name": name,
        }
        for slug, name in sorted(collections.items())
    ]
    write_jsonl(graph / "entities.jsonld", [*places, *collection_nodes])
    write_jsonl(graph / "runs.jsonld", runs)
    write_jsonl(graph / "relations.jsonld", [*relations, *groups])
    summary = _summary(sample, nodes, places, relation_report)
    write_json(graph / "summary.json", summary)
    return summary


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


def _summary(sample: str, nodes: list[dict], places: list[dict], relation_report: dict) -> dict:
    geo_ids = {p["@id"] for p in places if "schema:geo" in p}
    granularity = {p["@id"]: p.get("kp:granularity") for p in places}
    by_id = {p["@id"]: p for p in places}
    providers: dict[str, Counter] = {}
    origins, statuses, predicates = Counter(), Counter(), Counter()
    for node in nodes:
        stats = providers.setdefault(node["schema:provider"], Counter())
        stmts = node["kp:statements"]
        located = [s for s in stmts if s["kp:predicate"] != "kp:currentPlace"]
        stats["records"] += 1
        stats["withPlace"] += bool(located)
        stats["withPlaceWithCoordinates"] += any(s["kp:object"] in geo_ids for s in located)
        stats["withCurrentPlaceOnly"] += bool(stmts) and not located
        stats["withTimeSpan"] += bool(node["kp:timeSpan"])
        stats["withDepictedTimeSpanOnly"] += bool(node["kp:timeSpans"]) and not node["kp:timeSpan"]
        for origin in {s["kp:origin"] for s in located if s["kp:object"] in geo_ids}:
            stats[f"withCoordinatesBy:{origin}"] += 1
        placing = next((s for s in stmts if s["@id"] == node["kp:placedBy"]), None)
        if placing:
            stats["placed"] += 1
            stats[f"placedBy:{placing['kp:origin']}"] += 1
            stats[f"placementOrigin:{node['kp:placementOrigin']}"] += 1
            slug = node["schema:provider"].removeprefix("kp:collection/")
            if slug in SPATIAL_PRINTER_MIXED and placing["kp:sourceField"] == "spatial":
                stats["placedByPrinterLikePlace"] += placing["kp:verbatim"] not in node["schema:name"]
        for level in _levels(node, by_id):
            stats[f"reachesLevel:{level}"] += 1
        countries = [s for s in located if granularity.get(s["kp:object"]) == "country" and s["kp:object"] in geo_ids]
        if countries and any(granularity.get(s["kp:object"]) != "country" for s in located):
            stats["countryNotPlacing"] += 1
        for stmt in stmts:
            origins[stmt["kp:origin"]] += 1
            statuses[stmt["kp:status"]] += 1
            predicates[stmt["kp:predicate"]] += 1
    total = Counter()
    for stats in providers.values():
        total.update(stats)
    return {
        "sample": sample,
        "records": len(nodes),
        "totals": dict(sorted(total.items())),
        "statementsByOrigin": dict(origins.most_common()),
        "statementsByStatus": dict(statuses.most_common()),
        "statementsByPredicate": dict(predicates.most_common()),
        "places": len(places),
        "placesWithCoordinates": len(geo_ids),
        "placesByGranularity": dict(Counter(p.get("kp:granularity") or "none" for p in places).most_common()),
        "relations": relation_report,
        "byProvider": {slug: dict(sorted(stats.items())) for slug, stats in sorted(providers.items())},
        "attribution": (
            "Data: Kulturpool (kulturpool.at) and the holding institutions named in each record; metadata CC0. "
            "Authority data: GND via lobid.org, GeoNames (CC BY 4.0), Wikidata (CC0)."
        ),
    }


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
