"""Harvest the search documents of every OPEN Kulturpool record, partitioned by provider.

Writes data/open/<provider-slug>.jsonl.gz (one search document per line, each with a "_retrieved" timestamp)
and data/open/manifest.json with found and unique counts per provider. A provider whose unique count differs
from the API's found count is flagged, because unordered paging could repeat or skip records.
Only OPEN records are requested, and each document is checked again before it is written.

Usage: python scripts/harvest_open.py [--only "Provider name"]
"""

import gzip
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.kulturpool.at/search/"
PER_PAGE = 250
PAUSE = 1.0  # seconds between requests; project rule against load on the public API (CLAUDE.md). The export is the source, a new API harvest needs the orchestrator's go
OUT = Path("data/open")


def get(params, attempts=4):
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                return json.load(response)
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(2**attempt)
    return {}


def providers():
    result = get({"q": "*", "filter_by": "edmRightsReusePolicy:=OPEN", "per_page": 1, "facet_by": "dataProvider", "max_facet_values": 500})
    return [(c["value"], c["count"]) for c in result["facet_counts"][0]["counts"]]


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def harvest(provider):
    flt = f"edmRightsReusePolicy:=OPEN && dataProvider:=`{provider}`"
    path = OUT / f"{slug(provider)}.jsonl.gz"
    ids, written, found, page = set(), 0, 0, 1
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        while True:
            result = get({"q": "*", "filter_by": flt, "per_page": PER_PAGE, "page": page})
            found = result.get("found", 0)
            hits = [h["document"] for h in result.get("hits", [])]
            if not hits:
                break
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            for doc in hits:
                if doc.get("edmRightsReusePolicy") != "OPEN" or doc["id"] in ids:
                    continue
                ids.add(doc["id"])
                fh.write(json.dumps({**doc, "_retrieved": stamp}, ensure_ascii=False) + "\n")
                written += 1
            page += 1
            time.sleep(PAUSE)
    return {"provider": provider, "file": path.name, "found": found, "unique": written, "complete": written == found}


def main(argv):
    OUT.mkdir(parents=True, exist_ok=True)
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    entries = []
    for name, count in providers():
        if only and name != only:
            continue
        entry = harvest(name)
        entries.append(entry)
        flag = "" if entry["complete"] else "  INCOMPLETE"
        print(f"{name}: found {entry['found']}, unique {entry['unique']}{flag}", flush=True)
    manifest = {
        "harvested": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "filter": "edmRightsReusePolicy:=OPEN",
        "providers": entries,
        "total_unique": sum(e["unique"] for e in entries),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"total unique {manifest['total_unique']}")


if __name__ == "__main__":
    main(sys.argv[1:])
