"""Audit S3 primary single-year spans and compare raw field supply across rights strata."""

import csv
import json
import re
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

from analysis.evidence_study import require
from scripts.sample import EXPORT, is_open, text

ROOT = Path("data/spacetime/S3")
PAIR = ("Wienbibliothek im Rathaus", "Wien Museum")


def raw_counts():
    groups = defaultdict(Counter)
    with tarfile.open(EXPORT, "r|gz") as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith(".jsonl"):
                continue
            for line in archive.extractfile(member):
                record = json.loads(line)
                c = record.get("content") or {}
                name = (
                    text(c.get("dataProvider"))
                    or record.get("institution_id")
                    or "unknown"
                )
                cho = c.get("aggregatedCHO") or {}
                created, spatial = bool(cho.get("created")), bool(cho.get("spatial"))
                group = groups[name, is_open(c.get("edmRights"))]
                group.update(
                    records=1,
                    created=created,
                    spatial=spatial,
                    both=created and spatial,
                )
    stats = json.loads(Path("data/samples/stats.json").read_text(encoding="utf-8"))
    require(
        sum(c["records"] for c in groups.values()) == stats["records"] == 2662452,
        "export",
    )
    for p, values in stats["providers"].items():
        require(groups.get((p, True), Counter())["records"] == values["open"], p)
        require(
            groups.get((p, False), Counter())["records"]
            == values["records"] - values["open"],
            p,
        )
    return [dict(provider=p, selected=s, **c) for (p, s), c in sorted(groups.items())]


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: int(v) if isinstance(v, bool) else v for k, v in row.items()}
            )


def stage(name):
    with (ROOT / f"{name}.jsonl").open("rb") as stream:
        for line in stream:
            yield json.loads(line)


def period(span):
    year = span.get("kp:begin")
    if year and year == span.get("kp:end") and 1800 <= year < 2020:
        return year // 10 * 10
    return 0


def decades():
    lookup = json.loads((ROOT / "resolution.json").read_text(encoding="utf-8"))
    times = {}
    for row in stage("timespans"):
        span = row["creation"] or {}
        require(row["id"] not in times, row["id"])
        times[row["id"]] = (
            period(span),
            span.get("kp:timeRole") or "missing",
            bool(re.fullmatch(r"\d{4}(?:-\d\d(?:-\d\d)?)?", span.get("kp:edtf") or "")),
        )
    require(len(times) == 770282, "times")
    groups = defaultdict(Counter)
    for row in stage("mentions"):
        decade, role, plain = times.pop(row["id"])
        places = [
            m
            for m in row["mentions"]
            if lookup.get(m["placeKey"] or "", {}).get("isPlace")
        ]
        other = [m for m in places if m["predicate"] != "kp:currentPlace"]
        groups[decade, row["provider"], role].update(
            plain=plain,
            plain_place=plain and bool(other),
            publication_place=any(
                m["predicate"] == "kp:publicationPlace" for m in other
            ),
            records=1,
            place=bool(other),
            including_current=bool(places),
            uri_geo=any(
                lookup[m["placeKey"]].get("hasGeo")
                and lookup[m["placeKey"]].get("via") == "institution-uri"
                for m in other
            ),
            geo=any(lookup[m["placeKey"]].get("hasGeo") for m in other),
            spatial=any(m["field"] == "spatial" for m in other),
        )
    require(not times, "missing mentions")
    return [
        dict(decade=d, provider=p, role=r, **c)
        for (d, p, r), c in sorted(groups.items())
    ]


def totals(rows, exclude=()):
    counts = Counter()
    for row in rows:
        if row["provider"] not in exclude:
            counts.update(
                {
                    k: v
                    for k, v in row.items()
                    if k not in ("decade", "provider", "role")
                }
            )
    return counts


def comparisons(rows):
    selected = [r for r in rows if r["decade"]]
    all_counts = totals(selected)
    require((all_counts["records"], all_counts["place"]) == (424665, 181443), "S3")
    result = []
    for decade in range(1800, 2020, 10):
        group = [r for r in selected if r["decade"] == decade]
        for label, c in [
            ("all", totals(group)),
            ("without pair", totals(group, PAIR)),
            (
                "without collecting",
                totals([r for r in group if r["role"] != "collecting"]),
            ),
            *(
                (f"without {p}", totals(group, (p,)))
                for p in sorted({r["provider"] for r in group})
            ),
        ]:
            result.append(dict(decade=decade, subset=label, **c))
    check = [(r["place"], r["records"]) for r in result if r["decade"] == 1900][:2]
    require(check == [(30784, 43993), (2068, 9746)], "1900")
    require(
        [
            (r["place"], r["records"])
            for r in result
            if r["decade"] == 2000 and r["subset"] in ("all", "without collecting")
        ]
        == [(222, 21121), (222, 244)],
        "2000",
    )
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    profiles = decades()
    write(out / "profiles.csv", profiles)
    write(out / "comparison.csv", comparisons(profiles))
    write(out / "export.csv", raw_counts())
