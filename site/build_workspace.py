"""Publish collection and object shards from the validated JSON-LD graph.

Flat script pipeline using only the standard library. Run with
`python -X utf8 site/build_workspace.py GRAPH --out DATA [--source-records RECORDS]
[--raw-sample STAGE] [--coverage-index BINS]`.
The export follows the evidence and image rights defined in knowledge/data-model.md.
Paged detail and index buffers bound the memory needed for the full OPEN holding.
The catalog is the only mutable entry point and is replaced after every shard exists.
"""

from __future__ import annotations

import argparse
import colorsys
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import build_site_data as site

sys.path.insert(0, str(site.REPO))
import workspace_evidence as rules
from workspace_ledger import Ledger, classify
from workspace_people import project_people
from workspace_proposals import proposal_row, with_archived_place
from workspace_search import Search
from workspace_search import project as project_search

from pipeline._common import canonical_json, sha256_text, write_atomic
from pipeline.normalise import SAMPLES_DIR, read_sample, sample_files

SCHEMA_VERSION = 1
DETAIL_SIZE = 128
INDEX_SIZE = 4096
UNKNOWN_TYPE = "undetermined"
ID_PREFIX = re.compile(r"^[0-9a-f]{2}")
SOURCE_FIELDS = ("role", "status", "identityStatus", "origin", "review", "ref")
PLACE_FIELDS = ("lat", "lon", "coordinateSource")
TIME_FIELDS = ("start", "end", "raw", "role", "status", "origin", "review", "ref")
INDEX_FIELDS = (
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


@dataclass
class Profile:
    count: int = 0
    sample: str | None = None
    present: Counter[str] = field(default_factory=Counter)
    resolved: Counter[str] = field(default_factory=Counter)
    examples: dict[str, dict] = field(default_factory=dict)

    def add(self, object_id: str, values: dict) -> None:
        self.count += 1
        if self.sample is None:
            self.sample = object_id
        self.present.update(set(values["fields"]))
        self.resolved.update(set(values["resolvedFields"]))
        for field_id, example in values.get("examples", {}).items():
            if field_id in values["fields"]:
                self.examples.setdefault(field_id, {"id": object_id, **example})

    def export(self) -> dict:
        return {
            entry["id"]: {
                "present": self.present[entry["id"]],
                "resolved": self.resolved[entry["id"]],
                "example": self.examples.get(entry["id"]),
            }
            for entry in rules.FIELDS
        }


@dataclass
class Collection:
    indexes: list[str] = field(default_factory=list)
    details: list[str] = field(default_factory=list)
    index_buffer: list[dict] = field(default_factory=list)
    detail_buffer: dict[str, dict] = field(default_factory=dict)
    proposals: dict[str, list] = field(default_factory=dict)
    types: Counter[str] = field(default_factory=Counter)
    profile: Profile = field(default_factory=Profile)
    subsets: dict[tuple, Profile] = field(default_factory=lambda: defaultdict(Profile))
    matches: dict[tuple, dict] = field(default_factory=dict)

    def candidates(self, row: dict, values: dict) -> None:
        object_id = row["id"]
        types = tuple(row["types"])
        self.types.update(types)
        self.profile.add(object_id, values)
        self.subsets[types].add(object_id, values)
        for kind, claims in (("place", row["places"]), ("person", row["people"])):
            grouped = defaultdict(list)
            for claim in claims:
                if claim["id"] and claim["identityStatus"] in {
                    "asserted",
                    "confirmed",
                    "proposed",
                }:
                    grouped[claim["id"]].append(claim)
            for key, group in grouped.items():
                classifications = {}
                for claim in group:
                    if claim["status"] in {"asserted", "confirmed", "proposed"}:
                        signature = tuple(claim[name] for name in SOURCE_FIELDS[:-1])
                        classifications.setdefault(
                            signature, _project(claim, SOURCE_FIELDS)
                        )
                if classifications:
                    signature = tuple(sorted(classifications, key=repr))
                    match = {
                        "kind": kind,
                        "key": key,
                        "label": group[0]["label"],
                        "claims": [classifications[item] for item in signature],
                    }
                    self._match((kind, key, types, signature), row, match)
        time = row["time"]
        if time and time["role"] != "unknown":
            start, end, role = time["start"], time["end"], time["role"]
            status = time.get("status", "unknown")
            origin = time.get("origin", "unknown")
            if status in {"asserted", "confirmed", "proposed"}:
                signature = (
                    "time",
                    role,
                    start,
                    end,
                    types,
                    status,
                    origin,
                    time.get("review"),
                )
                match = {
                    "kind": "time",
                    "key": role,
                    "label": role,
                    "start": start,
                    "end": end,
                    "claims": [
                        {
                            "role": role,
                            "status": status,
                            "origin": origin,
                            "review": time.get("review"),
                            "ref": time.get("ref"),
                        }
                    ],
                }
                self._match(signature, row, match)

    def _match(self, key: tuple, row: dict, match: dict) -> None:
        if key in self.matches:
            self.matches[key]["count"] += 1
        else:
            self.matches[key] = {
                **match,
                "id": row["id"],
                "types": row["types"],
                "count": 1,
            }

    def flush_index(self, out: Path, version: str) -> None:
        if self.index_buffer:
            self.indexes.append(
                _publish(
                    out,
                    "index",
                    version,
                    {
                        "collectionId": self.index_buffer[0]["collectionId"],
                        "encoding": "tuple-v1",
                        "objects": [
                            [row[key] for key in INDEX_FIELDS]
                            for row in self.index_buffer
                        ],
                    },
                )
            )
            self.index_buffer.clear()

    def flush_details(self, out: Path, version: str) -> None:
        if self.detail_buffer:
            self.details.append(
                _publish(out, "detail", version, {"objects": self.detail_buffer})
            )
            self.detail_buffer.clear()


def _project(record: dict, names: tuple[str, ...]) -> dict:
    return {name: record.get(name) for name in names}


def _publish(out: Path, kind: str, version: str, data: dict) -> str:
    payload = canonical_json({"buildVersion": version, **data})
    relative = f"workspace/{kind}-{sha256_text(payload)[:32]}.json"
    target = out / relative
    if not target.exists() or target.read_text(encoding="utf-8") != payload:
        write_atomic(target, payload)
    return relative


def _version(
    inputs: list[Path],
    source_records: Path | None,
    raw_sample: str | None,
    coverage_index: Path | None,
    samples_dir: Path = SAMPLES_DIR,
) -> str:
    sources = [
        Path(__file__),
        Path(site.__file__),
        Path(rules.__file__),
        Path(__file__).with_name("workspace_ledger.py"),
        rules.MAPPING_PATH,
        Path(__file__).with_name("workspace_search.py"),
        Path(__file__).with_name("workspace_proposals.py"),
        Path(__file__).parent / "workspace" / "rome-evidence.json",
        site.REPO / "pipeline" / "_common.py",
        site.REPO / "pipeline" / "normalise.py",
        site.REPO / "pipeline" / "values.py",
        site.REPO / "pipeline" / "places.py",
        site.REPO / "pipeline" / "roles.py",
        site.REPO / "pipeline" / "timespan.py",
        site.REPO / "schema" / "producers.py",
    ]
    if source_records is not None:
        sources.append(source_records)
    if coverage_index is not None:
        sources.append(coverage_index)
    if raw_sample is not None:
        sources.extend(
            [
                Path(__file__).with_name("workspace_people.py"),
                *sample_files(raw_sample, samples_dir),
            ]
        )
    fingerprints = []
    for path in [*sources, *inputs]:
        with path.open("rb") as stream:
            fingerprints.append(
                (path.name, hashlib.file_digest(stream, "sha256").hexdigest())
            )
    return sha256_text(canonical_json(fingerprints))[:24]


def _entities(files: list[Path]) -> tuple[dict, bool]:
    result = {}
    test_data = False
    # Production writes records to separate shards. A mixed fixture is still supported.
    for node in site.nodes(
        [path for path in files if not path.name.startswith("records-")]
    ):
        node_type = site.types(node)
        if "kp:StubMarker" in node_type:
            test_data = True
        if node_type & {
            "schema:Collection",
            "schema:Place",
            "schema:Person",
            "prov:Activity",
        }:
            result[node["@id"]] = node
    return result, test_data


def _records(
    files: list[Path],
    source_records: Path | None,
    raw_sample: str | None,
    samples_dir: Path = SAMPLES_DIR,
) -> Iterator[tuple[dict, dict | None, dict | None]]:
    source = site.nodes([source_records]) if source_records is not None else None
    sample = read_sample(raw_sample, samples_dir) if raw_sample is not None else None
    for node in site.nodes(files):
        if "schema:CreativeWork" not in site.types(node):
            continue
        object_id = node.get("schema:identifier")
        original = next(source, None) if source is not None else None
        raw = next(sample, None) if sample is not None else None
        if source is not None and (original or {}).get("id") != object_id:
            raise site.Refused(
                f"{source_records}: source order or ID disagrees at {node.get('@id')}"
            )
        if sample is not None and (raw or {}).get("kp_id") != object_id:
            raise site.Refused(
                f"raw sample {raw_sample}: source order or ID disagrees at {node.get('@id')}"
            )
        yield node, original, raw
    if source is not None and next(source, None) is not None:
        raise site.Refused(
            f"{source_records}: source has records beyond the end of the graph"
        )
    if sample is not None and next(sample, None) is not None:
        raise site.Refused(f"raw sample {raw_sample}: extra records beyond the graph")


def _id_bucket(object_id: str) -> str:
    match = ID_PREFIX.match(object_id.lower())
    return match[0] if match else "_"


def _object(
    node: dict, object_id: str, collection_id: str, values: dict, detail: int
) -> dict:
    title = node.get("schema:name")
    time = values["time"]
    if time:
        raw_time = (node.get("kp:timeSpan") or {}).get("kp:original")
        time = _project({**time, "raw": time.get("raw") or raw_time}, TIME_FIELDS)
    return {
        "id": object_id,
        "collectionId": collection_id,
        "title": title,
        "sortTitle": unicodedata.normalize("NFKC", title).casefold() if title else None,
        "types": sorted(set(values["types"])) or [UNKNOWN_TYPE],
        "fields": values["fields"],
        "resolvedFields": values["resolvedFields"],
        "time": time,
        "places": [
            _project(claim, ("id", "label", *SOURCE_FIELDS, *PLACE_FIELDS))
            for claim in values["places"]
        ],
        "people": [
            _project(claim, ("id", "label", *SOURCE_FIELDS))
            for claim in values["people"]
        ],
        "detail": detail,
    }


def _detail(node: dict, row: dict, values: dict, entities: dict) -> dict:
    preview = node.get("kp:preview")
    rights_url = node["kp:objectRightsUri"]
    no_derivatives = bool(site._NO_DERIVATIVES.search(rights_url))
    image = None
    if preview:
        image = {
            "url": preview,
            "rights": node.get("kp:objectRights"),
            "rightsUrl": rights_url,
            "derivatives": not no_derivatives,
            "iiifService": None if no_derivatives else node.get("kp:iiifService"),
            "iiifManifest": None if no_derivatives else node.get("kp:iiifManifest"),
        }
    return {
        "id": row["id"],
        "title": row["title"],
        "collectionId": row["collectionId"],
        "sourceUrl": node["schema:url"],
        "kulturpoolUrl": site.KP_OBJECT + row["id"],
        "rights": node.get("kp:objectRights"),
        "rightsUrl": rights_url,
        "metadataRights": node["kp:metadataRights"],
        "image": image,
        "attribution": node.get("kp:attribution"),
        "retrieved": node.get("kp:retrieved"),
        "rawDate": values["rawDate"],
        "time": values["time"],
        "dateGap": node.get("kp:dateGap"),
        "timeSpans": values.get("timeEvidence", node.get("kp:timeSpans", [])),
        "types": row["types"],
        "typeEvidence": values["typeEvidence"],
        "rawTypes": values["rawTypes"],
        "places": values["places"],
        "people": values["people"],
        "originalFields": values["originalFields"],
        "statements": node.get("kp:statements", []),
        "runs": {
            run: entities[run]
            for claim in [*node.get("kp:statements", []), *node.get("kp:timeSpans", [])]
            if (run := claim.get("kp:run")) in entities
        },
    }


def _collection(
    collection_id: str, data: Collection, entities: dict, out: Path, version: str
) -> dict:
    data.flush_details(out, version)
    data.flush_index(out, version)
    profiles = [
        {
            "types": list(types),
            "count": profile.count,
            "id": profile.sample,
            "profile": profile.export(),
        }
        for types, profile in sorted(data.subsets.items())
    ]
    candidates = _publish(
        out,
        "candidate",
        version,
        {
            "profiles": profiles,
            "matches": list(data.matches.values()),
        },
    )
    entity = entities[f"kp:collection/{collection_id}"]
    name = entity["schema:name"]
    return {
        "id": collection_id,
        "name": name,
        "institution": entity.get("kp:institution") or name,
        "color": _color(collection_id),
        "count": data.profile.count,
        "typeCounts": dict(data.types),
        "profile": data.profile.export(),
        "index": data.indexes,
        "details": data.details,
        "candidates": candidates,
        "proposalIndex": _publish(
            out,
            "proposals",
            version,
            {
                "schemaVersion": 1,
                "collectionId": collection_id,
                "records": data.proposals,
            },
        ),
    }


def _pictogram_unit(max_count: int) -> int:
    target = max(1, (max_count + 11) // 12)
    scale = 10 ** (len(str(target)) - 1)
    return next(factor * scale for factor in (1, 2, 5, 10) if factor * scale >= target)


def _color(collection_id: str) -> str:
    digest = hashlib.sha256(collection_id.encode("utf-8")).digest()
    hue = int.from_bytes(digest[:2]) / 65536
    light = 0.30 + digest[2] / 255 * 0.16
    saturation = 0.48 + digest[3] / 255 * 0.24
    return "#" + "".join(
        f"{round(channel * 255):02x}"
        for channel in colorsys.hls_to_rgb(hue, light, saturation)
    )


def _coverage(
    path: Path | None, graph: Path, rows: list[dict], test_data: bool
) -> dict:
    if path is None:
        return {}
    meta = json.loads(path.read_bytes())["meta"]
    providers = meta["providers"]
    by_id = {row["id"]: row["count"] for row in rows}
    if (
        (site.REPO / meta["source"]).resolve() != graph.resolve()
        or meta.get("stub") != test_data
        or meta["records"] != sum(by_id.values())
        or {key: value["records"] for key, value in providers.items()} != by_id
    ):
        raise site.Refused(f"{path}: coverage index does not match the workspace graph")
    if meta.get("coverageScope") == "full-open" and not test_data:
        scope, counts = "full-open", by_id
    elif any("fullOpenRecords" in row for row in providers.values()) and not test_data:
        scope = "open-sample"
        counts = {key: providers[key].get("fullOpenRecords") for key in by_id}
        if any(
            type(total) is not int or total < by_id[key]
            for key, total in counts.items()
        ):
            raise site.Refused(f"{path}: incomplete or invalid full OPEN denominators")
    else:
        return {}
    for row in rows:
        row["fullOpenRecords"] = counts[row["id"]]
    return {"coverageScope": scope, "fullOpenRecords": sum(counts.values())}


def build(
    graph: Path,
    out: Path,
    source_records: Path | None = None,
    raw_sample: str | None = None,
    coverage_index: Path | None = None,
    samples_dir: Path = SAMPLES_DIR,
) -> dict:
    """Validate every ID and publish immutable shards before updating the catalog.

    `samples_dir` locates the raw sample; tests point it at a fixture sample.
    """
    files = site.input_files(graph)
    version = _version(files, source_records, raw_sample, coverage_index, samples_dir)
    entities, test_data = _entities(files)
    collections: dict[str, Collection] = defaultdict(Collection)
    ids: dict[str, dict[str, list]] = defaultdict(dict)
    dates: set[str] = set()
    errors = []
    search = Search(lambda kind, data: _publish(out, kind, version, data))
    # Absent places and persons are only decidable from source records and raw sample.
    ledger = Ledger() if source_records is not None and raw_sample is not None else None
    for node, source, raw in _records(files, source_records, raw_sample, samples_dir):
        object_id = node.get("schema:identifier")
        try:
            site.check_source(node)
            if not isinstance(object_id, str) or not object_id.strip():
                raise site.Refused("missing Kulturpool identifier")
            provider = node["schema:provider"]
            if provider not in entities or "schema:Collection" not in site.types(
                entities[provider]
            ):
                raise site.Refused(f"unknown provider {provider!r}")
            bucket = ids[_id_bucket(object_id)]
            if object_id in bucket:
                raise site.Refused("duplicate Kulturpool identifier")
            collection_id = provider.removeprefix("kp:collection/")
            data = collections[collection_id]
            values = (
                rules.evidence(
                    node, entities, source, people_source=project_people(raw)
                )
                if raw is not None
                else rules.evidence(node, entities, source)
            )
            row = _object(node, object_id, collection_id, values, len(data.details))
            detail = _detail(node, row, values, entities)
            search_row = project_search(row, detail, source, raw)
            proposal = proposal_row(detail, row["detail"])
            states = None
            if ledger is not None:
                places = with_archived_place(
                    object_id, collection_id, row["title"], values["places"]
                )
                states = classify(node, values, places, source)
        except (site.Refused, KeyError, TypeError, ValueError) as error:
            errors.append({"id": object_id or node.get("@id"), "error": str(error)})
            continue
        if node.get("kp:retrieved"):
            dates.add(node["kp:retrieved"])
        bucket[object_id] = [collection_id, len(data.indexes)]
        data.index_buffer.append(row)
        data.detail_buffer[object_id] = detail
        if proposal:
            data.proposals[object_id] = proposal
        search.add(search_row)
        data.candidates(row, values)
        if states is not None:
            ledger.add(collection_id, states)
        if len(data.detail_buffer) == DETAIL_SIZE:
            data.flush_details(out, version)
        if len(data.index_buffer) == INDEX_SIZE:
            data.flush_index(out, version)
    if errors:
        write_atomic(out / "workspace-errors.json", canonical_json(errors))
        raise site.Refused(
            f"{len(errors)} records failed workspace export; see {out / 'workspace-errors.json'}"
        )
    if not collections:
        raise site.Refused("graph has no workspace records")
    rows = [
        _collection(key, collections[key], entities, out, version)
        for key in sorted(collections)
    ]
    manifest = {
        "schemaVersion": SCHEMA_VERSION,
        "buildVersion": version,
        "dataStand": max(dates, default=None),
        "sample": graph.name if graph.is_dir() else graph.stem,
        "testData": test_data,
        **_coverage(coverage_index, graph, rows, test_data),
        "mappingVersion": rules.MAPPING_VERSION,
        "pictogramUnit": _pictogram_unit(max(row["count"] for row in rows)),
        "types": rules.TYPES,
        "fields": rules.FIELDS,
        "collections": rows,
        "search": search.export(),
        "ids": {
            bucket: _publish(out, "ids", version, {"objects": ids[bucket]})
            for bucket in sorted(ids)
        },
        **(
            {
                "ledger": _publish(
                    out,
                    "ledger",
                    version,
                    ledger.export({row["id"]: row["count"] for row in rows}),
                )
            }
            if ledger is not None
            else {}
        ),
        "acknowledgement": site.ACKNOWLEDGEMENT,
        "attribution": site.ATTRIBUTION,
    }
    write_atomic(out / "workspace.json", canonical_json(manifest))
    (out / "workspace-errors.json").unlink(missing_ok=True)
    return manifest


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("--out", type=Path, default=site.DEFAULT_OUT)
    parser.add_argument("--source-records", type=Path)
    parser.add_argument("--raw-sample", choices=("S0", "S1", "S2", "S3"))
    parser.add_argument("--coverage-index", type=Path)
    args = parser.parse_args(argv)
    try:
        manifest = build(
            args.graph,
            args.out,
            args.source_records,
            args.raw_sample,
            args.coverage_index,
        )
    except (OSError, site.Refused, KeyError, TypeError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 1
    rows = manifest["collections"]
    print(
        f"OK {manifest['buildVersion']}, {sum(row['count'] for row in rows):,} objects in {len(rows)} collections"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
