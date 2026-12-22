"""Build a stub graph of all OPEN records without place statements, beside the Graz stub.

STUB, not pipeline output. Until `spacetime` delivers data/graph/<sample>/, the cube needs the
whole OPEN holding to show what it contains over time and how much of it has no place yet. Each
OPEN search document in data/open/*.jsonl.gz becomes one Record node in the shape of
knowledge/data-model.md with its time span from dateMin/dateMax (origin institution) and NO place
statement: a `spatial` label without authority coordinates cannot be drawn, and reconciling it is
the pipeline's work. The Graz Museum records are taken from the Graz stub instead, which carries
reconciled places. Output goes to data/site/stub-graph/ (not versioned): open.jsonl plus a copy of
tests/site/fixtures/graph-stub.jsonl, so `site/build_site_data.py --graph data/site/stub-graph`
reads both.

Usage: python -X utf8 tests/site/fixtures/make_open_stub.py
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).parent))
from make_stub import (  # noqa: E402  stub stand-ins for the pipeline
    METADATA_RIGHTS,
    preview_allowed,
    rights_uri,
)

SRC = REPO / "data" / "open"
OUT = REPO / "data" / "site" / "stub-graph"
GRAZ_STUB = Path(__file__).with_name("graph-stub.jsonl")
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def year(seconds: float) -> int:
    # Years outside datetime's range use the mean Gregorian year; exact enough for a year bin.
    try:
        return (EPOCH + timedelta(seconds=seconds)).year
    except OverflowError:
        return int(1970 + seconds // 31_556_952)


def slug(name: str) -> str:
    s = name.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def main() -> None:
    manifest = json.loads((SRC / "manifest.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(GRAZ_STUB, OUT / "graph-stub.jsonl")
    n = 0
    with (OUT / "open.jsonl").open("w", encoding="utf-8") as out:
        out.write(
            json.dumps(
                {
                    "@id": "kp:stub/open",
                    "@type": "kp:StubMarker",
                    "kp:note": "STUB, not pipeline output: all OPEN search documents with their time span "
                    "and no place statement (places not yet reconciled); built by "
                    "tests/site/fixtures/make_open_stub.py.",
                },
                ensure_ascii=False,
            )
            + "\n"
        )
        for entry in manifest["providers"]:
            name = entry["provider"]
            if name == "Graz Museum":
                continue  # carried by the Graz stub with reconciled places
            coll = f"kp:collection/{slug(name)}"
            out.write(
                json.dumps(
                    {"@id": coll, "@type": "schema:Collection", "schema:name": name},
                    ensure_ascii=False,
                )
                + "\n"
            )
            with gzip.open(SRC / entry["file"], "rt", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    d = json.loads(line)
                    rights = d.get("edmRightsName")
                    rec = {
                        "@id": f"kp:record/{d['id']}",
                        "@type": "schema:CreativeWork",
                        "schema:identifier": d["id"],
                        "schema:name": (d.get("title") or [""])[0],
                        "schema:provider": coll,
                        "schema:url": d.get("isShownAt"),
                        "kp:preview": d.get("previewImage")
                        if preview_allowed(rights)
                        else None,
                        "kp:objectRights": rights,
                        "kp:objectRightsUri": rights_uri(d),
                        "kp:metadataRights": METADATA_RIGHTS,
                        "kp:retrieved": manifest["harvested"],
                        "kp:attribution": None,
                        "kp:statements": [],
                    }
                    lo, hi = d.get("dateMin"), d.get("dateMax")
                    if isinstance(lo, (int, float)):
                        rec["kp:timeSpan"] = {
                            "kp:begin": year(lo),
                            "kp:end": year(hi)
                            if isinstance(hi, (int, float))
                            else year(lo),
                            "kp:origin": "institution",
                            "kp:sourceField": "dateMin/dateMax",
                        }
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n += 1
    print(f"wrote {n} records without place statements to {OUT / 'open.jsonl'}")


if __name__ == "__main__":
    main()
