# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Profile the EDM object records of a harvested slice: properties, literal and entity values, entity URI schemes
and the authorities they link to.

Reads <slice>/records/*.json as written by scripts/harvest.py (each file holds "search", the search document,
and "object", the response of the /object/ endpoint) and writes data/analysis/edm_profile_<slice>.json and .md.

For every property of the ProvidedCHO it counts the records that carry it, how many values are language-tagged
literals and how many are entities (objects with an "id"), the entity types, the URI scheme of the entity ids
(the id up to its last ":" or "/" segment, so urn:GrazMuseum5:place:<uuid> becomes urn:GrazMuseum5:place),
and every link property on the entities (exactMatch, sameAs and the like) by target host. It also checks whether
each EDM spatial label equals a value of the search document's spatial field, because the pipeline reads places
from either.

Single-file script regime (standard library only). Usage:
    python analysis/profile_edm.py [--slice data/graz-museum] [--out-dir data/analysis]
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

ENTITY_KEYS = frozenset({"id", "type", "prefLabel"})


def uri_scheme(uri: str) -> str:
    """Strip the record-specific last segment of an entity id, keeping the namespace."""
    if uri.startswith(("http://", "https://")):
        parts = urlsplit(uri)
        path = parts.path.rstrip("/").rsplit("/", 1)[0]
        return f"{parts.netloc}{path}"
    if "#" in uri:
        return uri.split("#", 1)[0] + "#"
    if ":" not in uri:
        # some providers put a bare label where the entity id belongs
        return "(bare label as id)"
    return re.sub(r"[:/][^:/]*$", "", uri)


def link_target(value: str) -> str:
    """Host plus first path segment, which names the authority (d-nb.info/gnd, www.wikidata.org/entity)."""
    parts = urlsplit(value)
    first = parts.path.strip("/").split("/", 1)[0]
    return f"{parts.netloc}/{first}" if parts.netloc else value


def label_of(entity: dict) -> str | None:
    labels = _values(entity.get("prefLabel") or [])
    if not labels:
        return None
    # providers write prefLabel as language-tagged objects or as plain strings
    return labels[0].get("@value") if isinstance(labels[0], dict) else str(labels[0])


def _rights_relation(aggregation: dict) -> str:
    """Compare the rights of the shown image (isShownBy) with the rights of the aggregation."""
    record = aggregation.get("edmRights")
    shown = aggregation.get("isShownBy")
    image = shown.get("edmRights") if isinstance(shown, dict) else None
    if image is None:
        return "no isShownBy rights"
    return "same" if image == record else f"differs: {record} / {image}"


def _values(value: object) -> list:
    return value if isinstance(value, list) else [value]


def build(slice_dir: Path) -> tuple[dict, list[dict]]:
    files = sorted((slice_dir / "records").glob("*.json"))
    if not files:
        sys.exit(f"no records in {slice_dir / 'records'}; run scripts/harvest.py first")
    errors: list[dict] = []
    records = 0
    props: dict[str, dict] = defaultdict(
        lambda: {
            "records": 0,
            "literals": 0,
            "entities": 0,
            "other": 0,
            "entity_types": Counter(),
            "schemes": Counter(),
            "links": Counter(),
            "distinct_entities": set(),
            "linked_entities": set(),
            "examples": [],
        }
    )
    spatial_match = Counter()
    rights = Counter()
    for path in files:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            cho = doc["object"]["metadata"]["aggregatedCHO"]
        except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
            errors.append({"file": path.name, "error": repr(exc)})
            continue
        records += 1
        for name, value in cho.items():
            if name in ("id", "type"):
                continue
            p = props[name]
            p["records"] += 1
            for item in _values(value):
                _add_value(p, item)
        rights[_rights_relation(doc["object"]["metadata"])] += 1
        search_spatial = set(doc.get("search", {}).get("spatial") or [])
        for entity in _values(cho.get("spatial") or []):
            if isinstance(entity, dict):
                spatial_match[
                    "equal" if label_of(entity) in search_spatial else "differs"
                ] += 1
    profile = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "slice": str(slice_dir),
        "records": records,
        "edm_spatial_label_in_search_spatial": dict(spatial_match),
        "image_rights_vs_record_rights": dict(rights),
        "properties": {
            name: _summarise(p, records) for name, p in sorted(props.items())
        },
    }
    return profile, errors


def _add_value(p: dict, item: object) -> None:
    if isinstance(item, dict) and "id" in item:
        p["entities"] += 1
        p["entity_types"][item.get("type")] += 1
        p["schemes"][uri_scheme(item["id"])] += 1
        p["distinct_entities"].add(item["id"])
        for key, link in item.items():
            if key in ENTITY_KEYS:
                continue
            for target in _values(link):
                # sameAs may hold nested entities, whose own id is the link
                uri = target.get("id", "") if isinstance(target, dict) else str(target)
                if not uri.startswith(("http://", "https://")):
                    continue  # altLabel, biographicalInformation and other literals are not links
                p["linked_entities"].add(item["id"])
                p["links"][f"{key} -> {link_target(uri)}"] += 1
        if len(p["examples"]) < 3:
            p["examples"].append(item)
    elif isinstance(item, dict) and "@value" in item:
        p["literals"] += 1
        if len(p["examples"]) < 3:
            p["examples"].append(item)
    else:
        p["other"] += 1
        if len(p["examples"]) < 3:
            p["examples"].append(item)


def _summarise(p: dict, records: int) -> dict:
    return {
        "records": p["records"],
        "records_pct": round(100 * p["records"] / records, 1) if records else 0.0,
        "literal_values": p["literals"],
        "entity_values": p["entities"],
        "other_values": p["other"],
        "distinct_entities": len(p["distinct_entities"]),
        "distinct_entities_with_link": len(p["linked_entities"]),
        "entity_types": dict(p["entity_types"]),
        "uri_schemes": dict(p["schemes"].most_common()),
        "links": dict(p["links"].most_common()),
        "examples": p["examples"],
    }


def render_markdown(profile: dict) -> str:
    lines = [
        f"# EDM profile of {profile['slice']}, generated {profile['generated']}",
        "",
        f"{profile['records']} object records. Produced by `analysis/profile_edm.py`.",
        "",
        "| Property | records % | plain strings | tagged literals | entities | distinct entities | with link | URI schemes | links |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, s in profile["properties"].items():
        schemes = "; ".join(f"{k} ({v})" for k, v in s["uri_schemes"].items())
        links = "; ".join(f"{k} ({v})" for k, v in s["links"].items())
        lines.append(
            f"| `{name}` | {s['records_pct']} | {s['other_values']} | {s['literal_values']} | {s['entity_values']} | {s['distinct_entities']} | {s['distinct_entities_with_link']} | {schemes} | {links} |"
        )
    lines += [
        "",
        f"EDM spatial label equal to a search-document spatial value: {profile['edm_spatial_label_in_search_spatial']}",
        "",
        f"Image rights (isShownBy) against record rights: {profile['image_rights_vs_record_rights']}",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--slice", type=Path, default=Path("data/graz-museum"))
    parser.add_argument(
        "--slices-under",
        type=Path,
        help="profile every <dir>/<slug>/records slice, e.g. data/analysis/edm_sample",
    )
    parser.add_argument("--out-dir", type=Path, default=Path("data/analysis"))
    args = parser.parse_args(argv)
    slices = (
        sorted(d for d in args.slices_under.iterdir() if (d / "records").is_dir())
        if args.slices_under
        else [args.slice]
    )
    profiles, errors = [], []
    for slice_dir in slices:
        profile, slice_errors = build(slice_dir)
        profile["errors"] = slice_errors
        profiles.append(profile)
        errors.extend(slice_errors)
    stem = f"edm_profile_{(args.slices_under or args.slice).name}"
    payload = (
        profiles[0]
        if len(profiles) == 1 and not args.slices_under
        else {"slices": profiles}
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / f"{stem}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (args.out_dir / f"{stem}.md").write_text(
        "\n".join(render_markdown(p) for p in profiles), encoding="utf-8"
    )
    print(
        f"{len(profiles)} slices, {sum(p['records'] for p in profiles)} records, {len(errors)} errors"
    )
    for err in errors:
        print(f"  {err['file']}: {err['error']}")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
