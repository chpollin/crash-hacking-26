"""Normalise harvested Kulturpool records into one canonical record per line.

Input: `data/graz-museum/records/*.json` (search document plus EDM object
record) or the providers marked `complete` in `data/open/manifest.json`
(search documents only). Each source has its own small reader that yields
`(search, edm_cho_or_None, retrieved)`, so further sources (the planned
`sample:<stage>` readers over the nightly export) are one function more.

Output: `data/spacetime/records/<source>.jsonl` and a report dict with the
counts the runner prints and the summary keeps.

Place mentions are the institution's own place data only. Every search
`spatial` label is a mention with sourceField `spatial`, enriched with the EDM
place URN and its exactMatch where the EDM record names the same label. EDM
subject concepts with a GND exactMatch become place candidates (sourceField
`subject`); reconcile decides from the GND type whether they are places.
`coverage` labels are mapped to sourceField `spatial` because the contract
has no `coverage` field (pending data-model proposal), and the spatial field
text used for verbatim checks therefore includes them.
"""

from __future__ import annotations

import gzip
import json
import zlib
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from pipeline._common import OUT, REPO, canonical_json, sha256_text, slugify, write_jsonl
from pipeline.timespan import time_span

GRAZ_DIR = REPO / "data" / "graz-museum" / "records"
OPEN_DIR = REPO / "data" / "open"
HASH_FIELDS = ("title", "description", "subject", "spatial", "coverage", "created", "date", "temporal", "issued")
GND_PREFIX = "https://d-nb.info/gnd/"


def read_graz_museum(directory: Path = GRAZ_DIR) -> Iterator[tuple[dict, dict | None, str]]:
    for path in sorted(directory.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        cho = ((raw.get("object") or {}).get("metadata") or {}).get("aggregatedCHO")
        yield raw["search"], cho, raw["retrieved"]


def read_open(directory: Path = OPEN_DIR, report: dict | None = None) -> Iterator[tuple[dict, None, str]]:
    """Search documents of the providers the manifest marks complete.

    A gzip file that is still being written ends in a truncated stream; the
    reader stops that file cleanly and records it in `report["truncated"]`.
    """
    report = report if report is not None else {}
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    report.setdefault("providers", [])
    report.setdefault("truncated", [])
    for entry in manifest.get("providers", []):
        if not entry.get("complete"):
            report.setdefault("skippedIncomplete", []).append(entry.get("provider"))
            continue
        report["providers"].append(entry["provider"])
        try:
            with gzip.open(directory / entry["file"], "rt", encoding="utf-8") as handle:
                for line in handle:
                    if not line.strip():
                        continue
                    doc = json.loads(line)
                    yield doc, None, doc.get("_retrieved") or manifest.get("harvested")
        except (EOFError, gzip.BadGzipFile, zlib.error) as exc:
            report["truncated"].append({"file": entry["file"], "error": type(exc).__name__})


READERS = {"graz-museum": read_graz_museum, "open": read_open}


def preview_allowed(rights_name: str | None, reuse_policy: str | None) -> bool:
    """Whether the object rights allow showing the preview image.

    OPEN (Public Domain, CC0) without conditions; CC BY and CC BY-SA with the
    attribution from the record, which the record keeps via its provider.
    """
    if reuse_policy == "OPEN":
        return True
    name = (rights_name or "").upper().replace("-", " ")
    return name.startswith("CC BY") and "NC" not in name.split() and "ND" not in name.split()


def _labels(values: list | None) -> list[str]:
    return [v["@value"] if isinstance(v, dict) else v for v in values or [] if v]


def _pref_label(entity: dict) -> str | None:
    labels = entity.get("prefLabel") or []
    return labels[0].get("@value") if labels else None


def _exact_matches(entity: dict) -> list[str]:
    value = entity.get("exactMatch")
    if not value:
        return []
    return [value] if isinstance(value, str) else [v for v in value if isinstance(v, str)]


def _mentions(search: dict, cho: dict | None) -> list[dict]:
    edm_places = {}
    for place in (cho or {}).get("spatial") or []:
        label = _pref_label(place)
        if label:
            edm_places[label] = place
    mentions, seen = [], set()
    for label in [*(search.get("spatial") or []), *(search.get("coverage") or [])]:
        if not label or label in seen:
            continue
        seen.add(label)
        place = edm_places.get(label)
        mentions.append(
            {
                "label": label,
                "sourceField": "spatial",
                "producer": "kulturpool:edm" if place else "kulturpool:search",
                "urn": place.get("id") if place else None,
                "authority": _exact_matches(place) if place else [],
                "candidate": False,
            }
        )
    for label, place in edm_places.items():
        if label not in seen:
            seen.add(label)
            mentions.append(
                {
                    "label": label,
                    "sourceField": "spatial",
                    "producer": "kulturpool:edm",
                    "urn": place.get("id"),
                    "authority": _exact_matches(place),
                    "candidate": False,
                }
            )
    for concept in (cho or {}).get("subject") or []:
        label = _pref_label(concept)
        gnd = [uri for uri in _exact_matches(concept) if uri.startswith(GND_PREFIX)]
        if label and gnd:
            mentions.append(
                {
                    "label": label,
                    "sourceField": "subject",
                    "producer": "kulturpool:edm",
                    "urn": concept.get("id"),
                    "authority": gnd,
                    "candidate": True,
                }
            )
    return mentions


def canonical_record(search: dict, cho: dict | None, retrieved: str) -> tuple[dict, str | None]:
    """One canonical record and the time span rejection reason, if any."""
    retrieved_year = int(retrieved[:4])
    span, span_producer, reason = time_span(search, retrieved_year)
    provider = search.get("dataProvider") or ""
    rights, policy = search.get("edmRightsName"), search.get("edmRightsReusePolicy")
    subject = list(search.get("subject") or []) or [
        label for c in (cho or {}).get("subject") or [] if (label := _pref_label(c))
    ]
    hashed = {key: search.get(key) or [] for key in HASH_FIELDS}
    hashed["subject"] = subject
    record = {
        "id": search["id"],
        "identifier": (search.get("identifier") or [None])[0],
        "title": _labels(search.get("title")),
        "description": _labels(search.get("description")),
        "subject": subject,
        "spatial": [*(search.get("spatial") or []), *(search.get("coverage") or [])],
        "provider": provider,
        "providerSlug": slugify(provider),
        "institutionId": search.get("institution_id"),
        "url": search.get("isShownAt"),
        "preview": search.get("previewImage") if preview_allowed(rights, policy) else None,
        "objectRights": rights,
        "reusePolicy": policy,
        "retrieved": retrieved,
        "contentHash": sha256_text(canonical_json(hashed)),
        "timeSpan": span,
        "timeSpanProducer": span_producer,
        "timeSpanReason": reason,
        "placeMentions": _mentions(search, cho),
    }
    return record, reason


def normalise(source: str) -> dict:
    """Write the canonical records of a source and return the stage report."""
    reader_report: dict = {}
    rows = read_open(report=reader_report) if source == "open" else READERS[source]()
    records, reasons, errors = [], Counter(), []
    for search, cho, retrieved in rows:
        try:
            record, reason = canonical_record(search, cho, retrieved)
        except (KeyError, TypeError, ValueError) as exc:
            errors.append({"id": search.get("id"), "error": f"{type(exc).__name__}: {exc}"})
            continue
        if reason:
            reasons[reason] += 1
        records.append(record)
    path = OUT / "records" / f"{source}.jsonl"
    write_jsonl(path, records)
    return {
        "source": source,
        "records": len(records),
        "withTimeSpan": sum(1 for r in records if r["timeSpan"]),
        "timeSpanReasons": dict(reasons),
        "withPlaceMention": sum(1 for r in records if r["placeMentions"]),
        "errors": errors,
        "reader": reader_report,
        "output": path.as_posix(),
    }
