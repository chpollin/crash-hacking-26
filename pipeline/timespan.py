"""Stage 3: time spans from the institution's own date strings, with EDTF form and rule id.

Input: `data/spacetime/<sample>/records.jsonl` (stage 1). Output:
`data/spacetime/<sample>/timespans.jsonl`, one line per record with the
primary span, every span with its role, and the reasons when a field gave none.

Semantics (decided by the coordinator from DATA-01, knowledge/data.md, and the
contract's time roles):
- Every date field gives its own span: `created`, `date` and `coverage` the
  creation time, `issued` the publication time, `temporal` the depicted time
  (the time an object is about, "Geschichte 1848", "Hallstattzeit"). The
  primary span (kp:timeSpan) is chosen by role, creation > publication >
  collecting, within a role in the field order `created` -> `date` ->
  `coverage`, and is never the depicted span. `coverage` comes last because
  MAK states its period only there ("1701-1800" in 99.6 % of its records,
  which Kulturpool does not derive). Coverage values that do not parse are
  place labels or Freud entities and are skipped without counting as unknown.
- Title and description are never read: OÖ Landes-Kultur titles carry taxon
  author years ("Linnaeus, 1758").

Within one field every non-placeholder value must parse, else the field is
`unknown-format` and the next field is tried; the parsed values' union is the
span (Akademie states each date in German and English; Mahler lists dates).

Each value is parsed by the rules below, one per date string class of
knowledge/data.md (Time, "Formats of the date strings"); every rule id is
registered in `schema/producers.py`. The most interpretive form rule of a span
is its `kp:producer` (RULE_RANK); qualifier classes that change no year are
listed in `kp:qualifiers`; `kp:timeRole` takes the contract's roles: creation,
publication (a span from `issued`), collecting (OÖ Landes-Kultur specimens,
pipeline/roles.py DATE_SEMANTICS) or depicted (`temporal`, the time an object
is about). Years are astronomical (1 BCE = 0), so "100 v. Chr." gives -99.
A bare negative year counts historically like "v. Chr.": "-100" is 100 BCE and
gives -99 too, because WIFAR states "-100/200" beside "100 v. Chr. - 200 n.
Chr."; an era after the second year of a range covers both ("2300-800 v.
Chr."). A value wholly in parentheses, "(1915)" (Albertina), is a date with
rule:date-bracketed, not a note.

| Rule | Class, example | Span |
|---|---|---|
| rule:date-year | year "1898" | that year |
| rule:date-range | year range "1883 - 1930", "1797-01-31/1828-11-09", "1100/" (open end) | first to last year |
| rule:date-range-abbreviated | "1858-63", "1875/76" | 1858-1863 |
| rule:date-iso-day / rule:date-iso-month | "1989-04-16", "1926-04" | its year |
| rule:date-german-day / rule:date-german-month | "26.06.1956", "04.1937" | its year |
| rule:date-month-name | "26. Juni 1898", "März 1955" | its year |
| rule:date-day-range | "16.-27.1.1928", "27.04.-10.05.1869" | its year |
| rule:date-list | "1575-1595; 1584", "1902, 1905" | union of the parts |
| rule:date-decade | "1790er Jahre" | 1790-1799 |
| rule:date-century | "19. Jh." | 1801-1900 (strict count, as MAK's coverage) |
| rule:date-century-range | "16. - 17. Jahrhundert" | 1501-1700 |
| rule:date-century-part | "2. Hälfte 18. Jahrhundert", "letztes Drittel des 15. Jahrhunderts", "Anfang/Mitte/Ende 18. Jh." | half, quarter, third; Anfang 1701-1730, Mitte 1735-1765, Ende 1771-1800 |
| rule:date-bce | "ca 800 v. Chr.", "100 v. Chr. - 200 n. Chr." | astronomical years |
| rule:date-approximate | "um 1900", "um 1860-1870" | as the bare form, EDTF `~` |
| rule:date-before / rule:date-after | "vor 1883", "nach 1904", "1745ff." | that year only (shortcut: the cube needs a point; EDTF `../1883` keeps the open side, and the rule is always in kp:qualifiers so a reader sees the open side whichever rule names the span) |
| rule:date-copy-end | a span wider than 150 years on a copy ("Kopie", "Fotografie", "Reproduktion" ... in the title; MAK "1590-1867") | the end year, the copy's own date |
| rule:date-wide-range (qualifier) | any other span wider than 150 years ("1701-1900") | kept, flagged |
| rule:date-created-equals-temporal (qualifier on the subject span) | a creation field that repeats `temporal` exactly (WIFAR) | no creation span from that field |
| rule:date-coverage-period | any form in `coverage` (MAK "1701-1800") | the form's span; the form rule goes to kp:qualifiers |
| rule:date-bracketed (qualifier) | "[1786]", "[1770-1801]", "[s.a. ca. 1848]" | cataloguer-supplied |
| rule:date-uncertain (qualifier) | "1553?", "1887 (?)", "vermutlich 1889" | EDTF `?` |
| rule:date-with-note (qualifier) | "1796 (Erstausgabe 1526)", "vor 1940 (Aufnahmedatum)" | note kept in kp:original |
| rule:date-role-prefix (qualifier) | "Entwurf: 1817 - 1818", "Skizzenbuch: 14.3.1877 - 14.7.1877" | prefix kept in kp:original |
| rule:date-phrase (qualifier) | "zwischen 1650 und 1664", "Aufnahme 1890", "Geschichte 1848" | free text with year |

Period names ("Hallstattzeit") are counted, not resolved: a period gazetteer
is not approved. Placeholders (PLACEHOLDER) state that no date exists and give
no span. A span whose begin lies after its end, or whose end lies after the
export year, is rejected with a named reason.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from pipeline._common import read_jsonl, sample_out, write_json, write_jsonl
from pipeline.roles import DATE_SEMANTICS, TEMPORAL_DUPLICATE_DEPICTED

CREATION_FIELDS = ("created", "issued", "date", "coverage")
# The primary span's role in order of preference (knowledge/data-model.md, Record); depicted never is.
PRIMARY_ROLES = ("creation", "publication", "collecting")
SUBJECT_FIELD = "temporal"
# Fields whose unparsed values are not counted as unknown date formats.
LENIENT_FIELDS = frozenset({"coverage"})

# Explicit statements that no date exists, derived from S1, S2 and the S3
# profile; matched after brackets, a role prefix and trailing notes are removed.
PLACEHOLDER = re.compile(
    r"^(?:o\.\s?j\.?|s\.\s?a\.?|s\.\s?d\.?|n\.\s?d\.?|ohne\s+jahr(?:esangabe)?|ohne\s+datum|undatiert|"
    r"nicht\s+datiert|unbekannt|unknown|unbestimmt|k\.\s?a\.?|keine\s+angabe|\?+|-+|x+|o\.\s?d\.?)$",
    re.IGNORECASE,
)
MONTHS = {
    "jänner": 1,
    "januar": 1,
    "februar": 2,
    "feber": 2,
    "märz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}
MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
ERA = r"(?:\s*(v\.\s?Chr\.?|n\.\s?Chr\.?|vor\s+Christus|BC|AD))?"

YEAR = re.compile(rf"^(-?\d{{1,4}}){ERA}$", re.IGNORECASE)
ISO_DAY = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
ISO_MONTH = re.compile(r"^(\d{4})-(\d{2})$")
DE_DAY = re.compile(r"^(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})$")
DE_MONTH = re.compile(r"^(\d{1,2})\.(\d{4})$")
DE_DAY_NAMED = re.compile(rf"^(?:(\d{{1,2}})\.\s*)?({MONTH})\s+(\d{{4}})$", re.IGNORECASE)
DECADE = re.compile(r"^(\d{3})0(?:er|iger)(?:[\s-]*Jahre)?$", re.IGNORECASE)
# Misspelled forms count too ("16. Jahrundert", "20. Jahrhundet", "16. Jahrhundter"; DATA-04).
CENTURY_WORD = r"(?:Jahr?h?und\w*\.?|Jhdts?\.?|Jhd\.?|Jh\.?)"
CENTURY = re.compile(rf"^(?:(?P<part>.+?)\s+)?(?P<c>\d{{1,2}})\.?\s*{CENTURY_WORD}{ERA}$", re.IGNORECASE)
ORDINALS = {
    "erste": 1,
    "ersten": 1,
    "erstes": 1,
    "zweite": 2,
    "zweiten": 2,
    "zweites": 2,
    "dritte": 3,
    "dritten": 3,
    "drittes": 3,
    "vierte": 4,
    "viertes": 4,
}
# "letzte/letztes" names the last part, whose number depends on the part size.
LAST_WORDS = frozenset({"letzte", "letztes", "letzten"})
APPROX = re.compile(r"^(?:um|ca\.?|circa|gegen|etwa|~)\s*(?=\S)", re.IGNORECASE)
BETWEEN = re.compile(r"^zwischen\s+(.+?)\s+(?:und|-|\u2013)\s+(.+)$|^zwischen\s+(.+)$", re.IGNORECASE)
BEFORE = re.compile(r"^(?:vor|bis)\s+", re.IGNORECASE)
AFTER = re.compile(r"^(?:nach|ab|seit)\s+", re.IGNORECASE)
ROLE_PREFIX = re.compile(r"^([A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß \-]{1,40}):\s+")
TRAILING_NOTE = re.compile(r"\s*\(([^()]*)\)\s*$")
UNCERTAIN_WORD = re.compile(r"\s*(?:\?|fraglich|vermutlich)\s*$", re.IGNORECASE)
# Hyphen, en dash (\u2013) and em dash (\u2014), spaced before unspaced, then "bis", "und", "/".
# " oder " joins two alternatives ("10. oder 11. Jahrhundert"); their union is the span.
RANGE_SEPARATORS = (" - ", " \u2013 ", " \u2014 ", " bis ", " und ", " oder ", "\u2013", "\u2014", "/", "-")

# Rule precedence for a span made of several forms: the most interpretive
# form names the span (its kp:producer), so a century range is a century rule.
RULE_RANK = (
    "rule:date-coverage-period",
    "rule:date-century-part",
    "rule:date-century-range",
    "rule:date-century",
    "rule:date-decade",
    "rule:date-bce",
    "rule:date-before",
    "rule:date-after",
    "rule:date-approximate",
    "rule:date-list",
    "rule:date-day-range",
    "rule:date-range-abbreviated",
    "rule:date-range",
    "rule:date-german-day",
    "rule:date-german-month",
    "rule:date-month-name",
    "rule:date-iso-day",
    "rule:date-iso-month",
    "rule:date-serial-day",
    "rule:date-roman",
    "rule:date-year",
)
# Classes that change no year but say how the string was written; they are
# listed in the span's kp:qualifiers and counted per rule.
QUALIFIER_RULES = (
    "rule:date-bracketed",
    "rule:date-uncertain",
    "rule:date-with-note",
    "rule:date-role-prefix",
    "rule:date-phrase",
)
# A creation span wider than this is a copy's range or a catalogue period (MAK coverage).
WIDE_RANGE_YEARS = 150
COPY_TITLE = re.compile(r"^(?:Kopie|Fotografie|Photographie|Reproduktion|Kupferstich|Abguss|Nachbildung|Lichtdruck)\b")
# Report keys for the span classes the S2 agentic review asked to count, per provider.
TIME_FIX_COUNTS = {
    "openEndedBefore": "rule:date-before",
    "openEndedAfter": "rule:date-after",
    "copyEnd": "rule:date-copy-end",
    "wideRange": "rule:date-wide-range",
    "bracketed": "rule:date-bracketed",
    "bce": "rule:date-bce",
}
# Spreadsheet serial day numbers (1900 date system, day 0 = 1899-12-30): Künstlerhaus-Archiv
# writes "22003" for 28 March 1960 (knowledge/data.md, Records without a date). Five digits
# read as a serial day give 1927 to 2173; the export-year check rejects a future one. Only
# Künstlerhaus-Archiv writes serial days: elsewhere five digits are no date (Wienbibliothek
# "19053" would read as 1952-02-29), so the rule applies to SERIAL_DAY_PROVIDERS only.
SERIAL_DAY = re.compile(r"^\d{5}$")
SERIAL_DAY_PROVIDERS = frozenset({"kuenstlerhaus-archiv-wien"})
SERIAL_EPOCH = date(1899, 12, 30)
ROMAN = re.compile(r"^M{1,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")
ROMAN_VALUES = {"M": 1000, "D": 500, "C": 100, "L": 50, "X": 10, "V": 5, "I": 1}
# A "(Vorlage)" note dates the original a reproduction copies (Volkskundemuseum "um 1800
# (Vorlage)" on a photograph of a devotional picture): the depicted time, not the creation.
ORIGINAL_NOTE = re.compile(r"\(\s*Vorlage\s*\)", re.IGNORECASE)
# Why a record has no primary span (kp:dateGap, a proposed contract field): every creation
# date value a placeholder ("undatiert"), a value no rule reads, only a depicted span, or no
# creation date field at all. Inventory numbers are never read, so their years never date.
DATE_GAPS = ("undated-by-institution", "unreadable", "depicted-only", "no-date-given")
LIFESPAN_RULE = "rule:creator-lifespan"
# kp:concerns of a span (knowledge/data-model.md, Statement): a value from an institution field
# concerns the object, a depicted time the depicted object, a creator's life span the person.
CONCERNS_BY_ROLE = {"depicted": "depicted_object", "lifetime": "person"}
DAY_RANGE = re.compile(r"^(\d{1,2})\.(?:(\d{1,2})\.)?\s*[-\u2013]\s*(\d{1,2})\.(\d{1,2})\.\s?(\d{4})$")
PERIOD_NAME = re.compile(r"^[A-ZÄÖÜ][^\d]{2,60}$")


@dataclass(frozen=True)
class Parsed:
    begin: int
    end: int
    edtf: str
    rule: str
    bce: bool = False


def _y(year: int) -> str:
    return f"-{abs(year):04d}" if year < 0 else f"{year:04d}"


def _is_bce(era: str) -> bool:
    return era.lower().replace(" ", "").startswith(("v.", "vor", "bc"))


def _era_year(number: str, era: str | None) -> int:
    year = int(number)
    if era and _is_bce(era):
        return 1 - year  # astronomical: 1 BCE is year 0
    return year


def _century_span(century: int, part: str | None, bce: bool) -> tuple[int, int, str] | None:
    """(begin, end, rule) of a century, optionally narrowed by a part phrase."""
    # Astronomical years: the 3rd century BCE is -299 to -200, so its parts count forward from
    # -299 like those of a CE century ("1. Hälfte 3. Jh. v. Chr." is -299 to -250).
    first, last = (1 - century * 100, -(century - 1) * 100) if bce else ((century - 1) * 100 + 1, century * 100)
    if part is None:
        return first, last, "rule:date-century"
    text = re.sub(r"\s+des$", "", part.strip().lower())
    match = re.match(r"^(\d)\.\s*(hälfte|h\.|viertel|drittel)$", text) or re.match(
        r"^(\w+)\s+(hälfte|viertel|drittel)$", text
    )
    if match and (match[1].isdigit() or match[1] in ORDINALS or match[1] in LAST_WORDS):
        size = {"hälfte": 50, "h.": 50, "viertel": 25, "drittel": 33}[match[2]]
        last_part = {50: 2, 25: 4, 33: 3}[size]
        n = int(match[1]) if match[1].isdigit() else ORDINALS.get(match[1]) or last_part
        if n * size > 100:
            return None
        end = last if n * size >= 99 else first - 1 + n * size
        return first + (n - 1) * size, end, "rule:date-century-part"
    fixed = {
        "anfang": (first, first + 29),
        "frühes": (first, first + 29),
        "beginn": (first, first + 29),
        "mitte": (first + 34, first + 64),
        "ende": (last - 29, last),
        "ende des": (last - 29, last),
        "anfang des": (first, first + 29),
        "mitte des": (first + 34, first + 64),
        "spätes": (last - 29, last),
    }
    if text in fixed:
        return *fixed[text], "rule:date-century-part"
    return None


def _single(core: str) -> Parsed | None:
    """One date expression without range, list or qualifier."""
    if match := ISO_DAY.match(core):
        if 1 <= int(match[2]) <= 12 and 1 <= int(match[3]) <= 31:
            return Parsed(int(match[1]), int(match[1]), core, "rule:date-iso-day")
        return None
    if match := ISO_MONTH.match(core):
        if 1 <= int(match[2]) <= 12:
            return Parsed(int(match[1]), int(match[1]), core, "rule:date-iso-month")
        return None
    if match := DE_DAY.match(core):
        day, month, year = int(match[1]), int(match[2]), int(match[3])
        if 1 <= month <= 12 and 1 <= day <= 31:
            return Parsed(year, year, f"{year:04d}-{month:02d}-{day:02d}", "rule:date-german-day")
        return None
    if match := DE_MONTH.match(core):
        month, year = int(match[1]), int(match[2])
        if 1 <= month <= 12:
            return Parsed(year, year, f"{year:04d}-{month:02d}", "rule:date-german-month")
        return None
    if match := DE_DAY_NAMED.match(core):
        year, month = int(match[3]), MONTHS[match[2].lower()]
        edtf = f"{year:04d}-{month:02d}" + (f"-{int(match[1]):02d}" if match[1] else "")
        return Parsed(year, year, edtf, "rule:date-month-name")
    if SERIAL_DAY.match(core):
        day = SERIAL_EPOCH + timedelta(days=int(core))
        return Parsed(day.year, day.year, day.isoformat(), "rule:date-serial-day")
    if ROMAN.match(core):
        values = [ROMAN_VALUES[c] for c in core]
        year = sum(-v if i + 1 < len(values) and v < values[i + 1] else v for i, v in enumerate(values))
        return Parsed(year, year, _y(year), "rule:date-roman")
    if match := YEAR.match(core):
        year = _era_year(match[1], match[2])
        if match[1].startswith("-") and not match[2]:
            # A bare negative year counts historically like "v. Chr." (WIFAR states
            # "-100/200" beside "100 v. Chr. - 200 n. Chr."): -100 is 100 BCE, year -99.
            year += 1
        bce = year < 1 or bool(match[2] and _is_bce(match[2]))
        return Parsed(year, year, _y(year), "rule:date-bce" if bce else "rule:date-year", bce)
    if match := DECADE.match(core):
        start = int(match[1]) * 10
        return Parsed(start, start + 9, f"{match[1]}X", "rule:date-decade")
    if match := CENTURY.match(core):
        era = match.group(match.re.groups)  # ERA's group is the last one
        bce = bool(era) and _is_bce(era)
        span = _century_span(int(match["c"]), match["part"], bce)
        if span and 1 <= int(match["c"]) <= 21:
            return Parsed(span[0], span[1], f"{_y(span[0])}/{_y(span[1])}", "rule:date-bce" if bce else span[2], bce)
    return None


def _best_rule(*rules: str) -> str:
    return min(rules, key=RULE_RANK.index)


def _range(core: str) -> Parsed | None:
    """Two expressions joined by a range separator, tried at every split point."""
    if match := DAY_RANGE.match(core):  # "16.-27.1.1928", "27.04.-10.05.1869"
        year = int(match[5])
        return Parsed(year, year, f"{year:04d}-{int(match[2] or match[4]):02d}-{int(match[1]):02d}/"
                      f"{year:04d}-{int(match[4]):02d}-{int(match[3]):02d}", "rule:date-day-range")  # fmt: skip
    for sep in RANGE_SEPARATORS:
        start = 1  # never split at a leading minus sign
        while (at := core.find(sep, start)) > 0:
            left, right = core[:at].strip(), core[at + len(sep) :].strip()
            start = at + 1
            if not left:
                continue
            if not right:
                lp = _single(left)
                if lp and sep == "/":  # "1100/": open end
                    return Parsed(lp.begin, lp.begin, f"{lp.edtf}/..", "rule:date-after")
                continue
            if re.search(r"\d{1,2}\.$", left) and (
                century := CENTURY.match(right)
            ):  # "15.-16. Jh.", "Mitte 18.-19. Jh."
                left = left + " " + right[century.end("c") :].lstrip(". ")
            lp = _single(left)
            range_rule = "rule:date-range"
            if lp and re.fullmatch(r"\d{2}", right) and lp.rule == "rule:date-year" and lp.begin >= 100:
                right = str(lp.begin // 100 * 100 + int(right))  # "1875/76", "1858-63"
                range_rule = "rule:date-range-abbreviated"
            rp = _single(right)
            if lp and rp and rp.bce and lp.rule == "rule:date-year" and re.fullmatch(r"\d{1,4}", left):
                lp = _single(f"{left} v. Chr.")  # "2300-800 v. Chr.": the era covers both ends
            if lp and rp:
                left_edtf = lp.edtf.split("/")[0]
                right_edtf = rp.edtf.split("/")[-1]
                if lp.rule == rp.rule == "rule:date-century":
                    range_rule = "rule:date-century-range"
                rule = _best_rule(lp.rule, rp.rule, range_rule)
                # No min/max: an inverted range ("1930 - 1883") must stay inverted to be rejected.
                return Parsed(lp.begin, rp.end, f"{left_edtf}/{right_edtf}", rule)
    return None


def _expression(core: str) -> Parsed | None:
    """A single expression or a range, with an approximate/before/after prefix."""
    core = core.strip().strip(",;").strip()
    if not core:
        return None
    if match := BETWEEN.match(core):  # "zwischen 1650 und 1664": a plain range
        return _range(f"{match[1]} - {match[2]}") if match[1] else _expression(match[3])
    if core.endswith(("ff.", "ff")):  # "1745ff.": that year and after
        inner = _expression(core.rstrip(".").removesuffix("ff").strip())
        if inner is None:
            return None
        return Parsed(
            inner.begin,
            inner.begin,
            f"{inner.edtf.split('/')[0]}/..",
            "rule:date-after",
        )
    if re.fullmatch(r"/\d{3,4}", core):  # "/1791": open start
        inner = _single(core[1:])
        return Parsed(inner.end, inner.end, f"../{inner.edtf}", "rule:date-before") if inner else None
    if core.endswith("-") and not core.endswith(" -"):  # "1899-": open end
        inner = _single(core[:-1])
        return Parsed(inner.begin, inner.begin, f"{inner.edtf}/..", "rule:date-after") if inner else None
    for pattern, rule, wrap in (
        (APPROX, "rule:date-approximate", "~"),
        (BEFORE, "rule:date-before", "../"),
        (AFTER, "rule:date-after", "/.."),
    ):
        if pattern.match(core):
            inner = _expression(pattern.sub("", core, count=1))
            if inner is None:
                return None
            if wrap == "~":
                edtf = "/".join(p if p == ".." else p + "~" for p in inner.edtf.split("/"))
                return Parsed(inner.begin, inner.end, edtf, _best_rule(inner.rule, rule))
            if wrap == "../":
                return Parsed(inner.end, inner.end, f"../{inner.edtf.split('/')[-1]}", rule)
            return Parsed(inner.begin, inner.begin, f"{inner.edtf.split('/')[0]}/..", rule)
    return _single(core) or _range(core)


@dataclass(frozen=True)
class ValueResult:
    parsed: Parsed | None
    placeholder: bool
    qualifiers: tuple[str, ...] = ()
    period_name: bool = False


def parse_value(value: str) -> ValueResult:
    """Parse one date string; placeholders and unknown forms give no span.

    Qualifier classes that change no year (role prefix, phrase, note,
    uncertainty, brackets) are returned with the result, so that each class
    has its rule id and its count in the report.
    """
    text = " ".join(value.split())
    text = re.sub(r"(\d\.\s?H\.)(?=\d)", r"\1 ", text)  # "2.H.20.Jhd." -> "2.H. 20.Jhd."
    uncertain, quals = False, set()
    if match := ROLE_PREFIX.match(text):
        text = text[match.end() :]
        quals.add("rule:date-role-prefix")
    # Role words without colon ("Aufnahme 1890") and the hedge "vermutlich 1881" (uncertain).
    if match := re.match(r"^(?:Aufnahme|Ausgabe|Datierung|Geschichte)\s+(?=\S)", text):
        text = text[match.end() :]
        quals.add("rule:date-phrase")
    if match := re.match(r"^vermutlich\s+", text, re.IGNORECASE):
        uncertain, text = True, text[match.end() :]
        quals.add("rule:date-phrase")
    if (match := re.fullmatch(r"\((?P<inner>[^()]+)\)", text)) and re.search(r"\d", match["inner"]):
        # "(1915)", "(1. Hälfte 16. Jahrhundert)" (Albertina): a date in brackets, not a note.
        text = match["inner"].strip()
        quals.add("rule:date-bracketed")
    while match := TRAILING_NOTE.search(text):
        note = match[1].strip().lower()
        if "?" in note or "fraglich" in note:
            uncertain = True
        else:
            quals.add("rule:date-with-note")
        if PLACEHOLDER.match(note.split(",")[-1].strip()) and not text[: match.start()].strip():
            return ValueResult(None, True)
        text = text[: match.start()].strip()
    if "[" in text or "]" in text:
        quals.add("rule:date-bracketed")  # cataloguer-supplied
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1].strip()
    text = text.replace("[", "").replace("]", "")
    if match := UNCERTAIN_WORD.search(text):
        uncertain = True
        text = text[: match.start()].strip()
    if re.match(r"^s\.\s?a\.\s+(?=\S)", text, flags=re.IGNORECASE):  # "[s.a. 1848]": inferred year
        text = re.sub(r"^s\.\s?a\.\s+", "", text, flags=re.IGNORECASE)
        quals.add("rule:date-bracketed")
    if BETWEEN.match(text):
        quals.add("rule:date-phrase")
    text = re.sub(r"^ca(?=\d)", "ca ", text, flags=re.IGNORECASE)
    if not text or PLACEHOLDER.match(text):
        return ValueResult(None, True)
    parsed = _expression(text)
    if parsed is None:
        # A short catalogue suffix after a year can be a part number or month.
        # Treating it as a second year would fabricate an interval (e.g. 2–1912).
        if re.search(r"(?<!\d)\d{4},\s*\d{1,2}\s*(?:$|[;,])", text):
            return ValueResult(None, False)
        parts = [p for p in re.split(r"\s*;\s*|,\s+", text) if p.strip()]
        if len(parts) > 1:
            items = [_expression(p) for p in parts]
            inverted = [i for i in items if i and i.begin > i.end]
            if inverted:
                parsed = inverted[0]  # keeps the inversion visible, so the field is rejected
            elif all(items):
                rule = _best_rule("rule:date-list", *(i.rule for i in items))
                parsed = Parsed(
                    min(i.begin for i in items),
                    max(i.end for i in items),
                    "{" + ",".join(i.edtf for i in items) + "}",
                    rule,
                )
    if parsed is None:
        return ValueResult(None, False, period_name=bool(PERIOD_NAME.match(text)))
    if uncertain:
        quals.add("rule:date-uncertain")
        marked = []
        for part in parsed.edtf.split("/"):
            if part in ("..", "") or part.startswith("{"):
                marked.append(part)
            elif part.endswith("~"):
                marked.append(part[:-1] + "%")
            else:
                marked.append(part + "?")
        parsed = Parsed(parsed.begin, parsed.end, "/".join(marked), parsed.rule)
    return ValueResult(parsed, False, tuple(sorted(quals)))


def field_span(
    field: str, values: list[str], export_year: int, time_role: str = "creation", serial_day: bool = False
) -> tuple[dict | None, str | None, list[str]]:
    """(span, reason, unknown values) for one field's values.

    The span's kp:producer is the most interpretive form rule; for `coverage`
    it is `rule:date-coverage-period` (MAK states its dates only there), with
    the form rule kept in kp:qualifiers. `kp:timeRole` says what the time is:
    creation, publication (issued), collecting (DATE_SEMANTICS providers) or depicted (temporal).
    `serial_day` admits rule:date-serial-day (SERIAL_DAY_PROVIDERS); otherwise five digits are unknown.
    """
    parsed, unknown, quals = [], [], set()
    for value in values:
        if not serial_day and SERIAL_DAY.match(value.strip()):
            unknown.append(value)
            continue
        result = parse_value(value)
        if result.placeholder:
            continue
        if result.parsed is None:
            unknown.append(value)
        else:
            parsed.append((value, result.parsed))
            quals.update(result.qualifiers)
    if unknown:
        return None, f"unknown-format:{field}", unknown
    if not parsed:
        return None, f"placeholder:{field}" if values else None, []
    begin = min(p.begin for _, p in parsed)
    end = max(p.end for _, p in parsed)
    if any(p.begin > p.end for _, p in parsed):
        return None, f"begin-after-end:{field}", []
    if end > export_year:
        return None, f"after-export:{field}", []
    distinct = list(dict.fromkeys(p.edtf for _, p in parsed))
    producer = _best_rule(*(p.rule for _, p in parsed))
    # The open side of "vor 1883" / "nach 1904" is always listed, whichever form names the span.
    if any(e.startswith("../") or "/../" in e for e in distinct):
        quals.add("rule:date-before")
    if any(e.endswith("/..") for e in distinct):
        quals.add("rule:date-after")
    if field == "coverage":
        quals.add(producer)
        producer = "rule:date-coverage-period"
    span = {
        "kp:begin": begin,
        "kp:end": end,
        "kp:origin": "rule",
        "kp:sourceField": field,
        "kp:edtf": distinct[0] if len(distinct) == 1 else "{" + ",".join(distinct) + "}",
        "kp:original": " | ".join(dict.fromkeys(v for v, _ in parsed)),
        "kp:producer": producer,
        "kp:qualifiers": sorted(quals),
        "kp:timeRole": time_role,
        "kp:concerns": CONCERNS_BY_ROLE.get(time_role, "object"),
    }
    return span, None, []


def date_gap(reasons: list[str], depicted: list[dict]) -> str:
    """kp:dateGap of a record without a primary span, by DATE_GAPS (most telling first)."""
    if any(r.startswith(("unknown-format", "begin-after-end", "after-export")) for r in reasons):
        return "unreadable"
    if any(r.startswith("placeholder") for r in reasons):
        return "undated-by-institution"
    if depicted:
        return "depicted-only"
    return "no-date-given"


def creator_lifespan(creator: dict) -> dict | None:
    """A creator's life span (rule:creator-lifespan, role lifetime) from the years the record states.

    The first year is the begin, the last the end: "Wien 1858 - 1940 Wien"
    (Albertina), begin 1843 and end 1918 (Wien Museum), "1726-1801"
    (Nationalbibliothek). A life span is a rule's claim about the creator, not
    a date of the object, so it is listed but never primary (shortcut: years
    only, "um" and "?" are kept in kp:original; upgrade: parse the qualifiers).
    """
    years = [int(y) for y in re.findall(r"(?<!\d)\d{3,4}(?!\d)", " ".join(creator["values"]))]
    # More than 120 years is no lifetime (a firm's or a corporate body's dates); left out.
    if not years or max(years) - min(years) > 120:
        return None
    begin, end = min(years), max(years)
    return {
        "kp:begin": begin,
        "kp:end": end,
        "kp:origin": "rule",
        "kp:sourceField": "creator",
        "kp:edtf": f"{_y(begin)}/{_y(end)}",
        "kp:original": f"{creator['label']}: {' - '.join(creator['values'])}",
        "kp:producer": LIFESPAN_RULE,
        "kp:qualifiers": [],
        "kp:timeRole": "lifetime",
        "kp:concerns": "person",
    }


def _copy_or_wide(span: dict, title: str) -> dict:
    """A creation span wider than WIDE_RANGE_YEARS: the copy's own year, or a flag.

    MAK states "1590-1867" for a copy: the original's date to the copy's. A
    title that names the object as a copy (COPY_TITLE) gives the end year as
    creation span (`rule:date-copy-end`); any other wide span keeps its range
    and gets the qualifier `rule:date-wide-range`.
    """
    if span["kp:end"] - span["kp:begin"] <= WIDE_RANGE_YEARS:
        return span
    if COPY_TITLE.match(title):
        quals = sorted({*span["kp:qualifiers"], span["kp:producer"]})
        return {**span, "kp:begin": span["kp:end"], "kp:edtf": _y(span["kp:end"]),
                "kp:producer": "rule:date-copy-end", "kp:qualifiers": quals}  # fmt: skip
    return {**span, "kp:qualifiers": sorted({*span["kp:qualifiers"], "rule:date-wide-range"})}


def record_spans(
    dates: dict[str, list[str]],
    export_year: int,
    time_role: str = "creation",
    title: str = "",
    duplicate_is_depicted: bool = False,
    creators: list[dict] | None = None,
    serial_day: bool = False,
) -> dict:
    """Every span of a record with its role, and the primary span for the cube's time axis.

    Each date field gives its own span: `created`, `date` and `coverage` the
    creation time, `issued` the publication time, `temporal` the depicted time;
    `time_role` "collecting" (pipeline/roles.py DATE_SEMANTICS) makes the date
    fields collecting time. The primary span (`creation` key, kp:timeSpan) is
    chosen by role, creation > publication > collecting, within a role by
    CREATION_FIELDS order, and is never the depicted span. `spans` lists every
    span, primary first (kp:timeSpans). A date field whose values equal
    `temporal` (each value is one of temporal's) gives no span when `duplicate_is_depicted` (providers
    in roles.TEMPORAL_DUPLICATE_DEPICTED: WIFAR states a still's depicted time
    "100 v. Chr. - 200 n. Chr." in both), reason
    `created-equals-temporal:<field>`; the depicted span then carries the rule
    `rule:date-created-equals-temporal`. `title` feeds the copy rule. A value
    with a "(Vorlage)" note gives a depicted span (ORIGINAL_NOTE). Each creator
    life span of `creators` (stage 1 `creatorLifespans`) is listed with role
    lifetime and never becomes the primary span. `dateGap` says why a record has
    no primary span (DATE_GAPS). `serial_day` passes on to `field_span`.
    """
    found, reasons, unknown, depicted = [], [], {}, []
    temporal = sorted(v.strip() for v in dates.get(SUBJECT_FIELD) or [])
    equal_to_temporal = False
    for field in CREATION_FIELDS:
        values = dates.get(field) or []
        if not values:
            continue
        if duplicate_is_depicted and temporal and {v.strip() for v in values} <= set(temporal):
            reasons.append(f"created-equals-temporal:{field}")
            equal_to_temporal = True
            continue
        originals = [v for v in values if ORIGINAL_NOTE.search(v)]
        if originals:
            values = [v for v in values if v not in originals]
            original, _, _ = field_span(field, originals, export_year, "depicted", serial_day)
            if original:
                depicted.append({**original, "kp:qualifiers": sorted({*original["kp:qualifiers"], "rule:date-original-note"})})
            if not values:
                continue
        role = "publication" if field == "issued" and time_role == "creation" else time_role
        span, reason, bad = field_span(field, values, export_year, role, serial_day)
        if span:
            found.append(_copy_or_wide(span, title))
            continue
        if field in LENIENT_FIELDS and reason and reason.startswith("unknown-format"):
            reasons.append(f"not-a-date:{field}")
            continue
        if reason:
            reasons.append(reason)
        if bad:
            unknown[field] = bad
    found.sort(key=lambda span: PRIMARY_ROLES.index(span["kp:timeRole"]))  # stable: field order within a role
    creation = found[0] if found else None
    subject, subject_reason, subject_bad = None, None, []
    if dates.get(SUBJECT_FIELD):
        subject, subject_reason, subject_bad = field_span(
            SUBJECT_FIELD, dates[SUBJECT_FIELD], export_year, "depicted", serial_day
        )
        if subject and equal_to_temporal:
            subject["kp:qualifiers"] = sorted({*subject["kp:qualifiers"], "rule:date-created-equals-temporal"})
        if subject_bad:
            unknown[SUBJECT_FIELD] = subject_bad
    lifespans = [creator_lifespan(c) for c in creators or []]
    lifespans = [s for n, s in enumerate(lifespans) if s and s not in lifespans[:n]]
    depicted += [subject] if subject else []
    return {
        "creation": creation,
        "spans": [*found, *depicted, *lifespans],
        "dateGap": None if creation else date_gap(reasons, depicted),
        "creationReasons": reasons if not creation else [],
        "skippedReasons": reasons if creation else [],
        "subject": subject,
        "subjectReason": subject_reason,
        "unknown": unknown,
    }


def run(sample: str) -> dict:
    """Write the spans of a sample and return the stage report with counts per rule and provider."""
    out = sample_out(sample)
    rows, fields, reasons, unknown_shapes = [], Counter(), Counter(), Counter()
    rules, classes, subject_rules, roles_ = Counter(), Counter(), Counter(), Counter()
    unknown_examples: dict[str, Counter] = {}
    period_names: Counter = Counter()
    fixes: Counter = Counter()
    providers: dict[str, Counter] = {}
    provider_rules: dict[str, Counter] = {}
    for record in read_jsonl(out / "records.jsonl"):
        export_year = int(record["exportDate"][:4])
        role = "collecting" if record["providerSlug"] in DATE_SEMANTICS else "creation"
        spans = record_spans(
            record["dates"], export_year, role, " ".join(record["title"]),
            record["providerSlug"] in TEMPORAL_DUPLICATE_DEPICTED, record.get("creatorLifespans", []),
            record["providerSlug"] in SERIAL_DAY_PROVIDERS,
        )  # fmt: skip
        rows.append({"id": record["id"], **spans})
        stats = providers.setdefault(record["provider"], Counter())
        per_rule = provider_rules.setdefault(record["provider"], Counter())
        stats["records"] += 1
        if spans["creation"]:
            span = spans["creation"]
            rules[span["kp:producer"]] += 1
            fields[span["kp:sourceField"]] += 1
            roles_[span["kp:timeRole"]] += 1
            stats[f"timeSpan:{span['kp:timeRole']}"] += 1
            for rule in [span["kp:producer"], *span["kp:qualifiers"]]:
                classes[rule] += 1
                per_rule[rule] += 1
            rules_of = {span["kp:producer"], *span["kp:qualifiers"]}
            for key, rule in TIME_FIX_COUNTS.items():
                if rule in rules_of:
                    stats[key] += 1
                    fixes[key] += 1
        else:
            for reason in spans["creationReasons"] or ["absent"]:
                reasons[reason] += 1
        if any(r.startswith("created-equals-temporal") for r in spans["creationReasons"] + spans["skippedReasons"]):
            stats["createdEqualsTemporal"] += 1
            fixes["createdEqualsTemporal"] += 1
        if spans["subject"]:
            subject_rules[spans["subject"]["kp:producer"]] += 1
            stats["subject"] += 1
            if not spans["creation"]:
                stats["depictedOnly"] += 1
        for field, values in spans["unknown"].items():
            for value in values:
                if parse_value(value).period_name:
                    period_names[value] += 1
                    continue
                shape = f"{field}: {date_shape(value)}"
                unknown_shapes[shape] += 1
                unknown_examples.setdefault(shape, Counter())[value] += 1
    write_jsonl(out / "timespans.jsonl", rows)
    report = {
        "sample": sample,
        "records": len(rows),
        "withTimeSpan": sum(1 for r in rows if r["creation"]),
        "timeSpanByRole": dict(roles_.most_common()),
        "withDepictedSpan": sum(1 for r in rows if any(s["kp:timeRole"] == "depicted" for s in r["spans"])),
        "dateGaps": dict(Counter(r["dateGap"] for r in rows if r["dateGap"]).most_common()),
        "withLifespan": sum(1 for r in rows if any(s["kp:timeRole"] == "lifetime" for s in r["spans"])),
        "depictedFromOriginalNote": sum(
            1 for r in rows if any("rule:date-original-note" in s["kp:qualifiers"] for s in r["spans"])
        ),
        "depictedSpanOnly": sum(1 for r in rows if r["dateGap"] == "depicted-only"),
        "timeSpanByField": dict(fields.most_common()),
        "timeSpanByProducer": dict(rules.most_common()),
        "timeSpanByRuleClass": dict(classes.most_common()),
        "subjectByProducer": dict(subject_rules.most_common()),
        "noTimeSpanReasons": dict(reasons.most_common()),
        "periodNamesCounted": {"values": sum(period_names.values()), "top": dict(period_names.most_common(15))},
        "periodNamesNote": "period names are counted only; a period gazetteer (PeriodO) is not approved",
        "openEndedAndRangeRules": dict(sorted(fixes.items())),
        "unknownFormats": [
            {"shape": shape, "count": n, "examples": [v for v, _ in unknown_examples[shape].most_common(3)]}
            for shape, n in unknown_shapes.most_common(40)
        ],
        "byProvider": {p: dict(sorted(c.items())) for p, c in sorted(providers.items())},
        "rulesByProvider": {p: dict(c.most_common()) for p, c in sorted(provider_rules.items())},
    }
    write_json(out / "timespans-report.json", report)
    return report


def date_shape(value: str) -> str:
    """Digits as 9 and words of four or more letters as W, to group unknown forms."""
    shape = re.sub(r"\d", "9", value)
    return re.sub(r"[A-Za-zÄÖÜäöüß]{4,}", "W", shape)
