"""Compare the frozen S3 projection with a conservative value-level display rule."""

import argparse
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

from analysis.eda import uris_in
from analysis.evidence_study import CASES, require
from analysis.place_links import canonical
from analysis.place_replay import BUILD, _authority_uri, _identity, field_evidence
from analysis.place_roles import records
from pipeline.places import clean_label
from pipeline.values import as_list, canonical_authority, entity_uris, text_of


def source_value(cho, field, wording):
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


def select(source, candidates):
    reason, _, evidence = source
    if reason != "unique":
        return reason, None
    uri = evidence[0][1]
    if uri not in candidates:
        return "outside_node", None
    return "disputed", uri


def audit(root, trace_id=None):
    graph = root / "graph/S3"
    site = root / "site/full-open/data"
    manifest = json.loads((site / "workspace.json").read_text(encoding="utf-8"))
    require(manifest["buildVersion"] == BUILD, BUILD)
    entities = {e["@id"]: e for e in records([graph / "entities.jsonld"])}
    pending = {}
    for collection in manifest["collections"]:
        for path in collection["details"]:
            pack = json.loads((site / path).read_text(encoding="utf-8"))
            require(pack["buildVersion"] == BUILD, path)
            for key, obj in pack["objects"].items():
                require(key == obj["id"] and key not in pending, key)
                pending[key] = [
                    (p["ref"], p["identity"]["uri"], p["identity"]["status"])
                    for p in obj["places"]
                ] or None

    rows = {}
    for obj in records(sorted(graph.glob("records-*.jsonld"))):
        key = obj["schema:identifier"]
        details = pending.pop(key) or []
        stmts = {s["@id"]: s for s in obj["kp:statements"]}
        require(len(details) == len(stmts) == len(obj["kp:statements"]), key)
        links = []
        for ref, uri, status in details:
            s = stmts.pop(ref)
            pid = s["kp:object"]
            node = entities[pid]
            old, old_status = _identity(s, node)
            require((uri, status) == (old.get("@id"), old_status), ref)
            require(status == ("disputed" if uri else "unknown"), ref)
            rev, _ = _identity(
                s, {**node, "schema:sameAs": node.get("schema:sameAs", [])[::-1]}
            )
            require(not s.get("kp:reconciliationLink"), ref)
            links.append(
                (
                    ref,
                    pid,
                    s["kp:sourceField"],
                    s["kp:verbatim"].strip(),
                    bool(s.get("kp:span") or s.get("kp:run")),
                    canonical(uri) if uri else None,
                    canonical(rev["@id"]) if uri else None,
                )
            )
        rows[key] = links or None
    require(not pending, "unpaired records")

    counts = Counter()
    by_field = defaultdict(Counter)
    examples = []
    trace = []
    comparison = defaultdict(Counter)
    case_ids = {case[0] for case in CASES.values()}
    candidates = {
        pid: tuple(
            canonical(u)
            for link in e.get("schema:sameAs", [])
            if (u := _authority_uri(link))
        )
        for pid, e in entities.items()
    }
    if trace_id:
        require(trace_id in rows, trace_id)
    for path in sorted((root / "samples/S3").glob("*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            for line in stream:
                raw = json.loads(line)
                key = raw["kp_id"]
                links = rows.pop(key)
                counts["records"] += 1
                if not links:
                    continue
                cho = raw["content"]["aggregatedCHO"]
                outcomes = set()
                for ref, pid, field, wording, extracted, old, reversed_old in links:
                    source = (
                        ("extracted", None, ())
                        if extracted
                        else source_value(cho, field, wording)
                    )
                    reason, new = select(source, candidates[pid])
                    require((reason, new) == select(source, candidates[pid][::-1]), ref)
                    require(old or not new, ref)
                    if new:
                        outcome = "same" if old == new else "different"
                    else:
                        outcome = "withheld" if old else "unlinked"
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
                    if key == trace_id:
                        trace.append(
                            {
                                "ref": ref,
                                "field": field,
                                "position": source[1],
                                "evidence": source[2],
                                "node": pid,
                                "candidates": sorted(candidates[pid]),
                                "baseline": old,
                                "variant": new,
                                "reason": reason,
                            }
                        )
                    if key in case_ids and pid == "kp:place/label-basel":
                        examples.append(
                            {
                                "ref": ref,
                                "field": field,
                                "position": source[1],
                                "evidence": source[2],
                                "baseline": old,
                                "variant": new,
                                "reason": reason,
                            }
                        )
                for outcome in outcomes:
                    counts["records_" + outcome] += 1
                counts["records_before"] += bool(outcomes - {"unlinked"})
                counts["records_after"] += bool(outcomes & {"same", "different"})
    require(not rows and counts["records"] == 770282, "S3")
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
