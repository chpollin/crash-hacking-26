"""Detail packs are bounded, deterministic copies of standalone bin documents."""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "site"))
from build_detail_packs import MEMBER_LIMIT, PACK_LIMIT, write_detail_packs


def test_pack_partition_and_exact_payloads(tmp_path: Path) -> None:
    shards = tmp_path / "bins"
    shards.mkdir()
    places = {
        "country": {"granularity": "country", "within": []},
        "city": {"granularity": "settlement", "within": ["country"]},
    }
    meta = {
        "originOrder": ["authority", "llm-agent"],
        "roleOrder": ["unassigned"],
        "providerOrder": ["museum"],
    }
    bins = []
    for number in range(MEMBER_LIMIT + 5):
        bid = f"city-{number:02}"
        origin = int(number >= MEMBER_LIMIT + 3)
        bins.append({"id": bid, "place": "city", "cells": [[origin, 0, 0, 1900, 0, 1]]})
        record = {"id": bid, "title": "x" * PACK_LIMIT if number == MEMBER_LIMIT else "Fotografía"}
        body = {"bin": bid, "records": [record]}
        (shards / f"{bid}.json").write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    index = {"meta": meta, "places": places, "bins": bins}

    filename = write_detail_packs(tmp_path, index)
    assert filename
    directory = tmp_path / "detail-packs"
    manifest = (directory / filename).read_bytes()
    assert filename == f"index-{hashlib.sha256(manifest).hexdigest()[:24]}.json"
    rows = json.loads(manifest)
    assert sorted(len(members) for _, members in rows) == [2, 2, MEMBER_LIMIT]
    assert len({bid for _, members in rows for bid in members}) == MEMBER_LIMIT + 4
    for key, ids in rows:
        body = (directory / f"{key}.json").read_bytes()
        assert key == hashlib.sha256(body).hexdigest()[:24] and len(body) <= PACK_LIMIT
        assert json.loads(body)["bins"] == [
            json.loads((shards / f"{bid}.json").read_text(encoding="utf-8")) for bid in ids
        ]
    assert write_detail_packs(tmp_path, {**index, "bins": bins[::-1]}) == filename
    assert (directory / filename).read_bytes() == manifest
