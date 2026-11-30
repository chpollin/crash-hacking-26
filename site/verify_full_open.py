"""Verify the frozen OPEN export against the local site and optionally mark its scope.

This script pipeline stage reads the dated nightly archive, the stage-7 graph,
and the Map/Cube and Explore export. It checks the complete ID-to-provider
mapping and publishes the full-OPEN coverage marker only after verification.

Run from the repository root with --archive, --graph, --out and optionally --mark.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from uuid import UUID

import build_site_data as site

sys.path.insert(0, str(site.REPO))
from pipeline._common import canonical_json, slugify, write_atomic
from scripts.sample import is_open, text


def _archive_ids(archive_path: Path) -> dict[str, str]:
    records: dict[str, str] = {}
    providers: dict[str, str] = {}
    with tarfile.open(archive_path, "r|gz") as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith(".jsonl"):
                continue
            with archive.extractfile(member) as lines:
                for line in lines:
                    row = json.loads(line)
                    content = row.get("content") or {}
                    if not is_open(content.get("edmRights")):
                        continue
                    uid = row["kp_id"]
                    if uid in records:
                        raise site.Refused(f"Archive repeats OPEN record {uid}")
                    provider = (
                        text(content.get("dataProvider"))
                        or row.get("institution_id")
                        or "unknown"
                    )
                    slug = slugify(provider)
                    if providers.setdefault(slug, provider) != provider:
                        raise site.Refused(
                            f"Archive has distinct providers that share the slug {slug}"
                        )
                    records[uid] = slug
    if not records:
        raise site.Refused("Archive has no OPEN records")
    return records


def _graph_ids(graph: Path) -> Iterator[tuple[str, str]]:
    for node in site.nodes(site.input_files(graph)):
        if "schema:CreativeWork" in site.types(node):
            yield (
                node["schema:identifier"],
                node["schema:provider"].removeprefix("kp:collection/"),
            )


def _leaf_ids(index: dict, out: Path) -> Iterator[tuple[str, str]]:
    counts: Counter[str] = Counter()
    for row in index["bins"]:
        details = json.loads((out / "bins" / f"{row['id']}.json").read_bytes())[
            "records"
        ]
        counts["placeDate"] += len(details)
        for detail in details:
            yield detail["id"], detail["provider"]
    for provider, pointer in index["meta"]["exploreRecords"].items():
        details = json.loads((out / pointer).read_bytes())["records"]
        for detail in details:
            if detail["provider"] != provider:
                raise site.Refused(
                    f"{pointer} has a record from another provider: {detail['id']}"
                )
            has_place = detail["placement"] is not None
            has_date = detail["y"] is not None
            if has_place and has_date:
                raise site.Refused(
                    f"{pointer} has a dated and placed record: {detail['id']}"
                )
            counts[
                "placeOnly" if has_place else "dateOnly" if has_date else "neither"
            ] += 1
            yield detail["id"], provider
    if counts != Counter(index["meta"]["composition"]):
        raise site.Refused(
            "Site record details have different composition counts than bins.json"
        )


def _match(
    expected: dict[str, str], rows: Iterable[tuple[str, str]], source: str
) -> None:
    remaining = expected.copy()
    absent = object()
    for uid, provider in rows:
        if remaining.pop(uid, absent) != provider:
            raise site.Refused(
                f"{source} has an unexpected ID, duplicate ID or provider mismatch: {uid}"
            )
    if remaining:
        raise site.Refused(
            f"{source} is missing {len(remaining)} IDs, starting with {next(iter(remaining))}"
        )


def _type_ids(rows: list[list], providers: list[str]) -> Iterator[tuple[str, str]]:
    for row in rows:
        uid, provider_index = row[:2]
        if type(provider_index) is not int or not 0 <= provider_index < len(providers):
            raise site.Refused(
                f"Site object types have an invalid provider index: {uid}"
            )
        yield uid, providers[provider_index]


def verify(archive: Path, graph: Path, out: Path, *, mark: bool = False) -> dict:
    """Audit all record IDs and provider assignments before updating the index."""
    path = out / "bins.json"
    original = path.read_bytes()
    index = json.loads(original)
    meta = index["meta"]
    providers = meta["providerOrder"]
    site_counts = {slug: value["records"] for slug, value in meta["providers"].items()}
    if len(providers) != len(site_counts) or set(providers) != site_counts.keys():
        raise site.Refused("Site provider order and provider counts disagree")
    expected = _archive_ids(archive)
    counts = dict(sorted(Counter(expected.values()).items()))
    if meta["records"] != len(expected) or site_counts != counts:
        raise site.Refused(
            f"Site counts do not match {len(expected)} OPEN records from {len(counts)} providers"
        )
    _match(expected, _graph_ids(graph), "Graph")
    _match(expected, _leaf_ids(index, out), "Site record details")
    type_rows = json.loads((out / meta["objectTypes"]).read_bytes())["rows"]
    _match(expected, _type_ids(type_rows, providers), "Site object types")
    fingerprint = hashlib.sha256(
        b"".join(sorted(UUID(uid).bytes for uid in expected))
    ).hexdigest()
    if mark:
        if path.read_bytes() != original:
            raise site.Refused(
                "Site index changed during verification. Verify again before writing the scope marker."
            )
        meta["coverageScope"] = "full-open"
        write_atomic(path, canonical_json(index))
    return {
        "records": len(expected),
        "providers": counts,
        "composition": meta["composition"],
        "sortedUuidBytesSha256": fingerprint,
        "marked": mark,
    }


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--mark",
        action="store_true",
        help="write the verified scope marker to bins.json",
    )
    args = parser.parse_args(argv)
    try:
        result = verify(args.archive, args.graph, args.out, mark=args.mark)
    except (
        site.Refused,
        OSError,
        tarfile.TarError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
    ) as exc:
        print(f"Refused full OPEN scope: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
