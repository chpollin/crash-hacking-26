"""Build optional, bounded copies of groups of existing detail shards."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

PACK_LIMIT = 256 * 1024
MEMBER_LIMIT = 24
PREFIX = b'{"bins":['
SUFFIX = b"]}"
PACK_FILE = re.compile(r"(?:index-)?[0-9a-f]{24}\.json")
HIDDEN_ORIGINS = frozenset({"llm-agent", "rule", "rule-text"})
HIDDEN_PROVIDER = "ooe-landes-kultur-gmbh"


def _default_visible(bin_row: dict, meta: dict) -> bool:
    return any(
        count > 0
        and meta["originOrder"][origin] not in HIDDEN_ORIGINS
        and meta["roleOrder"][role] != "publication"
        and meta["providerOrder"][provider] != HIDDEN_PROVIDER
        for origin, role, provider, _, _, count in bin_row["cells"]
    )


def _unit(place: str, places: dict) -> str:
    chain = [key for key in (place, *places[place]["within"]) if key in places]
    return next((key for key in chain if places[key]["granularity"] in ("country", "region")), chain[-1])


def _chunks(ids: list[str], shards: Path) -> Iterator[tuple[list[str], bytes]]:
    group = []
    buffered = len(PREFIX) + len(SUFFIX)
    for bid in sorted(ids):
        shard = (shards / f"{bid}.json").read_bytes()
        if len(shard) + len(PREFIX) + len(SUFFIX) > PACK_LIMIT:
            continue
        if buffered + len(shard) + bool(group) > PACK_LIMIT or len(group) == MEMBER_LIMIT:
            if len(group) > 1:
                yield _packed(group)
            group = []
            buffered = len(PREFIX) + len(SUFFIX)
        buffered += len(shard) + bool(group)
        group.append((bid, shard))
    if len(group) > 1:
        yield _packed(group)


def _packed(shards: list[tuple[str, bytes]]) -> tuple[list[str], bytes]:
    return [bid for bid, _ in shards], PREFIX + b",".join(body for _, body in shards) + SUFFIX


def write_detail_packs(out: Path, result: dict) -> str | None:
    """Write each shard to at most one optional pack. Keep standalone files for exact loading."""
    groups = defaultdict(list)
    for bin_row in result["bins"]:
        key = (_unit(bin_row["place"], result["places"]), _default_visible(bin_row, result["meta"]))
        groups[key].append(bin_row["id"])
    directory = out / "detail-packs"
    manifest = []
    active = set()
    for key in sorted(groups):
        for ids, body in _chunks(groups[key], out / "bins"):
            pack_id = hashlib.sha256(body).hexdigest()[:24]
            name = f"{pack_id}.json"
            directory.mkdir(exist_ok=True)
            (directory / name).write_bytes(body)
            active.add(name)
            manifest.append([pack_id, ids])
    index_name = None
    if manifest:
        manifest_bytes = json.dumps(manifest, separators=(",", ":")).encode("utf-8")
        index_name = f"index-{hashlib.sha256(manifest_bytes).hexdigest()[:24]}.json"
        (directory / index_name).write_bytes(manifest_bytes)
        active.add(index_name)
    if directory.exists():
        (directory / "index.json").unlink(missing_ok=True)
        for path in directory.glob("*.json"):
            if PACK_FILE.fullmatch(path.name) and path.name not in active:
                path.unlink()
    return index_name
