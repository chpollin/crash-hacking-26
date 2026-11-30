"""Harvest all OPEN records of one Kulturpool provider, with search document and full EDM object record.

Each record is written to data/<slug>/records/<identifier>.json as
{"retrieved": ISO timestamp, "search": search document, "object": EDM record from /object/},
and data/<slug>/manifest.json lists every record with id, identifier, rights and retrieval time.
Only records with edmRightsReusePolicy OPEN are requested, and each one is checked again before it is written,
because the rights filter is the condition under which this project may use the data at all.

Usage: python scripts/harvest.py "Graz Museum" graz-museum
"""

import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.kulturpool.at"
PER_PAGE = 250
PAUSE = 1.0  # seconds between requests; project rule against load on the public API (CLAUDE.md). The export is the source, a new API harvest needs the orchestrator's go


def get_json(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def search_all(provider):
    params = {"q": "*", "filter_by": f"edmRightsReusePolicy:=OPEN && dataProvider:=`{provider}`", "per_page": PER_PAGE}
    page, docs = 1, []
    while True:
        result = get_json(f"{API}/search/?" + urllib.parse.urlencode({**params, "page": page}))
        hits = [h["document"] for h in result.get("hits", [])]
        docs += hits
        if not hits or len(docs) >= result.get("found", 0):
            return docs, result.get("found", 0)
        page += 1


def main(provider, slug):
    out = Path("data") / slug
    (out / "records").mkdir(parents=True, exist_ok=True)
    docs, found = search_all(provider)
    manifest = []
    for i, doc in enumerate(docs, 1):
        if doc.get("edmRightsReusePolicy") != "OPEN":
            print(f"skipped {doc.get('id')}: not OPEN")
            continue
        identifier = (doc.get("identifier") or [doc["id"]])[0]
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in identifier)
        try:
            obj = get_json(doc["fullViewMetadata"]) if doc.get("fullViewMetadata") else None
        except OSError as err:
            obj = None
            print(f"object record failed for {identifier}: {err}")
        retrieved = datetime.now(timezone.utc).isoformat(timespec="seconds")
        record = {"retrieved": retrieved, "search": doc, "object": obj}
        (out / "records" / f"{safe}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        manifest.append(
            {
                "id": doc["id"],
                "identifier": identifier,
                "file": f"records/{safe}.json",
                "rights": doc.get("edmRightsName"),
                "object_record": obj is not None,
                "retrieved": retrieved,
            }
        )
        if i % 50 == 0:
            print(f"{i}/{len(docs)}")
        time.sleep(PAUSE)
    (out / "manifest.json").write_text(
        json.dumps({"provider": provider, "found": found, "records": manifest}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"found {found}, written {len(manifest)}, with object record {sum(m['object_record'] for m in manifest)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
