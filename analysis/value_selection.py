"""Compare the frozen S3 projection with a conservative value-level display rule.

Run python -m analysis.value_selection from the repo root. Use --record with
a Kulturpool ID to report how its original values affect the selection.
"""

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Collection
from pathlib import Path

from analysis._place_audit import (
    BUILD,
    AuditedPlace,
    authority_candidates,
    load_entities,
    matched_sources,
)
from analysis.eda import uris_in
from analysis.evidence_study import CASES, require
from analysis.place_links import canonical
from analysis.place_replay import field_evidence
from pipeline.places import clean_label
from pipeline.values import as_list, canonical_authority, entity_uris, text_of

SourceValue = tuple[str, int | None, tuple[tuple[str, str], ...]]


def source_value(cho: dict, field: str, wording: str) -> SourceValue:
    """Keep the original array position. Reject ambiguous source groups."""
    if field not in {"coverage", "spatial", "currentLocation", "subject"}:
        return "unsupported", None, ()
    matches = []
    target = clean_label(wording, field).cleaned
    for pos, item in enumerate(as_list(cho.get(field))):
        entity = isinstance(item, dict) and "@value" not in item
        if entity and item.get("type") == "TimeSpan":
            continue
        if field == "subject" and not (entity and item.get("id")):
            continue
        label = (text_of(item)[0] or "").strip()
        if label and (
            label == wording
            or (field != "subject" and clean_label(label, field).cleaned == target)
        ):
            matches.append((pos, label, item if entity else {}))
    if len(matches) > 1:
        return "ambiguous_value", None, ()
    if not matches or matches[0][1] != wording:
        return "unmatched_value", None, ()
    pos, _, item = matches[0]
    evidence = tuple(
        sorted(
            (uri, canonical(a[2]))
            for uri in entity_uris(item)
            if (a := canonical_authority(uri))
        )
    )
    ids = {x[1] for x in evidence}
    if not ids:
        return "no_id", pos, evidence
    return ("unique" if len(ids) == 1 else "multiple_ids"), pos, evidence


def select(source: SourceValue, candidates: Collection[str]) -> tuple[str, str | None]:
    reason, _, evidence = source
    if reason != "unique":
        return reason, None
    uri = evidence[0][1]
    if uri not in candidates:
        return "outside_node", None
    return "disputed", uri


def source_paths(cho: dict, field: str, source: SourceValue) -> dict:
    """Locate the original value and each occurrence of its supported identifiers."""
    _, position, evidence = source
    if position is None:
        return {"value_path": None, "identifier_paths": []}
    field_value = cho[field]
    value_path = ["content", "aggregatedCHO", field]
    if isinstance(field_value, list):
        value_path.append(position)
        field_value = field_value[position]
    normalized = dict(evidence)
    paths = []
    if normalized:
        for key in ("id", "exactMatch", "sameAs"):
            raw = field_value.get(key)
            for index, item in enumerate(as_list(raw)):
                path = [*value_path, key]
                if isinstance(raw, list):
                    path.append(index)
                if isinstance(item, dict):
                    path.append("id")
                    item = item.get("id")
                if isinstance(item, str) and item in normalized:
                    paths.append(
                        {"path": path, "uri": item, "normalized": normalized[item]}
                    )
        require({item["uri"] for item in paths} == normalized.keys(), value_path)
    return {"value_path": value_path, "identifier_paths": paths}


def decide(cho: dict, place: AuditedPlace, candidates: tuple[str, ...]):
    """Compare one statement under both orders, keeping abstention separate."""
    ref = place.ref
    old = reversed_old = None
    if place.selection:
        route, old, reversed_old = place.selection
        require(route == "node" and place.status == "disputed", ref)
    else:
        require(place.status == "unknown", ref)
    source = (
        ("extracted", None, ())
        if place.extracted
        else source_value(cho, place.field, place.wording.strip())
    )
    reason, new = select(source, candidates)
    require((reason, new) == select(source, candidates[::-1]), ref)
    require(old or not new, ref)
    if new:
        outcome = "same" if old == new else "different"
    else:
        outcome = "withheld" if old else "unlinked"
    return source, reason, old, reversed_old, new, outcome


def audit(root: Path, trace_id: str | None = None) -> dict:
    entities = load_entities(root)
    counts = Counter()
    by_field = defaultdict(Counter)
    examples = []
    trace = []
    comparison = defaultdict(Counter)
    case_ids = {case[0] for case in CASES.values()}
    candidates = {pid: authority_candidates(entity) for pid, entity in entities.items()}
    for key, cho, places in matched_sources(root, entities, trace_id):
        counts["records"] += 1
        if not places:
            continue
        outcomes = set()
        for place in places:
            ref, pid, field = place.ref, place.node, place.field
            source, reason, old, reversed_old, new, outcome = decide(
                cho, place, candidates[pid]
            )
            outcomes.add(outcome)
            counts[outcome] += 1
            counts["baseline_changes"] += old != reversed_old
            if old:
                field_match = field_evidence(
                    old, uris_in(cho.get(field)), set(candidates[pid])
                )
                comparison[field_match][outcome] += 1
                counts["linked_" + reason] += 1
                counts["unstable_" + outcome] += old != reversed_old
            by_field[field][outcome] += 1
            example = key in case_ids and pid == "kp:place/label-basel"
            if key == trace_id or example:
                details = {
                    "ref": ref,
                    "field": field,
                    "position": source[1],
                    "evidence": source[2],
                    "baseline": old,
                    "variant": new,
                    "reason": reason,
                    **source_paths(cho, field, source),
                }
                if example:
                    examples.append(details)
                if key == trace_id:
                    trace.append(
                        {
                            **details,
                            "node": pid,
                            "candidates": sorted(candidates[pid]),
                        }
                    )
        for outcome in outcomes:
            counts["records_" + outcome] += 1
        counts["records_before"] += bool(outcomes - {"unlinked"})
        counts["records_after"] += bool(outcomes & {"same", "different"})
    require(counts["records"] == 770282, "S3")
    require(
        counts["unlinked"] == 58989
        and counts["same"] + counts["different"] + counts["withheld"] == 279862,
        "baseline",
    )
    require(counts["baseline_changes"] == 103818 and len(examples) == 2, "replay")
    require(sum(comparison["same_id"].values()) == 118158, "normalised field matches")
    return {
        "build": BUILD,
        "counts": counts,
        "fields": by_field,
        "basel": examples,
        "comparison": comparison,
        "record": trace_id,
        "trace": trace,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--record", help="Include the statement decisions for one S3 record ID"
    )
    print(json.dumps(audit(Path("data"), parser.parse_args().record), sort_keys=True))
