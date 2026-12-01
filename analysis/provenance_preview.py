"""Build a provenance candidate alongside the current graph (flat script pipeline).

Run python -m analysis.provenance_preview from the repository root.
The input graph remains the baseline for this projection.
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

from pipeline._common import canonical_json, read_jsonl, write_atomic, write_jsonl
from pipeline.normalise import read_sample
from pipeline.values import as_list, text_of

ROOT = Path("data/analysis/provenance-preview")
GRAPH = Path("data/graph/S3")
ARCHIVE = Path("data/raw/records_export_full.tar.gz")
PILOT = Path("pipeline/frozen/deepseek-s2-pilot")
CASES = frozenset(
    {
        "0334af44-d3ed-4e4c-90c3-720d0a46abda",
        "127023c9-4579-4255-85e8-5b27357eebce",
        "d1e03c0b-2a77-43f6-b255-dcf2e36a90e2",
        "ffb41a94-1835-4a51-8edf-339372ad09a3",
        "ffc73f94-a7e9-44c3-b65d-47535826b10d",
    }
)
CONTEXT = {
    "oa": "http://www.w3.org/ns/oa#",
    "prov": "http://www.w3.org/ns/prov#",
    "kp": "https://chpollin.github.io/crash-hacking-26/vocab/",
    "schema": "https://schema.org/",
}
GAZETTEER = "rule:gazetteer-text"


def digest(value: object) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def evidence(
    record: str,
    snapshot: str,
    field: str,
    value: str,
    index: int,
    quote: str,
    span: list[int],
) -> dict:
    start, end = span
    if not 0 <= start < end <= len(value) or value[start:end] != quote:
        raise ValueError(
            f"{record}/{field}: invalid evidence span {span} for {quote!r}"
        )
    locator = {"field": field, "valueIndex": index, "sha256": digest(value)}
    evidence_id = digest([snapshot, record, locator, span])
    return {
        "@id": f"urn:sha256:{evidence_id}",
        "@type": ["oa:SpecificResource", "prov:Entity"],
        "oa:hasSource": {
            "@id": f"urn:sha256:{digest([snapshot, record, locator])}",
            "@type": "prov:Entity",
            "prov:wasDerivedFrom": {"@id": f"https://id.kulturpool.at/{record}/cho"},
            "kp:sourceSnapshot": {"@id": snapshot},
            "kp:sourceLocator": {"@value": locator, "@type": "@json"},
            "schema:text": value,
        },
        "oa:hasSelector": [
            {"@type": "oa:TextQuoteSelector", "oa:exact": quote},
            {"@type": "oa:TextPositionSelector", "oa:start": start, "oa:end": end},
        ],
    }


def proposal(
    record: str, source: dict, run: dict, relation: str, target: dict, reference: str
) -> dict:
    return {
        "@id": f"urn:sha256:{digest([record, source['@id'], relation, target, run['@id']])}",
        "@type": ["kp:Statement", "prov:Entity"],
        "kp:subject": {"@id": f"https://id.kulturpool.at/{record}/cho"},
        "kp:predicate": {"@id": relation},
        "kp:object": target,
        "kp:status": "proposal",
        "kp:legacyReference": reference,
        "prov:wasDerivedFrom": source,
        "prov:wasGeneratedBy": {"@id": run["@id"]},
    }


def case_evidence(cho: dict) -> dict:
    """Keep delivered evidence for cases with and without a text proposal."""
    return {
        field: cho[field]
        for field in (
            "title",
            "description",
            "created",
            "issued",
            "spatial",
            "dcType",
            "edmType",
        )
        if field in cho
    }


def locate_text(
    value: object, span: list[int], quote: str
) -> tuple[int, str, list[int]] | None:
    """Translate a joined pipeline offset back to one delivered field item."""
    offset = 0
    for index, item in enumerate(as_list(value)):
        text, _ = text_of(item)
        if not text or not text.strip():
            continue
        start, end = (position - offset for position in span)
        if 0 <= start < end <= len(text) and text[start:end] == quote:
            return index, text, [start, end]
        offset += len(text) + 1
    return None


def main() -> None:
    archive_hash = file_digest(ARCHIVE)
    snapshot = f"urn:sha256:{archive_hash}"
    graph_shards = sorted(GRAPH.glob("records-*.jsonld"))
    if not graph_shards:
        raise ValueError("No previous graph shards")
    archived_runs = {r["@id"]: r for r in read_jsonl(GRAPH / "runs.jsonld")}
    gazetteer = next(
        r for r in archived_runs.values() if r.get("kp:producer") == GAZETTEER
    )
    run = {
        "@id": f"urn:sha256:{digest([archive_hash, gazetteer['@id']])}",
        "@type": "prov:Activity",
        "kp:producer": GAZETTEER,
        "kp:legacyReference": gazetteer["@id"],
        "kp:scriptPath": "pipeline/extract.py",
        "kp:configSha256": gazetteer["kp:configSha256"],
        "prov:used": {"@id": snapshot},
    }
    counts = Counter()
    seen = set()
    examples = {}
    raw = read_sample("S3")
    old_nodes = (node for shard in graph_shards for node in read_jsonl(shard))

    def rows():
        for node, source_row in zip(old_nodes, raw, strict=True):
            uid = source_row["kp_id"]
            if node["@id"] != f"kp:record/{uid}" or uid in seen:
                raise ValueError(f"Duplicate or out-of-order object: {uid}")
            seen.add(uid)
            counts["objects_checked"] += 1
            cho = source_row["content"]["aggregatedCHO"]
            selected = []
            for stmt in node["kp:statements"]:
                if stmt.get("kp:producer") != GAZETTEER:
                    continue
                field, quote, span = (
                    stmt[k] for k in ("kp:sourceField", "kp:verbatim", "kp:span")
                )
                location = locate_text(cho.get(field), span, quote)
                if location is None:
                    counts["unmatched_text_evidence"] += 1
                    continue
                index, value, local_span = location
                source = evidence(uid, snapshot, field, value, index, quote, local_span)
                claim = proposal(
                    uid,
                    source,
                    run,
                    "kp:place",
                    {"@id": stmt["kp:object"]},
                    stmt["@id"],
                )
                counts["gazetteer_claims_projected"] += 1
                if uid in CASES:
                    selected.append(claim)
                yield {"@context": CONTEXT, **claim}
            if uid in CASES:
                examples[uid] = {
                    "rawFields": case_evidence(cho),
                    "before": node,
                    "after": {
                        "recordId": node["@id"],
                        "originalFields": case_evidence(cho),
                        "imageRights": node["kp:objectRightsUri"],
                        "metadataRights": node["kp:metadataRights"],
                        "preview": node["kp:preview"],
                        "timeSpan": node["kp:timeSpan"],
                        "proposals": selected,
                    },
                }

    ROOT.mkdir(parents=True, exist_ok=True)
    total = write_jsonl(ROOT / "gazetteer.jsonld", rows())
    if not examples.keys() >= CASES:
        raise ValueError(f"Missing example records: {CASES - examples.keys()}")

    pilot = json.loads((PILOT / "run.json").read_bytes())
    hamburg = next(
        item
        for item in pilot["items"]
        if item.get("verbatim") == "Hamburg"
        and item.get("role") == "kp:publicationPlace"
    )
    sample_file = PILOT / "sample.jsonl"
    row = next(
        item for item in read_jsonl(sample_file) if item["record"] == hamburg["record"]
    )
    pilot_snapshot = f"urn:sha256:{file_digest(sample_file)}"
    llm_run = {
        "@id": f"urn:sha256:{file_digest(PILOT / 'run.json')}",
        "@type": "prov:Activity",
        "kp:legacyReference": pilot["runId"],
        "kp:model": pilot["model"],
        "kp:scriptPath": "pipeline/llm_bench.py",
        "kp:promptSource": "pipeline/llm_bench.py#L106",
        "kp:systemPromptAndSchemaSha256": pilot["promptSha256"],
        "prov:used": {"@id": pilot_snapshot},
    }
    source = evidence(
        row["record"],
        pilot_snapshot,
        "description",
        row["description"],
        0,
        "Hamburg",
        hamburg["span"],
    )
    claim = proposal(
        row["record"],
        source,
        llm_run,
        "kp:publicationPlace",
        {"@value": "Hamburg"},
        hamburg["itemId"],
    )
    examples["hamburg"] = {"before": hamburg, "after": {"proposals": [claim]}}
    export = {
        "@context": CONTEXT,
        "@graph": [
            {
                "@id": snapshot,
                "@type": "prov:Entity",
                "schema:name": "Open Kulturpool export",
            },
            {
                "@id": pilot_snapshot,
                "@type": "prov:Entity",
                "schema:name": "Frozen DeepSeek pilot inputs",
            },
            run,
            llm_run,
        ],
    }
    for name, value in (
        ("runs.jsonld", export),
        ("before-after.json", examples),
        ("summary.json", {**counts, "written": total, "archiveSha256": archive_hash}),
    ):
        write_atomic(
            ROOT / name, json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        )
    print(
        f"OK {counts['objects_checked']} objects checked and {total} proposals projected"
    )


if __name__ == "__main__":
    main()
