# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Recount the Provenance aggregate from the graph, independently of the workspace export.

Reads the graph shards, the stage-one source records, the raw sample and the
published `ledger-*.json`, and recomputes every count of that aggregate from the
state definitions in site/DESIGN.md#provenance-view. It deliberately imports
neither `site/workspace_ledger.py` nor the evidence projection of
`site/workspace_evidence.py`: identity links, coordinates, the open-bound test
and the type mapping are read again from raw graph fields and
`site/workspace_types.json`. Shared with the export are only the pipeline's
placeholder readers (`clean_label`, `parse_value`), the authority URI pattern and
the person projection of the raw sample (`site/workspace_people.py`), which
define what a source value is rather than how it is counted.

Usage:
    python -X utf8 analysis/ledger_recount.py GRAPH SOURCE_RECORDS RAW_SAMPLE CATALOG
        [--samples-dir DIR]
GRAPH is a graph directory or file, RAW_SAMPLE a stage name read from
data/samples/ (or --samples-dir), CATALOG the built workspace.json, whose
`ledger` path names the aggregate. Prints the number of compared integers and
every disagreement; exit code 0 only on exact agreement.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "site"))

from pipeline.normalise import SAMPLES_DIR, read_sample  # noqa: E402
from pipeline.places import clean_label  # noqa: E402
from pipeline.timespan import parse_value  # noqa: E402
from schema.producers import AUTHORITY_URI  # noqa: E402
from workspace_people import project_people  # noqa: E402

COLUMNS = ("date", "place", "person", "objectType")
STATES = ("supplied", "normalised", "unreadable", "rule", "llm", "absent", "none")
STRONG = ("supplied", "normalised", "rule", "llm", "unreadable", "absent", "none")
REASON_ORDER = (
    "unreadable", "depicted-only", "open-bound", "invalid-span", "disputed",
    "not-linked", "no-coordinate", "no-statement", "untyped-name", "unmapped",
)  # fmt: skip
PLAIN = {
    "rule:date-year",
    "rule:date-range",
    "rule:date-iso-day",
    "rule:date-iso-month",
}
OPEN_EDTF = re.compile(r"(?:^|[/,{])\.\.(?:$|[/,}])")
PLACE_PREDICATES = {
    "kp:place",
    "kp:depictedPlace",
    "kp:creationPlace",
    "kp:publicationPlace",
}
STATUS = {
    "stated-by-source": "asserted",
    "confirmed": "confirmed",
    "proposal": "proposed",
    "doubted": "disputed",
}
ADMITTED = {"asserted", "confirmed"}
NO_PERSON = {"anonym", "anonymous", "n.n.", "keine angabe", "ohne angabe"}
ROME = json.loads(
    (REPO / "site" / "workspace" / "rome-evidence.json").read_text("utf-8")
)
TYPES = json.loads((REPO / "site" / "workspace_types.json").read_text("utf-8"))["rules"]
TYPE_RULES = {
    (rule["provider"], rule["sourceField"], rule["value"]): rule["ruleId"]
    for rule in TYPES
}


def graph_nodes(path: Path) -> Iterator[dict]:
    files = (
        sorted(p for p in path.iterdir() if p.suffix in (".jsonl", ".jsonld"))
        if path.is_dir()
        else [path]
    )
    for file in files:
        with file.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)


def kinds(node: dict) -> set[str]:
    kind = node.get("@type", [])
    return {kind} if isinstance(kind, str) else set(kind)


def texts(value: object) -> list[str]:
    values = value if isinstance(value, list) else [value]
    return [v for v in values if isinstance(v, str) and v.strip()]


def authority(link: dict) -> str | None:
    uri = link.get("@id")
    return (
        uri.rstrip("/")
        if isinstance(uri, str) and AUTHORITY_URI.fullmatch(uri)
        else None
    )


def llm(origin: object, producer: object) -> bool:
    return origin in {"llm", "llm-agent"} or str(producer or "").startswith("llm:")


def identity(statement: dict, entity: dict) -> tuple[str, str | None]:
    """Identity status and link producer, read from the statement's own link or the entity."""
    own = statement.get("kp:reconciliationLink")
    links = [link for link in entity.get("schema:sameAs", []) if authority(link)]
    if own:
        uri = authority(own)
        if not uri or uri not in {authority(link) for link in links}:
            return "unknown", own.get("kp:producer")
        status = STATUS.get(own.get("kp:status"), "unknown")
        if own.get("kp:coordinateBridge") and status == "asserted":
            status = "proposed"
        return status, own.get("kp:producer")
    if not links:
        return "unknown", None
    if entity.get("@type") == "schema:Person" and len(links) == 1:
        return STATUS.get(links[0].get("kp:status"), "unknown"), links[0].get(
            "kp:producer"
        )
    chosen = next(
        (v for v in links if STATUS.get(v.get("kp:status")) in ADMITTED), links[0]
    )
    return (
        "disputed" if STATUS.get(chosen.get("kp:status")) == "disputed" else "proposed"
    ), chosen.get("kp:producer")


def coordinate(entity: dict) -> bool:
    geo = entity.get("schema:geo") or {}
    source, lat, lon = (
        geo.get("prov:wasDerivedFrom"),
        geo.get("schema:latitude"),
        geo.get("schema:longitude"),
    )
    return (
        geo.get("kp:origin") == "authority"
        and isinstance(source, str)
        and bool(AUTHORITY_URI.fullmatch(source))
        and type(lat) in (int, float)
        and type(lon) in (int, float)
        and -90 <= lat <= 90
        and -180 <= lon <= 180
    )


def claim(
    origin: str,
    producer: str | None,
    status: str,
    has_id: bool,
    located: bool,
    link: str | None,
) -> tuple:
    own = (producer,) if producer else ()
    if llm(origin, producer):
        return "llm", own, None
    if origin == "rule":
        return "rule", own, None
    if status == "disputed":
        return "unreadable", own, "disputed"
    if status not in {*ADMITTED, "proposed"} or not has_id:
        return "unreadable", own, "not-linked"
    if not located:
        return "unreadable", own, "no-coordinate"
    if status in ADMITTED and origin == "institution":
        return "supplied", own, None
    return "normalised", (link,) if link else own, None


def strongest(values: list[tuple]) -> tuple:
    state = min((v[0] for v in values), key=STRONG.index)
    chosen = [v for v in values if v[0] == state]
    reasons = [v[2] for v in chosen if v[2]]
    return (
        state,
        tuple(sorted({p for v in chosen for p in v[1]})),
        min(reasons, key=REASON_ORDER.index) if reasons else None,
    )


def date(node: dict) -> tuple:
    span = node.get("kp:timeSpan") or {}
    if not span:
        gap = node.get("kp:dateGap")
        return {
            "unreadable": ("unreadable", (), "unreadable"),
            "depicted-only": ("unreadable", (), "depicted-only"),
            "undated-by-institution": ("absent", (), None),
            "no-date-given": ("none", (), None),
        }[gap]
    producer = span.get("kp:producer") or ""
    qualifiers = tuple(span.get("kp:qualifiers") or ())
    producers = tuple(p for p in (producer, *qualifiers) if p)
    begin, end = span.get("kp:begin"), span.get("kp:end")
    valid = type(begin) is int and type(end) is int and begin <= end
    if not valid:
        return "unreadable", producers, "invalid-span"
    if OPEN_EDTF.search(span.get("kp:edtf") or "") or {
        "rule:date-before",
        "rule:date-after",
    } & set(qualifiers):
        return "unreadable", producers, "open-bound"
    if llm(span.get("kp:origin"), producer):
        return "llm", producers, None
    if producer.startswith("rule:date-"):
        return (
            ("supplied" if producer in PLAIN and not qualifiers else "normalised"),
            producers,
            None,
        )
    return "rule", producers, None


def place(node: dict, entities: dict, source: dict, collection: str) -> tuple:
    values = []
    for statement in node.get("kp:statements") or []:
        if statement.get("kp:predicate") not in PLACE_PREDICATES:
            continue
        entity = entities.get(statement.get("kp:object")) or {}
        status, link = identity(statement, entity)
        linked = status != "unknown"
        values.append(claim(statement.get("kp:origin") or "unknown", statement.get("kp:producer"),
                            status, linked, linked and coordinate(entity), link))  # fmt: skip
    archive = ROME["claim"]
    if (node.get("schema:identifier"), collection, node.get("schema:name")) == (
        ROME["recordId"],
        "albertina",
        ROME["title"],
    ):
        already = any(
            statement.get("kp:object") == archive["id"]
            and statement.get("kp:predicate") == "kp:depictedPlace"
            for statement in node.get("kp:statements") or []
        )
        if not already:
            values.append(("llm", (archive["producer"],), None))
    if values:
        return strongest(values)
    found = [(name, value) for name in ("spatial", "coverage") for value in texts(source.get(name))
             if not (name == "coverage" and parse_value(value).parsed is not None)]  # fmt: skip
    if not found:
        return "none", (), None
    if all(clean_label(value, name).placeholder for name, value in found):
        return "absent", (), None
    return "unreadable", (), "no-statement"


def person(node: dict, entities: dict, source: dict, raw: dict) -> tuple:
    values = []
    for statement in node.get("kp:statements") or []:
        entity = entities.get(statement.get("kp:object")) or {}
        if (
            statement.get("kp:predicate") in PLACE_PREDICATES
            or statement.get("kp:predicate") == "kp:currentPlace"
        ):
            continue
        if (
            statement.get("kp:predicate") not in {"kp:person", "kp:creator"}
            and entity.get("@type") != "schema:Person"
        ):
            continue
        status, link = identity(statement, entity)
        values.append(claim(statement.get("kp:origin") or "unknown", statement.get("kp:producer"),
                            status, status != "unknown", True, link))  # fmt: skip
    projected = project_people(raw)
    for entry in projected["people"]:
        values.append(
            claim(
                entry["origin"],
                entry["producer"],
                entry["identityStatus"],
                bool(entry["id"]),
                True,
                None,
            )
        )
    if values:
        return strongest(values)
    names = [
        v
        for name in ("creator", "contributor")
        for v in projected["originalFields"].get(name, [])
    ]
    names += [
        label
        for lifespan in source.get("creatorLifespans", [])
        for label in texts(lifespan.get("label"))[:1]
    ]
    if not names:
        return "none", (), None
    valid = [
        v
        for v in names
        if v.strip().casefold() not in NO_PERSON
        and not clean_label(v, "creator").placeholder
    ]
    return ("unreadable", (), "untyped-name") if valid else ("absent", (), None)


def object_type(node: dict, collection: str) -> tuple:
    rules, dc_terms = set(), []
    for field, key in (("edm:type", "kp:edmType"), ("dc:type", "kp:dcType")):
        for value in dict.fromkeys(texts(node.get(key))):
            rule = TYPE_RULES.get((collection, field, value)) or TYPE_RULES.get(
                ("*", field, value)
            )
            if rule:
                rules.add(rule)
            if field == "dc:type":
                dc_terms.append(value)
    if rules:
        return "normalised", tuple(sorted(rules)), None
    if not dc_terms:
        return "none", (), None
    if all(parse_value(term).placeholder for term in dc_terms):
        return "absent", (), None
    return "unreadable", (), "unmapped"


def recount(
    graph: Path, source_records: Path, raw_sample: str, samples_dir: Path
) -> dict:
    entities = {node["@id"]: node for node in graph_nodes(graph)
                if kinds(node) & {"schema:Place", "schema:Person"}}  # fmt: skip
    rows: dict[str, dict] = defaultdict(lambda: {
        "count": 0, "cells": {c: [0] * len(STATES) for c in COLUMNS},
        "producers": defaultdict(lambda: defaultdict(Counter)), "reasons": defaultdict(lambda: defaultdict(Counter)),
    })  # fmt: skip
    raws = read_sample(raw_sample, samples_dir)
    with source_records.open(encoding="utf-8") as sources:
        for node in graph_nodes(graph):
            if "schema:CreativeWork" not in kinds(node):
                continue
            source, raw = json.loads(next(sources)), next(raws)
            if not source["id"] == raw["kp_id"] == node["schema:identifier"]:
                raise SystemExit(
                    f"ERROR source order disagrees at {node['schema:identifier']}"
                )
            collection = node["schema:provider"].removeprefix("kp:collection/")
            row = rows[collection]
            row["count"] += 1
            for column, (state, producers, reason) in zip(COLUMNS, (
                date(node), place(node, entities, source, collection),
                person(node, entities, source, raw), object_type(node, collection),
            ), strict=True):  # fmt: skip
                row["cells"][column][STATES.index(state)] += 1
                row["producers"][column][state].update(producers)
                if reason:
                    row["reasons"][column][state][reason] += 1
    return rows


def compare(rows: dict, aggregate: dict) -> tuple[int, list[str]]:
    """Compare every integer of the aggregate with the recount."""
    compared, errors = 0, []
    published = {row["collectionId"]: row for row in aggregate["rows"]}
    if set(published) != set(rows):
        errors.append(f"collections differ: {sorted(set(published) ^ set(rows))}")
    for collection in sorted(set(published) & set(rows)):
        mine, theirs = rows[collection], published[collection]
        pairs = [("count", mine["count"], theirs["count"])]
        for column in COLUMNS:
            pairs += [
                (f"{column}.{s}", a, b)
                for s, a, b in zip(
                    STATES, mine["cells"][column], theirs["cells"][column], strict=True
                )
            ]
            for table in ("producers", "reasons"):
                expected = {s: dict(c) for s, c in mine[table][column].items() if c}
                got = theirs[table].get(column, {})
                for state in sorted(set(expected) | set(got)):
                    for key in sorted(
                        set(expected.get(state, {})) | set(got.get(state, {}))
                    ):
                        pairs.append(
                            (
                                f"{column}.{table}.{state}.{key}",
                                expected.get(state, {}).get(key, 0),
                                got.get(state, {}).get(key, 0),
                            )
                        )
        for name, a, b in pairs:
            compared += 1
            if a != b:
                errors.append(f"{collection} {name}: recount {a}, aggregate {b}")
    total = aggregate["total"]
    compared += 1
    if total["count"] != sum(row["count"] for row in rows.values()):
        errors.append("total count disagrees")
    for column in COLUMNS:
        for i, state in enumerate(STATES):
            compared += 1
            if total["cells"][column][i] != sum(
                row["cells"][column][i] for row in rows.values()
            ):
                errors.append(f"total {column}.{state} disagrees")
    return compared, errors


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("graph", type=Path)
    parser.add_argument("source_records", type=Path)
    parser.add_argument("raw_sample")
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--samples-dir", type=Path, default=SAMPLES_DIR)
    args = parser.parse_args(argv)
    catalog = json.loads(args.catalog.read_bytes())
    if "ledger" not in catalog:
        print("ERROR the catalogue names no provenance aggregate", file=sys.stderr)
        return 1
    aggregate = json.loads((args.catalog.parent / catalog["ledger"]).read_bytes())
    if aggregate["buildVersion"] != catalog["buildVersion"]:
        print(
            "ERROR aggregate and catalogue come from different builds", file=sys.stderr
        )
        return 1
    rows = recount(args.graph, args.source_records, args.raw_sample, args.samples_dir)
    compared, errors = compare(rows, aggregate)
    for error in errors:
        print(error)
    objects = sum(row["count"] for row in rows.values())
    print(f"{'OK' if not errors else 'DIFF'} {compared} integers compared over {objects:,} objects in "
          f"{len(rows)} collections, {len(errors)} disagreements, build {catalog['buildVersion']}")  # fmt: skip
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
