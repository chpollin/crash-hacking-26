"""Replay the frozen S3 place link selection and reverse the candidate order.

Run python -m analysis.place_replay from the repo root. The shared input
check binds every statement to the published projection and the S3 source.
"""

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Set
from pathlib import Path

from analysis._place_audit import (
    BUILD,
    authority_candidates,
    load_entities,
    matched_sources,
)
from analysis._place_audit import replay as replay
from analysis.eda import uris_in
from analysis.place_links import canonical
from analysis.place_roles import records
from pipeline.values import canonical_authority


def field_evidence(uri: str, values: Iterable[str], candidates: Set[str]) -> str:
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


def audit(root: Path) -> dict:
    stages = root / "spacetime/S3"
    entities = load_entities(root)
    resolution = json.loads((stages / "resolution.json").read_text(encoding="utf-8"))
    candidates = {pid: set(authority_candidates(e)) for pid, e in entities.items()}
    keys = defaultdict(set)
    labels = defaultdict(set)
    for row in records([stages / "places.jsonl"]):
        pid = resolution[row["key"]]["placeId"]
        if pid:
            keys[pid].add(row["key"])
            labels[pid].add(row["reconcileLabel"])

    counts = Counter()
    groups = defaultdict(Counter)
    nodes = defaultdict(Counter)
    for _, cho, places in matched_sources(root, entities):
        counts["records"] += 1
        counts["checked"] += len(places)
        if not places:
            continue
        missing = changed = alternative = False
        evidence_types = set()
        for place in places:
            if place.selection is None:
                continue
            pid, field = place.node, place.field
            route, uri, reverse = place.selection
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
    if (counts["records"], counts["checked"], counts["records_missing"]) != (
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
