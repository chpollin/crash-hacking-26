# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Fetch a spread sample of EDM object records per provider, for analysis/profile_edm.py.

Reads the harvested search documents in data/open/<provider>.jsonl.gz to know each provider and its size, then
requests a few pages of PAGE_SIZE OPEN records spread over the provider's result list from /v2/search with
include_fields=sourceRecord, which returns the full EDM record inside each hit (knowledge/api.md). Writes
data/analysis/edm_sample/<provider-slug>/records/<kulturpool-id>.json in the same shape as scripts/harvest.py:
{"retrieved", "search", "object": {"metadata": <EDM>}}, with "search" the harvested legacy search document.
A provider whose sample folder already holds records is skipped, so a rerun after the harvest only adds providers.

Design decisions:
- Spread pages, not the first page, because providers deliver records in batches whose structure differs.
- sourceRecord instead of one /object/ request per record: a few requests per provider instead of N, and v2
  is the API that stays after the legacy endpoints are switched off.
- One request at a time with a pause, because the full harvest may run against the same public API.
- Files still being written by the harvest (truncated gzip) are sampled from their readable part.
- A failed fetch is logged and counted and the loop continues; the exit code is 1 if any fetch failed.

Single-file script regime (standard library only). Usage:
    python analysis/sample_edm.py [--pages 3] [--open-dir data/open] [--out-dir data/analysis/edm_sample]
"""

import argparse
import gzip
import json
import sys
import time
import urllib.parse
import urllib.request
import zlib
from datetime import UTC, datetime
from pathlib import Path

API = "https://api.kulturpool.at/v2/search"
PAGE_SIZE = 10
PAUSE = 1.0  # seconds between requests (CLAUDE.md, API load rule); providers already sampled are skipped, so a rerun sends nothing


def _read_docs(path: Path) -> list[dict]:
    docs = []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                try:
                    docs.append(json.loads(line))
                except json.JSONDecodeError:
                    continue  # the last line of a file still being written can be cut
    except (EOFError, zlib.error, gzip.BadGzipFile):
        pass  # truncated stream of a file the harvest is still writing; use what was read
    return docs


def spread_pages(total: int, pages: int) -> list[int]:
    """Page numbers (1-based, PAGE_SIZE per page) at even intervals over a result list of `total` hits."""
    last = max(1, -(-total // PAGE_SIZE))
    if last <= pages:
        return list(range(1, last + 1))
    return sorted({1 + int(i * last / pages) for i in range(pages)})


def page_url(provider: str, page: int) -> str:
    params = {
        "q": "*",
        "filter_by": f"edmRightsReusePolicy:=OPEN && dataProvider:=`{provider}`",
        "per_page": PAGE_SIZE,
        "page": page,
        "include_fields": "uuid,sourceRecord",
        "facet_by": "",  # default facets would be computed on every request otherwise
    }
    return f"{API}?{urllib.parse.urlencode(params)}"


def fetch(url: str, attempts: int = 3) -> dict:
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return json.load(response)
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(2**attempt)
    return {}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pages", type=int, default=3)
    parser.add_argument("--open-dir", type=Path, default=Path("data/open"))
    parser.add_argument(
        "--out-dir", type=Path, default=Path("data/analysis/edm_sample")
    )
    args = parser.parse_args(argv)
    files = sorted(args.open_dir.glob("*.jsonl.gz"))
    if not files:
        sys.exit(
            f"no harvest files in {args.open_dir}; run scripts/harvest_open.py first"
        )
    errors, fetched = [], 0
    for path in files:
        slug = path.name.removesuffix(".jsonl.gz")
        target = args.out_dir / slug / "records"
        if target.exists() and any(target.glob("*.json")):
            continue
        docs = {d["id"]: d for d in _read_docs(path) if "id" in d}
        if not docs:
            continue
        provider = next(iter(docs.values()))["dataProvider"]
        target.mkdir(parents=True, exist_ok=True)
        for page in spread_pages(len(docs), args.pages):
            try:
                hits = fetch(page_url(provider, page)).get("hits", [])
            except (OSError, json.JSONDecodeError) as exc:
                errors.append({"provider": slug, "page": page, "error": repr(exc)})
                continue
            stamp = datetime.now(UTC).isoformat(timespec="seconds")
            for hit in hits:
                doc = hit.get("document", {})
                try:
                    edm = json.loads(doc["sourceRecord"])
                except (KeyError, TypeError, json.JSONDecodeError) as exc:
                    errors.append(
                        {"provider": slug, "id": doc.get("uuid"), "error": repr(exc)}
                    )
                    continue
                record = {
                    "retrieved": stamp,
                    "search": docs.get(doc["uuid"], {"id": doc["uuid"]}),
                    "object": {"metadata": edm},
                }
                (target / f"{doc['uuid']}.json").write_text(
                    json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8"
                )
                fetched += 1
            time.sleep(PAUSE)
        print(
            f"{slug}: {len(list(target.glob('*.json')))} records in sample", flush=True
        )
    print(f"fetched {fetched}, failed {len(errors)}")
    for err in errors:
        print(f"  {err}")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
