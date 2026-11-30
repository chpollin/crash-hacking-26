# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Profile EDM records per provider: properties, value kinds, entity URI schemes and the authorities they link to.

Two inputs, one profile:
- a harvested slice, <slice>/records/*.json as written by scripts/harvest.py or analysis/sample_edm.py
  ({"search": search document, "object": {"metadata": EDM aggregation}});
- export JSON Lines as written by scripts/sample.py from the Kulturpool nightly export (data/samples/S1.jsonl,
  S2.jsonl or the S3/*.jsonl.gz shards), one {"kp_id", "content": EDM aggregation, ...} per line.
Writes data/analysis/edm_profile_<name>.json and .md, one section per provider.

For every property of the ProvidedCHO it counts the records that carry it and its values by kind: plain strings,
language-tagged literals ({"@value"}) and entities (objects with an "id"). For entities it records the types, the
URI scheme of the ids (the id without its record-specific last segment, so urn:GrazMuseum5:place:<uuid> becomes
urn:GrazMuseum5:place) and every link to an http(s) URI on them (exactMatch, sameAs and the like) by authority.
It also compares the rights of the shown image (isShownBy) with the rights of the aggregation, because the
preview rule depends on the image's rights, and, for harvested slices, whether EDM spatial labels equal the
search document's spatial values.

Single-file script regime (standard library only). Usage:
    python analysis/profile_edm.py --slice data/graz-museum
    python analysis/profile_edm.py --slices-under data/analysis/edm_sample
    python analysis/profile_edm.py --export data/samples/S2.jsonl [--export ...] [--name S2]
"""

import argparse
import gzip
import json
import re
import sys
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

ENTITY_KEYS = frozenset({"id", "type", "prefLabel"})
EXAMPLES = 3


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


def _values(value: object) -> list:
    return value if isinstance(value, list) else [value]


def plain(value: object) -> str:
    """First textual reading of an EDM value: a string, a language map, an entity or a list of these."""
    if isinstance(value, list):
        return plain(value[0]) if value else ""
    if isinstance(value, dict):
        return str(value.get("@value") or value.get("id") or "")
    return str(value or "")


def label_of(entity: dict) -> str | None:
    labels = _values(entity.get("prefLabel") or [])
    return plain(labels[0]) if labels else None


def rights_relation(aggregation: dict) -> str:
    """Compare the rights of the shown image (isShownBy) with the rights of the aggregation."""
    record = plain(aggregation.get("edmRights"))
    shown = aggregation.get("isShownBy")
    image = plain(shown.get("edmRights")) if isinstance(shown, dict) else ""
    if not image:
        return "no isShownBy rights"
    return "same" if image == record else f"differs: {record} / {image}"


class PropertyStats:
    """Value kinds, entity schemes and links of one ProvidedCHO property within one provider."""

    def __init__(self) -> None:
        self.records = 0
        self.plain = 0
        self.literals = 0
        self.entities = 0
        self.entity_types: Counter = Counter()
        self.schemes: Counter = Counter()
        self.links: Counter = Counter()
        self.distinct: set[str] = set()
        self.linked: set[str] = set()
        self.with_coordinates = 0
        self.examples: list = []

    def add(self, value: object) -> None:
        self.records += 1
        for item in _values(value):
            if len(self.examples) < EXAMPLES:
                self.examples.append(item)
            if isinstance(item, dict) and "id" in item:
                self._add_entity(item)
            elif isinstance(item, dict) and "@value" in item:
                self.literals += 1
            else:
                self.plain += 1

    def _add_entity(self, item: dict) -> None:
        self.entities += 1
        uid = str(item["id"])
        self.entity_types[item.get("type")] += 1
        self.schemes[uri_scheme(uid)] += 1
        self.distinct.add(uid)
        # EDM places may carry WGS84 coordinates from the institution (wgs84_pos:lat/long in the context)
        self.with_coordinates += bool(item.get("lat") and item.get("long"))
        for key, link in item.items():
            if key in ENTITY_KEYS:
                continue
            for target in _values(link):
                # sameAs may hold nested entities, whose own id is the link
                uri = target.get("id", "") if isinstance(target, dict) else str(target)
                if not uri.startswith(("http://", "https://")):
                    continue  # altLabel, biographicalInformation and other literals are not links
                self.linked.add(uid)
                self.links[f"{key} -> {link_target(uri)}"] += 1

    def summary(self, records: int) -> dict:
        return {
            "records": self.records,
            "records_pct": round(100 * self.records / records, 1) if records else 0.0,
            "plain_values": self.plain,
            "literal_values": self.literals,
            "entity_values": self.entities,
            "distinct_entities": len(self.distinct),
            "distinct_entities_with_link": len(self.linked),
            "entities_with_coordinates": self.with_coordinates,
            "entity_types": {str(k): v for k, v in self.entity_types.items()},
            "uri_schemes": dict(self.schemes.most_common(15)),
            "uri_schemes_total": len(self.schemes),
            "links": dict(self.links.most_common(15)),
            "examples": self.examples,
        }


class ProviderProfile:
    """Accumulates the EDM profile of one provider."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.records = 0
        self.properties: dict[str, PropertyStats] = {}
        self.rights: Counter = Counter()
        self.spatial_match: Counter = Counter()

    def add(self, aggregation: dict, search: dict | None = None) -> None:
        cho = aggregation.get("aggregatedCHO")
        if not isinstance(cho, dict):
            raise ValueError("aggregation without aggregatedCHO")
        self.records += 1
        self.rights[rights_relation(aggregation)] += 1
        for name, value in cho.items():
            if name in ("id", "type"):
                continue
            self.properties.setdefault(name, PropertyStats()).add(value)
        if search is not None:
            search_spatial = set(search.get("spatial") or [])
            for entity in _values(cho.get("spatial") or []):
                label = label_of(entity) if isinstance(entity, dict) else plain(entity)
                self.spatial_match[
                    "equal" if label in search_spatial else "differs"
                ] += 1

    def summary(self) -> dict:
        return {
            "provider": self.name,
            "records": self.records,
            "image_rights_vs_record_rights": dict(self.rights),
            "edm_spatial_label_in_search_spatial": dict(self.spatial_match),
            "properties": {
                k: v.summary(self.records) for k, v in sorted(self.properties.items())
            },
        }


def _iter_slice(slice_dir: Path, errors: list[dict]) -> Iterator[tuple[dict, dict]]:
    files = sorted((slice_dir / "records").glob("*.json"))
    if not files:
        sys.exit(
            f"no records in {slice_dir / 'records'}; run scripts/harvest.py or analysis/sample_edm.py first"
        )
    for path in files:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            yield doc["object"]["metadata"], doc.get("search") or {}
        except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
            errors.append({"file": path.name, "error": repr(exc)})


def _iter_export(path: Path, errors: list[dict]) -> Iterator[dict]:
    if not path.exists():
        sys.exit(f"{path} not found; run scripts/sample.py first")
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        for number, line in enumerate(fh, 1):
            try:
                yield json.loads(line)["content"]
            except (json.JSONDecodeError, KeyError, TypeError) as exc:
                errors.append({"file": path.name, "line": number, "error": repr(exc)})


def build_slice(slice_dir: Path) -> tuple[list[dict], list[dict]]:
    errors: list[dict] = []
    profile = ProviderProfile(slice_dir.name)
    for aggregation, search in _iter_slice(slice_dir, errors):
        profile.name = plain(aggregation.get("dataProvider")) or profile.name
        try:
            profile.add(aggregation, search)
        except ValueError as exc:
            errors.append({"file": slice_dir.name, "error": str(exc)})
    return [profile.summary()], errors


def build_export(paths: list[Path]) -> tuple[list[dict], list[dict]]:
    errors: list[dict] = []
    profiles: dict[str, ProviderProfile] = {}
    for path in paths:
        for number, aggregation in enumerate(_iter_export(path, errors), 1):
            # dataProvider is a plain string for most providers and a language map for some
            name = plain(aggregation.get("dataProvider")) or "unknown"
            try:
                profiles.setdefault(name, ProviderProfile(name)).add(aggregation)
            except ValueError as exc:
                errors.append({"file": path.name, "record": number, "error": str(exc)})
    return [
        p.summary() for p in sorted(profiles.values(), key=lambda p: -p.records)
    ], errors


PLACE_PROPERTIES = ("spatial", "coverage", "currentLocation")
AGENT_PROPERTIES = ("creator", "contributor", "subject", "publisher")


def _cell(profile: dict, prop: str) -> str:
    """Share of records with the property, the dominant value kind and the top URI scheme or link authority."""
    s = profile["properties"].get(prop)
    if not s:
        return ""
    kinds = {
        "str": s["plain_values"],
        "lit": s["literal_values"],
        "ent": s["entity_values"],
    }
    kind = max(kinds, key=kinds.get)
    authority = next(iter(s["uri_schemes"]), "") if kind == "ent" else ""
    link = next(iter(s["links"]), "").split(" -> ")[-1]
    extra = ", ".join(x for x in (authority, f"links {link}" if link else "") if x)
    geo = (
        f", {s['entities_with_coordinates']} with lat/long"
        if s["entities_with_coordinates"]
        else ""
    )
    return f"{s['records_pct']:.0f}% {kind}{f' ({extra})' if extra else ''}{geo}"


def overview(profiles: list[dict]) -> list[str]:
    """One row per provider over the place and agent properties, for knowledge/data.md."""
    cols = (*PLACE_PROPERTIES, *AGENT_PROPERTIES)
    lines = [
        "## Overview of place and agent properties",
        "",
        "Cell: share of records with the property, dominant value kind (str plain string, lit language-tagged literal, ent entity with id), top URI scheme of the entities, top link authority, entities with lat/long.",
        "",
        "| Provider | records | image rights = record rights | "
        + " | ".join(f"`{c}`" for c in cols)
        + " |",
        "|---" * (len(cols) + 3) + "|",
    ]
    for p in profiles:
        same = p["image_rights_vs_record_rights"].get("same", 0)
        differs = sum(
            v
            for k, v in p["image_rights_vs_record_rights"].items()
            if k.startswith("differs")
        )
        rights = (
            f"{same} same, {differs} differ" if same or differs else "no image rights"
        )
        cells = [_cell(p, c).replace("|", "/") for c in cols]
        lines.append(
            f"| {p['provider']} | {p['records']} | {rights} | "
            + " | ".join(cells)
            + " |"
        )
    return [*lines, ""]


def render_markdown(title: str, profiles: list[dict]) -> str:
    lines = [
        f"# {title}",
        "",
        "Produced by `analysis/profile_edm.py`.",
        "",
        *overview(profiles),
    ]
    for profile in profiles:
        lines += [
            f"## {profile['provider']} ({profile['records']} records)",
            "",
            f"Image rights against record rights: {profile['image_rights_vs_record_rights']}",
            "",
            "| Property | records % | plain | tagged | entities | distinct | with link | with lat/long | URI schemes | links |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for name, s in profile["properties"].items():
            schemes = "; ".join(
                f"{k} ({v})" for k, v in list(s["uri_schemes"].items())[:4]
            )
            links = "; ".join(f"{k} ({v})" for k, v in list(s["links"].items())[:4])
            lines.append(
                f"| `{name}` | {s['records_pct']} | {s['plain_values']} | {s['literal_values']} | {s['entity_values']} "
                f"| {s['distinct_entities']} | {s['distinct_entities_with_link']} | {s['entities_with_coordinates']} | {schemes} | {links} |".replace(
                    "\n", " "
                )
            )
        if profile["edm_spatial_label_in_search_spatial"]:
            lines += [
                "",
                f"EDM spatial label equal to a search-document spatial value: {profile['edm_spatial_label_in_search_spatial']}",
            ]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--slice", type=Path, help="one harvested slice, default data/graz-museum"
    )
    source.add_argument(
        "--slices-under",
        type=Path,
        help="every <dir>/<slug>/records slice, e.g. data/analysis/edm_sample",
    )
    source.add_argument(
        "--export",
        type=Path,
        action="append",
        help="export JSON Lines from scripts/sample.py; repeatable",
    )
    parser.add_argument(
        "--name", help="name of the output, default derived from the input"
    )
    parser.add_argument("--out-dir", type=Path, default=Path("data/analysis"))
    args = parser.parse_args(argv)
    if args.export:
        profiles, errors = build_export(args.export)
        name = args.name or args.export[0].name.split(".")[0]
    elif args.slices_under:
        profiles, errors = [], []
        for slice_dir in sorted(
            d for d in args.slices_under.iterdir() if (d / "records").is_dir()
        ):
            slice_profiles, slice_errors = build_slice(slice_dir)
            profiles += slice_profiles
            errors += slice_errors
        name = args.name or args.slices_under.name
    else:
        slice_dir = args.slice or Path("data/graz-museum")
        profiles, errors = build_slice(slice_dir)
        name = args.name or slice_dir.name
    payload = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "providers": profiles,
        "errors": errors,
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"edm_profile_{name}"
    (args.out_dir / f"{stem}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    title = f"EDM profile {name}, generated {payload['generated']}"
    (args.out_dir / f"{stem}.md").write_text(
        render_markdown(title, profiles), encoding="utf-8"
    )
    print(
        f"{len(profiles)} providers, {sum(p['records'] for p in profiles)} records, {len(errors)} errors"
    )
    for err in errors[:20]:
        print(f"  {err}")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
