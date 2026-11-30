"""Time span of a Kulturpool search document, from the institution's date fields only.

Order: `dateMin`/`dateMax` (Unix seconds, UTC, negative before 1970), then the
string fields `created`, `date`, `temporal`, `issued` with explicit patterns
("YYYY - YYYY", "YYYY-MM-DD", "YYYY-MM", "YYYY"). Anything else yields no time
span and a counted reason. Title and description are never read, because
OÖ Landes-Kultur titles carry taxon author years ("Linnaeus, 1758") that are
not dates of the object.

A span whose begin lies after its end, or whose end lies after the retrieval
year, is rejected and counted. The span carries the contract's origin
`institution`; the producer (a registered rule) stays internal.
"""

from __future__ import annotations

import re

STRING_FIELDS = ("created", "date", "temporal", "issued")
RANGE = re.compile(r"^\s*(\d{4})\s*[-\u2013]\s*(\d{4})\s*$")  # hyphen or en dash
ISO = re.compile(r"^\s*(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?\s*$")


def year_of_seconds(seconds: int | float) -> int:
    """Proleptic Gregorian year of a Unix timestamp, astronomical numbering.

    Computed from the day count with the civil-from-days algorithm (H. Hinnant,
    "chrono-compatible low-level date algorithms"), because `datetime` cannot
    hold years before 1 or after 9999 and Kulturpool dates Roman objects BCE.
    Year 0 is 1 BCE, -99 is 100 BCE.
    """
    days = int(seconds // 86400) + 719468
    era = (days if days >= 0 else days - 146096) // 146097
    doe = days - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    month_index = (5 * doy + 2) // 153
    return yoe + era * 400 + (1 if month_index >= 10 else 0)


def _parse_value(value: str) -> tuple[int, int, str] | None:
    match = RANGE.match(value)
    if match:
        return int(match[1]), int(match[2]), "rule:created-range"
    match = ISO.match(value)
    if match:
        month, day = match[2], match[3]
        if month and not 1 <= int(month) <= 12:
            return None
        if day and not 1 <= int(day) <= 31:
            return None
        return int(match[1]), int(match[1]), "rule:iso-date"
    return None


def time_span(search: dict, retrieved_year: int) -> tuple[dict | None, str | None, str | None]:
    """Return (span, producer, reason). `span` is None when `reason` is set.

    Reasons: `absent`, `unknown-format:<field>`, `begin-after-end`,
    `after-retrieval`.
    """
    begin_s, end_s = search.get("dateMin"), search.get("dateMax")
    if isinstance(begin_s, int | float) or isinstance(end_s, int | float):
        # One bound alone stands for both; the record names a single point.
        begin = year_of_seconds(begin_s if begin_s is not None else end_s)
        end = year_of_seconds(end_s if end_s is not None else begin_s)
        return _checked(begin, end, "dateMin/dateMax", "rule:dateMinMax-years", retrieved_year)

    for field in STRING_FIELDS:
        values = [v for v in search.get(field) or [] if isinstance(v, str) and v.strip()]
        if not values:
            continue
        parsed = [_parse_value(v) for v in values]
        if any(p is None for p in parsed):
            return None, None, f"unknown-format:{field}"
        begin = min(p[0] for p in parsed)
        end = max(p[1] for p in parsed)
        producer = "rule:created-range" if any(p[2] == "rule:created-range" for p in parsed) else "rule:iso-date"
        return _checked(begin, end, field, producer, retrieved_year)
    return None, None, "absent"


def _checked(
    begin: int, end: int, source_field: str, producer: str, retrieved_year: int
) -> tuple[dict | None, str | None, str | None]:
    if begin > end:
        return None, None, "begin-after-end"
    if end > retrieved_year:
        return None, None, "after-retrieval"
    span = {"kp:begin": begin, "kp:end": end, "kp:origin": "institution", "kp:sourceField": source_field}
    return span, producer, None
