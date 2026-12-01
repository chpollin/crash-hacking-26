"""Build source-bound role proposals for four real correspondence cases.

Run python -m analysis.correspondence_claim_examples from the repository root.
The dated cohort gives reach. These cases are purposive and carry no human verdict.
"""

import gzip
import hashlib
import json
from pathlib import Path

from analysis.enrichment_review_pilot import passages
from pipeline._common import canonical_json, read_jsonl, sha256_text, write_atomic

ROOT = Path("data/analysis")
CASES = {
    "5b62070b-786b-4059-990e-e6d8429d12b9": (
        "single-record",
        ("Bertha von Suttner", ("Suttner, Bertha von",)),
        (("Heinrich Glücksmann", "Glücksmann, Heinrich"),),
    ),
    "dd456ab9-da68-488c-bb7f-fa0336c07d5b": (
        "bundle",
        (None, ("Swoboda, Rudolf",)),
        (
            ("Josef und Josefa Swoboda", "Swoboda, Josef"),
            ("Josef und Josefa Swoboda", "Swoboda, Josefa"),
        ),
    ),
    "60018105-980f-4e90-88f0-446379536e38": (
        "single-record",
        (None, ("Sonnenthal, Joseph Anton von",)),
        (("Josef Keck", "Keck, Josef"), ("... Pierer", "Pierer, ...")),
    ),
    "dc9e7a38-66ff-477d-90cb-3f92d30f4e55": (
        "single-record",
        (None, ("Stubenberg, Mathilde",)),
        (
            ("Stefan Milow", "Milow, Stefan"),
            ("Elsa von Millenkovich", "Millenkovich, Elsa von"),
        ),
    ),
}


def path_quote(cho: dict, field: str, quote: str, *, whole_value: bool = False) -> dict:
    choices = list(passages(cho[field], ("content", "aggregatedCHO", field), quote))
    if whole_value:
        choices = [(path, value) for path, value in choices if value == quote]
    if len(choices) != 1:
        raise ValueError(f"{field} has {len(choices)} locations for {quote!r}")
    path, original = choices[0]
    start = original.index(quote)
    return {"path": path, "quote": quote, "start": start, "end": start + len(quote)}


def role_claim(
    cho: dict, role: str, field: str, name: str, title_quote: str | None
) -> dict:
    text = path_quote(cho, field, name, whole_value=True)
    index = text["path"][3]
    item = cho[field][index]
    identifier = item.get("id") if isinstance(item, dict) else None
    return {
        "relation": role,
        "participant": {
            "label": name,
            "suppliedId": identifier,
            "identityStatus": "supplied-identifier" if identifier else "unresolved",
        },
        "roleStatus": "proposal",
        "roleBasis": "catalogue-and-title"
        if title_quote
        else "catalogue-creator-proxy",
        "evidence": [
            text,
            *([path_quote(cho, "title", title_quote)] if title_quote else []),
        ],
        "humanDecision": None,
    }


def main() -> None:
    (source,) = Path("data/samples/S3").glob("wien-bibliothek__*.jsonl.gz")
    report = json.loads((ROOT / "dated-correspondence.json").read_bytes())
    with source.open("rb") as stream:
        source_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if report["sha256"] != source_digest:
        raise ValueError(
            "Correspondence cohort and example input have different source hashes"
        )
    time_file = Path("data/spacetime/S3/timespans.jsonl")
    chronological = {}
    for row in read_jsonl(time_file):
        if row["id"] in CASES:
            chronological[row["id"]] = row["creation"]
            if chronological.keys() == CASES.keys():
                break
    records = []
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line, raw in enumerate(stream, 1):
            row = json.loads(raw)
            uid = row["kp_id"]
            if uid not in CASES:
                continue
            unit, writer, recipients = CASES[uid]
            cho = row["content"]["aggregatedCHO"]
            date = chronological[uid]
            if date["kp:timeRole"] != "creation":
                raise ValueError(f"Expected a creation span for {uid}")
            records.append(
                {
                    "id": uid,
                    "catalogueUnit": unit,
                    "sourceFile": source.name,
                    "sourceRecordSha256": sha256_text(canonical_json(row)),
                    "sourceLine": line,
                    "claims": [
                        role_claim(cho, "writer", "creator", writer[1][0], writer[0]),
                        *(
                            role_claim(cho, "addressee", "subject", name, title_quote)
                            for title_quote, name in recipients
                        ),
                    ],
                    "catalogueDate": {
                        "sourceEvidence": path_quote(
                            cho, date["kp:sourceField"], date["kp:original"]
                        ),
                        "normalized": date,
                        "sendingEventDateStatus": "unassessed",
                    },
                }
            )
            if len(records) == len(CASES):
                break
    if {r["id"] for r in records} != CASES.keys():
        raise ValueError("Incomplete correspondence example set")
    result = {
        "cohort": report["counts"],
        "sourceSha256": source_digest,
        "chartCountingUnit": "distinct catalogue object UUID",
        "reviewStatus": "awaiting-human-review",
        "records": records,
    }
    write_atomic(
        ROOT / "correspondence-claim-examples.json",
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
    )
    print(
        f"OK {len(records)} correspondence cases and {sum(len(r['claims']) for r in records)} role proposals"
    )


if __name__ == "__main__":
    main()
