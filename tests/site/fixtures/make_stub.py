"""Build the stub graph tests/site/fixtures/graph-stub.jsonl from the Graz Museum harvest.

The stub stands in for the pipeline fixture tests/fixtures/pipeline/graph-sample.jsonl until the
operator `spacetime` delivers it. It follows knowledge/data-model.md and is marked as a stub by a
kp:StubMarker node on its first line.

Coordinates come only from Wikidata P625, fetched once by SPARQL and frozen in
wikidata-coords.json next to this script. Reruns read that cache and touch the network only with
--refresh. The enclosing places behind kp:within (Wikidata P131 with P625) are frozen the same way
in wikidata-within.json.

    python -X utf8 tests/site/fixtures/make_stub.py [--records data/graz-museum/records] [--refresh]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "site"))

CACHE = HERE / "wikidata-coords.json"
WITHIN_CACHE = HERE / "wikidata-within.json"
OUT = HERE / "graph-stub.jsonl"
SPARQL = "https://query.wikidata.org/sparql"
# Generic client name, no personal data (project privacy rule).
USER_AGENT = "crash-cube-stub/0.1 (hackathon research)"
GND_PREFIX = "https://d-nb.info/gnd/"
WD_PREFIX = "http://www.wikidata.org/entity/"
PROVIDER = "graz-museum"
RUN_ID = "kp:run/stub-string-match"

STREET_SUFFIXES = (
    "gasse",
    "straße",
    "strasse",
    "platz",
    "kai",
    "ring",
    "weg",
    "allee",
    "gürtel",
    "lände",
    "promenade",
    "steig",
    "zeile",
)
SUFFIX_GRAZ = " (Graz)"
WORD_CHAR = re.compile(r"\w")


# Stub stand-in for the pipeline's image gate (pipeline/normalise.py, preview_allowed and
# PREVIEW_RULE, provisional): the search documents give rights names, not URIs. Public Domain,
# CC0, CC BY and CC BY-SA show a preview; follow PREVIEW_RULE when the human operator decides.
_PREVIEW_OPEN = {"cc0", "public domain", "public domain mark", "pdm"}
_PREVIEW_BY = re.compile(r"^cc by(-sa)?( \d\.\d)?$")


METADATA_RIGHTS = "http://creativecommons.org/publicdomain/zero/1.0/"


def rights_uri(search: dict) -> str | None:
    """The aggregation's rights URI from a search document (edmRights, a string or a list)."""
    v = search.get("edmRights")
    v = v[0] if isinstance(v, list) and v else v
    return v if isinstance(v, str) and v else None


def preview_allowed(rights: str | None) -> bool:
    r = (rights or "").strip().lower()
    return r in _PREVIEW_OPEN or bool(_PREVIEW_BY.match(r))


def granularity(name: str) -> str:
    """Name rule for the stub: the city itself is a settlement, "Graz-X" a district, a name whose
    last word ends in a street suffix a street, anything else a building. A model would do better;
    the rule is deliberately crude and visible."""
    base = name.removesuffix(SUFFIX_GRAZ).strip()
    if base == "Graz":
        return "settlement"
    if base.startswith("Graz-"):
        return "district"
    if base.split(" ")[-1].lower().endswith(STREET_SUFFIXES):
        return "street"
    return "building"


def sparql(query: str) -> dict:
    url = SPARQL + "?" + urllib.parse.urlencode({"query": query})
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/sparql-results+json", "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def gnd_query(gnd_ids: list[str]) -> str:
    values = " ".join(f'"{g}"' for g in gnd_ids)
    return (
        "SELECT ?gnd ?item ?coord ?itemLabel WHERE { VALUES ?gnd { " + values + " } "
        "?item wdt:P227 ?gnd . ?item wdt:P625 ?coord . "
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "de". } }'
    )


GRAZ_QUERY = (
    'SELECT ?item ?coord ?itemLabel WHERE { ?item rdfs:label "Graz"@de ; wdt:P17 wd:Q40 ; '
    "wdt:P625 ?coord ; wdt:P31/wdt:P279* wd:Q515 . "
    'SERVICE wikibase:label { bd:serviceParam wikibase:language "de". } }'
)


def load_cache(gnd_ids: list[str], refresh: bool) -> dict:
    if CACHE.exists() and not refresh:
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
        missing = set(gnd_ids) - set(cache["gnd"]["ids"])
        if missing:
            sys.exit(f"cache lacks GND ids {sorted(missing)}; rerun with --refresh")
        return cache
    today = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    q1 = gnd_query(gnd_ids)
    cache = {
        "note": "Frozen Wikidata answers for the cube stub. Coordinates come only from P625 here.",
        "endpoint": SPARQL,
        "retrieved": today,
        "gnd": {
            "ids": gnd_ids,
            "query": q1,
            "bindings": sparql(q1)["results"]["bindings"],
        },
        "graz": {
            "query": GRAZ_QUERY,
            "bindings": sparql(GRAZ_QUERY)["results"]["bindings"],
        },
    }
    CACHE.write_text(
        json.dumps(cache, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return cache


def ancestor_query(items: list[str]) -> str:
    values = " ".join(f"wd:Q{qnum(i)}" for i in items)
    return (
        "SELECT ?item ?anc ?ancLabel ?coord ?p31 WHERE { VALUES ?item { "
        + values
        + " } "
        "?item wdt:P131+ ?anc . OPTIONAL { ?anc wdt:P625 ?coord } "
        "OPTIONAL { ?anc wdt:P31 ?p31 } "
        'SERVICE wikibase:label { bd:serviceParam wikibase:language "de". } }'
    )


def parent_query(nodes: list[str]) -> str:
    # A separate VALUES query, because a path pattern `?item wdt:P131* ?child . ?child wdt:P131
    # ?parent` times out on the public endpoint.
    values = " ".join(f"wd:Q{qnum(i)}" for i in nodes)
    return (
        "SELECT ?node ?parent ?country WHERE { VALUES ?node { " + values + " } "
        "OPTIONAL { ?node wdt:P131 ?parent } OPTIONAL { ?node wdt:P17 ?country } }"
    )


def load_within_cache(items: list[str], refresh: bool) -> dict:
    """Frozen P131 hierarchy above the stub places: Q1 the transitive ancestors with label,
    P625 and P31, Q2 the direct P131 parents and P17 of every item and ancestor."""
    if WITHIN_CACHE.exists() and not refresh:
        cache = json.loads(WITHIN_CACHE.read_text(encoding="utf-8"))
        if sorted(cache["items"]) != sorted(items):
            sys.exit("within cache was built for other items; rerun with --refresh")
        return cache
    today = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    q1 = ancestor_query(items)
    anc_bindings = sparql(q1)["results"]["bindings"]
    nodes = sorted(set(items) | {b["anc"]["value"] for b in anc_bindings}, key=qnum)
    q2 = parent_query(nodes)
    cache = {
        "note": (
            "Frozen Wikidata answers for kp:within in the cube stub: the P131 hierarchy above the "
            "stub places. Coordinates come only from P625 here."
        ),
        "endpoint": SPARQL,
        "retrieved": today,
        "items": items,
        "ancestors": {"query": q1, "bindings": anc_bindings},
        "parents": {"query": q2, "bindings": sparql(q2)["results"]["bindings"]},
    }
    WITHIN_CACHE.write_text(
        json.dumps(cache, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return cache


def parse_point(wkt: str) -> tuple[float, float]:
    m = re.fullmatch(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", wkt.strip())
    if not m:
        raise ValueError(f"unexpected P625 literal {wkt!r}")
    lon, lat = float(m.group(1)), float(m.group(2))
    return lat, lon


def qnum(uri: str) -> int:
    return int(uri.removeprefix(WD_PREFIX).removeprefix("Q"))


def add_within(places: dict[str, dict], graz_item: str, refresh: bool) -> list[str]:
    """Add kp:within to every stub place and Place nodes for its coordinated P131 ancestors.

    Granularity rule for an ancestor that is not already a stub place:
      - the item equal to Graz's P17 country -> country;
      - a label starting with "Graz-" or "Graz " (not Graz itself) -> district;
      - any other P131 ancestor of Graz below the country -> region;
      - anything else has no rule and gets no node.
    An ancestor gets a node only with exactly one P625 point: none means it cannot be drawn, several
    mean a line or area (as with the Mur). kp:within names the nearest ancestors along P131 that
    have a node, walking through those without one; a place whose item has no P131 in Wikidata has
    no kp:within. Returns report lines for what Wikidata did not provide."""

    def item_of(pid: str) -> str:
        return WD_PREFIX + pid.removeprefix("kp:place/wd-")

    def pid_of(item: str) -> str:
        return f"kp:place/wd-Q{qnum(item)}"

    items = sorted((item_of(p) for p in places), key=qnum)
    cache = load_within_cache(items, refresh)
    label_of: dict[str, str] = {}
    coords: dict[str, set[str]] = {}
    for b in cache["ancestors"]["bindings"]:
        a = b["anc"]["value"]
        label_of[a] = b["ancLabel"]["value"]
        coords.setdefault(a, set())
        if "coord" in b:
            coords[a].add(b["coord"]["value"])
    parents: dict[str, set[str]] = {}
    countries: set[str] = set()
    for b in cache["parents"]["bindings"]:
        node = b["node"]["value"]
        if "parent" in b:
            parents.setdefault(node, set()).add(b["parent"]["value"])
        if node == graz_item and "country" in b:
            countries.add(b["country"]["value"])
    if len(countries) != 1:
        sys.exit(f"Wikidata gives Graz {len(countries)} P17 countries, expected one")
    country = countries.pop()

    def closure(item: str) -> set[str]:
        out, todo = set(), list(parents.get(item, ()))
        while todo:
            p = todo.pop()
            if p not in out:
                out.add(p)
                todo.extend(parents.get(p, ()))
        return out

    graz_ancestors = closure(graz_item)
    report: list[str] = []
    for a in sorted(coords, key=qnum):
        if pid_of(a) in places:
            continue
        name = label_of[a]
        if a == country:
            gran = "country"
        elif a != graz_item and name.startswith(("Graz-", "Graz ")):
            gran = "district"
        elif a in graz_ancestors:
            gran = "region"
        else:
            report.append(f"no granularity rule for {a} {name!r}; no node")
            continue
        if len(coords[a]) != 1:
            report.append(f"{a} {name!r} has {len(coords[a])} P625 points; no node")
            continue
        if name == f"Q{qnum(a)}":
            report.append(f"{a} has no German label")
        lat, lon = parse_point(next(iter(coords[a])))
        places[pid_of(a)] = {
            "@id": pid_of(a),
            "@type": "schema:Place",
            "schema:name": name,
            "kp:granularity": gran,
            "schema:sameAs": [
                {
                    "@id": a,
                    "kp:origin": "authority",
                    "kp:status": "stated-by-source",
                    "kp:rule": "Wikidata P131 ancestor of a stub place",
                }
            ],
            "schema:geo": {
                "schema:latitude": lat,
                "schema:longitude": lon,
                "kp:origin": "authority",
                "prov:wasDerivedFrom": a,
            },
            "kp:humanVerified": False,
        }

    for pid, p in places.items():
        item = item_of(pid)
        nearest, todo, seen = set(), list(parents.get(item, ())), {item}
        while todo:
            a = todo.pop()
            if a in seen:
                continue
            seen.add(a)
            if pid_of(a) in places:
                nearest.add(a)
            else:
                todo.extend(parents.get(a, ()))
        if not nearest:
            if p["kp:granularity"] != "country":
                report.append(
                    f"{item} {p['schema:name']!r} has no enclosing place with a node"
                )
            continue
        # Deepest ancestor first, so the transitive walk in build_site_data takes the finest level.
        p["kp:within"] = [
            {
                "@id": pid_of(a),
                "kp:origin": "authority",
                "prov:wasDerivedFrom": item,
            }
            for a in sorted(nearest, key=lambda a: (-len(closure(a)), qnum(a)))
        ]
    return report


def year(seconds: int) -> int:
    # timedelta handles negative Unix seconds where datetime.fromtimestamp fails on Windows.
    return (datetime(1970, 1, 1, tzinfo=UTC) + timedelta(seconds=seconds)).year


def label(entity: dict) -> str:
    return entity["prefLabel"][0]["@value"]


def boilerplate_prefix(descriptions: list[str]) -> str:
    """The longest common prefix of all descriptions, cut back to its last sentence end. In the
    Graz Museum set this is the photographer sentence every record repeats."""
    prefix = descriptions[0]
    for d in descriptions[1:]:
        n = 0
        while n < min(len(prefix), len(d)) and prefix[n] == d[n]:
            n += 1
        prefix = prefix[:n]
    cut = prefix.rfind(". ")
    return prefix[: cut + 2] if cut >= 0 else ""


def find_word(text: str, needle: str, start: int) -> int:
    """First occurrence of needle at or after start that is not part of a longer word, else -1."""
    i = text.find(needle, start)
    while i >= 0:
        before = text[i - 1] if i > 0 else " "
        after = text[i + len(needle)] if i + len(needle) < len(text) else " "
        if not WORD_CHAR.match(before) and not WORD_CHAR.match(after):
            return i
        i = text.find(needle, i + 1)
    return -1


def add(stmts: list[dict], uuid: str, stmt: dict) -> None:
    stmt["@id"] = f"kp:stmt/{uuid}/{len(stmts)}"
    stmts.append(stmt)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--records", type=Path, default=REPO / "data" / "graz-museum" / "records"
    )
    ap.add_argument(
        "--refresh",
        action="store_true",
        help="query Wikidata again and rewrite the cache",
    )
    args = ap.parse_args()

    harvest = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(args.records.glob("*.json"))
    ]
    if not harvest:
        sys.exit(f"no harvest files in {args.records}")

    gnd_ids = sorted(
        {
            sub["exactMatch"].removeprefix(GND_PREFIX)
            for h in harvest
            for sub in h["object"]["metadata"]["aggregatedCHO"].get("subject", [])
            if isinstance(sub.get("exactMatch"), str)
            and sub["exactMatch"].startswith(GND_PREFIX)
        }
    )
    cache = load_cache(gnd_ids, args.refresh)

    # GND id -> (item URI, lat, lon). Several items for one GND id: lowest Q number. An item with
    # several distinct P625 points is a line or area (the river Mur carries its source and its mouth),
    # not a point place; it drops out rather than placing records at one arbitrary end.
    points: dict[str, set[str]] = {}
    for b in cache["gnd"]["bindings"]:
        points.setdefault(b["item"]["value"], set()).add(b["coord"]["value"])
    by_gnd: dict[str, tuple[str, float, float]] = {}
    for b in sorted(
        cache["gnd"]["bindings"],
        key=lambda b: (b["gnd"]["value"], qnum(b["item"]["value"])),
    ):
        if len(points[b["item"]["value"]]) > 1:
            continue
        by_gnd.setdefault(
            b["gnd"]["value"], (b["item"]["value"], *parse_point(b["coord"]["value"]))
        )
    dropped = sorted(i for i, p in points.items() if len(p) > 1)
    if dropped:
        print(f"dropped items with several P625 points: {dropped}")
    graz_rows = sorted(
        cache["graz"]["bindings"],
        key=lambda b: (qnum(b["item"]["value"]), b["coord"]["value"]),
    )
    if not graz_rows:
        sys.exit("Wikidata returned no city item labelled Graz in Austria")
    graz_item = graz_rows[0]["item"]["value"]
    graz_lat, graz_lon = parse_point(graz_rows[0]["coord"]["value"])

    places: dict[str, dict] = {}

    def place_id(item: str) -> str:
        return f"kp:place/wd-Q{qnum(item)}"

    graz_pid = place_id(graz_item)
    places[graz_pid] = {
        "@id": graz_pid,
        "@type": "schema:Place",
        "schema:name": "Graz",
        "kp:granularity": granularity("Graz"),
        "schema:sameAs": [
            {
                "@id": graz_item,
                # A link made by a matching rule carries origin rule (data-model.md, Statement).
                "kp:origin": "rule",
                "kp:status": "proposal",
                "kp:rule": "exact German label 'Graz', P17 Austria, instance of city",
            }
        ],
        "schema:geo": {
            "schema:latitude": graz_lat,
            "schema:longitude": graz_lon,
            "kp:origin": "authority",
            "prov:wasDerivedFrom": graz_item,
        },
        "kp:humanVerified": False,
    }

    descriptions = [h["search"]["description"][0] for h in harvest]
    boiler = boilerplate_prefix(descriptions)

    records: list[dict] = []
    agent_count = 0
    for h in harvest:
        s = h["search"]
        cho = h["object"]["metadata"]["aggregatedCHO"]
        uuid = s["id"]
        title = s["title"][0]
        desc = s["description"][0]
        stmts: list[dict] = []

        stated: set[str] = set()
        for sp in s["spatial"]:
            if sp == "Graz":
                add(
                    stmts,
                    uuid,
                    {
                        "kp:predicate": "kp:place",
                        "kp:object": graz_pid,
                        "kp:origin": "institution",
                        "kp:status": "stated-by-source",
                        "kp:sourceField": "spatial",
                        "kp:verbatim": sp,
                        "kp:humanVerified": False,
                    },
                )
                stated.add(graz_pid)
        for sub in cho.get("subject", []):
            gnd_uri = sub.get("exactMatch")
            if not isinstance(gnd_uri, str) or not gnd_uri.startswith(GND_PREFIX):
                continue
            hit = by_gnd.get(gnd_uri.removeprefix(GND_PREFIX))
            if hit is None:
                continue  # not a place in Wikidata (concept, person) or no coordinates
            item, lat, lon = hit
            pid = place_id(item)
            name = label(sub)
            if pid not in places:
                places[pid] = {
                    "@id": pid,
                    "@type": "schema:Place",
                    "schema:name": name,
                    "kp:granularity": granularity(name),
                    "schema:sameAs": [
                        {
                            "@id": gnd_uri,
                            "kp:origin": "institution",
                            "kp:status": "stated-by-source",
                        },
                        {
                            "@id": item,
                            "kp:origin": "authority",
                            "kp:status": "stated-by-source",
                            "kp:rule": "Wikidata P227 equals the GND id",
                        },
                    ],
                    "schema:geo": {
                        "schema:latitude": lat,
                        "schema:longitude": lon,
                        "kp:origin": "authority",
                        "prov:wasDerivedFrom": item,
                    },
                    "kp:humanVerified": False,
                }
            add(
                stmts,
                uuid,
                {
                    "kp:predicate": "kp:depictedPlace",
                    "kp:object": pid,
                    "kp:origin": "institution",
                    "kp:status": "stated-by-source",
                    "kp:sourceField": "subject",
                    "kp:verbatim": name,
                    "kp:humanVerified": False,
                },
            )
            stated.add(pid)

        records.append(
            {
                "h": h,
                "uuid": uuid,
                "title": title,
                "desc": desc,
                "stmts": stmts,
                "stated": stated,
            }
        )

    # Simulated agent statements: resolved place names found verbatim, as whole words, in the title or
    # in the record-specific part of the description, for places the record does not already state.
    names: list[tuple[str, str]] = []
    for pid, p in sorted(places.items()):
        for n in {p["schema:name"], p["schema:name"].removesuffix(SUFFIX_GRAZ)}:
            names.append((pid, n))
    names.sort(key=lambda t: (t[0], -len(t[1]), t[1]))
    for r in records:
        for field, text, start in (
            ("title", r["title"], 0),
            (
                "description",
                r["desc"],
                len(boiler) if r["desc"].startswith(boiler) else 0,
            ),
        ):
            found: set[str] = set()
            for pid, n in names:
                if pid in r["stated"] or pid in found:
                    continue
                i = find_word(text, n, start)
                if i < 0:
                    continue
                span = [i, i + len(n)]
                assert text[span[0] : span[1]] == n, (r["uuid"], field, span, n)
                found.add(pid)
                r["stmts"].append(
                    {
                        "@id": f"kp:stmt/{r['uuid']}/{len(r['stmts'])}",
                        "kp:predicate": "kp:depictedPlace",
                        "kp:object": pid,
                        "kp:origin": "llm-agent",
                        "kp:status": "proposal",
                        "kp:sourceField": field,
                        "kp:verbatim": n,
                        "kp:span": span,
                        "kp:run": RUN_ID,
                        "kp:humanVerified": False,
                    }
                )
                agent_count += 1

    # After the string matching, so ancestor names (country, region) add no simulated statements.
    for line in add_within(places, graz_item, args.refresh):
        print(line)

    # kp:producer (data-model.md, Statement): the institution for its own fields, the stand-in run
    # for the simulated agent statements.
    for r in records:
        for st in r["stmts"]:
            st["kp:producer"] = (
                RUN_ID
                if st["kp:origin"] == "llm-agent"
                else "kp:collection/graz-museum"
            )
    lines: list[dict] = [
        {
            "@id": "kp:stub",
            "@type": "kp:StubMarker",
            "kp:note": (
                "STUB, not pipeline output. Built by tests/site/fixtures/make_stub.py from the Graz Museum harvest "
                "so the cube can be developed before the pipeline fixture exists. Institution statements come from "
                "the EDM fields spatial and subject; subject places are resolved GND -> Wikidata (P227) and get "
                "coordinates from Wikidata P625 only, frozen in wikidata-coords.json. The link of 'Graz' to Wikidata "
                "was made by an exact-label rule (German label, country Austria, instance of city) and is therefore "
                "a proposal. kp:within and the enclosing places (district, region, country) follow the "
                "Wikidata P131 chain with P625 coordinates, frozen in wikidata-within.json. "
                "Statements with origin llm-agent are simulated by whole-word string matching of "
                "resolved place names (run kp:run/stub-string-match); no language model was called."
            ),
        },
        {
            "@id": f"kp:collection/{PROVIDER}",
            "@type": "schema:Collection",
            "schema:name": "Graz Museum",
        },
        {
            "@id": RUN_ID,
            "@type": "prov:Activity",
            "kp:model": "none (string-match stand-in for the LLM step, stub only)",
            "kp:promptSha256": None,
            "kp:temperature": 0,
            "kp:seed": 0,
            "prov:startedAtTime": cache["retrieved"],
            "kp:cache": None,
        },
    ]
    lines += [places[k] for k in sorted(places)]
    for r in sorted(records, key=lambda r: r["uuid"]):
        s = r["h"]["search"]
        rights = s["edmRightsName"]
        subjects = s.get("subject", [])
        content = "\n".join([r["title"], r["desc"], "|".join(subjects)])
        rec = {
            "@id": f"kp:record/{r['uuid']}",
            "@type": "schema:CreativeWork",
            "schema:identifier": r["uuid"],
            "schema:name": r["title"],
            "schema:provider": f"kp:collection/{PROVIDER}",
            "schema:url": s["isShownAt"],
            "kp:preview": s.get("previewImage") if preview_allowed(rights) else None,
            "kp:objectRights": rights,
            "kp:objectRightsUri": rights_uri(s),
            "kp:metadataRights": METADATA_RIGHTS,
            "kp:contentHash": "sha256:"
            + hashlib.sha256(content.encode("utf-8")).hexdigest(),
            "kp:retrieved": r["h"]["retrieved"],
            # All stub records are CC0, so no attribution line is needed (data-model.md, Record).
            "kp:attribution": None,
        }
        if s.get("dateMin") is not None and s.get("dateMax") is not None:
            rec["kp:timeSpan"] = {
                "kp:begin": year(s["dateMin"]),
                "kp:end": year(s["dateMax"]),
                "kp:origin": "institution",
                "kp:sourceField": "dateMin/dateMax",
            }
        rec["kp:statements"] = r["stmts"]
        # kp:placedBy stands in for the pipeline's stage 7: the finest place statement with
        # coordinates; a kp:currentPlace never places (pipeline.md). The exporter only reads it.
        order = [
            "country",
            "region",
            "settlement",
            "district",
            "street",
            "building",
            "address",
        ]
        cands = [
            (order.index(places[st["kp:object"]]["kp:granularity"]), -i, st["@id"])
            for i, st in enumerate(r["stmts"])
            if st["kp:predicate"] != "kp:currentPlace"
            and st["kp:object"] in places
            and places[st["kp:object"]].get("schema:geo")
        ]
        if cands:
            ref = max(cands)[2]
            st = next(x for x in r["stmts"] if x["@id"] == ref)
            pl = places[st["kp:object"]]
            # Stage 7 also states the placement origin (data-model.md, Record): the weakest
            # along statement, the link the coordinate derives from, and the coordinate.
            src = pl["schema:geo"].get("prov:wasDerivedFrom")
            link = next(
                (x for x in pl.get("schema:sameAs", []) if x["@id"] == src), None
            )
            strength = ["institution", "authority", "rule", "llm-agent"]
            chain = [st["kp:origin"], "authority"] + (
                [link["kp:origin"]] if link else []
            )
            rec["kp:placedBy"] = ref
            rec["kp:placementOrigin"] = max(chain, key=strength.index)
            rec["kp:placementLink"] = link["@id"] if link else src
            if rec["kp:placementOrigin"] == "rule":
                # A rule found the place in text, or only linked the source's label.
                rec["kp:placementRuleKind"] = (
                    "text" if st["kp:origin"] == "rule" else "link"
                )
        lines.append(rec)

    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        for node in lines:
            f.write(
                json.dumps(
                    node, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                )
                + "\n"
            )
    print(
        f"wrote {OUT.relative_to(REPO)}: {len(records)} records, {len(places)} places, "
        f"{agent_count} simulated agent statements; boilerplate prefix {len(boiler)} chars"
    )


if __name__ == "__main__":
    main()
