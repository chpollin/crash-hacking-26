# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib"]
# ///
"""Exploratory analysis of places, dates, authorities and linking fields over the OPEN records.

Reads the export form (data/samples/<stage> as written by scripts/sample.py, one EDM aggregation per line) and
joins Kulturpool's derived dateMin/dateMax from the harvested search documents (data/open/*.jsonl.gz) by
Kulturpool id, because the export carries no derived time span. Writes data/analysis/eda_<stage>.json (all
tables), data/analysis/eda_<stage>.md (the tables knowledge/data.md cites) and plots under
data/analysis/plots/<stage>/.

What it measures, per provider:
- completeness of place, date, creator, description and subject, and their combinations (UpSet-style plot);
- the share of records with an entity URI of each vocabulary (GND, GeoNames, AAT, Iconclass, Wikidata, VIAF,
  ULAN, ARCHE), searched in every value of every CHO property, including links on the entities;
- place values of spatial, coverage and currentLocation: placeholders, cataloguer brackets, role prefixes,
  a granularity class and whether an authority URI is attached;
- date strings of created, date, issued, temporal and coverage: pattern classes with an EDTF-style rendering;
- the width of the derived dateMin/dateMax interval, a decade histogram with an explicit undated bin and a
  provider by decade matrix;
- for linking fields, records with an entity id, ids that recur in two or more records and ids shared across
  providers.

Design decisions:
- Granularity and date classes come from ordered regular expressions (PLACE_RULES, DATE_RULES). They are a
  profiling heuristic to size the normalisation work, not the normalisation itself, which belongs to pipeline/.
- Standard library streaming instead of DuckDB, which is not installed here; one pass over S3 takes minutes.
- Place labels are counted over all values of a field, not only the first, because a record may carry the URI
  in a later value.

Single-file script regime. Usage:
    python analysis/eda.py [--stage S3] [--samples data/samples] [--open-dir data/open] [--out-dir data/analysis]
"""

import argparse
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

PLACE_PROPS = ("spatial", "coverage", "currentLocation")
DATE_PROPS = ("created", "date", "issued", "temporal", "coverage")
LINK_PROPS = (
    "creator",
    "contributor",
    "subject",
    "publisher",
    "spatial",
    "isPartOf",
    "relation",
    "isRelatedTo",
    "hasPart",
    "isReferencedBy",
)
COMBO_FIELDS = ("place", "date", "creator", "description", "subject")
VOCABS = {
    "GND": re.compile(r"d-nb\.info/gnd/"),
    "GeoNames": re.compile(r"geonames\.org/"),
    "AAT": re.compile(r"vocab\.getty\.edu/(page/)?aat/"),
    "ULAN": re.compile(r"vocab\.getty\.edu/(page/)?ulan/"),
    "Iconclass": re.compile(r"iconclass\.org/"),
    "Wikidata": re.compile(r"wikidata\.org/"),
    "VIAF": re.compile(r"viaf\.org/"),
    "ARCHE": re.compile(r"arche\.acdh\.oeaw\.ac\.at/"),
}
PLACE_AUTHORITIES = ("GND", "GeoNames", "Wikidata", "ARCHE")
EPOCH_DAY = 86400

PLACEHOLDER = re.compile(
    r"^\[?\s*(o\.?\s?O\.?|s\.?\s?l\.?|ohne Ort|unbekannt|unknown|n\.\s?n\.|\?|-|ort unbekannt|o\.O\.u\.J\.)\s*\]?$",
    re.I,
)
ROLE_PREFIX = re.compile(
    r"^(Dargestellter Ort|Herstellungsort|Fundort|Entstehungsort|Aufnahmeort|Verlagsort|Erscheinungsort|depicted site|place of manufacture|place of creation|find spot)\s*:\s*(.+)$"
)
COUNTRIES = frozenset(
    [
        "Österreich",
        "Deutschland",
        "Ungarn",
        "Italien",
        "Frankreich",
        "Schweiz",
        "Polen",
        "Tschechien",
        "Tschechoslowakei",
        "Slowakei",
        "Slowenien",
        "Kroatien",
        "Serbien",
        "Rumänien",
        "Bulgarien",
        "Russland",
        "Sowjetunion",
        "Ukraine",
        "England",
        "Großbritannien",
        "Spanien",
        "Portugal",
        "Niederlande",
        "Belgien",
        "Griechenland",
        "Türkei",
        "Ägypten",
        "Israel",
        "Palästina",
        "Palestina",
        "Indien",
        "China",
        "Japan",
        "Brasilien",
        "USA",
        "Vereinigte",
        "Staaten",
        "Mexiko",
        "Dänemark",
        "Schweden",
        "Norwegen",
        "Finnland",
        "Austria",
        "Germany",
        "Italy",
        "France",
        "Hungary",
        "Bosnien",
        "Albanien",
        "Argentinien",
        "Kanada",
        "Australien",
        "Iran",
        "Syrien",
    ]
)
REGIONS = frozenset(
    [
        "Tirol",
        "Steiermark",
        "Kärnten",
        "Niederösterreich",
        "Oberösterreich",
        "Burgenland",
        "Vorarlberg",
        "Bayern",
        "Sachsen",
        "Schlesien",
        "Galizien",
        "Böhmen",
        "Mähren",
        "Bukowina",
        "Siebenbürgen",
        "Krain",
        "Istrien",
        "Dalmatien",
        "Südtirol",
        "Salzkammergut",
        "Wachau",
        "Waldviertel",
        "Weinviertel",
        "Mühlviertel",
        "Europa",
        "Amerika",
        "Nordamerika",
        "Südamerika",
        "Asien",
        "Afrika",
        "Orient",
        "Mittelmeer",
        "Alpen",
        "Balkan",
        "Preußen",
        "Westfalen",
        "Thüringen",
        "Baden",
        "Württemberg",
        "Lombardei",
        "Venetien",
        "Toskana",
        "Grönland",
        "Mitteleuropa",
        "Kleinasien",
        "Cornwall",
        "Tasmanien",
        "Sudetenland",
        "Schottland",
        "Irland",
        "Sibirien",
        "Kaukasus",
        "Pommern",
        "Ostpreußen",
        "Elsass",
        "Lothringen",
        "Flandern",
        "Holland",
        "Kaernten",
        "Kärnten",
        "Oberoesterreich",
        "Niederoesterreich",
        "Moravia",
        "Bohemia",
        "Tyrol",
        "Osteuropa",
    ]
)
PLACE_RULES = (
    ("settlement", re.compile(r"^(Gemeinde|Stadt|Markt|Dorf)\s", re.I)),
    (
        "district",
        re.compile(
            r"\d+\.\s*Bezirk|\bBezirk\b|^Wien-[A-ZÄÖÜ]|Gemeindebezirk|^Landstra(ß|ss)e$",
            re.I,
        ),
    ),
    (
        "address",
        re.compile(
            r"(gasse|straße|strasse|platz|weg|allee|lände|markt|zeile|\bring)\s*\d+",
            re.I,
        ),
    ),
    (
        "street",
        re.compile(
            r"(gasse|straße|strasse|platz|weg|allee|lände|zeile)\b|\b(Ring|Graben)\b",
            re.I,
        ),
    ),
    (
        "building",
        re.compile(
            # suffixes that end German compound names of buildings, plus whole words that would otherwise match the
            # endings of settlement names (Salzburg, Hamburg, Pfannhof)
            r"(kirche|kapelle|kloster|palais|palast|museum|galerie|künstlerhaus|musikverein|theater|bahnhof|brücke|"
            r"friedhof|spital|krankenhaus|rathaus|synagoge|universität|kaserne|landesausstellungspark)\b"
            r"|\b(Schloss|Schloß|Burg|Basilika|Chateau|Château|Castello|Stift|Dom|Tempel|Schule|Hof|Park|Garten|Salon|Oper|Kunstsalon)\b",
            re.I,
        ),
    ),
)
GRANULARITY_ORDER = (
    "address",
    "building",
    "street",
    "district",
    "settlement",
    "region",
    "country",
)

# Ordered: the first matching rule names the class. EDTF renderings are proposals for the time normalisation.
DATE_RULES: tuple[tuple[str, re.Pattern, str], ...] = (
    (
        "placeholder",
        re.compile(
            r"^\[?(ohne Jahresangabe|o\.\s?J\.?|s\.\s?a\.?|undatiert|n\.\s?d\.?|unbekannt|unknown|ohne Datum)\]?$",
            re.I,
        ),
        "null",
    ),
    ("iso-day", re.compile(r"^\d{4}-\d{2}-\d{2}$"), "YYYY-MM-DD"),
    ("iso-month", re.compile(r"^\d{4}-(0[1-9]|1[0-2])$"), "YYYY-MM"),
    ("year-range-abbreviated", re.compile(r"^\d{4}-\d{2}$"), "YYYY/YYYY from YYYY-YY"),
    ("year", re.compile(r"^\d{3,4}$"), "YYYY"),
    ("year-range", re.compile(r"^\d{3,4}\s*[-\u2013/]\s*\d{3,4}$"), "YYYY/YYYY"),
    ("year-open-range", re.compile(r"^\d{4}\s*-$"), "YYYY/.."),
    ("bracketed-year", re.compile(r"^\[\d{3,4}\]$"), "YYYY (cataloguer-supplied)"),
    (
        "bracketed-year-range",
        re.compile(r"^\[\d{3,4}\s*[-\u2013/]\s*\d{3,4}\]$"),
        "YYYY/YYYY (cataloguer-supplied)",
    ),
    ("uncertain-year", re.compile(r"^\[?\d{3,4}\s*\(?\?\)?\]?$"), "YYYY?"),
    (
        "approximate-year",
        re.compile(
            r"^\[?(um|ca\.?|circa|etwa|s\.\s?a\.\s*(ca\.)?)\s*\d{3,4}\s*(\(\?\))?\]?$",
            re.I,
        ),
        "YYYY~",
    ),
    (
        "approximate-range",
        re.compile(r"^(um|ca\.?|circa)\s*\d{3,4}\s*[-\u2013/]\s*\d{3,4}", re.I),
        "YYYY~/YYYY~",
    ),
    (
        "after-before",
        re.compile(r"^(nach|vor|ab|bis|frühestens|spätestens)\s*\d{3,4}", re.I),
        "YYYY/.. or ../YYYY",
    ),
    ("day-german", re.compile(r"^\d{1,2}\.\s?\d{1,2}\.\s?\d{4}$"), "YYYY-MM-DD"),
    ("month-german", re.compile(r"^\d{1,2}\.\s?\d{4}$"), "YYYY-MM"),
    (
        "day-range-german",
        re.compile(
            r"^\d{1,2}\.\s?(\d{1,2}\.)?\s?[-\u2013]\s?\d{1,2}\.\s?\d{1,2}\.\s?\d{4}"
        ),
        "YYYY-MM-DD/YYYY-MM-DD",
    ),
    (
        "month-name",
        re.compile(
            r"^(\d{1,2}\.\s*)?(Jänner|Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s+\d{4}",
            re.I,
        ),
        "YYYY-MM",
    ),
    ("decade", re.compile(r"^\d{3}0er(\s*Jahre)?$"), "YYYX"),
    (
        "century-part",
        re.compile(
            r"(Anfang|Ende|Mitte|Hälfte|Viertel|Drittel)\s.*\d{1,2}\.\s*(Jh|Jahrh)",
            re.I,
        ),
        "YY00/YY99 narrowed",
    ),
    (
        "century-range",
        re.compile(r"^\d{1,2}\.\s*[-\u2013/]\s*\d{1,2}\.\s*(Jh|Jahrh)", re.I),
        "YY00/YY99",
    ),
    (
        "century",
        re.compile(r"\d{1,2}\.\s*(Jh|Jahrh)|\d{1,2}(st|nd|rd|th)\s+century", re.I),
        "YYXX",
    ),
    ("bce", re.compile(r"v\.\s?Chr|BC\b|BCE\b", re.I), "-YYYY"),
    ("year-with-note", re.compile(r"^\[?\d{3,4}\]?\s*[\(;,]"), "YYYY plus note"),
    ("period-name", re.compile(r"^[^\d]+$"), "period lookup"),
    ("text-with-year", re.compile(r"\d{3,4}"), "free text with year"),
)
# date classes that mark a value in a place field as a date (MAK and Freud Museum coverage)
COVERAGE_DATES = frozenset(
    {
        "year-range",
        "year-open-range",
        "year",
        "day-german",
        "month-german",
        "iso-day",
        "text-with-year",
    }
)
WIDTH_CLASSES = ("day", "≤1 y", "2-10 y", "11-50 y", "51-100 y", "101-500 y", ">500 y")


def _norm(text: str) -> str:
    """Lower-case, fold ß and strip a trailing parenthesis such as "(Sohn)", for surname comparison."""
    text = re.sub(r"\s*\(.*?\)\s*$", "", text).lower().replace("ß", "ss")
    return re.sub(r"[^\w\s-]", "", text).strip()


def plain(value: object) -> str:
    if isinstance(value, list):
        return plain(value[0]) if value else ""
    if isinstance(value, dict):
        return str(value.get("@value") or value.get("id") or "")
    return str(value or "")


def values_of(value: object) -> Iterator[tuple[str, dict | None]]:
    """Yield (label, entity or None) for every value of an EDM property."""
    for item in value if isinstance(value, list) else [value]:
        if isinstance(item, dict) and "id" in item:
            labels = item.get("prefLabel") or []
            labels = labels if isinstance(labels, list) else [labels]
            # prefer a German label where several languages are given
            de = [
                plain(lab)
                for lab in labels
                if isinstance(lab, dict) and lab.get("@language") == "de"
            ]
            yield (de[0] if de else plain(labels) if labels else ""), item
        elif item not in (None, "", []):
            yield plain(item).strip(), None


def uris_in(value: object) -> Iterator[str]:
    """Every http(s) string anywhere inside a value, including entity ids and links on entities."""
    if isinstance(value, str):
        if value.startswith(("http://", "https://")):
            yield value
    elif isinstance(value, list):
        for item in value:
            yield from uris_in(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from uris_in(item)


def vocabularies(uris: list[str]) -> set[str]:
    return {name for name, rx in VOCABS.items() for uri in uris if rx.search(uri)}


def classify_place(label: str) -> tuple[str, str | None, bool]:
    """Return (granularity class, stated role, cataloguer brackets) for one place label."""
    text = label.strip()
    role = None
    if m := ROLE_PREFIX.match(text):
        role, text = m.group(1), m.group(2).strip()
    if not text or PLACEHOLDER.match(text):
        return "placeholder", role, False
    bracketed = text.startswith("[") and text.endswith("]")
    text = text.strip("[] ")
    found = set()
    for part in (p.strip() for p in text.split(",")):
        if part in COUNTRIES:
            found.add("country")
        elif part in REGIONS:
            found.add("region")
        else:
            found.add(
                next(
                    (name for name, rx in PLACE_RULES if rx.search(part)), "settlement"
                )
            )
    finest = next(g for g in GRANULARITY_ORDER if g in found)
    return finest, role, bracketed


DATE_ROLE = re.compile(r"^([^\d:]{3,30}):\s*(.+)$")


def split_date_role(text: str) -> tuple[str | None, str]:
    """Split a role prefix such as "Entwurf: 1817 - 1818" (Akademie) from the date it qualifies."""
    if m := DATE_ROLE.match(text.strip()):
        return m.group(1).strip(), m.group(2)
    return None, text


def classify_date(text: str) -> str:
    stripped = split_date_role(text)[1].strip()
    if not stripped:
        return "empty"
    return next((name for name, rx, _ in DATE_RULES if rx.search(stripped)), "other")


def civil_year(seconds: int) -> int:
    """Proleptic Gregorian year of Unix epoch seconds (astronomical numbering), see profile_fields.civil_from_epoch."""
    days = seconds // EPOCH_DAY + 719468
    era = days // 146097
    doe = days - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    return yoe + era * 400 + (mp >= 10)


def width_class(lo: int, hi: int) -> str:
    if lo == hi:
        return "day"
    years = civil_year(hi) - civil_year(lo) + 1
    for limit, name in (
        (1, "≤1 y"),
        (10, "2-10 y"),
        (50, "11-50 y"),
        (100, "51-100 y"),
        (500, "101-500 y"),
    ):
        if years <= limit:
            return name
    return ">500 y"


def _load_spans(open_dir: Path) -> dict[str, tuple[int, int]]:
    spans: dict[str, tuple[int, int]] = {}
    files = sorted(open_dir.glob("*.jsonl.gz"))
    if not files:
        sys.exit(
            f"no search documents in {open_dir}; run scripts/harvest_open.py first"
        )
    for path in files:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                doc = json.loads(line)
                lo, hi = doc.get("dateMin"), doc.get("dateMax")
                if isinstance(lo, int) and isinstance(hi, int):
                    spans[doc["id"]] = (lo, hi)
    return spans


def _iter_stage(samples: Path, stage: str, errors: list[dict]) -> Iterator[dict]:
    paths = (
        sorted((samples / stage).glob("*.jsonl.gz"))
        if (samples / stage).is_dir()
        else [samples / f"{stage}.jsonl"]
    )
    if not paths or not paths[0].exists():
        sys.exit(f"no sample {stage} in {samples}; run scripts/sample.py first")
    for path in paths:
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as fh:
            for number, line in enumerate(fh, 1):
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    errors.append(
                        {"file": path.name, "line": number, "error": str(exc)}
                    )


class Tally:
    """All counters of the analysis, keyed by provider where a per-provider view is needed."""

    def __init__(self) -> None:
        self.records: Counter = Counter()
        self.present: dict[str, Counter] = defaultdict(Counter)
        self.combos: dict[str, Counter] = defaultdict(Counter)
        self.vocab: dict[str, Counter] = defaultdict(Counter)
        self.place_values: dict[str, Counter] = defaultdict(
            Counter
        )  # provider -> (prop, granularity)
        self.place_labels: Counter = Counter()
        self.place_label_class: dict[str, str] = {}
        self.place_label_uri: Counter = Counter()
        self.place_examples: dict[str, list] = defaultdict(list)
        self.place_roles: Counter = Counter()
        self.bracketed: Counter = Counter()
        self.place_with_authority: dict[str, Counter] = defaultdict(Counter)
        self.date_classes: dict[str, Counter] = defaultdict(
            Counter
        )  # provider -> (prop, class)
        self.date_class_total: Counter = Counter()
        self.date_examples: dict[str, Counter] = defaultdict(Counter)
        self.widths: dict[str, Counter] = defaultdict(Counter)
        self.decades: dict[str, Counter] = defaultdict(Counter)
        self.link_records: dict[str, Counter] = defaultdict(Counter)
        self.link_ids: dict[str, Counter] = defaultdict(Counter)
        self.link_providers: dict[str, dict[str, set]] = defaultdict(
            lambda: defaultdict(set)
        )
        self.wb_spatial: Counter = Counter()
        self.date_roles: Counter = Counter()
        self.letters: Counter = Counter()

    def add(self, line: dict, span: tuple[int, int] | None) -> None:
        agg = line["content"]
        cho = agg.get("aggregatedCHO") or {}
        provider = (
            plain(agg.get("dataProvider")) or line.get("institution_id") or "unknown"
        )
        self.records[provider] += 1
        has = self._presence(cho, span)
        for field, ok in has.items():
            self.present[provider][field] += ok
        self.combos[provider][tuple(f for f in COMBO_FIELDS if has[f])] += 1
        for name in vocabularies(list(uris_in(cho))):
            self.vocab[provider][name] += 1
        self._places(provider, cho)
        self._dates(provider, cho)
        self._time(provider, span)
        self._links(provider, cho)
        if provider == "Wienbibliothek im Rathaus":
            self._letter(cho)

    def _letter(self, cho: dict) -> None:
        """Count Wienbibliothek letters whose recipient, named in the title, is also a GND subject entity."""
        title = plain(cho.get("title"))
        kind = "letter" if title.startswith("Brief") else "other"
        self.wb_spatial[(kind, bool(cho.get("spatial")))] += 1
        if not title.startswith("Brief an "):
            return
        self.letters["letters"] += 1
        subjects = [
            (label, ent)
            for label, ent in values_of(cho.get("subject") or [])
            if ent is not None and "d-nb.info/gnd/" in str(ent["id"])
        ]
        creators = [
            ent
            for _, ent in values_of(cho.get("creator") or [])
            if ent is not None and "d-nb.info/gnd/" in str(ent["id"])
        ]
        self.letters["with GND subject"] += bool(subjects)
        self.letters["with GND creator"] += bool(creators)
        words = _norm(title.removeprefix("Brief an ")).split()
        surname = words[-1] if words else ""
        matched = any(
            surname and _norm(label.split(",")[0]).split()[-1:] == [surname]
            for label, _ in subjects
        )
        self.letters["recipient surname = GND subject surname"] += matched
        self.letters["recipient matched and GND creator"] += matched and bool(creators)

    def _presence(self, cho: dict, span: tuple[int, int] | None) -> dict[str, bool]:
        places = [
            (p, lab)
            for p in PLACE_PROPS[:2]
            for lab, ent in values_of(cho.get(p) or [])
            if ent is None or ent.get("type") != "TimeSpan"
        ]
        # MAK and the Freud Museum put dates into coverage; a date there is no place
        real_places = [
            lab
            for p, lab in places
            if classify_place(lab)[0] != "placeholder"
            and not (p == "coverage" and classify_date(lab) in COVERAGE_DATES)
        ]
        date_text = any(
            classify_date(lab) not in ("placeholder", "empty")
            and (
                p != "coverage"
                or (ent is not None and ent.get("type") == "TimeSpan")
                or classify_date(lab) in COVERAGE_DATES
            )
            for p in DATE_PROPS
            for lab, ent in values_of(cho.get(p) or [])
        )
        return {
            "place": bool(real_places),
            "date": bool(span) or date_text,
            "dateMin": bool(span),
            "creator": bool(cho.get("creator")),
            "description": bool(cho.get("description")),
            "subject": bool(cho.get("subject")),
            "currentLocation": bool(cho.get("currentLocation")),
        }

    def _places(self, provider: str, cho: dict) -> None:
        any_authority = False
        for prop in PLACE_PROPS:
            for label, entity in values_of(cho.get(prop) or []):
                if entity is not None and entity.get("type") == "TimeSpan":
                    continue
                gran, role, bracketed = classify_place(label)
                if prop == "coverage" and classify_date(label) in COVERAGE_DATES:
                    gran = "date in place field"
                vocab = vocabularies(list(uris_in(entity))) if entity else set()
                authority = bool(vocab & set(PLACE_AUTHORITIES))
                any_authority |= authority and prop != "currentLocation"
                self.place_values[provider][(prop, gran)] += 1
                self.place_with_authority[provider][(prop, authority)] += 1
                if prop == "currentLocation":
                    continue
                self.place_labels[label] += 1
                self.place_label_class[label] = gran
                self.place_label_uri[label] += authority
                if role:
                    self.place_roles[(provider, role)] += 1
                if bracketed:
                    self.bracketed[provider] += 1
                if (
                    len(self.place_examples[gran]) < 12
                    and label not in self.place_examples[gran]
                ):
                    self.place_examples[gran].append(label)
        self.present[provider]["place_authority"] += any_authority

    def _dates(self, provider: str, cho: dict) -> None:
        for prop in DATE_PROPS:
            for label, entity in values_of(cho.get(prop) or []):
                if (
                    prop == "coverage"
                    and entity is not None
                    and entity.get("type") != "TimeSpan"
                ):
                    continue  # coverage places are counted as places
                if (
                    prop == "coverage"
                    and entity is None
                    and classify_date(label) in ("period-name", "other")
                ):
                    continue  # a plain coverage label without digits is a place label
                cls = classify_date(label)
                role = split_date_role(label)[0]
                if role:
                    self.date_roles[(provider, prop, role)] += 1
                self.date_classes[provider][(prop, cls)] += 1
                self.date_class_total[(prop, cls)] += 1
                ex = self.date_examples[f"{prop}|{cls}"]
                if label in ex or len(ex) < 200:
                    ex[label] += 1

    def _time(self, provider: str, span: tuple[int, int] | None) -> None:
        if not span:
            self.widths[provider]["undated"] += 1
            self.decades[provider]["undated"] += 1
            return
        lo, hi = span
        self.widths[provider][width_class(lo, hi)] += 1
        year = civil_year(lo)
        self.decades[provider]["<1400" if year < 1400 else str(year // 10 * 10)] += 1

    def _links(self, provider: str, cho: dict) -> None:
        for prop in LINK_PROPS:
            ids = set()
            for _, entity in values_of(cho.get(prop) or []):
                if entity is None:
                    continue
                uid = str(entity["id"])
                # normalise GND ids, which arrive with http and https
                uid = re.sub(r"^https?://d-nb\.info/gnd/", "gnd:", uid)
                ids.add(uid)
            if not ids:
                continue
            self.link_records[provider][prop] += 1
            for uid in ids:
                self.link_ids[prop][uid] += 1
                self.link_providers[prop][uid].add(provider)


def _top_examples(counter: Counter, n: int = 5) -> list[list]:
    return [[k, v] for k, v in counter.most_common(n)]


def summarise(t: Tally) -> dict:
    providers = [p for p, _ in t.records.most_common()]
    total = sum(t.records.values())
    labels_by_class: Counter = Counter()
    records_by_class: Counter = Counter()
    labels_with_uri: Counter = Counter()
    for label, n in t.place_labels.items():
        cls = t.place_label_class[label]
        labels_by_class[cls] += 1
        records_by_class[cls] += n
        labels_with_uri[cls] += t.place_label_uri[label] > 0
    links = {}
    for prop, ids in t.link_ids.items():
        links[prop] = {
            "records_with_id": sum(t.link_records[p][prop] for p in providers),
            "distinct_ids": len(ids),
            "ids_in_2_or_more_records": sum(1 for n in ids.values() if n >= 2),
            "ids_across_providers": sum(
                1 for s in t.link_providers[prop].values() if len(s) >= 2
            ),
            "top_shared": sorted(
                (
                    [uid, ids[uid], sorted(s)]
                    for uid, s in t.link_providers[prop].items()
                    if len(s) >= 2
                ),
                key=lambda r: -r[1],
            )[:10],
        }
    return {
        "records": total,
        "providers": providers,
        "records_per_provider": dict(t.records),
        "presence": {p: dict(t.present[p]) for p in providers},
        "combinations": {
            p: _top_examples(
                Counter({"+".join(k) or "none": v for k, v in t.combos[p].items()}), 12
            )
            for p in providers
        },
        "place_date_quadrants": {
            p: {
                q: sum(
                    v
                    for k, v in t.combos[p].items()
                    if (("place" in k), ("date" in k)) == key
                )
                for q, key in (
                    ("place and date", (True, True)),
                    ("only date", (False, True)),
                    ("only place", (True, False)),
                    ("neither", (False, False)),
                )
            }
            for p in providers
        },
        "combinations_all": _top_examples(
            sum(
                (
                    Counter({"+".join(k) or "none": v for k, v in t.combos[p].items()})
                    for p in providers
                ),
                Counter(),
            ),
            20,
        ),
        "vocabularies": {p: dict(t.vocab[p]) for p in providers},
        "place_values": {
            p: {f"{k[0]}|{k[1]}": v for k, v in t.place_values[p].items()}
            for p in providers
        },
        "place_authority": {
            p: {f"{k[0]}|{k[1]}": v for k, v in t.place_with_authority[p].items()}
            for p in providers
        },
        "place_labels_distinct": len(t.place_labels),
        "place_labels_by_class": dict(labels_by_class),
        "place_records_by_class": dict(records_by_class),
        "place_labels_with_uri_by_class": dict(labels_with_uri),
        "place_examples": dict(t.place_examples),
        "place_top_labels": _top_examples(t.place_labels, 40),
        "place_roles": [[p, r, n] for (p, r), n in t.place_roles.most_common()],
        "place_bracketed": dict(t.bracketed),
        "date_classes": {
            p: {f"{k[0]}|{k[1]}": v for k, v in t.date_classes[p].items()}
            for p in providers
        },
        "date_class_total": [
            [k[0], k[1], v] for k, v in t.date_class_total.most_common()
        ],
        "date_examples": {k: _top_examples(v, 6) for k, v in t.date_examples.items()},
        "date_roles": [
            [p, prop, r, n] for (p, prop, r), n in t.date_roles.most_common(40)
        ],
        "date_rules": [[name, rx.pattern, edtf] for name, rx, edtf in DATE_RULES],
        "widths": {p: dict(t.widths[p]) for p in providers},
        "decades": {p: dict(t.decades[p]) for p in providers},
        "links": links,
        "wienbibliothek_letters": dict(t.letters),
        "wienbibliothek_spatial_by_kind": {
            f"{k[0]}|{'spatial' if k[1] else 'no spatial'}": v
            for k, v in t.wb_spatial.items()
        },
    }


def render_markdown(s: dict, stage: str, generated: str) -> str:
    total = s["records"]
    top = s["providers"]
    lines = [
        f"# EDA of {stage}, generated {generated}",
        "",
        f"{total} records. Produced by `analysis/eda.py --stage {stage}`.",
        "",
    ]
    lines += [
        "## Completeness per provider (% of records)",
        "",
        "| Provider | records | place | place URI | date | dateMin | creator | description | subject |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for p in top:
        n = s["records_per_provider"][p]
        pr = s["presence"][p]
        cells = [
            f"{100 * pr.get(f, 0) / n:.0f}"
            for f in (
                "place",
                "place_authority",
                "date",
                "dateMin",
                "creator",
                "description",
                "subject",
            )
        ]
        lines.append(f"| {p} | {n} | " + " | ".join(cells) + " |")
    allp = Counter()
    for p in top:
        allp.update(s["presence"][p])
    lines.append(
        "| all | "
        + str(total)
        + " | "
        + " | ".join(
            f"{100 * allp.get(f, 0) / total:.0f}"
            for f in (
                "place",
                "place_authority",
                "date",
                "dateMin",
                "creator",
                "description",
                "subject",
            )
        )
        + " |"
    )
    lines += [
        "",
        "## Records with a URI of each vocabulary (%)",
        "",
        "| Provider | " + " | ".join(VOCABS) + " |",
        "|---" * (len(VOCABS) + 1) + "|",
    ]
    for p in top:
        n = s["records_per_provider"][p]
        lines.append(
            f"| {p} | "
            + " | ".join(
                f"{100 * s['vocabularies'][p].get(v, 0) / n:.0f}" for v in VOCABS
            )
            + " |"
        )
    lines += [
        "",
        "## Field combinations, all providers",
        "",
        "| combination | records |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in s["combinations_all"]]
    lines += [
        "",
        "## Place labels by granularity class (spatial and coverage, all values)",
        "",
    ]
    lines += [
        f"{s['place_labels_distinct']} distinct labels.",
        "",
        "| class | distinct labels | values | labels with authority URI | examples |",
        "|---|---|---|---|---|",
    ]
    for cls, n in sorted(
        s["place_labels_by_class"].items(),
        key=lambda kv: -s["place_records_by_class"][kv[0]],
    ):
        ex = "; ".join(s["place_examples"].get(cls, [])[:6]).replace("|", "/")
        lines.append(
            f"| {cls} | {n} | {s['place_records_by_class'][cls]} | {s['place_labels_with_uri_by_class'].get(cls, 0)} | {ex} |"
        )
    lines += [
        "",
        "## Stated place roles (label prefixes)",
        "",
        "| Provider | role | values |",
        "|---|---|---|",
    ]
    lines += [f"| {p} | {r} | {n} |" for p, r, n in s["place_roles"]]
    lines += [
        "",
        f"Cataloguer-bracketed place labels per provider: {s['place_bracketed']}",
        "",
        "## Stated date roles (label prefixes)",
        "",
        "| Provider | field | role | values |",
        "|---|---|---|---|",
    ]
    lines += [f"| {p} | {prop} | {r} | {n} |" for p, prop, r, n in s["date_roles"]]
    lines += [
        "",
        "## Date string classes, all providers",
        "",
        "| field | class | values | proposed EDTF | top examples |",
        "|---|---|---|---|---|",
    ]
    edtf = {name: e for name, _, e in s["date_rules"]}
    for prop, cls, n in s["date_class_total"]:
        ex = "; ".join(
            f"{k} ({v})" for k, v in s["date_examples"].get(f"{prop}|{cls}", [])[:4]
        ).replace("|", "/")
        lines.append(f"| {prop} | {cls} | {n} | {edtf.get(cls, '')} | {ex} |")
    lines += [
        "",
        "## Width of the dateMin/dateMax interval per provider (% of records)",
        "",
        "| Provider | undated | " + " | ".join(WIDTH_CLASSES) + " |",
        "|---" * (len(WIDTH_CLASSES) + 2) + "|",
    ]
    for p in top:
        n = s["records_per_provider"][p]
        w = s["widths"][p]
        lines.append(
            f"| {p} | {100 * w.get('undated', 0) / n:.0f} | "
            + " | ".join(f"{100 * w.get(c, 0) / n:.0f}" for c in WIDTH_CLASSES)
            + " |"
        )
    lines += [
        "",
        "## Linking fields",
        "",
        "| property | records with id | distinct ids | ids in 2+ records | ids across providers |",
        "|---|---|---|---|---|",
    ]
    for prop, link in sorted(
        s["links"].items(), key=lambda kv: -kv[1]["records_with_id"]
    ):
        lines.append(
            f"| {prop} | {link['records_with_id']} | {link['distinct_ids']} | {link['ids_in_2_or_more_records']} | {link['ids_across_providers']} |"
        )
    lines += [
        "",
        f"Wienbibliothek spatial by record kind: {s['wienbibliothek_spatial_by_kind']}",
        "",
        f"Wienbibliothek letters (title 'Brief an ...'): {s['wienbibliothek_letters']}",
        "",
    ]
    return "\n".join(lines)


def plot(s: dict, out: Path) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm

    out.mkdir(parents=True, exist_ok=True)
    written = []
    providers = s["providers"][
        :25
    ]  # largest providers first; the long tail of tiny museums would only add noise
    short = [p if len(p) <= 34 else p[:32] + "…" for p in providers]

    def save(fig: object, name: str) -> None:
        fig.savefig(out / name, dpi=130, bbox_inches="tight")
        plt.close(fig)
        written.append(str(out / name))

    fields = (
        "place",
        "place_authority",
        "date",
        "dateMin",
        "creator",
        "description",
        "subject",
    )
    matrix = [
        [
            100 * s["presence"][p].get(f, 0) / s["records_per_provider"][p]
            for f in fields
        ]
        for p in providers
    ]
    vocab = [
        [
            100 * s["vocabularies"][p].get(v, 0) / s["records_per_provider"][p]
            for v in VOCABS
        ]
        for p in providers
    ]
    fig, axes = plt.subplots(
        1,
        2,
        figsize=(14, 0.32 * len(providers) + 2),
        gridspec_kw={"width_ratios": [len(fields), len(VOCABS)]},
    )
    for ax, data, cols, title in (
        (axes[0], matrix, fields, "fields filled (%)"),
        (axes[1], vocab, list(VOCABS), "records with vocabulary URI (%)"),
    ):
        im = ax.imshow(data, aspect="auto", cmap="Blues", vmin=0, vmax=100)
        ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
        ax.set_yticks(
            range(len(providers)), short if ax is axes[0] else [""] * len(providers)
        )
        ax.set_title(title)
        for i, row in enumerate(data):
            for j, v in enumerate(row):
                ax.text(
                    j,
                    i,
                    f"{v:.0f}",
                    ha="center",
                    va="center",
                    fontsize=7,
                    color="white" if v > 60 else "black",
                )
    fig.colorbar(im, ax=axes, shrink=0.5)
    save(fig, "completeness_vocabularies.png")

    combos = s["combinations_all"][:15]
    fig, (ax_bar, ax_dot) = plt.subplots(
        2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [3, 2]}
    )
    ax_bar.bar(range(len(combos)), [v for _, v in combos], color="#3b6ea5")
    ax_bar.set_ylabel("records")
    ax_bar.set_title("Combinations of filled fields, all OPEN records")
    for i, (key, _) in enumerate(combos):
        members = set(key.split("+"))
        for j, f in enumerate(COMBO_FIELDS):
            ax_dot.scatter(i, j, s=40, color="#222" if f in members else "#ddd")
    ax_dot.set_yticks(range(len(COMBO_FIELDS)), COMBO_FIELDS)
    ax_dot.set_xticks([])
    save(fig, "field_combinations.png")

    widths = ("undated", *WIDTH_CLASSES)
    colors = [
        "#cccccc",
        "#08306b",
        "#2171b5",
        "#4292c6",
        "#6baed6",
        "#9ecae1",
        "#c6dbef",
        "#fdae6b",
    ]
    fig, ax = plt.subplots(figsize=(10, 0.32 * len(providers) + 1.5))
    left = [0.0] * len(providers)
    for w, c in zip(widths, colors, strict=True):
        vals = [
            100 * s["widths"][p].get(w, 0) / s["records_per_provider"][p]
            for p in providers
        ]
        ax.barh(range(len(providers)), vals, left=left, color=c, label=w)
        left = [a + b for a, b in zip(left, vals, strict=True)]
    ax.set_yticks(range(len(providers)), short)
    ax.invert_yaxis()
    ax.set_xlabel("% of records")
    ax.set_title("Width of the dateMin/dateMax interval")
    ax.legend(ncol=4, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, 1.04))
    save(fig, "interval_width.png")

    decades = [str(d) for d in range(1400, 2030, 10)]
    totals = Counter()
    for p in s["providers"]:
        totals.update(s["decades"][p])
    keys = ["<1400", *decades, "undated"]
    fig, ax = plt.subplots(figsize=(14, 4))
    ax.bar(
        range(len(keys)),
        [totals.get(k, 0) for k in keys],
        color=["#999"] + ["#3b6ea5"] * len(decades) + ["#d95f02"],
    )
    ax.set_xticks(
        range(0, len(keys), 5), [keys[i] for i in range(0, len(keys), 5)], rotation=45
    )
    ax.set_ylabel("records")
    ax.set_title("Start decade of dateMin, with the undated records as their own bin")
    save(fig, "decades.png")

    heat_keys = [str(d) for d in range(1500, 2030, 10)]
    heat = [
        [s["decades"][p].get(k, 0) or float("nan") for k in heat_keys]
        for p in providers
    ]
    fig, ax = plt.subplots(figsize=(14, 0.32 * len(providers) + 1.5))
    im = ax.imshow(heat, aspect="auto", cmap="viridis", norm=LogNorm(vmin=1))
    ax.set_xticks(
        range(0, len(heat_keys), 5),
        [heat_keys[i] for i in range(0, len(heat_keys), 5)],
        rotation=45,
    )
    ax.set_yticks(range(len(providers)), short)
    ax.set_title("Records per provider and start decade (log scale)")
    fig.colorbar(im, ax=ax, shrink=0.6)
    save(fig, "provider_decade.png")

    classes = (
        "placeholder",
        "country",
        "region",
        "settlement",
        "district",
        "street",
        "building",
        "address",
        "date in place field",
    )
    gran = []
    for p in providers:
        c = Counter()
        for key, v in s["place_values"][p].items():
            prop, g = key.split("|", 1)
            if prop != "currentLocation":
                c[g] += v
        gran.append(c)
    fig, ax = plt.subplots(figsize=(10, 0.32 * len(providers) + 1.5))
    left = [0.0] * len(providers)
    palette = [
        "#bbbbbb",
        "#08519c",
        "#3182bd",
        "#6baed6",
        "#31a354",
        "#74c476",
        "#e6550d",
        "#fd8d3c",
        "#9e9ac8",
    ]
    for cls, col in zip(classes, palette, strict=True):
        vals = [c.get(cls, 0) for c in gran]
        ax.barh(range(len(providers)), vals, left=left, color=col, label=cls)
        left = [a + b for a, b in zip(left, vals, strict=True)]
    ax.set_xscale("symlog")
    ax.set_yticks(range(len(providers)), short)
    ax.invert_yaxis()
    ax.set_xlabel("place values in spatial and coverage (symlog)")
    ax.set_title("Granularity class of place values (heuristic)")
    ax.legend(ncol=3, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, 1.04))
    save(fig, "place_granularity.png")
    return written


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", default="S3")
    parser.add_argument("--samples", type=Path, default=Path("data/samples"))
    parser.add_argument("--open-dir", type=Path, default=Path("data/open"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/analysis"))
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args(argv)
    spans = _load_spans(args.open_dir)
    tally, errors = Tally(), []
    missing_span_source = 0
    for line in _iter_stage(args.samples, args.stage, errors):
        try:
            kp_id = line["kp_id"]
            tally.add(line, spans.get(kp_id))
        except (KeyError, TypeError, AttributeError) as exc:
            errors.append({"kp_id": line.get("kp_id"), "error": repr(exc)})
            missing_span_source += 1
    generated = datetime.now(UTC).isoformat(timespec="seconds")
    summary = {
        "generated": generated,
        "stage": args.stage,
        **summarise(tally),
        "errors": errors[:200],
        "error_count": len(errors),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    if not args.no_plots:
        summary["plots"] = plot(summary, args.out_dir / "plots" / args.stage)
    (args.out_dir / f"eda_{args.stage}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    (args.out_dir / f"eda_{args.stage}.md").write_text(
        render_markdown(summary, args.stage, generated), encoding="utf-8"
    )
    print(
        f"{summary['records']} records, {len(summary['providers'])} providers, {len(errors)} errors"
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
