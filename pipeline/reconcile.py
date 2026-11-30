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
and give identical output. Requests are sequential and
at least one second apart (API courtesy, CLAUDE.md; every answer is cached), with
timeouts and backoff (stdlib urllib on purpose, python-style HTTP).

Order per place key, first match wins:
1. An authority URI the institution delivers (key `gnd:`, `geonames:`,
   `wikidata:`): sameAs origin `institution`, status `stated-by-source`.
2. A cleaned label without URI: `rule:gnd-exact-unique-label` (exactly one
   lobid hit within PlaceOrGeographicName whose preferredName equals the label,
   NFC, case-sensitive), or `rule:vienna-district-gnd` for Vienna district
   labels rewritten to the GND form "Wien-<Bezirk>" in stage 2 (same match
   test). The exact hit must also be unique among its competitors: a keyword
   query on preferredName and variantName (`gnd_label_candidates`, every page
   read) returns every GND place named the label or "label (qualifier)", and a
   settlement-like homonym ("Zimpel (Breslau)" against "Zimpel", Maribor's
   variant "Marburg (Maribor)") leaves the label unresolved, reason
   `competing-gnd-candidates`; see `competing_candidates` for what does not
   compete. When the phrase search's first page holds no exact hit but more
   pages exist, the keyword query finds the exact name wherever it ranks.
   Both rules adopt the GND id with origin `rule`, status `proposal`: a rule
   never confirms its own match (knowledge/data-model.md, Statement).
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

Hierarchy (`kp:within`, ZOOM-01): after the merge every entity asks its
authority for its direct parent, in this order: Wikidata P131 (else P17) of
its Wikidata link, the GeoNames parentADM4...parentCountry chain of its
GeoNames link, the GND superior relations (hierarchicalSuperiorOf..., then
broaderTermPartitive). A parent the run does not hold yet is materialised as
an entity with name, granularity and authority coordinates, with a sameAs by
`rule:authority-within`; a parent Wikidata names by P227 or P1566 that the run
holds under its GND or GeoNames id is that entity. The chain is followed to
the country, at most WITHIN_MAX_DEPTH steps, never through a cycle. A label
that names its own parent ("Neutorgasse (Graz)", a Vienna district) gets an
institution link to the resolved parent label; a Graz Museum subject concept
GND does not know becomes a place without coordinates when its qualifier
resolves to a place. kp:within never moves a record: it only adds coarser
levels for zooming.

Granularity: `rule:gnd-type-granularity` (GRANULARITY), `rule:geonames-feature-
granularity` (feature code), `rule:wikidata-class-granularity` (P31 table),
else the label guess of stage 2 (`rule:label-granularity`). Coordinates
outside the map extent (lat 34-72, lon -25-45) are flagged in the report,
not dropped.
"""

from __future__ import annotations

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
    slugify,
    write_json,
    write_jsonl,
)
from pipeline.recontest import (
    GND_AREA,
    PROVIDER_STATE,
    STATES,
    decide,
    gnd_granularity,
    gnd_in_austria,
    gnd_in_state,
    in_extent,
    settle,
)
from schema.producers import LEVEL_RANK, MUNICIPAL_UNIT_RULE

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
    # First-level divisions a GND record types like a town (fix round 2: Bretagne, Graubünden,
    # Latium, Südtirol, Sizilien), historical and cultural regions, islands, and an Austrian district.
    "Q36784": "region", "Q23058": "region", "Q16110": "region", "Q15089": "region", "Q1710033": "region",
    "Q3502482": "region", "Q1620908": "region", "Q23442": "region", "Q871419": "region",
    "Q262882": "settlement", "Q925381": "settlement", "Q13539802": "settlement",
}  # fmt: skip
# rule:gnd-exact-unique-label: the label query is paged LABEL_PAGE_SIZE at a time.
LABEL_PAGE_SIZE = 100
LABEL_MAX_PAGES = 10
QUALIFIED_NAME = re.compile(r"^(?P<base>.+?)\s+\((?P<qualifier>[^()]+)\)$")
COMPETITOR_TYPES = frozenset(
    {
        "TerritorialCorporateBodyOrAdministrativeUnit",
        "NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit",
        "BuildingOrMemorial",
        "WayBorderOrLine",
    }
)
CONTAINER_TYPES = frozenset({"AdministrativeUnit", "MemberState", "Country", "ReligiousTerritory"})
# Types that say nothing about the kind of place: a record typed only so may be a settlement.
GENERIC_TYPES = frozenset({"PlaceOrGeographicName", "AuthorityResource"})
# A qualifier that names a locality ("Tirol (Ort)") marks a settlement homonym, never a part of a state.
LOCALITY_QUALIFIER = re.compile(r"^(?:Ort|Dorf|Gemeinde|Stadt|Markt|Weiler)\b")
SUPERIOR_KEYS = ("hierarchicalSuperiorOfPlaceOrGeographicName", "broaderTermPartitive")
# A label with GND homonyms resolves by the provider's region (fix round 2, approved by the
# orchestrator as a registered rule): the tiers of pipeline/recontest.py `decide`.
REGION_RULE = "rule:gnd-provider-region"
NON_COMPETING_QUALIFIER = re.compile(
    r"Region|Sektor|Bezirk|Kreis|Fluss|^Gau$|^(?:Nord|Süd|Ost|West|Mitte|Zentrum)(?:ost|west)?$", re.IGNORECASE
)
# kp:within (ZOOM-01): the direct parent comes from Wikidata P131 (else P17), then
# the GeoNames parentADM chain, then the GND superior relations; WITHIN_RULE names
# the step in the sameAs entry of each enclosing place it materialises.
WITHIN_RULE = "rule:authority-within"
AUTHORITY_PREFIXES = (GND_PREFIX, GEONAMES_PREFIX, WIKIDATA_PREFIX)
WITHIN_MAX_DEPTH = 8
# rule:gnd-unqualified-name: among a label's GND homonyms, the one named exactly the label wins
# when every competitor matches only through a qualified name ("Berlin (Seedorf, Segeberg)",
# "Rom (Proßnitz)") and it is a settlement or country with a point in the map extent.
UNQUALIFIED_RULE = "rule:gnd-unqualified-name"
# GND relations that name an earlier, later or temporary name of the same place (Feldsberg and
# Valtice, Penzing and Wien-Penzing): co-referent candidates for the coordinate preference.
COREFERENCE_KEYS = ("precedingPlaceOrGeographicName", "succeedingPlaceOrGeographicName",
                    "temporaryNameOfThePlaceOrGeographicName")  # fmt: skip
AUSTRIAN_LAND_CODE = re.compile(r"^XA-AT-\d$")
# rule:institution-link-doubt: an authority URI the institution delivers is doubted when the
# institution's own coordinates lie farther than DOUBT_KM from the authority's point, or when no
# name of the authority record shares a token with the institution's labels (Aldeburgh ->
# GeoNames "Buenos Aires"). A fixed radius is a shortcut; upgrade: a radius by granularity.
DOUBT_RULE = "rule:institution-link-doubt"
DOUBT_KM = 100.0
# Words that two place names share without naming the same place ("Sankt", "Bad", articles), and
# the names of federal states and of Austria, which name an enclosing place ("Theater an der Wien",
# "Lienz, Tirol"): the name test leaves them out (`_shares_name`).
GENERIC_TOKENS = frozenset({"sankt", "saint", "sainte", "san", "santa", "santo", "bad", "der", "die", "das", "dem",
                            "den", "des", "bei", "und", "von", "vom", "zum", "zur", "ober", "unter", "nieder", "markt",
                            "stadt", "gemeinde", "the", "del", "della", "les", "sur"})  # fmt: skip
ENCLOSING_TOKENS = frozenset({"wien", "salzburg", "tirol", "steiermark", "karnten", "burgenland", "vorarlberg",
                              "niederosterreich", "oberosterreich", "osterreich", "austria"})  # fmt: skip
# Institution coordinates closer than this to a doubted authority's point copy that point: they are
# no evidence of the institution's own (Aldeburgh carries Buenos Aires' GeoNames point).
ECHO_KM = 1.0
# Same-place units: a municipality-level administrative unit (GeoNames A.ADM2 to A.ADM5) that
# holds a settlement of its name and centres within SAME_PLACE_KM of it is that settlement's
# municipality, one place with it (Gemeente Amsterdam, the commune Paris). First-level divisions
# (A.ADM1: Land Salzburg, Istanbul province, Brazilian states) stay apart, and so do units that
# centre away from the city (Provinz Antwerpen 32 km, Regierungsbezirk Münster 13 km). The radius
# is a shortcut; upgrade: the unit's Wikidata class hierarchy (P279* municipality).
SAME_PLACE_KM = 10.0
MUNICIPAL_CODE = re.compile(r"^A\.ADM[2-5]$")
# Countries where a GeoNames alternateName without xml:lang is the local, German name ("Wien",
# "Bezirk Bludenz").
GERMAN_SPEAKING = frozenset({"AT", "DE", "CH", "LI"})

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
        return "country"  # explicit, also beside NaturalGeographicUnit ("Irland")
    if "TerritorialCorporateBodyOrAdministrativeUnit" in types and "NaturalGeographicUnit" in types:
        return "region"  # "Iberische Halbinsel": the town heuristic does not apply to a natural unit
    if "TerritorialCorporateBodyOrAdministrativeUnit" in types:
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

    def __init__(self, cache_root: Path = CACHE, offline: bool = False, min_interval: float = 1.0) -> None:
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
        # One request per second for every host (CLAUDE.md); Retry-After is honoured below.
        for attempt in range(ATTEMPTS):
            wait = self.min_interval - (time.monotonic() - self._last)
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

    def gnd_label_candidates(self, label: str) -> list[dict] | None:
        """Every GND place whose preferred or variant name is the label or "label (qualifier)".

        The keyword fields match whole names, so the hits are few; all pages are
        read (LABEL_PAGE_SIZE each, at most LABEL_MAX_PAGES). None when a page is
        missing (offline miss or HTTP failure), so the caller cannot mistake a
        gap for uniqueness.
        """
        phrase = label.replace("\\", "\\\\").replace('"', '\\"')
        prefix = "".join(c if c.isalnum() else "\\" + c for c in label) + r"\ \(*"
        query = (
            f'preferredName.keyword:"{phrase}" OR variantName.keyword:"{phrase}" '
            f"OR preferredName.keyword:{prefix} OR variantName.keyword:{prefix}"
        )
        members: list[dict] = []
        for page in range(LABEL_MAX_PAGES):
            params = {"q": query, "filter": "type:PlaceOrGeographicName", "format": "json", "size": LABEL_PAGE_SIZE}
            if page:
                params["from"] = page * LABEL_PAGE_SIZE
            url = f"https://lobid.org/gnd/search?{urllib.parse.urlencode(params)}"
            body = self.get("lobid-label", hashlib.sha1(url.encode("utf-8")).hexdigest(), url)
            if not isinstance(body, dict):
                return None
            members.extend(body.get("member", []))
            if len(members) >= body.get("totalItems", 0) or not body.get("member"):
                return members
        self.stats["label-candidates-truncated"] += 1
        return members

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


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _outside_extent(member: dict) -> bool:
    """Whether a GND record lies outside the map extent (knowledge/plan.md, Map).

    Its own point decides; without one, GND area codes that all name America
    (XD) or Oceania (XE) do ("Berlin (Ontario)", XD-CA), because no part of
    those continents lies in the extent.
    """
    for geometry in member.get("hasGeometry", []):
        for wkt in geometry.get("asWKT", []):
            if point := parse_wkt_point(wkt):
                return not (EXTENT["lat"][0] <= point[0] <= EXTENT["lat"][1] and EXTENT["lon"][0] <= point[1] <= EXTENT["lon"][1])
    areas = _area_codes(member)
    return bool(areas) and all(a.startswith(("XD-", "XE-")) for a in areas)


def competing_candidates(members: list[dict], label: str, exact_id: str) -> list[str]:
    """GND ids, other than the exact preferredName hit, that the label could equally name.

    A competitor is a GND record that may be a settlement (COMPETITOR_TYPES, or
    no specific type at all: "Bernhardsthal (Neuhaus am Rennweg)"; none of
    CONTAINER_TYPES) whose preferred or variant name is the label itself or
    the label with a qualifier, "Zimpel (Breslau)" against "Zimpel". Not
    competing: GND's region and direction constructs of the same place ("Wien
    (Region, Nordost)", "Berlin (Ost)"), qualifiers with digits (periods and
    district numbers, "Graz (9. Bezirk)"), districts of the place named
    "<label>-<Part>" that GND types as a small unit or places under the exact
    hit ("Hamburg-Altstadt", not "Marseille-en-Beauvaisis"), natural units
    ("Wien (Fluss)") and administrative containers named after the place
    ("Landkreis Salzburg"), places whose own GND point lies outside the map
    extent ("Paris (Ontario)": the map decision of knowledge/plan.md bounds what
    a label can mean), and, when the exact hit is a state (GND type Country or
    MemberState: Wien, Berlin, Deutschland), its qualified forms for historical
    and partial territories of that state ("Deutschland (Östliche Länder)"):
    those whose qualifier names no locality and that share a GND area code with
    the state, or any such form of a Country. "Berlin (Seedorf, Segeberg)"
    (XA-DE-SH against XA-DE-BE) and "Tirol (Ort)" compete.
    """
    wanted = _nfc(label)
    exact = next((m for m in members if m.get("id") == exact_id), {})
    exact_types = set(exact.get("type", []))
    state = bool({"Country", "MemberState"} & exact_types)
    exact_areas = _area_codes(exact)
    found = []
    for member in members:
        if _outside_extent(member):
            continue
        if member.get("id") == exact_id or member.get("id") in found:
            continue
        types = set(member.get("type", []))
        specific = types - GENERIC_TYPES
        if types & CONTAINER_TYPES or (specific and not specific & COMPETITOR_TYPES):
            continue
        preferred = _nfc(member.get("preferredName", ""))
        own = QUALIFIED_NAME.match(preferred)
        if own and own["base"] == wanted and not _competing_qualifier(own["qualifier"]):
            continue  # a part or period of the place itself
        if (
            state
            and own
            and not LOCALITY_QUALIFIER.match(own["qualifier"])
            and ("Country" in exact_types or _area_codes(member) & exact_areas)
        ):
            continue  # a historical or partial territory of the state
        part_of = exact_id in {s.get("id") for key in SUPERIOR_KEYS for s in member.get(key, [])}
        district = "NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit" in types or part_of
        if re.match(rf"{re.escape(wanted)}-\s?[A-ZÄÖÜ]", preferred) and district:
            continue  # "Hamburg-Altstadt": a district of the place itself
        for name in [member.get("preferredName", ""), *member.get("variantName", [])]:
            name = _nfc(name)
            qualified = QUALIFIED_NAME.match(name)
            if name == wanted or (qualified and qualified["base"] == wanted and _competing_qualifier(qualified["qualifier"])):
                found.append(member["id"])
                break
    return found


def _area_codes(member: dict) -> set[str]:
    return {a.get("id", "").removeprefix(GND_AREA) for a in member.get("geographicAreaCode", [])}


def region_candidate(member: dict) -> dict:
    """A GND record in the shape `recontest.decide` reads: id, area codes, point, granularity."""
    point = next(
        (pt for g in member.get("hasGeometry", []) for wkt in g.get("asWKT", []) if (pt := parse_wkt_point(wkt))),
        None,
    )
    return {
        "id": gnd_id(member.get("id", "")),
        "areaCodes": sorted(_area_codes(member)),
        "coords": list(point) if point else None,
        "granularity": gnd_granularity(member),
    }


def unqualified_pick(members: list[dict], label: str, candidates: list[dict]) -> str | None:
    """rule:gnd-unqualified-name: the GND id of the one candidate named exactly the label, when
    every other candidate matches the label only through a qualified name and the one is a
    settlement or country with a point in the map extent; else None."""
    wanted = _nfc(label)
    named = {gnd_id(m.get("id", "")): m for m in members}
    exact = [c for c in candidates if _nfc(named.get(c["id"], {}).get("preferredName", "")) == wanted]
    if len(exact) != 1:
        return None
    one = exact[0]
    if one["granularity"] not in ("settlement", "country") or not one["coords"] or not in_extent(one["coords"]):
        return None
    for c in candidates:
        if c["id"] == one["id"]:
            continue
        member = named.get(c["id"], {})
        if any(_nfc(n) == wanted for n in [member.get("preferredName", ""), *member.get("variantName", [])]):
            return None
    return one["id"]


def _region_doubt(decision: dict, candidates: list[dict], exact: set[str]) -> str | None:
    """Why a pick of `recontest.decide` does not meet the approved rule, or None.

    The rule has four tiers (the state the record text names after the label,
    the provider's state, Austria, the only candidate in the map extent). `decide` reads a missing point as outside the extent and adds a
    tier-less fallback. A pick is dropped when it rests on the fallback
    ("Ägypten" -> Vereinigte Arabische Republik), when the map-extent tier
    counted a candidate without a point whose area codes may lie in Europe
    ("Galizien" -> Galicien in Spain, while the crown land has no point), or when
    "single settlement" passed over the candidate named exactly the label
    ("Monaco" -> München by its variant name "Monaco").
    """
    rule = decision["rule"]
    if not rule.startswith(("text-state", "provider-state", "austria", "map-extent")):
        return "no-tier"
    if rule.startswith("map-extent") and any(
        c["id"] != decision["pick"] and not c["coords"] and (not c["areaCodes"] or any(a.startswith("XA") for a in c["areaCodes"]))
        for c in candidates
    ):
        return "position-unknown"
    if rule.endswith("single-settlement") and exact and decision["pick"] not in exact:
        return "exact-name-passed-over"
    return None


def km(a: tuple[float, float] | list[float], b: tuple[float, float] | list[float]) -> float:
    """Great-circle distance in km between two (latitude, longitude) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def name_tokens(text: str) -> set[str]:
    """Casefolded words of three or more letters, without diacritics: "St. Pölten" -> {"polten"}."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return {t for t in re.findall(r"[^\W\d_]+", plain.casefold()) if len(t) >= 3}


def _shares_name(labels: list[str], names: list[str]) -> bool:
    """Whether a label and an authority name share a word, compared without GENERIC_TOKENS and,
    where both sides keep a word without them, without ENCLOSING_TOKENS: "Theater an der Wien" and
    "Wien (Fluss)" share none, "Wien 1." and "Wien-Innere Stadt" share "wien". A side without any word
    leaves nothing to compare (True)."""
    label_words = set().union(set(), *map(name_tokens, labels)) - GENERIC_TOKENS
    name_words = set().union(set(), *map(name_tokens, names)) - GENERIC_TOKENS
    if not label_words or not name_words:
        return True
    if label_words - ENCLOSING_TOKENS and name_words - ENCLOSING_TOKENS:
        label_words, name_words = label_words - ENCLOSING_TOKENS, name_words - ENCLOSING_TOKENS
    return any(_same_word(a, b) for a in label_words for b in name_words)


def link_doubt(
    labels: list[str],
    coords: tuple[float, float] | None,
    names: list[str],
    point: tuple[float, float] | None,
    readable: bool = True,
) -> str | None:
    """Why an institution's authority link is doubted (DOUBT_RULE), or None.

    "unreadable" when the authority record cannot be read (a GeoNames id filed
    under the GND prefix, a deleted GeoNames record): a link nothing confirms
    is no identity. "distance" when the institution's own coordinates lie
    farther than DOUBT_KM from the authority's point; "name" when no name of
    the authority record (preferred, variant, alternate, alias) shares a word
    with any label of the institution (`_shares_name`). Without names or
    labels the name test does not apply.
    """
    if not readable:
        return "unreadable"
    if coords and point and km(coords, point) > DOUBT_KM:
        return "distance"
    if not _shares_name(labels, names):
        return "name"
    return None


def _same_word(a: str, b: str) -> bool:
    """Equal words, or words of five or more letters with the same first four, which tolerates a
    transliteration ("Bereschany" for GND "Berezhany")."""
    return a == b or (min(len(a), len(b)) >= 5 and a[:4] == b[:4])


def display_name(name: str) -> str:
    """GND writes some district headings with a blank after the hyphen ("Wien- Innere Stadt");
    the display name joins them ("Wien-Innere Stadt")."""
    return re.sub(r"(?<=\w)- (?=[A-ZÄÖÜ])", "-", name)


def _coords(value: object) -> tuple[float, float] | None:
    try:
        return round(float(value[0]), 6), round(float(value[1]), 6)  # type: ignore[index]
    except (TypeError, ValueError, IndexError):
        return None


def _trusted(entity: dict) -> list[dict]:
    """The sameAs entries that count as identity: every entry except a doubted one."""
    return [s for s in entity["schema:sameAs"] if s.get("kp:status") != "doubted"]


def _competing_qualifier(qualifier: str) -> bool:
    return not (NON_COMPETING_QUALIFIER.search(qualifier) or any(c.isdigit() for c in qualifier))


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


def _geo_conflict(entity: dict, coords: tuple[float, float]) -> bool:
    """Whether institution coordinates stand apart: no authority point, or one farther than DOUBT_KM."""
    geo = entity.get("schema:geo")
    return geo is None or km(coords, (geo["schema:latitude"], geo["schema:longitude"])) > DOUBT_KM


def _institution_geo(entity: dict, row: dict, doubted_points: list[tuple[float, float]] = ()) -> bool:
    """Keep lat/long the institution delivers (ARCHE entities) in kp:institutionGeo, never in schema:geo.

    Coordinates in schema:geo come only from an authority record. The
    institution's own pair is kept, marked with origin institution, where the
    place has no authority coordinates or where they lie farther than DOUBT_KM
    from the institution's (knowledge/data-model.md, Entities): a conflict
    stays visible instead of being silently replaced. Coordinates within ECHO_KM
    of a doubted authority's point copy that point and are dropped; returns
    whether that happened.
    """
    coords = _coords(row.get("institutionCoordinates"))
    if coords and any(km(coords, point) < ECHO_KM for point in doubted_points):
        return True
    if "kp:institutionGeo" in entity or not coords or not _geo_conflict(entity, coords):
        return False
    entity["kp:institutionGeo"] = {
        "schema:latitude": coords[0],
        "schema:longitude": coords[1],
        "kp:origin": "institution",
        "kp:producer": "kulturpool:edm",
    }
    return False


def _point(entity: dict) -> tuple[float, float]:
    return entity["schema:geo"]["schema:latitude"], entity["schema:geo"]["schema:longitude"]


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
        "kp:within",
        "schema:sameAs",
        "schema:geo",
        "kp:institutionGeo",
        "kp:humanVerified",
    )
    return {k: entity[k] for k in keys if k in entity}


def _norm_uri(uri: str) -> str:
    """GeoNames URIs with and without the trailing slash are one URI."""
    return uri if not uri.startswith(GEONAMES_PREFIX) else uri.rstrip("/") + "/"


def _id_uri(place_id: str) -> str | None:
    """The authority URI a place id is built from, or None for a label id."""
    for prefix, base in (("kp:place/gnd-", GND_PREFIX), ("kp:place/wikidata-", WIKIDATA_PREFIX)):
        if place_id.startswith(prefix):
            return base + place_id[len(prefix) :]
    if place_id.startswith("kp:place/geonames-"):
        return f"{GEONAMES_PREFIX}{place_id[len('kp:place/geonames-') :]}/"
    return None


def _add_within(entity: dict, parent: str, origin: str, derived: str) -> bool:
    """Add one kp:within link once; whether it was new."""
    links = entity.setdefault("kp:within", [])
    if any(w["@id"] == parent for w in links):
        return False  # one link per enclosing place; the institution's is added first
    links.append({"@id": parent, "kp:origin": origin, "prov:wasDerivedFrom": derived})
    links.sort(key=lambda w: (w["kp:origin"] != "institution", w["@id"]))
    return True


def wikidata_ids(body: dict | None, prop: str) -> list[str]:
    """String values of an external-id property (P227 GND, P1566 GeoNames) of a Wikidata body."""
    found = []
    for entity in (body or {}).get("entities", {}).values():
        for claim in entity.get("claims", {}).get(prop, []):
            value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
            if isinstance(value, str) and claim.get("rank") != "deprecated":
                found.append(value)
    return found


def wikidata_parent(body: dict | None) -> str | None:
    """The Q id a Wikidata item is located in (P131), else its country (P17); None for a country.

    Values with an end time (P582) count only when no current one exists. A
    single preferred-rank value wins; otherwise the current values must name one
    item, or the property gives no parent: GND Tirol's item Q153809 lists Austria
    and Italy in P17 at equal rank, and picking the first would be arbitrary.
    """
    for entity in (body or {}).get("entities", {}).values():
        claims = entity.get("claims", {})
        classes = {(c.get("mainsnak", {}).get("datavalue", {}).get("value") or {}).get("id") for c in claims.get("P31", [])}
        if any(WIKIDATA_CLASSES.get(q) == "country" for q in classes):
            return None
        own = entity.get("id")
        for prop in ("P131", "P17"):
            ranked = [c for c in claims.get(prop, []) if c.get("rank") != "deprecated"]
            current = [c for c in ranked if "P582" not in c.get("qualifiers", {})] or ranked
            preferred = [c for c in current if c.get("rank") == "preferred"]
            for group in (preferred, current):
                found = _claim_items(group, own)
                if len(found) == 1:
                    return found[0]
                if found:
                    break  # several items at the deciding rank: ambiguous
    return None


def _claim_items(claims: list[dict], own: str | None) -> list[str]:
    """The distinct Q ids the claims name, without the item itself."""
    ids = [(c.get("mainsnak", {}).get("datavalue", {}).get("value") or {}).get("id") for c in claims]
    return sorted({q for q in ids if q and q != own})


def geonames_stub(body: dict | None) -> bool:
    """Whether a Wikidata item is a GeoNames import stub: sitelinks to the Cebuano or Swedish
    bot wikis only (Q21863743 "Villach", a second item for the city). Such an item duplicates
    the real one, so rule:geonames-wikidata-p1566 does not adopt it."""
    for entity in (body or {}).get("entities", {}).values():
        return set(entity.get("sitelinks", {})) <= {"cebwiki", "svwiki"}
    return False


def geonames_german_name(rdf: str | None) -> str | None:
    """The German name of a GeoNames about.rdf document: its officialName with xml:lang "de",
    else its first alternateName with xml:lang "de" (GeoNames states "Wien" as officialName),
    else, for a place in a German-speaking country, its first alternateName without xml:lang
    (the ADM2 unit 2761333 is "Vienna" with the untagged alternateName "Wien")."""
    if not rdf:
        return None
    try:
        root = ET.fromstring(rdf)
    except ET.ParseError:
        return None
    feature = root.find(f"{GN}Feature")
    if feature is None:
        return None
    lang = "{http://www.w3.org/XML/1998/namespace}lang"
    for tag in ("officialName", "alternateName"):
        for node in feature.findall(f"{GN}{tag}"):
            if node.get(lang) == "de" and (node.text or "").strip():
                return node.text.strip()
    if feature.findtext(f"{GN}countryCode") in GERMAN_SPEAKING:
        for node in feature.findall(f"{GN}alternateName"):
            if node.get(lang) is None and (node.text or "").strip():
                return node.text.strip()
    return None


def geonames_names(rdf: str | None) -> list[str]:
    """Every name of a GeoNames about.rdf document: name, officialName and alternateName."""
    try:
        feature = ET.fromstring(rdf).find(f"{GN}Feature") if rdf else None
    except ET.ParseError:
        return []
    if feature is None:
        return []
    return [n.text.strip() for tag in ("name", "officialName", "alternateName")
            for n in feature.findall(f"{GN}{tag}") if (n.text or "").strip()]  # fmt: skip


def geonames_parents(rdf: str | None, gid: str) -> list[str]:
    """GeoNames ids enclosing a feature, nearest first: parentADM4 ... parentADM1, parentCountry."""
    if not rdf:
        return []
    try:
        root = ET.fromstring(rdf)
    except ET.ParseError:
        return []
    feature = root.find(f"{GN}Feature")
    if feature is None:
        return []
    found = []
    for tag in ("parentADM4", "parentADM3", "parentADM2", "parentADM1", "parentCountry"):
        node = feature.find(f"{GN}{tag}")
        if node is not None:
            ref = node.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource", "")
            pid = ref.rstrip("/").rpartition("/")[2]
            if pid.isdigit() and pid != gid and pid not in found:
                found.append(pid)
    return found


def institution_parent_label(row: dict) -> str | None:
    """The enclosing place a label names itself: "Neutorgasse (Graz)" -> Graz, "Wien-Leopoldstadt" -> Wien."""
    if match := QUALIFIED_NAME.match(row["name"]):
        return match["qualifier"].strip()
    if row["granularityGuess"] == "district" and row["reconcileLabel"].startswith("Wien-"):
        return "Wien"
    return None


def _parent_row(label: str) -> dict:
    """A stage-2-shaped row for a parent label no record states on its own."""
    return {
        "key": f"label:{label}",
        "name": label,
        "reconcileLabel": label,
        "slug": slugify(label),
        "granularityGuess": None,
        "candidateOnly": False,
        "authorities": {},
        "institutionIds": [],
        "mentions": 0,
        "byField": {},
        "byProvider": {},  # a parent label no provider states: the Austria tier decides homonyms
        "institutionCoordinates": None,
    }


class Reconciler:
    """Resolves place rows to entities; holds the fetcher and the entities built so far."""

    def __init__(self, fetcher: Fetcher) -> None:
        self.fetcher = fetcher
        self.entities: dict[str, dict] = {}
        self.gnd_records: dict[str, dict] = {}
        self.geo_rule: dict[str, str] = {}
        self.weight: Counter = Counter()
        self.label_guess: dict[str, str] = {}
        self.homonyms: dict[str, list[str]] = {}
        self.region_decisions: dict[str, dict] = {}
        self.materialised: set[str] = set()
        self.doubts: list[dict] = []
        # Labels whose institution coordinates echoed a doubted authority's point (dropped).
        self.echoes: list[str] = []
        # The institution's label of each place resolved from a row, for display names.
        self.labels: dict[str, str] = {}
        # Places whose granularity is the one-level-up guess of `_materialise` or a GeoNames
        # administrative code, which `consistent_levels` may correct from the parent.
        self.relative_level: set[str] = set()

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

    def _exact_by_keyword(self, label: str) -> tuple[str | None, int]:
        members = self.fetcher.gnd_label_candidates(label) or []
        exact = sorted({m["id"] for m in members if _nfc(m.get("preferredName", "")) == _nfc(label)})
        return (gnd_id(exact[0]), 1) if len(exact) == 1 else (None, len(exact))

    def by_region(self, label: str, row: dict) -> str | None:
        """rule:gnd-provider-region: the GND id `recontest.decide` picks among the label's homonyms, or None.

        The homonyms are the exact preferredName hits and their competitors
        (competing_candidates). The tiers are the provider's Bundesland
        (PROVIDER_STATE; only when every provider of the label sits in the same
        one), then Austria, then the map extent, each settled by co-location or
        a single settlement. The decision is kept for the report.
        """
        members = self.fetcher.gnd_label_candidates(label)
        if not members:
            return None
        exact = sorted({m["id"] for m in members if _nfc(m.get("preferredName", "")) == _nfc(label)})
        ids = set(exact)
        for exact_id in exact:
            ids.update(competing_candidates(members, label, exact_id))
        by_id, candidates = {}, []
        for member in members:
            if member.get("id") in ids and gnd_id(member["id"]) not in by_id:
                by_id[gnd_id(member["id"])] = member
                candidates.append(region_candidate(member))
        candidates.sort(key=lambda c: c["id"])
        states = {PROVIDER_STATE.get(provider) for provider in row.get("byProvider", {})}
        state = next(iter(states)) if len(states) == 1 else None
        text_states = set(row.get("textStates") or {})
        text_state = next(iter(text_states)) if len(text_states) == 1 else None
        # Printing and writing places are international (Meiningen, Sankt Gallen): the Austria
        # tier does not apply to a label used only as kp:publicationPlace (orchestrator, 2026-11-30).
        publication = set(row.get("byPredicate") or {}) == {"kp:publicationPlace"}
        in_austria = (lambda _c: False) if publication else gnd_in_austria
        if text_state:
            decision = self._text_state(candidates, text_state)
        else:
            decision = decide(candidates, state, gnd_in_state, in_austria)
        if decision["pick"] and decision["rule"].startswith(("text-state", "provider-state", "austria", "map-extent")):
            decision = self._prefer_coordinates(decision, candidates, by_id, text_state or state)
        if decision["pick"] and (reason := _region_doubt(decision, candidates, {gnd_id(e) for e in exact})):
            decision = {"rule": f"{decision['rule']}:rejected-{reason}", "pick": None}
        if not decision["pick"] and not text_state and "historic-boundary" not in decision["rule"]:
            # rule:gnd-unqualified-name, unless a state tier holds candidates and the one is not among them.
            tiers = [[c for c in candidates if state and gnd_in_state(c, state)], [c for c in candidates if in_austria(c)]]
            first = next((group for group in tiers if group), None)
            unqualified = unqualified_pick(members, label, candidates)
            if unqualified and (first is None or unqualified in {c["id"] for c in first}):
                decision = {"rule": f"{decision['rule']}+unqualified-name", "pick": unqualified,
                            "producer": UNQUALIFIED_RULE}  # fmt: skip
        decision.setdefault("producer", REGION_RULE)
        self.region_decisions[label] = {**decision, "state": state, "textState": text_state, "publicationOnly": publication,
                                        "candidates": [c["id"] for c in candidates]}  # fmt: skip
        return decision["pick"] if decision["rule"] != "unique" else None

    @staticmethod
    def _text_state(candidates: list[dict], text_state: str) -> dict:
        """Use the state the record text names after the label.

        The label stays unresolved if that state has no candidate. For example, GND has
        candidates for Hafning in Bavaria and Lower Austria, so Hafning in Styria stays unresolved.
        """
        group = [c for c in candidates if gnd_in_state(c, text_state)]
        if not group:
            return {"rule": "text-state:no-candidate", "pick": None}
        if len(group) == 1:
            return {"rule": "text-state", "pick": group[0]["id"]}
        settled = settle(group)
        if settled:
            return {"rule": f"text-state+{settled['how']}", "pick": settled["pick"]}
        return {"rule": "text-state:still-ambiguous", "pick": None}

    @staticmethod
    def _prefer_coordinates(decision: dict, candidates: list[dict], by_id: dict, state: str | None) -> dict:
        """A pick without a point gives way to the one co-referent candidate with a point.

        Co-referent are candidates that GND links as earlier, later or temporary
        names of the same place, or that share the pick's Wikidata link (Feldsberg
        -> Valtice, Penzing -> Wien-Penzing). A pick carrying two Austrian state codes lay
        within the selected state for a period (Wien-Mödling in Groß-Wien, 1938-1954).
        If its co-referent lies outside the selected state, the label stays unresolved.
        """
        pick = next(c for c in candidates if c["id"] == decision["pick"])
        if pick["coords"]:
            return decision

        def links(gid: str) -> tuple[set, set]:
            member = by_id.get(gid, {})
            named = {gnd_id(r.get("id", "")) for key in COREFERENCE_KEYS for r in member.get(key, [])}
            wikidata = {s.get("id") for s in member.get("sameAs", []) if s.get("id", "").startswith(WIKIDATA_PREFIX)}
            return named, wikidata

        named, wikidata = links(pick["id"])
        corefs = []
        for c in candidates:
            if c["id"] == pick["id"] or not c["coords"]:
                continue
            other_named, other_wikidata = links(c["id"])
            if c["id"] in named or pick["id"] in other_named or wikidata & other_wikidata:
                corefs.append(c)
        if len(corefs) != 1:
            return decision
        chosen = corefs[0]
        lands = [a for a in pick["areaCodes"] if AUSTRIAN_LAND_CODE.match(a)]
        tier = decision["rule"].split("+")[0].split(":")[0]
        if tier in ("provider-state", "text-state") and len(lands) > 1 and STATES[state][0] not in chosen["areaCodes"]:
            return {"rule": f"{decision['rule']}:rejected-historic-boundary", "pick": None}
        return {**decision, "rule": f"{decision['rule']}+coordinates", "pick": chosen["id"]}

    def _competitors(self, label: str, gid: str) -> list[str] | None:
        """Competing GND ids for a label whose exact preferredName hit is gid; None if unknown."""
        members = self.fetcher.gnd_label_candidates(label)
        if members is None:
            return None
        exact = {m["id"] for m in members if _nfc(m.get("preferredName", "")) == _nfc(label)}
        others = sorted(exact - {GND_PREFIX + gid})
        return others + competing_candidates(members, label, GND_PREFIX + gid)

    def _authority_facts(self, uri: str) -> tuple[list[str], tuple[float, float] | None, bool]:
        """(names, point, readable) of the authority record a URI names, through the cached Fetcher.

        A GeoNames record that cannot be read is read through the one Wikidata
        item stating its id in P1566, as `_geonames_point` does for coordinates.
        """
        uri = _norm_uri(uri)
        if uri.startswith(GND_PREFIX):
            record = self.fetcher.gnd(uri[len(GND_PREFIX) :]) or {}
            point = next((pt for g in record.get("hasGeometry", []) for wkt in g.get("asWKT", [])
                          if (pt := parse_wkt_point(wkt))), None)  # fmt: skip
            names = [n for n in [record.get("preferredName"), *record.get("variantName", [])] if n]
            return names, point, bool(names)
        if uri.startswith(GEONAMES_PREFIX):
            gid = uri[len(GEONAMES_PREFIX) :].strip("/")
            rdf = self.fetcher.geonames(gid)
            if names := geonames_names(rdf):
                return names, geonames_facts(rdf)[0], True
            hits = (self.fetcher.wikidata_by_geonames(gid) or {}).get("query", {}).get("search", [])
            if len(hits) == 1 and re.fullmatch(r"Q\d+", hits[0].get("title", "")):
                return self._authority_facts(WIKIDATA_PREFIX + hits[0]["title"])
            return [], None, False
        if uri.startswith(WIKIDATA_PREFIX):
            body = self.fetcher.wikidata(uri[len(WIKIDATA_PREFIX) :])
            names = []
            for item in (body or {}).get("entities", {}).values():
                names += [v["value"] for v in item.get("labels", {}).values()]
                names += [a["value"] for aliases in item.get("aliases", {}).values() for a in aliases]
            return names, wikidata_coordinates(body), bool(names)
        return [], None, True

    def _doubt_links(self, row: dict) -> tuple[list[str], dict[str, list[str]], list[tuple[float, float]]]:
        """(doubted URIs, trusted authorities, points of the doubted records) of a row by
        rule:institution-link-doubt.

        Trusted URIs of one kind are ordered by their distance to the
        institution's own coordinates, so that of several URIs the one agreeing
        with them gives the place (Palestina: GeoNames 6254930 before 4246560).
        """
        coords = _coords(row.get("institutionCoordinates"))
        labels = [row["name"], *row.get("labels", {}), *row.get("altLabels", [])]
        doubted, trusted, points = [], {}, []
        for kind, uris in row["authorities"].items():
            if kind == "gnd" and row["candidateOnly"]:
                # A subject concept is a place only if its GND record is typed so; that GND link
                # decides whether there is a place at all and is no place claim to doubt.
                trusted[kind] = list(uris)
                continue
            ranked = []
            for uri in uris:
                names, point, readable = self._authority_facts(uri)
                reason = link_doubt(labels, coords, names, point, readable)
                distance = round(km(coords, point), 1) if coords and point else None
                if reason:
                    doubted.append(uri)
                    if point:
                        points.append(point)
                    self.doubts.append({"label": row["name"], "uri": uri, "authorityName": names[0] if names else None,
                                        "reason": reason, "km": distance, "providers": row.get("byProvider", {})})  # fmt: skip
                else:
                    ranked.append((distance if distance is not None else 0.0, len(ranked), uri))
            trusted[kind] = [uri for _, _, uri in sorted(ranked)]
        return doubted, trusted, points

    def resolve(self, row: dict) -> dict:
        """Resolution of one place row: placeId, isPlace, via, and the entity built or extended."""
        key, label = row["key"], row["reconcileLabel"]
        kind, _, local = key.partition(":")
        doubted, authorities, doubted_points = self._doubt_links(row)
        if kind in ("gnd", "geonames", "wikidata") and any(_local(kind, u) == local for u in doubted):
            # The key's own link is doubted: the place takes the next trusted link, else its label.
            trusted = next(((k, u) for k in ("gnd", "geonames", "wikidata") for u in authorities.get(k, [])), None)
            if trusted is None:
                result = self._unresolved(row, "institution-link-doubted", 0, doubted_points)
                for uri in doubted:
                    _append_same(self.entities[result["placeId"]], uri, "institution", "doubted", DOUBT_RULE)
                return result
            kind, local = trusted[0], _local(*trusted)
        via, gid, gnd_origin = None, None, None
        if kind == "gnd":
            gid, gnd_origin, via = local, "institution", "institution-uri"
        elif kind == "label":
            district = row["granularityGuess"] == "district" and label.startswith("Wien-")
            # GND spells the first district "Wien- Innere Stadt" and the others "Wien-Leopoldstadt".
            candidates = [label, label.replace("Wien-", "Wien- ", 1)] if district else [label]
            gid, hits, competing = None, 0, None
            for candidate in candidates:
                body = self.fetcher.gnd_search(candidate)
                gid, found = unique_label_match(body, candidate)
                if not gid and not found and (body or {}).get("totalItems", 0) > len((body or {}).get("member", [])):
                    # The first page holds no exact hit, but more pages exist: the keyword
                    # query finds an exact name wherever it ranks.
                    gid, found = self._exact_by_keyword(candidate)
                hits = max(hits, found)
                if gid:
                    competing = self._competitors(candidate, gid)
                    break
            if gid and competing is None:
                return self._unresolved(row, "gnd-label-candidates-unavailable", hits)
            region = None
            if (competing or (not gid and hits > 1)) and not district:
                if competing:
                    self.homonyms[label] = competing
                region = self.by_region(label, row)
                if region is None:
                    n = len(competing) + 1 if competing else hits
                    return self._unresolved(row, f"competing-gnd-candidates ({n})", hits)
                gid = region
            elif gid and competing:
                self.homonyms[label] = competing
                return self._unresolved(row, f"competing-gnd-candidates ({len(competing) + 1})", hits)
            if gid:
                gnd_origin = "rule"
                via = (self.region_decisions[label]["producer"] if region
                       else "rule:vienna-district-gnd" if district else "rule:gnd-exact-unique-label")  # fmt: skip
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
        for uri in doubted:
            _append_same(entity, uri, "institution", "doubted", DOUBT_RULE)
        if gid and gnd_origin == "rule":
            # The label rules adopt the GND id as a proposal with origin rule: a rule never confirms
            # its own match (knowledge/data-model.md, Statement).
            _append_same(entity, GND_PREFIX + gid, "rule", "proposal", via)
        self._geo(entity, gnd_record, gid, authorities, kind, local)
        if kind == "geonames":
            self._link_wikidata(entity, local)
            if (geonames_facts(self.fetcher.geonames(local))[2] or "").startswith("A.") and not gnd_record:
                self.relative_level.add(place_id)
        if _institution_geo(entity, row, doubted_points):
            self.echoes.append(row["name"])
        self.labels.setdefault(place_id, row["name"])
        self.weight[place_id] += row["mentions"]
        if row["granularityGuess"]:
            self.label_guess.setdefault(place_id, row["granularityGuess"])
        # Keep the authority selected for this key before the entity merges rewrite placeId.
        return {"placeId": place_id, "isPlace": True, "via": via, "reason": None, "linkUri": _id_uri(place_id)}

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
                "proposal",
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
                        "proposal",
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
        the Wienbibliothek (GND) become one place. The item's German or English
        label must share a word with the GeoNames names (aliases such as "Innere
        Stadt, Graz" would not tell the district from the city): Wikidata
        files the city's GeoNames id 2778067 under "Innere Stadt" (Q250880), and
        adopting it would merge Graz into its inner district.
        """
        if any(s["@id"].startswith(WIKIDATA_PREFIX) for s in entity["schema:sameAs"]):
            return
        hits = (self.fetcher.wikidata_by_geonames(geonames_id) or {}).get("query", {}).get("search", [])
        body = self.fetcher.wikidata(hits[0]["title"]) if len(hits) == 1 else None
        labels = [v["value"] for item in (body or {}).get("entities", {}).values()
                  for v in (item.get("labels", {}).get(lang) for lang in ("de", "en")) if v]  # fmt: skip
        names = geonames_names(self.fetcher.geonames(geonames_id))
        if (
            len(hits) == 1
            and re.fullmatch(r"Q\d+", hits[0].get("title", ""))
            and not geonames_stub(body)
            and link_doubt(names, None, labels, None) is None
        ):
            _append_same(
                entity,
                WIKIDATA_PREFIX + hits[0]["title"],
                "authority",
                "proposal",
                "rule:geonames-wikidata-p1566",
            )

    def _uri_index(self) -> dict[str, str]:
        """Authority URI -> place id, from every entity's id and sameAs."""
        index: dict[str, str] = {}
        for pid in sorted(self.entities, key=_id_rank):
            for uri in [_id_uri(pid), *(s["@id"] for s in _trusted(self.entities[pid]))]:
                if uri and uri.startswith((GND_PREFIX, GEONAMES_PREFIX, WIKIDATA_PREFIX)):
                    index.setdefault(_norm_uri(uri), pid)
        return index

    def _authority_parent(self, entity: dict) -> tuple[str, str] | None:
        """(parent URI, URI of the record that states it) by WITHIN_PREFERENCE, or None."""
        uris = [_id_uri(entity["@id"]), *(s["@id"] for s in _trusted(entity))]
        wikidata = sorted({u for u in uris if u and u.startswith(WIKIDATA_PREFIX)})
        geonames = sorted({_norm_uri(u) for u in uris if u and u.startswith(GEONAMES_PREFIX)})
        gnd = sorted({u for u in uris if u and u.startswith(GND_PREFIX)})
        for uri in wikidata[:1]:
            body = self.fetcher.wikidata(uri[len(WIKIDATA_PREFIX) :])
            parent = wikidata_parent(body)
            if parent:
                return WIKIDATA_PREFIX + parent, uri
        for uri in geonames[:1]:
            gid = uri[len(GEONAMES_PREFIX) :].strip("/")
            parents = geonames_parents(self.fetcher.geonames(gid), gid)
            if parents:
                return f"{GEONAMES_PREFIX}{parents[0]}/", uri
        for uri in gnd[:1]:
            record = self.fetcher.gnd(uri[len(GND_PREFIX) :])
            for key in SUPERIOR_KEYS:
                for superior in (record or {}).get(key, []):
                    if str(superior.get("id", "")).startswith(GND_PREFIX):
                        return superior["id"], uri
            # GND names Graz-Geidorf without a superior; its name "<Settlement>-<X>", which
            # made it a district (rule:gnd-type-granularity), names the settlement it lies in.
            prefix = re.match(r"^(.+?)-\s?\S", (record or {}).get("preferredName", ""))
            if prefix and entity.get("kp:granularity") == "district":
                towns = [pid for pid, e in self.entities.items()
                         if e.get("kp:granularity") == "settlement" and e["schema:name"] == prefix[1]]  # fmt: skip
                if len(towns) == 1 and (parent := _id_uri(towns[0])):
                    return parent, uri
        return None

    def _materialise(self, uri: str, child_level: str | None, index: dict[str, str]) -> str | None:
        """An enclosing place as entity, with name, granularity and authority coordinates; its id or None."""
        uri = _norm_uri(uri)
        code = None
        if uri.startswith(WIKIDATA_PREFIX):
            qid = uri[len(WIKIDATA_PREFIX) :]
            body = self.fetcher.wikidata(qid)
            name, level = wikidata_facts(body)
            point, place_id = wikidata_coordinates(body), f"kp:place/wikidata-{qid}"
            # Wikidata states the GND and GeoNames ids of the item: a place the run already
            # holds under one of them is the same place.
            others = [GND_PREFIX + g for g in wikidata_ids(body, "P227")]
            others += [f"{GEONAMES_PREFIX}{g}/" for g in wikidata_ids(body, "P1566")]
        elif uri.startswith(GEONAMES_PREFIX):
            gid = uri[len(GEONAMES_PREFIX) :].strip("/")
            point, name, code = geonames_facts(self.fetcher.geonames(gid))
            level, place_id, others = geonames_granularity(code), f"kp:place/geonames-{gid}", []
        else:
            gid = uri[len(GND_PREFIX) :]
            record = self.fetcher.gnd(gid)
            name, level = (record or {}).get("preferredName"), granularity(record or {})
            point, place_id = None, f"kp:place/gnd-{gid}"
            if record:
                self.gnd_records[place_id] = record  # assign_granularity's Wikidata override reaches it too
            for geometry in (record or {}).get("hasGeometry", []):
                point = point or next(filter(None, map(parse_wkt_point, geometry.get("asWKT", []))), None)
            others = [s["id"] for s in (record or {}).get("sameAs", []) if s.get("id", "").startswith(WIKIDATA_PREFIX)]
        if not name:
            return None
        for other in others:
            existing = index.get(_norm_uri(other))
            # The two records must share a name word: Wikidata's "Innere Stadt" (Q250880) states the
            # GeoNames id of the city Graz, and is no second record of Graz.
            if existing and link_doubt([self.entities[existing]["schema:name"]], None, [name], None) is None:
                _append_same(self.entities[existing], uri, "authority", "proposal", WITHIN_RULE)
                return existing
        entity = self.entities.setdefault(place_id, _new_entity(place_id, name))
        _append_same(entity, uri, "authority", "proposal", WITHIN_RULE)
        # The German name before any comparison of names (the same-name pass-over in hierarchy).
        entity["schema:name"] = self._german_name(place_id, entity) or entity["schema:name"]
        for known in (_id_uri(place_id), uri):
            if known:
                index.setdefault(_norm_uri(known), place_id)
        # An enclosing unit of a class the tables do not know is counted one level up
        # from its child: a district for a street or building, else a region (shortcut,
        # upgrade: extend WIKIDATA_CLASSES from the report's unknown classes).
        entity["kp:granularity"] = level or ("district" if child_level in ("street", "building", "address") else "region")
        if not level or (uri.startswith(GEONAMES_PREFIX) and (code or "").startswith("A.")):
            self.relative_level.add(place_id)
        if point:
            entity["schema:geo"] = _geo_node(point, uri)
            self.geo_rule[place_id] = "within-parent"
        self.materialised.add(place_id)
        return place_id

    def hierarchy(self) -> Counter:
        """Add `kp:within` links from the authorities, following each chain up to the country.

        Every entity, including each enclosing place materialised on the way,
        asks its authority for its direct parent (WITHIN_PREFERENCE). A link
        that would close a cycle or exceed WITHIN_MAX_DEPTH is not added, nor
        one to a place of the same name and granularity (Villach within a
        second "Villach" item).
        """
        stats: Counter = Counter()
        index = self._uri_index()
        queue = sorted(self.entities, key=_id_rank)
        depth = dict.fromkeys(queue, 0)
        seen: set[str] = set()
        while queue:
            pid = queue.pop(0)
            if pid in seen:
                continue
            seen.add(pid)
            entity = self.entities[pid]
            if entity.get("kp:granularity") == "country" or depth[pid] >= WITHIN_MAX_DEPTH:
                continue
            found = self._authority_parent(entity)
            if not found:
                continue
            parent_uri, derived = found
            parent = index.get(_norm_uri(parent_uri)) or self._materialise(
                parent_uri, entity.get("kp:granularity"), index
            )
            # A parent of the same name and granularity is a second record of the place
            # itself (Villach within a GeoNames-import "Villach"): the link goes one step
            # further up, to what that record names as its parent.
            for _ in range(WITHIN_MAX_DEPTH):
                other = self.entities.get(parent or "", {})
                if (other.get("schema:name"), other.get("kp:granularity")) != (
                    entity["schema:name"], entity.get("kp:granularity")
                ) or parent == pid:
                    break
                stats["sameNameSameLevelPassedOver"] += 1
                found = self._authority_parent(other)
                if not found:
                    parent = None
                    break
                parent_uri, derived = found
                parent = index.get(_norm_uri(parent_uri)) or self._materialise(parent_uri, other.get("kp:granularity"), index)
            if parent is None or parent == pid or pid in self._ancestors(parent):
                stats["skippedCycleOrUnnamed"] += 1
                continue
            if _add_within(entity, parent, "authority", derived):
                stats["authority"] += 1
            depth.setdefault(parent, depth[pid] + 1)
            queue.append(parent)
        return stats

    def _ancestors(self, pid: str) -> set[str]:
        found, todo = set(), [pid]
        while todo:
            for within in self.entities[todo.pop()].get("kp:within", []):
                if within["@id"] not in found:
                    found.add(within["@id"])
                    todo.append(within["@id"])
        return found

    def institution_parents(self, rows: list[dict], resolution: dict[str, dict]) -> list[tuple[str, str, str]]:
        """(child id, parent id, derivedFrom) for place labels that name their enclosing place.

        "Neutorgasse (Graz)" names Graz in its qualifier; a Vienna district label
        rewritten to "Wien-<Bezirk>" in stage 2 names Wien. The parent label is
        resolved like any label. A Graz Museum subject concept that GND does not
        know becomes a place without coordinates once its qualifier resolves to
        a place, so it can stand within that place.
        """
        resolved = {row["reconcileLabel"]: resolution[row["key"]]["placeId"] for row in rows
                    if resolution[row["key"]].get("via")}  # fmt: skip
        links = []
        for row in rows:
            parent_label = institution_parent_label(row)
            if not parent_label:
                continue
            parent = resolved.get(parent_label, False)
            if parent is False:
                before = set(self.entities)
                result = self.resolve(_parent_row(parent_label))
                parent = result["placeId"] if result.get("via") else None
                for stray in set(self.entities) - before - {parent}:
                    del self.entities[stray]  # an unresolved parent label is no place of the graph
                    self.label_guess.pop(stray, None)
                resolved[parent_label] = parent
            if parent is None:
                continue
            result = resolution[row["key"]]
            if not result["isPlace"]:
                if not row["candidateOnly"]:
                    continue
                result.update(self._unresolved(row, "subject-place-by-qualifier", 0))
            # The link cites the authority URI that justifies it: the child's own, else the
            # parent's (knowledge/data-model.md, Entities); without one it is dropped.
            child_uris = [u for uris in row["authorities"].values() for u in uris]
            parent_uris = [_id_uri(parent), *(s["@id"] for s in self.entities[parent]["schema:sameAs"])]
            derived = next((u for u in [*child_uris, *parent_uris] if u and u.startswith(AUTHORITY_PREFIXES)), None)
            if derived:
                links.append((result["placeId"], parent, derived))
        return links


    def _linked_uris(self, uri: str) -> list[str]:
        """Authority URIs the record behind a URI states as the same place: a GND record's own
        GeoNames and Wikidata sameAs, a Wikidata item's GND (P227) and GeoNames (P1566) ids."""
        if uri.startswith(GND_PREFIX):
            record = self.fetcher.gnd(uri[len(GND_PREFIX) :]) or {}
            return [_norm_uri(s["id"]) for s in record.get("sameAs", [])
                    if s.get("id", "").startswith((GEONAMES_PREFIX.rstrip("/"), WIKIDATA_PREFIX))]  # fmt: skip
        if uri.startswith(WIKIDATA_PREFIX):
            body = self.fetcher.wikidata(uri[len(WIKIDATA_PREFIX) :])
            return [GND_PREFIX + g for g in wikidata_ids(body, "P227")] + [
                f"{GEONAMES_PREFIX}{g}/" for g in wikidata_ids(body, "P1566")
            ]
        return []

    def merge(self, linked: bool = False, pairs: list[tuple[str, str]] = ()) -> dict[str, str]:
        """Join entities that share an authority URI; returns old id -> surviving id.

        Every trusted authority URI in an entity's sameAs (stated by the
        institution or adopted by a registered rule; a doubted link is no
        identity) counts as identity. With `linked`, so do the URIs those
        records state for the same place (`_linked_uris`), so that a GeoNames
        place materialised for kp:within and the GND place a label resolved to
        become one entity (Kärnten, Österreich, Linz); such a join needs equal
        granularity, or none on one side, so a city stays separate from its state.
        `pairs` (unit, settlement) are joined as well (`same_place_units`): the
        settlement survives and adds the unit's kp:within to its own, so Amsterdam
        within the Gemeente Amsterdam comes to lie within Noord-Holland. Otherwise
        the surviving id is the one with the most mentions, then the first by GND,
        GeoNames, Wikidata and id order, so that a provider's secondary GND id ("Graz" as a
        corporate body) does not replace the place most records name; it keeps its name,
        coordinates and granularity, and takes the others' sameAs entries and,
        where it has none, their coordinates, granularity and kp:within.
        """
        parent = {pid: pid for pid in self.entities}
        levels = {pid: {self.entities[pid].get("kp:granularity")} - {None} for pid in self.entities}

        def find(pid: str) -> str:
            while parent[pid] != pid:
                parent[pid] = parent[parent[pid]]
                pid = parent[pid]
            return pid

        def union(a: str, b: str, guarded: bool) -> None:
            a, b = find(a), find(b)
            if a == b or (guarded and len(levels[a] | levels[b]) > 1):
                return
            keep, drop = min(a, b, key=_id_rank), max(a, b, key=_id_rank)
            parent[drop] = keep
            levels[keep] |= levels[drop]

        for a, b in pairs:
            union(a, b, False)
        owner: dict[str, str] = {}
        for guarded in (False, True) if linked else (False,):
            for pid in sorted(self.entities):
                own = [_norm_uri(s["@id"]) for s in _trusted(self.entities[pid])
                       if s["@id"].startswith(AUTHORITY_PREFIXES)]  # fmt: skip
                if guarded:
                    own = sorted({u for uri in [_id_uri(pid), *own] if uri for u in self._linked_uris(uri)} - set(own))
                for uri in own:
                    if uri in owner:
                        union(owner[uri], pid, guarded)
                    else:
                        owner[uri] = pid
        groups: dict[str, list[str]] = {}
        for pid in sorted(self.entities):
            groups.setdefault(find(pid), []).append(pid)
        remap = {}
        settlements = {b for _a, b in pairs}
        units = {a for a, _b in pairs}
        for members in groups.values():
            survivor = min(members, key=lambda pid: (pid not in settlements, -self.weight[pid], _id_rank(pid)))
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
                institution = other.get("kp:institutionGeo")
                if institution and "kp:institutionGeo" not in target and _geo_conflict(
                    target, (institution["schema:latitude"], institution["schema:longitude"])
                ):
                    target["kp:institutionGeo"] = institution
                if "kp:granularity" not in target and "kp:granularity" in other:
                    target["kp:granularity"] = other["kp:granularity"]
                if "kp:within" not in target and "kp:within" in other:
                    target["kp:within"] = other["kp:within"]
                elif pid in units and survivor in settlements:
                    for link in other.get("kp:within", []):
                        if all(w["@id"] != link["@id"] for w in target["kp:within"]):
                            target["kp:within"].append(link)
                self.materialised.discard(pid)
                self.relative_level.discard(pid)
                if pid in self.gnd_records and survivor not in self.gnd_records:
                    self.gnd_records[survivor] = self.gnd_records[pid]
                self.gnd_records.pop(pid, None)
        self._remap_within(remap)
        return remap

    def _remap_within(self, remap: dict[str, str]) -> None:
        """Point every kp:within link at the surviving entity; drop links to itself and repeats."""
        for pid, entity in self.entities.items():
            links, seen = [], set()
            for link in entity.get("kp:within", []):
                target = remap.get(link["@id"], link["@id"])
                if target != pid and target not in seen and target in self.entities:
                    seen.add(target)
                    links.append({**link, "@id": target})
            if links:
                entity["kp:within"] = links
            else:
                entity.pop("kp:within", None)

    def german_names(self) -> int:
        """Give every authority place its German name; the number of names changed.

        Order: the GND preferredName (the entity's own GND id first, then its
        sameAs order), else the Wikidata "de" label, else the GeoNames
        alternateName with xml:lang "de", else the current name. Answers come
        through the Fetcher (cached, or fetched at one request per second); no
        name is translated by the pipeline. Label entities keep the institution's label.
        """
        changed = 0
        for pid in sorted(self.entities):
            entity = self.entities[pid]
            name = self._german_name(pid, entity)
            if name and name != entity["schema:name"]:
                entity["schema:name"] = name
                changed += 1
        return changed

    def _german_name(self, pid: str, entity: dict) -> str | None:
        """The German display name by the order of `german_names`, or None (doubted links do not name)."""
        uris = [_id_uri(pid), *(s["@id"] for s in _trusted(entity))]
        name = None
        for uri in [u for u in uris if u and u.startswith(GND_PREFIX)][:1]:
            name = (self.fetcher.gnd(uri[len(GND_PREFIX) :]) or {}).get("preferredName")
        for uri in [u for u in uris if u and u.startswith(WIKIDATA_PREFIX)][:1]:
            if not name:
                body = self.fetcher.wikidata(uri[len(WIKIDATA_PREFIX) :])
                for item in (body or {}).get("entities", {}).values():
                    name = (item.get("labels", {}).get("de") or {}).get("value")
                # Without a German label, the GND or GeoNames record the item states may have one.
                for gid in wikidata_ids(body, "P227")[:1] if not name else []:
                    name = (self.fetcher.gnd(gid) or {}).get("preferredName")
                for gid in wikidata_ids(body, "P1566")[:1] if not name else []:
                    name = geonames_german_name(self.fetcher.geonames(gid))
        for uri in [u for u in uris if u and u.startswith(GEONAMES_PREFIX)][:1]:
            if not name:
                name = geonames_german_name(self.fetcher.geonames(uri[len(GEONAMES_PREFIX) :].strip("/")))
        return display_name(name) if name else None

    def _geonames_code(self, entity: dict) -> str | None:
        """The GeoNames feature code of a place: of its own GeoNames link, else of the GeoNames id its
        Wikidata link states in P1566 (one id only)."""
        uris = [_id_uri(entity["@id"]), *(s["@id"] for s in _trusted(entity))]
        gids = [_norm_uri(u)[len(GEONAMES_PREFIX) :].strip("/") for u in uris if u and u.startswith(GEONAMES_PREFIX)]
        if not gids:
            for uri in [u for u in uris if u and u.startswith(WIKIDATA_PREFIX)][:1]:
                stated = wikidata_ids(self.fetcher.wikidata(uri[len(WIKIDATA_PREFIX) :]), "P1566")
                gids = stated if len(stated) == 1 else []
        return geonames_facts(self.fetcher.geonames(gids[0]))[2] if gids else None

    def same_place_units(self) -> list[tuple[str, str]]:
        """(unit, settlement) pairs that are one place (SAME_PLACE_KM, MUNICIPAL_CODE), for `merge`.

        One lies within the other (kp:within either way, or the unit is a parent
        in the settlement's GeoNames record), both carry the same name, the unit's
        GeoNames feature code is A.ADM2 to A.ADM5, and its point lies within
        SAME_PLACE_KM of the settlement's. GeoNames ADM2 "Wien" 2761333 within the
        city, the Gemeente Amsterdam around Amsterdam and the commune Paris
        2988506 around GND Paris (whose GeoNames record 2988507 names it a parent)
        join their city; Land Salzburg (A.ADM1) and Provinz Antwerpen (32 km) do not.
        """
        settlements: dict[str, list[str]] = {}
        for pid, entity in self.entities.items():
            if entity.get("kp:granularity") == "settlement" and "schema:geo" in entity:
                settlements.setdefault(entity["schema:name"], []).append(pid)
        pairs = []
        for pid in sorted(self.entities):
            unit = self.entities[pid]
            towns = [t for t in settlements.get(unit["schema:name"], []) if t != pid]
            if not towns or "schema:geo" not in unit:
                continue
            inside = [t for t in towns if km(_point(unit), _point(self.entities[t])) <= SAME_PLACE_KM
                      and self._nested(unit, self.entities[t])]  # fmt: skip
            if len(inside) == 1 and MUNICIPAL_CODE.match(self._geonames_code(unit) or ""):
                pairs.append((pid, inside[0]))
        return pairs

    def _nested(self, unit: dict, town: dict) -> bool:
        unit_id = unit["@id"]
        if any(w["@id"] == unit_id for w in town.get("kp:within", [])) or any(
            w["@id"] == town["@id"] for w in unit.get("kp:within", [])
        ):
            return True
        unit_gid = (_id_uri(unit_id) or "").removeprefix(GEONAMES_PREFIX).strip("/")
        for uri in [_id_uri(town["@id"]), *(s["@id"] for s in _trusted(town))]:
            if unit_gid and uri and uri.startswith(GEONAMES_PREFIX):
                gid = _norm_uri(uri)[len(GEONAMES_PREFIX) :].strip("/")
                if unit_gid in geonames_parents(self.fetcher.geonames(gid), gid):
                    return True
        return False

    def disambiguate_names(self) -> int:
        """Where several georeferenced places carry one name, a place whose institution label names it
        with more words gets that label back ("London, Canada" beside London, "Ville de Luxembourg"
        beside the country Luxemburg); the number of names changed."""
        named: dict[str, list[str]] = {}
        for pid, entity in self.entities.items():
            if "schema:geo" in entity:
                named.setdefault(entity["schema:name"], []).append(pid)
        changed = 0
        for name, pids in sorted(named.items()):
            for pid in pids if len(pids) > 1 else []:
                label = self.labels.get(pid)
                if label and len(name_tokens(label)) > len(name_tokens(name)) and label not in named:
                    self.entities[pid]["schema:name"] = label
                    changed += 1
        return changed

    def consistent_levels(self) -> Counter:
        """Make no place coarser than the place it lies within.

        A granularity read from a GeoNames administrative code or guessed one
        level up from the child (`relative_level`) depends on the country: such a
        unit within a settlement whose own level is explicit is a district
        (Landstraße, A.ADM3 and so a settlement by its code, within Wien;
        Steglitz-Zehlendorf within Berlin), unless a settlement lies within it. A link that still
        makes a child coarser than its parent contradicts the authorities' levels
        and is dropped (counted).
        """
        stats: Counter = Counter()
        # A unit that a settlement lies in stays as it is (GeoNames "Stadt Wuppertal" holds the city).
        holds_settlement = {w["@id"] for e in self.entities.values() if e.get("kp:granularity") == "settlement"
                            for w in e.get("kp:within", [])}  # fmt: skip
        for pid in sorted(self.entities):
            entity = self.entities[pid]
            level = entity.get("kp:granularity")
            for link in list(entity.get("kp:within", [])):
                outer = self.entities[link["@id"]].get("kp:granularity")
                if level not in LEVEL_RANK or outer not in LEVEL_RANK:
                    continue
                if (pid in self.relative_level and outer == "settlement" and link["@id"] not in self.relative_level
                        and LEVEL_RANK[level] >= LEVEL_RANK[outer] and pid not in holds_settlement):
                    entity["kp:granularity"] = level = "district"
                    stats["setToDistrict"] += 1
                    continue
                if LEVEL_RANK[level] <= LEVEL_RANK[outer]:
                    continue
                entity["kp:within"].remove(link)
                stats["droppedCoarserThanParent"] += 1
            if "kp:within" in entity and not entity["kp:within"]:
                del entity["kp:within"]
        return stats

    def drop_repeated_qualifiers(self) -> int:
        """Keep a GND qualifier out of the display name where it repeats the enclosing place:
        "Schmerzhafte Mutter Gottes (Wien)" within Wien is shown as "Schmerzhafte Mutter Gottes"."""
        changed = 0
        for entity in self.entities.values():
            match = QUALIFIED_NAME.match(entity["schema:name"])
            parents = {self.entities[w["@id"]]["schema:name"] for w in entity.get("kp:within", [])}
            if match and match["qualifier"] in parents:
                entity["schema:name"] = match["base"]
                changed += 1
        return changed

    def drop_unreferenced(self, resolved: set[str]) -> int:
        """Remove materialised places that no resolved place reaches through kp:within."""
        reached, todo = set(), sorted(resolved & set(self.entities))
        while todo:
            pid = todo.pop()
            if pid in reached:
                continue
            reached.add(pid)
            todo.extend(w["@id"] for w in self.entities[pid].get("kp:within", []))
        stray = [pid for pid in self.entities if pid not in reached and pid in self.materialised]
        for pid in stray:
            del self.entities[pid]
            self.materialised.discard(pid)
        return len(stray)

    def _unresolved(self, row: dict, reason: str, hits: int, doubted_points: list[tuple[float, float]] = ()) -> dict:
        place_id = f"kp:place/label-{row['slug']}"
        entity = self.entities.setdefault(place_id, _new_entity(place_id, row["name"]))
        for uri in row["institutionIds"]:
            if uri.startswith("urn:"):
                _append_same(entity, uri, "institution", "stated-by-source", "kulturpool:edm")
        if _institution_geo(entity, row, doubted_points):
            self.echoes.append(row["name"])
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
            if place_id not in self.entities:
                continue
            superiors = {
                s["label"] for s in record.get("hierarchicalSuperiorOfPlaceOrGeographicName", []) if s.get("label")
            }
            level = granularity(record, superior_is_settlement, frozenset(settlement_names | superiors))
            types = record.get("type", [])
            if "TerritorialCorporateBodyOrAdministrativeUnit" in types and "Country" not in types:
                # GND types a region of France or a canton like a town, and its district test
                # counts any administrative superior as a settlement (Rzeszów under its
                # voivodeship). A Wikidata class (rule:wikidata-class-granularity) of the
                # place's own Wikidata link is explicit: it wins when it says region or
                # country, and it turns a district into a settlement unless GND's own name
                # says district ("Graz- Innere Stadt", "Graz / Bezirk (1)").
                wikidata = [s["@id"] for s in _trusted(self.entities[place_id])
                            if s["@id"].startswith(WIKIDATA_PREFIX)]  # fmt: skip
                named = _is_district(record, lambda _gid: False, frozenset(settlement_names | superiors))
                for uri in wikidata[:1]:
                    stated = wikidata_facts(self.fetcher.wikidata(uri[len(WIKIDATA_PREFIX) :]))[1]
                    if stated in ("region", "country") or (stated == "settlement" and level == "district" and not named):
                        level = stated
            if level:
                self.entities[place_id]["kp:granularity"] = level
        for place_id, entity in self.entities.items():
            label_level = self.label_guess.get(place_id)
            if "kp:granularity" not in entity and label_level:
                entity["kp:granularity"] = label_level  # rule:label-granularity
            elif label_level in ("country", "region") and entity.get("kp:granularity") == "settlement":
                # GND types a federal state ("Oberösterreich") as an administrative unit like a town;
                # the label table of stage 2 knows it is a region.
                entity["kp:granularity"] = label_level


def _chain(first: dict[str, str], second: dict[str, str]) -> dict[str, str]:
    """old id -> final id over two merges."""
    return {old: second.get(new, new) for old, new in first.items()}


def _shared_names(entities: list[dict]) -> list[str]:
    """Names that more than one entity with coordinates carries (one place should be one entity)."""
    count = Counter(e["schema:name"] for e in entities if "schema:geo" in e)
    return sorted(name for name, n in count.items() if n > 1)


def _local(kind: str, uri: str) -> str:
    """The local id of an authority URI of a kind: GND id, GeoNames id or Wikidata Q id."""
    prefix = {"gnd": GND_PREFIX, "geonames": GEONAMES_PREFIX, "wikidata": WIKIDATA_PREFIX}[kind]
    return uri[len(prefix) :].strip("/") if uri.startswith(prefix) else uri.rstrip("/").rpartition("/")[2]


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
    requests_before = fetcher.stats["fetched"]
    links = reconciler.institution_parents(rows, resolution)
    reconciler.assign_granularity()
    # The linked merge runs before the hierarchy too, so a place GND and GeoNames both name is one
    # entity when a district asks for its settlement by name (Graz-Geidorf within Graz).
    remap = _chain(reconciler.merge(), reconciler.merge(linked=True))
    merged = sum(1 for old, new in remap.items() if old != new)
    for result in resolution.values():
        if result["placeId"]:
            result["placeId"] = remap[result["placeId"]]
    within_stats = Counter()
    for child, parent, derived in links:
        child, parent = remap[child], remap[parent]
        if child != parent and child not in reconciler._ancestors(parent):
            within_stats["institution"] += _add_within(reconciler.entities[child], parent, "institution", derived)
    # German names first: the hierarchy compares names (same-name pass-over).
    renamed = reconciler.german_names()
    within_stats.update(reconciler.hierarchy())
    # A place has one entity: materialised parents join the places the records name through the
    # authorities' own links, a GeoNames unit joins the settlement of its name it lies within.
    remap = reconciler.merge(linked=True)
    unit_pairs = reconciler.same_place_units()
    units = {unit for unit, _ in unit_pairs}
    final_remap = _chain(remap, reconciler.merge(pairs=unit_pairs))
    merged += sum(1 for old, new in final_remap.items() if old != new)
    for result in resolution.values():
        if result["placeId"]:
            pid = result["placeId"]
            if remap.get(pid, pid) in units:
                result["coordinateBridge"] = MUNICIPAL_UNIT_RULE
            result["placeId"] = final_remap.get(pid, pid)
    reconciler.assign_granularity()
    within_stats.update(reconciler.consistent_levels())
    renamed += reconciler.german_names() + reconciler.drop_repeated_qualifiers() + reconciler.disambiguate_names()
    within_stats["unreferencedDropped"] = reconciler.drop_unreferenced(
        {r["placeId"] for r in resolution.values() if r.get("placeId")}
    )
    for result in resolution.values():
        if result["placeId"]:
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
        "entitiesMergedBySharedUri": merged,
        "entitiesWithInstitutionGeoOnly": sum(1 for e in entities if "kp:institutionGeo" in e),
        "institutionGeoEchoingDoubtedLink": sorted(reconciler.echoes),
        "institutionGeoOnly": sorted(e["schema:name"] for e in entities if "kp:institutionGeo" in e)[:50],
        "geoFrom": dict(Counter(reconciler.geo_rule.values()).most_common()),
        "byGranularity": dict(Counter(e.get("kp:granularity") or "none" for e in entities).most_common()),
        "subjectCandidatesNotPlaces": len(not_places) - sum(
            1 for r in resolution.values() if r.get("reason") == "subject-place-by-qualifier"
        ),
        "subjectPlacesByQualifier": sum(1 for r in resolution.values() if r.get("reason") == "subject-place-by-qualifier"),
        "labelsWithCompetingGndCandidates": len(reconciler.homonyms),
        "germanNamesChanged": renamed,
        "doubtedInstitutionLinks": sorted(reconciler.doubts, key=lambda d: (d["label"], d["uri"])),
        "namesWithSeveralGeoreferencedEntities": _shared_names(entities),
        "providerRegion": {
            "resolved": sum(1 for d in reconciler.region_decisions.values() if d["pick"]),
            "unresolved": sum(1 for d in reconciler.region_decisions.values() if not d["pick"]),
            "byRule": dict(Counter(d["rule"] for d in reconciler.region_decisions.values()).most_common()),
            "decisions": dict(sorted(reconciler.region_decisions.items())),
        },
        "competingGndCandidates": dict(sorted(reconciler.homonyms.items())),
        "within": {
            "linksAdded": dict(sorted(within_stats.items())),
            "entitiesWithWithin": sum(1 for e in entities if e.get("kp:within")),
            "enclosingPlacesMaterialised": len(reconciler.materialised),
            "requestsForHierarchy": fetcher.stats["fetched"] - requests_before,
        },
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
            # "institution-uri" is the institution's own link, made by the export's producer.
            "kp:producer": sorted(
                {"kulturpool:edm" if r["via"] == "institution-uri" else r["via"] for r in resolution.values() if r.get("via")}
            ),
            "kp:model": None,
            "kp:resolutionSha256": digest,
            "prov:startedAtTime": None,
            "kp:cache": display_path(fetcher.cache_root),
        },
    )
    return report
