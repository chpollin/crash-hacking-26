"""Build the cube's export site/data/ from graph JSONL, per the export contract in site/DESIGN.md.

    python -X utf8 site/build_site_data.py [GRAPH] [--out site/data] [--bin-years 10] [--detail-packs]

GRAPH is a .jsonl file or a directory of .jsonl/.jsonld shards (one JSON-LD node per line);
default is the stub tests/site/fixtures/graph-stub.jsonl. The input is read twice: pass one keeps
the small nodes (places, collections, stub marker), pass two streams the records. Bin records are
spooled to disk in batches, so memory holds the bin dict and one batch, not the holding.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from build_detail_packs import write_detail_packs

REPO = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = REPO / "tests" / "site" / "fixtures" / "graph-stub.jsonl"
DEFAULT_OUT = REPO / "site" / "data"

ACKNOWLEDGEMENT = (
    "The computational results have been achieved using the Digital Humanities "
    "Infrastructure Austria (DHinfra.at)."
)
ATTRIBUTION = "Metadata from Kulturpool (CC0) and the holding institutions"
KP_OBJECT = "https://kulturpool.at/objekte/"

GRANULARITY = [
    "country",
    "region",
    "settlement",
    "district",
    "street",
    "building",
    "address",
]
# Order of `o`: the placement origins, with `rule` split by kp:placementRuleKind into a link a
# rule made (on by default) and a place a rule found in text (off), decision PRINCIPLES-01.
ORIGINS = ["institution", "authority", "llm-agent", "rule-link", "rule-text"]
RULE_KINDS = ("link", "text")
# Rights URIs whose licence forbids derivatives: such an image is shown as delivered, never
# cropped or overlaid (plan.md, Material).
_NO_DERIVATIVES = re.compile(r"creativecommons\.org/licenses/[a-z-]*nd[a-z-]*/")
_CC_LICENCE = re.compile(r"creativecommons\.org/licenses/")
# Every record carries its source and rights (data-model.md, Record; plan.md, Material).
REQUIRED = ("schema:url", "schema:provider", "kp:objectRightsUri", "kp:metadataRights")
# Strength, strongest first, to check the graph's kp:placementOrigin against its statement;
# stage 7 computes it as the weakest along statement, place link and coordinate.
STRENGTH = ["institution", "authority", "rule", "llm-agent"]
# A place the record is kept at never positions it (pipeline.md; REVIEW-02).
NEVER_PLACES = "kp:currentPlace"
ROLES = [
    "kp:depictedPlace",
    "kp:creationPlace",
    "kp:currentPlace",
    "kp:place",
    "kp:publicationPlace",  # appended (DECISIONS-02), so earlier positions keep their meaning
]  # order of `r`
SPOOL_BATCH = 50_000


class Refused(Exception):
    """Input violates the data model at the trust boundary; the build stops."""


def input_files(path: Path) -> list[Path]:
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix in (".jsonl", ".jsonld"))
        if not files:
            raise Refused(f"no .jsonl/.jsonld shards in {path}")
        return files
    if not path.is_file():
        raise Refused(f"input not found: {path}")
    return [path]


def nodes(files: list[Path]) -> Iterator[dict]:
    for f in files:
        with f.open(encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                if line.strip():
                    try:
                        yield json.loads(line)
                    except json.JSONDecodeError as e:
                        raise Refused(f"{f}:{n}: not JSON ({e})") from None


def types(node: dict) -> set[str]:
    t = node.get("@type", [])
    return {t} if isinstance(t, str) else set(t)


def key_of(place_id: str) -> str:
    """Filesystem-safe place key from kp:place/<id>."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", place_id.removeprefix("kp:place/"))


def object_type_fields(node: dict) -> dict:
    """Keep source labels verbatim and count repeated labels only once per object."""
    if "kp:edmType" not in node and "kp:dcType" not in node:
        return {}
    edm = node.get("kp:edmType")
    dc = node.get("kp:dcType", [])
    if (edm is not None and (not isinstance(edm, str) or not edm.strip())) or (
        not isinstance(dc, list)
        or any(not isinstance(label, str) or not label.strip() for label in dc)
    ):
        raise Refused(f"{node['@id']}: malformed institution object types")
    return {"edmType": edm, "dcTypes": list(dict.fromkeys(dc))}


def bin_id(place_key: str, y0: int) -> str:
    return f"{place_key}-{y0}" if y0 >= 0 else f"{place_key}-m{-y0}"


def norm_uri(uri: str) -> str:
    """GeoNames URIs occur with and without the trailing slash; compare them without it."""
    return uri.rstrip("/")


def load_context(files: list[Path]) -> tuple[dict, dict, dict, bool]:
    places: dict[str, dict] = {}
    collections: dict[str, str] = {}
    models: dict[str, str] = {}
    stub = False
    for node in nodes(files):
        t = types(node)
        if "schema:Place" in t:
            geo = node.get("schema:geo")
            if geo is not None:
                if geo.get("kp:origin") != "authority":
                    raise Refused(
                        f"place {node.get('@id')}: schema:geo origin is "
                        f"{geo.get('kp:origin')!r}, must be 'authority'"
                    )
                if (
                    geo.get("schema:latitude") is None
                    or geo.get("schema:longitude") is None
                ):
                    geo = None
            gran = node.get("kp:granularity")
            # A place without coordinates is never drawn, so an unknown granularity is harmless
            # there (the S1 graph has such labels); a drawable place must state it.
            if gran not in GRANULARITY and not (gran is None and geo is None):
                raise Refused(f"place {node.get('@id')}: unknown granularity {gran!r}")
            same = node.get("schema:sameAs") or []
            same_link = next(
                (s for s in same if s.get("kp:origin") == "authority"),
                same[0] if same else None,
            )
            same_uri = same_link["@id"] if same_link else None
            places[node["@id"]] = {
                "name": node.get("schema:name"),
                "granularity": gran,
                "lat": geo["schema:latitude"] if geo else None,
                "lon": geo["schema:longitude"] if geo else None,
                "sameAs": same_uri,
                # A link made by a rule (e.g. exact label) stays a proposal; the panel says so.
                # For a place with placed records, the build replaces these four with the link
                # most of its records were placed by.
                "sameAsStatus": same_link.get("kp:status") if same_link else None,
                "sameAsOrigin": same_link.get("kp:origin") if same_link else None,
                "sameAsProducer": same_link.get("kp:producer") if same_link else None,
                "geoFrom": geo.get("prov:wasDerivedFrom") if geo else None,
                # Each link by its normalised URI, to resolve the record's kp:placementLink to
                # the sameAs statement that made it (origin, status, producer).
                "_links": {
                    norm_uri(x["@id"]): {
                        "uri": x["@id"],
                        "origin": x.get("kp:origin"),
                        "status": x.get("kp:status"),
                        "producer": x.get("kp:producer"),
                    }
                    for x in same
                    if x.get("@id")
                },
                # Enclosing places (kp:within, data-model.md), for semantic zoom.
                "_within": [
                    w["@id"] for w in node.get("kp:within") or [] if w.get("@id")
                ],
            }
        elif "schema:Collection" in t:
            collections[node["@id"]] = node.get("schema:name")
        elif "prov:Activity" in t and node.get("kp:model"):
            models[node["@id"]] = node["kp:model"]
        elif "kp:StubMarker" in t:
            stub = True
    resolve_within(places)
    return places, collections, models, stub


def resolve_within(places: dict) -> None:
    """Give every place the chain of its enclosing places that have coordinates, nearest first,
    following kp:within transitively (first parent at each step; cycles stop the walk). A place
    without kp:within aggregates only to itself; the site then keeps it as its own mark."""
    for pid, p in places.items():
        chain, seen, cur = [], {pid}, pid
        while True:
            parents = [
                w for w in places.get(cur, {}).get("_within", []) if w not in seen
            ]
            if not parents:
                break
            cur = parents[0]
            seen.add(cur)
            if places.get(cur, {}).get("lat") is not None:
                chain.append(cur)
        p["within"] = chain


def place_statements(record: dict) -> Iterator[dict]:
    for s in record.get("kp:statements", []):
        if not isinstance(s, dict):
            raise Refused(
                f"{record.get('@id')}: statements must be embedded objects, got {s!r}"
            )
        if s.get("kp:predicate") not in ROLES:
            continue
        if s.get("kp:origin") not in STRENGTH:
            raise Refused(f"{s.get('@id')}: unknown origin {s.get('kp:origin')!r}")
        if s["kp:origin"] == "llm-agent" and (
            not s.get("kp:span") or not s.get("kp:run")
        ):
            raise Refused(
                f"{s.get('@id')}: llm-agent place statement without kp:span and kp:run"
            )
        yield s


def placed_by(record: dict, places: dict) -> dict | None:
    """The statement the graph names in kp:placedBy; the exporter never chooses a placement
    itself (pipeline.md, stage 7). Every place statement is validated on the way. A record
    without kp:placedBy is unplaced."""
    stmts = {s.get("@id"): s for s in place_statements(record)}
    ref = record.get("kp:placedBy")
    if not ref:
        return None
    s = stmts.get(ref)
    if s is None:
        raise Refused(
            f"{record.get('@id')}: kp:placedBy {ref} is not a place statement"
        )
    if s["kp:predicate"] == NEVER_PLACES:
        raise Refused(f"{record.get('@id')}: kp:placedBy {ref} is a kp:currentPlace")
    p = places.get(s.get("kp:object"))
    if p is None or p["lat"] is None:
        raise Refused(
            f"{record.get('@id')}: kp:placedBy {ref} has no place with coordinates"
        )
    return s


def placement_origin(record: dict, stmt: dict, place: dict) -> tuple[str, dict]:
    """(origin, link) of a placement as the graph states them; the placing statement's own
    reconciliation takes precedence over the shared place's entry for that URI. Stage 7 computes
    kp:placementOrigin, the weakest along statement, place link and coordinate (data-model.md,
    Record); the exporter reads it and never recomputes it (CURATE-02). It refuses a placement
    without it, with an unknown value, or one stronger than its own statement, which no weakest
    link can be, and one whose kp:placementLink is not among its place's sameAs links."""
    rid = record.get("@id")
    origin = record.get("kp:placementOrigin")
    if origin is None:
        raise Refused(f"{rid}: kp:placedBy without kp:placementOrigin")
    if origin not in STRENGTH:
        raise Refused(f"{rid}: unknown kp:placementOrigin {origin!r}")
    if STRENGTH.index(origin) < STRENGTH.index(stmt["kp:origin"]):
        raise Refused(
            f"{rid}: kp:placementOrigin {origin!r} is stronger than its statement "
            f"({stmt['kp:origin']!r})"
        )
    uri = record.get("kp:placementLink")
    link = place["_links"].get(norm_uri(uri)) if uri else None
    if link is None:
        raise Refused(
            f"{rid}: kp:placementLink {uri!r} is not a sameAs link of its place "
            f"{stmt.get('kp:object')}"
        )
    own = stmt.get("kp:reconciliationLink")
    if own is not None:
        if not isinstance(own, dict) or not isinstance(own.get("@id"), str) or norm_uri(own["@id"]) != norm_uri(uri):
            raise Refused(f"{rid}: kp:reconciliationLink does not match kp:placementLink {uri!r}")
        link = {
            "uri": own["@id"],
            "origin": own.get("kp:origin"),
            "status": own.get("kp:status"),
            "producer": own.get("kp:producer"),
        }
        if (
            (link["origin"], link["status"]) not in (("institution", "stated-by-source"), ("rule", "proposal"))
            or not isinstance(link["producer"], str)
            or not link["producer"]
        ):
            raise Refused(f"{rid}: invalid kp:reconciliationLink provenance")
        if STRENGTH.index(origin) < STRENGTH.index(link["origin"]):
            raise Refused(f"{rid}: kp:placementOrigin is stronger than its kp:reconciliationLink")
    return origin, link


def origin_slot(record: dict, origin: str) -> str:
    """The `o` slot of a placement: its origin, or for origin rule the graph's
    kp:placementRuleKind (data-model.md, Record), which the exporter reads and never derives."""
    if origin != "rule":
        return origin
    kind = record.get("kp:placementRuleKind")
    if kind not in RULE_KINDS:
        raise Refused(
            f"{record.get('@id')}: rule placement without a valid kp:placementRuleKind "
            f"({kind!r})"
        )
    return f"rule-{kind}"


def check_source(record: dict) -> None:
    """Refuse a record without its source link, provider, rights or, for a CC-licensed image,
    its attribution line: every data point is licensed and linked to its source."""
    rid = record.get("@id")
    missing = [k for k in REQUIRED if not record.get(k)]
    if missing:
        raise Refused(f"{rid}: missing {', '.join(missing)}")
    if (
        record.get("kp:preview")
        and _CC_LICENCE.search(record["kp:objectRightsUri"])
        and not record.get("kp:attribution")
    ):
        raise Refused(f"{rid}: CC-licensed image without kp:attribution")


def finer_proposal(record: dict, places: dict, stmt: dict) -> dict | None:
    """The finest llm-agent statement with coordinates that is finer than the drawn place: the
    site draws it as a hollow ring beside the record's mark, so a refinement stays visible
    without moving the record."""
    base = GRANULARITY.index(places[stmt["kp:object"]]["granularity"])
    best, best_g = None, base
    for s in place_statements(record):
        if s is stmt or s["kp:origin"] != "llm-agent":
            continue
        p = places.get(s.get("kp:object"))
        if p is None or p["lat"] is None:
            continue
        g = GRANULARITY.index(p["granularity"])
        if g > best_g:
            best, best_g = s, g
    return best


def llm_evidence(statement: dict, models: dict[str, str]) -> dict:
    """The record-local evidence and model attribution of a proposal in the graph."""
    run = statement.get("kp:run")
    return {
        "sourceField": statement.get("kp:sourceField"),
        "verbatim": statement.get("kp:verbatim", statement.get("kp:original")),
        "span": statement.get("kp:span"),
        "run": run,
        "model": models.get(run),
        "producer": statement.get("kp:producer"),
        "status": statement.get("kp:status", "proposal"),
        "humanVerified": bool(statement.get("kp:humanVerified")),
        "concerns": statement.get("kp:concerns"),
    }


def placement_detail(
    stmt: dict, pkey: str, origin: str, slot: str, link: dict, models: dict
) -> dict:
    """Record-local placement provenance shared by the geographic and Explore exports."""
    return {
        "place": pkey,
        "predicate": stmt["kp:predicate"],
        "origin": origin,
        "statementOrigin": stmt["kp:origin"],
        "originKey": slot,
        "linkOrigin": link["origin"],
        "link": link,
        "coordinateBridge": (stmt.get("kp:reconciliationLink") or {}).get("kp:coordinateBridge"),
        "status": stmt.get("kp:status"),
        "sourceField": stmt.get("kp:sourceField"),
        "verbatim": stmt.get("kp:verbatim"),
        "span": stmt.get("kp:span"),
        "run": stmt.get("kp:run"),
        "producer": stmt.get("kp:producer"),
        "humanVerified": bool(stmt.get("kp:humanVerified")),
        **(
            {
                "model": models.get(stmt.get("kp:run")),
                "concerns": stmt.get("kp:concerns"),
                "linkScope": "record" if stmt.get("kp:reconciliationLink") else "place",
            }
            if stmt["kp:origin"] == "llm-agent"
            else {}
        ),
    }


def build(graph: Path, out: Path, bin_years: int, *, detail_packs: bool = False) -> dict:
    files = input_files(graph)
    places, collections, models, stub = load_context(files)

    bins: dict[str, dict] = {}
    providers: dict[str, dict] = {}
    unplaced_by: dict[str, dict] = {}
    origins = [0] * len(ORIGINS)
    # Records per preview URL over all records: records sharing one image count singly and are
    # marked (PRINCIPLES-01).
    images: dict[str, int] = defaultdict(int)
    # Places of the "Nur Ort" part (placed, undated) with counts per provider, for its list.
    place_only: dict[str, dict] = {}
    roles = [0] * len(ROLES)
    total = placed = undated = 0
    # Four disjoint parts of all records (yardstick rule 38): drawn place and date, date only,
    # place only, neither; they sum to `records`.
    composition = {"placeDate": 0, "dateOnly": 0, "placeOnly": 0, "neither": 0}
    proposals: dict[tuple[str, int], int] = defaultdict(int)
    # Placement links per place and their producers over all placed records: a place is linked
    # in the drawer head by the link its records use, not by the first one it lists.
    place_links: dict[str, Counter] = defaultdict(Counter)
    links_by_key: dict[tuple, dict] = {}
    link_producers: dict[str, int] = defaultdict(int)
    proposal_pids: set[str] = set()
    years: list[int] = []

    spool_dir = Path(tempfile.mkdtemp(prefix="cube-spool-"))
    buffer: dict[str, list[str]] = defaultdict(list)
    buffered = 0

    def flush() -> None:
        nonlocal buffered
        for bid, lines in buffer.items():
            with (spool_dir / f"{bid}.jsonl").open("a", encoding="utf-8") as fh:
                fh.write("".join(lines))
        buffer.clear()
        buffered = 0

    try:
        for node in nodes(files):
            if "schema:CreativeWork" not in types(node):
                continue
            total += 1
            check_source(node)
            type_fields = object_type_fields(node)
            if node.get("kp:preview"):
                images[node["kp:preview"]] += 1
            uuid = node["schema:identifier"]
            coll = node.get("schema:provider", "")
            slug = coll.removeprefix("kp:collection/") or "unknown"
            prov = providers.setdefault(
                slug, {"name": collections.get(coll) or slug, "records": 0, "placed": 0}
            )
            prov["records"] += 1

            stmt = placed_by(node, places)
            # Origin and slot are read and checked for every placed record, dated or not.
            if stmt is not None:
                origin, link = placement_origin(node, stmt, places[stmt["kp:object"]])
                slot = origin_slot(node, origin)
                key = (norm_uri(link["uri"]), link["origin"], link["producer"], link["status"])
                place_links[stmt["kp:object"]][key] += 1
                links_by_key[key] = link
                link_producers[link["producer"] or "unknown"] += 1
            span = node.get("kp:timeSpan") or {}
            y = span.get("kp:begin")
            if y is None:
                undated += 1
            if stmt is not None and y is not None:
                composition["placeDate"] += 1
            elif y is not None:
                composition["dateOnly"] += 1
            elif stmt is not None:
                composition["placeOnly"] += 1
            else:
                composition["neither"] += 1
            if stmt is None or y is None:
                # n = dated without place (years) + placed but undated (placeOnly) + neither;
                # placeOnly is kept apart so no record counts in two composition parts.
                ub = unplaced_by.setdefault(slug, {"n": 0, "years": {}, "placeOnly": 0})
                ub["n"] += 1
                if y is not None:
                    ub["years"][str(y)] = ub["years"].get(str(y), 0) + 1
                elif stmt is not None:
                    ub["placeOnly"] += 1
                    # Counted by provider, origin slot and role, so the page filters the
                    # "Nur Ort" part like the records on the map.
                    cell = (
                        slug,
                        ORIGINS.index(slot),
                        ROLES.index(stmt["kp:predicate"]),
                    )
                    po = place_only.setdefault(stmt["kp:object"], defaultdict(int))
                    po[cell] += 1
                continue

            placed += 1
            prov["placed"] += 1
            years.append(y)
            pkey = key_of(stmt["kp:object"])
            y0 = (y // bin_years) * bin_years
            bid = bin_id(pkey, y0)
            b = bins.setdefault(
                bid,
                {
                    "id": bid,
                    "place": pkey,
                    "y0": y0,
                    "y1": y0 + bin_years - 1,
                    "n": 0,
                    "o": [0] * len(ORIGINS),
                    "r": [0] * len(ROLES),
                    "prov": {},
                    "_cells": defaultdict(int),
                    "_pid": stmt["kp:object"],
                },
            )
            oi = ORIGINS.index(slot)
            ri = ROLES.index(stmt["kp:predicate"])
            b["n"] += 1
            b["o"][oi] += 1
            b["r"][ri] += 1
            b["prov"][slug] = b["prov"].get(slug, 0) + 1
            # The joint cell (origin, role, provider, year, human-verified): the page counts
            # every filter exactly from these, without the record files.
            b["_cells"][(oi, ri, slug, y, int(bool(stmt.get("kp:humanVerified"))))] += 1
            origins[oi] += 1
            roles[ri] += 1

            prop = finer_proposal(node, places, stmt)
            if prop is not None:
                proposals[(key_of(prop["kp:object"]), y0)] += 1
                proposal_pids.add(prop["kp:object"])
            rights = node.get("kp:objectRights")
            time_evidence = [
                {
                    **llm_evidence(s, models),
                    "primary": s == span,
                    "role": s.get("kp:timeRole"),
                }
                for s in node.get("kp:timeSpans", [])
                if s.get("kp:origin") == "llm-agent"
            ]
            rec = {
                "id": uuid,
                "title": node.get("schema:name"),
                **type_fields,
                "provider": slug,
                "providerName": prov["name"],
                "url": node.get("schema:url"),
                "kp": KP_OBJECT + uuid,
                # The image rule has one gate, pipeline/normalise.py (provisional, open with the
                # human operator): the graph fills kp:preview only where the rights allow it.
                "preview": node.get("kp:preview"),
                "rights": rights,
                "rightsUri": node["kp:objectRightsUri"],
                "metadataRights": node["kp:metadataRights"],
                "noDerivatives": bool(
                    _NO_DERIVATIVES.search(node["kp:objectRightsUri"])
                ),
                "attribution": node.get("kp:attribution"),
                "retrieved": node.get("kp:retrieved"),
                "begin": span.get("kp:begin"),
                "end": span.get("kp:end"),
                "timeOrigin": span.get("kp:origin"),
                "timeField": span.get("kp:sourceField"),
                # The date as the source writes it (FR-05), beside the normalised years.
                "timeOriginal": span.get("kp:original"),
                **({"timeEvidence": time_evidence} if time_evidence else {}),
                "y": y,
                "placement": placement_detail(stmt, pkey, origin, slot, link, models),
                "proposal": None
                if prop is None
                else {
                    "place": key_of(prop["kp:object"]),
                    **llm_evidence(prop, models),
                },
                # The record's other place statements, so a finer LLM proposal never hides
                # the institution's own place (independent check of CUBE-01, 2026-11-30).
                "also": [
                    {
                        "place": key_of(o["kp:object"]),
                        "name": (places.get(o["kp:object"]) or {}).get("name"),
                        "origin": o["kp:origin"],
                        "status": o.get("kp:status"),
                        "sourceField": o.get("kp:sourceField"),
                        "verbatim": o.get("kp:verbatim"),
                        **(
                            llm_evidence(o, models) if o["kp:origin"] == "llm-agent" else {}
                        ),
                    }
                    for o in place_statements(node)
                    if o is not stmt
                ],
            }
            buffer[bid].append(
                json.dumps(
                    rec, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                )
                + "\n"
            )
            buffered += 1
            if buffered >= SPOOL_BATCH:
                flush()
        flush()

        out.mkdir(parents=True, exist_ok=True)
        # Older builds wrote a showcase; the site no longer reads it.
        (out / "showcase.json").unlink(missing_ok=True)
        bins_dir = out / "bins"
        if bins_dir.exists():
            for old in bins_dir.glob("*.json"):  # stale bins of an earlier build
                old.unlink()
        bins_dir.mkdir(exist_ok=True)
        for bid in sorted(bins):
            recs = [
                json.loads(line)
                for line in (spool_dir / f"{bid}.jsonl").open(encoding="utf-8")
            ]
            recs.sort(key=lambda r: (r["y"], r["id"]))
            for r in recs:
                shared = images.get(r["preview"], 0) if r["preview"] else 0
                r["sharedImage"] = shared if shared > 1 else None
            (bins_dir / f"{bid}.json").write_text(
                json.dumps(
                    {"bin": bid, "records": recs},
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ),
                encoding="utf-8",
            )
    finally:
        shutil.rmtree(spool_dir, ignore_errors=True)

    provider_order = sorted(providers)
    prov_index = {s: i for i, s in enumerate(provider_order)}
    for b in bins.values():
        b["cells"] = [
            [o, r, prov_index[s], y, v, n]
            for (o, r, s, y, v), n in sorted(
                b.pop("_cells").items(),
                key=lambda kv: (kv[0][3], kv[0][0], kv[0][1], kv[0][2], kv[0][4]),
            )
        ]
    for pid, counts in place_links.items():
        # The link most of the place's records use, ties by URI and provenance.
        key = min(counts, key=lambda k: (-counts[k], tuple(value or "" for value in k)))
        link = links_by_key[key]
        places[pid]["sameAs"] = link["uri"]
        places[pid]["sameAsStatus"] = link["status"]
        places[pid]["sameAsOrigin"] = link["origin"]
        places[pid]["sameAsProducer"] = link["producer"]
    used = {b["_pid"] for b in bins.values()} | proposal_pids | set(place_only)
    used |= {w for pid in list(used) for w in places[pid]["within"]}
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    generated = (
        datetime.fromtimestamp(int(epoch), UTC) if epoch else datetime.now(UTC)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        source = graph.resolve().relative_to(REPO).as_posix()
    except ValueError:
        source = graph.as_posix()
    result = {
        "meta": {
            "generated": generated,
            "source": source,
            "stub": stub,
            "binYears": bin_years,
            "records": total,
            "placed": placed,
            "unplaced": total - placed,
            "undated": undated,
            "placementRule": "kp:placedBy",
            "composition": composition,
            "years": [min(years), max(years)] if years else None,
            "origins": dict(zip(ORIGINS, origins, strict=True)),
            # The "Nur Ort" part (placed, undated) by place, largest first: `n` and `cells` of
            # [provider slug, `o` index, `r` index, count], so it follows every filter.
            "placeOnlyPlaces": [
                {
                    "place": key_of(pid),
                    "n": sum(cells.values()),
                    "cells": [[s, o, r, n] for (s, o, r), n in sorted(cells.items())],
                }
                for pid, cells in sorted(
                    place_only.items(), key=lambda kv: (-sum(kv[1].values()), kv[0])
                )
            ],
            "roles": roles,
            "originOrder": ORIGINS,
            "roleOrder": [
                "depicted",
                "creation",
                "current",
                "unassigned",
                "publication",
            ],
            "providers": providers,
            # Order of the provider index in a bin's `cells`.
            "providerOrder": provider_order,
            # Producers of the placement links over all placed records.
            "linkProducers": dict(sorted(link_producers.items())),
            "unplacedBy": unplaced_by,
            "acknowledgement": ACKNOWLEDGEMENT,
            "attribution": ATTRIBUTION,
        },
        "places": {
            key_of(pid): {
                **{
                    k: places[pid][k]
                    for k in (
                        "name",
                        "granularity",
                        "lat",
                        "lon",
                        "sameAs",
                        "sameAsStatus",
                        "geoFrom",
                    )
                },
                "sameAsOrigin": places[pid]["sameAsOrigin"],
                "sameAsProducer": places[pid]["sameAsProducer"],
                "within": [key_of(w) for w in places[pid]["within"]],
            }
            for pid in sorted(used)
        },
        # Finer LLM proposals of placed records, per place and bin start: hollow rings.
        "proposals": [
            {"place": pk, "y0": y0, "n": n} for (pk, y0), n in sorted(proposals.items())
        ],
        "bins": [
            {k: v for k, v in bins[bid].items() if k != "_pid"} for bid in sorted(bins)
        ],
    }
    if detail_packs and (manifest := write_detail_packs(out, result)):
        result["meta"]["detailPacks"] = manifest
    (out / "bins.json").write_text(
        json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        encoding="utf-8",
    )
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("graph", nargs="?", type=Path, default=None)
    # knowledge/pipeline.md calls the builder with --graph data/graph/<sample>; summary.json in that
    # directory is not a shard and is skipped by input_files.
    ap.add_argument("--graph", dest="graph_opt", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--bin-years", type=int, default=10)
    ap.add_argument("--detail-packs", action="store_true", help="write optional batches of existing bin details")
    args = ap.parse_args(argv)
    if args.bin_years < 1:
        ap.error("--bin-years must be at least 1")
    try:
        result = build(
            args.graph_opt or args.graph or DEFAULT_INPUT,
            args.out,
            args.bin_years,
            detail_packs=args.detail_packs,
        )
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    m = result["meta"]
    print(
        f"{m['records']} records, {m['placed']} placed, {m['unplaced']} unplaced ({m['undated']} undated), "
        f"{len(result['bins'])} bins at {len(result['places'])} places; origins {m['origins']}; "
        f"roles {m['roles']}; rule={m['placementRule']}; composition {m['composition']}; "
        f"proposal rings {len(result['proposals'])}; stub={m['stub']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
