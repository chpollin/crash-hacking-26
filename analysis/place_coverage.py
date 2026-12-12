"""Aggregate the frozen place decisions by provider, field and catalogue wording."""

import argparse
import csv
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from analysis._place_audit import (
    BUILD,
    authority_candidates,
    load_entities,
    matched_records,
)
from analysis.evidence_study import require
from analysis.value_selection import decide
from pipeline.places import REGIONS
from pipeline.values import provider_name


def collect(root: Path):
    entities = load_entities(root)
    nodes = {k: authority_candidates(e) for k, e in entities.items()}
    groups = Counter()
    records = Counter()
    refs = set()
    for key, content, places in matched_records(root, entities):
        provider = provider_name(content)
        require(provider, key)
        before = after = False
        for p in places:
            if p.ref in refs:
                raise ValueError(p.ref)
            refs.add(p.ref)
            _, reason, old, rev, new, outcome = decide(
                content["aggregatedCHO"], p, nodes[p.node]
            )
            before |= bool(old)
            after |= bool(new)
            groups[
                provider, p.field, p.wording.strip(), outcome, old != rev, reason
            ] += 1
        records[provider, before, after] += 1
    return {
        "groups": [[*k, v] for k, v in sorted(groups.items())],
        "records": [[*k, v] for k, v in sorted(records.items())],
    }


def summarise(raw):
    groups = defaultdict(Counter)
    for provider, field, word, outcome, changed, reason, n in raw["groups"]:
        dimensions = [("all", "", ""), ("provider", provider, ""), ("field", "", field)]
        if field == "spatial":
            dimensions.append(("spatial", provider, ""))
            if word in REGIONS:
                dimensions.extend(
                    [
                        ("labels", "", ""),
                        ("region", "", word),
                        ("region-provider", provider, word),
                    ]
                )
            if word.strip("[]? ") in REGIONS:
                dimensions.append(("sensitivity", "", word.strip("[]? ")))
        for g in dimensions:
            c = groups[g]
            c[outcome] += n
            if changed:
                c["switch_withheld" if outcome == "withheld" else "switch_common"] += n
            if outcome == "withheld":
                c[reason] += n
    result = []
    for (scope, provider, label), c in sorted(groups.items()):
        kept = c["same"] + c["different"]
        before = kept + c["withheld"]
        require(
            c["switch_common"] <= kept and c["switch_withheld"] <= c["withheld"], scope
        )
        require(
            c["no_id"] + c["ambiguous_value"] + c["multiple_ids"] == c["withheld"],
            scope,
        )
        result.append(
            {
                "scope": scope,
                "provider": provider,
                "label": label,
                "statements": before + c["unlinked"],
                "before": before,
                "kept": kept,
                "withheld": c["withheld"],
                "already_open": c["unlinked"],
                "different": c["different"],
                "switch_common": c["switch_common"],
                "switch_withheld": c["switch_withheld"],
                "no_supported_id": c["no_id"],
                "ambiguous": c["ambiguous_value"],
                "multiple": c["multiple_ids"],
            }
        )
    return result


def verify(rows, records):
    def totals(scope):
        s = Counter()
        for row in rows:
            if row["scope"] == scope:
                s.update({k: v for k, v in row.items() if isinstance(v, int)})
        return s

    all_rows = totals("all")
    require(
        all_rows == totals("field") == totals("provider"), "field/provider partition"
    )
    require(
        totals("region") == totals("region-provider") == totals("labels"),
        "label partition",
    )
    spatial = next(r for r in rows if r["scope"] == "field" and r["label"] == "spatial")
    require(
        totals("spatial")
        == Counter({k: v for k, v in spatial.items() if isinstance(v, int)}),
        "spatial partition",
    )
    require(
        [
            all_rows[k]
            for k in (
                "statements",
                "before",
                "kept",
                "withheld",
                "switch_common",
                "switch_withheld",
            )
        ]
        == [338851, 279862, 119740, 160122, 6939, 96879],
        BUILD,
    )
    require(
        len(records) == 36 and sum(r["records"] for r in records) == 770282, "providers"
    )
    require(
        [sum(r[k] for r in records) for k in ("before", "kept")] == [251670, 104635],
        "record coverage",
    )


def build(raw, out):
    rows = summarise(raw)
    counts = defaultdict(Counter)
    for provider, before, after, n in raw["records"]:
        require(before or not after, provider)
        counts[provider].update(
            records=n,
            before=n * before,
            kept=n * after,
            lost_last=n * (before and not after),
        )
    records = [dict(provider=p, **c) for p, c in sorted(counts.items())]
    verify(rows, records)
    out.mkdir(parents=True, exist_ok=False)
    for file, data in [("statements", rows), ("records", records)]:
        with (out / f"{file}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    payload = json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")
    (out / "index.html").write_text(
        html.replace("/*DATA*/", payload).replace("<!--BUILD-->", BUILD),
        encoding="utf-8",
    )
    for name in ("inter-latin.woff2", "OFL-Inter.txt"):
        shutil.copyfile(Path("site/fonts") / name, out / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    build(collect(Path("data")), parser.parse_args().out)
