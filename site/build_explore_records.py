"""Append optional Explore leaf records to a static site export.

After build_site_data.py, run with --graph and --out for the same sample.
Dated placements already have full records in the bins. The other records
are exported per collection without changing the aggregate counts. A graph
with object types also gets one lazily loaded membership row per object.
For an S2 graph, --full-open-stats accepts the OPEN sampler's stats.json
alongside its S2.jsonl and adds full OPEN counts by provider.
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
from scripts.sample import OPEN_RIGHTS, S2_N, is_open, text

FOLDER = "explore-records"
TYPE_FOLDER = "object-types"


def _publish_shard(out: Path, folder: str, content: dict) -> str:
    payload = canonical_json(content)
    relative = f"{folder}/{sha256_text(payload)}.json"
    path = out / relative
    if not path.exists() or path.read_bytes() != payload.encode("utf-8"):
        write_atomic(path, payload)
    return relative


def _check_dated_types(out: Path, type_rows: list[list]) -> None:
    """Refuse membership pointers that would open stale bin files."""
    expected: dict[str, dict[str, tuple]] = defaultdict(dict)
    for row in type_rows:
        uid, _, _, bid = row[:4]
        if bid is not None:
            edm, dc = row[8:10]
            expected[bid][uid] = edm, dc
    for bid, labels in expected.items():
        details = json.loads((out / "bins" / f"{bid}.json").read_bytes())["records"]
        actual = {
            row["id"]: (row.get("edmType"), row.get("dcTypes", [])) for row in details
        }
        if len(details) != len(actual) or actual != labels:
            raise site.Refused(
                f"{bid}: object type rows disagree with bin details; rebuild bins first"
            )


def _full_open_counts(
    stats_path: Path, record_providers: dict[str, str], providers: dict[str, dict]
) -> dict[str, int]:
    """Require the OPEN snapshot and the matching S2 records before adding totals."""
    stats = json.loads(stats_path.read_bytes())
    if stats.get("selected_rights", stats.get("open_rights")) != sorted(OPEN_RIGHTS):
        raise site.Refused(f"{stats_path}: expected stats from the OPEN sampler")

    totals: dict[str, int] = {}
    for name, row in stats["providers"].items():
        count, total = row["open"], row["records"]
        if (
            type(count) is not int
            or type(total) is not int
            or not 0 <= count <= total < 2**53
        ):
            raise site.Refused(f"{stats_path}: invalid OPEN count for {name}")
        if count:
            totals[name] = count
    corpus = sum(totals.values())
    if corpus != stats["open_records"] or corpus != stats["stages"]["S3"]:
        raise site.Refused(f"{stats_path}: provider OPEN counts disagree with corpus total")

    sample_counts = {row["name"]: row["records"] for row in providers.values()}
    expected_counts = {name: min(S2_N, count) for name, count in totals.items()}
    if (
        len(sample_counts) != len(providers)
        or sample_counts != expected_counts
        or stats["stages"]["S2"] != len(record_providers)
        or sum(sample_counts.values()) != len(record_providers)
    ):
        raise site.Refused(f"{stats_path}: S2 provider counts do not match bins.json")

    sample_path = stats_path.with_name("S2.jsonl")
    remaining = record_providers.copy()
    counts: Counter[str] = Counter()
    with sample_path.open(encoding="utf-8") as sample:
        for line in sample:
            record = json.loads(line)
            content = record["content"]
            uid = record["kp_id"]
            name = (
                text(content.get("dataProvider"))
                or record.get("institution_id")
                or "unknown"
            )
            if remaining.pop(uid, None) != name or not is_open(
                content.get("edmRights"), OPEN_RIGHTS
            ):
                raise site.Refused(
                    f"{sample_path}: graph does not match OPEN S2 record {uid}"
                )
            counts[name] += 1
    if remaining or counts != sample_counts:
        raise site.Refused(f"{sample_path}: graph does not match OPEN S2 records")
    return {slug: totals[row["name"]] for slug, row in providers.items()}


def build(graph: Path, out: Path, full_open_stats: Path | None = None) -> dict[str, int]:
    """Validate against the index before publishing the optional provider pointers."""
    index_path = out / "bins.json"
    index = json.loads(index_path.read_bytes())
    meta = index["meta"]
    files = site.input_files(graph)
    places, _, models, _ = site.load_context(files)
    composition = dict.fromkeys(("placeDate", "dateOnly", "placeOnly", "neither"), 0)
    placed_without_date: Counter[tuple] = Counter()
    date_counts: Counter[tuple] = Counter()
    dated_cells: Counter[tuple] = Counter()
    provider_indices = {slug: i for i, slug in enumerate(meta["providerOrder"])}
    type_rows = []
    has_types = False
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
        provider_index = provider_indices[provider]
        span = node.get("kp:timeSpan") or {}
        year = span.get("kp:begin")
        type_fields = site.object_type_fields(node)
        has_types |= bool(type_fields)
        stmt = site.placed_by(node, places)
        place = origin_index = role_index = bid = proposal_place = None
        verified = 0
        placement = None
        if stmt is not None:
            origin, link = site.placement_origin(node, stmt, places[stmt["kp:object"]])
            slot = site.origin_slot(node, origin)
            place = site.key_of(stmt["kp:object"])
            role = stmt["kp:predicate"]
            origin_index, role_index = site.ORIGINS.index(slot), site.ROLES.index(role)
            verified = int(bool(stmt.get("kp:humanVerified")))
            if year is not None:
                width = meta["binYears"]
                bid = site.bin_id(place, (year // width) * width)
                dated_cells[
                    bid, origin_index, role_index, provider_index, year, verified
                ] += 1
                if proposal := site.finer_proposal(node, places, stmt):
                    proposal_place = site.key_of(proposal["kp:object"])
            else:
                placement = site.placement_detail(
                    stmt, place, origin, slot, link, models
                )
        # Version 1: ID, provider index, year, bin, place, origin index, role index,
        # verification flag, EDM type, institution terms, finer proposed place.
        type_rows.append(
            [
                uid,
                provider_index,
                year,
                bid,
                place,
                origin_index,
                role_index,
                verified,
                type_fields.get("edmType"),
                type_fields.get("dcTypes", []),
                proposal_place,
            ]
        )
        if stmt is not None and year is not None:
            composition["placeDate"] += 1
            continue
        if stmt is not None:
            composition["placeOnly"] += 1
            placed_without_date[place, provider, origin_index, role_index] += 1
        else:
            composition["neither" if year is None else "dateOnly"] += 1
            date_counts[provider, year] += 1
        records[provider].append(
            {
                "id": uid,
                "title": node.get("schema:name"),
                **type_fields,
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

    providers = meta["providers"]
    if full_open_stats is not None:
        record_providers = {
            row[0]: providers[meta["providerOrder"][row[1]]]["name"] for row in type_rows
        }
        counts = _full_open_counts(full_open_stats, record_providers, providers)
        for slug, row in providers.items():
            row["fullOpenRecords"] = counts[slug]
    else:
        for row in providers.values():
            row.pop("fullOpenRecords", None)

    if has_types:
        expected_cells = Counter(
            {
                (row["id"], *cell[:-1]): cell[-1]
                for row in index["bins"]
                for cell in row["cells"]
            }
        )
        if dated_cells != expected_cells:
            raise site.Refused(
                "Object type memberships do not match the dated cells in bins.json"
            )
        _check_dated_types(out, type_rows)
        meta["objectTypes"] = _publish_shard(
            out,
            TYPE_FOLDER,
            {"version": 1, "rows": sorted(type_rows, key=lambda row: row[0])},
        )
    else:
        meta.pop("objectTypes", None)
    meta["exploreRecords"] = {
        provider: _publish_shard(
            out, FOLDER, {"records": sorted(rows, key=lambda row: row["id"])}
        )
        for provider, rows in sorted(records.items())
    }
    write_atomic(index_path, canonical_json(index))
    return composition


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=site.DEFAULT_OUT)
    parser.add_argument(
        "--full-open-stats",
        type=Path,
        help="OPEN sampler stats.json beside the S2.jsonl used for this graph",
    )
    args = parser.parse_args(argv)
    try:
        composition = build(args.graph, args.out, args.full_open_stats)
    except (site.Refused, AttributeError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(f"Explore record composition: {composition}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
