"""Build the JSON-LD graph of a source in the shape of knowledge/data-model.md.

Input: canonical records, the resolution map and the entities of reconcile,
and, when present, the verified proposals of a live extract run. Output:
- `data/spacetime/graph/<source>.jsonl`: record nodes, then the place
  entities they reference, then the collection nodes, then run nodes;
- `data/spacetime/summary-<source>.json`: counts for the report.

Institution places become statements with predicate `kp:place` (role
unassigned, because the record does not say which role the place plays).
Records without any place stay in the graph with an empty statement list;
the institution's seat is never used as a fallback place (knowledge/plan.md).
Every statement passes `validate_statement` and every place `validate_place`,
or the build stops with the list of violations.

Two additions beyond the contract, both pending data-model proposals:
`kp:retrieved` on each record, because the project rules require every record
to keep its retrieval date and the contract has no field for it; and
collection nodes `kp:collection/<slug>` (`schema:Collection`, `schema:name`),
which the contract names ("collections follow the same pattern") without a
shape, so the holding institution is named wherever a record is shown.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from pipeline._common import OUT, REPO, read_jsonl, slugify, write_json, write_jsonl
from pipeline.extract import ROLE_PREDICATE
from pipeline.reconcile import mention_key
from schema.producers import initial_status, origin_of, validate_place, validate_statement

FIXTURE = REPO / "tests" / "fixtures" / "pipeline" / "graph-sample.jsonl"
# Map extent of the cube (Central Europe / Europe); places outside are flagged, not dropped.
EXTENT = {"lat": (34.0, 72.0), "lon": (-25.0, 45.0)}


def record_fields(record: dict) -> dict:
    return {
        "spatial": record["spatial"],
        "subject": record["subject"],
        "title": record["title"],
        "description": record["description"],
    }


def _statements(record: dict, resolution: dict, proposals: list[dict]) -> list[tuple[dict, str]]:
    """(statement, producer) pairs; the producer stays out of the output."""
    pairs, seen = [], set()
    uuid = record["id"]
    for mention in record["placeMentions"]:
        resolved = resolution.get(mention_key(mention))
        if not resolved or not resolved["isPlace"]:
            continue
        producer = mention["producer"]
        dedup = (resolved["placeId"], mention["sourceField"], mention["label"])
        if dedup in seen:
            continue
        seen.add(dedup)
        stmt = {
            "@id": f"kp:stmt/{uuid}/{len(pairs) + 1}",
            "kp:predicate": "kp:place",
            "kp:object": resolved["placeId"],
            "kp:origin": origin_of(producer),
            "kp:status": initial_status(producer),
            "kp:sourceField": mention["sourceField"],
            "kp:verbatim": mention["label"],
            "kp:humanVerified": False,
        }
        pairs.append((stmt, producer))
    for proposal in proposals:
        stmt = {
            "@id": f"kp:stmt/{uuid}/{len(pairs) + 1}",
            "kp:predicate": ROLE_PREDICATE[proposal["role"]],
            "kp:object": f"kp:place/label-{slugify(proposal['verbatim'])}",
            "kp:origin": origin_of("llm:dhinfra"),
            "kp:status": initial_status("llm:dhinfra"),
            "kp:sourceField": proposal["sourceField"],
            "kp:verbatim": proposal["verbatim"],
            "kp:span": proposal["span"],
            "kp:run": proposal["run"],
            "kp:humanVerified": False,
        }
        pairs.append((stmt, "llm:dhinfra"))
    return pairs


def record_node(record: dict, statements: list[dict]) -> dict:
    return {
        "@id": f"kp:record/{record['id']}",
        "@type": "schema:CreativeWork",
        "schema:identifier": record["id"],
        "schema:name": " / ".join(record["title"]) or record["identifier"] or record["id"],
        "schema:provider": f"kp:collection/{record['providerSlug']}",
        "schema:url": record["url"],
        "kp:preview": record["preview"],
        "kp:objectRights": record["objectRights"],
        "kp:contentHash": record["contentHash"],
        "kp:retrieved": record["retrieved"],
        "kp:timeSpan": record["timeSpan"],
        "kp:statements": statements,
    }


def _in_extent(geo: dict) -> bool:
    lat, lon = geo["schema:latitude"], geo["schema:longitude"]
    return EXTENT["lat"][0] <= lat <= EXTENT["lat"][1] and EXTENT["lon"][0] <= lon <= EXTENT["lon"][1]


def _load(source: str) -> tuple[list[dict], dict, dict[str, dict], list[dict], list[dict]]:
    resolution_path = OUT / f"resolution-{source}.json"
    if not resolution_path.exists():
        raise SystemExit(f"FEHLER {resolution_path} missing; run --stage reconcile first.")
    records = list(read_jsonl(OUT / "records" / f"{source}.jsonl"))
    resolution = json.loads(resolution_path.read_text(encoding="utf-8"))
    entities = {e["@id"]: e for e in read_jsonl(OUT / f"entities-{source}.jsonl")}
    extract_path = OUT / "extract" / f"{source}.jsonl"
    proposals = list(read_jsonl(extract_path)) if extract_path.exists() else []
    runs_path = OUT / "extract" / f"runs-{source}.jsonl"
    runs = list(read_jsonl(runs_path)) if runs_path.exists() and proposals else []
    return records, resolution, entities, proposals, runs


def build(source: str) -> dict:
    records, resolution, entities, proposals, runs = _load(source)
    by_record: dict[str, list[dict]] = {}
    for proposal in proposals:
        by_record.setdefault(proposal["recordId"], []).append(proposal)

    run_ids = {run["@id"] for run in runs}
    nodes, violations, used = [], [], set()
    origins, statuses = Counter(), Counter()
    collections: dict[str, str] = {}
    for record in records:
        pairs = _statements(record, resolution, by_record.get(record["id"], []))
        for stmt, producer in pairs:
            try:
                validate_statement(stmt, record_fields(record), producer)
            except ValueError as exc:
                violations.append(str(exc))
            if "kp:run" in stmt and stmt["kp:run"] not in run_ids:
                violations.append(f"Statement names a run without a run node: {stmt['@id']!r} {stmt['kp:run']!r}")
            used.add(stmt["kp:object"])
            origins[stmt["kp:origin"]] += 1
            statuses[stmt["kp:status"]] += 1
            if stmt["kp:object"] not in entities:
                # An LLM place not reconciled yet: a bare label entity without coordinates.
                entities[stmt["kp:object"]] = {
                    "@id": stmt["kp:object"],
                    "@type": "schema:Place",
                    "schema:name": stmt["kp:verbatim"],
                    "schema:sameAs": [],
                    "kp:humanVerified": False,
                }
        collections[record["providerSlug"]] = record["provider"]
        nodes.append(record_node(record, [stmt for stmt, _ in pairs]))

    places = [entities[pid] for pid in sorted(used)]
    for place in places:
        try:
            validate_place(place)
        except ValueError as exc:
            violations.append(str(exc))
    if violations:
        raise SystemExit("FEHLER contract violations:\n" + "\n".join(violations[:50]))

    collection_nodes = [
        {"@id": f"kp:collection/{slug}", "@type": "schema:Collection", "schema:name": name}
        for slug, name in sorted(collections.items())
    ]
    write_jsonl(OUT / "graph" / f"{source}.jsonl", [*nodes, *places, *collection_nodes, *runs])
    summary = _summary(source, nodes, places, origins, statuses)
    write_json(OUT / f"summary-{source}.json", summary)
    return summary


def _summary(source: str, nodes: list[dict], places: list[dict], origins: Counter, statuses: Counter) -> dict:
    geo_ids = {p["@id"] for p in places if "schema:geo" in p}
    unresolved_path = OUT / f"unresolved-{source}.jsonl"
    unresolved = list(read_jsonl(unresolved_path)) if unresolved_path.exists() else []
    records = list(read_jsonl(OUT / "records" / f"{source}.jsonl"))
    return {
        "source": source,
        "records": len(nodes),
        "withTimeSpan": sum(1 for n in nodes if n["kp:timeSpan"]),
        "timeSpanBySourceField": dict(Counter(n["kp:timeSpan"]["kp:sourceField"] for n in nodes if n["kp:timeSpan"])),
        "timeSpanRejections": dict(Counter(r["timeSpanReason"] for r in records if r.get("timeSpanReason"))),
        "withPlaceStatement": sum(1 for n in nodes if n["kp:statements"]),
        "withoutPlace": sum(1 for n in nodes if not n["kp:statements"]),
        "withPlaceWithCoordinates": sum(1 for n in nodes if any(s["kp:object"] in geo_ids for s in n["kp:statements"])),
        "withSpecificPlaceWithCoordinates": sum(
            1
            for n in nodes
            if any(s["kp:object"] in geo_ids and s["kp:sourceField"] != "spatial" for s in n["kp:statements"])
        ),
        "statementsByOrigin": dict(origins),
        "statementsByStatus": dict(statuses),
        "places": len(places),
        "placesWithCoordinates": len(geo_ids),
        "placesByGranularity": dict(Counter(p.get("kp:granularity") or "none" for p in places)),
        "placesOutsideMapExtent": sorted(
            p["@id"] for p in places if "schema:geo" in p and not _in_extent(p["schema:geo"])
        ),
        "mapExtent": EXTENT,
        "unresolved": unresolved,
    }


def build_fixture(source: str = "graz-museum", size: int = 50, path: Path = FIXTURE) -> dict:
    """Pick about `size` built records deterministically and write the fixture.

    Records are sorted by identifier; a first pass takes each record that adds
    a place not yet covered, preferring ones that reference a place without
    coordinates until three such records are in; a second pass fills up in
    identifier order. Then the referenced places and collections follow.
    """
    graph = list(read_jsonl(OUT / "graph" / f"{source}.jsonl"))
    records = [n for n in graph if n["@type"] == "schema:CreativeWork"]
    by_id = {n["@id"]: n for n in graph}
    identifier = {r["id"]: r["identifier"] or "" for r in read_jsonl(OUT / "records" / f"{source}.jsonl")}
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
    places = [by_id[o] for o in sorted(covered | {o for c in chosen for o in objects(c)})]
    collections = sorted({c["schema:provider"] for c in chosen})
    runs = [n for n in graph if n["@type"] == "prov:Activity"]
    write_jsonl(path, [*chosen, *places, *(by_id[c] for c in collections), *runs])
    return {
        "records": len(chosen),
        "places": len(places),
        "placesWithCoordinates": sum(1 for p in places if "schema:geo" in p),
        "recordsWithPlaceWithoutCoordinates": sum(1 for c in chosen if without_geo(c)),
        "path": path.as_posix(),
    }
