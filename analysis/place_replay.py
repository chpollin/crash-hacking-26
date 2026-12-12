"""Replay S3 place identity selection and perturb only the order of graph candidates."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from analysis.eda import uris_in
from analysis.place_links import canonical
from analysis.place_roles import records
from pipeline.values import canonical_authority

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "site"))
from workspace_evidence import _authority_uri, _identity

BUILD = "ced31085697fc0346ea94570"


def replay(statement, entity, identity):
    link, status = _identity(statement, entity)
    uri = link.get("@id")
    if (uri, status) != (identity["uri"], identity["status"]):
        raise ValueError(statement["@id"])
    if not uri:
        return None
    reverse = dict(entity)
    reverse["schema:sameAs"] = entity["schema:sameAs"][::-1]
    other, _ = _identity(statement, reverse)
    route = "local" if statement.get("kp:reconciliationLink") else "node"
    return route, canonical(uri), canonical(other["@id"])


def field_evidence(uri, values, candidates):
    """Compare canonical authority IDs without inferring which field value they qualify."""
    normalized = {
        canonical(a[2]) if (a := canonical_authority(v)) else canonical(v)
        for v in values
    }
    if uri in normalized:
        return "same_id"
    options = candidates & normalized
    if options:
        return "one_other_id" if len(options) == 1 else "several_other_ids"
    return "no_candidate"


def audit(root):
    site = root / "site/full-open/data"
    graph = root / "graph/S3"
    stages = root / "spacetime/S3"
    entities = {e["@id"]: e for e in records([graph / "entities.jsonld"])}
    resolution = json.loads((stages / "resolution.json").read_text(encoding="utf-8"))
    candidates = {
        pid: {
            canonical(u)
            for link in e.get("schema:sameAs", [])
            if (u := _authority_uri(link))
        }
        for pid, e in entities.items()
    }
    keys = defaultdict(set)
    labels = defaultdict(set)
    for row in records([stages / "places.jsonl"]):
        pid = resolution[row["key"]]["placeId"]
        if pid:
            keys[pid].add(row["key"])
            labels[pid].add(row["reconcileLabel"])

    pending = {}
    manifest = json.loads((site / "workspace.json").read_text(encoding="utf-8"))
    if manifest["buildVersion"] != BUILD:
        raise ValueError("Unexpected build")
    for collection in manifest["collections"]:
        for path in collection["details"]:
            pack = json.loads((site / path).read_text(encoding="utf-8"))
            if pack["buildVersion"] != BUILD:
                raise ValueError(path)
            for key, obj in pack["objects"].items():
                if key != obj["id"] or key in pending:
                    raise ValueError(key)
                pending[key] = [
                    (p["ref"], p["sourceField"], p["identity"]) for p in obj["places"]
                ] or None
    rows = {}
    counts = Counter()
    for obj in records(sorted(graph.glob("records-*.jsonld"))):
        key = obj["schema:identifier"]
        details = pending.pop(key) or []
        stmts = {s["@id"]: s for s in obj["kp:statements"]}
        if len(details) != len(stmts) or len(stmts) != len(obj["kp:statements"]):
            raise ValueError(key)
        links = []
        for ref, field, identity in details:
            s = stmts.pop(ref)
            pid = s["kp:object"]
            if field != s["kp:sourceField"]:
                raise ValueError(ref)
            result = replay(s, entities[pid], identity)
            counts["checked"] += 1
            if result:
                links.append((pid, field, *result))
        rows[key] = links or None
    if pending:
        raise ValueError("Missing graph records")

    groups = defaultdict(Counter)
    nodes = defaultdict(Counter)
    for path in sorted((root / "samples/S3").glob("*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            for line in stream:
                raw = json.loads(line)
                links = rows.pop(raw["kp_id"])
                counts["records"] += 1
                if not links:
                    continue
                cho = raw["content"]["aggregatedCHO"]
                missing = changed = alternative = False
                evidence_types = set()
                for pid, field, route, uri, reverse in links:
                    original = set(uris_in(cho.get(field)))
                    values = {canonical(x) for x in original}
                    present = uri in values
                    missing |= not present
                    changed |= not present and uri != reverse
                    group = groups["present" if present else "absent"]
                    group[route] += 1
                    group["label_node"] += pid.startswith("kp:place/label-")
                    group["multiple_keys"] += len(keys[pid]) > 1
                    group["multiple_labels"] += len(labels[pid]) > 1
                    group["one_label_multiple_keys"] += (
                        len(labels[pid]) == 1 and len(keys[pid]) > 1
                    )
                    group["no_resolution_key"] += not keys[pid]
                    group["changed"] += uri != reverse
                    group["reverse_in_field"] += reverse in values
                    group["changed_same_host"] += (
                        uri != reverse and uri.split("/")[0] == reverse.split("/")[0]
                    )
                    if identity_count := len(candidates[pid] & values):
                        group["any_candidate_in_field"] += 1
                        group["single_candidate_in_field"] += identity_count == 1
                        alternative |= not present
                    if not present and uri != reverse:
                        group["changed_one_label_many_keys"] += (
                            len(labels[pid]) == 1 and len(keys[pid]) > 1
                        )
                    nodes[pid]["present" if present else "absent"] += 1
                    if not present:
                        kind = field_evidence(uri, original, candidates[pid])
                        evidence_types.add(kind)
                        group[kind] += 1
                        nodes[pid][kind] += 1
                        nodes[pid]["changed"] += uri != reverse
                        group["elsewhere_in_cho"] += any(
                            canonical(x) == uri for x in uris_in(cho)
                        )
                for kind in evidence_types:
                    counts["records_" + kind] += 1
                counts["records_still_missing"] += bool(evidence_types - {"same_id"})
                counts["records_missing"] += missing
                counts["records_with_alternative"] += alternative
                counts["records_missing_changed"] += changed
    if rows or (counts["records"], counts["checked"], counts["records_missing"]) != (
        770282,
        338851,
        162507,
    ):
        raise ValueError(counts)
    affected = {k: v for k, v in nodes.items() if v["absent"]}
    counts["affected_nodes"] = len(affected)
    counts["changed_nodes"] = sum(bool(v["changed"]) for v in affected.values())
    counts["affected_with_field_witness"] = sum(
        bool(v["present"]) for v in affected.values()
    )
    counts["absent_on_witnessed_node"] = sum(
        v["absent"] for v in affected.values() if v["present"]
    )
    counts["absent_total"] = sum(v["absent"] for v in affected.values())
    if (
        counts["absent_total"] != 166100
        or groups["present"]["node"] != 113762
        or groups["absent"]["node"] != 166100
    ):
        raise ValueError(counts)
    basel = "kp:place/label-basel"
    return {
        "build": BUILD,
        "groups": groups,
        "counts": counts,
        "basel": nodes[basel],
        "basel_keys": sorted(keys[basel]),
        "basel_labels": sorted(labels[basel]),
    }


if __name__ == "__main__":
    print(json.dumps(audit(Path("data")), sort_keys=True))
