"""Audit the S3 catalogue against the frozen Kulturpool archive (flat script pipeline).

Run python -m analysis.s3_type_audit from the repository root. Read only the
shards referenced by the catalogue. Record counts use distinct object IDs.
"""

import csv
import gzip
import hashlib
import json
import tarfile
from collections import Counter
from pathlib import Path

from pipeline.normalise import _object_types
from pipeline.values import as_list, pref_label
from scripts.sample import EXPORT, is_open, text

SITE = Path("data/site/full-open/data")
OUT = Path("data/site/qa/s3-type-audit")
GENERIC = {
    "image",
    "text",
    "sound",
    "video",
    "3d",
    "objekt",
    "object",
    "bild",
    "museumsobjekt",
    "historisches artefakt",
}


def save_table(name: str, header: tuple, rows: list) -> None:
    with (OUT / name).open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    manifest_path = SITE / "workspace.json"
    manifest_bytes = manifest_path.read_bytes()
    catalogue = json.loads(manifest_bytes)
    if catalogue["sample"] != "S3":
        raise ValueError("Expected the S3 catalogue")
    remaining = {}
    totals = Counter()
    for collection in catalogue["collections"]:
        provider = collection["name"]
        for path in collection["details"]:
            shard = json.loads((SITE / path).read_bytes())
            if shard["buildVersion"] != catalogue["buildVersion"]:
                raise ValueError(f"Stale detail shard {path}")
            for uid, obj in shard["objects"].items():
                if uid in remaining or obj["collectionId"] != collection["id"]:
                    raise ValueError(f"Unexpected workspace identity {uid}")
                fields = tuple((e["sourceField"], e["value"]) for e in obj["rawTypes"])
                unknown = obj["types"] == ["undetermined"]
                remaining[uid] = (provider, unknown, fields)
                totals[provider] += 1
        if totals[provider] != collection["count"]:
            raise ValueError(f"Collection count differs for {provider}")

    groups = Counter()
    values = Counter()
    examples = {}
    mismatches = []
    raw_shapes = Counter()
    raw_keys = Counter()
    missing_shapes = Counter()
    extra_types = Counter()
    extra_examples = {}
    pairs = Counter()
    with (
        gzip.open(EXPORT, "rb") as stream,
        tarfile.open(fileobj=stream, mode="r|") as archive,
    ):
        for member in archive:
            if not member.isfile() or not member.name.endswith(".jsonl"):
                continue
            with archive.extractfile(member) as records:
                for line in records:
                    row = json.loads(line)
                    content = row["content"]
                    if not is_open(content.get("edmRights")):
                        continue
                    uid = row["kp_id"]
                    provider, unknown, workspace = remaining.pop(uid)
                    if provider != (
                        text(content.get("dataProvider")) or row["institution_id"]
                    ):
                        raise ValueError(f"Provider mismatch for {uid}")
                    cho = content["aggregatedCHO"]
                    edm, dc = _object_types(cho)
                    expected = ([("edm:type", edm)] if edm else []) + [
                        ("dc:type", v) for v in dc
                    ]
                    if set(expected) != set(workspace):
                        mismatches.append(
                            (uid, provider, json.dumps(expected), json.dumps(workspace))
                        )
                    if not unknown:
                        continue
                    raw_keys.update(k for k in cho if "type" in k.lower())
                    for v in (
                        cho.get("dcType", [])
                        if isinstance(cho.get("dcType"), list)
                        else [cho.get("dcType")]
                    ):
                        raw_shapes[
                            type(v).__name__
                            if not isinstance(v, dict)
                            else ",".join(sorted(v))
                        ] += 1
                    category = "specific or other"
                    if not dc:
                        category = "missing dc:type"
                        shape = (
                            json.dumps(cho["dcType"], ensure_ascii=False)
                            if "dcType" in cho
                            else "(absent)"
                        )
                        missing_shapes[provider, shape] += 1
                    elif all(v.casefold().strip() in GENERIC for v in dc):
                        category = "generic dc:type only"
                    groups[provider, category] += 1
                    pairs[provider, tuple(sorted(dc))] += 1
                    concepts = set()
                    for item in as_list(cho.get("hasType")):
                        if isinstance(item, dict):
                            concept = (
                                item.get("id", ""),
                                pref_label(item)[0] or text(item),
                            )
                        else:
                            concept = ("", str(item))
                        concepts.add(concept)
                    for identifier, label in concepts:
                        key = (provider, category, identifier, label)
                        extra_types[key] += 1
                        extra_examples.setdefault(key, (uid, text(cho.get("title"))))
                    for field, literal in expected or [("none", "")]:
                        key = (provider, field, literal)
                        values[key] += 1
                        if key not in examples:
                            examples[key] = (uid, text(cho.get("title")))
    if remaining or manifest_path.read_bytes() != manifest_bytes:
        raise ValueError("Incomplete join or catalogue changed during audit")
    OUT.mkdir(parents=True, exist_ok=True)
    cats = ("missing dc:type", "generic dc:type only", "specific or other")
    save_table(
        "institutions.csv",
        ("institution", "total", "undetermined", *cats),
        [
            (p, n, sum(groups[p, c] for c in cats), *(groups[p, c] for c in cats))
            for p, n in totals.items()
        ],
    )
    save_table(
        "original-values.csv",
        ("institution", "field", "literal", "objects", "example_id", "example_title"),
        [(*key, n, *examples[key]) for key, n in values.most_common()],
    )
    save_table(
        "dc-combinations.csv",
        ("institution", "dc_values_json", "objects"),
        [
            (p, json.dumps(dc, ensure_ascii=False), n)
            for (p, dc), n in pairs.most_common()
        ],
    )
    save_table(
        "differences.csv",
        ("id", "institution", "raw_normalized", "workspace"),
        mismatches,
    )
    save_table(
        "missing-shapes.csv",
        ("institution", "raw_dc_json_or_absent", "objects"),
        [(*k, n) for k, n in missing_shapes.most_common()],
    )
    save_table(
        "has-type.csv",
        (
            "institution",
            "dc_stratum",
            "identifier",
            "preferred_label",
            "objects",
            "example_id",
            "example_title",
        ),
        [(*k, n, *extra_examples[k]) for k, n in extra_types.most_common()],
    )
    with EXPORT.open("rb") as archive:
        digest = hashlib.file_digest(archive, "sha256").hexdigest()
    summary = {
        "build": catalogue["buildVersion"],
        "mapping": catalogue["mappingVersion"],
        "archive_sha256": digest,
        "catalogue_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "objects_joined": sum(totals.values()),
        "undetermined": groups.total(),
        "normalized_type_mismatches": len(mismatches),
        "residual_raw_type_keys": raw_keys,
        "residual_dc_item_shapes_including_absence": raw_shapes,
        "generic_dc_literals_casefolded": sorted(GENERIC),
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
