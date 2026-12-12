"""Build the local comparison from one frozen CRASH export. Run from the repo root."""

import argparse
import gzip
import json
import shutil
from pathlib import Path

from analysis.eda import uris_in
from analysis.place_links import canonical
from analysis.place_roles import records

CASES = {
    "kulm": (
        "2b92ab29-42fc-457a-8160-b54a70981025",
        "readcoop-franzi",
        "b8b65ef91306bf4e8e96653954e3c606",
    ),
    "letter": (
        "881ce82c-41f1-48e0-a86a-492927b58579",
        "wien-bibliothek",
        "101c7046681a2ccbfd3cab57dfa09f4f",
    ),
    "print": (
        "0ed340d7-f050-477f-af4d-316be1bf9c94",
        "akademie-der-bildenden-kuenste-core",
        "cc25c34411bd9b412cb280eb184c5564",
    ),
    "concert": (
        "392e6bee-d783-4de0-8241-14a68b05f8c5",
        "oeaw-arche",
        "5b23eaaa5c29daaada3fcfce9854e4d8",
    ),
}
VERSION = "ced31085697fc0346ea94570"
GRAPH = Path("data/graph/S3")
SITE = Path("data/site/full-open/data/workspace")
ROLES = {
    "kp:place": "unknown",
    "kp:creationPlace": "creation",
    "kp:depictedPlace": "depicted",
    "kp:publicationPlace": "publication",
}


def source(slug, key):
    (path,) = Path("data/samples/S3").glob(f"{slug}__*.jsonl.gz")
    with gzip.open(path, encoding="utf-8", mode="rt") as stream:
        (row,) = (
            json.loads(line)
            for line in stream
            if key in line and json.loads(line)["kp_id"] == key
        )
    return row["content"]["aggregatedCHO"]


def require(condition, key):
    if not condition:
        raise ValueError(f"Evidence mismatch for {key}")


def assemble():
    wanted = {case[0] for case in CASES.values()}
    graph = {}
    for row in records(sorted(GRAPH.glob("records-*.jsonld"))):
        key = row["schema:identifier"]
        if key in wanted:
            require(key not in graph, key)
            graph[key] = row
    require(graph.keys() == wanted, "case IDs")
    entities = {e["@id"]: e for e in records([GRAPH / "entities.jsonld"])}
    result = {}
    for name, (key, slug, pack) in CASES.items():
        raw = source(slug, key)
        node = graph[key]
        payload = json.loads((SITE / f"detail-{pack}.json").read_text(encoding="utf-8"))
        obj = payload["objects"][key]
        require(payload["buildVersion"] == VERSION and obj["id"] == key, key)
        time = node["kp:timeSpan"]
        require(
            time["kp:begin"] == obj["time"]["start"]
            and time["kp:timeRole"] == obj["time"]["role"]
            and time["kp:sourceField"] == obj["time"]["sourceField"],
            key,
        )
        fields = {}
        for field in [time["kp:sourceField"], "temporal", "spatial"]:
            values = raw.get(field, [])
            labels = [
                v
                if isinstance(v, str)
                else v.get("@value") or v["prefLabel"][0]["@value"]
                for v in values
            ]
            if labels:
                fields[field] = labels
        require(str(time["kp:begin"]) in " ".join(fields[time["kp:sourceField"]]), key)
        places = []
        statements = {s["@id"]: s for s in node["kp:statements"]}
        require(len(statements) == len(obj["places"]), key)
        for place in obj["places"]:
            s = statements[place["ref"]]
            field = s["kp:sourceField"]
            require(
                s["kp:verbatim"] in fields[field]
                and s["kp:verbatim"] == place["value"]
                and s["kp:producer"] == place["producer"]
                and ROLES[s["kp:predicate"]] == place["role"],
                key,
            )
            link = place["identity"]
            uri = link["uri"]
            if uri:
                require(
                    link["status"] == "disputed"
                    and any(
                        v["@id"] == uri and v["kp:status"] == "doubted"
                        for v in entities[s["kp:object"]]["schema:sameAs"]
                    ),
                    key,
                )
            else:
                require(link["status"] == "unknown", key)
            places.append(
                {
                    "value": place["value"],
                    "label": place["label"],
                    "field": field,
                    "rule": place["producer"],
                    "role": place["role"],
                    "node": s["kp:object"],
                    "uri": uri,
                    "status": link["status"],
                    "inField": bool(
                        uri
                        and canonical(uri)
                        in {canonical(x) for x in uris_in(raw[field])}
                    ),
                }
            )
        result[name] = {
            "id": key,
            "title": obj["title"],
            "fields": fields,
            "time": obj["time"],
            "places": places,
            "record": obj["sourceUrl"],
            "portal": obj["kulturpoolUrl"],
            "rights": obj["metadataRights"],
            "collection": obj["collectionId"],
            "build": VERSION,
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    out = parser.parse_args().output
    data = assemble()
    out.mkdir(parents=True, exist_ok=True)
    for file in ("index.html", "study.css", "study.js"):
        shutil.copyfile(Path(__file__).with_name("evidence_ui") / file, out / file)
    for font in ("inter-latin.woff2", "OFL-Inter.txt"):
        shutil.copyfile(Path("site/fonts") / font, out / font)
    (out / "cases.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
