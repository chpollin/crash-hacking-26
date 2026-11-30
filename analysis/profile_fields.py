# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Profile every field of the harvested OPEN search documents, per provider and across the holding.

Reads data/open/<provider>.jsonl.gz as written by scripts/harvest_open.py and writes
data/analysis/field_profile.json (full profile) and data/analysis/field_profile.md (tables for knowledge/data.md).

For each field it counts presence, fill (a value that is not null, not an empty string and not an empty list),
value types, list lengths, the most frequent values and, for date fields, the shape of the values
(digits replaced by 9, letter runs by "a"), so that formats can be read without reading every value.
dateMin and dateMax are integers; they are decoded as Unix epoch seconds in UTC (convention checked in
knowledge/api.md) and compared with the human-readable date fields.

Design decisions:
- Free text (title, description, alternative, titleSort) is profiled by length only, and URL fields by host,
  because counting their distinct values would hold the whole holding in memory without telling anything.
- Distinct-value counters are capped per field; a capped counter is flagged so its distinct count reads as a floor.
- A file the harvest is still writing ends in a truncated gzip stream. Its readable lines are profiled and the
  provider is marked partial instead of failing the run; the manifest, once written, says which providers are final.

Single-file script regime (standard library only). Usage:
    python analysis/profile_fields.py [--open-dir data/open] [--out-dir data/analysis]
"""

import argparse
import gzip
import json
import re
import statistics
import sys
import zlib
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

TEXT_FIELDS = frozenset({"title", "titleSort", "description", "alternative"})
URL_FIELDS = frozenset(
    {
        "isShownAt",
        "isShownBy",
        "previewImage",
        "object",
        "fullViewMetadata",
        "edmRights",
        "iiifManifest",
    }
)
ID_FIELDS = frozenset({"id", "kp_id", "identifier", "_retrieved"})
DATE_TEXT_FIELDS = ("created", "date", "temporal", "issued")
PLACE_FIELDS = ("spatial", "coverage")
EPOCH_FIELDS = ("dateMin", "dateMax")
DISTINCT_CAP = 200_000
TOP = 15
# a dateMin before this year or a span above this many years is listed for inspection, not dropped
SUSPECT_BEFORE = 1000
SUSPECT_SPAN = 500
YEAR_RE = re.compile(r"(?<!\d)(-?\d{3,4})(?!\d)")


def civil_from_epoch(seconds: int) -> tuple[int, int, int, int]:
    """Decode Unix epoch seconds to (year, month, day, seconds of day) in the proleptic Gregorian calendar.

    datetime covers only years 1 to 9999, and the holding has dates before the common era, so this uses
    the days-to-civil algorithm by H. Hinnant (public domain), with astronomical years (0 = 1 BCE).
    """
    days, second_of_day = divmod(seconds, 86400)
    days += 719468
    era = days // 146097
    doe = days - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + 3 if mp < 10 else mp - 9
    year = yoe + era * 400 + (month <= 2)
    return year, month, day, second_of_day


def shape(value: str) -> str:
    """Reduce a value to its format: digits to 9, letter runs to a, whitespace runs to one space."""
    out = re.sub(r"\d", "9", value)
    out = re.sub(r"[^\W\d_]+", "a", out)
    return re.sub(r"\s+", " ", out).strip()


def is_filled(value: object) -> bool:
    return value is not None and value != "" and value != []


def years_in(text: str) -> list[int]:
    return [int(y) for y in YEAR_RE.findall(text)]


def read_jsonl_gz(path: Path) -> tuple[list[dict], bool, list[dict]]:
    """Return the parsed lines, whether the stream ended cleanly, and per-line errors."""
    records, errors, complete = [], [], True
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for number, line in enumerate(fh, 1):
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    # the last line of a file still being written can be cut mid-record
                    errors.append(
                        {"file": path.name, "line": number, "error": str(exc)}
                    )
    except (EOFError, zlib.error, gzip.BadGzipFile) as exc:
        complete = False
        errors.append(
            {"file": path.name, "line": None, "error": f"truncated stream: {exc}"}
        )
    return records, complete, errors


class FieldStats:
    """Accumulates the profile of one field within one scope (a provider or the whole holding)."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.present = 0
        self.filled = 0
        self.types: Counter = Counter()
        self.list_lengths: Counter = Counter()
        self.values: Counter = Counter()
        self.capped = False
        self.shapes: Counter = Counter()
        self.shape_examples: dict[str, str] = {}
        self.lengths: list[int] = []
        self.examples: list = []

    def add(self, value: object) -> None:
        self.present += 1
        self.types[type(value).__name__] += 1
        if isinstance(value, list):
            self.list_lengths[min(len(value), 5)] += 1
        if not is_filled(value):
            return
        self.filled += 1
        items = value if isinstance(value, list) else [value]
        if len(self.examples) < 3:
            self.examples.append(value)
        for item in items:
            self._add_item(item)

    def _add_item(self, item: object) -> None:
        if self.name in TEXT_FIELDS:
            self.lengths.append(len(str(item)))
            return
        if self.name in ID_FIELDS:
            return
        key = (
            urlsplit(str(item)).netloc or str(item) if self.name in URL_FIELDS else item
        )
        if not isinstance(key, (str, int, float, bool)):
            key = json.dumps(key, ensure_ascii=False, sort_keys=True)
        if key in self.values or len(self.values) < DISTINCT_CAP:
            self.values[key] += 1
        else:
            self.capped = True
        if self.name in DATE_TEXT_FIELDS or self.name in PLACE_FIELDS:
            s = shape(str(item))
            self.shapes[s] += 1
            self.shape_examples.setdefault(s, str(item))

    def summary(self, records: int) -> dict:
        out = {
            "present": self.present,
            "filled": self.filled,
            "filled_pct": round(100 * self.filled / records, 1) if records else 0.0,
            "types": dict(self.types),
        }
        if self.list_lengths:
            out["list_lengths"] = {
                ("5+" if k == 5 else str(k)): v
                for k, v in sorted(self.list_lengths.items())
            }
        if self.lengths:
            out["length_median"] = statistics.median(self.lengths)
            out["length_max"] = max(self.lengths)
        if self.values:
            out["distinct"] = len(self.values)
            out["distinct_capped"] = self.capped
            out["top"] = [[v, c] for v, c in self.values.most_common(TOP)]
        if self.shapes:
            out["shapes"] = [
                [s, c, self.shape_examples[s]] for s, c in self.shapes.most_common(TOP)
            ]
        out["examples"] = self.examples
        return out


def _end_kind(rest: list[int]) -> str:
    """Classify where in its year a dateMax falls, to read the end convention off the data."""
    month, day, second = rest
    if (month, day, second) == (1, 1, 0):
        return "jan1_00:00"
    if (month, day) == (12, 31):
        return {0: "dec31_00:00", 86399: "dec31_23:59:59"}.get(second, "dec31_other")
    return "jan1_other" if (month, day) == (1, 1) else "other"


def _precision(lo_rest: list[int], years: int, hi_rest: list[int], same: bool) -> str:
    """Name the granularity a dateMin/dateMax pair expresses."""
    if same:
        return "day"
    if lo_rest == [1, 1, 0] and hi_rest == [12, 31, 0]:
        if years == 0:
            return "year"
        if years < 10:
            return "years<10"
        return "decade-century" if years <= 100 else "span>100y"
    return "sub-year range"


def _date_example(doc: dict, lo_year: int, hi_year: int) -> dict:
    fields = {f: doc.get(f) for f in DATE_TEXT_FIELDS if is_filled(doc.get(f))}
    return {
        "id": doc.get("id"),
        "provider": doc.get("dataProvider"),
        "years": [lo_year, hi_year],
        **fields,
    }


class DateStats:
    """Decodes dateMin/dateMax and relates them to the human-readable date fields of the same record."""

    def __init__(self) -> None:
        self.records = 0
        self.has_min = 0
        self.has_max = 0
        self.equal = 0
        self.max_jan1_midnight = 0
        self.min_jan1_midnight = 0
        self.inverted = 0
        self.max_ends: Counter = Counter()
        self.precision: Counter = Counter()
        self.suspect = 0
        self.suspect_examples: list[dict] = []
        self.centuries: Counter = Counter()
        self.min_year: int | None = None
        self.max_year: int | None = None
        self.sources: Counter = Counter()
        self.text_years = 0
        self.text_agree = 0
        self.disagree_examples: list[dict] = []

    def add(self, doc: dict) -> None:
        self.records += 1
        lo, hi = doc.get("dateMin"), doc.get("dateMax")
        present = tuple(f for f in DATE_TEXT_FIELDS if is_filled(doc.get(f)))
        self.sources[("dateMin" if isinstance(lo, int) else "-", *present)] += 1
        if not isinstance(lo, int):
            return
        self.has_min += 1
        lo_year, *lo_rest = civil_from_epoch(lo)
        self.min_jan1_midnight += lo_rest == [1, 1, 0]
        self.centuries[(lo_year // 100) * 100] += 1
        self.min_year = (
            lo_year if self.min_year is None else min(self.min_year, lo_year)
        )
        if isinstance(hi, int):
            self.has_max += 1
            hi_year, *hi_rest = civil_from_epoch(hi)
            self.equal += lo == hi
            self.inverted += hi < lo
            self.max_jan1_midnight += hi_rest == [1, 1, 0]
            self.max_ends.update([_end_kind(hi_rest)])
            self.precision.update(
                [_precision(lo_rest, hi_year - lo_year, hi_rest, lo == hi)]
            )
            if lo_year < SUSPECT_BEFORE or hi < lo or hi_year - lo_year > SUSPECT_SPAN:
                self.suspect += 1
                if len(self.suspect_examples) < 10:
                    self.suspect_examples.append(_date_example(doc, lo_year, hi_year))
            self.max_year = (
                hi_year if self.max_year is None else max(self.max_year, hi_year)
            )
        self._compare_text(doc, lo_year)

    def _compare_text(self, doc: dict, lo_year: int) -> None:
        text = " ".join(str(v) for f in DATE_TEXT_FIELDS for v in (doc.get(f) or []))
        years = years_in(text)
        if not years:
            return
        self.text_years += 1
        if lo_year == min(years):
            self.text_agree += 1
        elif len(self.disagree_examples) < 10:
            self.disagree_examples.append(
                {
                    "id": doc.get("id"),
                    "text": text,
                    "dateMin_year": lo_year,
                    "dateMax": doc.get("dateMax"),
                }
            )

    def summary(self) -> dict:
        n = self.has_min or 1
        return {
            "records": self.records,
            "with_dateMin": self.has_min,
            "with_dateMax": self.has_max,
            "dateMin_equals_dateMax": self.equal,
            "dateMax_before_dateMin": self.inverted,
            "dateMin_on_jan1_midnight_pct": round(100 * self.min_jan1_midnight / n, 1),
            "dateMax_on_jan1_midnight_pct": round(
                100 * self.max_jan1_midnight / (self.has_max or 1), 1
            ),
            "dateMax_position": dict(self.max_ends),
            "precision": dict(self.precision.most_common()),
            "suspect": self.suspect,
            "suspect_examples": self.suspect_examples,
            "earliest_year": self.min_year,
            "latest_year": self.max_year,
            "centuries_of_dateMin": {
                str(k): v for k, v in sorted(self.centuries.items())
            },
            "with_year_in_text_fields": self.text_years,
            "text_min_year_equals_dateMin_year": self.text_agree,
            "date_source_combinations": [
                [" + ".join(k), v] for k, v in self.sources.most_common(TOP)
            ],
            "disagree_examples": self.disagree_examples,
        }


def _profile_scope(
    docs: list[dict], fields: dict[str, FieldStats], dates: DateStats
) -> None:
    for doc in docs:
        for name, value in doc.items():
            if name not in fields:
                fields[name] = FieldStats(name)
            fields[name].add(value)
        dates.add(doc)


def _place_summary(docs: list[dict]) -> dict:
    """How many records carry a place field, and how much text the others offer for extraction."""
    with_place = without_place_with_description = without_place_title_only = 0
    for doc in docs:
        if any(is_filled(doc.get(f)) for f in PLACE_FIELDS):
            with_place += 1
        elif is_filled(doc.get("description")):
            without_place_with_description += 1
        else:
            without_place_title_only += 1
    return {
        "with_spatial_or_coverage": with_place,
        "without_place_with_description": without_place_with_description,
        "without_place_title_only": without_place_title_only,
    }


def _load_manifest(open_dir: Path) -> dict[str, dict]:
    path = open_dir / "manifest.json"
    if not path.exists():
        return {}
    manifest = json.loads(path.read_text(encoding="utf-8"))
    return {entry["file"]: entry for entry in manifest.get("providers", [])}


def build(open_dir: Path) -> tuple[dict, list[dict]]:
    manifest = _load_manifest(open_dir)
    files = sorted(open_dir.glob("*.jsonl.gz"))
    if not files:
        sys.exit(f"no harvest files in {open_dir}; run scripts/harvest_open.py first")
    all_fields: dict[str, FieldStats] = {}
    all_dates = DateStats()
    seen_ids: set[str] = set()
    duplicate_ids = 0
    providers, errors = [], []
    place_total: Counter = Counter()
    for path in files:
        docs, complete, file_errors = read_jsonl_gz(path)
        errors.extend(file_errors)
        fields: dict[str, FieldStats] = {}
        dates = DateStats()
        _profile_scope(docs, fields, dates)
        _profile_scope(docs, all_fields, all_dates)
        for doc in docs:
            duplicate_ids += doc.get("id") in seen_ids
            seen_ids.add(doc.get("id"))
        place = _place_summary(docs)
        place_total.update(place)
        entry = manifest.get(path.name)
        providers.append(
            {
                "file": path.name,
                "provider": docs[0].get("dataProvider") if docs else None,
                "records": len(docs),
                "stream_complete": complete,
                "manifest_unique": entry["unique"] if entry else None,
                "final": bool(entry) and complete and entry["unique"] == len(docs),
                "fields": {
                    name: stats.summary(len(docs))
                    for name, stats in sorted(fields.items())
                },
                "dates": dates.summary(),
                "place": place,
            }
        )
    total = sum(p["records"] for p in providers)
    profile = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": str(open_dir),
        "providers_read": len(providers),
        "providers_final": sum(p["final"] for p in providers),
        "records": total,
        "duplicate_ids_across_files": duplicate_ids,
        "fields": {
            name: stats.summary(total) for name, stats in sorted(all_fields.items())
        },
        "dates": all_dates.summary(),
        "place": dict(place_total),
        "providers": providers,
    }
    return profile, errors


def _pct(stats: dict, field: str) -> str:
    return f"{stats['fields'].get(field, {}).get('filled_pct', 0.0):.0f}"


def render_markdown(profile: dict) -> str:
    lines = [
        f"# Field profile, generated {profile['generated']}",
        "",
        f"{profile['records']} records from {profile['providers_read']} provider files, {profile['providers_final']} confirmed final by the manifest. Produced by `analysis/profile_fields.py`.",
        "",
        "## Fill rate per field, whole holding read",
        "",
        "| Field | filled % | distinct | top values |",
        "|---|---|---|---|",
    ]
    for name, s in profile["fields"].items():
        distinct = f"{s.get('distinct', '')}{'+' if s.get('distinct_capped') else ''}"
        top = "; ".join(
            f"{str(v)[:40]} ({c})" for v, c in s.get("top", [])[:3]
        ).replace("|", "/")
        lines.append(f"| `{name}` | {s['filled_pct']} | {distinct} | {top} |")
    date_cols = ("dateMin", *DATE_TEXT_FIELDS, *PLACE_FIELDS, "description")
    lines += [
        "",
        "## Date and place fields per provider (filled %)",
        "",
        "| Provider | records | final | " + " | ".join(date_cols) + " |",
        "|---" * (len(date_cols) + 3) + "|",
    ]
    for p in sorted(profile["providers"], key=lambda p: -p["records"]):
        d = p["dates"]
        cells = [f"{100 * d['with_dateMin'] / (p['records'] or 1):.0f}"] + [
            _pct(p, f) for f in (*DATE_TEXT_FIELDS, *PLACE_FIELDS, "description")
        ]
        lines.append(
            f"| {p['provider']} | {p['records']} | {'yes' if p['final'] else 'no'} | "
            + " | ".join(cells)
            + " |"
        )
    lines += ["", "## Value shapes of date and place fields, whole holding read", ""]
    for name in (*DATE_TEXT_FIELDS, *PLACE_FIELDS):
        s = profile["fields"].get(name, {})
        if not s.get("shapes"):
            continue
        lines += [f"### `{name}`", "", "| shape | count | example |", "|---|---|---|"]
        lines += [
            f"| `{sh}` | {c} | {str(ex)[:60].replace('|', '/')} |"
            for sh, c, ex in s["shapes"][:10]
        ]
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--open-dir", type=Path, default=Path("data/open"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/analysis"))
    args = parser.parse_args(argv)
    profile, errors = build(args.open_dir)
    profile["errors"] = errors
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "field_profile.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )
    (args.out_dir / "field_profile.md").write_text(
        render_markdown(profile), encoding="utf-8"
    )
    print(
        f"{profile['records']} records, {profile['providers_read']} files, {profile['providers_final']} final, {len(errors)} errors"
    )
    for err in errors:
        print(f"  {err['file']} line {err['line']}: {err['error']}")
    return 0 if all(p["final"] for p in profile["providers"]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
