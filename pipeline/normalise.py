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

Preview rule (knowledge/plan.md, Material): the image is shown when its
rights (those `isShownBy` states, else the thumbnail's, else the
aggregation's) fall in a shown row of the rights table (SHOWN_RIGHTS); a
CC-licensed image carries an attribution line. The preview URL is the
export's `object` thumbnail, else the `isShownBy` URL. Every record carries
the image rights as `objectRightsUri` and the CC0 metadata licence.

IIIF rule (task IIIF-01): behind the rights gate, the IIIF fields follow the
probed endpoint table `data/spacetime/iiif/services.json`
(`pipeline/iiif_probe.py`), read offline. A record keeps `iiifService` with
`iiifImageApi` only where its provider's probed service works, and
`iiifManifest` only where the probed manifests loaded. Where the delivered
service fails but the manifest declares a working service of its own (ÖNB,
Phaidra, Belvedere), `rule:iiif-manifest-service` keeps the manifest alone.
Without the table the fields stay as delivered and the report says so.
`iiifDelivered` keeps the delivered service and manifest of every shown image
unfiltered; the probe reads it from this stage's output.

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
from pipeline.iiif_probe import IIIF_OUT, lookup, provider_view
from pipeline.values import (
    as_list,
    canonical_authority,
    entity_uris,
    labels_of,
    literal,
    provider_name,
    resource_id,
    text_of,
    texts,
)
from schema.producers import EDM_TYPES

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
# The image rule, one gate: the rights table of knowledge/plan.md, Material. An image
# is shown under Public Domain Mark, CC0, every CC BY licence (BY, BY-SA, BY-NC,
# BY-NC-SA, BY-ND, BY-NC-ND; the CC ones with an attribution line, ND ones unchanged)
# and rightsstatements NoC-NC; not under InC, InC-EDU, NKC, any other or a missing
# statement, where only the link to the institution's page remains.
SHOWN_RIGHTS = re.compile(
    r"creativecommons\.org/(?:publicdomain/(?:zero|mark)/|licenses/by(?:-nc)?(?:-sa|-nd)?/)"
    r"|rightsstatements\.org/vocab/NoC-NC/"
)
CC_LICENCE = re.compile(r"creativecommons\.org/licenses/")
# Kulturpool publishes the metadata of every record under CC0 (knowledge/plan.md, Material).
METADATA_RIGHTS = "http://creativecommons.org/publicdomain/zero/1.0/"


IIIF_TABLE = IIIF_OUT / "services.json"
IIIF_MANIFEST_RULE = "rule:iiif-manifest-service"


def load_iiif_table(path: Path = IIIF_TABLE) -> dict | None:
    """The probed IIIF endpoint table, or None where the probe has not run."""
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def iiif_fields(service: str | None, manifest: str | None, provider: str, table: dict | None) -> dict:
    """IIIF fields of a shown image by the probed endpoint table, and the decision that set them.

    `provider` is the collection id `kp:collection/<slug>`. Without a table the
    delivered values pass unchanged and no Image API version is claimed.
    """
    out = {"iiifService": None, "iiifImageApi": None, "iiifManifest": None, "iiifDecision": None}
    if table is None:
        return out | {"iiifService": service, "iiifManifest": manifest, "iiifDecision": "no-table" if service or manifest else None}
    if service:
        entry = lookup(table, service)
        if entry is None:
            return out | {"iiifDecision": "service-unprobed"}
        view = provider_view(entry, provider)
        kept_manifest = manifest if view.get("manifestOk") else None
        if view["working"]:
            return out | {"iiifService": service, "iiifImageApi": view["imageApi"], "iiifManifest": kept_manifest,
                          "iiifDecision": "service-working"}  # fmt: skip
        if kept_manifest and (view.get("manifestService") or {}).get("working"):
            return out | {"iiifManifest": kept_manifest, "iiifDecision": IIIF_MANIFEST_RULE}
        return out | {"iiifDecision": "service-not-working"}
    if manifest:
        entry = lookup(table, manifest, "manifestOnly")
        if entry is not None and provider_view(entry, provider).get("manifestOk"):
            return out | {"iiifManifest": manifest, "iiifDecision": "manifest-only"}
        return out | {"iiifDecision": "manifest-not-ok"}
    return out


def canonical_sample(source: str) -> str:
    return ALIASES.get(source, source)


def sample_files(sample: str, directory: Path = SAMPLES_DIR) -> list[Path]:
    files = sorted((directory / "S3").glob("*.jsonl.gz")) if sample == "S3" else [directory / f"{sample}.jsonl"]
    missing = [f for f in files if not f.exists()]
    if not files or missing:
        raise SystemExit(f"ERROR sample {sample} is missing ({missing or directory / 'S3'}). Run scripts/sample.py.")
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


def _attribution(content: dict, cho: dict, image_rights: str | None, provider: str) -> str | None:
    """Attribution line for a CC-licensed image: title, creator, institution, licence with its URI.

    The creator is the image's own creator or rights holder where the web
    resource names one, else the object's creator.
    """
    if not image_rights or not CC_LICENCE.search(image_rights):
        return None
    shown = next((i for i in as_list(content.get("isShownBy")) if isinstance(i, dict)), None)
    holder = next(iter(texts(shown.get("creator")) or texts(shown.get("dcRights"))), None) if shown else None
    creator = holder or next(iter(texts(cho.get("creator"))), None)
    title = next(iter(texts(cho.get("title"))), None)
    parts = [title, creator, provider if provider != creator else None, f"{rights_name(image_rights)} ({image_rights})"]
    return ", ".join(p for p in parts if p)


def _web_resources(content: dict) -> dict:
    """URL strings of the preview, its IIIF image service and IIIF manifest, and the image rights.

    The preview is the `object` thumbnail, else the `isShownBy` image. The
    image rights are those the `isShownBy` resource states, else those of the
    `object` thumbnail, else the aggregation's (knowledge/data-model.md,
    Record: kp:objectRightsUri). Both `object` and `isShownBy` may be plain URLs
    or WebResource dicts (Albertina, WIFAR, Belvedere deliver dicts with
    `hasService` and `isReferencedBy`).
    """
    out: dict = {
        "preview": None,
        "rights": None,
        "iiifService": None,
        "iiifManifest": None,
    }
    for key in ("isShownBy", "object"):
        for item in as_list(content.get(key)):
            if out["rights"] is None and isinstance(item, dict) and isinstance(item.get("edmRights"), str):
                out["rights"] = item["edmRights"]
    if out["rights"] is None and isinstance(content.get("edmRights"), str):
        out["rights"] = content["edmRights"]
    for key in ("object", "isShownBy"):
        for item in as_list(content.get(key)):
            url = resource_id(item)
            if not url:
                continue
            if out["preview"] is None:
                out["preview"] = url
            if isinstance(item, dict):
                out["iiifService"] = out["iiifService"] or resource_id(item.get("hasService"))
                out["iiifManifest"] = out["iiifManifest"] or resource_id(item.get("isReferencedBy"))
    return out


def preview_allowed(image_rights: str | None) -> bool:
    """Whether the image may be shown, by the rights table of knowledge/plan.md, Material (SHOWN_RIGHTS)."""
    return bool(image_rights) and bool(SHOWN_RIGHTS.search(image_rights))


def rights_class(uri: str | None) -> str:
    """The row of the rights table a rights URI falls in, for the stage report."""
    if not uri:
        return "missing"
    name = rights_name(uri)
    return re.sub(r" [\d.]+$", "", name) if name != uri else "other"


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


def _object_types(cho: dict) -> tuple[str | None, list[str]]:
    """Return the EDM category and the ordered, verbatim Dublin Core vocabulary."""
    edm_values = {value.upper() for value in texts(cho.get("edmType"))} & EDM_TYPES
    edm_type = next(iter(edm_values)) if len(edm_values) == 1 else None
    dc_types = []
    for value in as_list(cho.get("dcType")):
        if item := literal(value):
            dc_types.append(item[0])
        elif isinstance(value, dict):
            dc_types.extend(label for label, _ in labels_of(value))
            if identifier := resource_id(value):
                dc_types.append(identifier)
    return edm_type, list(dict.fromkeys(value for value in dc_types if value.strip()))


def source_type_concepts(cho: dict) -> list[dict]:
    """Project edm:hasType values with their original positions and language tags."""
    value = cho.get("hasType")
    concepts = []
    for index, item in enumerate(as_list(value)):
        path = ["content", "aggregatedCHO", "hasType"]
        if isinstance(value, list):
            path.append(index)
        if supplied := literal(item):
            label, language = supplied
            if label.strip():
                concepts.append({"sourcePath": path, "id": None, "labels": [
                    {"value": label, "language": language}
                ]})
        elif isinstance(item, dict):
            identifier = next(
                (item[key] for key in ("id", "@id") if isinstance(item.get(key), str) and item[key].strip()),
                None,
            )
            labels = [{"value": label, "language": language} for label, language in labels_of(item)]
            if identifier or labels:
                concepts.append({"sourcePath": path, "id": identifier, "labels": labels})
    return concepts


def raw_fields(line: dict) -> dict:
    """Source text fields and object types directly from an export line's aggregatedCHO.

    Stage 7 checks every verbatim against these values, so a stage-1 record
    that drifted from the export cannot carry a statement (REVIEW-02 R3).
    Text values use the same normaliser as canonical_record. Stage 7 takes the
    two object types directly from this raw join, including for older stage-1 outputs.
    """
    cho = line["content"].get("aggregatedCHO") or {}
    places, _ = _place_values(cho)
    fields = {field: texts(cho.get(field)) for field in ("title", "description", "subject", "coverage")}
    for field in ("spatial", "currentLocation"):
        fields[field] = [v["label"] for v in places if v["field"] == field]
    # The date strings, as canonical_record reads them, for the check of each span's kp:original.
    fields["dates"] = {f: [t for item in as_list(cho.get(f)) if (t := _literal_text(item)) is not None] for f in DATE_FIELDS}
    fields["edmType"], fields["dcType"] = _object_types(cho)
    fields["hasType"] = source_type_concepts(cho)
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


def _creator_lifespans(cho: dict) -> list[dict]:
    """The life dates each creator entity states: begin/end (Wien Museum, Keltenmuseum,
    Salzburg Museum), `date` (Nationalbibliothek "1726-1801") or `biographicalInformation`
    (Albertina "Wien 1858 - 1940 Wien"), with the creator's label. Stage 3 reads them."""
    out = []
    for item in as_list(cho.get("creator")):
        if not isinstance(item, dict) or "@value" in item:
            continue
        values = [v for key in ("begin", "end") for v in texts(item.get(key)) if v.strip()]
        values = values or texts(item.get("date")) or texts(item.get("biographicalInformation"))
        if values:
            out.append({"label": text_of(item)[0] or item.get("id"), "values": values})
    return out


def canonical_record(line: dict, retrieved: str, iiif_table: dict | None = None) -> tuple[dict, Counter]:
    """One canonical record from an export line, and the value shapes it showed."""
    content = line["content"]
    cho = content.get("aggregatedCHO") or {}
    provider = provider_name(content)
    place_values, shapes = _place_values(cho)
    resources = _web_resources(content)
    image_rights = resources["rights"]
    shown = preview_allowed(image_rights)
    # The rights gate comes first: a hidden image carries no IIIF field at all.
    iiif = (
        iiif_fields(resources["iiifService"], resources["iiifManifest"], f"kp:collection/{slugify(provider)}", iiif_table)
        if shown
        else iiif_fields(None, None, "", None)
    )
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
        "iiifService": iiif["iiifService"],
        "iiifImageApi": iiif["iiifImageApi"],
        "iiifManifest": iiif["iiifManifest"],
        "iiifDecision": iiif["iiifDecision"],
        # The delivered IIIF values of a shown image, before the table filters them: the probe
        # reads these, so a rerun of the probe on filtered records cannot shrink its own input.
        "iiifDelivered": (
            {"service": resources["iiifService"], "manifest": resources["iiifManifest"]}
            if shown and (resources["iiifService"] or resources["iiifManifest"])
            else None
        ),
        # The rights of the image decide what is shown; name and URI describe the same statement.
        "objectRights": rights_name(image_rights),
        "objectRightsUri": image_rights,
        "metadataRights": METADATA_RIGHTS,
        "attribution": _attribution(content, cho, image_rights, provider) if shown else None,
        "retrieved": retrieved,
        "exportDate": retrieved,
        "placeValues": place_values,
        "subjectConcepts": _subject_concepts(cho),
        "hasType": source_type_concepts(cho),
        "creatorLifespans": _creator_lifespans(cho),
    }
    record["contentHash"] = sha256_text(canonical_json({key: record[key] for key in HASH_FIELDS}))
    return record, shapes


def _literal_text(item: object) -> str | None:
    if isinstance(item, str):
        return item
    if isinstance(item, dict) and isinstance(item.get("@value"), str):
        return item["@value"]
    return None


def run(source: str, directory: Path = SAMPLES_DIR, retrieved: str | None = None, iiif_path: Path = IIIF_TABLE) -> dict:
    """Write the canonical records of a sample and return the stage report."""
    sample = canonical_sample(source)
    retrieved = retrieved or export_date()
    iiif_table = load_iiif_table(iiif_path)
    iiif_decisions: dict[str, Counter] = {}
    errors, shapes, providers, count = [], Counter(), Counter(), 0
    previews: dict[str, Counter] = {}

    def rows() -> Iterator[dict]:
        nonlocal count
        for line in read_sample(sample, directory):
            try:
                record, seen = canonical_record(line, retrieved, iiif_table)
            except (KeyError, TypeError, ValueError) as exc:
                errors.append({"id": line.get("kp_id"), "error": f"{type(exc).__name__}: {exc}"})
                continue
            shapes.update(seen)
            allowed = preview_allowed(record["objectRightsUri"])
            shown = "shown" if record["preview"] else ("no-image" if allowed else "hidden")
            previews.setdefault(rights_class(record["objectRightsUri"]), Counter())[shown] += 1
            providers[record["provider"]] += 1
            if record["iiifDecision"]:
                key = record["iiifDecision"] + (f" (Image API {record['iiifImageApi']})" if record["iiifImageApi"] else "")
                iiif_decisions.setdefault(record["provider"], Counter())[key] += 1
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
        "previewsByRights": {k: dict(sorted(v.items())) for k, v in sorted(previews.items())},
        "iiif": {
            # Without the table the delivered IIIF values pass unchecked.
            "table": display_path(iiif_path) if iiif_table else f"missing: {display_path(iiif_path)}",
            "tableSha256": sha256_text(canonical_json(iiif_table)) if iiif_table else None,
            "rules": [IIIF_MANIFEST_RULE],
            "decisionsByProvider": {k: dict(sorted(v.items())) for k, v in sorted(iiif_decisions.items())},
        },
        "errors": errors,
        "output": display_path(path),
    }
