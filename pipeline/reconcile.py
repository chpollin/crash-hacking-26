"""Stage 4: reconcile the distinct places of a sample to GND, GeoNames and Wikidata, with frozen lookups.

Input: `data/spacetime/<sample>/places.jsonl` (stage 2). Output:
- `entities.jsonl`: one place entity per resolved or unresolved place in the
  contract shape (knowledge/data-model.md, Entities);
- `resolution.json`: place key -> place id, whether it is a place, how it was
  resolved and whether it has coordinates;
- `unresolved.jsonl`: keys left without authority, with the reason and hit count;
- `reconcile-report.json`.

Raw authority responses are cached under `data/spacetime/cache/` (shared by
all samples), wrapped with url, status and retrieval time. `--offline` reads
only that cache and treats a miss as unresolved, so reruns need no network
and give identical output. Requests are sequential, at most five per second,
with timeouts and backoff (stdlib urllib on purpose, python-style HTTP).

Order per place key, first match wins:
1. An authority URI the institution delivers (key `gnd:`, `geonames:`,
   `wikidata:`): sameAs origin `institution`, status `stated-by-source`.
2. A cleaned label without URI: `rule:gnd-exact-unique-label` (exactly one
   lobid hit within PlaceOrGeographicName whose preferredName equals the label,
   NFC, case-sensitive), or `rule:vienna-district-gnd` for Vienna district
   labels rewritten to the GND form "Wien-<Bezirk>" in stage 2 (same match
   test). Both adopt the GND id with origin `authority`, status `confirmed`.
   Placeholders never reach this stage. A Wikidata label search was not added:
   it is neither cheap (two requests per label) nor unique enough without a
   class filter (deliberate shortcut, upgrade: SPARQL with P31 filter).
3. Otherwise the place stays a label entity without coordinates.

A subject concept (stage 2 `candidateOnly`) becomes a place only if its GND
record's `type` contains PlaceOrGeographicName.

Coordinates come only from an authority record, never from a model or from
the institution's own lat/long (ARCHE, MAK), in this order: GND `hasGeometry`;
the GeoNames record (`https://sws.geonames.org/<id>/about.rdf`) of a GeoNames
URI the institution gives; Wikidata P625 of a Wikidata URI the institution
gives or of the Wikidata link in the GND record's own sameAs
(`rule:gnd-sameas-wikidata`); for a GeoNames URI whose record cannot be read,
the Wikidata item that states that GeoNames id in P1566, if exactly one does
(`rule:geonames-wikidata-p1566`). Natural units (rivers, landscapes) get no
point (the Wikidata point of the Mur lies in Salzburg).

Granularity: `rule:gnd-type-granularity` (GRANULARITY), `rule:geonames-feature-
granularity` (feature code), `rule:wikidata-class-granularity` (P31 table),
else the label guess of stage 2 (`rule:label-granularity`). Coordinates
outside the map extent (lat 34-72, lon -25-45) are flagged in the report,
not dropped.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from pipeline._common import (
    OUT,
    canonical_json,
    display_path,
    read_jsonl,
    sample_out,
    sha256_text,
    write_json,
    write_jsonl,
)

USER_AGENT = "crash-hacking-26-pipeline/0.1"
GND_PREFIX = "https://d-nb.info/gnd/"
GEONAMES_PREFIX = "https://sws.geonames.org/"
WIKIDATA_PREFIX = "http://www.wikidata.org/entity/"
CACHE = OUT / "cache"
EXTENT = {"lat": (34.0, 72.0), "lon": (-25.0, 45.0)}
ATTEMPTS = 6

# GND type -> granularity, most specific first (building > street > district
# > settlement > region > country). The mapping per type:
# - BuildingOrMemorial: a building or monument -> building, except where GND
#   files a square or street as a structure: broaderTermInstantial "Platz" or
#   "Straße", or a first name word ending in a street word ("Hauptplatz
#   (Graz)") -> street.
# - WayBorderOrLine: GND's class for streets and ways (observed for
#   "Herrengasse (Graz)") -> street.
# - NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit: a named place
#   inside a settlement -> street if the name holds a street word, else district.
# - TerritorialCorporateBodyOrAdministrativeUnit: -> country when GND also
#   types it `Country`; -> district when it lies inside a settlement, which GND
#   shows by a hierarchicalSuperiorOfPlaceOrGeographicName that is a
#   settlement, a variantName with "/ Bezirk" ("Graz / Bezirk (4)"), or a
#   preferredName "<Settlement>-<X>" or "<Settlement>- <X>" ("Graz-Lend",
#   "Graz- Innere Stadt"); -> settlement otherwise.
# - NaturalGeographicUnit: river, mountain, landscape -> region.
# A record typed only PlaceOrGeographicName gets no granularity.
GRANULARITY_ORDER = (
    "building",
    "street",
    "district",
    "settlement",
    "region",
    "country",
)
STREET_WORDS = (
    "gasse",
    "straße",
    "strasse",
    "platz",
    "weg",
    "kai",
    "allee",
    "ring",
    "gürtel",
    "lände",
    "promenade",
)
WKT_POINT = re.compile(
    r"^\s*Point\s*\(\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)\s*\)\s*$",
    re.IGNORECASE,
)

# Wikidata P31 class -> granularity (rule:wikidata-class-granularity); a class
# not listed gives no granularity. Taken from the items the samples reference.
WIKIDATA_CLASSES = {
    "Q515": "settlement", "Q486972": "settlement", "Q1549591": "settlement", "Q5119": "settlement",
    "Q3957": "settlement", "Q532": "settlement", "Q15284": "settlement", "Q667509": "settlement",
    "Q262166": "settlement", "Q200250": "settlement", "Q1637706": "settlement", "Q1093829": "settlement",
    "Q6256": "country", "Q3624078": "country", "Q7275": "country",
    "Q123705": "district", "Q4286337": "district", "Q1907114": "district",
    "Q41176": "building", "Q16970": "building", "Q33506": "building", "Q2977": "building",
    "Q23413": "building", "Q207694": "building", "Q1060829": "building",
    "Q79007": "street", "Q174782": "street",
    "Q82794": "region", "Q5107": "region", "Q107425": "region", "Q4022": "region", "Q165": "region",
}  # fmt: skip
GN = "{http://www.geonames.org/ontology#}"
WGS = "{http://www.w3.org/2003/01/geo/wgs84_pos#}"


def parse_wkt_point(wkt: str) -> tuple[float, float] | None:
    """(latitude, longitude) from a WKT point, which lists longitude first."""
    match = WKT_POINT.match(wkt)
    if not match:
        return None
    lon, lat = float(match[1]), float(match[2])
    return round(lat, 6), round(lon, 6)


def _has_street_word(text: str) -> bool:
    lowered = unicodedata.normalize("NFC", text).lower()
    return any(word in lowered for word in STREET_WORDS)


def _is_district(
    record: dict,
    superior_is_settlement: Callable[[str], bool],
    settlement_names: frozenset,
) -> bool:
    for superior in record.get("hierarchicalSuperiorOfPlaceOrGeographicName", []):
        sid = gnd_id(superior.get("id", ""))
        if sid and superior_is_settlement(sid):
            return True
    if any("/ Bezirk" in variant for variant in record.get("variantName", [])):
        return True
    prefix = re.match(r"^(.+?)-\s?\S", record.get("preferredName", ""))
    return bool(prefix) and prefix[1] in settlement_names


def granularity(
    record: dict,
    superior_is_settlement: Callable[[str], bool] = lambda _gid: False,
    settlement_names: frozenset = frozenset(),
) -> str | None:
    """Granularity of a GND record by rule:gnd-type-granularity (see GRANULARITY)."""
    types, name = record.get("type", []), record.get("preferredName", "")
    found = set()
    if "BuildingOrMemorial" in types:
        broader = {b.get("label") for b in record.get("broaderTermInstantial", [])}
        first_word = re.split(r"[\s(]", name.strip(), maxsplit=1)[0].lower()
        street_like = bool(broader & {"Platz", "Straße"}) or first_word.endswith(STREET_WORDS)
        found.add("street" if street_like else "building")
    if "WayBorderOrLine" in types:
        found.add("street")
    if "NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit" in types:
        found.add("street" if _has_street_word(name) else "district")
    if "Country" in types:
        found.add("country")
    elif "TerritorialCorporateBodyOrAdministrativeUnit" in types:
        found.add("district" if _is_district(record, superior_is_settlement, settlement_names) else "settlement")
    if "NaturalGeographicUnit" in types:
        found.add("region")
    for level in GRANULARITY_ORDER:
        if level in found:
            return level
    return None


def geonames_granularity(feature_code: str | None) -> str | None:
    """Granularity of a GeoNames feature code ("P.PPLC") by rule:geonames-feature-granularity."""
    if not feature_code:
        return None
    klass, _, code = feature_code.partition(".")
    if klass == "P":
        return "district" if code == "PPLX" else "settlement"
    if klass == "A":
        if code.startswith("PCL"):
            return "country"
        return "region" if code in ("ADM1", "ADM2") else "settlement"
    if klass == "S":
        return "building"
    if klass == "R":
        return "street"
    if klass in ("L", "T", "H", "V", "U"):
        return "region"
    return None


def gnd_id(uri: str) -> str | None:
    return uri[len(GND_PREFIX) :] if uri.startswith(GND_PREFIX) else None


class Fetcher:
    """Sequential, rate-limited HTTP GET with a frozen file cache."""

    def __init__(self, cache_root: Path = CACHE, offline: bool = False, min_interval: float = 0.2) -> None:
        self.cache_root = cache_root
        self.offline = offline
        self.min_interval = min_interval
        self._last = 0.0
        self.stats: Counter = Counter()
        self.errors: list[dict] = []

    def get(self, kind: str, key: str, url: str, as_json: bool = True) -> object | None:
        """The cached body for url (JSON or text), or None for a miss, 404 or failure."""
        path = self.cache_root / kind / f"{key}.json"
        if path.exists():
            self.stats["cache-hit"] += 1
            return json.loads(path.read_text(encoding="utf-8"))["body"]
        if self.offline:
            self.stats["cache-miss-offline"] += 1
            return None
        status, body = self._fetch(url, as_json)
        if status is None:
            return None
        wrapper = {
            "url": url,
            "retrieved": datetime.now(UTC).isoformat(timespec="seconds"),
            "status": status,
            "body": body,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(wrapper, ensure_ascii=False), encoding="utf-8")
        self.stats["fetched"] += 1
        self.stats[f"fetched:{kind}"] += 1
        return body

    def _fetch(self, url: str, as_json: bool) -> tuple[int | None, object | None]:
        accept = "application/json" if as_json else "application/rdf+xml"
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
        # The Wikidata API answered 429 at five requests per second during the S2
        # run, so it gets one request per second and honours Retry-After.
        interval = max(self.min_interval, 1.0) if "wikidata.org/w/api.php" in url else self.min_interval
        for attempt in range(ATTEMPTS):
            wait = interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            retry_after = 0.0
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    raw = response.read().decode("utf-8")
                    return response.status, json.loads(raw) if as_json else raw
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    return 404, None
                if exc.code == 500 and "lobid.org/gnd/" in url and attempt == ATTEMPTS - 1:
                    # lobid answers 500 for ids that are no GND ids (Belvedere files GeoNames
                    # ids under d-nb.info/gnd/); frozen like a 404, so reruns stay offline.
                    return 500, None
                if exc.code not in (429, 500, 502, 503, 504) or attempt == ATTEMPTS - 1:
                    self.errors.append({"url": url, "error": f"HTTP {exc.code}"})
                    return None, None
                header = exc.headers.get("Retry-After", "") if exc.headers else ""
                retry_after = float(header) if header.isdigit() else 0.0
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt == ATTEMPTS - 1:
                    self.errors.append({"url": url, "error": type(exc).__name__})
                    return None, None
            time.sleep(min(max(retry_after, 2**attempt), 60))
        return None, None

    def gnd(self, gid: str) -> dict | None:
        return self.get("lobid", gid, f"https://lobid.org/gnd/{gid}.json")

    def gnd_search(self, label: str) -> dict | None:
        query = urllib.parse.urlencode(
            {
                "q": 'preferredName:"{}"'.format(label.replace('"', '\\"')),
                "filter": "type:PlaceOrGeographicName",
                "format": "json",
                "size": 50,
            }
        )
        url = f"https://lobid.org/gnd/search?{query}"
        return self.get("lobid-search", hashlib.sha1(url.encode("utf-8")).hexdigest(), url)

    def wikidata(self, qid: str) -> dict | None:
        return self.get(
            "wikidata",
            qid,
            f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json",
        )

    def geonames(self, gid: str) -> str | None:
        return self.get("geonames", gid, f"{GEONAMES_PREFIX}{gid}/about.rdf", as_json=False)

    def wikidata_by_geonames(self, gid: str) -> dict | None:
        query = urllib.parse.urlencode(
            {
                "action": "query",
                "list": "search",
                "srsearch": f"haswbstatement:P1566={gid}",
                "format": "json",
            }
        )
        return self.get("wikidata-p1566", gid, f"https://www.wikidata.org/w/api.php?{query}")


def unique_label_match(search_body: dict | None, label: str) -> tuple[str | None, int]:
    """GND id of the single exact preferredName hit, and the number of exact hits."""
    if not search_body:
        return None, 0
    wanted = unicodedata.normalize("NFC", label)
    exact = [
        member["id"]
        for member in search_body.get("member", [])
        if unicodedata.normalize("NFC", member.get("preferredName", "")) == wanted
    ]
    if len(exact) == 1:
        return gnd_id(exact[0]), 1
    return None, len(exact)


def wikidata_coordinates(body: dict | None) -> tuple[float, float] | None:
    if not body:
        return None
    for entity in body.get("entities", {}).values():
        claims = entity.get("claims", {}).get("P625", [])
        ranked = sorted(
            (c for c in claims if c.get("rank") != "deprecated"),
            key=lambda c: c.get("rank") != "preferred",
        )
        for claim in ranked:
            value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
            if value and value.get("globe", "").endswith("/Q2"):
                return round(value["latitude"], 6), round(value["longitude"], 6)
    return None


def wikidata_facts(body: dict | None) -> tuple[str | None, str | None]:
    """(German or English label, granularity from P31) of a Wikidata entity body."""
    if not body:
        return None, None
    for entity in body.get("entities", {}).values():
        labels = entity.get("labels", {})
        label = (labels.get("de") or labels.get("en") or {}).get("value")
        level = None
        for claim in entity.get("claims", {}).get("P31", []):
            qid = (claim.get("mainsnak", {}).get("datavalue", {}).get("value") or {}).get("id")
            candidate = WIKIDATA_CLASSES.get(qid)
            if candidate and (level is None or GRANULARITY_ORDER.index(candidate) < GRANULARITY_ORDER.index(level)):
                level = candidate
        return label, level
    return None, None


def geonames_facts(
    rdf: str | None,
) -> tuple[tuple[float, float] | None, str | None, str | None]:
    """(coordinates, name, feature code) of a GeoNames about.rdf document."""
    if not rdf:
        return None, None, None
    try:
        root = ET.fromstring(rdf)
    except ET.ParseError:
        return None, None, None
    feature = root.find(f"{GN}Feature")
    if feature is None:
        return None, None, None
    lat, lon = feature.findtext(f"{WGS}lat"), feature.findtext(f"{WGS}long")
    code_node = feature.find(f"{GN}featureCode")
    code = None
    if code_node is not None:
        code = code_node.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource", "").rpartition("#")[2] or None
    point = (round(float(lat), 6), round(float(lon), 6)) if lat and lon else None
    return point, feature.findtext(f"{GN}name"), code


def _wikidata_of(record: dict) -> str | None:
    for same in record.get("sameAs", []):
        uri = same.get("id", "")
        if uri.startswith(WIKIDATA_PREFIX):
            return uri
    return None


def _geo_node(point: tuple[float, float], derived_from: str) -> dict:
    return {
        "schema:latitude": point[0],
        "schema:longitude": point[1],
        "kp:origin": "authority",
        "prov:wasDerivedFrom": derived_from,
    }


def _in_extent(geo: dict) -> bool:
    lat, lon = geo["schema:latitude"], geo["schema:longitude"]
    return EXTENT["lat"][0] <= lat <= EXTENT["lat"][1] and EXTENT["lon"][0] <= lon <= EXTENT["lon"][1]


def _new_entity(place_id: str, name: str) -> dict:
    return {
        "@id": place_id,
        "@type": "schema:Place",
        "schema:name": name,
        "schema:sameAs": [],
        "kp:humanVerified": False,
    }


def _append_same(entity: dict, uri: str, origin: str, status: str, producer: str) -> None:
    """Add a sameAs entry once; `kp:producer` names who stated or adopted it (contract proposal)."""
    if all(s["@id"] != uri for s in entity["schema:sameAs"]):
        entity["schema:sameAs"].append(
            {
                "@id": uri,
                "kp:origin": origin,
                "kp:status": status,
                "kp:producer": producer,
            }
        )


def _institution_geo(entity: dict, row: dict) -> None:
    """Keep lat/long the institution delivers (ARCHE entities) in kp:institutionGeo, never in schema:geo.

    Coordinates in schema:geo come only from an authority record. Where the
    institution's entity also names a GND, GeoNames or Wikidata URI, stage 4
    has taken the authority's coordinates already; only an entity without
    authority coordinates keeps the institution's own pair here, marked with
    origin institution and the entity it came from (contract proposal).
    """
    coords = row.get("institutionCoordinates")
    if "schema:geo" in entity or "kp:institutionGeo" in entity or not coords:
        return
    try:
        lat, lon = round(float(coords[0]), 6), round(float(coords[1]), 6)
    except (TypeError, ValueError):
        return
    source = next((u for u in row["institutionIds"] if u.startswith("http")), None)
    entity["kp:institutionGeo"] = {
        "schema:latitude": lat,
        "schema:longitude": lon,
        "kp:origin": "institution",
        "prov:wasDerivedFrom": source,
    }


def _id_rank(place_id: str) -> tuple[int, str]:
    """Sort key of a place id: GND before GeoNames before Wikidata before label ids."""
    order = ("kp:place/gnd-", "kp:place/geonames-", "kp:place/wikidata-")
    rank = next((i for i, prefix in enumerate(order) if place_id.startswith(prefix)), len(order))
    return rank, place_id


def _ordered(entity: dict) -> dict:
    keys = (
        "@id",
        "@type",
        "schema:name",
        "kp:granularity",
        "schema:sameAs",
        "schema:geo",
        "kp:institutionGeo",
        "kp:humanVerified",
    )
    return {k: entity[k] for k in keys if k in entity}


class Reconciler:
    """Resolves place rows to entities; holds the fetcher and the entities built so far."""

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher
        self.entities: dict[str, dict] = {}
        self.gnd_records: dict[str, dict] = {}
        self.geo_rule: dict[str, str] = {}
        self.weight: Counter = Counter()
        self.label_guess: dict[str, str] = {}

    def _geonames_point(self, gid: str) -> tuple[tuple[float, float] | None, str | None, str | None, str]:
        """(point, name, granularity, derivedFrom) of a GeoNames id, with the P1566 fallback."""
        point, name, code = geonames_facts(self.fetcher.geonames(gid))
        if point:
            return point, name, geonames_granularity(code), f"{GEONAMES_PREFIX}{gid}/"
        hits = (self.fetcher.wikidata_by_geonames(gid) or {}).get("query", {}).get("search", [])
        if len(hits) == 1:
            qid = hits[0]["title"]
            body = self.fetcher.wikidata(qid)
            label, level = wikidata_facts(body)
            wpoint = wikidata_coordinates(body)
            if wpoint:
                return (
                    wpoint,
                    name or label,
                    geonames_granularity(code) or level,
                    f"{WIKIDATA_PREFIX}{qid}",
                )
        return None, name, geonames_granularity(code), ""

    def resolve(self, row: dict) -> dict:
        """Resolution of one place row: placeId, isPlace, via, and the entity built or extended."""
        key, label = row["key"], row["reconcileLabel"]
        kind, _, local = key.partition(":")
        authorities = row["authorities"]
        via, gid, gnd_origin = None, None, None
        if kind == "gnd":
            gid, gnd_origin, via = local, "institution", "institution-uri"
        elif kind == "label":
            district = row["granularityGuess"] == "district" and label.startswith("Wien-")
            # GND spells the first district "Wien- Innere Stadt" and the others "Wien-Leopoldstadt".
            candidates = [label, label.replace("Wien-", "Wien- ", 1)] if district else [label]
            gid, hits = None, 0
            for candidate in candidates:
                gid, found = unique_label_match(self.fetcher.gnd_search(candidate), candidate)
                hits = max(hits, found)
                if gid:
                    break
            if gid:
                gnd_origin = "rule"
                via = "rule:vienna-district-gnd" if district else "rule:gnd-exact-unique-label"
            elif row["candidateOnly"]:
                # A subject concept is a place only if the GND place filter finds it.
                return {
                    "placeId": None,
                    "isPlace": False,
                    "via": None,
                    "reason": "no-unique-exact-gnd-match",
                }
            else:
                return self._unresolved(row, f"no-unique-exact-gnd-match ({hits} exact hits)", hits)
        gnd_record = self.fetcher.gnd(gid) if gid else None
        if gid and gnd_record is None:
            if row["candidateOnly"]:
                return {
                    "placeId": None,
                    "isPlace": False,
                    "via": None,
                    "reason": "gnd-record-unavailable",
                }
            if kind == "label":
                return self._unresolved(row, "gnd-record-unavailable", 1)
        types = (gnd_record or {}).get("type", [])
        if row["candidateOnly"] and "PlaceOrGeographicName" not in types:
            return {
                "placeId": None,
                "isPlace": False,
                "via": None,
                "reason": "gnd-type-not-place",
            }

        if gid:
            place_id = f"kp:place/gnd-{gid}"
        elif kind == "geonames":
            place_id, via = f"kp:place/geonames-{local}", "institution-uri"
        else:
            place_id, via = f"kp:place/wikidata-{local}", "institution-uri"
        name = (gnd_record or {}).get("preferredName") or row["name"]
        entity = self.entities.setdefault(place_id, _new_entity(place_id, name))
        if gnd_record:
            self.gnd_records[place_id] = gnd_record
        for uri in row["institutionIds"]:
            if uri.startswith("urn:"):
                _append_same(entity, uri, "institution", "stated-by-source", "kulturpool:edm")
        for uris in authorities.values():
            for uri in uris:
                _append_same(entity, uri, "institution", "stated-by-source", "kulturpool:edm")
        if gid and gnd_origin == "rule":
            # rule:gnd-exact-unique-label / rule:vienna-district-gnd adopt the GND id and confirm the match.
            _append_same(entity, GND_PREFIX + gid, "authority", "confirmed", via)
        self._geo(entity, gnd_record, gid, authorities, kind, local)
        if kind == "geonames":
            self._link_wikidata(entity, local)
        _institution_geo(entity, row)
        self.weight[place_id] += row["mentions"]
        if row["granularityGuess"]:
            self.label_guess.setdefault(place_id, row["granularityGuess"])
        return {"placeId": place_id, "isPlace": True, "via": via, "reason": None}

    def _geo(
        self,
        entity: dict,
        gnd_record: dict | None,
        gid: str | None,
        authorities: dict,
        kind: str,
        local: str,
    ) -> None:
        """Coordinates and authority granularity, in the order of the module docstring."""
        place_id = entity["@id"]
        natural = "NaturalGeographicUnit" in (gnd_record or {}).get("type", [])
        gnd_wikidata = _wikidata_of(gnd_record) if gnd_record else None
        if gnd_wikidata:
            # rule:gnd-sameas-wikidata adopts the GND record's own Wikidata link and confirms it.
            _append_same(
                entity,
                gnd_wikidata,
                "authority",
                "confirmed",
                "rule:gnd-sameas-wikidata",
            )
        if "schema:geo" in entity or natural:
            return
        if gnd_record:
            for geometry in gnd_record.get("hasGeometry", []):
                for wkt in geometry.get("asWKT", []):
                    if point := parse_wkt_point(wkt):
                        entity["schema:geo"] = _geo_node(point, GND_PREFIX + gid)
                        self.geo_rule[place_id] = "gnd-geometry"
                        return
        geonames_ids = [u[len(GEONAMES_PREFIX) :].strip("/") for u in authorities.get("geonames", [])]
        if kind == "geonames" and local not in geonames_ids:
            geonames_ids.insert(0, local)
        for geonames_id in geonames_ids[:1]:
            point, _name, level, derived = self._geonames_point(geonames_id)
            if level and "kp:granularity" not in entity and not gnd_record:
                entity["kp:granularity"] = level
            if point:
                entity["schema:geo"] = _geo_node(point, derived)
                self.geo_rule[place_id] = "geonames" if derived.startswith(GEONAMES_PREFIX) else "geonames-p1566"
                if derived.startswith(WIKIDATA_PREFIX):
                    # rule:geonames-wikidata-p1566: the one item stating this GeoNames id.
                    _append_same(
                        entity,
                        derived,
                        "authority",
                        "confirmed",
                        "rule:geonames-wikidata-p1566",
                    )
                return
        wikidata_ids = [u[len(WIKIDATA_PREFIX) :] for u in authorities.get("wikidata", [])]
        if kind == "wikidata" and local not in wikidata_ids:
            wikidata_ids.insert(0, local)
        if gnd_wikidata:
            wikidata_ids.append(gnd_wikidata[len(WIKIDATA_PREFIX) :])
        for qid in wikidata_ids:
            body = self.fetcher.wikidata(qid)
            _label, level = wikidata_facts(body)
            if level and "kp:granularity" not in entity and not gnd_record:
                entity["kp:granularity"] = level
            if point := wikidata_coordinates(body):
                entity["schema:geo"] = _geo_node(point, WIKIDATA_PREFIX + qid)
                self.geo_rule[place_id] = "wikidata-p625"
                return

    def _link_wikidata(self, entity: dict, geonames_id: str) -> None:
        """rule:geonames-wikidata-p1566: adopt the one Wikidata item that states this GeoNames id.

        The link lets `merge` join a GeoNames place with the GND place that
        names the same Wikidata item, so "Wien" from Mahler (GeoNames) and from
        the Wienbibliothek (GND) become one place.
        """
        if any(s["@id"].startswith(WIKIDATA_PREFIX) for s in entity["schema:sameAs"]):
            return
        hits = (self.fetcher.wikidata_by_geonames(geonames_id) or {}).get("query", {}).get("search", [])
        if len(hits) == 1 and re.fullmatch(r"Q\d+", hits[0].get("title", "")):
            _append_same(
                entity,
                WIKIDATA_PREFIX + hits[0]["title"],
                "authority",
                "confirmed",
                "rule:geonames-wikidata-p1566",
            )

    def merge(self) -> dict[str, str]:
        """Join entities that share an authority URI; returns old id -> surviving id.

        Every authority URI in an entity's sameAs (stated by the institution or
        adopted by a registered rule) counts as identity. The surviving id is the
        one with the most mentions, then the first by GND, GeoNames, Wikidata
        and id order, so that a provider's secondary GND id ("Graz" as a
        corporate body) does not replace the place most records name; it keeps its name,
        coordinates and granularity, and takes the others' sameAs entries and,
        where it has none, their coordinates and granularity.
        """
        parent = {pid: pid for pid in self.entities}

        def find(pid: str) -> str:
            while parent[pid] != pid:
                parent[pid] = parent[parent[pid]]
                pid = parent[pid]
            return pid

        owner: dict[str, str] = {}
        for pid in sorted(self.entities):
            for same in self.entities[pid]["schema:sameAs"]:
                uri = same["@id"]
                if not uri.startswith((GND_PREFIX, GEONAMES_PREFIX, WIKIDATA_PREFIX)):
                    continue
                if uri in owner:
                    a, b = find(owner[uri]), find(pid)
                    if a != b:
                        parent[max(a, b, key=_id_rank)] = min(a, b, key=_id_rank)
                else:
                    owner[uri] = pid
        groups: dict[str, list[str]] = {}
        for pid in sorted(self.entities):
            groups.setdefault(find(pid), []).append(pid)
        remap = {}
        for members in groups.values():
            survivor = min(members, key=lambda pid: (-self.weight[pid], _id_rank(pid)))
            target = self.entities[survivor]
            for pid in sorted(members, key=_id_rank):
                remap[pid] = survivor
                if pid == survivor:
                    continue
                other = self.entities.pop(pid)
                for same in other["schema:sameAs"]:
                    _append_same(
                        target,
                        same["@id"],
                        same["kp:origin"],
                        same["kp:status"],
                        same["kp:producer"],
                    )
                if "schema:geo" not in target and "schema:geo" in other:
                    target["schema:geo"] = other["schema:geo"]
                    self.geo_rule[survivor] = self.geo_rule.get(pid, "merged")
                if "schema:geo" not in target and "kp:institutionGeo" not in target and "kp:institutionGeo" in other:
                    target["kp:institutionGeo"] = other["kp:institutionGeo"]
                if "kp:granularity" not in target and "kp:granularity" in other:
                    target["kp:granularity"] = other["kp:granularity"]
        return remap

    def _unresolved(self, row: dict, reason: str, hits: int) -> dict:
        place_id = f"kp:place/label-{row['slug']}"
        entity = self.entities.setdefault(place_id, _new_entity(place_id, row["name"]))
        for uri in row["institutionIds"]:
            if uri.startswith("urn:"):
                _append_same(entity, uri, "institution", "stated-by-source", "kulturpool:edm")
        _institution_geo(entity, row)
        self.weight[place_id] += row["mentions"]
        if row["granularityGuess"]:
            self.label_guess.setdefault(place_id, row["granularityGuess"])
        return {
            "placeId": place_id,
            "isPlace": True,
            "via": None,
            "reason": reason,
            "exactHits": hits,
        }

    def assign_granularity(self) -> None:
        """Apply rule:gnd-type-granularity once all GND records of the run are known, then the label guess.

        The settlement names for the "<Settlement>-<X>" pattern are the superiors
        a record names plus every unhyphenated administrative unit of the run, so
        the result does not depend on the order in which places were resolved.
        """
        settlement_names = {
            r["preferredName"]
            for r in self.gnd_records.values()
            if "TerritorialCorporateBodyOrAdministrativeUnit" in r.get("type", [])
            and "Country" not in r.get("type", [])
            and "-" not in r.get("preferredName", "")
        }

        def superior_is_settlement(gid: str) -> bool:
            types = (self.fetcher.gnd(gid) or {}).get("type", [])
            return "TerritorialCorporateBodyOrAdministrativeUnit" in types and "Country" not in types

        for place_id, record in self.gnd_records.items():
            superiors = {
                s["label"] for s in record.get("hierarchicalSuperiorOfPlaceOrGeographicName", []) if s.get("label")
            }
            level = granularity(record, superior_is_settlement, frozenset(settlement_names | superiors))
            if level:
                self.entities[place_id]["kp:granularity"] = level
        for place_id, entity in self.entities.items():
            label_level = self.label_guess.get(place_id)
            if "kp:granularity" not in entity and label_level:
                entity["kp:granularity"] = label_level  # rule:label-granularity
            elif label_level in ("country", "region") and entity.get("kp:granularity") == "settlement":
                # GND types a Land ("Oberösterreich") as an administrative unit like a town;
                # the label table of stage 2 knows it is a region.
                entity["kp:granularity"] = label_level


def run(sample: str, offline: bool = False, fetcher: Fetcher | None = None) -> dict:
    """Resolve every distinct place of a sample and write entities and resolution."""
    out = sample_out(sample)
    fetcher = fetcher or Fetcher(offline=offline)
    reconciler = Reconciler(fetcher)
    resolution: dict[str, dict] = {}
    unresolved: list[dict] = []
    via_counts, not_places = Counter(), []
    rows = list(read_jsonl(out / "places.jsonl"))
    for row in rows:
        result = reconciler.resolve(row)
        resolution[row["key"]] = result
        via_counts[result["via"] or ("not-a-place" if not result["isPlace"] else "unresolved")] += 1
        if not result["isPlace"]:
            not_places.append(row["name"])
        elif result["via"] is None:
            unresolved.append(
                {
                    "key": row["key"],
                    "name": row["name"],
                    "mentions": row["mentions"],
                    "reason": result["reason"],
                    "exactHits": result.get("exactHits", 0),
                    "providers": row["byProvider"],
                }
            )
    reconciler.assign_granularity()
    remap = reconciler.merge()
    for result in resolution.values():
        if result["placeId"]:
            result["placeId"] = remap[result["placeId"]]
            result["hasGeo"] = "schema:geo" in reconciler.entities[result["placeId"]]
    entities = [_ordered(reconciler.entities[pid]) for pid in sorted(reconciler.entities)]
    write_jsonl(out / "entities.jsonl", entities)
    write_json(out / "resolution.json", dict(sorted(resolution.items())))
    write_jsonl(
        out / "unresolved.jsonl",
        sorted(unresolved, key=lambda u: (-u["mentions"], u["key"])),
    )
    outside = [e for e in entities if "schema:geo" in e and not _in_extent(e["schema:geo"])]
    report = {
        "sample": sample,
        "placeKeys": len(rows),
        "resolvedVia": dict(via_counts.most_common()),
        "entities": len(entities),
        "entitiesWithGeo": sum(1 for e in entities if "schema:geo" in e),
        "entitiesMergedBySharedUri": sum(1 for old, new in remap.items() if old != new),
        "entitiesWithInstitutionGeoOnly": sum(1 for e in entities if "kp:institutionGeo" in e),
        "institutionGeoOnly": sorted(e["schema:name"] for e in entities if "kp:institutionGeo" in e)[:50],
        "geoFrom": dict(Counter(reconciler.geo_rule.values()).most_common()),
        "byGranularity": dict(Counter(e.get("kp:granularity") or "none" for e in entities).most_common()),
        "subjectCandidatesNotPlaces": len(not_places),
        "outsideMapExtent": [
            {
                "id": e["@id"],
                "name": e["schema:name"],
                "geo": [
                    e["schema:geo"]["schema:latitude"],
                    e["schema:geo"]["schema:longitude"],
                ],
            }
            for e in outside
        ],
        "mapExtent": EXTENT,
        "topUnresolved": sorted(unresolved, key=lambda u: (-u["mentions"], u["key"]))[:30],
        "http": dict(sorted(fetcher.stats.items())),
        "httpErrors": fetcher.errors,
    }
    write_json(out / "reconcile-report.json", report)
    digest = sha256_text(canonical_json(resolution))
    write_json(
        out / "reconcile-run.json",
        {
            "@id": f"kp:run/{sample}-reconcile-{digest[:12]}",
            "@type": "prov:Activity",
            "kp:producer": sorted({r["via"] for r in resolution.values() if r.get("via")}),
            "kp:model": None,
            "kp:resolutionSha256": digest,
            "prov:startedAtTime": None,
            "kp:cache": display_path(fetcher.cache_root),
        },
    )
    return report
