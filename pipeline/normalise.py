"""Stage 1: normalise the sample files of the nightly export into one canonical record per line.

Input: `data/samples/<sample>.jsonl` for S0, S1, S2 and the gzipped JSON Lines
files under `data/samples/S3/`, each line `{kp_id, src_id, content,
institution_id, pipeline_id, _export_file}` with `content` the EDM
aggregation (built by `scripts/sample.py`). `graz-museum` is an alias of S0.

Output: `data/spacetime/<sample>/records.jsonl` and the stage report. A
record keeps every value of the place fields (`spatial`, `currentLocation`,
`coverage`) with its label, language and URIs, the date strings of
`created`, `issued`, `date`, `temporal` and `coverage`, the subject concepts
that carry an id, and the fields the graph needs: id, provider, object
rights, preview, retrieval date and a content hash. All value shapes go
through `pipeline/values.py`. No place or date is interpreted here; stages 2
and 3 do that.

Preview rule (CLAUDE.md, knowledge/data.md, Rights): the image named in
`isShownBy` is shown when its own rights, or the aggregation's where
`isShownBy` states none, are Public Domain, CC0, CC BY or CC BY-SA; the
preview URL is the export's `object` thumbnail, else the `isShownBy` URL.

Retrieval date: the export's HTTP Last-Modified (`_common.export_date`).
"""

from __future__ import annotations

import gzip
import json
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from pipeline._common import (
    REPO,
    canonical_json,
    display_path,
    export_date,
    sample_out,
    sha256_text,
    slugify,
    write_jsonl,
)
from pipeline.values import (
    as_list,
    canonical_authority,
    entity_uris,
    labels_of,
    provider_name,
    resource_id,
    text_of,
    texts,
)

SAMPLES_DIR = REPO / "data" / "samples"
SAMPLES = ("S0", "S1", "S2", "S3")
ALIASES = {"graz-museum": "S0"}
SOURCES = (*SAMPLES, *ALIASES)
PLACE_FIELDS = ("spatial", "currentLocation", "coverage")
DATE_FIELDS = ("created", "issued", "date", "temporal", "coverage")
HASH_FIELDS = (
    "title",
    "description",
    "subject",
    "spatial",
    "currentLocation",
    "coverage",
    "dates",
)
# Provisional, decision pending with the human operator (knowledge/plan.md, Open:
# image rule): "open-or-by" shows a preview for Public Domain, CC0, CC BY and
# CC BY-SA image rights (current behaviour); "open-only" would show it for Public
# Domain and CC0 only. This one switch is the whole image rule.
PREVIEW_RULE = "open-or-by"
PREVIEW_RIGHTS = {
    "open-or-by": re.compile(r"creativecommons\.org/(?:publicdomain/(?:zero|mark)/|licenses/by(?:-sa)?/)"),
    "open-only": re.compile(r"creativecommons\.org/publicdomain/(?:zero|mark)/"),
}
OPEN_IMAGE = PREVIEW_RIGHTS[PREVIEW_RULE]


def canonical_sample(source: str) -> str:
    return ALIASES.get(source, source)


def sample_files(sample: str, directory: Path = SAMPLES_DIR) -> list[Path]:
    files = sorted((directory / "S3").glob("*.jsonl.gz")) if sample == "S3" else [directory / f"{sample}.jsonl"]
    missing = [f for f in files if not f.exists()]
    if not files or missing:
        raise SystemExit(f"FEHLER sample {sample} missing ({missing or directory / 'S3'}); run scripts/sample.py.")
    return files


def read_sample(sample: str, directory: Path = SAMPLES_DIR) -> Iterator[dict]:
    """Export lines of a sample in file order."""
    for path in sample_files(sample, directory):
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)


def rights_name(uri: str | None) -> str | None:
    """Short name of a rights URI: CC0, PDM, CC BY-SA 4.0, InC 1.0; the URI otherwise."""
    if not uri:
        return None
    if "publicdomain/zero" in uri:
        return "CC0"
    if "publicdomain/mark" in uri:
        return "PDM"
    if match := re.search(r"creativecommons\.org/licenses/([a-z-]+)/([\d.]+)", uri):
        return f"CC {match[1].upper()} {match[2]}"
    if match := re.search(r"rightsstatements\.org/vocab/([A-Za-z-]+)/([\d.]+)", uri):
        return f"{match[1]} {match[2]}"
    return uri


def _attribution(content: dict, image_rights: str | None, provider: str) -> str | None:
    """Attribution line for a CC BY / CC BY-SA preview from the record: image creator or rights holder, provider, licence."""
    if not image_rights or "licenses/by" not in image_rights:
        return None
    shown = content.get("isShownBy")
    shown = shown[0] if isinstance(shown, list) and shown else shown
    holder = None
    if isinstance(shown, dict):
        holder = next(iter(texts(shown.get("creator")) or texts(shown.get("dcRights"))), None)
    parts = [
        p
        for p in (
            holder,
            provider if provider != holder else None,
            rights_name(image_rights),
        )
        if p
    ]
    return ", ".join(parts)


def _web_resources(content: dict) -> dict:
    """URL strings of the preview, its IIIF image service and IIIF manifest, and the image rights.

    The preview is the `object` thumbnail, else the `isShownBy` image; the
    rights are those of that resource, else the aggregation's. Both `object`
    and `isShownBy` may be plain URLs or WebResource dicts (Albertina, WIFAR,
    Belvedere deliver dicts with `hasService` and `isReferencedBy`).
    """
    out: dict = {
        "preview": None,
        "rights": content.get("edmRights"),
        "iiifService": None,
        "iiifManifest": None,
    }
    explicit = False
    for key in ("object", "isShownBy"):
        for item in as_list(content.get(key)):
            url = resource_id(item)
            if not url:
                continue
            if out["preview"] is None:
                out["preview"] = url
            if isinstance(item, dict) and item.get("edmRights") and not explicit:
                # A plain-URL thumbnail states no rights; the isShownBy image's own rights then apply.
                out["rights"], explicit = item["edmRights"], True
            if isinstance(item, dict):
                out["iiifService"] = out["iiifService"] or resource_id(item.get("hasService"))
                out["iiifManifest"] = out["iiifManifest"] or resource_id(item.get("isReferencedBy"))
    return out


def preview_allowed(image_rights: str | None) -> bool:
    """Public Domain or CC0 without conditions; CC BY and CC BY-SA with the record's attribution."""
    return bool(image_rights) and bool(OPEN_IMAGE.search(image_rights))


def _place_values(cho: dict) -> tuple[list[dict], Counter]:
    """Every value of the place fields with label, language and URIs, and the shapes seen."""
    values, shapes = [], Counter()
    for field in PLACE_FIELDS:
        for item in as_list(cho.get(field)):
            if isinstance(item, dict) and item.get("type") == "TimeSpan":
                shapes[f"{field}:timespan-skipped"] += 1
                continue
            label, lang = text_of(item)
            if label is None or not label.strip():
                shapes[f"{field}:empty"] += 1
                continue
            is_entity = isinstance(item, dict) and "@value" not in item
            shapes[f"{field}:{'entity' if is_entity else 'literal'}"] += 1
            uris = entity_uris(item) if is_entity else []
            values.append(
                {
                    "field": field,
                    "label": label,
                    "lang": lang,
                    "entityId": item.get("id") if is_entity else None,
                    "uris": uris,
                    "altLabels": [t for t, _ in labels_of(item) if t != label] if is_entity else [],
                    "institutionCoordinates": (
                        [item["lat"], item["long"]] if is_entity and "lat" in item and "long" in item else None
                    ),
                }
            )
    return values, shapes


def raw_fields(line: dict) -> dict[str, list[str]]:
    """The text fields statements cite, read straight from an export line's aggregatedCHO.

    Stage 7 checks every verbatim against these values, so a stage-1 record
    that drifted from the export cannot carry a statement (REVIEW-02 R3). The
    values pass through the same value normaliser (`texts`, `text_of`) as in
    canonical_record.
    """
    cho = line["content"].get("aggregatedCHO") or {}
    places, _ = _place_values(cho)
    fields = {field: texts(cho.get(field)) for field in ("title", "description", "subject", "coverage")}
    for field in ("spatial", "currentLocation"):
        fields[field] = [v["label"] for v in places if v["field"] == field]
    return fields


def _subject_concepts(cho: dict) -> list[dict]:
    """Subject entities with an id: label, entity id and authority URIs."""
    out = []
    for item in as_list(cho.get("subject")):
        if not isinstance(item, dict) or "@value" in item or not item.get("id"):
            continue
        label, _ = text_of(item)
        if not label:
            continue
        authorities = [a[2] for uri in entity_uris(item) if (a := canonical_authority(uri))]
        out.append({"label": label, "entityId": item["id"], "authorities": authorities})
    return out


def canonical_record(line: dict, retrieved: str) -> tuple[dict, Counter]:
    """One canonical record from an export line, and the value shapes it showed."""
    content = line["content"]
    cho = content.get("aggregatedCHO") or {}
    provider = provider_name(content)
    place_values, shapes = _place_values(cho)
    resources = _web_resources(content)
    image_rights = resources["rights"]
    shown = preview_allowed(image_rights)
    dates = {}
    for field in DATE_FIELDS:
        # Only literal strings are date text; Freud's coverage TimeSpan entities and
        # place entities are skipped (their prefLabel is not a date the record states).
        dates[field] = [t for item in as_list(cho.get(field)) if (t := _literal_text(item)) is not None]
    record = {
        "id": line["kp_id"],
        "srcId": line.get("src_id"),
        "identifier": next(iter(texts(cho.get("identifier"))), None),
        "title": texts(cho.get("title")),
        "description": texts(cho.get("description")),
        "subject": texts(cho.get("subject")),
        "spatial": [v["label"] for v in place_values if v["field"] == "spatial"],
        "currentLocation": [v["label"] for v in place_values if v["field"] == "currentLocation"],
        "coverage": texts(cho.get("coverage")),
        "dates": dates,
        "provider": provider,
        "providerSlug": slugify(provider),
        "institutionId": line.get("institution_id"),
        "pipelineId": line.get("pipeline_id"),
        "exportFile": line.get("_export_file"),
        "url": resource_id(content.get("isShownAt")),
        "preview": resources["preview"] if shown else None,
        "iiifService": resources["iiifService"] if shown else None,
        "iiifManifest": resources["iiifManifest"],
        "objectRights": rights_name(content.get("edmRights")),
        "imageRights": rights_name(image_rights),
        "attribution": _attribution(content, image_rights, provider) if shown else None,
        "retrieved": retrieved,
        "exportDate": retrieved,
        "placeValues": place_values,
        "subjectConcepts": _subject_concepts(cho),
    }
    record["contentHash"] = sha256_text(canonical_json({key: record[key] for key in HASH_FIELDS}))
    return record, shapes


def _literal_text(item: object) -> str | None:
    if isinstance(item, str):
        return item
    if isinstance(item, dict) and isinstance(item.get("@value"), str):
        return item["@value"]
    return None


def run(source: str, directory: Path = SAMPLES_DIR, retrieved: str | None = None) -> dict:
    """Write the canonical records of a sample and return the stage report."""
    sample = canonical_sample(source)
    retrieved = retrieved or export_date()
    errors, shapes, providers, count = [], Counter(), Counter(), 0

    def rows() -> Iterator[dict]:
        nonlocal count
        for line in read_sample(sample, directory):
            try:
                record, seen = canonical_record(line, retrieved)
            except (KeyError, TypeError, ValueError) as exc:
                errors.append({"id": line.get("kp_id"), "error": f"{type(exc).__name__}: {exc}"})
                continue
            shapes.update(seen)
            providers[record["provider"]] += 1
            count += 1
            yield record

    path = sample_out(sample) / "records.jsonl"
    write_jsonl(path, rows())
    return {
        "sample": sample,
        "records": count,
        "retrieved": retrieved,
        "retrievedFrom": "HTTP Last-Modified of data/raw/records_export_full.tar.gz",
        "providers": dict(sorted(providers.items())),
        "placeValueShapes": dict(sorted(shapes.items())),
        "errors": errors,
        "output": display_path(path),
    }
