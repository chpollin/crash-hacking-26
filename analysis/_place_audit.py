"""Join the frozen S3 source, graph and site export for the two place audits.

Run the entry points in place_replay and value_selection from the repo root.
Use the site's selector so both audits replay the same published projection.
"""

import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from analysis.evidence_study import GRAPH, SITE, require, source
from analysis.place_links import canonical
from analysis.place_roles import records
from pipeline.normalise import read_sample

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "site"))
from workspace_evidence import _authority_uri, _identity

BUILD = "ced31085697fc0346ea94570"


@dataclass(frozen=True, slots=True)
class AuditedPlace:
    ref: str
    node: str
    field: str
    wording: str
    extracted: bool
    status: str
    selection: tuple[str, str, str] | None


def load_entities(root: Path) -> dict[str, dict]:
    path = root / "graph/S3/entities.jsonld"
    entities = {}
    for entity in records([path]):
        node = entity["@id"]
        if node in entities:
            raise ValueError(f"{path}: duplicate entity {node}")
        entities[node] = entity
    return entities


def authority_candidates(entity: dict) -> tuple[str, ...]:
    return tuple(
        canonical(uri)
        for link in entity.get("schema:sameAs", [])
        if (uri := _authority_uri(link))
    )


def replay(
    statement: dict, entity: dict, identity: dict
) -> tuple[str, str, str] | None:
    """Verify the saved selection, then reverse candidates on a copy of the node."""
    ref = statement["@id"]
    link, status = _identity(statement, entity)
    uri = link.get("@id")
    if (uri, status) != (identity["uri"], identity["status"]):
        raise ValueError(f"{ref}: exported identity differs from graph replay")
    if not uri:
        return None
    reverse = {**entity, "schema:sameAs": entity.get("schema:sameAs", [])[::-1]}
    other, _ = _identity(statement, reverse)
    route = "local" if statement.get("kp:reconciliationLink") else "node"
    return route, canonical(uri), canonical(other["@id"])


def disputed_case(
    case: tuple[str, str, str], shard: int, label: str, entity: dict
) -> tuple[dict, str, str, str, str]:
    """Read one CC0 example without materialising all S3 detail packs."""
    key, slug, pack = case
    payload = json.loads((SITE / f"detail-{pack}.json").read_text(encoding="utf-8"))
    obj = payload["objects"][key]
    require(payload["buildVersion"] == BUILD and obj["id"] == key, key)
    require(
        obj["metadataRights"] == "http://creativecommons.org/publicdomain/zero/1.0/",
        key,
    )
    (place,) = [p for p in obj["places"] if p["label"] == label]
    (record,) = (
        r
        for r in records([GRAPH / f"records-{shard:04}.jsonld"])
        if r["schema:identifier"] == key
    )
    (stmt,) = [s for s in record["kp:statements"] if s["@id"] == place["ref"]]
    require(
        stmt["kp:object"] == entity["@id"]
        and place["identity"]["status"] == "disputed",
        key,
    )
    route, old, reversed_id = replay(stmt, entity, place["identity"])

    require(route == "node", key)
    field = stmt["kp:sourceField"]
    wording = stmt["kp:verbatim"]
    require((field, wording) == (place["sourceField"], place["value"]), key)
    return source(slug, key), field, wording.strip(), old, reversed_id


def _detail_rows(root: Path) -> dict[str, list[tuple[str, str, str, dict]]]:
    site = root / "site/full-open/data"
    manifest_path = site / "workspace.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["buildVersion"] != BUILD:
        raise ValueError(f"{manifest_path}: expected frozen build {BUILD}")
    rows = {}
    for collection in manifest["collections"]:
        for relative_path in collection["details"]:
            path = site / relative_path
            pack = json.loads(path.read_text(encoding="utf-8"))
            if pack["buildVersion"] != BUILD:
                raise ValueError(f"{path}: expected frozen build {BUILD}")
            for record_id, obj in pack["objects"].items():
                if record_id != obj["id"] or record_id in rows:
                    raise ValueError(
                        f"{path}: mismatched or duplicate record {record_id}"
                    )
                rows[record_id] = [
                    (p["ref"], p["sourceField"], p["value"], p["identity"])
                    for p in obj["places"]
                ]
    return rows


def _graph_rows(
    root: Path, entities: dict[str, dict]
) -> dict[str, tuple[AuditedPlace, ...]]:
    pending = _detail_rows(root)
    shards = sorted((root / "graph/S3").glob("records-*.jsonld"))
    if not shards:
        raise FileNotFoundError(f"{root / 'graph/S3'}: frozen record shards missing")
    rows = {}
    for obj in records(shards):
        record_id = obj["schema:identifier"]
        if record_id not in pending:
            raise ValueError(f"S3 graph: duplicate or unexported record {record_id}")
        details = pending.pop(record_id)
        statements = {s["@id"]: s for s in obj["kp:statements"]}
        if len(details) != len(statements) or len(statements) != len(
            obj["kp:statements"]
        ):
            raise ValueError(f"{record_id}: graph and export statement counts differ")
        places = []
        for ref, field, wording, identity in details:
            if ref not in statements:
                raise ValueError(f"{record_id}: duplicate or unknown statement {ref}")
            statement = statements.pop(ref)
            node = statement["kp:object"]
            if node not in entities:
                raise ValueError(f"{ref}: missing graph node {node}")
            if (field, wording) != (
                statement["kp:sourceField"],
                statement["kp:verbatim"],
            ):
                raise ValueError(
                    f"{ref}: exported source field or wording differs from graph"
                )
            places.append(
                AuditedPlace(
                    ref,
                    node,
                    field,
                    wording,
                    bool(statement.get("kp:span") or statement.get("kp:run")),
                    identity["status"],
                    replay(statement, entities[node], identity),
                )
            )
        rows[record_id] = tuple(places)
    if pending:
        raise ValueError(
            f"S3 graph: exported record {next(iter(pending))} missing from graph"
        )
    return rows


def matched_records(
    root: Path, entities: dict[str, dict], trace_id: str | None = None
) -> Iterator[tuple[str, dict, tuple[AuditedPlace, ...]]]:
    """Consume each exported record once, with its source metadata."""
    rows = _graph_rows(root, entities)
    if trace_id is not None and trace_id not in rows:
        raise ValueError(f"S3 export: no record {trace_id}")
    for raw in read_sample("S3", root / "samples"):
        record_id = raw["kp_id"]
        if record_id not in rows:
            raise ValueError(f"S3 sources: duplicate or unexported record {record_id}")
        yield record_id, raw["content"], rows.pop(record_id)
    if rows:
        raise ValueError(
            f"S3 sources: exported record {next(iter(rows))} missing from sample"
        )


def matched_sources(
    root: Path, entities: dict[str, dict], trace_id: str | None = None
) -> Iterator[tuple[str, dict, tuple[AuditedPlace, ...]]]:
    for key, content, places in matched_records(root, entities, trace_id):
        yield key, content["aggregatedCHO"], places
