"""Audit place roles against the aligned S3 normalisation and graph streams."""

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("data")


def records(files):
    for path in files:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                yield json.loads(line)


def classify(node: dict) -> set[str]:
    statements = node["kp:statements"]
    roles = {s["kp:predicate"] for s in statements}
    other = roles - {"kp:currentPlace"}
    primary = bool(node["kp:timeSpan"])
    if not other:
        group = "current_only" if roles else "none"
    elif other == {"kp:place"}:
        group = "unspecified_only"
    elif "kp:place" in other:
        group = "mixed"
    else:
        group = "specific"
    metrics = {group, "records", f"{group}:primary={primary}"}
    if other:
        metrics.add("noncurrent")
    if len(other) > 1:
        metrics.add("several_roles")
    if node["kp:placedBy"]:
        metrics.add("placed")
    for s in statements:
        metrics.add(s["kp:predicate"])
        metrics.add(s["kp:producer"])
        metrics.add("field:" + s["kp:sourceField"])
    return metrics


def audit(root: Path) -> dict:
    graph = root / "graph/S3"
    source = root / "spacetime/S3"
    totals = Counter()
    providers = defaultdict(Counter)
    combinations = Counter()
    types = Counter()
    examples = {}
    seen = set()
    for raw, node in zip(
        records([source / "records.jsonl"]),
        records(sorted(graph.glob("records-*.jsonld"))),
        strict=True,
    ):
        key = raw["id"]
        if key != node["schema:identifier"] or key in seen:
            raise ValueError(f"Unpaired or duplicate ID {key}")
        seen.add(key)
        metrics = classify(node)
        if raw["providerSlug"] == "wienbibliothek-im-rathaus" and (
            node["schema:name"] or ""
        ).startswith("Brief an "):
            metrics.add("letter_prefix")
            if "kp:publicationPlace" in metrics:
                metrics.add("letter_publication")
        for v in raw["placeValues"]:
            if v["uris"]:
                metrics.add("uri:" + v["field"])
            if v["institutionCoordinates"]:
                metrics.add("coordinates:" + v["field"])
        for s in node["kp:statements"]:
            combinations[
                (
                    s["kp:sourceField"],
                    s["kp:predicate"],
                    s["kp:producer"],
                    s["kp:status"],
                )
            ] += 1
        if (
            "kp:publicationPlace" in metrics
            and raw["providerSlug"] == "wienbibliothek-im-rathaus"
        ):
            for label in set(node.get("kp:dcType") or []):
                types[label] += 1
                examples.setdefault(label, key)
        totals.update(metrics)
        providers[raw["providerSlug"]].update(metrics)
    expected = json.loads((root / "samples/stats.json").read_text(encoding="utf-8"))
    if not seen or len(seen) != sum(p["open"] for p in expected["providers"].values()):
        raise ValueError("Unexpected selection size")
    return {
        "totals": totals,
        "providers": providers,
        "statements": {" | ".join(k): v for k, v in combinations.items()},
        "wienbibliothek_publication_types": types.most_common(25),
        "example_ids": {k: examples[k] for k, _ in types.most_common(25)},
    }


if __name__ == "__main__":
    print(json.dumps(audit(ROOT), sort_keys=True))
