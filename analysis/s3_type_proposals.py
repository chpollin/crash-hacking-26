"""Replay one provider-specific type rule over the OPEN S3 export.

Run python -m analysis.s3_type_proposals from the repository root.
The output is a review file, separate from the published graph.
"""

import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from pipeline._common import canonical_json, write_atomic
from pipeline.normalise import source_type_concepts
from scripts.sample import text

SOURCE = Path("data/samples/S3")
OUTPUT = Path("data/analysis/s3-has-type-proposals.json")
RULE = "rule:keltenmuseum-architecture-drawing-v1"
AUTHORITY_ID = "http://vocab.getty.edu/aat/300034787"
PROVIDER = "Keltenmuseum Hallein"


def main() -> None:
    """Write source-backed proposals and the input fingerprint for replay."""
    paths = sorted(SOURCE.glob("*.jsonl.gz"))
    if not paths:
        raise ValueError(f"No OPEN export files in {SOURCE}")
    counts = Counter()
    matched = {}
    source_files = {}
    for path in paths:
        with gzip.open(path, "rb") as stream:
            for line_number, line in enumerate(stream, 1):
                row = json.loads(line)
                content = row["content"]
                concepts = source_type_concepts(content["aggregatedCHO"])
                counts["objects_scanned"] += 1
                if not concepts:
                    continue
                counts["objects_with_has_type"] += 1
                if text(content.get("dataProvider")) != PROVIDER:
                    continue
                uid = row["kp_id"]
                for concept in concepts:
                    if concept["id"] != AUTHORITY_ID:
                        continue
                    proposal = matched.setdefault(
                        uid,
                        {
                            "objectId": uid,
                            "institution": PROVIDER,
                            "type": "drawing",
                            "origin": "rule",
                            "producer": RULE,
                            "status": "proposed",
                            "sourceFile": path.name,
                            "sourceLine": line_number,
                            "sourceField": "edm:hasType",
                            "verbatim": AUTHORITY_ID,
                            "evidence": [],
                        },
                    )
                    if (proposal["sourceFile"], proposal["sourceLine"]) != (
                        path.name,
                        line_number,
                    ):
                        raise ValueError(f"Duplicate candidate record {uid}")
                    proposal["evidence"].append(concept)
        with path.open("rb") as stream:
            source_files[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()

    run = (
        "sha256:"
        + hashlib.sha256(
            canonical_json({"inputs": source_files, "producer": RULE}).encode()
        ).hexdigest()
    )
    report = {
        "attribution": "Metadata from Kulturpool (CC0) and the holding institutions",
        "run": run,
        "inputs": source_files,
        "counts": {**counts, "objects_with_proposal": len(matched)},
        "proposals": [{**matched[uid], "run": run} for uid in sorted(matched)],
    }
    write_atomic(OUTPUT, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"OK {len(matched)} proposals in {OUTPUT}")


if __name__ == "__main__":
    main()
