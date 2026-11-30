"""Append optional Explore leaf records to a static site export.

After build_site_data.py, run with --graph and --out for the same sample.
Dated placements already have full records in the bins. The other records
are exported per collection without changing the aggregate counts.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import build_site_data as site

sys.path.insert(0, str(site.REPO))
from pipeline._common import canonical_json, sha256_text, write_atomic

FOLDER = "explore-records"


def build(graph: Path, out: Path) -> dict[str, int]:
    """Validate against the index before publishing the optional provider pointers."""
    index_path = out / "bins.json"
    index = json.loads(index_path.read_bytes())
    meta = index["meta"]
    files = site.input_files(graph)
    places, _, models, _ = site.load_context(files)
    composition = dict.fromkeys(("placeDate", "dateOnly", "placeOnly", "neither"), 0)
    placed_without_date: Counter[tuple] = Counter()
    date_counts: Counter[tuple] = Counter()
    records: dict[str, list[dict]] = defaultdict(list)
    seen: set[str] = set()
    for node in site.nodes(files):
        if "schema:CreativeWork" not in site.types(node):
            continue
        site.check_source(node)
        uid = node["schema:identifier"]
        if uid in seen:
            raise site.Refused(f"{uid}: duplicate graph record")
        seen.add(uid)
        provider = node["schema:provider"].removeprefix("kp:collection/") or "unknown"
        span = node.get("kp:timeSpan") or {}
        year = span.get("kp:begin")
        stmt = site.placed_by(node, places)
        if stmt is not None and year is not None:
            composition["placeDate"] += 1
            continue
        placement = None
        if stmt is not None:
            composition["placeOnly"] += 1
            origin, link = site.placement_origin(node, stmt, places[stmt["kp:object"]])
            slot = site.origin_slot(node, origin)
            place = site.key_of(stmt["kp:object"])
            role = stmt["kp:predicate"]
            placement = site.placement_detail(stmt, place, origin, slot, link, models)
            placed_without_date[
                place, provider, site.ORIGINS.index(slot), site.ROLES.index(role)
            ] += 1
        else:
            composition["neither" if year is None else "dateOnly"] += 1
            date_counts[provider, year] += 1
        records[provider].append(
            {
                "id": uid,
                "title": node.get("schema:name"),
                "provider": provider,
                "url": node["schema:url"],
                "kp": site.KP_OBJECT + uid,
                "y": year,
                "timeOriginal": span.get("kp:original"),
                "placement": placement,
            }
        )

    if composition != meta["composition"] or len(seen) != meta["records"]:
        raise site.Refused("Graph record composition does not match bins.json")
    expected_dates: Counter[tuple] = Counter()
    for provider, counts in meta["unplacedBy"].items():
        years = counts["years"]
        expected_dates.update({(provider, int(year)): n for year, n in years.items()})
        expected_dates[provider, None] = (
            counts["n"] - counts["placeOnly"] - sum(years.values())
        )
    expected_places = Counter(
        {
            (row["place"], provider, origin, role): n
            for row in meta["placeOnlyPlaces"]
            for provider, origin, role, n in row["cells"]
        }
    )
    if date_counts != expected_dates or placed_without_date != expected_places:
        raise site.Refused(
            "Graph clusters do not match the collection, date and place counts in bins.json"
        )

    pointers = {}
    for provider, rows in sorted(records.items()):
        payload = canonical_json({"records": sorted(rows, key=lambda row: row["id"])})
        relative = f"{FOLDER}/{sha256_text(payload)}.json"
        path = out / relative
        if not path.exists() or path.read_bytes() != payload.encode("utf-8"):
            write_atomic(path, payload)
        pointers[provider] = relative
    meta["exploreRecords"] = pointers
    write_atomic(index_path, canonical_json(index))
    return composition


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=site.DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        composition = build(args.graph, args.out)
    except (site.Refused, KeyError, OSError, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(f"Explore record composition: {composition}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
