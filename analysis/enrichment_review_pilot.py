"""Freeze a small evidence review pilot across types and place roles.

Run python -m analysis.enrichment_review_pilot from the repository root.
The cases are purposive and provide controls for the human review workflow.
"""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

from pipeline._common import canonical_json, write_atomic
from pipeline.normalise import read_sample

OUT = Path("data/analysis/enrichment-review-pilot.json")
CASES = (
    (
        "7894e1cd-14b4-4973-a70b-d7d0bb494d5b",
        "type",
        "hasType",
        "http://vocab.getty.edu/aat/300034787",
        "drawing",
        "Confirm whether the exact institutional concept maps to the workspace drawing facet.",
    ),
    (
        "642898a4-dcdc-4a89-857f-f4116f2e3266",
        "type",
        "hasType",
        "http://vocab.getty.edu/aat/300026030",
        None,
        "Decide whether generic documents need a distinct class. Do not equate reports with letters.",
    ),
    (
        "3445408f-2501-4e47-9837-a1fdb998ff9e",
        "type",
        "dcType",
        "Ornamentstich",
        "print",
        "Confirm whether the engraving term identifies the catalogued object and record the bilingual mapping.",
    ),
    (
        "1f525b25-8227-475d-82bc-e4e5f1ea50de",
        "type",
        "dcType",
        "Negative",
        None,
        "Define whether photographic negatives are in scope for the photograph facet.",
    ),
    (
        "ffff25c6-f0b0-4a75-872d-5c5578cd9e14",
        "type",
        "dcType",
        "Klebebandseite",
        None,
        "Determine whether the facet describes the page, the mounted work, or both separately.",
    ),
    (
        "56a62747-f9b8-41b7-a05a-b4ca23a0963a",
        "type",
        "dcType",
        "Architektur Handzeichnungen",
        "drawing",
        "Verify whether the supplied term describes the object rather than a collection group.",
    ),
    (
        "d4df24a1-c8a9-4966-a38a-c4e31ed0eea3",
        "placeRole",
        "title",
        "Wien, von der Spinnerin am Kreuz aus gesehen",
        "depictedPlace",
        "Confirm Vienna as subject and model the Spinnerin am Kreuz separately as the viewpoint.",
    ),
    (
        "fff3783b-fcf9-4df0-a8f1-ae340d0f6c90",
        "placeRole",
        "title",
        "Beschrifteter Grundriss vom Marsfeld in Paris",
        "depictedPlace",
        "Decide whether to use the Marsfeld as the feature or Paris as a city-level geographic proxy.",
    ),
    (
        "92b18c99-9dac-44a7-b14b-1f9408c85ad6",
        "placeRole",
        "title",
        "Blick auf S. Stefano Rotondo bei Rom",
        "depictedPlace",
        "Establish the depicted site's authority identity and the geographic precision of the match.",
    ),
    (
        "d2f4d769-c59d-4cd8-a4e4-d525b5456555",
        "placeRole",
        "title",
        "Karte der Umgebung von Neapel",
        None,
        "Treat the surroundings as an area and determine the scope and representation before mapping.",
    ),
    (
        "b35b0c5f-2834-427e-b5d2-95f016bb3a3c",
        "placeRole",
        "title",
        "Wien XIII., Wattmanngasse 11",
        None,
        "Distinguish a correspondent's address from destination, writing place and depicted place.",
    ),
    (
        "7cfb77b4-0d3f-4c82-9a7e-03b08aa669f1",
        "placeRole",
        "title",
        "Rom (?)",
        None,
        "Retain the catalogue's uncertainty. Confirm identity and role independently.",
    ),
)


def passages(
    value: object, path: tuple[str | int, ...], quote: str
) -> Iterator[tuple[tuple[str | int, ...], str]]:
    """Yield every matching literal with its exact path in the raw payload."""
    if isinstance(value, str):
        if quote in value:
            yield path, value
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from passages(item, (*path, index), quote)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from passages(item, (*path, key), quote)


def main() -> None:
    requested = {case[0]: case[1:] for case in CASES}
    matches = {}
    for row in read_sample("S3"):
        uid = row["kp_id"]
        if uid not in requested:
            continue
        category, field, quote, proposal, decision = requested[uid]
        metadata = row["content"]
        cho = metadata["aggregatedCHO"]
        evidence = []
        for source_path, value in passages(
            cho.get(field), ("content", "aggregatedCHO", field), quote
        ):
            start = value.index(quote)
            evidence.append(
                {
                    "sourcePath": source_path,
                    "original": value,
                    "position": [start, start + len(quote)],
                    "quote": quote,
                }
            )
        if not evidence:
            raise ValueError(f"No source evidence for {uid}: {quote}")
        matches[uid] = {
            "id": uid,
            "institution": metadata.get("dataProvider"),
            "sourceFile": row.get("_export_file"),
            "sourceRecordSha256": hashlib.sha256(
                canonical_json(row).encode()
            ).hexdigest(),
            "task": category,
            "title": cho.get("title"),
            "evidence": evidence,
            "proposal": proposal,
            "claimStatus": "proposal" if proposal else None,
            "reviewStatus": "awaiting-human-review",
            "humanDecision": None,
            "humanReviewQuestion": decision,
        }
        if matches.keys() == requested.keys():
            break
    if matches.keys() != requested.keys():
        raise ValueError(f"Unmatched sample IDs: {requested.keys() - matches.keys()}")
    items = [matches[uid] for uid in requested]
    report = {
        "sampleDesign": "purposive controls for review, not a population estimate",
        "producer": "source-evidence review",
        "items": items,
    }
    write_atomic(OUT, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        f"OK {len(items)} source-checked items, {sum(bool(i['proposal']) for i in items)} proposals"
    )


if __name__ == "__main__":
    main()
