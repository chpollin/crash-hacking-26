"""Reconcile the institution's place mentions to GND and Wikidata, with frozen lookups.

Input: `data/spacetime/records/<source>.jsonl`. Output, per source so that
sources can be rerun independently:
- `data/spacetime/entities-<source>.jsonl`, place entities in the contract shape;
- `data/spacetime/resolution-<source>.json`, mention key to place id, so that
  the build can attach statements without repeating the decisions;
- `data/spacetime/unresolved-<source>.jsonl`, labels and candidates left open.

Raw authority responses are cached under `data/spacetime/cache/` wrapped with
url, status and retrieval time; `--offline` reads only that cache and treats a
miss as unresolved, so reruns need no network. Requests are sequential,
at most five per second, with timeouts and backoff on transient errors
(python-style, HTTP und Harvesting; stdlib urllib on purpose).

Rules, each registered in `schema/producers.py`:
- A GND exactMatch given by the institution enters sameAs with origin
  `institution`, status `stated-by-source`. A subject concept becomes a place
  only if its GND record's `type` contains `PlaceOrGeographicName`.
- `rule:gnd-exact-unique-label`: a label without authority URI matches only
  if exactly one lobid hit within PlaceOrGeographicName has a preferredName
  equal to the label (NFC, case-sensitive); sameAs origin `authority`,
  status `confirmed`. The search reads the first 50 hits ranked by lobid; a
  homonym ranked lower would be missed (deliberate shortcut, upgrade: page
  through `totalItems`).
- `rule:gnd-sameas-wikidata`: the Wikidata link a GND record states in its
  own sameAs enters with origin `authority`, status `confirmed`.
- Coordinates only from GND `hasGeometry` (WKT "Point ( lon lat )") or, via
  that confirmed Wikidata link, from Wikidata P625; never from a model.
- `rule:gnd-type-granularity` maps GND types to granularity, see GRANULARITY.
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
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from pipeline._common import OUT, read_jsonl, slugify, write_json, write_jsonl

USER_AGENT = "crash-hacking-26-pipeline/0.1"
GND_PREFIX = "https://d-nb.info/gnd/"
WIKIDATA_PREFIX = "http://www.wikidata.org/entity/"
CACHE = OUT / "cache"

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
GRANULARITY_ORDER = ("building", "street", "district", "settlement", "region", "country")
STREET_WORDS = ("gasse", "straße", "strasse", "platz", "weg", "kai", "allee", "ring", "gürtel", "lände", "promenade")
WKT_POINT = re.compile(r"^\s*Point\s*\(\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)\s*\)\s*$", re.IGNORECASE)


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


def _is_district(record: dict, superior_is_settlement: Callable[[str], bool], settlement_names: frozenset) -> bool:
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

    def get(self, kind: str, key: str, url: str) -> dict | None:
        """The cached JSON body for url, or None for a miss, 404 or failure."""
        path = self.cache_root / kind / f"{key}.json"
        if path.exists():
            self.stats["cache-hit"] += 1
            return json.loads(path.read_text(encoding="utf-8"))["body"]
        if self.offline:
            self.stats["cache-miss-offline"] += 1
            return None
        status, body = self._fetch(url)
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
        return body

    def _fetch(self, url: str) -> tuple[int | None, dict | None]:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        for attempt in range(4):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    return response.status, json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    return 404, None
                if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                    self.errors.append({"url": url, "error": f"HTTP {exc.code}"})
                    return None, None
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt == 3:
                    self.errors.append({"url": url, "error": type(exc).__name__})
                    return None, None
            time.sleep(2**attempt)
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
        return self.get("wikidata", qid, f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json")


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
            (c for c in claims if c.get("rank") != "deprecated"), key=lambda c: c.get("rank") != "preferred"
        )
        for claim in ranked:
            value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
            if value and value.get("globe", "").endswith("/Q2"):
                return round(value["latitude"], 6), round(value["longitude"], 6)
    return None


def _wikidata_of(record: dict) -> str | None:
    for same in record.get("sameAs", []):
        uri = same.get("id", "")
        if uri.startswith(WIKIDATA_PREFIX):
            return uri
    return None


def _geo(fetcher: Fetcher, gid: str, record: dict) -> tuple[dict | None, str | None]:
    """Coordinates from the GND record, else from its Wikidata sameAs."""
    wikidata = _wikidata_of(record)
    # A river or landscape has no meaningful single point: Wikidata P625 for
    # the Mur lies in Salzburg, far from the Graz photographs that name it.
    # Shortcut: natural units get no point; the upgrade is a line/area geometry
    # or a point clipped to the co-occurring settlement.
    if "NaturalGeographicUnit" in record.get("type", []):
        return None, wikidata
    for geometry in record.get("hasGeometry", []):
        for wkt in geometry.get("asWKT", []):
            point = parse_wkt_point(wkt)
            if point:
                return _geo_node(point, GND_PREFIX + gid), None
    if wikidata:
        point = wikidata_coordinates(fetcher.wikidata(wikidata[len(WIKIDATA_PREFIX) :]))
        if point:
            return _geo_node(point, wikidata), wikidata
    return None, wikidata


def _geo_node(point: tuple[float, float], derived_from: str) -> dict:
    return {
        "schema:latitude": point[0],
        "schema:longitude": point[1],
        "kp:origin": "authority",
        "prov:wasDerivedFrom": derived_from,
    }


def mention_key(mention: dict) -> str:
    gnd = next((g for uri in mention["authority"] if (g := gnd_id(uri))), None)
    return f"gnd:{gnd}" if gnd else f"label:{mention['label']}"


def reconcile(source: str, offline: bool = False, fetcher: Fetcher | None = None) -> dict:
    """Resolve every mention of a source's records and write entities."""
    fetcher = fetcher or Fetcher(offline=offline)
    records = list(read_jsonl(OUT / "records" / f"{source}.jsonl"))
    mentions_by_key: dict[str, list[dict]] = {}
    for record in records:
        for mention in record["placeMentions"]:
            mentions_by_key.setdefault(mention_key(mention), []).append(mention)

    places: dict[str, dict] = {}
    resolution: dict[str, dict] = {}
    unresolved: list[dict] = []
    not_places: list[str] = []
    gnd_records: dict[str, dict] = {}
    for key in sorted(mentions_by_key):
        mentions = mentions_by_key[key]
        label = mentions[0]["label"]
        is_candidate = all(m["candidate"] for m in mentions)
        gid, gnd_origin = None, None
        if key.startswith("gnd:"):
            gid, gnd_origin = key[4:], "institution"
        else:
            gid, hits = unique_label_match(fetcher.gnd_search(label), label)
            if gid:
                gnd_origin = "rule"
            else:
                unresolved.append({"label": label, "reason": "no-unique-exact-gnd-match", "exactHits": hits})
        record = fetcher.gnd(gid) if gid else None
        if gid and record is None:
            unresolved.append({"label": label, "gnd": GND_PREFIX + gid, "reason": "gnd-record-unavailable"})
            if is_candidate:
                resolution[key] = {"placeId": None, "isPlace": False, "reason": "gnd-record-unavailable"}
                continue
        types = record.get("type", []) if record else []
        if is_candidate and "PlaceOrGeographicName" not in types:
            not_places.append(label)
            resolution[key] = {"placeId": None, "isPlace": False, "reason": "gnd-type-not-place"}
            continue
        place_id = f"kp:place/gnd-{gid}" if gid else f"kp:place/label-{slugify(label)}"
        entity = places.setdefault(place_id, _new_entity(place_id, record, label))
        if record:
            gnd_records[place_id] = record
        _add_same_as(entity, mentions, gid, gnd_origin)
        if record and "schema:geo" not in entity:
            geo, _ = _geo(fetcher, gid, record)
            wikidata = _wikidata_of(record)
            if wikidata:
                # rule:gnd-sameas-wikidata adopts the GND record's own Wikidata link
                # and confirms it, so coordinates derived from it rest on a confirmed link.
                _append_same(entity, wikidata, "authority", "confirmed")
            if geo:
                entity["schema:geo"] = geo
        resolution[key] = {"placeId": place_id, "isPlace": True, "gndProducer": gnd_origin}

    _assign_granularity(places, gnd_records, fetcher)
    entities = [_ordered(places[pid]) for pid in sorted(places)]
    write_jsonl(OUT / f"entities-{source}.jsonl", entities)
    write_json(OUT / f"resolution-{source}.json", resolution)
    write_jsonl(OUT / f"unresolved-{source}.jsonl", unresolved)
    return {
        "source": source,
        "mentionKeys": len(mentions_by_key),
        "places": len(entities),
        "placesWithGeo": sum(1 for e in entities if "schema:geo" in e),
        "byGranularity": dict(Counter(e.get("kp:granularity") or "none" for e in entities)),
        "unresolved": unresolved,
        "subjectCandidatesNotPlaces": sorted(not_places),
        "http": dict(fetcher.stats),
        "httpErrors": fetcher.errors,
    }


def _assign_granularity(places: dict[str, dict], gnd_records: dict[str, dict], fetcher: Fetcher) -> None:
    """Apply rule:gnd-type-granularity once all GND records of the run are known.

    The settlement names for the "<Settlement>-<X>" pattern are the superiors
    a record names plus every unhyphenated administrative unit of the run, so
    the result does not depend on the order in which places were resolved.
    """
    settlement_names = {
        r["preferredName"]
        for r in gnd_records.values()
        if "TerritorialCorporateBodyOrAdministrativeUnit" in r.get("type", [])
        and "Country" not in r.get("type", [])
        and "-" not in r.get("preferredName", "")
    }

    def superior_is_settlement(gid: str) -> bool:
        types = (fetcher.gnd(gid) or {}).get("type", [])
        return "TerritorialCorporateBodyOrAdministrativeUnit" in types and "Country" not in types

    for place_id, record in gnd_records.items():
        superiors = {
            s["label"] for s in record.get("hierarchicalSuperiorOfPlaceOrGeographicName", []) if s.get("label")
        }
        level = granularity(record, superior_is_settlement, frozenset(settlement_names | superiors))
        if level:
            places[place_id]["kp:granularity"] = level


def _new_entity(place_id: str, record: dict | None, label: str) -> dict:
    return {
        "@id": place_id,
        "@type": "schema:Place",
        "schema:name": (record or {}).get("preferredName") or label,
        "schema:sameAs": [],
        "kp:humanVerified": False,
    }


def _append_same(entity: dict, uri: str, origin: str, status: str) -> None:
    if all(s["@id"] != uri for s in entity["schema:sameAs"]):
        entity["schema:sameAs"].append({"@id": uri, "kp:origin": origin, "kp:status": status})


def _add_same_as(entity: dict, mentions: list[dict], gid: str | None, gnd_origin: str | None) -> None:
    for urn in sorted({m["urn"] for m in mentions if m.get("urn")}):
        _append_same(entity, urn, "institution", "stated-by-source")
    for uri in sorted({u for m in mentions for u in m["authority"] if not u.startswith(GND_PREFIX)}):
        _append_same(entity, uri, "institution", "stated-by-source")
    if gid and gnd_origin == "institution":
        _append_same(entity, GND_PREFIX + gid, "institution", "stated-by-source")
    elif gid:
        # rule:gnd-exact-unique-label adopts the authority id and confirms the match.
        _append_same(entity, GND_PREFIX + gid, "authority", "confirmed")


def _ordered(entity: dict) -> dict:
    keys = ("@id", "@type", "schema:name", "kp:granularity", "schema:sameAs", "schema:geo", "kp:humanVerified")
    return {k: entity[k] for k in keys if k in entity}


def entities_path(source: str) -> Path:
    return OUT / f"entities-{source}.jsonl"
