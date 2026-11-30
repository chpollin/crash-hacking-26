"""Stage 2: clean, deduplicate and classify every place value of a sample.

Input: `data/spacetime/<sample>/records.jsonl` (stage 1). Output:
- `places.jsonl`: one row per distinct place key with the original labels and
  their counts, the cleaned form, flags, placeholder reason, granularity guess
  and the institution's authority URIs;
- `mentions.jsonl`: per record, each place value with its place key, role
  (`pipeline/roles.py`) and verbatim label, which reconcile and build use;
- `places-report.json`: counts by field, provider, flag and authority.

All values of `spatial`, `currentLocation` and `coverage` are read, not only
the first. Within one record, values of one field that clean to the same label
are one mention, and the authority URI of an entity value is paired with the
plain-string value of the same label (Wienbibliothek delivers "Wien" as a
string and again as a GND entity). Coverage values that parse as dates (MAK
periods) are time, not place, and are left out here.

Cleaning (each step leaves a flag):
- currentLocation shelfmarks: " ; H.I.N.-63774" -> the part before ";", and
  a value that is only a shelfmark is no place (`shelfmark-only`);
- role prefix of the Akademie ("Dargestellter Ort: Rom") -> prefix and "Rom";
- sine loco "[S.l. Wien?]" -> "Wien", flagged `sineLoco`, bracketed, uncertain;
- brackets "[Wien]" -> "Wien", flag `bracketed` (cataloguer-supplied);
- a trailing "?" -> flag `uncertain`;
- surrounding punctuation is trimmed.

PLACE_PLACEHOLDER lists the explicit statements that no place is known, as
found in S1, S2 and all OPEN records (S3 profile, 2026-11-30): "o.O." (33,448
Wienbibliothek values), "unbekannt" (5,064), "[S.l.]" (1,662), "Ort nicht
ermittelt", "[Erscheinungsort nicht ermittelbar]", "Verschiedene", "[?]" and
their spelling variants. They give no statement and no lookup.

Granularity is guessed by `rule:label-granularity` (GRANULARITY_RULES below);
an authority's own type overrides the guess in stage 4. Vienna district
labels ("1. Bezirk: Innere Stadt, Wien", "Wien 3", "1030 Wien", "Wien,
Landstraße") get the GND form "Wien-<Bezirk>" as reconciliation label, so
that one district is one place key whichever spelling a provider uses.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from pipeline._common import read_jsonl, sample_out, slugify, write_json, write_jsonl
from pipeline.roles import ENGLISH_PREFIXES, LABEL_PREFIX_ROLES, role_of
from pipeline.timespan import parse_value
from pipeline.values import canonical_authority

AUTHORITY_ORDER = ("gnd", "geonames", "wikidata")
# A federal state named immediately after the label ("Marterl in Hafning, Steiermark",
# "Hafning (Steiermark)") takes precedence over the provider's state in stage 4.
TEXT_STATES = ("Burgenland", "Kärnten", "Niederösterreich", "Oberösterreich", "Salzburg", "Steiermark", "Tirol",
               "Vorarlberg", "Wien")  # fmt: skip
# Wien and Salzburg are cities as well as federal states: "Linz, Wien" lists two cities, and "Marianne
# Strobl, Wien" names a photographer's city. Those two count only in brackets ("Strobl
# (Salzburg)") or with the word Land ("Abtenau, Land Salzburg").
CITY_STATES = frozenset({"Wien", "Salzburg"})
LAND_AFTER = re.compile(
    rf"\s*(?:,\s*|\(\s*)(?P<land>(?:Bundes)?[Ll]and\s+)?(?P<state>{'|'.join(TEXT_STATES)})(?!\w)"
)
# Providers whose subject concepts without GND link are looked up by label:
# the Graz Museum names depicted streets and buildings as subjects
# ("Herrengasse (Graz)"), and the GND place filter in stage 4 decides.
SUBJECT_LABEL_PROVIDERS = frozenset({"graz-museum"})

PLACE_PLACEHOLDER = re.compile(
    r"^(?:o\.\s?o\.?|s\.\s?l\.?|ohne\s+ort|unbekannt|unknown|ort\s+unbekannt|"
    r"(?:erscheinungs|verlags)?ort\s+nicht\s+ermittel(?:t|bar)|verschiedene|diverse|n\.\s?a\.?|k\.\s?a\.?|"
    r"\?+|-+|x)$",
    re.IGNORECASE,
)
SINE_LOCO = re.compile(r"^\[?\s*s\.\s?l\.\s*\]?\s*", re.IGNORECASE)
PREFIX = re.compile(r"^(" + "|".join(re.escape(p) for p in LABEL_PREFIX_ROLES) + r"):\s*")

VIENNA_DISTRICTS = {
    1: "Innere Stadt",
    2: "Leopoldstadt",
    3: "Landstraße",
    4: "Wieden",
    5: "Margareten",
    6: "Mariahilf",
    7: "Neubau",
    8: "Josefstadt",
    9: "Alsergrund",
    10: "Favoriten",
    11: "Simmering",
    12: "Meidling",
    13: "Hietzing",
    14: "Penzing",
    15: "Rudolfsheim-Fünfhaus",
    16: "Ottakring",
    17: "Hernals",
    18: "Währing",
    19: "Döbling",
    20: "Brigittenau",
    21: "Floridsdorf",
    22: "Donaustadt",
    23: "Liesing",
}
DISTRICT_BY_NAME = {name: n for n, name in VIENNA_DISTRICTS.items()}
DISTRICT_NAMES = "|".join(re.escape(n) for n in sorted(DISTRICT_BY_NAME, key=len, reverse=True))
DISTRICT_PATTERNS = (
    re.compile(r"^(\d{1,2})\.\s*Bezirk:\s*[^,]+,\s*Wien$"),  # Wien Museum
    re.compile(r"^Wien\s*[-,]?\s*(\d{1,2})\.?$"),  # "Wien 3", "Wien 3."
    re.compile(r"^1(\d{2})0\s+Wien$"),  # postcode "1030 Wien"
    re.compile(rf"^Wien\s*[-,]\s*({DISTRICT_NAMES})$"),  # "Wien, Landstraße", "Wien-Innere Stadt"
)
VIENNA_ADDRESS = re.compile(r"^Wien\s*(\d{1,2})\.?,\s*\S")  # "Wien 8., Laudongasse 15-19"

STREET_WORD = r"(?:gasse|straße|strasse|platz|weg|ring|kai|allee|lände|gürtel|promenade|steig|zeile)"
ADDRESS = re.compile(rf"(?:{STREET_WORD}\b\.?\s*\d)|(?:\bNr\.\s*\d)", re.IGNORECASE)
STREET = re.compile(rf"\w{STREET_WORD}\b", re.IGNORECASE)
BUILDING = re.compile(
    r"(?i)(?:kirche|kapelle|\bdom|stift|kloster|schloss|palast|palais|museum|galerie|künstlerhaus|secession|"
    r"konzerthaus|musikverein|theater|\boper|bibliothek|rathaus|bahnhof|kunstsalon|hofburg|spital|krankenhaus|"
    r"schule|universität|kaserne|friedhof|denkmal|brunnen|brücke)\b"
)
COUNTRIES = frozenset(
    {
        "Österreich", "Austria", "Deutschland", "Germany", "Frankreich", "France", "Italien", "Italy", "Ungarn",
        "Hungary", "Ukraine", "Schweiz", "Switzerland", "Tschechien", "Tschechische Republik", "Polen", "Poland",
        "Brasilien", "Brazil", "Mexiko", "Mexico", "Russland", "Russia", "England", "Großbritannien", "USA",
        "Vereinigte Staaten", "Spanien", "Spain", "Niederlande", "Belgien", "Japan", "China", "Indien", "India",
        "Ägypten", "Egypt", "Griechenland", "Greece", "Türkei", "Turkey", "Slowenien", "Kroatien", "Rumänien",
        "Serbien", "Slowakei", "Dänemark", "Schweden", "Norwegen", "Portugal", "Syria", "Syrien", "Israel",
        "Palästina", "Bosnien und Herzegowina", "Bulgarien", "Liechtenstein", "Luxemburg", "Argentinien",
        "Kanada", "Australien",
    }
)  # fmt: skip
REGIONS = frozenset(
    {
        "Niederösterreich", "Oberösterreich", "Steiermark", "Kärnten", "Tirol", "Vorarlberg", "Burgenland",
        "Südtirol", "Galizien", "Bukowina", "Böhmen", "Mähren", "Schlesien", "Bayern", "Europa", "Asien",
        "Afrika", "Amerika", "Nordamerika", "Südamerika", "Kleinasien", "Mittelmeer", "Balkan", "Erde",
        "Salzkammergut", "Wachau", "Waldviertel", "Weinviertel", "Mühlviertel", "Innviertel", "Lungau",
        "Pinzgau", "Pongau", "Tennengau", "Siebenbürgen", "Dalmatien", "Istrien", "Krain",
    }
)  # fmt: skip
GRANULARITY_RULES = (
    "placeholder or shelfmark -> none",
    "Vienna district pattern -> district",
    "'Wien <n>., <street>' or street word + number or 'Nr. <n>' -> address",
    "'Gemeinde <X>, <Land>, <Staat>' -> settlement",
    "building word (Kirche, Museum, Galerie, Künstlerhaus ...) -> building",
    "street word suffix (-gasse, -straße, -platz ...) -> street",
    "COUNTRIES -> country; REGIONS -> region",
    "otherwise none (decided by the authority in stage 4)",
)


@dataclass(frozen=True)
class Cleaned:
    cleaned: str
    prefix: str | None
    bracketed: bool
    uncertain: bool
    sine_loco: bool
    shelfmark: str | None
    placeholder: str | None


def clean_label(label: str, field: str) -> Cleaned:
    """Cleaned form, flags and placeholder reason of one place label."""
    text = " ".join(label.split()).strip("<>")
    shelfmark = None
    if field == "currentLocation" and ";" in text:
        head, _, shelfmark = text.partition(";")
        text, shelfmark = head.strip(), shelfmark.strip()
        if not text:
            return Cleaned("", None, False, False, False, shelfmark, "shelfmark-only")
    prefix = None
    if match := PREFIX.match(text):
        prefix, text = match[1], text[match.end() :]
    bracketed = "[" in text or "]" in text
    sine_loco = False
    if match := SINE_LOCO.match(text):
        sine_loco, bracketed = True, True
        text = text[match.end() :]
    text = text.replace("[", "").replace("]", "").strip()
    uncertain = False
    while text.endswith("?"):
        uncertain, text = True, text[:-1].rstrip()
    text = text.strip(" ,;:")
    if not text:
        return Cleaned(
            "",
            prefix,
            bracketed,
            uncertain,
            sine_loco,
            shelfmark,
            "s.l." if sine_loco else "empty",
        )
    if PLACE_PLACEHOLDER.match(text):
        return Cleaned(text, prefix, bracketed, uncertain, sine_loco, shelfmark, text.lower())
    return Cleaned(text, prefix, bracketed, uncertain, sine_loco, shelfmark, None)


def vienna_district(text: str) -> int | None:
    for pattern in DISTRICT_PATTERNS:
        if match := pattern.match(text):
            value = match[1]
            number = DISTRICT_BY_NAME[value] if value in DISTRICT_BY_NAME else int(value)
            return number if number in VIENNA_DISTRICTS else None
    return None


def granularity_guess(text: str) -> str | None:
    """Granularity of a cleaned label by rule:label-granularity (GRANULARITY_RULES)."""
    if vienna_district(text):
        return "district"
    if VIENNA_ADDRESS.match(text) or ADDRESS.search(text):
        return "address"
    if re.match(r"^Gemeinde\s+[^,]+,", text):
        return "settlement"
    if BUILDING.search(text):
        return "building"
    if STREET.search(text):
        return "street"
    if text in COUNTRIES:
        return "country"
    if text in REGIONS:
        return "region"
    return None


def reconcile_label(text: str) -> str:
    """The label stage 4 looks up: the GND form for Vienna districts, else the cleaned text."""
    number = vienna_district(text)
    return f"Wien-{VIENNA_DISTRICTS[number]}" if number else text


def authority_key(
    uris: list[str],
) -> tuple[str | None, dict[str, list[str]], list[str]]:
    """(place key from the first authority by AUTHORITY_ORDER, authorities by kind, other ids)."""
    by_kind: dict[str, list[str]] = {kind: [] for kind in AUTHORITY_ORDER}
    others = []
    for uri in uris:
        found = canonical_authority(uri)
        if found and found[2] not in by_kind[found[0]]:
            by_kind[found[0]].append(found[2])
        elif not found:
            others.append(uri)
    for kind in AUTHORITY_ORDER:
        if by_kind[kind]:
            local = canonical_authority(by_kind[kind][0])[1]
            return f"{kind}:{local}", by_kind, others
    return None, by_kind, others


def label_key(text: str) -> str:
    return f"label:{reconcile_label(text)}"


def _record_mentions(record: dict) -> list[dict]:
    """Mentions of one record: one per field and cleaned label, URIs paired."""
    groups: dict[tuple[str, str], dict] = {}
    has_german_prefix = any(PREFIX.match(v["label"]) and not _english(v["label"]) for v in record["placeValues"])
    for value in record["placeValues"]:
        field, label = value["field"], value["label"]
        if field == "coverage":
            parsed = parse_value(label)
            if parsed.parsed is not None:
                continue  # a period ("1701-1800"), handled by stage 3
        cleaned = clean_label(label, field)
        if cleaned.prefix in ENGLISH_PREFIXES and has_german_prefix:
            continue  # the Akademie's English duplicate of a German label
        akey, by_kind, others = authority_key(value["uris"])
        group_key = (
            field,
            cleaned.cleaned if not cleaned.placeholder else f"placeholder:{label}",
        )
        group = groups.get(group_key)
        if group is None:
            predicate, rule = role_of(field, record["providerSlug"], cleaned.prefix)
            group = {
                "field": field,
                "verbatim": label,
                "cleaned": cleaned,
                "predicate": predicate,
                "roleRule": rule,
                "authorityKey": None,
                "authorities": {kind: [] for kind in by_kind},
                "institutionIds": [],
                "institutionCoordinates": None,
                "altLabels": [],
                "candidate": False,
            }
            groups[group_key] = group
        if akey and group["authorityKey"] is None:
            group["authorityKey"] = akey
        for kind, uris in by_kind.items():
            group["authorities"][kind].extend(u for u in uris if u not in group["authorities"][kind])
        group["institutionIds"].extend(u for u in others if u not in group["institutionIds"])
        group["altLabels"].extend(a for a in value["altLabels"] if a not in group["altLabels"])
        group["institutionCoordinates"] = group["institutionCoordinates"] or value["institutionCoordinates"]
    mentions = list(groups.values())
    for concept in record["subjectConcepts"]:
        akey, by_kind, others = authority_key([*concept["authorities"], concept["entityId"]])
        if not by_kind["gnd"] and record["providerSlug"] not in SUBJECT_LABEL_PROVIDERS:
            continue
        predicate, rule = role_of("subject", record["providerSlug"])
        mentions.append(
            {
                "field": "subject",
                "verbatim": concept["label"],
                "cleaned": clean_label(concept["label"], "subject"),
                "predicate": predicate,
                "roleRule": rule,
                "authorityKey": f"gnd:{canonical_authority(by_kind['gnd'][0])[1]}" if by_kind["gnd"] else None,
                "authorities": by_kind,
                "institutionIds": others,
                "institutionCoordinates": None,
                "altLabels": [],
                "candidate": True,
            }
        )
    return mentions


def _english(label: str) -> bool:
    match = PREFIX.match(label)
    return bool(match) and match[1] in ENGLISH_PREFIXES


def _place_key(mention: dict) -> str | None:
    cleaned: Cleaned = mention["cleaned"]
    if cleaned.placeholder:
        return None
    return mention["authorityKey"] or label_key(cleaned.cleaned)


def run(sample: str) -> dict:
    """Write places and mentions of a sample and return the stage report."""
    out = sample_out(sample)
    places: dict[str, dict] = {}
    placeholders, flags, fields, shelfmarks = Counter(), Counter(), Counter(), Counter()
    placeholder_providers: dict[str, Counter] = {}
    records = 0

    def mention_rows():
        nonlocal records
        for record in read_jsonl(out / "records.jsonl"):
            records += 1
            rows = []
            for mention in _record_mentions(record):
                cleaned: Cleaned = mention["cleaned"]
                key = _place_key(mention)
                fields[mention["field"]] += 1
                if cleaned.placeholder:
                    label = "<shelfmark only>" if cleaned.placeholder == "shelfmark-only" else mention["verbatim"]
                    placeholders[label] += 1
                    placeholder_providers.setdefault(label, Counter())[record["provider"]] += 1
                if cleaned.shelfmark:
                    shelfmarks[record["provider"]] += 1
                for flag in ("bracketed", "uncertain", "sine_loco"):
                    if getattr(cleaned, flag):
                        flags[flag] += 1
                if key:
                    _add_place(places, key, mention, record)
                rows.append(
                    {
                        "field": mention["field"],
                        "verbatim": mention["verbatim"],
                        "placeKey": key,
                        "predicate": mention["predicate"],
                        "roleRule": mention["roleRule"],
                        "candidate": mention["candidate"],
                        "placeholder": cleaned.placeholder,
                    }
                )
            yield {"id": record["id"], "provider": record["provider"], "mentions": rows}

    write_jsonl(out / "mentions.jsonl", mention_rows())
    rows = [_finish(places[key]) for key in sorted(places)]
    write_jsonl(out / "places.jsonl", rows)
    report = {
        "sample": sample,
        "records": records,
        "mentionsByField": dict(fields.most_common()),
        "distinctPlaces": len(rows),
        "distinctByKind": dict(Counter(r["key"].split(":", 1)[0] for r in rows).most_common()),
        "subjectCandidates": sum(1 for r in rows if r["candidateOnly"]),
        "byGranularityGuess": dict(Counter(r["granularityGuess"] or "none" for r in rows).most_common()),
        "flags": dict(flags.most_common()),
        "placeholders": [
            {
                "label": label,
                "count": n,
                "providers": dict(placeholder_providers[label].most_common()),
            }
            for label, n in placeholders.most_common()
        ],
        "placeholderMentions": sum(placeholders.values()),
        "shelfmarksStrippedByProvider": dict(shelfmarks.most_common()),
        "authorityUrisDistinct": {
            kind: len({u for r in rows for u in r["authorities"][kind]}) for kind in AUTHORITY_ORDER
        },
        "authorityUriMentions": {
            kind: sum(r["mentions"] for r in rows if r["authorities"][kind]) for kind in AUTHORITY_ORDER
        },
        "granularityRules": GRANULARITY_RULES,
    }
    write_json(out / "places-report.json", report)
    return report


def _add_place(places: dict[str, dict], key: str, mention: dict, record: dict) -> None:
    cleaned: Cleaned = mention["cleaned"]
    place = places.get(key)
    if place is None:
        place = places[key] = {
            "key": key,
            "labels": Counter(),
            "cleaned": Counter(),
            "byField": Counter(),
            "byProvider": Counter(),
            "byPredicate": Counter(),
            "flags": Counter(),
            "authorities": {kind: [] for kind in AUTHORITY_ORDER},
            "institutionIds": [],
            "altLabels": [],
            "institutionCoordinates": None,
            "mentions": 0,
            "candidateOnly": True,
            "textStates": Counter(),
        }
    place["labels"][mention["verbatim"]] += 1
    place["cleaned"][cleaned.cleaned] += 1
    place["byField"][mention["field"]] += 1
    place["byProvider"][record["provider"]] += 1
    place["byPredicate"][mention["predicate"]] += 1
    for flag in ("bracketed", "uncertain", "sine_loco"):
        if getattr(cleaned, flag):
            place["flags"][flag] += 1
    for kind, uris in mention["authorities"].items():
        place["authorities"][kind].extend(u for u in uris if u not in place["authorities"][kind])
    place["institutionIds"].extend(u for u in mention["institutionIds"] if u not in place["institutionIds"])
    place["altLabels"].extend(a for a in mention["altLabels"] if a not in place["altLabels"])
    place["institutionCoordinates"] = place["institutionCoordinates"] or mention["institutionCoordinates"]
    place["mentions"] += 1
    place["candidateOnly"] = place["candidateOnly"] and mention["candidate"]
    place["textStates"].update(text_states(cleaned.cleaned, [*record["title"], *record["description"]]))


def text_states(label: str, texts: list[str]) -> set[str]:
    """Find federal states named after the label, as "<label>, <state>" or "<label> (<state>)".

    A state that shares its name with a city must appear in parentheses or with the word "Land".
    """
    if not label:
        return set()
    found = set()
    for text in texts:
        for hit in re.finditer(rf"(?<!\w){re.escape(label)}", text):
            match = LAND_AFTER.match(text, hit.end())
            if not match or match["state"] == label:
                continue
            bracketed = match.group(0).lstrip().startswith("(")
            if match["state"] not in CITY_STATES or bracketed or match["land"]:
                found.add(match["state"])
    return found


def _finish(place: dict) -> dict:
    """Serialisable row; the most frequent cleaned label names the place."""
    name = min(place["cleaned"].items(), key=lambda kv: (-kv[1], kv[0]))[0]
    return {
        "key": place["key"],
        "name": name,
        "reconcileLabel": reconcile_label(name),
        "slug": slugify(reconcile_label(name)),
        "granularityGuess": granularity_guess(name),
        "labels": dict(sorted(place["labels"].items(), key=lambda kv: (-kv[1], kv[0]))),
        "mentions": place["mentions"],
        "candidateOnly": place["candidateOnly"],
        "byField": dict(sorted(place["byField"].items())),
        "byPredicate": dict(sorted(place["byPredicate"].items())),
        "byProvider": dict(sorted(place["byProvider"].items())),
        "flags": dict(sorted(place["flags"].items())),
        "authorities": {kind: sorted(uris) for kind, uris in place["authorities"].items()},
        "institutionIds": sorted(place["institutionIds"]),
        "altLabels": sorted(place["altLabels"]),
        "textStates": dict(sorted(place["textStates"].items())),
        # Delivered by the institution (ARCHE, MAK); kept for comparison only,
        # never used as coordinates (coordinates come from an authority record).
        "institutionCoordinates": place["institutionCoordinates"],
    }
