"""Check that the relations of a merged build resolve in the stage-7 graph, at any sample size including S3.

The same conditions as tests/network/test_build.py::test_merged_relations_resolve_in_the_graph, streamed over the
full output: every kp:evidence id is a place statement of the graph on the relation's own records, every place basis
is a graph entity, every kp:sourceValues entry names one of the relation's records, every record a relation joins
carries its evidence, and records.jsonl contains each graph record exactly once with the same statement ids.

Usage: python network/check_relations.py --graph data/graph/S3 --network data/network/S3
Exit status 1 when any check fails; the counts go to stdout as JSON.
"""

import argparse
import collections
import json
import sys
from collections.abc import Iterator
from pathlib import Path

PLACE_PREDICATES = {
    "kp:place",
    "kp:depictedPlace",
    "kp:creationPlace",
    "kp:currentPlace",
    "kp:publicationPlace",
}


def _jsonl(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield json.loads(line)


def check(graph: Path, network: Path) -> dict:
    fails: collections.Counter[str] = collections.Counter()
    statements: dict[str, tuple[str, str]] = {}
    graph_ids: dict[str, list[str]] = {}
    for f in sorted(graph.glob("records-*.jsonld")):
        for rec in _jsonl(f):
            record_id = rec["@id"]
            if record_id in graph_ids:
                fails["graph duplicate record"] += 1
            ids = [s["@id"] for s in rec.get("kp:statements", [])]
            graph_ids[record_id] = ids
            for s in rec.get("kp:statements", []):
                statements[s["@id"]] = (record_id, s["kp:predicate"])
    entities = {e["@id"] for e in _jsonl(graph / "entities.jsonld")}
    counts: collections.Counter[str] = collections.Counter()
    for rel in _jsonl(network / "relations.jsonl"):
        rtype = rel["kp:relationType"]
        counts[rtype] += 1
        to_group = rel["kp:target"].startswith("kp:group/")
        ends = {rel["kp:source"]} if to_group else {rel["kp:source"], rel["kp:target"]}
        if rtype == "kp:references":
            continue
        cited = set()
        for e in rel["kp:evidence"]:
            if e not in statements:
                fails[f"{rtype}: evidence missing in graph"] += 1
                continue
            record, predicate = statements[e]
            cited.add(record)
            if record not in ends:
                fails[f"{rtype}: evidence on another record"] += 1
            if predicate not in PLACE_PREDICATES or rtype != "kp:samePlace":
                fails[f"{rtype}: evidence predicate {predicate}"] += 1
            elif rel.get("kp:placeRole") != predicate:
                fails[f"{rtype}: placeRole differs from evidence"] += 1
        for sv in rel.get("kp:sourceValues", []):
            cited.add(sv["kp:record"])
            if sv["kp:record"] not in ends:
                fails[f"{rtype}: source value on another record"] += 1
        if cited != ends:
            fails[f"{rtype}: a joined record carries no evidence"] += 1
        if rtype == "kp:samePlace" and rel["kp:basis"] not in entities:
            fails[f"{rtype}: basis missing in graph entities"] += 1
    seen: set[str] = set()
    for rec in _jsonl(network / "records.jsonl"):
        record_id = rec["@id"]
        if record_id in seen:
            fails["records.jsonl duplicate record"] += 1
        seen.add(record_id)
        ids = [s.get("@id") for s in rec.get("kp:statements", [])]
        if ids != graph_ids.get(record_id):
            fails["records.jsonl differs from the graph"] += 1
    missing = sum(record_id not in seen for record_id in graph_ids)
    if missing:
        fails["records.jsonl missing graph record"] = missing
    return {
        "relations": dict(sorted(counts.items())),
        "failures": dict(sorted(fails.items())),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--graph", type=Path, required=True)
    ap.add_argument("--network", type=Path, required=True)
    args = ap.parse_args()
    result = check(args.graph, args.network)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 1 if result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
