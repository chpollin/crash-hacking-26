"""Build the sample stages S0 to S3 from the Kulturpool nightly export.

Streams data/raw/records_export_full.tar.gz without unpacking it. A record counts as OPEN when the edmRights of
its aggregation is the Public Domain Mark or CC0, which is what the search API calls edmRightsReusePolicy OPEN.
The count per provider is written to data/samples/stats.json so that it can be compared with the API.

Outputs in data/samples/:
  S0.jsonl     every OPEN record of the Graz Museum
  S1.jsonl     per provider the first 30 OPEN records by SHA-256 of kp_id
  S2.jsonl     per provider the first 300 OPEN records by the same order (contains S1)
  S3/<file>.jsonl.gz  all OPEN records, one file per export file
  stats.json   records and OPEN records per provider and per rights statement

Selection is deterministic, so a larger stage always contains the smaller one.

Usage: python scripts/sample.py
"""

import gzip
import hashlib
import heapq
import json
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

EXPORT = Path("data/raw/records_export_full.tar.gz")
OUT = Path("data/samples")
OPEN_RIGHTS = {
    "creativecommons.org/publicdomain/zero/1.0",
    "creativecommons.org/publicdomain/mark/1.0",
}
S0_PROVIDER = "Graz Museum"
S1_N, S2_N = 30, 300


def rights_key(uri):
    return (uri or "").split("://", 1)[-1].rstrip("/")


def main():
    (OUT / "S3").mkdir(parents=True, exist_ok=True)
    totals, opens, rights = Counter(), Counter(), defaultdict(Counter)
    heaps = defaultdict(list)  # provider -> max-heap of (-hash, line) keeping the S2_N smallest hashes
    s0 = []
    with tarfile.open(EXPORT, "r:gz") as tar:
        for member in tar:
            if not member.isfile() or not member.name.endswith(".jsonl"):
                continue
            stem = member.name.rsplit("/", 1)[-1].removesuffix(".jsonl")
            with gzip.open(OUT / "S3" / f"{stem}.jsonl.gz", "wt", encoding="utf-8") as s3:
                for raw in tar.extractfile(member):
                    record = json.loads(raw)
                    content = record.get("content") or {}
                    provider = content.get("dataProvider") or record.get("institution_id") or "unknown"
                    key = rights_key(content.get("edmRights"))
                    totals[provider] += 1
                    rights[provider][key] += 1
                    if key not in OPEN_RIGHTS:
                        continue
                    opens[provider] += 1
                    line = json.dumps({**record, "_export_file": member.name}, ensure_ascii=False)
                    s3.write(line + "\n")
                    if provider == S0_PROVIDER:
                        s0.append(line)
                    digest = hashlib.sha256(record["kp_id"].encode()).hexdigest()
                    heap = heaps[provider]
                    if len(heap) < S2_N:
                        heapq.heappush(heap, (_neg(digest), line))
                    elif digest < _pos(heap[0][0]):
                        heapq.heapreplace(heap, (_neg(digest), line))
            print(f"{member.name}: {sum(totals.values())} records so far", flush=True)
    s1, s2 = [], []
    for provider in sorted(heaps):
        ordered = [line for _, line in sorted(heaps[provider], key=lambda item: _pos(item[0]))]
        s1 += ordered[:S1_N]
        s2 += ordered
    for name, lines in (("S0", s0), ("S1", s1), ("S2", s2)):
        (OUT / f"{name}.jsonl").write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    stats = {
        "export": str(EXPORT),
        "open_rights": sorted(OPEN_RIGHTS),
        "records": sum(totals.values()),
        "open_records": sum(opens.values()),
        "stages": {"S0": len(s0), "S1": len(s1), "S2": len(s2), "S3": sum(opens.values())},
        "providers": {
            p: {"records": totals[p], "open": opens[p], "rights": dict(rights[p].most_common())} for p in sorted(totals)
        },
    }
    (OUT / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats["stages"]), stats["records"], stats["open_records"])


def _neg(hex_digest):
    # heapq is a min-heap; store the bitwise complement so the largest hash sits on top
    return "".join(f"{15 - int(c, 16):x}" for c in hex_digest)


def _pos(stored):
    return _neg(stored)


if __name__ == "__main__":
    main()
