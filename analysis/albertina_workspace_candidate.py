"""Build the Albertina date correction with the workspace exporter (flat script pipeline).

Run python -m analysis.albertina_workspace_candidate from the repository root.
This is a one-object candidate with the existing graph as its place baseline.
"""

import json
import subprocess
import sys
from pathlib import Path

from pipeline._common import read_jsonl, write_atomic, write_jsonl
from pipeline.build import time_spans
from pipeline.normalise import raw_fields, read_sample
from pipeline.timespan import record_spans
from schema.producers import validate_record

OBJECT = "d44d0c81-fb29-4d6b-81b9-dca1d916dfd1"
BASE = Path("data/graph/S3")
STAGE = Path("data/spacetime/S3")
ROOT = Path("data/analysis/albertina-workspace-candidate")


def main() -> None:
    """Read the real original, recompute its date and verify exporter read-back."""
    source = next(row for row in read_sample("S3") if row["kp_id"] == OBJECT)
    record = next(
        row for row in read_jsonl(STAGE / "records.jsonl") if row["id"] == OBJECT
    )
    dates = raw_fields(source)["dates"]
    if dates["created"] != ["1912, 2"] or dates != record["dates"]:
        raise ValueError("Unexpected Albertina source date or normalization drift")
    spans = record_spans(
        dates,
        int(record["exportDate"][:4]),
        "creation",
        " ".join(record["title"]),
        False,
        record.get("creatorLifespans", []),
        False,
    )
    if spans["creation"] is not None or spans["dateGap"] != "unreadable":
        raise ValueError("The corrected date parser still produced a primary span")
    node = next(
        row
        for path in sorted(BASE.glob("records-*.jsonld"))
        for row in read_jsonl(path)
        if row.get("schema:identifier") == OBJECT
    )
    previous = node["kp:timeSpan"]
    node.update(
        {
            "kp:timeSpan": None,
            "kp:timeSpans": time_spans(spans),
            "kp:dateGap": spans["dateGap"],
        }
    )
    validate_record(node)
    graph = ROOT / "graph"
    graph.mkdir(parents=True, exist_ok=True)
    write_jsonl(graph / "records-0000.jsonld", [node])
    write_jsonl(graph / "entities.jsonld", read_jsonl(BASE / "entities.jsonld"))
    canonical = ROOT / "canonical.jsonl"
    write_jsonl(canonical, [record])
    out = ROOT / "workspace"
    subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "site/build_workspace.py",
            str(graph),
            "--out",
            str(out),
            "--source-records",
            str(canonical),
        ],
        check=True,
    )
    manifest = json.loads((out / "workspace.json").read_bytes())
    (collection,) = manifest["collections"]
    (shard,) = collection["details"]
    package = json.loads((out / shard).read_bytes())
    detail = package["objects"][OBJECT]
    if (
        package["buildVersion"] != manifest["buildVersion"]
        or detail["time"] is not None
        or detail["originalFields"]["created"] != ["1912, 2"]
        or detail["dateGap"] != "unreadable"
    ):
        raise ValueError(
            "The workspace candidate lost the original value or introduced a date"
        )
    summary = {
        "buildVersion": manifest["buildVersion"],
        "records": collection["count"],
        "id": OBJECT,
        "rawCreated": dates["created"],
        "previousGraphTime": previous,
        "workspaceTime": detail["time"],
        "dateGap": detail["dateGap"],
        "detail": shard,
    }
    write_atomic(ROOT / "readback.json", json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
