"""Export frozen model evidence beside an existing static site index.

Run after build_site_data.py with --graph, --pilot and --out. The review and
sample establish the proposal's disposition and exact text evidence. The graph
supplies record metadata, primary placement and time. Only the companion file
is linked from the index, so none of its records contributes to cube counts.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import build_site_data as site

sys.path.insert(0, str(site.REPO))
from schema.producers import AUTHORITY_URI, field_text

FILENAME = "model-records.json"
ITEM_FIELDS = (
    "itemId",
    "kind",
    "role",
    "concerns",
    "sourceField",
    "span",
    "verbatim",
    "producer",
    "run",
    "status",
)
OPTIONAL_FIELDS = ("name", "granularity", "edtf", "begin", "end")


def _replace_json(path: Path, payload: dict) -> None:
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf-8"
    ) as handle:
        temporary = Path(handle.name)
        json.dump(
            payload, handle, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _signature(node: dict, kind: str, graph: bool = False) -> tuple:
    """Match the same claim even when its resolved label or normalized date differs."""
    if not graph:
        return (
            kind,
            node["sourceField"],
            tuple(node["span"]),
            node["verbatim"],
            node["role"],
            node["concerns"],
        )
    role, verbatim = (
        ("kp:predicate", "kp:verbatim")
        if kind == "place"
        else ("kp:timeRole", "kp:original")
    )
    return (
        kind,
        node["kp:sourceField"],
        tuple(node["kp:span"]),
        node[verbatim],
        node[role],
        node["kp:concerns"],
    )


def _reviewed_items(run: dict, rows: dict, review: list[dict]) -> tuple[dict, dict]:
    run_id = f"kp:run/{run['runId']}"
    producer = f"llm:{run['model']}"
    grouped = defaultdict(list)
    items = {}
    for item in run["items"]:
        claim = item["itemId"]
        if claim in items or item["record"] not in rows:
            raise site.Refused(
                f"{claim}: duplicate claim or record outside the frozen sample"
            )
        if (
            item["run"] != run_id
            or item["producer"] != producer
            or item["status"] != "proposal"
        ):
            raise site.Refused(f"{claim}: claim has inconsistent model, run or status")
        if item["kind"] not in ("place", "time"):
            raise site.Refused(f"{claim}: unexpected claim kind {item['kind']!r}")
        source = field_text(rows[item["record"]]["fields"].get(item["sourceField"]))
        start, end = item["span"]
        if not (
            0 <= start < end <= len(source) and source[start:end] == item["verbatim"]
        ):
            raise site.Refused(
                f"{claim}: span does not quote its frozen field verbatim"
            )
        items[claim] = item
        grouped[item["record"]].append(item)
    decisions = {}
    for decision in review:
        claim = decision["itemId"]
        if claim in decisions or claim not in items or not decision["reason"].strip():
            raise site.Refused(
                f"{claim}: review must identify one known claim and give a reason"
            )
        decisions[claim] = decision["reason"]
    return grouped, decisions


def _evidence(
    node: dict, items: list[dict], review: dict, places: dict, run: str, model: str
) -> list[dict]:
    statements = {
        _signature(stmt, "place", graph=True): stmt
        for stmt in node["kp:statements"]
        if stmt.get("kp:run") == run
    }
    primary_time = node.get("kp:timeSpan") or {}
    primary_time = (
        _signature(primary_time, "time", graph=True)
        if primary_time.get("kp:run") == run
        else None
    )
    frozen = {_signature(item, item["kind"]) for item in items}
    if statements.keys() - frozen or (
        primary_time is not None and primary_time not in frozen
    ):
        raise site.Refused(
            f"{node['@id']}: graph evidence for this run is absent from the frozen items"
        )
    evidence = []
    for item in items:
        signature = _signature(item, item["kind"])
        stmt = statements.get(signature)
        primary = signature == primary_time or (
            stmt is not None and stmt["@id"] == node.get("kp:placedBy")
        )
        reason = review.get(item["itemId"])
        if reason and primary:
            raise site.Refused(
                f"{item['itemId']}: a withheld claim is primary in the graph"
            )
        claim = {key: item[key] for key in ITEM_FIELDS}
        claim.update(
            {key: item[key] for key in OPTIONAL_FIELDS if item.get(key) is not None}
        )
        claim.update(
            model=model,
            humanVerified=False,
            disposition="primary" if primary else "contextual",
        )
        if reason:
            claim.update(disposition="withheld", reviewReason=reason)
        if stmt is not None:
            place = places[stmt["kp:object"]]
            claim["place"] = site.key_of(stmt["kp:object"])
            if primary:
                _, link = site.placement_origin(node, stmt, place)
                authority = link["uri"]
            else:
                authority = (stmt.get("kp:reconciliationLink") or {}).get(
                    "@id"
                ) or place["sameAs"]
            geo = {
                "geoFrom": place["geoFrom"],
                "lat": place["lat"],
                "lon": place["lon"],
            }
            if authority and AUTHORITY_URI.fullmatch(authority):
                geo["authorityUrl"] = authority
            claim.update(
                {key: value for key, value in geo.items() if value is not None}
            )
        evidence.append(claim)
    return evidence


def _record(node: dict, places: dict, collections: dict, models: dict) -> dict:
    site.check_source(node)
    uid = node["schema:identifier"]
    coll = node["schema:provider"]
    slug = coll.removeprefix("kp:collection/")
    rights_uri = node["kp:objectRightsUri"]
    time = node.get("kp:timeSpan") or {}
    stmt = site.placed_by(node, places)
    placement, name = None, None
    if stmt is not None:
        pid = stmt["kp:object"]
        origin, link = site.placement_origin(node, stmt, places[pid])
        name = places[pid]["name"]
        placement = {
            **site.llm_evidence(stmt, models),
            "place": site.key_of(pid),
            "predicate": stmt["kp:predicate"],
            "origin": origin,
            "statementOrigin": stmt["kp:origin"],
            "originKey": site.origin_slot(node, origin),
            "linkOrigin": link["origin"],
            "link": link,
            "linkScope": "record" if stmt.get("kp:reconciliationLink") else "place",
            "coordinateBridge": (stmt.get("kp:reconciliationLink") or {}).get(
                "kp:coordinateBridge"
            ),
        }
    return {
        "id": uid,
        "title": node.get("schema:name"),
        **site.object_type_fields(node),
        "provider": slug,
        "providerName": collections.get(coll) or slug,
        "url": node["schema:url"],
        "kp": site.KP_OBJECT + uid,
        "preview": node.get("kp:preview"),
        "rights": node.get("kp:objectRights"),
        "rightsUri": rights_uri,
        "metadataRights": node["kp:metadataRights"],
        "noDerivatives": bool(site._NO_DERIVATIVES.search(rights_uri)),
        "attribution": node.get("kp:attribution"),
        "retrieved": node.get("kp:retrieved"),
        "begin": time.get("kp:begin"),
        "end": time.get("kp:end"),
        "y": time.get("kp:begin"),
        "timeOrigin": time.get("kp:origin"),
        "timeField": time.get("kp:sourceField"),
        "timeOriginal": time.get("kp:original"),
        "placement": placement,
        "placeName": name,
        "proposal": None,
        "also": [],
        **(
            {"timeEvidence": site.llm_evidence(time, models)}
            if time.get("kp:run")
            else {}
        ),
    }


def _archive(pilot: Path) -> tuple[str, str, dict, dict]:
    run = json.loads((pilot / "run.json").read_bytes())
    rows = [
        json.loads(line)
        for line in (pilot / "sample.jsonl").read_bytes().splitlines()
        if line.strip()
    ]
    sample = {row["record"]: row for row in rows}
    if len(sample) != len(rows) or run["records"] != len(sample):
        raise site.Refused(
            f"{pilot}: the frozen run and sample disagree on record count"
        )
    review = pilot / "review.json"
    items, decisions = _reviewed_items(
        run, sample, json.loads(review.read_bytes()) if review.exists() else []
    )
    return (
        f"kp:run/{run['runId']}",
        run["model"],
        {uid: items.get(uid, []) for uid in sample},
        decisions,
    )


def build(graph: Path, pilot: Path | tuple[Path, ...], out: Path) -> dict:
    files = site.input_files(graph)
    places, collections, models, _ = site.load_context(files)
    archives = (pilot,) if isinstance(pilot, Path) else pilot
    if not archives:
        raise site.Refused("At least one frozen run is required")
    expected = {}
    runs = {}
    for archive in archives:
        run_id, model, items, decisions = _archive(archive)
        if models.get(run_id) != model:
            raise site.Refused(
                f"{run_id}: frozen run is absent from the graph or has a different model"
            )
        if run_id in runs or expected.keys() & items.keys():
            raise site.Refused(
                f"{archive}: frozen run or record appears more than once"
            )
        runs[run_id] = model
        expected.update(
            {uid: (claims, decisions, run_id, model) for uid, claims in items.items()}
        )
    records = {}
    for node in site.nodes(files):
        uid = node.get("schema:identifier")
        if "schema:CreativeWork" not in site.types(node) or uid not in expected:
            continue
        if uid in records:
            raise site.Refused(f"{uid}: duplicate record in the graph")
        claims, decisions, run_id, model = expected[uid]
        record = _record(node, places, collections, models)
        record["modelEvidence"] = _evidence(
            node, claims, decisions, places, run_id, model
        )
        records[uid] = record
    if missing := expected.keys() - records.keys():
        raise site.Refused(
            f"Frozen records missing from the graph: {', '.join(sorted(missing))}"
        )
    first_run = next(iter(runs))
    result = {
        "model": runs[first_run],
        "run": first_run,
        "records": [records[uid] for uid in expected],
    }
    if len(runs) > 1:
        result["runs"] = [{"run": run, "model": model} for run, model in runs.items()]
    index_path = out / "bins.json"
    index = json.loads(index_path.read_bytes())
    index["meta"]["modelRecords"] = FILENAME
    _replace_json(out / FILENAME, result)
    _replace_json(index_path, index)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--pilot", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = build(args.graph, tuple(args.pilot), args.out)
    except (site.Refused, KeyError, OSError, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(f"{len(result['records'])} model records: {args.out / FILENAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
