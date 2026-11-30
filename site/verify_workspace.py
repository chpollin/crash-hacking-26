"""Read-only workspace export audit for the static site script pipeline.

Read a workspace catalog, its immutable shards, the source sample, and the graph.
Read expected S3 IDs and OPEN denominators directly from the frozen nightly
archive. Check S2 IDs against its raw sample and their archive membership.
Recompute version and shard hashes and write a separate report. Run from the
repository root with `python -X utf8 site/verify_workspace.py S2` or `S3`.
"""

import argparse
import gzip
import hashlib
import json
import re
import sys
import tarfile
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.sample import OPEN_RIGHTS, is_open, text

DEFAULT_ARCHIVE = Path("data/raw/records_export_full.tar.gz")
QA_DIR = Path("data/site/qa")


def strict_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def compact(data: object) -> bytes:
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def fingerprint(data: object) -> bytes:
    return hashlib.sha256(compact(data)).digest()[:16]


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def lines(path: Path) -> Iterator[Any]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        for record in stream:
            if record.strip():
                yield json.loads(record)


def _provider(row: dict) -> str:
    content = row.get("content") or {}
    return text(content.get("dataProvider")) or row.get("institution_id") or "unknown"


def _record_providers(rows: Iterator[dict], source: Path) -> dict[str, str]:
    records = {}
    for row in rows:
        uid = row["kp_id"]
        if uid in records:
            raise ValueError(f"{source}: duplicate record {uid}")
        records[uid] = _provider(row)
    if not records:
        raise ValueError(f"{source}: no records")
    return records


def _open_rows(path: Path) -> Iterator[dict]:
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith(".jsonl"):
                continue
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError(f"{path}: cannot read {member.name}")
            with stream:
                for line in stream:
                    row = json.loads(line)
                    content = row.get("content") or {}
                    if is_open(content.get("edmRights"), allowed=OPEN_RIGHTS):
                        yield row


def valid_http(value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    parts = urlsplit(value)
    return parts.scheme in {"http", "https"} and bool(parts.hostname)


def graph_evidence(node: dict, type_rules: dict) -> list:
    return [
        node.get("schema:name"),
        node["schema:url"],
        node["kp:objectRightsUri"],
        node["kp:metadataRights"],
        node.get("kp:objectRights"),
        node.get("kp:attribution"),
        node.get("kp:retrieved"),
        node.get("kp:preview"),
        node.get("kp:dateGap"),
        node.get("kp:timeSpans", []),
        node.get("kp:statements", []),
        *mapped_types(node, type_rules),
    ]


def detail_evidence(detail: dict) -> list:
    image = detail.get("image") or {}
    return [
        detail["title"],
        detail["sourceUrl"],
        detail["rightsUrl"],
        detail["metadataRights"],
        detail.get("rights"),
        detail.get("attribution"),
        detail.get("retrieved"),
        image.get("url"),
        detail.get("dateGap"),
        detail.get("timeSpans", []),
        detail.get("statements", []),
        detail["rawTypes"],
        detail["typeEvidence"],
    ]


def mapped_types(node: dict, type_rules: dict) -> tuple[list, list]:
    provider = node["schema:provider"].removeprefix("kp:collection/")
    original, normalized = [], []
    for field, graph_key in (("edm:type", "kp:edmType"), ("dc:type", "kp:dcType")):
        values = node.get(graph_key)
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, list):
            continue
        for value in dict.fromkeys(
            value for value in values if isinstance(value, str) and value.strip()
        ):
            raw = {"sourceField": field, "value": value}
            original.append(raw)
            rule = type_rules.get((provider, field, value)) or type_rules.get(
                ("*", field, value)
            )
            if rule is not None:
                normalized.append(rule)
    return original, normalized


def portable_record(record: dict) -> list:
    place = (
        "id",
        "label",
        "role",
        "status",
        "identityStatus",
        "origin",
        "review",
        "ref",
        "lat",
        "lon",
        "coordinateSource",
    )
    person = place[:-3]
    claims = [
        [{k: row.get(k) for k in keys} for row in record[array]]
        for array, keys in (("places", place), ("people", person))
    ]
    time = record["time"]
    time_fields = ("start", "end", "raw", "role", "status", "origin", "review", "ref")
    time = {key: time.get(key) for key in time_fields} if time else None
    return [record["title"], record["types"], time, *claims]


def verify(stage: str, archive: Path) -> int:
    full = stage == "S3"
    data = Path("data/site/full-open/data" if full else "site/data")
    graph = Path("data/graph") / stage
    normalized = Path("data/spacetime") / stage / "records.jsonl"
    sample = Path("data/samples/S2.jsonl")
    mapping = json.loads(
        Path("site/workspace_types.json").read_bytes(), object_pairs_hook=strict_object
    )
    type_rules = {
        (rule["provider"], rule["sourceField"], rule["value"]): rule
        for rule in mapping["rules"]
    }
    if len(type_rules) != len(mapping["rules"]):
        raise ValueError("site/workspace_types.json: duplicate type rule")
    manifest_file = data / "workspace.json"
    manifest_payload = manifest_file.read_bytes()
    m = json.loads(manifest_payload, object_pairs_hook=strict_object)
    version = m["buildVersion"]
    valid_types = {item["id"] for item in m["types"]}
    valid_fields = {item["id"] for item in m["fields"]}
    archive_records = _record_providers(_open_rows(archive), archive)
    expected = archive_records if full else _record_providers(lines(sample), sample)
    full_counts = Counter(archive_records.values())
    problems = Counter()
    examples = defaultdict(list)
    stats = Counter()

    def check(condition: Any, name: str, key: Any) -> None:
        if not condition:
            problems[name] += 1
            if len(examples[name]) < 10:
                examples[name].append(key)

    def check_profile(
        profile: dict, present: Counter, resolved: Counter, count: int, label: Any
    ) -> None:
        check(set(profile) == valid_fields, "profile fields", label)
        for field in valid_fields:
            row = profile[field]
            check(
                0 <= row["resolved"] <= row["present"] <= count,
                "profile bounds",
                [label, field],
            )
            check(
                row["resolved"] == resolved[field] and row["present"] == present[field],
                "profile count",
                [label, field],
            )

    def check_types(row: dict, uid: str) -> None:
        types = row["types"]
        check(
            isinstance(types, list)
            and bool(types)
            and types == sorted(set(types))
            and (
                types == ["undetermined"]
                or (set(types) <= valid_types and "undetermined" not in types)
            ),
            "invalid types",
            uid,
        )

    seen_paths = set()
    shard_bytes = Counter()

    def shard(pointer: str, kind: str) -> dict:
        match = re.fullmatch(rf"workspace/{kind}-([0-9a-f]{{32}})\.json", pointer)
        if match is None:
            raise ValueError(f"{manifest_file}: invalid {kind} pointer {pointer!r}")
        check(pointer not in seen_paths, "pointer duplicated", pointer)
        seen_paths.add(pointer)
        payload = (data / pointer).read_bytes()
        check(
            hashlib.sha256(payload).hexdigest()[:32] == match[1],
            "shard hash",
            pointer,
        )
        result = json.loads(payload, object_pairs_hook=strict_object)
        check(result["buildVersion"] == version, "shard version", pointer)
        stats[kind + "Shards"] += 1
        shard_bytes[kind] += len(payload)
        return result

    if not full:
        for uid, provider in expected.items():
            check(
                archive_records.get(uid) == provider, "sample archive membership", uid
            )
    del archive_records
    check(
        m["schemaVersion"] == 1 and m["sample"] == stage and not m["testData"],
        "manifest version or scope",
        stage,
    )
    check(bool(re.fullmatch(r"[a-f0-9]{24}", version)), "buildVersion syntax", version)
    raw_paths = sorted(Path("data/samples/S3").glob("*.jsonl.gz")) if full else [sample]
    graph_paths = sorted(
        p for p in graph.iterdir() if p.suffix in {".jsonl", ".jsonld"}
    )
    recipe = [
        Path("site/build_workspace.py"),
        Path("site/build_site_data.py"),
        Path("site/workspace_evidence.py"),
        Path("site/workspace_types.json"),
        Path("pipeline/_common.py"),
        Path("pipeline/normalise.py"),
        Path("pipeline/places.py"),
        Path("pipeline/roles.py"),
        Path("pipeline/timespan.py"),
        Path("schema/producers.py"),
        normalized,
        data / "bins.json",
        Path("site/workspace_people.py"),
        *raw_paths,
        *graph_paths,
    ]
    derived_version = hashlib.sha256(
        compact([(p.name, file_hash(p)) for p in recipe])
    ).hexdigest()[:24]
    check(
        derived_version == version,
        "input buildVersion mismatch",
        [derived_version, version],
    )

    provider_counts = Counter(expected.values())
    collections = {c["id"]: c for c in m["collections"]}
    check(
        len(collections) == len(m["collections"]) == len(provider_counts),
        "collection coverage",
        len(collections),
    )
    check(
        {row["name"]: row["count"] for row in collections.values()}
        == dict(provider_counts),
        "collection denominators",
        len(collections),
    )
    check(
        len(valid_types) == len(m["types"]) and len(valid_fields) == len(m["fields"]),
        "duplicate field or type definition",
        stage,
    )
    check(
        m.get("coverageScope") == ("full-open" if full else "open-sample")
        and m.get("fullOpenRecords") == sum(full_counts.values()),
        "OPEN scope or denominator",
        stage,
    )
    check(
        {row["name"]: row.get("fullOpenRecords") for row in collections.values()}
        == full_counts,
        "OPEN collection denominators",
        stage,
    )
    lookup = {}
    detail_sources = {}
    raw_people = defaultdict(list)

    for collection in collections.values():
        cid = collection["id"]
        details_by_number = defaultdict(dict)
        collection_members = {}
        field_counts = Counter()
        resolved_counts = Counter()
        subset_present = defaultdict(Counter)
        subset_resolved = defaultdict(Counter)
        subset_counts = Counter()
        types_count = Counter()
        for page, pointer in enumerate(collection["index"]):
            index_shard = shard(pointer, "index")
            rows = index_shard["objects"]
            if index_shard.get("encoding") == "tuple-v1":
                check(
                    index_shard["collectionId"] == cid,
                    "index shard collection identity",
                    pointer,
                )
                names = (
                    "id",
                    "title",
                    "sortTitle",
                    "types",
                    "fields",
                    "resolvedFields",
                    "time",
                    "places",
                    "people",
                    "detail",
                )
                check(
                    all(
                        isinstance(row, list) and len(row) == len(names) for row in rows
                    ),
                    "tuple-v1 row shape",
                    pointer,
                )
                rows = [
                    {"collectionId": cid, **dict(zip(names, row, strict=True))}
                    for row in rows
                ]
            check(0 < len(rows) <= 4096, "index page bound", [cid, page])
            for item in rows:
                uid = item["id"]
                check(uid not in lookup, "duplicate canonical ID", uid)
                check(
                    collection["name"] == expected.get(uid)
                    and item["collectionId"] == cid,
                    "ID provider mismatch",
                    uid,
                )
                check(
                    isinstance(item["detail"], int)
                    and not isinstance(item["detail"], bool)
                    and 0 <= item["detail"] < len(collection["details"]),
                    "invalid detail pointer",
                    uid,
                )
                lookup[uid] = (cid, page)
                details_by_number[item["detail"]][uid] = fingerprint(
                    portable_record(item)
                )
                title = item["title"]
                check(
                    item["sortTitle"]
                    == (
                        unicodedata.normalize("NFKC", title).casefold()
                        if title
                        else None
                    ),
                    "sort title mismatch",
                    uid,
                )
                check_types(item, uid)
                keys = tuple(item["types"])
                collection_members[uid] = keys
                fields = set(item["fields"])
                resolved = set(item["resolvedFields"])
                check(
                    len(fields) == len(item["fields"])
                    and len(resolved) == len(item["resolvedFields"])
                    and resolved <= fields <= valid_fields,
                    "index fields",
                    uid,
                )
                field_counts.update(fields)
                resolved_counts.update(resolved)
                subset_present[keys].update(fields)
                subset_resolved[keys].update(resolved)
                subset_counts[keys] += 1
                types_count.update(keys)
        check(
            len(collection_members) == collection["count"],
            "collection physical count",
            cid,
        )
        check(
            dict(types_count) == collection["typeCounts"], "collection type count", cid
        )
        check_profile(
            collection["profile"],
            field_counts,
            resolved_counts,
            collection["count"],
            cid,
        )
        for number, pointer in enumerate(collection["details"]):
            details = shard(pointer, "detail")["objects"]
            referenced = details_by_number[number]
            check(
                0 < len(details) <= 128 and details.keys() == referenced.keys(),
                "detail pointer membership",
                pointer,
            )
            for uid, item in details.items():
                check(uid not in detail_sources, "duplicate detail ID", uid)
                check(
                    item["id"] == uid
                    and item["collectionId"] == cid
                    and referenced.get(uid) == fingerprint(portable_record(item)),
                    "index detail disagreement",
                    uid,
                )
                check_types(item, uid)
                check(
                    item["kulturpoolUrl"] == "https://kulturpool.at/objekte/" + uid
                    and valid_http(item["sourceUrl"])
                    and valid_http(item["rightsUrl"])
                    and valid_http(item["metadataRights"]),
                    "source link",
                    uid,
                )
                check(
                    isinstance(item["typeEvidence"], list)
                    and isinstance(item["rawTypes"], list),
                    "type evidence shape",
                    uid,
                )
                check(
                    item["types"]
                    == (
                        sorted({entry["id"] for entry in item["typeEvidence"]})
                        or ["undetermined"]
                    ),
                    "type evidence mapping",
                    uid,
                )
                image = item.get("image")
                if image:
                    check(
                        valid_http(image["url"])
                        and image["rightsUrl"] == item["rightsUrl"]
                        and image["rights"] == item["rights"],
                        "image rights",
                        uid,
                    )
                    if image.get("derivatives") is False:
                        check(
                            not image.get("iiifService")
                            and not image.get("iiifManifest"),
                            "derivative image link",
                            uid,
                        )
                assertions = {
                    row["@id"]: row for row in item["statements"] if row.get("@id")
                }
                for kind in ("places", "people"):
                    for claim in item[kind]:
                        if (
                            kind == "people"
                            and claim["producer"] == "rule:workspace-source-person-v1"
                        ):
                            raw_people[uid].append(claim)
                            stats["rawPeopleClaims"] += 1
                            continue
                        ref = assertions.get(claim["ref"])
                        check(
                            ref is not None,
                            "claim no source statement",
                            [uid, claim["ref"]],
                        )
                        if ref is not None:
                            check(
                                (
                                    claim["sourceField"],
                                    claim["value"],
                                    claim["producer"],
                                    claim["run"],
                                    claim["review"],
                                )
                                == (
                                    ref.get("kp:sourceField"),
                                    ref.get("kp:verbatim"),
                                    ref.get("kp:producer"),
                                    ref.get("kp:run"),
                                    ref.get("kp:humanVerified") is True,
                                ),
                                "claim source statement mismatch",
                                [uid, claim["ref"]],
                            )
                        if kind == "places":
                            lat, lon, reference = (
                                claim["lat"],
                                claim["lon"],
                                claim["coordinateSource"],
                            )
                            check(
                                (lat is None and lon is None and reference is None)
                                or (
                                    claim["id"]
                                    and type(lat) in {int, float}
                                    and -90 <= lat <= 90
                                    and type(lon) in {int, float}
                                    and -180 <= lon <= 180
                                    and valid_http(reference)
                                ),
                                "place coordinate provenance",
                                [uid, claim["ref"]],
                            )
                time = item["time"]
                if time is not None:
                    check(
                        type(time["start"]) is int
                        and type(time["end"]) is int
                        and time["start"] <= time["end"]
                        and bool(time["sourceField"]),
                        "time index range or source",
                        uid,
                    )
                detail_sources[uid] = fingerprint(detail_evidence(item))
        candidates = shard(collection["candidates"], "candidate")
        check(
            len(candidates["profiles"]) == len(subset_counts),
            "candidate subset count",
            cid,
        )
        seen_subsets = set()
        for profile in candidates["profiles"]:
            key = tuple(profile["types"])
            check(
                key not in seen_subsets
                and collection_members.get(profile["id"]) == key,
                "candidate subset exemplar",
                cid,
            )
            seen_subsets.add(key)
            check(
                profile["count"] == subset_counts[key],
                "candidate object count",
                [cid, list(key)],
            )
            check_profile(
                profile["profile"],
                subset_present[key],
                subset_resolved[key],
                subset_counts[key],
                [cid, list(key)],
            )
        for match in candidates["matches"]:
            key = tuple(match["types"])
            check(
                collection_members.get(match["id"]) == key
                and 0 < match["count"] <= subset_counts[key]
                and match["kind"] in {"place", "person", "time"}
                and bool(match["claims"]),
                "candidate match bounds",
                [cid, match["id"]],
            )
            stats["candidateMatches"] += 1

    directory = set()
    for prefix, pointer in sorted(m["ids"].items()):
        for uid, location in shard(pointer, "ids")["objects"].items():
            bucket = uid[:2].lower() if re.match(r"[0-9a-f]{2}", uid, re.I) else "_"
            check(
                prefix == bucket
                and uid not in directory
                and tuple(location) == lookup.get(uid),
                "global ID pointer",
                uid,
            )
            directory.add(uid)
    check(
        directory == lookup.keys() == detail_sources.keys() == expected.keys(),
        "source/canonical/detail/lookup exact ID coverage",
        stage,
    )

    graph_found = set()
    graph_providers = {
        row["@id"].removeprefix("kp:collection/"): row["schema:name"]
        for row in lines(graph / "entities.jsonld")
        if row["@id"].startswith("kp:collection/")
    }
    for path in graph.glob("records-*.jsonld"):
        assert path in graph_paths
        for node in lines(path):
            uid = node["schema:identifier"]
            cid = node["schema:provider"].removeprefix("kp:collection/")
            check(
                uid not in graph_found
                and lookup.get(uid, (None,))[0] == cid
                and expected.get(uid) == graph_providers.get(cid),
                "graph ID/provider",
                uid,
            )
            graph_found.add(uid)
            check(
                detail_sources.get(uid)
                == fingerprint(graph_evidence(node, type_rules)),
                "graph detail source or evidence differs",
                uid,
            )
    check(graph_found == expected.keys(), "graph ID exact coverage", stage)

    def raw_items(item: Any) -> list:
        return item if isinstance(item, list) else ([item] if item is not None else [])

    def raw_texts(item: Any) -> list[str]:
        return [
            v
            for i in raw_items(item)
            if isinstance(v := i.get("@value") if isinstance(i, dict) else i, str)
            and v.strip()
        ]

    if raw_people:
        for path in raw_paths:
            for record in lines(path):
                uid = record["kp_id"]
                if uid not in raw_people:
                    continue
                cho = record["content"]["aggregatedCHO"]
                for claim in raw_people.pop(uid):
                    field = claim["sourceField"]
                    match = re.fullmatch(
                        r"https://id\.kulturpool\.at/"
                        + re.escape(uid)
                        + r"/cho#(creator|contributor|subject)-([1-9][0-9]*)",
                        claim["ref"],
                    )
                    expected_values = raw_items(cho.get(field))
                    check(
                        match
                        and match[1] == field
                        and int(match[2]) <= len(expected_values),
                        "invalid raw person reference",
                        claim["ref"],
                    )
                    if not match or int(match[2]) > len(expected_values):
                        continue
                    entity = expected_values[int(match[2]) - 1]
                    check(
                        isinstance(entity, dict),
                        "raw person reference not entity",
                        claim["ref"],
                    )
                    if not isinstance(entity, dict):
                        continue
                    uri = entity.get("id") or entity.get("@id")
                    possible_labels = (
                        raw_texts(entity)
                        or raw_texts(entity.get("prefLabel"))
                        or raw_texts(entity.get("name"))
                    )
                    check(
                        claim["value"] in [*possible_labels, uri]
                        and claim["label"] == claim["value"]
                        and claim["origin"] == "institution"
                        and claim["status"] == "asserted"
                        and not claim["review"],
                        "raw person source mismatch",
                        claim["ref"],
                    )
                    if claim["id"]:
                        supplied = [
                            uri,
                            *(
                                link.get("id") or link.get("@id")
                                if isinstance(link, dict)
                                else link
                                for link in raw_items(entity.get("sameAs"))
                            ),
                        ]
                        check(
                            claim["identity"]["uri"] in supplied
                            and claim["identityStatus"] == "asserted"
                            and valid_http(claim["id"]),
                            "person authority source mismatch",
                            claim["ref"],
                        )
        check(
            not raw_people, "raw person IDs absent from source", list(raw_people)[:10]
        )

    legacy_index = json.loads((data / "bins.json").read_bytes())["meta"]
    legacy_membership = json.loads((data / legacy_index["objectTypes"]).read_bytes())[
        "rows"
    ]
    legacy_ids = set()
    for row in legacy_membership:
        uid = row[0]
        slug = legacy_index["providerOrder"][row[1]]
        check(
            uid not in legacy_ids and lookup.get(uid, (None,))[0] == slug,
            "legacy membership",
            uid,
        )
        legacy_ids.add(uid)
    check(
        legacy_ids == expected.keys() and legacy_index["records"] == len(expected),
        "legacy IDs or denominator",
        stage,
    )
    check(
        manifest_file.read_bytes() == manifest_payload,
        "manifest changed during readback",
        stage,
    )

    digest = hashlib.sha256()
    for uid in sorted(lookup):
        digest.update((uid + "\n").encode())
    report = {
        "sample": stage,
        "artifact": str(data),
        "schemaVersion": m["schemaVersion"],
        "buildVersion": version,
        "recomputedBuildVersion": derived_version,
        "dataStand": m["dataStand"],
        "mappingVersion": m["mappingVersion"],
        "providerCounts": provider_counts,
        "coverageScope": m.get("coverageScope"),
        "fullOpenRecords": m.get("fullOpenRecords"),
        "catalogDeclaresUndetermined": "undetermined" in valid_types,
        "counts": {
            "source": len(expected),
            "graph": len(graph_found),
            "index": len(lookup),
            "detail": len(detail_sources),
            "lookup": len(directory),
            "legacy": len(legacy_ids),
            **stats,
        },
        "readBytesByShardKind": shard_bytes,
        "idDigestSortedLf": digest.hexdigest(),
        "problems": problems,
        "examples": examples,
    }
    QA_DIR.mkdir(parents=True, exist_ok=True)
    report_path = QA_DIR / f"workspace-{stage.lower()}-readback.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"{'ERROR' if problems else 'OK'} {stage}: {len(lookup):,} objects; report {report_path}",
        file=sys.stderr if problems else sys.stdout,
        flush=True,
    )
    return int(bool(problems))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sample", choices=("S2", "S3"))
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    args = parser.parse_args()
    try:
        return verify(args.sample, args.archive)
    except (
        OSError,
        tarfile.TarError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
    ) as error:
        print(f"ERROR {args.sample} workspace readback: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
