# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Catalogue every date and place value of the export by pattern signature (BENCH-01 step 1).

Reads the export form (data/samples_all/S3, every record, through analysis/eda.py's reader and value access) and
writes data/analysis/case_catalogue_<name>.jsonl (one case group per line), case_catalogue_<name>.summary.json
and, with --csv, the figure-level table knowledge/figures/case-catalogue.csv. No API, no LLM, no network.
knowledge/case-catalogue.md describes method and results.

Values read:
- dates: the literal strings of created, date, issued, temporal and coverage, as pipeline/normalise.py reads them
  (entity values such as Freud's TimeSpans are counted and skipped). An empty literal is a placeholder, written
  as "" or as {"@value": ""}; eda.values_of drops the bare "", so it is counted here. A coverage literal is a
  date exactly when timespan.parse_value returns a span (inverted or late spans included), else a place, as
  pipeline/places.py decides;
- places: every value of spatial (the Akademie's English prefix duplicate dropped when the German one is there,
  as places.py does), currentLocation and place-like coverage, and the EDM subject concepts of the Graz Museum,
  the one provider knowledge/data.md names for places in subject. The GND-linked subject concepts of the other
  providers are counted only: stage 4 keeps one when GND types it as a place, so they are no LLM case.

A case group is signature x field x provider (slug of dataProvider), for places also x authority URI present x
label class, so that a place group is never mixed. The signature keeps digits as 9, Roman numerals as R, other
letter runs as A, every other character verbatim, the signal words of SIGNALS verbatim (as written, case
included; the eras of CASE_SIGNALS only in their case), and collapses whitespace; several plain words in a row
become "A+"; it is cut at SIGNATURE_MAX characters.

Classification, per value and deterministic (pipeline functions imported read-only, results cached):
- date: timespan.parse_value; a placeholder -> `placeholder`; a parsed span -> its form rule `rule:<id>`
  (an inverted span or one ending after the export year -> P5); unparsed with a digit -> P5 (complex date
  string, Roman numerals included); an adverb fragment of DATE_FRAGMENTS -> discard; other letters only -> P2 (time in text: period
  names, phrases); neither -> discard.
- place: places.clean_label, then "NULL" levels removed; placeholder -> `placeholder`; empty or a parsable date
  in spatial or currentLocation -> discard; a shelfmark or inventory number (is_identifier, or places.py's
  shelfmark-only) -> rule:identifier-not-place, reported as class `identifier` (kept as a source value, never
  reconciled); currentLocation -> rule:holding-institution (it names
  where the object is kept, never a placement); coverage of a provider in COVERAGE_NOT_PLACE -> discard; an
  authority URI of the institution -> `rule:institution-authority` (stage 4 adopts it with origin institution,
  it has no rule id of its own; a subject concept -> rule:kp-subject-place, kept when GND types it as a place);
  a role prefix places.py knows -> rule:label-prefix-role; a role prefix it has no role for ("Fundort:") -> P3;
  a Vienna district -> rule:vienna-district-gnd; a qualifier (QUALIFIER, LOCALITY: "bei", "near", "prope",
  distances, altitudes, compass points, habitat after ";") -> P1 (place in text); a hierarchy separator -> P4
  (the parents must choose among authority candidates), unless a level has more than PART_WORDS words -> P1;
  more than PHRASE_WORDS words -> P1; otherwise a plain label -> rule:gnd-exact-unique-label, whose lookup may
  still end in competing candidates (P4), which only stage 4 can tell.
- place role: pipeline.roles.role_of; a value whose role falls back to plain kp:place (ROLE_DEFAULT_RULES) is
  a P3 case. The role is a second dimension, reported apart, so a group has one label proposal and one role
  proposal.
A group's proposal: `placeholder` when every value is one; the rule when every other value is ruled (the most
frequent rule); `rule-partial` when some are; else the most frequent non-rule class. parsedShare is ruled
values over non-placeholder values. Classifying every value, not only the examples, is stricter than an
example test and costs one cached parse per distinct string.

Examples per group: the EXAMPLES distinct values with the smallest CRC32 (independent of file order), the
EXAMPLES most frequent values with their counts, and one value per class (smallest CRC32 within the class).

Single-file script regime, imports analysis/eda.py and pipeline/ (read-only). Relative paths resolve against the
repository root. Usage:
    python analysis/case_catalogue.py [--samples data/samples_all] [--stage S3] [--name A3] [--csv PATH]
"""

import argparse
import csv
import json
import math
import re
import sys
import time
import zlib
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT))

import eda  # noqa: E402

from pipeline import places, roles, timespan  # noqa: E402
from pipeline._common import slugify  # noqa: E402
from pipeline.values import as_list, provider_name  # noqa: E402

DATE_FIELDS = ("created", "date", "issued", "temporal", "coverage")
PLACE_FIELDS = ("spatial", "currentLocation", "coverage")
EXPORT_YEAR = 2026
EXAMPLES = 5
SIGNATURE_MAX = 60
PHRASE_WORDS = 5
PART_WORDS = 3
FIGURE_COVERAGE = 0.95
FIGURE_MIN_PER_CLASS = 3
FIGURE_MAX_PER_FIELD = 120

# Signal words kept verbatim in the signature. The task's base list (approximation, before/after, century,
# era, Akademie roles, placeholders) plus the words knowledge/data.md shows to change a span or a role:
# century parts (Time, Formats), the role terms of Akademie, Volkskundemuseum and Albertina (Time, Roles),
# the placeholders (Known artefacts), "zwischen"/"oder"/"und" ranges and the place qualifiers and role
# prefixes of Place, Cleaning and Place roles. Longest first, so "Jhd." wins over "Jh".
SIGNALS = (
    # time: approximation, open sides, ranges
    "um", "ca.", "ca", "circa", "nach", "vor", "bis", "ab", "seit", "zwischen", "und", "oder", "ff.", "vermutlich",
    # time: centuries, parts, era
    "Jh.", "Jh", "Jhd.", "Jhdt.", "Jahrhundert", "Jahrhunderts", "Jahre", "Hälfte", "Viertel", "Drittel",
    "Anfang", "Mitte", "Ende", "frühes", "spätes", "letztes", "v. Chr.", "n. Chr.", "v.Chr.", "n.Chr.", "v. Chr",
    # time: roles inside date strings
    "Entwurf", "Ausführung", "Vorlage", "Aufnahme", "Aufnahmedatum", "datiert", "Herstellungszeit",
    "Skizzenbuch", "Erstausgabe", "Drucklegung", "Druckplatte", "Original", "Kopie", "draft", "photograph",
    "printing", "copy",
    # placeholders
    "o. J.", "o.J.", "s.d.", "s.a.", "undatiert", "unbekannt", "ohne Jahresangabe", "ohne Datum", "o.O.", "o. O.",
    "S.l.", "s.l.", "u.a.",
    # place qualifiers and role prefixes
    "bei", "Umgebung", "Gemeinde", "Bezirk", "Dargestellter Ort", "Herstellungsort", "Fundort", "Entstehungsort",
    "Aufnahmeort", "Verlagsort", "Erscheinungsort", "depicted site", "place of manufacture", "place of creation",
)  # fmt: skip
# English eras, matched in their case only: "ad" is Latin "at" in the Naturhistorisches Museum's localities
CASE_SIGNALS = ("BCE", "BC", "AD")
# Adverbs the Nationalbibliothek writes as a value of their own beside a date ("anfangs" | "1763-1933"); they
# qualify the other value and carry no time.
DATE_FRAGMENTS = frozenset({"anfangs", "früher", "teils", "später", "zuletzt"})
# Provider slug -> why its non-date coverage values are no places.
COVERAGE_NOT_PLACE = {
    "stift-heiligenkreuz": "persons and organisations ('Frank Kirchbach', 'Axel Juncker (Verlag)')",
}
_LETTER = r"[^\W\d_]"
_SIGNAL = "|".join(re.escape(s) for s in sorted(set(SIGNALS), key=len, reverse=True))
_CASE_SIGNAL = "|".join(CASE_SIGNALS)
TOKEN = re.compile(
    rf"(?P<sig>(?<!{_LETTER})(?:{_SIGNAL}|(?-i:{_CASE_SIGNAL}))(?!{_LETTER})|(?<=\d)er(?!{_LETTER}))"
    rf"|(?P<r>(?<!{_LETTER})(?-i:[MDCLXVI]+)(?!{_LETTER}))|(?P<d>\d)|(?P<w>{_LETTER}+)|(?P<s>\s+)|(?P<o>.)",
    re.IGNORECASE | re.DOTALL,
)
HAS_LETTER = re.compile(_LETTER)
ROMAN_ONLY = re.compile(r"[MDCLXVI][MDCLXVI .]*")
WORD_RUN = re.compile(r"(?<![^\s(\[])A(?: A)+(?![^\s)\],;:.|/?])")
WORDS = re.compile(rf"{_LETTER}+")
QUALIFIER = re.compile(
    rf"(?<!{_LETTER})(bei|Umgebung|nahe|Gegend|Raum|oder|zwischen|vermutlich|u\.\s?a\.|near|env\.|prope)"
    rf"(?!{_LETTER})",
    re.I,
)
# locality descriptions of the natural history collections: distances, altitudes, compass points ("N of"),
# habitat text after a semicolon. A bare "of" is no qualifier: "Republic of Yemen".
LOCALITY = re.compile(
    r"\d\s*km\b|\d\s*m\b|;"
    r"|(?<![^\W\d_])(?:N|S|E|W|NE|NW|SE|SW|NNE|NNW|ENE|ESE|SSE|SSW|WNW|WSW)(?=\s*(?:of\b|von\b|\d))"
)
# " | " is not in the task's list; the Naturhistorisches Museum joins its levels with it.
HIERARCHY = re.compile(r"(,| - |/|>| \| )")
# role prefixes analysis/eda.py found that pipeline/places.py has no role for
UNKNOWN_PREFIX = re.compile(
    r"^(Fundort|Entstehungsort|Aufnahmeort|Verlagsort|Erscheinungsort|place of creation|find spot)\s*:"
)
ROLE_DEFAULT_RULES = frozenset(
    {
        "rule:kp-spatial-place",
        "rule:provider-spatial-unassigned",
        "rule:kp-coverage-place",
        "rule:kp-subject-place",
    }
)
PREFIX_SIGNATURE = re.compile(
    r"^(Dargestellter Ort|Herstellungsort|Fundort|Entstehungsort|Aufnahmeort|Verlagsort|Erscheinungsort"
    r"|depicted site|place of manufacture|place of creation):"
)
CLASSES = (
    "rule",
    "rule-partial",
    "identifier",
    "P1",
    "P2",
    "P3",
    "P4",
    "P5",
    "placeholder",
    "discard",
)
IDENTIFIER_RULE = "rule:identifier-not-place"
NOT_RULED = ("placeholder", "discard", IDENTIFIER_RULE)
# Identifier-like values in place fields: shelfmarks, inventory and archive numbers. A value with a digit is one
# when every letter run of three or more letters is an upper-case code of at most CODE_MAX letters ("ÖMV") or
# a short lower-case prefix directly before "/" or "-" and a digit ("neg/14823"); or when it opens with a code
# pair and ends in a number with slash ("B-VID Skio-Urania 405/35"). Place names with digits keep a mixed-case word of three or
# more letters ("2332 Hennersdorf", "Wien 1., Heldenplatz") and so fail the test.
_CODE_RUN = re.compile(r"[^\W\d_]{3,}")
_SHORT_PREFIX = re.compile(r"[^\W\d_]{3,4}(?=[/-]\d)")
_CODE_PAIR_SHELFMARK = re.compile(r"^[A-ZÄÖÜ]{1,4}-[A-ZÄÖÜ]{2,}\b.*\b\d+/\d+$")
# upper-case runs longer than this are words written in capitals ("BURGGASSE 34 / 1070 WIEN", esel.at)
CODE_MAX = 5
_COORDINATE = re.compile(r"\d+\.\d+\s*[NSEW]\b")


def signature(value: str) -> str:
    """Pattern signature: digits 9, Roman numerals R, letter runs A, signal words and other characters verbatim."""
    out = []
    for m in TOKEN.finditer(value):
        kind = m.lastgroup
        out.append({"d": "9", "w": "A", "r": "R", "s": " "}.get(kind, m.group(0)))
    # Several words in a row are one "A+": the number of words in a name or phrase changes no rule, and
    # keeping it would split the free-text localities (Naturhistorisches Museum) into tens of thousands
    # of one-value groups. Place groups are split by class besides, so the collapse hides no class.
    sig = WORD_RUN.sub("A+", "".join(out).strip())
    return sig if len(sig) <= SIGNATURE_MAX else sig[:SIGNATURE_MAX] + "…"


@lru_cache(maxsize=1 << 18)
def coverage_is_date(value: str) -> bool:
    """pipeline/places.py: a coverage value that parses as a date is time, not place."""
    return timespan.parse_value(value).parsed is not None


@lru_cache(maxsize=1 << 18)
def date_class(value: str) -> tuple[str, tuple[str, ...]]:
    """(class, qualifier rules) of a date value; qualifiers keep role prefixes and notes visible."""
    result = timespan.parse_value(value)
    if result.placeholder:
        return "placeholder", ()
    if result.parsed:
        p = result.parsed
        bad = p.begin > p.end or p.end > EXPORT_YEAR
        return ("P5" if bad else p.rule), result.qualifiers
    if any(c.isdigit() for c in value) or ROMAN_ONLY.fullmatch(value.strip()):
        return (
            "P5",
            (),
        )  # Roman numerals rule:date-roman does not read ("MDCCLXXXXIV") count as numbers
    if value.strip().lower() in DATE_FRAGMENTS:
        return "discard", ()
    return ("P2" if HAS_LETTER.search(value) else "discard"), ()


def drop_null(text: str) -> str:
    """Remove "NULL" levels of a hierarchy ("NULL | Lower Austria | AUSTRIA")."""
    pieces = HIERARCHY.split(text)
    kept: list[str] = []
    for i in range(0, len(pieces), 2):
        part = pieces[i].strip()
        if not part or part.upper() == "NULL":
            continue
        if kept:
            kept.append(pieces[i - 1])
        kept.append(part)
    return "".join(kept).strip()


@lru_cache(maxsize=1 << 18)
def place_class(value: str, field: str) -> tuple[str, str | None]:
    """(label class, prefix) of a place value, before authority, holding and provider overrides."""
    c = places.clean_label(value, field)
    if c.placeholder == "shelfmark-only":
        return IDENTIFIER_RULE, c.prefix
    if c.placeholder == "empty":
        return "discard", c.prefix
    if c.placeholder:
        return "placeholder", c.prefix
    text = drop_null(c.cleaned)
    if not text:
        return "placeholder", c.prefix
    if field != "coverage" and timespan.parse_value(text).parsed:
        return "discard", c.prefix  # a date in a place field
    if is_identifier(text.lstrip("; ")):
        return IDENTIFIER_RULE, c.prefix
    if c.prefix in roles.LABEL_PREFIX_ROLES:
        return "rule:label-prefix-role", c.prefix
    if UNKNOWN_PREFIX.match(text):
        return "P3", c.prefix
    if places.vienna_district(text):
        return "rule:vienna-district-gnd", c.prefix
    if QUALIFIER.search(text) or LOCALITY.search(text):
        return "P1", c.prefix
    parts = HIERARCHY.split(text)[0::2]
    if len(parts) > 1:
        # a level that is a phrase ("Cumbres Verdes. Subida al Trevenque", Naturhistorisches Museum) is a
        # locality description, not a name the parents can pick a candidate for
        if any(len(WORDS.findall(part)) > PART_WORDS for part in parts):
            return "P1", c.prefix
        return "P4", c.prefix
    if len(WORDS.findall(text)) > PHRASE_WORDS:
        return "P1", c.prefix
    return "rule:gnd-exact-unique-label", c.prefix


def has_authority(label: str, entity: dict | None) -> bool:
    uris = (
        list(eda.uris_in(entity))
        if entity is not None
        else [label]
        if label.startswith("http")
        else []
    )
    return bool(eda.vocabularies(uris) & set(eda.PLACE_AUTHORITIES))


def proposal(classes: Counter) -> tuple[str, float | None, str | None]:
    """(proposal, parsedShare, main rule) of a group from the classes of its values."""
    rest = sum(classes.values()) - classes["placeholder"]
    if rest == 0:
        return "placeholder", None, None
    ruled = sorted(((-n, c) for c, n in classes.items() if c.startswith("rule:")))
    share = sum(-n for n, _ in ruled) / rest
    main = ruled[0][1] if ruled else None
    if share == 1:
        return main, 1.0, main
    if share > 0:
        return "rule-partial", math.floor(share * 10000) / 10000, main
    other = sorted((-n, c) for c, n in classes.items() if c != "placeholder")
    return other[0][1], 0.0, None


def proposal_class(prop: str) -> str:
    if prop == IDENTIFIER_RULE:
        return "identifier"
    return "rule" if prop.startswith("rule:") else prop


def is_identifier(text: str) -> bool:
    """Shelfmark, inventory or archive number in a place field (see IDENTIFIER_RULE above)."""
    if not any(c.isdigit() for c in text):
        return False
    if _COORDINATE.search(text):
        return False  # "M21 @ 48.482500N 15.664722E" (esel.at) is a position
    if _CODE_PAIR_SHELFMARK.match(text):
        return True
    short = {m.start() for m in _SHORT_PREFIX.finditer(text)}
    for m in _CODE_RUN.finditer(text):
        run = m.group(0)
        code = run.isupper() and len(run) <= CODE_MAX
        if not (code or (m.start() in short and len(run) <= 4)):
            return False
    return True


def crc(value: str) -> tuple[int, str]:
    return zlib.crc32(value.encode("utf-8")), value


class Group:
    __slots__ = ("count", "records", "tags", "values")

    def __init__(self) -> None:
        self.count = 0
        self.records = 0
        self.tags: Counter = Counter()  # place roles or date qualifiers
        self.values: dict[str, list] = {}  # value -> [count, class]

    def add(self, value: str, cls: str, tags: Iterable[str]) -> None:
        self.count += 1
        self.tags.update(tags)
        if entry := self.values.get(value):
            entry[0] += 1
        else:
            self.values[value] = [1, cls]

    def classes(self) -> Counter:
        out: Counter = Counter()
        for n, cls in self.values.values():
            out[cls] += n
        return out

    def examples(self) -> dict:
        by_crc = sorted(crc(v) for v in self.values)
        frequent = sorted(self.values.items(), key=lambda kv: (-kv[1][0], kv[0]))
        per_class: dict[str, tuple[int, str]] = {}
        for v, (_, cls) in self.values.items():
            item = crc(v)
            if cls not in per_class or item < per_class[cls]:
                per_class[cls] = item
        return {
            "examples": [v for _, v in by_crc[:EXAMPLES]],
            "frequent": [[v, n] for v, (n, _) in frequent[:EXAMPLES]],
            "classExamples": {k: per_class[k][1] for k in sorted(per_class)},
        }


class Catalogue:
    def __init__(self) -> None:
        self.groups: dict[tuple, Group] = defaultdict(Group)
        self.records = 0
        self.providers: dict[str, str] = {}
        self.skipped: Counter = Counter()

    def _add(
        self, seen: set, key: tuple, value: str, cls: str, tags: Iterable[str] = ()
    ) -> None:
        group = self.groups[key]
        group.add(value, cls, tags)
        if key not in seen:
            seen.add(key)
            group.records += 1

    def add(self, line: dict) -> None:
        content = line["content"]
        cho = content.get("aggregatedCHO") or {}
        name = provider_name(content) or "unknown"
        slug = slugify(name)
        self.providers.setdefault(slug, name)
        self.records += 1
        seen: set = set()
        for field in DATE_FIELDS:
            values = [(lab, ent) for lab, ent in eda.values_of(cho.get(field) or [])]
            values += [("", None)] * sum(1 for i in as_list(cho.get(field)) if i == "")
            for label, entity in values:
                if entity is not None:
                    if field != "coverage":
                        self.skipped[f"{field}:entity"] += 1
                    continue
                if not label:
                    self.skipped[f"{field}:empty-literal-as-placeholder"] += 1
                if field == "coverage" and not coverage_is_date(label):
                    continue  # a place label, read below
                cls, quals = date_class(label)
                key = ("date", field, slug, signature(label), False, None)
                self._add(seen, key, label, cls, quals)
        spatial = [lab for lab, _ in eda.values_of(cho.get("spatial") or [])]
        german_prefix = any(
            (m := places.PREFIX.match(lab)) and m[1] not in roles.ENGLISH_PREFIXES
            for lab in spatial
        )
        for field in PLACE_FIELDS:
            for label, entity in eda.values_of(cho.get(field) or []):
                if entity is not None and entity.get("type") == "TimeSpan":
                    self.skipped[f"{field}:timespan"] += 1
                    continue
                if field == "coverage" and entity is None and coverage_is_date(label):
                    continue  # read as a date above
                if not label:
                    self.skipped[f"{field}:empty"] += 1
                    continue
                if field == "spatial" and german_prefix:
                    m = places.PREFIX.match(label)
                    if m and m[1] in roles.ENGLISH_PREFIXES:
                        self.skipped["spatial:english-prefix-duplicate"] += 1
                        continue
                self._place(seen, field, slug, label, has_authority(label, entity))
        for label, entity in eda.values_of(cho.get("subject") or []):
            if entity is None or not label:
                continue
            if slug in places.SUBJECT_LABEL_PROVIDERS:
                self._place(seen, "subject", slug, label, has_authority(label, entity))
            elif "GND" in eda.vocabularies(list(eda.uris_in(entity))):
                self.skipped["subject:gnd-linked-other-providers"] += 1

    def _place(
        self, seen: set, field: str, slug: str, label: str, authority: bool
    ) -> None:
        cls, prefix = place_class(label, field)
        if cls not in NOT_RULED:
            if field == "currentLocation":
                cls = "rule:holding-institution"
            elif field == "coverage" and slug in COVERAGE_NOT_PLACE and not authority:
                cls = "discard"
            elif authority:
                # a subject concept is a place only if its GND type says so (stage 4)
                cls = (
                    "rule:kp-subject-place"
                    if field == "subject"
                    else "rule:institution-authority"
                )
        role = ()
        if cls not in NOT_RULED:
            rule = roles.role_of(field, slug, prefix)[1]
            role = ("P3" if rule in ROLE_DEFAULT_RULES else rule,)
        key = ("place", field, slug, signature(label), authority, cls)
        self._add(seen, key, label, cls, role)

    def rows(self) -> list[dict]:
        rows = []
        for (kind, field, slug, sig, authority, _), g in self.groups.items():
            classes = g.classes()
            prop, share, main = proposal(classes)
            row = {
                "kind": kind,
                "field": field,
                "provider": slug,
                "providerName": self.providers.get(slug, slug),
                "signature": sig,
                "count": g.count,
                "records": g.records,
                **g.examples(),
                "proposal": prop,
                "proposalClass": proposal_class(prop),
                "mainRule": main,
                "parsedShare": share,
                "classes": dict(sorted(classes.items())),
            }
            if kind == "place":
                row["place"] = place_features(sig, authority)
                row["roles"] = dict(sorted(g.tags.items()))
                row["roleProposal"] = g.tags.most_common(1)[0][0] if g.tags else None
            else:
                row["qualifiers"] = dict(sorted(g.tags.items()))
            rows.append(row)
        rows.sort(
            key=lambda r: (
                r["kind"],
                r["field"],
                -r["count"],
                r["provider"],
                r["signature"],
                r.get("place", {}).get("authority", False),
                r["proposal"],
            )
        )
        return rows


def place_features(sig: str, authority: bool) -> dict:
    separators = [s for s in (",", " - ", "/", ">", " | ") if s in sig]
    qualifiers = []
    if "[" in sig or "]" in sig:
        qualifiers.append("brackets")
    if "(" in sig:
        qualifiers.append("parentheses")
    if "?" in sig:
        qualifiers.append("question mark")
    qualifiers += [
        w
        for w in ("bei", "Umgebung", "u.a.", "S.l.", "s.l.")
        if re.search(rf"(?<!{_LETTER}){re.escape(w)}(?!{_LETTER})", sig)
    ]
    if m := PREFIX_SIGNATURE.match(sig):
        qualifiers.append(f"role prefix {m.group(1)}")
    return {"authority": authority, "separators": separators, "qualifiers": qualifiers}


def summarise(rows: list[dict], catalogue: Catalogue) -> dict:
    fields: dict[str, dict] = {}
    for r in rows:
        key = f"{r['kind']}:{r['field']}"
        f = fields.setdefault(
            key,
            {
                "values": 0,
                "groups": 0,
                "byClass": {},
                "byProposal": Counter(),
                "valueClasses": Counter(),
                "roles": Counter(),
                "qualifiers": Counter(),
            },
        )
        f["values"] += r["count"]
        f["groups"] += 1
        c = f["byClass"].setdefault(
            r["proposalClass"], {"values": 0, "groups": 0, "records": 0}
        )
        c["values"] += r["count"]
        c["groups"] += 1
        c["records"] += r["records"]
        f["byProposal"][r["proposal"]] += r["count"]
        f["valueClasses"].update(r["classes"])
        f["roles"].update(r.get("roles", {}))
        f["qualifiers"].update(r.get("qualifiers", {}))
    overall: dict[str, dict] = {}
    for f in fields.values():
        for cls, c in f["byClass"].items():
            o = overall.setdefault(cls, {"values": 0, "groups": 0})
            o["values"] += c["values"]
            o["groups"] += c["groups"]
        f["byClass"] = {
            k: {**v, "share": round(v["values"] / f["values"], 6)}
            for k, v in sorted(
                f["byClass"].items(), key=lambda kv: CLASSES.index(kv[0])
            )
        }
        for k in ("byProposal", "valueClasses", "roles", "qualifiers"):
            f[k] = dict(f[k].most_common())
    return {
        "records": catalogue.records,
        "groups": len(rows),
        "values": sum(r["count"] for r in rows),
        "overall": dict(sorted(overall.items(), key=lambda kv: CLASSES.index(kv[0]))),
        "fields": dict(sorted(fields.items())),
        "skipped": dict(catalogue.skipped),
        "providers": catalogue.providers,
        "signals": sorted(set(SIGNALS)),
    }


def figure_rows(rows: list[dict]) -> list[dict]:
    """Per field the largest groups up to FIGURE_COVERAGE of its values (at most FIGURE_MAX_PER_FIELD), the
    top groups of every class, and one remainder row per field and class for the long tail.

    The remainder rows exist because the free-text localities of the Naturhistorisches Museum spread
    over tens of thousands of small spatial groups; listing them would not make a figure table.
    """
    by_field: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_field[f"{r['kind']}:{r['field']}"].append(r)
    keep = []
    for group in by_field.values():
        total = sum(r["count"] for r in group)
        covered, per_class, chosen = 0, Counter(), []
        rest: dict[str, list[dict]] = defaultdict(list)
        for r in group:  # rows are sorted by count within a field
            wanted = (
                covered < FIGURE_COVERAGE * total and len(chosen) < FIGURE_MAX_PER_FIELD
            )
            if wanted or per_class[r["proposalClass"]] < FIGURE_MIN_PER_CLASS:
                chosen.append(r)
                covered += r["count"]
                per_class[r["proposalClass"]] += 1
            else:
                rest[r["proposalClass"]].append(r)
        for cls, tail in sorted(rest.items()):
            providers = Counter()
            for r in tail:
                providers[r["provider"]] += r["count"]
            chosen.append(
                {
                    **{k: tail[0][k] for k in ("kind", "field")},
                    "provider": providers.most_common(1)[0][0],
                    "signature": f"(remainder: {len(tail)} groups, {len(providers)} providers)",
                    "count": sum(r["count"] for r in tail),
                    "records": sum(r["records"] for r in tail),
                    "proposal": cls,
                    "parsedShare": None,
                    "examples": [r["examples"][0] for r in tail[:3]],
                }
            )
        keep += chosen
    return keep


def write_csv(path: Path, rows: Iterable[dict]) -> None:
    cols = (
        "kind",
        "field",
        "provider",
        "signature",
        "authority",
        "count",
        "records",
        "proposal",
        "parsedShare",
        "roleProposal",
        "examples",
    )
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow([
                r["kind"], r["field"], r["provider"], r["signature"], r.get("place", {}).get("authority", ""),
                r["count"], r["records"], r["proposal"], "" if r["parsedShare"] is None else r["parsedShare"],
                r.get("roleProposal") or "", " | ".join(f"{v} ({n})" for v, n in r.get("frequent", [])[:3]) or " | ".join(r["examples"][:3]),
            ])  # fmt: skip


def peak_memory_mb() -> float | None:
    """Peak working set of this process; tracemalloc would slow the pass several times."""
    try:
        import resource

        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    except ImportError:
        pass
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t)
            for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                      "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")
        ]  # fmt: skip

    counters = Counters(cb=ctypes.sizeof(Counters))
    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.K32GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(Counters),
        wintypes.DWORD,
    ]
    if not kernel32.K32GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    ):
        return None
    return round(counters.PeakWorkingSetSize / 2**20, 1)


def build(lines: Iterable[dict], errors: list[dict]) -> Catalogue:
    catalogue = Catalogue()
    for line in lines:
        try:
            catalogue.add(line)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            errors.append({"kp_id": line.get("kp_id"), "error": repr(exc)})
    return catalogue


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--samples", type=Path, default=Path("data/samples_all"))
    parser.add_argument("--stage", default="S3")
    parser.add_argument("--name", default="A3")
    parser.add_argument("--out-dir", type=Path, default=Path("data/analysis"))
    parser.add_argument(
        "--csv",
        type=Path,
        help="figure-level table, e.g. knowledge/figures/case-catalogue.csv",
    )
    args = parser.parse_args(argv)
    for name in ("samples", "out_dir", "csv"):
        if (path := getattr(args, name)) is not None and not path.is_absolute():
            setattr(args, name, ROOT / path)
    started = time.perf_counter()
    errors: list[dict] = []
    catalogue = build(eda._iter_stage(args.samples, args.stage, errors), errors)
    rows = catalogue.rows()
    summary = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": f"{args.samples.as_posix().removeprefix(ROOT.as_posix() + '/')}/{args.stage}",
        **summarise(rows, catalogue),
        "errors": errors[:200],
        "error_count": len(errors),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with (args.out_dir / f"case_catalogue_{args.name}.jsonl").open(
        "w", encoding="utf-8"
    ) as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    if args.csv:
        write_csv(args.csv, figure_rows(rows))
    summary["wallSeconds"] = round(time.perf_counter() - started, 1)
    summary["peakMemoryMB"] = peak_memory_mb()
    (args.out_dir / f"case_catalogue_{args.name}.summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(
        f"{catalogue.records} records, {len(rows)} groups, {summary['wallSeconds']} s, {summary['peakMemoryMB']} MB peak, {len(errors)} errors"
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
