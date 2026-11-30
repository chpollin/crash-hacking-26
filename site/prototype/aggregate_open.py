"""Aggregate the OPEN search documents into the counts the design prototypes draw.

Input: data/open/*.jsonl.gz (Kulturpool search documents, all OPEN records, harvested by
scripts/harvest_open.py) and data/open/manifest.json. Output: data/site/prototype/open-agg.json
with, per provider, record counts by decade of dateMin split by whether the record names a place
in `spatial`, plus the undated counts. A place label here is only a label; no coordinates are
derived, so these counts feed the time histogram and the view of records without place, never
the map.

Usage: python -X utf8 site/prototype/aggregate_open.py
"""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "open"
OUT = ROOT / "data" / "site" / "prototype" / "open-agg.json"
# Labels that say there is no place; counted as without place (knowledge: data/overview top places).
NO_PLACE = {"o.o.", "unbekannt", "[s.l.]", "s.l.", "o. o.", "ohne ort"}
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def year(seconds: int | float) -> int:
    # Years before 1 or after 9999 overflow datetime; the mean Gregorian year is exact enough
    # for a decade bin there.
    try:
        return (EPOCH + timedelta(seconds=seconds)).year
    except OverflowError:
        return int(1970 + seconds // 31_556_952)


def main() -> None:
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
    providers = {}
    for entry in manifest["providers"]:
        decades: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # [with place, without]
        undated = [0, 0]
        n = 0
        with gzip.open(SRC / entry["file"], "rt", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                doc = json.loads(line)
                n += 1
                places = [s for s in doc.get("spatial") or [] if s.strip().lower() not in NO_PLACE]
                k = 0 if places else 1
                if isinstance(doc.get("dateMin"), (int, float)):
                    y = year(doc["dateMin"])
                    decades[str(y // 10 * 10)][k] += 1
                else:
                    undated[k] += 1
        providers[entry["provider"]] = {
            "records": n,
            "decades": dict(sorted(decades.items(), key=lambda kv: int(kv[0]))),
            "undated": undated,
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"source": "data/open (Kulturpool search documents, OPEN)", "harvested": manifest["harvested"], "providers": providers}, ensure_ascii=False), encoding="utf-8")
    total = sum(p["records"] for p in providers.values())
    print(f"{len(providers)} providers, {total} records -> {OUT}")


if __name__ == "__main__":
    main()
