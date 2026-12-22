# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Profile the records without a derived time span and the routes by which they could get one (lane DATA-04).

Reads the export form of a sample stage (data/samples/<stage>) and Kulturpool's dateMin from the search documents
(data/open/). Writes data/analysis/undated_<stage>.json and .md.

Every record without dateMin falls into one group, decided by its date fields (created, date, issued, temporal and
date-like coverage, classed by analysis/eda.py):
- "date not derived": a field holds a parseable date Kulturpool did not turn into dateMin (MAK coverage, "18.
  Dezember 1905", "um 1633/34");
- "period name only": the only date value is a period name ("Hallstattzeit", "Nachkriegszeit"), a PeriodO candidate;
- "placeholder only": the institution states that no date exists ("[ohne Jahresangabe]", "undatiert");
- "no date field".
The last three are the truly undated records. For them the script counts which metadata they carry and which
routes to a date exist, each counted on its own, so one record can have several routes:
- a year or century in the title, or in the description;
- creator life or activity dates delivered in the record (EDM biographicalInformation such as "Laibach 1745 - 1800
  Wien", or "(1858-1910)" in a creator label), a coarse span only;
- a creator entity with an authority id (GND, ULAN, VIAF, Wikidata, ARCHE), whose life dates a lookup could add;
- dated siblings: other records of the same provider and the same isPartOf value whose dateMin spans at most
  SIBLING_SPAN years, so the group is narrow enough to suggest a period;
- a year inside the inventory number ("Foto2013/171/96"), which mostly dates the acquisition, not the creation.

Design decisions:
- Two passes over the stage: the first collects the dateMin range of every (provider, isPartOf) group, the second
  profiles the records without dateMin. Group statistics stay in memory, records do not.
- Routes are counted, not applied. Which of them a time statement may use, and with which origin, is a decision
  for the human operator (data.md, Time).

Script pipeline regime (imports analysis/eda.py). Usage:
    python analysis/undated.py [--stage S3] [--samples data/samples] [--open-dir data/open]
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import eda

DATE_FIELDS = ("created", "date", "issued", "temporal", "coverage")
NO_DATE = frozenset({"placeholder", "empty", "other"})
YEAR = re.compile(r"(?<![\d/.-])(1[0-9]{3}|20[0-2][0-9])(?![\d])")
# in titles and descriptions a year may close a German day date ("25.02.1934", "29.X.1961"); inventory numbers
# keep the stricter YEAR, because there a dot or slash joins a year to a running number
TEXT_YEAR = re.compile(r"(?<![\d/-])(1[0-9]{3}|20[0-2][0-9])(?![\d])")
CENTURY = re.compile(r"\b\d{1,2}\.?\s*(Jh|Jahrh)", re.I)
LIFE_IN_LABEL = re.compile(
    r"\((?:[^()]*?)(1[0-9]{3})\s*[-\u2013]\s*(1[0-9]{3}|20[0-2][0-9])[^()]*\)"
)
ABSENCE = re.compile(r"unbekannt|ohne Datum|o\.\s?D\.|undatiert|nicht datiert", re.I)
TAXON_AUTHOR = re.compile(
    r"\(?[A-Z][\w.'-]*(?:\s(?:&|et|ex|in)\s[A-Z][\w.'-]*)*\)?\s*,\s*(?:1[5-9]\d\d|20[0-2]\d)\)?"
)
SIBLING_SPAN = 50
SIBLING_MIN = 3
GROUPS = ("date not derived", "period name only", "placeholder only", "no date field")
ROUTES = (
    "year or century in title",
    "year or century in description",
    "creator life dates in the record",
    "creator with authority id",
    "dated series siblings",
    "year in inventory number",
)
CARRIED = (
    "title",
    "dcType",
    "creator",
    "isPartOf",
    "description",
    "subject",
    "identifier",
    "spatial",
    "medium",
)


def date_group(cho: dict) -> str:
    classes = []
    for field in DATE_FIELDS:
        for label, entity in eda.values_of(cho.get(field) or []):
            if field == "coverage":
                if entity is not None and entity.get("type") == "TimeSpan":
                    classes.append("year")
                    continue
                if eda.classify_date(label) not in eda.COVERAGE_DATES:
                    continue  # a place in coverage
            # notes such as "(Aufnahmedatum, unbekannt)" or "ohne Datumsangabe" state absence, not a period
            classes.append(
                "placeholder"
                if ABSENCE.search(label) and not YEAR.search(label)
                else eda.classify_date(label)
            )
    if not classes:
        return "no date field"
    if any(c not in NO_DATE and c != "period-name" for c in classes):
        return "date not derived"
    if "period-name" in classes:
        return "period name only"
    return "placeholder only"


def has_year_or_century(text: str, specimen: bool = False) -> bool:
    # the year of a taxon's first description ("Phalium glaucum (Linnaeus, 1758)") dates no object
    if specimen:
        text = TAXON_AUTHOR.sub("", text)
    return bool(TEXT_YEAR.search(text) or CENTURY.search(text))


def creator_life(cho: dict) -> tuple[bool, bool]:
    """(life or activity dates delivered in the record, creator entity with an authority id)."""
    life = authority = False
    for label, entity in eda.values_of(cho.get("creator") or []):
        if LIFE_IN_LABEL.search(label):
            life = True
        if entity is None:
            continue
        bio = " ".join(
            eda.plain(b) for b in (entity.get("biographicalInformation") or [])
        )
        if YEAR.search(bio):
            life = True
        if eda.vocabularies(list(eda.uris_in(entity))) & {
            "GND",
            "ULAN",
            "VIAF",
            "Wikidata",
            "ARCHE",
        }:
            authority = True
    return life, authority


def inventory_year(cho: dict) -> bool:
    for label, _ in eda.values_of(cho.get("identifier") or []):
        if label.startswith(("http://", "https://", "urn:")):
            continue
        if YEAR.search(label):
            return True
    return False


def part_keys(provider: str, cho: dict) -> list[tuple[str, str]]:
    return [
        (provider, label)
        for label, _ in eda.values_of(cho.get("isPartOf") or [])
        if label
    ]


class Undated:
    def __init__(self, spans: dict[str, tuple[int, int]]) -> None:
        self.spans = spans
        self.groups: dict[tuple[str, str], list] = defaultdict(
            lambda: [0, None, None]
        )  # dated count, min, max year
        self.group_size: Counter = Counter()
        self.records: Counter = Counter()
        self.no_datemin: dict[str, Counter] = defaultdict(Counter)
        self.carried: dict[str, Counter] = defaultdict(Counter)
        self.routes: dict[str, Counter] = defaultdict(Counter)
        self.examples: dict[str, list] = defaultdict(list)

    def collect(self, line: dict) -> None:
        agg = line["content"]
        provider = eda.plain(agg.get("dataProvider")) or "unknown"
        cho = agg.get("aggregatedCHO") or {}
        span = self.spans.get(line["kp_id"])
        for key in part_keys(provider, cho):
            self.group_size[key] += 1
            if span:
                g = self.groups[key]
                lo, hi = eda.civil_year(span[0]), eda.civil_year(span[1])
                g[0] += 1
                g[1] = lo if g[1] is None else min(g[1], lo)
                g[2] = hi if g[2] is None else max(g[2], hi)

    def narrow_group(self, key: tuple[str, str]) -> bool:
        g = self.groups.get(key)
        return bool(g and g[0] >= SIBLING_MIN and g[2] - g[1] <= SIBLING_SPAN)

    def profile(self, line: dict) -> None:
        agg = line["content"]
        provider = eda.plain(agg.get("dataProvider")) or "unknown"
        cho = agg.get("aggregatedCHO") or {}
        self.records[provider] += 1
        if line["kp_id"] in self.spans:
            return
        group = date_group(cho)
        self.no_datemin[provider][group] += 1
        self._example(provider, group, cho)
        if group == "date not derived":
            return
        for field in CARRIED:
            self.carried[provider][field] += bool(cho.get(field))
        title = " ".join(lab for lab, _ in eda.values_of(cho.get("title") or []))
        description = " ".join(
            lab for lab, _ in eda.values_of(cho.get("description") or [])
        )
        life, authority = creator_life(cho)
        specimen = (
            "specimen"
            in " ".join(eda.plain(v) for v in (cho.get("dcType") or [])).lower()
        )
        found = {
            "year or century in title": has_year_or_century(title, specimen),
            "year or century in description": has_year_or_century(
                description, specimen
            ),
            "creator life dates in the record": life,
            "creator with authority id": authority,
            "dated series siblings": any(
                self.narrow_group(k) for k in part_keys(provider, cho)
            ),
            "year in inventory number": inventory_year(cho),
        }
        for route, ok in found.items():
            self.routes[provider][route] += ok
        self.routes[provider]["any route"] += any(found.values())
        self.routes[provider]["any route except inventory number"] += any(
            v for k, v in found.items() if k != "year in inventory number"
        )

    def _example(self, provider: str, group: str, cho: dict) -> None:
        key = f"{provider}|{group}"
        if len(self.examples[key]) >= 3:
            return
        fields = {
            f: [lab for lab, _ in eda.values_of(cho.get(f) or [])][:2]
            for f in ("title", *DATE_FIELDS, "identifier")
            if cho.get(f)
        }
        self.examples[key].append({k: [v[:90] for v in vs] for k, vs in fields.items()})


def summarise(u: Undated) -> dict:
    providers = sorted(u.no_datemin, key=lambda p: -sum(u.no_datemin[p].values()))
    total = Counter()
    routes = Counter()
    carried = Counter()
    for p in providers:
        total.update(u.no_datemin[p])
        routes.update(u.routes[p])
        carried.update(u.carried[p])
    truly = sum(total[g] for g in GROUPS[1:])
    return {
        "records": sum(u.records.values()),
        "no_datemin": sum(total.values()),
        "truly_undated": truly,
        "groups": dict(total),
        "routes": dict(routes),
        "carried": {k: carried[k] for k in CARRIED},
        "providers": providers,
        "per_provider": {
            p: {
                "records": u.records[p],
                "groups": dict(u.no_datemin[p]),
                "routes": dict(u.routes[p]),
                "carried": dict(u.carried[p]),
            }
            for p in providers
        },
        "examples": dict(u.examples),
        "sibling_rule": f"isPartOf group of the same provider with at least {SIBLING_MIN} dated records spanning at most {SIBLING_SPAN} years",
    }


def render_markdown(s: dict, stage: str, generated: str) -> str:
    lines = [
        f"# Undated records of {stage}, generated {generated}",
        "",
        f"Produced by `analysis/undated.py --stage {stage}`. {s['no_datemin']} of {s['records']} records have no dateMin, {s['truly_undated']} of them carry no parseable date in any field.",
        "",
        "## Groups of records without dateMin",
        "",
        "| Provider | records | without dateMin | " + " | ".join(GROUPS) + " |",
        "|---" * (len(GROUPS) + 3) + "|",
    ]
    for p in s["providers"]:
        d = s["per_provider"][p]
        lines.append(
            f"| {p} | {d['records']} | {sum(d['groups'].values())} | "
            + " | ".join(str(d["groups"].get(g, 0)) for g in GROUPS)
            + " |"
        )
    lines.append(
        "| all | "
        + f"{s['records']} | {s['no_datemin']} | "
        + " | ".join(str(s["groups"].get(g, 0)) for g in GROUPS)
        + " |"
    )
    lines += [
        "",
        "## Routes to a date for the truly undated records (each counted on its own)",
        "",
        "| Provider | truly undated | "
        + " | ".join(ROUTES)
        + " | any route | any route except inventory number |",
        "|---" * (len(ROUTES) + 4) + "|",
    ]
    for p in s["providers"]:
        d = s["per_provider"][p]
        tu = sum(d["groups"].get(g, 0) for g in GROUPS[1:])
        if not tu:
            continue
        lines.append(
            f"| {p} | {tu} | "
            + " | ".join(
                str(d["routes"].get(r, 0))
                for r in (*ROUTES, "any route", "any route except inventory number")
            )
            + " |"
        )
    lines.append(
        f"| all | {s['truly_undated']} | "
        + " | ".join(
            str(s["routes"].get(r, 0))
            for r in (*ROUTES, "any route", "any route except inventory number")
        )
        + " |"
    )
    lines += [
        "",
        "## Metadata the truly undated records carry",
        "",
        "| Provider | truly undated | " + " | ".join(CARRIED) + " |",
        "|---" * (len(CARRIED) + 2) + "|",
    ]
    for p in s["providers"]:
        d = s["per_provider"][p]
        tu = sum(d["groups"].get(g, 0) for g in GROUPS[1:])
        if tu:
            lines.append(
                f"| {p} | {tu} | "
                + " | ".join(str(d["carried"].get(c, 0)) for c in CARRIED)
                + " |"
            )
    lines.append(
        f"| all | {s['truly_undated']} | "
        + " | ".join(str(s["carried"][c]) for c in CARRIED)
        + " |"
    )
    lines += ["", f"Sibling rule: {s['sibling_rule']}.", "", "## Examples", ""]
    for key, exs in s["examples"].items():
        lines.append(f"- {key}: {json.dumps(exs[0], ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", default="S3")
    parser.add_argument("--samples", type=Path, default=Path("data/samples"))
    parser.add_argument("--open-dir", type=Path, default=Path("data/open"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/analysis"))
    args = parser.parse_args(argv)
    errors: list[dict] = []
    u = Undated(eda._load_spans(args.open_dir))
    # The second pass reports what cannot be read, so the first one only skips it.
    for line in eda._iter_stage(args.samples, args.stage, []):
        try:
            u.collect(line)
        except (KeyError, TypeError, AttributeError, ValueError):
            continue
    for line in eda._iter_stage(args.samples, args.stage, errors):
        try:
            u.profile(line)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            errors.append({"kp_id": line.get("kp_id"), "error": repr(exc)})
    generated = datetime.now(UTC).isoformat(timespec="seconds")
    summary = {
        "generated": generated,
        "stage": args.stage,
        **summarise(u),
        "errors": errors[:200],
        "error_count": len(errors),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / f"undated_{args.stage}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (args.out_dir / f"undated_{args.stage}.md").write_text(
        render_markdown(summary, args.stage, generated), encoding="utf-8"
    )
    print(
        f"{summary['records']} records, {summary['no_datemin']} without dateMin, {summary['truly_undated']} truly undated, {len(errors)} errors"
    )
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
