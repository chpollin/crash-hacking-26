"""Read which date every record of the export gives, house by house.

The reading starts from pipeline/timespan.py, which was built on the open records
(S3), and keeps its order of fields for the one date a record counts by: created,
date, coverage, issued. Two things are added.

- `temporal` comes last. The pipeline never places an object by the time it depicts,
  but for the question which date a record gives, a record dated only in `temporal`
  is answered. What the date means stays open.
- Houses outside S3 write dates the pipeline does not read ("20. Jahrhundert Mitte",
  "1959.xx.xx", "18##-11", "c. 1930"). `restate` rewrites such a wording into one the
  pipeline reads. It runs only on values the pipeline rejects. One unreadable value no
  longer blocks the readable ones beside it in the same field.

A few readings of the pipeline are replaced (`disambiguate`). "-1978" in the
Nationalbibliothek and "Geschichte -1517" are the end of an open period there, not years
before Christ, "11/1918" is a month, not the years 11 to 1918, and "1809-11" is a range where the house
shortens the second year.

The form follows analysis.date_patterns.date_form, hedges first: "um 1870-1880" is
approximate. A pair of years stands for "vor 1883" as 1883-1883, because the open side
has no year. Nothing is corrected and no period name is resolved into years.

Writes data/house-fields/when.json and when.ids. In `detail` each house has

    "dates":   [[form, first year, last year, records], ...]  complete, most frequent first
    "words":   {"form|first|last": [[wording, records], ...]} for the ten most frequent pairs
    "primary": {field: records}    the field the counted date stands in, adds up to filled
    "aside":   {kind: records}     period (a name or words without years), other (coverage names a
                                   place or person), unread (figures no rule reads)
    "partial": records             dated, although another value of that field was not read
    "several": records             the field holds different dates, joined to one range from
                                   the first to the last year as the pipeline does
    "role_at_maker": records       an open date that the label of a maker repeats with a role

Usage: python -X utf8 -m analysis.house_when
"""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from functools import cache, lru_cache
from pathlib import Path

from analysis.date_patterns import date_form
from analysis.house_records import (
    VOCABULARIES,
    check,
    maker_roles,
    map_parts,
    read_part,
    texts,
    vocabularies,
    write,
)
from pipeline._common import slugify
from pipeline.roles import DATE_SEMANTICS, TEMPORAL_DUPLICATE_DEPICTED
from pipeline.timespan import (
    RULE_RANK,
    SERIAL_DAY_PROVIDERS,
    Parsed,
    ValueResult,
    parse_value,
    record_spans,
)

EXPORT_YEAR = 2026
FIELDS = ("created", "date", "coverage", "issued", "temporal")
# Entities in `coverage` are places and persons, so their links answer another question.
LINK_FIELDS = ("created", "date", "issued", "temporal")
# As in analysis.who_says_what. `temporal` is defined as the time depicted, but houses put the
# time of making there as well, just as they put places of making into `spatial`. Neither
# field is taken as a statement of what is meant.
NAMES_EVENT = frozenset({"created", "issued"})
WORDS_PAIRS = 10
WORDS_KEPT = 5

FORMS = [
    {
        "key": "day",
        "en": "Day or month",
        "de": "Tag oder Monat",
        "rule": 'A calendar day or month: "26.06.1956", "1926-04", "16.-27.1.1928"',
    },
    {
        "key": "year",
        "en": "Year",
        "de": "Jahr",
        "rule": 'One year, also when written twice or marked as uncertain: "1848", "1912-1912", "1553?"',
    },
    {
        "key": "range",
        "en": "Range of years",
        "de": "Zeitraum",
        "rule": 'A first and a last year, a decade or a century: "1780-1880", "1920er Jahre", "19. Jh."',
    },
    {
        "key": "approximate",
        "en": "Around",
        "de": "Ungefähr",
        "rule": 'Hedged by "um", "ca." or "c.", before any other form: "um 1900", "um 1870-1880"',
    },
    {
        "key": "open",
        "en": "Before or after",
        "de": "Davor oder danach",
        "rule": 'Only one end is given: "vor 1883", "nach 1945", "1872-"',
    },
]
MEANINGS = [
    {
        "key": "field",
        "en": "Named by the field",
        "de": "Das Feld sagt es",
        "rule": "created (made), issued (published)",
    },
    {
        "key": "wording",
        "en": "Named in the wording",
        "de": "Der Wortlaut sagt es",
        "rule": 'The value names the event: "Drucklegung: 1599", "vor 1940 (Aufnahmedatum)", or the label of a maker repeats the date with a role: "(Entwurf: Wien, 1931)"',
    },
    {
        "key": "open",
        "en": "Left open",
        "de": "Bleibt offen",
        "rule": "date, coverage or temporal without a word for the event",
    },
]

MONTHS = {
    "Januar": "January|Jan|Jänner|Jän",
    "Februar": "February|Feb|Feber",
    "März": "March|Mar|Mär",
    "April": "Apr",
    "Mai": "May",
    "Juni": "June|Jun",
    "Juli": "July|Jul",
    "August": "Aug",
    "September": "Sept|Sep",
    "Oktober": "October|Okt|Oct",
    "November": "Nov",
    "Dezember": "December|Dez|Dec",
}
MONTH_NAMES = {
    other.lower(): name
    for name, others in MONTHS.items()
    for other in (name, *others.split("|"))
}
MONTH = "(" + "|".join(sorted(MONTH_NAMES, key=len, reverse=True)) + r")\b\.?"
YEAR4 = r"(?:1\d{3}|20[0-2]\d)"
CENTURY = r"(?:Jahrh\w*|Jhdts?|Jhd|Jhs|Jh)\b\.?"
PART = (
    r"(?:(?:\d\.|erste[sn]?|zweite[sn]?|dritte[sn]?|vierte[sn]?|letzte[sn]?)\s*"
    r"(?:Hälfte|Viertel|Drittel)|Anfang|Beginn|Mitte|Ende)"
)
HEDGE = r"(?:ungefähr|etwa|cirka|circa|ca|um|c)"

# "-1978" is a periodical published until 1978, "Geschichte -1517" the time until 1517.
# Archaeological houses write years before Christ the same way ("-0300"), so the bare
# form is read as an open start only in the two houses that use it.
OPEN_START_HOUSES = frozenset(
    {
        "oesterreichische-nationalbibliothek",
        "sigmund-freud-museum-dokumentarchiv",
    }
)
BARE_START = re.compile(rf"^(\W*)-\s?(?=\[?{YEAR4}\W*$|{YEAR4}/{YEAR4}\W)")
HISTORY_START = re.compile(r"(?<=geschichte) -\s?(?=\d|um )", re.IGNORECASE)
# "1809-11" is a range in the two houses that shorten the second year ("1816-57"). Neither
# writes a month this way: none of their values has a second figure that rules a range out,
# as "1855-06" does in the houses that write months.
SHORT_RANGE_HOUSES = frozenset({"albertina", "oesterreichische-nationalbibliothek"})
SHORT_RANGE = re.compile(r"^(\W*)(1\d|20)(\d\d)-(\d\d)(?=\W*$)")

# "Geschichte 18657", "1880-19100": five figures are a year with one figure too many. The
# pipeline would read them as a spreadsheet day of 1951. The mark in front keeps them
# unread. Years before Christ may have five figures ("-41500--11951", "15000 vor Chr.").
FIVE_FIGURES = re.compile(r"(?<!\d)(?=\d{5}(?!\d))")
BEFORE_CHRIST = re.compile(r"(?:^|\()/?-\d|\bv\.|vor ?Chr", re.IGNORECASE)

# "11/1918", "08-1854", "10-5.1902", "18/19. Jh." and "13.." hold no year below 100.
# The last two rules cover figures the pipeline overlooks or takes for a year.
SMALL_FIGURES = [
    (re.compile(rf"^(0?[1-9]|1[0-2]) ?[-/] ?(?:00\.)?({YEAR4})$"), r"\1.\2"),
    (re.compile(rf"^(\d\d?)-(\d\d?\.{YEAR4})$"), r"\1.\2"),
    (re.compile(rf"^(\d\d?)/(\d\d?\. ?{CENTURY})"), r"\1./\2"),
    (re.compile(r"^(1\d)\.\.$"), r"\g<1>00-\g<1>99"),
    # Page or sheet number of a sketchbook (Albertina): "1932, 105 (P 5)"
    (re.compile(rf"^({YEAR4}), \d{{1,3}}(?: \([^()]*\))?$"), r"\1"),
    # Unknown end in library notation: "1601-uuuu" (Wienbibliothek)
    (re.compile(rf"^(\[?{YEAR4})-uuuu(\]?)$"), r"\1-\2"),
]

# The value says itself that no date is known. The pipeline reads "undatiert" and
# "[ohne Jahresangabe]" already; these are the further wordings of other houses.
ABSENT = re.compile(
    r"\W*(?:undated|unknown date|undadiert|unbenn?annt|ohne datierung|s\.\s?dat\.?|o\.?\s?d\.?|"
    r"o\.\s?j\.?|s\.\s?[ad]\.?|(?:nicht|kein\w*) dat\w+|datum unbekannt|keine|n/a|"
    r"erscheinungsdatum nicht ermittel\w+)\W*",
    re.IGNORECASE,
)
# The house marks its own statement as wrong (Wien Museum, "02.01.1913 falsche Angabe").
WITHDRAWN = re.compile(r"falsche angabe", re.IGNORECASE)
# Names of styles, not dates: "Kunst um 1900", "Moderne vor 1945" (Belvedere)
STYLE = re.compile(r"^(?:Kunst|Moderne|Wien)\b.* (?:um|vor|nach) \d{4}$")
# Geological ages count millions of years and are no calendar years.
GEOLOGICAL = re.compile(r"\d\s*(?:Ma|Mio\.?|Millionen)\b|-\d{7,}")
WAR = re.compile(r"weltkrieg|dynastie", re.IGNORECASE)

# Rewritten in this order; each rule names the house or value it was made for.
RESTATE = [
    (re.compile(r"\s+"), " "),
    # Eras: "800 BC", "450-380 BC.", "0500vorChristus", "31. v. Chr.", "0 - 400 AC"
    (
        re.compile(
            r"\.?\s*(?:v\.?\s?Chr\b\.?|v\.(?=\s*(?:bis|-))|vor\s?Chr(?:istus|\.)?|B\.?C\b\.?)",
            re.I,
        ),
        " v. Chr.",
    ),
    (
        re.compile(
            r"\.?\s*(?:n\.?\s?Chr\b\.?|nach\s?Chr(?:istus|\.)|A\.?[DC]\b\.?)", re.I
        ),
        " n. Chr.",
    ),
    # Unknown digits as nines, x, # or 0: "1300-99-99" (ICARUS), "1959.xx.xx", "XX.05.1905"
    (
        re.compile(rf"\b({YEAR4})[-.](?:99|xx|00|##|\?\?)(?:[-.](?:99|xx|00|##|\?\?))?(?!\d)", re.I),
        r"\1",
    ),
    (re.compile(rf"^({YEAR4})-9999$"), r"nach \1"),
    (
        re.compile(rf"\b({YEAR4})[-.](\d\d)[-.](?:99|xx|00|##|\?\?)(?!\d)", re.I),
        r"\1-\2",
    ),
    (re.compile(rf"\b({YEAR4})\.(\d\d)\.(\d\d)(?!\d)"), r"\1-\2-\3"),
    (
        re.compile(
            rf"(?<![\w.])(?:00|xx|\?\?)\.(?:(?:00|xx|\?\?)\.)?(?=(?:\d\d\.)?{YEAR4})",
            re.I,
        ),
        "",
    ),
    # "18##-11" is a November of a year between 1800 and 1899 (Naturhistorisches Museum)
    (re.compile(r"\b(\d\d)##(?:-\d\d|-##)?(?:-\d\d|-##)?(?!\d)"), r"\g<1>00-\g<1>99"),
    (re.compile(r"\b(\d{3})#(?:-\d\d|-##)?(?:-\d\d|-##)?(?!\d)"), r"\g<1>0-\g<1>9"),
    (re.compile(r"^(\d\d00-\d\d99) - \1$"), r"\1"),
    (re.compile(r"\b(\d{4})\.0$"), r"\1"),
    # Month names: "4th Nov. 1918", "1944-Juli", "1945-März-23"
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\b"), r"\1."),
    (
        re.compile(rf"\b({YEAR4})-{MONTH}-(\d{{1,2}})\b", re.I),
        lambda m: f"{m[3]}. {MONTH_NAMES[m[2].lower()]} {m[1]}",
    ),
    (
        re.compile(rf"\b({YEAR4})[- ]{MONTH}$", re.I),
        lambda m: f"{MONTH_NAMES[m[2].lower()]} {m[1]}",
    ),
    (
        re.compile(rf"\b{MONTH}(?=\s+{YEAR4})", re.I),
        lambda m: MONTH_NAMES[m[1].lower()],
    ),
    (re.compile(r"^(?:Nachgewiesen:? )|,? nachgewiesen$", re.I), ""),
    (re.compile(r"^An [\w.]+ ?- ?(?=1[78]\d\d\b)", re.I), ""),
    # A corrected or converted year: "1791 [i.e. 1796]", "1258 [=1842/1843]"
    (re.compile(r"^.*\[\s?(?:i\.\s?e\.|=|recte) ?([^\[\]]+)\]$"), r"\1"),
    # Two readings side by side: "1750 [1749-1751]", "1787 bzw. 1788", "1710 ~ 1720"
    (re.compile(r"^(\d{4}) \[(\d{4}(?:-\d{4})?)\]$"), r"\1; \2"),
    (re.compile(r" ?\bbzw\. ?"), " oder "),
    (re.compile(r"^entweder "), ""),
    (re.compile(r"(?<=\d) ~ (?=\d)"), " - "),
    (re.compile(rf"^\[?({YEAR4})\??\]? ?- ?\[?({YEAR4})\??\]?$"), r"\1 - \2"),
    # Doubt keeps its word, only the abbreviation changes: "vmtl. 20. Jahrhundert"
    (
        re.compile(
            r"^\[?(?:vmtl\.|wohl|ev\.|eventuell|wahrscheinlich|möglicherweise|vermutlich) ",
            re.I,
        ),
        "vermutlich ",
    ),
    # History headings: "Geistesgeschichte 1762-1790", "Geschichte Anfänge-1500", "Geschichte -16. Jh."
    (re.compile(r"^(?:\w*geschichte|Prognose)\s*(?=[-\d]|bis |Anf|Ende|Mitte)", re.I), ""),
    (re.compile(r"^Anfänge ?- ?"), "bis "),
    (re.compile(r"^-\s?(?=\d{1,2}\. J)"), "bis "),
    (re.compile(rf"^(?:\[\?\]|\?)? ?- ?(?={YEAR4}\]?$)"), "bis "),
    (re.compile(rf"^(\[?{YEAR4}\??\]?) ?[-\u2013]$"), r"nach \1"),
    (re.compile(rf"^({YEAR4})-(\d)-(\d\d?)$"), r"\3.\2.\1"),
    (re.compile(rf"^({YEAR4})\.({YEAR4})$"), r"\1 - \2"),
    # Volume numbers of periodicals: "1.1848 - 21.1856", "1.1893 - 25.1917/18"
    (
        re.compile(rf"^\d{{1,3}}\.({YEAR4})(?:/\d\d)? ?- ?\d{{1,3}}\.({YEAR4})(?:/\d\d)?$"),
        r"\1 - \2",
    ),
    # Split years at the ends of a range: "1665/66-1792", "1856-1917/18"
    (re.compile(rf"^({YEAR4})/\d\d ?- ?({YEAR4})$"), r"\1 - \2"),
    (re.compile(rf"^({YEAR4}) ?- ?(\d\d)\d\d/(\d\d)$"), r"\1 - \2\3"),
    # Centuries: "20. Jahrhundert Mitte", "18. Jahrhundert, 1. Hälfte", "M. 19. Jh.", "1600. Jh"
    (re.compile(rf"^(\d\d)00\. ?{CENTURY}$"), r"\g<1>00-\g<1>99"),
    (re.compile(rf"^(\d{{1,2}}\. ?{CENTURY}),? ({PART})(?=,|$)", re.I), r"\2 \1"),
    (re.compile(r"^A(?:nf)?\. (?=\d\d?\. J)"), "Anfang "),
    (re.compile(r"^M\. (?=\d\d?\. J)"), "Mitte "),
    (re.compile(r"^E\. (?=\d\d?\. J)"), "Ende "),
    (re.compile(r"Häfte|Hälfet|Hälte"), "Hälfte"),
    (re.compile(r"\b(erste|zweite|dritte|vierte|letzte)r (?=Hälfte)", re.I), r"\1 "),
    (re.compile(r"^(?:\[?o\.\s?J\.\]?|undatiert|X) \((\d[^()]*)\)$"), r"\1"),
    (re.compile(r"(Hälfte|Viertel|Drittel|Mitte)\s*(?:des|d\.)?\s*(?=\d)"), r"\1 "),
    (re.compile(r"(?<=\d)\., (?=\w.* J)"), ". - "),
    (re.compile(r"(?<=\d)\. ?/ ?(?=\d\d?\. ?J)"), ".-"),
    # A turn of centuries: the Universitäts- und Landesbibliothek Tirol and Stift Stams
    # give 1290-1310 beside "Wende 13./14. Jahrhundert" in the same record.
    (
        re.compile(r"^(?:um die )?Wende (?:zum |vom )?(\d\d?)\.-\d\d?\. J.*$", re.I),
        lambda m: f"{int(m[1]) * 100 - 10}-{int(m[1]) * 100 + 10}",
    ),
    # Decades: "1980-er Jahre", "1990s", "Ende der 1850er Jahre", "1930er\u2013Jahre"
    (re.compile(r"\b(\d{3}0)(?:-er|s)\b"), r"\1er"),
    (re.compile(r"(?<=\der)[\u2013-](?=Jahre)"), " "),
    (re.compile(r"\b(?:Anfang|Mitte|Ende) (?:der )?(?=\d{3}0er)"), ""),
    # Seasons and parts of a year or month: "Winter 1928/1929", "Ende Juli 1897", "Ende 1904"
    (
        re.compile(
            rf"\b(?:Anfang|Mitte|Ende|Winter|Sommer|Herbst|Frühjahr|Frühling|Jahreswende) "
            rf"(?={YEAR4}|{MONTH} {YEAR4})",
            re.I,
        ),
        "",
    ),
    (re.compile(r"^\((nach|vor|um)\) (?=\d)"), r"\1 "),
    (
        re.compile(rf"(?<!\S)(\d{{1,2}}) ({'|'.join(MONTHS)}) (?={YEAR4})"),
        r"\1. \2 ",
    ),
    (re.compile(rf"^(\d\d)-(\d\d)-({YEAR4})$"), r"\1.\2.\3"),
    (re.compile(r"^(\W*)after (?=\d)", re.I), r"\1nach "),
    (re.compile(r"^(\W*)before (?=\d)", re.I), r"\1vor "),
    (re.compile(r"^dat\. ?(?=\d)"), "dat. "),
    # "um den 7. Oktober 1911", "1879 oder später"
    (re.compile(r"\bum den (?=\d)"), "um "),
    (re.compile(r"^(?!um|ca)(.+?),? oder (?:später|danach)$", re.I), r"nach \1"),
    # "um oder nach 1506", "vor oder im Jahr 1905", "1925 after", "1849 minimum"
    (re.compile(r"^(\W*)um oder nach ", re.I), r"\1nach "),
    (re.compile(r"^(\W*)(?:vor oder im Jahr|frühestens|nach dem|vor dem) ", re.I),
     lambda m: m[1] + ("nach " if re.search("frühestens|nach", m[0], re.I) else "vor ")),
    (re.compile(rf"^({YEAR4}) (?:after|minimum)$"), r"nach \1"),
]  # fmt: skip
# "1900, ca.- 1930, ca.", "1920~um", "um 1490 - um 1505": the hedge moves to the front when
# nothing but figures and centuries stands beside it.
HEDGE_WORD = re.compile(
    rf",?\s*~?\b{HEDGE}\b\.?,?\s*(?=\W|\d|[AEM\d]|$)", re.IGNORECASE
)
NOTED_HEDGE = re.compile(r"\((?:ca|um|circa)\.?\)", re.IGNORECASE)  # "1700 (ca.)"
MONTH_OR_DAY = re.compile(r"\d{4}-\d\d(?:-\d\d)?")
FIGURES_ONLY = re.compile(rf"(?:[\W\d]|{CENTURY}|{PART})+", re.IGNORECASE)
ROMAN = re.compile(
    r"^(?:Anno )?(?:Domini )?(M[MDCLXVI. ]{2,20})$"
)  # "M.D.XCVI.", "Anno M.DC.LXX"
LONG_YEARS = re.compile(
    r"^(-?)(\d{1,6})( [vn]\. Chr\.)?(?:\s*[-\u2013/]\s*(-?)(\d{1,6})( [vn]\. Chr\.)?)?$"
)
# A single date inside other words: "Frankreich ca. 1715", "Poststempel: Wien, 02.04.1971".
EMBEDDED = re.compile(
    rf"(?<![\w.\-/])(?:(?:{HEDGE}\.?|vor|nach|ab|seit|bis|zwischen)\s*)?"
    rf"(?:\d{{1,2}}\.\s?\d{{1,2}}\.\s?{YEAR4}|{YEAR4}-\d\d-\d\d|"
    rf"(?:\d{{1,2}}\. ?)?(?:{'|'.join(MONTHS)}) {YEAR4}|"
    rf"\d{{3}}0er|{YEAR4}(?:\s?(?:[-\u2013/]|bis|und)\s?{YEAR4})?|"
    rf"(?:{PART}\s+(?:des )?)?\d{{1,2}}\.(?:\s?-\s?\d{{1,2}}\.)? ?{CENTURY})"
    r"(?: [vn]\. Chr\.)?(?![\d/]|[-.]\d|\.? ?Jh)",
    re.IGNORECASE,
)

# The value names what happened at that date. "datiert" is left out: it says where the
# date was read, not which event it belongs to. A prefix ("Entwurf: 1817") is found by the
# pipeline's rule:date-role-prefix.
EVENT = re.compile(
    r"Aufnahme|Aufgenommen|Herstellung|Vorlage|Druck|Skizzenbuch|Ausgabe|Ausg\.|Auflage|Abzug|"
    r"Entwurf|Guss|Fund\b|gefunden|gekauft|erworben|erschienen|\b(?:ge|er)baut|Poststempel|Patent|"
    r"Aufführung|Konzert|Eröffnung|Ausstellung|Sendung|Interview|Korrespondenz|Reproduktion|"
    r"Kopie|Abguss|Restaurier|Ergänzung|reise\b|Festzug",
    re.IGNORECASE,
)

# "Nachgewiesen: 1820 - 1821" says which volumes the library holds.
HOLDINGS = re.compile(r"\W*Nachgewiesen", re.IGNORECASE)


@dataclass(frozen=True)
class Reading:
    """The one date a record counts by."""

    form: str
    begin: int
    end: int
    field: str
    wording: str
    meaning: str
    partial: bool = False
    several: bool = False


def _long_years(text: str) -> Parsed | None:
    """Years of five or six figures, beyond the four the pipeline reads: "-298000--16"."""
    match = LONG_YEARS.match(text)
    if not match:
        return None
    left_minus, left, left_era, right_minus, right, right_era = match.groups()
    ends = [(left_minus, left, left_era or (right_era if right else None))]
    if right:
        ends.append((right_minus, right, right_era))
    # Astronomical years as in the pipeline: 1 BCE is year 0.
    years = [
        1 - int(figure) if minus or "v." in (era or "") else int(figure)
        for minus, figure, era in ends
    ]
    rule = "rule:date-range" if right else "rule:date-year"
    return Parsed(years[0], years[-1], f"{years[0]}/{years[-1]}", rule)


def _usable(parsed: Parsed | None) -> bool:
    return bool(parsed) and parsed.begin <= parsed.end <= EXPORT_YEAR


def _until_now(parsed: Parsed | None) -> Parsed | None:
    """End the running century or decade with the year of the export ("Anfang 21. Jh.")."""
    if parsed and parsed.rule.startswith(("rule:date-century", "rule:date-decade")):
        return replace(parsed, end=min(parsed.end, EXPORT_YEAR))
    return parsed


def disambiguate(slug: str, value: str) -> str:
    """Rewrite the wordings the pipeline reads as another date than the house writes."""
    for pattern, replacement in SMALL_FIGURES:
        value = pattern.sub(replacement, value)
    if slug not in SERIAL_DAY_PROVIDERS and not BEFORE_CHRIST.search(value):
        value = FIVE_FIGURES.sub("x", value)
    short = SHORT_RANGE.match(value) if slug in SHORT_RANGE_HOUSES else None
    if short and short[3] < short[4]:
        value = SHORT_RANGE.sub(r"\1\2\3-\2\4", value)
    if slug in OPEN_START_HOUSES:
        value = BARE_START.sub(r"\1bis ", value)
    return HISTORY_START.sub(" bis ", value)


def restate(value: str) -> str:
    """Rewrite a wording the pipeline rejects into the notation it reads."""
    text = value.strip()
    if roman := ROMAN.match(text):
        return re.sub(r"[. ]", "", roman[1])
    for pattern, replacement in RESTATE:
        text = pattern.sub(replacement, text).strip()
    bare = HEDGE_WORD.sub(" ", text)
    if bare != text and FIGURES_ONLY.fullmatch(bare):
        text = "ca " + " ".join(bare.split()).strip(" ,.[]()")
    return text


def _candidates(text: str) -> list[str]:
    """The parts of a value that can hold its date, the whole value first."""
    found = [text, text.rstrip(".,; ")]
    # "Ältere Eisenzeit | Hallstatt Ha C-D | 800-450 v. Chr." (Naturhistorisches Museum)
    found += [part for part in text.split(" | ")[1:] if part[:1].isdigit()]
    # "Römische Kaiserzeit (-15-476)" (Landessammlungen Niederösterreich), "An IX (1801)"
    found += re.findall(r"\((-?\d[^()]*)\)$", text)
    # Any further figure of three or more digits could be a second date, so it blocks.
    bare = re.sub(r"[\[\]]", "", text)
    matches = EMBEDDED.findall(bare)
    if len(matches) == 1 and not re.search(r"\d{3}", EMBEDDED.sub("", bare)):
        found += matches
    return found


@cache
def read_value(value: str) -> ValueResult:
    """Read a value with the pipeline, and restated when the pipeline rejects it."""
    first = parse_value(value)
    # "undatiert (1852?)" gives a year after all.
    absent = first.placeholder and not re.search(r"\d{3}", value)
    if _usable(first.parsed) or absent:
        return first
    if ABSENT.fullmatch(value):
        return ValueResult(None, True)
    if WITHDRAWN.search(value) or GEOLOGICAL.search(value) or STYLE.search(value):
        return ValueResult(None, False)
    for candidate in _candidates(restate(value)):
        result = parse_value(candidate)
        parsed = _until_now(result.parsed) or _long_years(candidate)
        if _usable(parsed):
            return ValueResult(parsed, False, result.qualifiers)
    return ValueResult(None, False)


def _extended_span(field: str, values: tuple[str, ...]) -> dict | None:
    """The span of the readable values of a field the pipeline gave up."""
    read = [(value, read_value(value)) for value in values]
    read = [(value, result) for value, result in read if _usable(result.parsed)]
    if not read:
        return None
    rules = set()
    for _, result in read:
        edtf = result.parsed.edtf
        rules |= {*result.qualifiers}
        rules |= {"rule:date-before"} if edtf.startswith("../") else set()
        rules |= {"rule:date-after"} if edtf.endswith("/..") else set()
    edtfs = list(dict.fromkeys(result.parsed.edtf for _, result in read))
    return {
        "kp:begin": min(result.parsed.begin for _, result in read),
        "kp:end": max(result.parsed.end for _, result in read),
        "kp:sourceField": field,
        "kp:edtf": edtfs[0] if len(edtfs) == 1 else "{" + ",".join(edtfs) + "}",
        "kp:original": " | ".join(dict.fromkeys(value for value, _ in read)),
        "kp:producer": min(
            (result.parsed.rule for _, result in read), key=RULE_RANK.index
        ),
        "kp:qualifiers": sorted(rules),
        "partial": len(read) < len(values),
    }


def form_of(span: dict) -> str:
    """The form of a span.

    date_form is kept with two additions: a hedge also counts before a century or a year
    before Christ ("ca. 800 v. Chr."), and days of one year stay days
    ("12.5.1938 - 14.5.1938", "12.07.1905; 20.07.1905").
    """
    if re.search(r"[~%]", span["kp:edtf"]) or NOTED_HEDGE.search(span["kp:original"]):
        return "approximate"
    form = date_form(span)
    if form == "year":
        ends = re.split(r"[,/]", span["kp:edtf"].strip("{}"))
        whole_year = [end[5:] for end in ends] in (["01-01", "12-31"], ["01", "12"])
        if not whole_year and all(MONTH_OR_DAY.fullmatch(end) for end in ends):
            return "day"
    return form


def meaning_of(span: dict) -> str:
    """Say who names the event: the wording before the field, else nobody."""
    # A note with a year of its own dates something else: "1796 (Erstausgabe 1526)"
    own = re.sub(r"(?<=\S)\s*\([^()]*\d{4}[^()]*\)", "", span["kp:original"])
    prefix = "rule:date-role-prefix" in span["kp:qualifiers"]
    if (prefix and not HOLDINGS.match(own)) or EVENT.search(own):
        return "wording"
    return "field" if span["kp:sourceField"] in NAMES_EVENT else "open"


@lru_cache(maxsize=1 << 18)
def read_record(
    slug: str, dates: tuple[tuple[str, tuple[str, ...]], ...]
) -> tuple[Reading | None, tuple[str, ...], str]:
    """Return the date a record counts by, all its dated fields and its state."""
    if not dates:
        return None, (), "empty"
    written = {
        disambiguate(slug, value): value for _, values in dates for value in values
    }
    given = {
        field: tuple(disambiguate(slug, value) for value in values)
        for field, values in dates
    }
    spans = record_spans(
        {field: list(values) for field, values in given.items()},
        EXPORT_YEAR,
        "collecting" if slug in DATE_SEMANTICS else "creation",
        duplicate_is_depicted=slug in TEMPORAL_DUPLICATE_DEPICTED,
        serial_day=slug in SERIAL_DAY_PROVIDERS,
    )
    # Reversed, so that a creation date replaces the "(Vorlage)" date of the same field.
    found = {span["kp:sourceField"]: span for span in reversed(spans["spans"])}
    # WIFAR repeats the depicted time in its date fields; the pipeline reads it once, there.
    repeated = {
        reason.partition(":")[2]
        for reason in spans["creationReasons"] + spans["skippedReasons"]
        if reason.startswith("created-equals-temporal")
    }
    for field, values in given.items():
        if field in found or field in repeated:
            continue
        if span := _extended_span(field, values):
            found[field] = span
    dated = tuple(field for field in FIELDS if field in found)
    if dated:
        span = found[dated[0]]
        parsed = (read_value(value).parsed for value in given[dated[0]])
        pairs = {(date.begin, date.end) for date in parsed if _usable(date)}
        reading = Reading(
            form_of(span),
            span["kp:begin"],
            span["kp:end"],
            dated[0],
            written[
                next(v for v in given[dated[0]] if span["kp:original"].startswith(v))
            ],
            meaning_of(span),
            span.get("partial", False),
            len(pairs) > 1,
        )
        return reading, dated, "filled"
    values = [(field, value) for field in FIELDS for value in given.get(field, ())]
    if any(read_value(value).placeholder for _, value in values):
        return None, (), "unknown"
    return None, (), f"aside:{_aside_kind(values)}"


def role_repeats(reading: Reading, times: Iterable[str]) -> bool:
    """Whether the label of a maker gives the same years as the date, together with a role."""
    return any(
        _usable(date) and (date.begin, date.end) == (reading.begin, reading.end)
        for date in (read_value(time).parsed for time in times if time)
    )


def _aside_kind(values: list[tuple[str, str]]) -> str:
    if all(field == "coverage" for field, _ in values):
        return "other"
    unread = (
        re.search(r"\d", value)
        and not GEOLOGICAL.search(value)
        and not WAR.search(value)
        for _, value in values
    )
    return "unread" if any(unread) else "period"


def dates_of(cho: dict) -> tuple[tuple[str, tuple[str, ...]], ...]:
    given = ((field, tuple(texts(cho.get(field)))) for field in FIELDS)
    return tuple((field, values) for field, values in given if values)


def _example_rank(example: dict) -> tuple:
    return not example["title"], len(example["title"]) > 60, example["id"]


def _two_examples(examples: list[dict]) -> list[dict]:
    """The first two in rank with different wordings."""
    kept = {}
    for example in sorted(examples, key=_example_rank):
        kept.setdefault(example["value"], example)
    return list(kept.values())[:2]


def count_part(path: Path) -> tuple[dict[str, Counter], dict, list[str]]:
    counts: dict[str, Counter] = defaultdict(Counter)
    examples: dict[tuple[str, str], list[dict]] = defaultdict(list)
    ids = []
    for record in read_part(path):
        house, cho = record["house"], record["cho"]
        reading, dated, state = read_record(slugify(house), dates_of(cho))
        count = counts[house]
        count["n"] += 1
        state, _, kind = state.partition(":")
        count[state] += 1
        links = set().union(*(vocabularies(cho.get(field)) for field in LINK_FIELDS))
        for name in links | ({"any"} if links else set()):
            count["linked", name] += 1
        if kind:
            count["aside", kind] += 1
        if not reading:
            continue
        times = [role.time for role in maker_roles(house, cho)]
        if reading.meaning == "open" and role_repeats(reading, times):
            reading = replace(reading, meaning="wording")
            count["role_at_maker"] += 1
        ids.append(record["id"])
        pair = reading.form, reading.begin, reading.end
        count["meaning", reading.meaning] += 1
        count["primary", reading.field] += 1
        count["partial"] += reading.partial
        count["several"] += reading.several
        count["top", reading.wording] += 1
        count["date", *pair] += 1
        count["word", *pair, reading.wording] += 1
        for field in dated:
            count["field", field] += 1
        title = next(iter(texts(cho.get("title"))), "")
        kept = examples[house, reading.form]
        kept.append(
            {
                "form": reading.form,
                "field": reading.field,
                "value": reading.wording,
                "title": title,
                "id": record["id"],
            }
        )
        if len(kept) > 200:
            examples[house, reading.form] = _two_examples(kept)
    return (
        dict(counts),
        {key: _two_examples(found) for key, found in examples.items()},
        ids,
    )


def _ranked(count: Counter, kind: str) -> list[tuple[tuple, int]]:
    """The entries of one kind without their kind, most frequent first."""
    rows = [
        (key[1:], n)
        for key, n in count.items()
        if isinstance(key, tuple) and key[0] == kind
    ]
    return sorted(rows, key=lambda row: (-row[1], row[0]))


def _named(count: Counter, kind: str) -> dict[str, int]:
    return {name: n for (name,), n in _ranked(count, kind)}


def house_result(count: Counter, examples: dict[str, list[dict]]) -> dict:
    dates = _ranked(count, "date")
    words = defaultdict(list)
    for (form, begin, end, wording), n in _ranked(count, "word"):
        words[form, begin, end].append([wording, n])
    forms = Counter()
    for (form, _, _), n in dates:
        forms[form] += n
    return {
        "n": count["n"],
        **{state: count[state] for state in ("filled", "unknown", "aside", "empty")},
        "forms": {form["key"]: forms[form["key"]] for form in FORMS},
        "meanings": {
            meaning["key"]: count["meaning", meaning["key"]] for meaning in MEANINGS
        },
        "fields": _named(count, "field"),
        "linked": {name: count["linked", name] for name in ("any", *VOCABULARIES)},
        "top": [[value, n] for (value,), n in _ranked(count, "top")[:10]],
        "examples": [
            example for form in FORMS for example in examples.get(form["key"], [])
        ],
        "detail": {
            "dates": [[*pair, n] for pair, n in dates],
            "words": {
                "|".join(map(str, pair)): words[pair][:WORDS_KEPT]
                for pair, _ in dates[:WORDS_PAIRS]
            },
            "primary": _named(count, "primary"),
            "aside": _named(count, "aside"),
            "partial": count["partial"],
            "several": count["several"],
            "role_at_maker": count["role_at_maker"],
        },
    }


def main() -> None:
    counts: dict[str, Counter] = defaultdict(Counter)
    examples: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    ids = []
    for part_counts, part_examples, part_ids in map_parts(count_part):
        for house, count in part_counts.items():
            counts[house].update(count)
        for (house, form), found in part_examples.items():
            examples[house][form] = _two_examples(examples[house][form] + found)
        ids += part_ids
    order = sorted(counts, key=lambda house: (-counts[house]["n"], house))
    result = {
        "question": "when",
        "forms": FORMS,
        "meanings": MEANINGS,
        "houses": {
            house: house_result(counts[house], examples[house]) for house in order
        },
    }
    check(result)
    write(result, ids)
    houses = result["houses"].values()
    for name in ("n", "filled", "unknown", "aside", "empty"):
        print(f"{name}: {sum(house[name] for house in houses):,}")


if __name__ == "__main__":
    main()
