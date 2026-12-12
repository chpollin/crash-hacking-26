"""Compare exported disputed links with literal URI evidence in S3 source fields."""

import gzip
import json
from collections import Counter
from pathlib import Path

from analysis.eda import uris_in


def canonical(uri: str) -> str:
    return uri.removeprefix("https://").removeprefix("http://").rstrip("/")


def audit(root: Path) -> dict:
    site = root / "site/full-open/data"
    manifest = json.loads((site / "workspace.json").read_text(encoding="utf-8"))
    pending = {}
    counts = Counter()
    for collection in manifest["collections"]:
        for path in collection["details"]:
            pack = json.loads((site / path).read_text(encoding="utf-8"))
            if pack["buildVersion"] != manifest["buildVersion"]:
                raise ValueError(path)
            for key, obj in pack["objects"].items():
                if key != obj["id"] or key in pending:
                    raise ValueError(key)
                links = []
                for place in obj["places"]:
                    identity = place["identity"]
                    counts[identity["status"]] += 1
                    if place.get("coordinateSource"):
                        counts["coordinate_source"] += 1
                    if identity.get("uri"):
                        links.append((place["sourceField"], canonical(identity["uri"])))
                pending[key] = links or None

    for path in sorted((root / "samples/S3").glob("*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            for line in stream:
                raw = json.loads(line)
                key = raw["kp_id"]
                links = pending.pop(key)
                counts["records"] += 1
                if not links:
                    continue
                cho = raw["content"]["aggregatedCHO"]
                missing = False
                for field, uri in links:
                    if uri in {canonical(v) for v in uris_in(cho.get(field))}:
                        counts["present_in_field"] += 1
                    else:
                        counts["absent:" + field] += 1
                        missing = True
                if missing:
                    counts["records_with_absence"] += 1
    if pending or not counts["records"]:
        raise ValueError("Source and workspace IDs differ")
    return {"build": manifest["buildVersion"], "counts": counts}


if __name__ == "__main__":
    print(json.dumps(audit(Path("data")), sort_keys=True))
