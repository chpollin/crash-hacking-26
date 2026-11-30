"""Build the sample stages S0 to S3 from the Kulturpool nightly export.

Streams data/raw/records_export_full.tar.gz without unpacking it. By default a record is taken when the edmRights of
its aggregation is the Public Domain Mark or CC0, which is what the search API calls edmRightsReusePolicy OPEN.
With --licensed the selection widens to the Creative Commons licences without a no-derivatives clause (CC BY,
CC BY-SA, CC BY-NC, CC BY-NC-SA), the material the human operator admitted on 2026-11-30 (knowledge/plan.md).
The count per provider is written to stats.json so that it can be compared with the API.

Outputs in data/samples/ (with --licensed in data/samples_licensed/), over the selected records:
  S0.jsonl     every selected record of the Graz Museum
  S1.jsonl     per provider the first 30 selected records by SHA-256 of kp_id
  S2.jsonl     per provider the first 300 selected records by the same order (contains S1)
  S3/<file>.jsonl.gz  all selected records, one file per export file
  stats.json   records and OPEN records per provider and per rights statement

Selection is deterministic, so a larger stage always contains the smaller one.

Usage: python scripts/sample.py [output folder] [--licensed | --all]
"""

import gzip
import hashlib
import heapq
import json
import re
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

EXPORT = Path("data/raw/records_export_full.tar.gz")
OUT = Path("data/samples")
OPEN_RIGHTS = {
    "creativecommons.org/publicdomain/zero/1.0",
    "creativecommons.org/publicdomain/mark/1.0",
}
LICENSED_RIGHTS = OPEN_RIGHTS | {
    f"creativecommons.org/licenses/{kind}/{version}"
    for kind in ("by", "by-sa", "by-nc", "by-nc-sa")
    for version in ("4.0", "3.0/at", "3.0")
}
SELECTED = OPEN_RIGHTS
S0_PROVIDER = "Graz Museum"
S1_N, S2_N = 30, 300


def text(value):
    # EDM values arrive as a string, a language map {"@value": ...}, an entity {"id": ...} or a list of these
    if isinstance(value, list):
        return text(value[0]) if value else ""
    if isinstance(value, dict):
        return str(value.get("@value") or value.get("id") or value.get("@id") or "")
    return str(value or "")


def rights_key(uri):
    return text(uri).split("://", 1)[-1].rstrip("/")


def is_open(uri, allowed=None):
    if SELECTED is None and allowed is None:
        return True  # --all: every record is material, the image rights are decided in the pipeline
    # Some providers send malformed statements such as ".../zero/1.0/deed.dehttps%3A//.../zero/1.0/deed.de".
    # Split them into their parts, drop the "deed" suffix, and count the record as OPEN only when every part is
    # an open statement; this reproduces the API's OPEN count for the Akademie der bildenden Künste.
    parts = [p for p in re.split(r"https?(?:%3A|:)//", text(uri)) if p]
    keys = {re.sub(r"/deed\.[a-z-]+$", "", p.rstrip("/")).rstrip("/") for p in parts}
    return bool(keys) and keys <= (allowed or SELECTED)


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
                    provider = text(content.get("dataProvider")) or record.get("institution_id") or "unknown"
                    key = rights_key(content.get("edmRights"))
                    totals[provider] += 1
                    rights[provider][key] += 1
                    if not is_open(content.get("edmRights")):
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
        "selected_rights": sorted(SELECTED) if SELECTED else "all",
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
    import sys

    args = sys.argv[1:]
    if "--all" in args:
        args.remove("--all")
        SELECTED = None
        OUT = Path("data/samples_all")
    if "--licensed" in args:
        args.remove("--licensed")
        SELECTED = LICENSED_RIGHTS
        OUT = Path("data/samples_licensed")  # never overwrite the OPEN samples the operators read
    # An optional target folder lets a rebuild run beside the samples other operators are reading.
    if args:
        OUT = Path(args[0])
    main()
