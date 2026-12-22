"""Reconciliation test: how far do the most frequent place labels of S3 reach in GND, Wikidata and GeoNames?

A research measurement, not a pipeline stage. It counts every place value of
`spatial` in the S3 sample (`currentLocation` and `coverage` separately),
cleans the labels, takes the most frequent ones until they cover about 90 %
of the non-placeholder `spatial` values, and looks each label up:

- lobid-GND: one search per label on the keyword fields, preferredName or
  variantName equal to the label, or preferredName "<label> (<qualifier>)",
  the GND form that separates places of the same name. Qualifiers that only
  cut a sub-area or surrounding region out of a place ("(Region, Süd)",
  "(Nordost)", "(Niederösterreich, Region)") are dropped as sub-area records.
  Vienna district labels of the Wien Museum are searched in their GND variant
  form (query_forms).
- Wikidata: `wbsearchentities` (language de, first 20 hits), then one SPARQL
  query per batch of labels for the hits whose label, alias or matched text
  equals the label. A candidate counts when its de/mul/en label or a de/en
  alias equals the label and it has P625 and P31 (en is needed: "Baden bei
  Wien" carries "Baden" only as its English label).
- GeoNames: per-id `about.rdf` only, for the GeoNames id (P1566) of a unique
  Wikidata candidate. The GeoNames search API needs an account and is not
  tested.

Ambiguous labels (more than one candidate) are put to a deterministic rule:
the candidate inside the provider's federal state (GND geographicAreaCode
XA-AT-<n>, Wikidata P131* to the state item), then inside Austria. The
provider-to-state table is PROVIDER_STATE.

Coordinates come only from the authority records (GND hasGeometry, Wikidata
P625, GeoNames wgs84). No model is called. Every raw response is frozen under
`data/spacetime/recontest/cache/` with url, retrieval time and body;
`--offline` reads only that cache, so a rerun needs no network and writes the
same bytes. Requests are sequential, at most five per second (one per second
for SPARQL), with timeouts and backoff, stdlib urllib.

Outputs in `data/spacetime/recontest/`: `labels.jsonl`, `summary.json`,
`report.md`.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from pipeline._common import write_atomic

REPO = Path(__file__).resolve().parent.parent
S3_DIR = REPO / "data" / "samples" / "S3"
OUT = REPO / "data" / "spacetime" / "recontest"
USER_AGENT = "crash-hacking-26-pipeline/0.1"
EXTENT = {"lat": (34.0, 72.0), "lon": (-25.0, 45.0)}
TARGET_COVERAGE = 0.90
REQUEST_BUDGET = 4000
SAME_PLACE_KM = 5.0
SPARQL_BATCH = 25
GND_AREA = "https://d-nb.info/standards/vocab/gnd/geographic-area-code#"

# Austrian federal states: GND geographicAreaCode suffix and Wikidata item.
STATES = {
    "Burgenland": ("XA-AT-1", "Q43210"),
    "Kärnten": ("XA-AT-2", "Q37985"),
    "Niederösterreich": ("XA-AT-3", "Q42497"),
    "Oberösterreich": ("XA-AT-4", "Q41967"),
    "Salzburg": ("XA-AT-5", "Q43325"),
    "Steiermark": ("XA-AT-6", "Q41358"),
    "Tirol": ("XA-AT-7", "Q42880"),
    "Vorarlberg": ("XA-AT-8", "Q38981"),
    "Wien": ("XA-AT-9", "Q1741"),
}
WD_AUSTRIA = "Q40"

# Seat of each provider with place values in S3, from the provider name or its
# public address (holding-place museums by their village). READ-COOP sits in
# Innsbruck although its cadastral sheets map Vorarlberg; the rule uses the
# seat on purpose, the label itself names the state.
PROVIDER_STATE = {
    "Wienbibliothek im Rathaus": "Wien",
    "Wien Museum": "Wien",
    "Volkskundemuseum Wien": "Wien",
    "READ-COOP SCE": "Tirol",
    "WIFAR - Wiener Filmarchiv der Arbeiterbewegung": "Wien",
    "Kunstsammlungen der Akademie der bildenden Künste Wien": "Wien",
    "Richard Simoncic-Museum": "Niederösterreich",
    "Internationale Gustav Mahler Gesellschaft": "Wien",
    "Österreichische Galerie Belvedere": "Wien",
    "Schaubetrieb Ofenkachelmanufaktur Erndt": "Niederösterreich",
    "Graz Museum": "Steiermark",
    "Künstlerhaus-Archiv, Wien": "Wien",
    "Museum Kaumberg": "Niederösterreich",
    "Österreichische Nationalbibliothek": "Wien",
    "museumOrth": "Niederösterreich",
    "Österreichische Gesellschaft für Mittelalter- und Neuzeitarchäologie": "Wien",
    "Franziskanerkloster Graz": "Steiermark",
    "Otto Berger Heimatmuseum": "Niederösterreich",
    "Jüdisches Museum der Stadt Wien GmbH": "Wien",
    "Fahrradmuseum Ybbs": "Niederösterreich",
    "Austrian Centre for Digital Humanities": "Wien",
    "Musealverein Waidhofen/Ybbs": "Niederösterreich",
    "Museum Lilienfeld": "Niederösterreich",
    "Sigmund Freud Museum, Dokumentarchiv": "Wien",
    "MAK - Museum für angewandte Kunst, Wien": "Wien",
    "Salzburg Museum": "Salzburg",
    "Keltenmuseum Hallein": "Salzburg",
}

ROLE_PREFIX = re.compile(
    r"^(?:Dargestellter Ort|Herstellungsort|depicted site|place of manufacture)\s*:\s*",
    re.IGNORECASE,
)
# Compared after removing spaces, dots, brackets and question marks, casefolded.
PLACEHOLDERS = frozenset(
    {"", "oo", "sl", "ohneort", "unbekannt", "unknown", "ortunbekannt", "sineloco", "nn", "ka", "unbekannterort"}
)
DATE_LIKE = re.compile(r"^[\d\s\-–/.,?()]+$|^\d{1,2}\.\s*(?:Jh|Jahrhundert)", re.IGNORECASE)
SUBAREA_QUALIFIER = re.compile(
    r"^(?:Region(?:,\s*.+)?|(?:Nord|Süd)?(?:ost|west)?|Nord|Süd|Ost|West|Mitte|Zentrum)$",
    re.IGNORECASE,
)


def text_of(value: object) -> str | None:
    """Plain text of a string or an {"@value"} dict."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("@value"), str):
        return value["@value"]
    return None


def provider_name(content: dict) -> str:
    raw = content.get("dataProvider")
    return text_of(raw) or (text_of(raw[0]) if isinstance(raw, list) and raw else None) or "?"


def entity_label(entity: dict) -> str | None:
    """German prefLabel of an entity, else its first label."""
    labels = entity.get("prefLabel")
    labels = labels if isinstance(labels, list) else [labels]
    texts = [(item.get("@language") if isinstance(item, dict) else None, text_of(item)) for item in labels]
    texts = [(lang, text) for lang, text in texts if text]
    for lang, text in texts:
        if lang == "de":
            return text
    return texts[0][1] if texts else None


def field_values(raw: object) -> list[tuple[str, bool]]:
    """(text, has_authority_uri) per value; English literals dropped where German ones exist."""
    items = raw if isinstance(raw, list) else [raw]
    has_de = any(isinstance(item, dict) and item.get("@language") == "de" for item in items)
    out = []
    for item in items:
        if isinstance(item, dict) and "@value" in item:
            if has_de and item.get("@language") not in ("de", None):
                continue
            out.append((item["@value"], False))
        elif isinstance(item, dict):
            if item.get("type") == "TimeSpan":
                continue
            label = entity_label(item)
            ids = [item.get("id", "")] + list(item.get("sameAs", []) or [])
            uri = any(any(host in str(i) for host in ("d-nb.info/gnd", "geonames.org", "wikidata.org")) for i in ids)
            if label:
                out.append((label, uri))
        elif isinstance(item, str):
            out.append((item, False))
    return out


def clean_label(text: str, field: str = "spatial") -> tuple[str | None, str, bool]:
    """(cleaned label or None, kind, bracketed). Kind: place, placeholder, date, shelfmark."""
    label = unicodedata.normalize("NFC", re.sub(r"\s+", " ", text)).strip()
    if field == "currentLocation":
        label = label.split(";", 1)[0].strip()
        if not label:
            return None, "shelfmark", False
    label = ROLE_PREFIX.sub("", label)
    bracketed = False
    match = re.fullmatch(r"\[(.*)\]", label)
    if match:
        label, bracketed = match[1].strip(), True
    label = label.rstrip("?").strip()
    folded = re.sub(r"[\s.\[\]?]", "", label).casefold()
    if folded in PLACEHOLDERS:
        return None, "placeholder", bracketed
    if DATE_LIKE.search(label):
        return None, "date", bracketed
    return label, "place", bracketed


def collect(s3_dir: Path = S3_DIR) -> dict:
    """Value counts per field, label and provider over every record of the sample."""
    counts: dict[str, Counter] = defaultdict(Counter)  # field -> (label, provider) -> values
    excluded: dict[str, Counter] = defaultdict(Counter)  # field -> kind -> values
    placeholder_labels: Counter = Counter()
    bracketed: Counter = Counter()
    uri_values: Counter = Counter()
    records = 0
    for path in sorted(s3_dir.glob("*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                record = json.loads(line)
                records += 1
                content = record["content"]
                cho = content.get("aggregatedCHO", {})
                provider = provider_name(content)
                for field in ("spatial", "currentLocation", "coverage"):
                    if field not in cho:
                        continue
                    for text, has_uri in field_values(cho[field]):
                        label, kind, was_bracketed = clean_label(text, field)
                        if label is None:
                            excluded[field][kind] += 1
                            if kind == "placeholder":
                                placeholder_labels[text.strip()] += 1
                            continue
                        counts[field][(label, provider)] += 1
                        if was_bracketed:
                            bracketed[(field, label)] += 1
                        if has_uri:
                            uri_values[(field, label)] += 1
    return {
        "records": records,
        "counts": counts,
        "excluded": excluded,
        "placeholder_labels": placeholder_labels,
        "bracketed": bracketed,
        "uri_values": uri_values,
    }


def label_totals(pairs: Counter) -> Counter:
    totals: Counter = Counter()
    for (label, _provider), n in pairs.items():
        totals[label] += n
    return totals


def select_labels(totals: Counter, target: float = TARGET_COVERAGE) -> tuple[list[str], int]:
    """Most frequent labels until their values reach the target share; ties by label for determinism."""
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    whole, running, chosen = sum(totals.values()), 0, []
    for label, n in ranked:
        if running >= target * whole:
            break
        chosen.append(label)
        running += n
    return chosen, running


VIENNA_DISTRICT = re.compile(r"^(\d{1,2})\. Bezirk: (.+), Wien$")


def query_forms(label: str) -> dict:
    """Search strings per service. Wien Museum district labels get the GND
    variant "Wien / <n>. Bezirk", which every Vienna district record carries
    (the preferred names differ: "Wien-Leopoldstadt", "Wien- Innere Stadt"),
    and the bare district name for Wikidata (rule:vienna-district); every
    other label is searched as it is."""
    match = VIENNA_DISTRICT.match(label)
    if match:
        return {"gnd": f"Wien / {int(match[1])}. Bezirk", "wikidata": match[2], "rule": "vienna-district"}
    return {"gnd": label, "wikidata": label, "rule": None}


class Fetcher:
    """Sequential, rate-limited HTTP with a frozen file cache and a request budget."""

    def __init__(self, cache_root: Path, offline: bool = False, budget: int = REQUEST_BUDGET) -> None:
        self.cache_root = cache_root
        self.offline = offline
        self.budget = budget
        self._last: dict[str, float] = {}
        self.stats: Counter = Counter()
        self.errors: list[dict] = []

    def get(self, kind: str, url: str, as_json: bool = True, data: dict | None = None) -> object | None:
        """Cached body for url (+ POST form data), or None for a miss, 404 or failure."""
        key_source = url + ("\n" + json.dumps(data, sort_keys=True, ensure_ascii=False) if data else "")
        path = self.cache_root / kind / f"{hashlib.sha1(key_source.encode('utf-8')).hexdigest()}.json"
        if path.exists():
            self.stats["cache-hit"] += 1
            return json.loads(path.read_text(encoding="utf-8"))["body"]
        if self.offline:
            self.stats["cache-miss-offline"] += 1
            return None
        if self.stats["fetched"] >= self.budget:
            self.stats["over-budget"] += 1
            return None
        status, body = self._fetch(kind, url, as_json, data)
        self.stats["fetched"] += 1
        self.stats[f"fetched:{kind}"] += 1
        if status is None:
            return None
        wrapper = {
            "url": url,
            "form": data,
            "retrieved": datetime.now(UTC).isoformat(timespec="seconds"),
            "status": status,
            "body": body,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, json.dumps(wrapper, ensure_ascii=False))
        return body

    def _fetch(self, kind: str, url: str, as_json: bool, data: dict | None) -> tuple[int | None, object | None]:
        if kind == "wd-sparql":
            accept, interval = "application/sparql-results+json", 1.0
        elif kind == "wd-search":
            # The Wikidata API answers 429 to faster anonymous clients.
            accept, interval = "application/json", 1.0
        else:
            accept, interval = ("application/json" if as_json else "application/rdf+xml"), 0.2
        payload = urllib.parse.urlencode(data).encode("utf-8") if data else None
        request = urllib.request.Request(url, data=payload, headers={"User-Agent": USER_AGENT, "Accept": accept})
        host = urllib.parse.urlsplit(url).netloc
        for attempt in range(4):
            wait = interval - (time.monotonic() - self._last.get(host, 0.0))
            if wait > 0:
                time.sleep(wait)
            self._last[host] = time.monotonic()
            try:
                with urllib.request.urlopen(request, timeout=90) as response:
                    raw = response.read().decode("utf-8")
                    return response.status, json.loads(raw) if as_json else raw
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    return 404, None
                if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                    self.errors.append({"url": url, "error": f"HTTP {exc.code}"})
                    return None, None
                retry_after = exc.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    time.sleep(min(int(retry_after), 120))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt == 3:
                    self.errors.append({"url": url, "error": type(exc).__name__})
                    return None, None
            time.sleep(5 * 2**attempt)
        return None, None

    def gnd_search(self, label: str) -> dict | None:
        term = lucene_escape(label)
        query = f'preferredName.keyword:"{label_quoted(label)}" OR variantName.keyword:"{label_quoted(label)}" OR preferredName.keyword:{term}\\ \\(*'
        params = {"q": query, "filter": "type:PlaceOrGeographicName", "format": "json", "size": 50}
        return self.get("lobid-search", "https://lobid.org/gnd/search?" + urllib.parse.urlencode(params))

    def wikidata_search(self, label: str) -> dict | None:
        params = {"action": "wbsearchentities", "search": label, "language": "de", "type": "item", "limit": 20, "format": "json"}
        return self.get("wd-search", "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(params))

    def sparql(self, query: str) -> dict | None:
        return self.get("wd-sparql", "https://query.wikidata.org/sparql", data={"query": query})

    def geonames(self, gid: str) -> str | None:
        return self.get("geonames", f"https://sws.geonames.org/{gid}/about.rdf", as_json=False)


def label_quoted(label: str) -> str:
    return label.replace("\\", "\\\\").replace('"', '\\"')


def lucene_escape(label: str) -> str:
    return re.sub(r'([+\-=&|><!(){}\[\]^"~*?:\\/\s])', r"\\\1", label)


# Granularity

GRANULARITY_ORDER = ("building", "street", "district", "settlement", "country", "region")
STREET_WORDS = ("gasse", "straße", "strasse", "platz", "weg", "kai", "allee", "ring", "gürtel", "lände")
# Wikidata root classes reached by P279* from a candidate's P31 class; the most
# specific level in GRANULARITY_ORDER wins (Vienna is a city and a federal
# state, so settlement). Labels checked against Wikidata on 2026-11-30.
WD_ROOTS = {
    "Q41176": "building",  # building
    "Q811979": "building",  # built structure
    "Q79007": "street",  # street
    "Q174782": "street",  # square
    "Q83620": "street",  # thoroughfare
    "Q123705": "district",  # neighborhood
    "Q4286337": "district",  # city district
    "Q2198484": "district",  # municipal district
    "Q486972": "settlement",  # human settlement
    "Q15284": "settlement",  # municipality
    "Q6256": "country",  # country
    "Q3624078": "country",  # sovereign state
    "Q3024240": "country",  # historical country
    "Q82794": "region",  # region
    "Q56061": "region",  # administrative territorial entity
    "Q1620908": "region",  # historical region
    "Q618123": "region",  # geographical feature
}


def gnd_granularity(record: dict) -> str | None:
    """Coarse level of a GND record from its type, as rule:gnd-type-granularity in reconcile.py
    without the superior lookup (a district is recognised by "/ Bezirk" or a "<X>-<Y>" name)."""
    types, name = record.get("type", []), record.get("preferredName", "")
    found = set()
    if "BuildingOrMemorial" in types:
        first = re.split(r"[\s(]", name.strip(), maxsplit=1)[0].lower()
        found.add("street" if first.endswith(STREET_WORDS) else "building")
    if "WayBorderOrLine" in types:
        found.add("street")
    if "NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit" in types:
        found.add("street" if any(w in name.lower() for w in STREET_WORDS) else "district")
    if "Country" in types:
        found.add("country")
    elif "TerritorialCorporateBodyOrAdministrativeUnit" in types:
        is_district = any("/ Bezirk" in v for v in record.get("variantName", [])) or bool(
            re.match(r"^[^\s(]+-\s?[A-ZÄÖÜ]", name)
        )
        found.add("district" if is_district else "settlement")
    if "NaturalGeographicUnit" in types:
        found.add("region")
    for level in GRANULARITY_ORDER:
        if level in found:
            return level
    return "other" if types else None


def most_specific(levels: set[str]) -> str:
    for level in GRANULARITY_ORDER:
        if level in levels:
            return level
    return "other"


# Parsing

WKT_POINT = re.compile(r"Point\s*\(\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)\s*\)", re.IGNORECASE)


def parse_point(wkt: str) -> list[float] | None:
    """[lat, lon] from a WKT point (longitude first)."""
    match = WKT_POINT.search(wkt)
    return [round(float(match[2]), 6), round(float(match[1]), 6)] if match else None


def in_extent(coords: list[float] | None) -> bool | None:
    if coords is None:
        return None
    return EXTENT["lat"][0] <= coords[0] <= EXTENT["lat"][1] and EXTENT["lon"][0] <= coords[1] <= EXTENT["lon"][1]


def distance_km(a: list[float], b: list[float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return round(6371.0 * 2 * math.asin(math.sqrt(h)), 2)


def gnd_candidates(body: dict | None, label: str) -> tuple[list[dict], list[str], int | None]:
    """(candidates, dropped sub-area names, total hits) from a lobid search body."""
    if body is None:
        return [], [], None
    wanted = unicodedata.normalize("NFC", label)
    candidates, dropped = [], []
    for member in body.get("member", []):
        name = unicodedata.normalize("NFC", member.get("preferredName", ""))
        variants = [unicodedata.normalize("NFC", v) for v in member.get("variantName", [])]
        if name == wanted:
            match = "preferredName"
        elif wanted in variants:
            match = "variantName"
        elif name.startswith(wanted + " (") and name.endswith(")"):
            qualifier = name[len(wanted) + 2 : -1]
            if SUBAREA_QUALIFIER.match(qualifier) or "Region" in qualifier:
                dropped.append(name)
                continue
            match = "qualified"
        else:
            continue
        coords = None
        for geometry in member.get("hasGeometry", []):
            for wkt in geometry.get("asWKT", []):
                coords = coords or parse_point(wkt)
        areas = sorted(a.get("id", "").removeprefix(GND_AREA) for a in member.get("geographicAreaCode", []))
        wikidata = sorted(
            s["id"].rsplit("/", 1)[-1] for s in member.get("sameAs", []) if "wikidata.org/entity/Q" in s.get("id", "")
        )
        candidates.append(
            {
                "id": member.get("gndIdentifier") or member.get("id", "").rsplit("/", 1)[-1],
                "preferredName": member.get("preferredName"),
                "match": match,
                "types": sorted(t for t in member.get("type", []) if t not in ("AuthorityResource", "PlaceOrGeographicName")),
                "granularity": gnd_granularity(member),
                "areaCodes": areas,
                "coords": coords,
                "wikidata": wikidata,
            }
        )
    candidates.sort(key=lambda c: c["id"])
    return candidates, sorted(dropped), body.get("totalItems")


def wikidata_search_ids(body: dict | None, label: str) -> list[str]:
    """Search hits whose label or matched text equals the label (NFC, case-sensitive)."""
    if not body:
        return []
    wanted = unicodedata.normalize("NFC", label)
    ids = []
    for hit in body.get("search", []):
        texts = {hit.get("label", ""), hit.get("match", {}).get("text", "")} | set(hit.get("aliases", []))
        if wanted in {unicodedata.normalize("NFC", t) for t in texts}:
            ids.append(hit["id"])
    return ids


CANDIDATE_PROPERTIES = {
    "label": '?item rdfs:label ?v FILTER(LANG(?v) IN ("de", "mul", "en"))',
    "alias": '?item skos:altLabel ?v FILTER(LANG(?v) IN ("de", "en"))',
    "coord": "?item wdt:P625 ?v",
    "class": "?item wdt:P31 ?v",
    "geonames": "?item wdt:P1566 ?v",
    "gnd": "?item wdt:P227 ?v",
    "country": "?item wdt:P17 ?v",
}


def candidate_query(qids: list[str]) -> str:
    """One row per item, property and value; a UNION, because the grouped
    OPTIONAL form overflows the query service's stack for large items."""
    values = " ".join(f"wd:{q}" for q in sorted(set(qids)))
    unions = " UNION ".join(f'{{ {pattern} BIND("{name}" AS ?p) }}' for name, pattern in CANDIDATE_PROPERTIES.items())
    return f"SELECT ?item ?p ?v WHERE {{ VALUES ?item {{ {values} }} {unions} }}"


def state_query(qids: list[str]) -> str:
    values = " ".join(f"wd:{q}" for q in sorted(set(qids)))
    states = " ".join(f"wd:{q}" for _code, q in STATES.values())
    return f"SELECT ?item ?state WHERE {{ VALUES ?item {{ {values} }} VALUES ?state {{ {states} }} ?item wdt:P131* ?state }}"


def class_query(classes: list[str]) -> str:
    values = " ".join(f"wd:{c}" for c in sorted(set(classes)))
    roots = " ".join(f"wd:{r}" for r in WD_ROOTS)
    return f"SELECT ?c ?root WHERE {{ VALUES ?c {{ {values} }} VALUES ?root {{ {roots} }} ?c wdt:P279* ?root }}"


def sparql_rows(body: dict | None) -> list[dict]:
    if not body:
        return []
    return [
        {k: v["value"] for k, v in row.items()} for row in body.get("results", {}).get("bindings", [])
    ]


def wikidata_entities(rows: list[dict]) -> dict[str, dict]:
    values: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for row in rows:
        value = row["v"].rsplit("/", 1)[-1] if row["p"] in ("class", "country") else row["v"]
        values[row["item"].rsplit("/", 1)[-1]][row["p"]].add(value)
    entities = {}
    for qid, props in values.items():
        coords = sorted(p for p in (parse_point(c) for c in props["coord"]) if p)
        entities[qid] = {
            "labels": sorted(props["label"]),
            "aliases": sorted(props["alias"]),
            "coords": coords[0] if coords else None,
            "coordCount": len(coords),
            "classes": sorted(props["class"]),
            "geonames": sorted(props["geonames"]),
            "gnd": sorted(props["gnd"]),
            "countries": sorted(props["country"]),
        }
    return entities


def geonames_point(rdf: str | None) -> tuple[list[float] | None, str | None]:
    if not rdf:
        return None, None
    try:
        root = ET.fromstring(rdf)
    except ET.ParseError:
        return None, None
    lat = root.find(".//{http://www.w3.org/2003/01/geo/wgs84_pos#}lat")
    lon = root.find(".//{http://www.w3.org/2003/01/geo/wgs84_pos#}long")
    code = root.find(".//{http://www.geonames.org/ontology#}featureCode")
    coords = [round(float(lat.text), 6), round(float(lon.text), 6)] if lat is not None and lon is not None else None
    feature = None
    if code is not None:
        feature = code.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource", "").rsplit("#", 1)[-1] or None
    return coords, feature


# Decisions


def decide(candidates: list[dict], state: str | None, in_state, in_austria) -> dict:
    """Pick one candidate deterministically. Tiers: unique; provider state;
    Austria; map extent. Within a tier with several candidates, co-located
    candidates (all within SAME_PLACE_KM) or a single settlement settle it."""
    if not candidates:
        return {"rule": "none", "pick": None}
    if len(candidates) == 1:
        return {"rule": "unique", "pick": candidates[0]["id"]}
    tiers = [
        ("provider-state", [c for c in candidates if state and in_state(c, state)]),
        ("austria", [c for c in candidates if in_austria(c)]),
        ("map-extent", [c for c in candidates if in_extent(c.get("coords"))]),
    ]
    for name, group in tiers:
        if len(group) == 1:
            return {"rule": name, "pick": group[0]["id"]}
        if len(group) > 1:
            settled = settle(group)
            if settled:
                return {"rule": f"{name}+{settled['how']}", "pick": settled["pick"]}
            return {"rule": f"{name}:still-ambiguous", "pick": None, "left": len(group)}
    settled = settle(candidates)
    if settled:
        return {"rule": settled["how"], "pick": settled["pick"]}
    return {"rule": "ambiguous", "pick": None, "left": len(candidates)}


def settle(group: list[dict]) -> dict | None:
    placed = [c for c in group if c.get("coords")]
    if placed and len(placed) == len(group):
        first = placed[0]["coords"]
        if all(distance_km(first, c["coords"]) < SAME_PLACE_KM for c in placed[1:]):
            best = sorted(placed, key=lambda c: (GRANULARITY_ORDER.index(c["granularity"]) if c.get("granularity") in GRANULARITY_ORDER else 9, id_order(c["id"])))
            settlements = [c for c in best if c.get("granularity") == "settlement"]
            return {"how": "co-located", "pick": (settlements or best)[0]["id"]}
    settlements = [c for c in group if c.get("granularity") == "settlement"]
    if len(settlements) == 1:
        return {"how": "single-settlement", "pick": settlements[0]["id"]}
    return None


def id_order(identifier: str) -> tuple[int, str]:
    """Lower Wikidata numbers first: the older item is usually the main one
    (municipality before its cadastral community)."""
    digits = identifier[1:] if identifier.startswith("Q") else ""
    return (int(digits), identifier) if digits.isdigit() else (0, identifier)


def gnd_in_state(candidate: dict, state: str) -> bool:
    return STATES[state][0] in candidate["areaCodes"]


def gnd_in_austria(candidate: dict) -> bool:
    return any(code.startswith("XA-AT") for code in candidate["areaCodes"])


def wd_in_state(candidate: dict, state: str) -> bool:
    return STATES[state][1] in candidate.get("states", [])


def wd_in_austria(candidate: dict) -> bool:
    return WD_AUSTRIA in candidate.get("countries", []) or bool(candidate.get("states"))


# Run


def lookup(labels: list[str], fetcher: Fetcher) -> dict[str, dict]:
    """Authority candidates for every label, in label order."""
    results: dict[str, dict] = {}
    for label in labels:
        forms = query_forms(label)
        gnd, dropped, total = gnd_candidates(fetcher.gnd_search(forms["gnd"]), forms["gnd"])
        search = fetcher.wikidata_search(forms["wikidata"])
        results[label] = {
            "label": label,
            "query": forms,
            "gnd": {"totalHits": total, "candidates": gnd, "subAreaDropped": dropped},
            "wikidata": {
                "searchHits": len(search.get("search", [])) if search else None,
                "searchIds": wikidata_search_ids(search, forms["wikidata"]),
            },
        }
    # Candidate details, batched over labels in their fixed order.
    entities: dict[str, dict] = {}
    for start in range(0, len(labels), SPARQL_BATCH):
        qids = sorted({q for label in labels[start : start + SPARQL_BATCH] for q in results[label]["wikidata"]["searchIds"]})
        if qids:
            entities.update(wikidata_entities(sparql_rows(fetcher.sparql(candidate_query(qids)))))
    for label in labels:
        wanted = unicodedata.normalize("NFC", results[label]["query"]["wikidata"])
        kept, rejected = [], Counter()
        for qid in results[label]["wikidata"]["searchIds"]:
            entity = entities.get(qid)
            if entity is None:
                rejected["no-entity-data"] += 1
            elif wanted not in {unicodedata.normalize("NFC", t) for t in entity["labels"] + entity["aliases"]}:
                rejected["label-not-exact"] += 1
            elif not entity["coords"] or not entity["classes"]:
                rejected["no-P625-or-P31"] += 1
            else:
                kept.append({"id": qid, **entity})
        results[label]["wikidata"]["candidates"] = sorted(kept, key=lambda c: c["id"])
        results[label]["wikidata"]["rejected"] = dict(sorted(rejected.items()))
    # Granularity of Wikidata classes.
    classes = sorted({c for r in results.values() for cand in r["wikidata"]["candidates"] for c in cand["classes"]})
    roots: dict[str, set] = defaultdict(set)
    for start in range(0, len(classes), 150):
        for row in sparql_rows(fetcher.sparql(class_query(classes[start : start + 150]))):
            roots[row["c"].rsplit("/", 1)[-1]].add(WD_ROOTS[row["root"].rsplit("/", 1)[-1]])
    for r in results.values():
        for cand in r["wikidata"]["candidates"]:
            cand["granularity"] = most_specific(set().union(*(roots.get(c, set()) for c in cand["classes"])))
    # States for candidates of ambiguous labels.
    ambiguous = sorted({c["id"] for r in results.values() if len(r["wikidata"]["candidates"]) > 1 for c in r["wikidata"]["candidates"]})
    states: dict[str, set] = defaultdict(set)
    for start in range(0, len(ambiguous), 50):
        for row in sparql_rows(fetcher.sparql(state_query(ambiguous[start : start + 50]))):
            states[row["item"].rsplit("/", 1)[-1]].add(row["state"].rsplit("/", 1)[-1])
    for r in results.values():
        for cand in r["wikidata"]["candidates"]:
            cand["states"] = sorted(states.get(cand["id"], set()))
    return results


def evaluate(entry: dict, providers: Counter, fetcher: Fetcher) -> None:
    """Per-service metrics, agreement, provider decisions and GeoNames check, written into entry."""
    gnd = entry["gnd"]["candidates"]
    wd = entry["wikidata"]["candidates"]
    for service, cands in (("gnd", gnd), ("wikidata", wd)):
        block = entry[service]
        block["n"] = len(cands)
        block["class"] = "0" if not cands else "1" if len(cands) == 1 else ">1"
        block["uniqueWithCoords"] = len(cands) == 1 and bool(cands[0]["coords"])
        block["outOfExtent"] = sorted(c["id"] for c in cands if in_extent(c["coords"]) is False)
    decisions = {}
    for provider in sorted(providers):
        state = PROVIDER_STATE.get(provider)
        decisions[provider] = {
            "state": state,
            "gnd": decide(gnd, state, gnd_in_state, gnd_in_austria),
            "wikidata": decide(wd, state, wd_in_state, wd_in_austria),
        }
    entry["decisions"] = decisions
    # Agreement between the unique (or decided for the main provider) picks.
    main_provider = providers.most_common(1)[0][0]
    g_id = decisions[main_provider]["gnd"]["pick"]
    w_id = decisions[main_provider]["wikidata"]["pick"]
    agreement = None
    if g_id and w_id:
        g = next(c for c in gnd if c["id"] == g_id)
        w = next(c for c in wd if c["id"] == w_id)
        linked = w_id in g["wikidata"] or g_id in w["gnd"]
        dist = distance_km(g["coords"], w["coords"]) if g["coords"] and w["coords"] else None
        agreement = {
            "gnd": g_id,
            "wikidata": w_id,
            "linked": linked,
            "distanceKm": dist,
            "same": linked or (dist is not None and dist < SAME_PLACE_KM),
        }
    entry["agreement"] = agreement
    # GeoNames, only through the Wikidata pick's P1566.
    geonames = None
    if w_id:
        w = next(c for c in wd if c["id"] == w_id)
        if w["geonames"]:
            gid = w["geonames"][0]
            coords, feature = geonames_point(fetcher.geonames(gid))
            geonames = {
                "id": gid,
                "reached": coords is not None,
                "coords": coords,
                "featureCode": feature,
                "distanceToWikidataKm": distance_km(coords, w["coords"]) if coords else None,
            }
    entry["geonames"] = geonames


def run(labels: list[str], label_values: dict[str, Counter], cache: Path, offline: bool) -> tuple[list[dict], Fetcher]:
    fetcher = Fetcher(cache, offline=offline)
    results = lookup(labels, fetcher)
    entries = []
    for label in labels:
        entry = results[label]
        evaluate(entry, label_values[label], fetcher)
        entry["values"] = dict(sorted(label_values[label].items()))
        entries.append(entry)
    return entries, fetcher


def pick_coords(entry: dict, service: str, provider: str) -> list[float] | None:
    pick = entry["decisions"][provider][service]["pick"]
    if not pick:
        return None
    return next(c for c in entry[service]["candidates"] if c["id"] == pick)["coords"]


def share(part: float, whole: float) -> float:
    return round(part / whole, 4) if whole else 0.0


def summarise(entries: list[dict], data: dict, field_totals: dict, chosen: dict, fetcher: Fetcher) -> dict:
    spatial_total = sum(field_totals["spatial"].values())
    per_provider_total: Counter = Counter()
    for (_label, provider), n in data["counts"]["spatial"].items():
        per_provider_total[provider] += n
    weighted: Counter = Counter()
    per_provider: dict[str, Counter] = defaultdict(Counter)
    label_counts: Counter = Counter()
    decision_paths: dict[str, Counter] = {"gnd": Counter(), "wikidata": Counter()}
    granularity: dict[str, Counter] = {"gnd": Counter(), "wikidata": Counter()}
    for entry in entries:
        spatial_values = entry["valuesSpatial"]
        tested_spatial = sum(spatial_values.values())
        if entry["testedFor"].count("spatial"):
            label_counts["labels"] += 1
        for service in ("gnd", "wikidata"):
            block = entry[service]
            if entry["testedFor"].count("spatial"):
                label_counts[f"{service}:{block['class']}"] += 1
                label_counts[f"{service}:uniqueWithCoords"] += block["uniqueWithCoords"]
            weighted[f"{service}:{block['class']}"] += tested_spatial
            if block["uniqueWithCoords"]:
                weighted[f"{service}:uniqueWithCoords"] += tested_spatial
                granularity[service][block["candidates"][0]["granularity"] or "none"] += tested_spatial
        either = entry["gnd"]["uniqueWithCoords"] or entry["wikidata"]["uniqueWithCoords"]
        weighted["either:uniqueWithCoords"] += tested_spatial if either else 0
        for provider, n in spatial_values.items():
            per_provider[provider]["tested"] += n
            row = entry["decisions"].get(provider)
            if row is None:
                continue
            g_unique = entry["gnd"]["uniqueWithCoords"]
            w_unique = entry["wikidata"]["uniqueWithCoords"]
            per_provider[provider]["gnd:unique"] += n if g_unique else 0
            per_provider[provider]["wikidata:unique"] += n if w_unique else 0
            per_provider[provider]["either:unique"] += n if (g_unique or w_unique) else 0
            g_rule = bool(pick_coords(entry, "gnd", provider))
            w_rule = bool(pick_coords(entry, "wikidata", provider))
            per_provider[provider]["gnd:rule"] += n if g_rule else 0
            per_provider[provider]["wikidata:rule"] += n if w_rule else 0
            per_provider[provider]["either:rule"] += n if (g_rule or w_rule) else 0
            for service in ("gnd", "wikidata"):
                path = row[service]["rule"]
                if path not in ("unique", "none"):
                    decision_paths[service][path] += n
    totals_rule = Counter()
    for counter in per_provider.values():
        for key in ("gnd:rule", "wikidata:rule", "either:rule"):
            totals_rule[key] += counter[key]
    ambiguous_pairs = {s: sum(decision_paths[s].values()) for s in decision_paths}
    resolved_pairs = {
        s: sum(n for p, n in decision_paths[s].items() if "still-ambiguous" not in p and p != "ambiguous")
        for s in decision_paths
    }
    region_only = {
        s: sum(n for p, n in decision_paths[s].items() if p in ("provider-state", "austria") or p.startswith(("provider-state+", "austria+")))
        for s in decision_paths
    }
    agree = Counter()
    for entry in entries:
        a = entry["agreement"]
        n = sum(entry["valuesSpatial"].values())
        if a:
            agree["pairs"] += 1
            agree["pairsValues"] += n
            agree["same"] += a["same"]
            agree["sameValues"] += n if a["same"] else 0
            agree["linked"] += a["linked"]
    out_extent = {
        s: sorted(
            {(e["label"], c["id"]) for e in entries for c in e[s]["candidates"] if e[s]["uniqueWithCoords"] and in_extent(c["coords"]) is False}
        )
        for s in ("gnd", "wikidata")
    }
    geo = Counter()
    geo_dist = []
    for entry in entries:
        g = entry["geonames"]
        if g:
            geo["attempted"] += 1
            geo["reached"] += g["reached"]
            if g["distanceToWikidataKm"] is not None:
                geo_dist.append(g["distanceToWikidataKm"])
                geo["within5km"] += g["distanceToWikidataKm"] < SAME_PLACE_KM
    tested_spatial_values = sum(sum(e["valuesSpatial"].values()) for e in entries)
    return {
        "sample": "S3",
        "records": data["records"],
        "fields": {
            field: {
                "placeValues": sum(field_totals[field].values()),
                "distinctLabels": len(field_totals[field]),
                "excluded": dict(sorted(data["excluded"][field].items())),
                "labelsFor90": len(chosen[field][0]),
                "valuesCoveredBySelection": chosen[field][1],
            }
            for field in ("spatial", "currentLocation", "coverage")
        },
        "placeholderLabels": dict(data["placeholder_labels"].most_common(25)),
        "bracketedValuesSpatial": sum(n for (f, _l), n in data["bracketed"].items() if f == "spatial"),
        "testedLabels": len(entries),
        "testedSpatialValues": tested_spatial_values,
        "testedSpatialShare": share(tested_spatial_values, spatial_total),
        "labelWeighted": dict(sorted(label_counts.items())),
        "valueWeighted": {k: {"values": v, "shareOfTested": share(v, tested_spatial_values), "shareOfAll": share(v, spatial_total)} for k, v in sorted(weighted.items())},
        "valueWeightedAfterRules": {k: {"values": v, "shareOfTested": share(v, tested_spatial_values)} for k, v in sorted(totals_rule.items())},
        "ambiguity": {
            s: {
                "ambiguousValues": ambiguous_pairs[s],
                "resolvedValues": resolved_pairs[s],
                "resolvedByRegionTiers": region_only[s],
                "paths": dict(decision_paths[s].most_common()),
            }
            for s in decision_paths
        },
        "granularityUnique": {s: dict(granularity[s].most_common()) for s in granularity},
        "agreement": dict(agree),
        "outOfExtentUnique": {s: [list(p) for p in out_extent[s]] for s in out_extent},
        "geonames": {**dict(geo), "medianDistanceKm": sorted(geo_dist)[len(geo_dist) // 2] if geo_dist else None, "search": "not tested, needs account"},
        "perProvider": {
            p: {
                "spatialValues": per_provider_total[p],
                "tested": c["tested"],
                **{k: share(c[k], per_provider_total[p]) for k in ("gnd:unique", "wikidata:unique", "either:unique", "gnd:rule", "wikidata:rule", "either:rule")},
            }
            for p, c in sorted(per_provider.items(), key=lambda t: -per_provider_total[t[0]])
        },
        "http": {k: v for k, v in sorted(fetcher.stats.items())},
        "httpErrors": fetcher.errors[:20],
    }


def build(offline: bool, out: Path = OUT, s3_dir: Path = S3_DIR, cache: Path | None = None) -> dict:
    data = collect(s3_dir)
    field_totals = {f: label_totals(data["counts"][f]) for f in ("spatial", "currentLocation", "coverage")}
    chosen = {f: select_labels(field_totals[f]) for f in field_totals}
    # Spatial labels in rank order, then coverage labels not yet tested.
    # currentLocation holds holding institutions and shelfmarks, not tested.
    labels = list(chosen["spatial"][0]) + [label for label in chosen["coverage"][0] if label not in set(chosen["spatial"][0])]
    per_label: dict[str, Counter] = defaultdict(Counter)
    spatial_per_label: dict[str, Counter] = defaultdict(Counter)
    for field in ("spatial", "coverage"):
        for (label, provider), n in data["counts"][field].items():
            per_label[label][provider] += n
            if field == "spatial":
                spatial_per_label[label][provider] += n
    entries, fetcher = run(labels, per_label, cache or out / "cache", offline)
    spatial_set, coverage_set = set(chosen["spatial"][0]), set(chosen["coverage"][0])
    for entry in entries:
        label = entry["label"]
        entry["testedFor"] = [f for f, s in (("spatial", spatial_set), ("coverage", coverage_set)) if label in s]
        entry["valuesSpatial"] = dict(sorted(spatial_per_label[label].items())) if label in spatial_set else {}
        entry["valuesCoverage"] = data["counts"]["coverage"] and {
            p: n for (name, p), n in sorted(data["counts"]["coverage"].items()) if name == label
        }
        entry["bracketedValues"] = data["bracketed"].get(("spatial", label), 0)
        entry["authorityUriValues"] = data["uri_values"].get(("spatial", label), 0)
    summary = summarise(entries, data, field_totals, chosen, fetcher)
    summary["coverageField"] = coverage_summary(entries)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "labels.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        for entry in entries:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    (out / "report.md").write_text(report(summary, entries), encoding="utf-8", newline="\n")
    return summary


def coverage_summary(entries: list[dict]) -> dict:
    total, unique = 0, Counter()
    for entry in entries:
        n = sum(entry["valuesCoverage"].values()) if entry["valuesCoverage"] else 0
        if not n:
            continue
        total += n
        for s in ("gnd", "wikidata"):
            unique[s] += n if entry[s]["uniqueWithCoords"] else 0
        unique["either"] += n if (entry["gnd"]["uniqueWithCoords"] or entry["wikidata"]["uniqueWithCoords"]) else 0
    return {"testedValues": total, **{f"{k}:uniqueWithCoords": share(v, total) for k, v in sorted(unique.items())}}


def pct(x: float) -> str:
    return f"{100 * x:.1f} %"


def report(summary: dict, entries: list[dict]) -> str:
    """Compact Markdown report; the ambiguity examples are chosen by value count."""
    f = summary["fields"]
    lines = [
        "# Reconciliation test of S3 place labels",
        "",
        "Generated by `pipeline/recontest.py` from the frozen cache in `data/spacetime/recontest/cache/`. No model is used; coordinates come from GND, Wikidata and GeoNames records.",
        "",
        "## Place values",
        "",
        "| Field | Place values | Distinct labels | Excluded | Labels for 90 % |",
        "|---|---|---|---|---|",
    ]
    for field, row in f.items():
        lines.append(
            f"| {field} | {row['placeValues']} | {row['distinctLabels']} | {', '.join(f'{k} {v}' for k, v in row['excluded'].items())} | {row['labelsFor90']} |"
        )
    vw, lw = summary["valueWeighted"], summary["labelWeighted"]
    lines += [
        "",
        f"Tested: {summary['testedLabels']} labels; the spatial ones cover {summary['testedSpatialValues']} spatial values ({pct(summary['testedSpatialShare'])}).",
        "",
        "## Hit rates (spatial)",
        "",
        "| Service | Labels 0 / 1 / >1 | Labels unique with coords | Values unique with coords | Values after rules |",
        "|---|---|---|---|---|",
    ]
    after = summary["valueWeightedAfterRules"]
    for s in ("gnd", "wikidata"):
        lines.append(
            f"| {s} | {lw.get(s + ':0', 0)} / {lw.get(s + ':1', 0)} / {lw.get(s + ':>1', 0)} | {lw.get(s + ':uniqueWithCoords', 0)} of {lw['labels']} | {pct(vw.get(s + ':uniqueWithCoords', {}).get('shareOfTested', 0))} | {pct(after.get(s + ':rule', {}).get('shareOfTested', 0))} |"
        )
    lines.append(
        f"| either | | | {pct(vw.get('either:uniqueWithCoords', {}).get('shareOfTested', 0))} | {pct(after.get('either:rule', {}).get('shareOfTested', 0))} |"
    )
    lines += ["", "## Ambiguity (spatial values of labels with more than one candidate)", ""]
    lines += ["| Service | Ambiguous values | Resolved by any tier | Resolved by provider state or Austria |", "|---|---|---|---|"]
    for s, a in summary["ambiguity"].items():
        lines.append(f"| {s} | {a['ambiguousValues']} | {a['resolvedValues']} | {a['resolvedByRegionTiers']} |")
    lines += ["", "Decision paths (values):", ""]
    for s, a in summary["ambiguity"].items():
        lines.append(f"- {s}: " + "; ".join(f"{p} {n}" for p, n in a["paths"].items()))
    lines += ["", "## Granularity of unique matches (values)", ""]
    for s, g in summary["granularityUnique"].items():
        lines.append(f"- {s}: " + "; ".join(f"{k} {v}" for k, v in g.items()))
    a = summary["agreement"]
    lines += [
        "",
        "## Agreement and extent",
        "",
        f"- Labels with a GND and a Wikidata pick for their main provider: {a.get('pairs', 0)}; same place: {a.get('same', 0)} (linked by sameAs/P227: {a.get('linked', 0)}).",
        f"- Unique matches outside lat 34-72 / lon -25-45: GND {len(summary['outOfExtentUnique']['gnd'])}, Wikidata {len(summary['outOfExtentUnique']['wikidata'])}.",
        f"- GeoNames per id via P1566: {summary['geonames'].get('attempted', 0)} attempted, {summary['geonames'].get('reached', 0)} reached, {summary['geonames'].get('within5km', 0)} within 5 km of Wikidata. GeoNames search: not tested, needs account.",
        "",
        "## Per provider (share of the provider's spatial values)",
        "",
        "| Provider | Values | Tested | GND unique | WD unique | Either unique | Either after rules |",
        "|---|---|---|---|---|---|---|",
    ]
    for p, row in summary["perProvider"].items():
        lines.append(
            f"| {p} | {row['spatialValues']} | {row['tested']} | {pct(row['gnd:unique'])} | {pct(row['wikidata:unique'])} | {pct(row['either:unique'])} | {pct(row['either:rule'])} |"
        )
    lines += ["", "## Ambiguity examples", "", "| Label | Provider | Values | GND candidates | GND decision | WD candidates | WD decision |", "|---|---|---|---|---|---|---|"]
    for entry, provider, n in ambiguity_examples(entries):
        d = entry["decisions"][provider]
        lines.append(
            f"| {entry['label']} | {provider} | {n} | {len(entry['gnd']['candidates'])} | {d['gnd']['rule']} {pick_name(entry, 'gnd', d['gnd']['pick'])} | {len(entry['wikidata']['candidates'])} | {d['wikidata']['rule']} {pick_name(entry, 'wikidata', d['wikidata']['pick'])} |"
        )
    lines += ["", f"HTTP: {summary['http']}", ""]
    return "\n".join(lines)


def pick_name(entry: dict, service: str, pick: str | None) -> str:
    if not pick:
        return ""
    cand = next(c for c in entry[service]["candidates"] if c["id"] == pick)
    name = cand.get("preferredName") or (cand.get("labels") or [""])[0]
    where = ",".join(cand.get("areaCodes", []) or cand.get("states", []) or cand.get("countries", []))
    return f"→ {name} ({pick}; {where})"


def ambiguity_examples(entries: list[dict], limit: int = 25) -> list[tuple[dict, str, int]]:
    rows = []
    for entry in entries:
        if len(entry["gnd"]["candidates"]) > 1 or len(entry["wikidata"]["candidates"]) > 1:
            for provider, n in entry["valuesSpatial"].items():
                rows.append((entry, provider, n))
    rows.sort(key=lambda t: (-t[2], t[0]["label"], t[1]))
    return rows[:limit]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="read only the frozen cache")
    args = parser.parse_args()
    summary = build(args.offline)
    print(json.dumps({k: summary[k] for k in ("testedLabels", "valueWeighted", "http")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
