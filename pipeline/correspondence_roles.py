"""Export evidenced correspondence proposals from the frozen OPEN records.

This optional flat pipeline stage writes a separate review export. It does
not infer a sending date, validate authority identities or count letters.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import tempfile
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from pipeline._common import (
    canonical_json,
    read_jsonl,
    sample_out,
    sha256_text,
    write_atomic,
    write_jsonl,
)
from pipeline.normalise import sample_files
from pipeline.values import as_list, literal, pref_label, resource_id
from scripts.sample import text

SCRIPT = Path(__file__).resolve()
CONTEXT = SCRIPT.parents[1] / "schema/context.jsonld"
PRODUCER = "rule:correspondence-role-v1"
TITLE = re.compile(
    r"^(?:Briefe?|Postkarte[n]?|Korrespondenzkarte[n]?|Billett[s]?|Visitenkarte[n]?|"
    r"Ansichtskarte[n]?|Telegramm[e]?|Karte[n]?)\s*:?[\s]*"
    r"(?:(?:von\s+(?P<writer>.+?)\s+an\s+)|(?:an\s+))(?P<recipient>.+)$",
    re.IGNORECASE,
)


def file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tokens(value: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", value.casefold()))


def label_path(item: object) -> tuple[str | None, tuple[str | int, ...]]:
    if isinstance(item, str):
        return item, ()
    if supplied := literal(item):
        return supplied[0], ("@value",)
    if isinstance(item, dict):
        label, language = pref_label(item)
        values = item.get("prefLabel")
        for index, value in enumerate(as_list(values)):
            if literal(value) == (label, language):
                prefix = (
                    ("prefLabel", index) if isinstance(values, list) else ("prefLabel",)
                )
                return label, (
                    *prefix,
                    *(() if isinstance(value, str) else ("@value",)),
                )
    return None, ()


def named_values(cho: dict, field: str) -> Iterator[tuple[str, tuple, str | None]]:
    values = cho.get(field)
    for index, item in enumerate(as_list(values)):
        label, path = label_path(item)
        if not label or not tokens(label) or label.startswith(("http://", "https://")):
            continue
        if (
            isinstance(item, dict)
            and "@value" not in item
            and item.get("type")
            not in {
                "Agent",
                "Person",
                "edm:Agent",
                "schema:Person",
            }
        ):
            continue
        family, sep, _ = label.partition(",")
        if not sep or not tokens(family):
            continue
        root = (field, index) if isinstance(values, list) else (field,)
        yield (
            label,
            (*root, *path),
            resource_id(item) if isinstance(item, dict) else None,
        )


def source_evidence(
    uid: str, snapshot: str, path: tuple, value: str, span: tuple[int, int]
) -> dict:
    start, end = span
    field_id = "urn:sha256:" + sha256_text(canonical_json([snapshot, uid, path]))
    passage_id = f"{field_id}#char={start},{end}"
    return {
        "@id": passage_id,
        "@type": ["oa:SpecificResource", "prov:Entity"],
        "oa:hasSource": {
            "@id": field_id,
            "@type": "prov:Entity",
            "kp:sourceSnapshot": {"@id": snapshot},
            "kp:sourceLocator": {"path": ["content", "aggregatedCHO", *path]},
            "schema:text": value,
        },
        "oa:hasSelector": [
            {
                "@id": f"{passage_id};selector=quote",
                "@type": "oa:TextQuoteSelector",
                "oa:exact": value[start:end],
            },
            {
                "@id": f"{passage_id};selector=position",
                "@type": "oa:TextPositionSelector",
                "oa:start": start,
                "oa:end": end,
            },
        ],
    }


def claims(row: dict, snapshot: str, activity: str) -> list[dict]:
    uid = row["kp_id"]
    content = row["content"]
    cho = content["aggregatedCHO"]
    titles = cho.get("title")
    for index, item in enumerate(as_list(titles)):
        title, path = label_path(item)
        if title and (match := TITLE.fullmatch(title)):
            title_path = (
                ("title", index, *path)
                if isinstance(titles, list)
                else ("title", *path)
            )
            break
    else:
        return []
    is_wien = text(content.get("dataProvider")) == "Wienbibliothek im Rathaus"
    output = []
    for field, role, group in (
        ("creator", "kp:writer", "writer"),
        ("subject", "kp:addressee", "recipient"),
    ):
        participants = list(named_values(cho, field))
        family_counts = Counter(
            frozenset(tokens(v.split(",")[0])) for v, _, _ in participants
        )
        clause = match[group]
        words = tokens(clause or "")
        emitted = set()
        for name, person_path, identifier in participants:
            family, _, given = name.partition(",")
            surname = tokens(family)
            full = surname | tokens(given)
            if clause and full <= words:
                basis = "full-name-in-directional-title"
                if not tokens(given):
                    basis = "partial-name-in-directional-title"
            elif (
                clause
                and is_wien
                and surname == words
                and family_counts[frozenset(surname)] == 1
            ):
                basis = "unique-catalogue-surname-in-directional-title"
            elif not clause and field == "creator" and is_wien:
                basis = "catalogue-creator-proxy"
            else:
                continue
            key = (name, identifier)
            if key in emitted:
                continue
            emitted.add(key)
            identity = sha256_text(canonical_json([uid, role, person_path]))
            person = source_evidence(uid, snapshot, person_path, name, (0, len(name)))
            title_source = source_evidence(
                uid,
                snapshot,
                title_path,
                title,
                match.span(group) if clause else (0, len(title)),
            )
            output.append(
                {
                    "@id": f"urn:sha256:{identity}",
                    "@type": ["kp:Statement", "kp:EvidenceClaim", "prov:Entity"],
                    "kp:subject": {"@id": f"https://id.kulturpool.at/{uid}/cho"},
                    "kp:predicate": {"@id": role},
                    "kp:object": {
                        "@id": f"urn:sha256:{identity}#person",
                        "schema:name": name,
                        **({"kp:suppliedIdentifier": identifier} if identifier else {}),
                    },
                    "kp:status": "proposal",
                    "kp:roleBasis": basis,
                    "kp:evidence": [person],
                    "prov:wasDerivedFrom": title_source,
                    "prov:wasGeneratedBy": {"@id": activity},
                }
            )
    return output


def replay(
    paths: list[Path], digests: dict[str, str], activity: str
) -> Iterator[tuple[dict, list[dict]]]:
    for path in paths:
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                yield row, claims(row, f"urn:sha256:{digests[path.name]}", activity)


def run(sample: str, out: Path | None = None) -> dict:
    """Write candidate claims and independently check the full export against its inputs."""
    out = out or sample_out(sample) / "correspondence-roles"
    paths = sample_files(sample)
    digests = {path.name: file_digest(path) for path in paths}
    script_digest = file_digest(SCRIPT)
    manifest_payload = {
        "inputs": digests,
        "script": script_digest,
        "producer": PRODUCER,
    }
    activity = "urn:sha256:" + sha256_text(canonical_json(manifest_payload))
    context = json.loads(CONTEXT.read_bytes())["@context"]
    role_counts, providers, basis = Counter(), Counter(), Counter()
    seen = set()
    with_roles = 0

    def rows() -> Iterator[dict]:
        nonlocal with_roles
        for row, proposed in replay(paths, digests, activity):
            uid = row["kp_id"]
            if uid in seen:
                raise ValueError(f"Duplicate OPEN object {uid}")
            seen.add(uid)
            if proposed:
                with_roles += 1
                providers[text(row["content"].get("dataProvider"))] += 1
            for claim in proposed:
                role_counts[claim["kp:predicate"]["@id"]] += 1
                basis[claim["kp:roleBasis"]] += 1
                yield claim

    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        draft = Path(temporary) / "claims.jsonl"
        count = write_jsonl(draft, rows())
        verified = validate_export(draft, paths, digests, activity, count)
        claim_digest = file_digest(draft)
        published = out / f"role-claims-{claim_digest}.jsonl"
        draft.replace(published)
    report = {
        "records": len(seen),
        "recordsWithProposals": with_roles,
        "claims": count,
        "verifiedClaims": verified,
        "roleCounts": dict(role_counts),
        "byProvider": dict(providers),
        "byBasis": dict(basis),
        "claimsFile": published.name,
        "claimsSha256": claim_digest,
        "reviewStatus": "awaiting-human-review",
        "countingUnit": "catalogue object UUID",
    }
    manifest = {
        "@context": context,
        "@graph": [
            {
                "@id": activity,
                "@type": "prov:Activity",
                "kp:producer": PRODUCER,
                "kp:scriptPath": "pipeline/correspondence_roles.py",
                "kp:sourceSha256": script_digest,
                "prov:used": [
                    {"@id": f"urn:sha256:{value}"}
                    for value in dict.fromkeys(digests.values())
                ],
            },
            *(
                {
                    "@id": f"urn:sha256:{value}",
                    "@type": "prov:Entity",
                    "schema:name": name,
                }
                for name, value in digests.items()
            ),
        ],
        "report": report,
    }
    write_atomic(
        out / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    return report


def validate_export(
    exported: Path,
    paths: list[Path],
    digests: dict[str, str],
    activity: str,
    expected: int,
) -> int:
    """Read back every reference, evidence path and offset against the frozen inputs."""
    claims_file = iter(read_jsonl(exported))
    count = 0
    identifiers = set()
    for path in paths:
        snapshot = f"urn:sha256:{digests[path.name]}"
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                for expected_claim in claims(row, snapshot, activity):
                    claim = next(claims_file, None)
                    if claim is None:
                        raise ValueError(
                            f"Missing exported claim: {expected_claim['@id']}"
                        )
                    if (
                        claim != expected_claim
                        or claim["kp:subject"]["@id"]
                        != f"https://id.kulturpool.at/{row['kp_id']}/cho"
                        or claim["prov:wasGeneratedBy"]["@id"] != activity
                        or claim["kp:status"] != "proposal"
                        or claim["@id"] in identifiers
                    ):
                        raise ValueError(
                            f"Invalid record, run, ID or status: {claim['@id']}"
                        )
                    identifiers.add(claim["@id"])
                    for ev in (claim["prov:wasDerivedFrom"], *claim["kp:evidence"]):
                        source = ev["oa:hasSource"]
                        quote, position = ev["oa:hasSelector"]
                        original = row
                        for segment in source["kp:sourceLocator"]["path"]:
                            original = original[segment]
                        start, end = position["oa:start"], position["oa:end"]
                        if (
                            original != source["schema:text"]
                            or original[start:end] != quote["oa:exact"]
                            or source["kp:sourceSnapshot"]["@id"] != snapshot
                            or not 0 <= start < end <= len(original)
                        ):
                            raise ValueError(f"Invalid source evidence: {ev['@id']}")
                    count += 1
    if next(claims_file, None) is not None or count != expected:
        raise ValueError("Correspondence claim count mismatch")
    return count
