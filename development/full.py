"""Build the graph of the whole December S3 with every coordinate that already lies on this machine.

No request leaves the machine. Coordinates come from two places:
- the authority cache of stage 4, read offline
- the published S2 site in this repository's history (branch gh-pages), whose places carry the
  coordinates, the authority record behind them and the rule that linked a name to it

The second source repeats earlier results of the same pipeline and adds no new judgement. A name takes
the place it had in the published site only where that site gave the name exactly one place, through
one rule or one identifier. The link keeps its producer and its status, so a rule stays a proposal.
Enclosing places are not taken over.

The output is a graph for site/build_site_data.py and site/build_workspace.py. It replaces nothing:
data/graph/S3 stays the frozen graph the analyses refer to.

Usage: python -X utf8 -m development.full OUTPUT   (a new directory outside the repository)
"""

import argparse
import json
import os
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

from development.build import PILOT, ROOT
from pipeline import _common, build, reconcile


def published() -> tuple[dict, list[dict]]:
    """Places and records of the published S2 site, read from Git."""

    def read(path: str) -> dict:
        return json.loads(
            subprocess.run(
                ["git", "show", f"{PILOT}:{path}"],
                cwd=ROOT,
                check=True,
                capture_output=True,
            ).stdout
        )

    listing = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", PILOT, "data/bins/", "data/explore-records/"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.split()  # fmt: skip
    return read("data/bins.json")["places"], [
        record for path in listing for record in read(path)["records"]
    ]


def earlier_links(places: dict, records: list[dict]) -> tuple[dict, dict]:
    """The one place with coordinates of each name a rule linked, and of each identifier a house gave."""
    names, uris = defaultdict(set), defaultdict(set)
    for record in records:
        placement = record.get("placement") or {}
        link = placement.get("link")
        if not link:
            continue
        # A span means that the name was found inside a longer text.
        if link["origin"] == "rule" and placement["span"] is None:
            names[placement["verbatim"]].add(
                (placement["place"], link["uri"], link["producer"])
            )
        elif link["producer"] == "kulturpool:edm":
            uris[link["uri"]].add(placement["place"])
    located = {key for key, place in places.items() if place.get("lat") is not None}

    def single(found: dict, place_of) -> dict:
        return {
            key: next(iter(hits))
            for key, hits in found.items()
            if len(hits) == 1 and place_of(next(iter(hits))) in located
        }

    return single(names, lambda hit: hit[0]), single(uris, lambda hit: hit)


def add_published(stage: Path) -> Counter:
    """Give the places the offline cache left without coordinates their place in the published site."""
    places, records = published()
    names, uris = earlier_links(places, records)
    resolution = json.loads((stage / "resolution.json").read_text(encoding="utf-8"))
    entities = {
        entity["@id"]: entity for entity in _common.read_jsonl(stage / "entities.jsonl")
    }
    counts: Counter = Counter()
    for row in _common.read_jsonl(stage / "places.jsonl"):
        result = resolution[row["key"]]
        if row["candidateOnly"] or not result["isPlace"] or result["hasGeo"]:
            continue
        given = [uri for found in row["authorities"].values() for uri in found]
        targets = {uris[uri] for uri in given if uri in uris}
        if given:
            if len(targets) != 1:
                continue
            place = targets.pop()
            uri = next(uri for uri in given if uri in uris)
            via, origin, status, producer = (
                "institution-uri",
                "institution",
                "stated-by-source",
                "kulturpool:edm",
            )
        else:
            hits = {names[label] for label in row["labels"] if label in names}
            if len(hits) != 1:
                continue
            place, uri, producer = hits.pop()
            via, origin, status = producer, "rule", "proposal"
        old = places[place]
        entity = entities.setdefault(
            f"kp:place/{place}", reconcile._new_entity(f"kp:place/{place}", old["name"])
        )
        if old.get("sameAs"):
            reconcile._append_same(
                entity,
                old["sameAs"],
                old["sameAsOrigin"],
                old["sameAsStatus"],
                old["sameAsProducer"],
            )
        reconcile._append_same(entity, uri, origin, status, producer)
        if old.get("granularity"):
            entity.setdefault("kp:granularity", old["granularity"])
        entity.setdefault(
            "schema:geo", reconcile._geo_node((old["lat"], old["lon"]), old["geoFrom"])
        )
        resolution[row["key"]] = {
            "placeId": entity["@id"], "isPlace": True, "via": via, "reason": None, "linkUri": uri, "hasGeo": True,
        }  # fmt: skip
        counts[via] += row["mentions"]
    used = {result["placeId"] for result in resolution.values()}
    used |= {
        parent["@id"]
        for entity in entities.values()
        for parent in entity.get("kp:within", [])
    }
    _common.write_jsonl(
        stage / "entities.jsonl",
        [reconcile._ordered(entities[key]) for key in sorted(entities) if key in used],
    )
    _common.write_json(stage / "resolution.json", resolution)
    return counts


def main(out: Path) -> None:
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("Choose a new directory outside the repository")
    stage = out / "S3"
    stage.mkdir(parents=True)
    for name in ("places.jsonl", "mentions.jsonl", "records.jsonl", "timespans.jsonl"):
        os.link(_common.OUT / "S3" / name, stage / name)
    with patch.object(_common, "OUT", out):
        report = reconcile.run("S3", offline=True)
    print("places with coordinates from the cache:", report["entitiesWithGeo"])
    print("mentions placed through the published site:", dict(add_published(stage)))
    run = json.loads((stage / "reconcile-run.json").read_text(encoding="utf-8"))
    resolution = json.loads((stage / "resolution.json").read_text(encoding="utf-8"))
    run["kp:resolutionSha256"] = _common.sha256_text(_common.canonical_json(resolution))
    run["kp:producer"] = sorted(
        {
            "kulturpool:edm" if r["via"] == "institution-uri" else r["via"]
            for r in resolution.values()
            if r.get("via")
        }
    )
    run["kp:publishedSite"] = PILOT
    _common.write_jsonl(stage / "runs.jsonl", [run])
    with (
        patch.object(_common, "OUT", out),
        patch.object(build, "GRAPH_OUT", out / "graph"),
    ):
        build.run("S3", with_relations=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
