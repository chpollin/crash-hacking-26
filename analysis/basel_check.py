"""Build the three-record Basel check outside all study and site directories."""

import argparse
import json
import shutil
from html import escape
from pathlib import Path

from analysis.evidence_study import CASES, GRAPH, SITE, VERSION, require, source
from analysis.place_links import canonical
from analysis.place_replay import _authority_uri, replay
from analysis.place_roles import records
from analysis.value_selection import select, source_value
from pipeline.values import as_list, text_of

ALBUM = (
    "f2d0e389-7480-42c0-90f8-3a00719f6e8a",
    "sigmund-freud-museum",
    "8247a5d1b4d007008f05a24cf40bde54",
)
ROWS = [
    ("Print", CASES["print"], 0, "Place of manufacture", None),
    (
        "Concert",
        CASES["concert"],
        24,
        "Place role unspecified",
        "sws.geonames.org/2661604",
    ),
    ("Photo album", ALBUM, 47, "Place role unspecified", "sws.geonames.org/7285161"),
]
BASEL = "kp:place/label-basel"


def render_row(label, case, shard, role, expected, entity):
    key, slug, pack = case
    payload = json.loads((SITE / f"detail-{pack}.json").read_text(encoding="utf-8"))
    obj = payload["objects"][key]
    require(payload["buildVersion"] == VERSION and obj["id"] == key, key)
    require(
        obj["metadataRights"] == "http://creativecommons.org/publicdomain/zero/1.0/",
        key,
    )
    (place,) = [p for p in obj["places"] if p["label"] == "Basel"]
    (record,) = (
        r
        for r in records([GRAPH / f"records-{shard:04}.jsonld"])
        if r["schema:identifier"] == key
    )
    (stmt,) = [s for s in record["kp:statements"] if s["@id"] == place["ref"]]
    require(
        stmt["kp:object"] == BASEL and place["identity"]["status"] == "disputed", key
    )
    route, old, reversed_id = replay(stmt, entity, place["identity"])
    require(
        route == "node"
        and old == ROWS[1][-1]
        and reversed_id == "d-nb.info/gnd/4004617-5",
        key,
    )
    field = stmt["kp:sourceField"]
    wording = stmt["kp:verbatim"].strip()
    raw = source(slug, key)
    evidence = source_value(raw, field, wording)
    candidates = [
        canonical(u) for link in entity["schema:sameAs"] if (u := _authority_uri(link))
    ]
    result = select(evidence, candidates)
    require(result == select(evidence, candidates[::-1]) and result[1] == expected, key)
    (pos,) = [i for i, v in enumerate(as_list(raw[field])) if text_of(v)[0] == wording]
    if expected:
        require(pos == evidence[1], key)
        mark = "Supplied"
        value = "GeoNames " + result[1].split("/")[-1]
        detail = escape(evidence[2][0][0])
        style = "supplied"
    else:
        require(
            evidence[0] == "ambiguous_value"
            and field == "spatial"
            and all("@value" in v for v in raw[field]),
            key,
        )
        mark, value, style = "Open", "No ID supplied", "open"
        detail = "Both language versions name Basel without an identifier."
    return f"""<details class="{style}"><summary><span><b>{label}</b><small>{role}</small></span>
    <span><strong>{mark}</strong>{value}</span></summary>
    <div><code>{escape(field)}[{pos}]</code> &nbsp; {escape(wording)}<br>{detail}<br>
    <a href="https://kulturpool.at/objekte/{key}">Kulturpool record</a></div></details>"""


def build(out):
    ids = {case[0] for _, case, *_ in ROWS}
    require(len(ids) == len(ROWS) == 3, "record partition")
    (entity,) = (e for e in records([GRAPH / "entities.jsonld"]) if e["@id"] == BASEL)
    rows = "".join(render_row(*row, entity) for row in ROWS)
    html = Path(__file__).with_name("basel_check.html").read_text(encoding="utf-8")
    require(html.count("<!--rows-->") == 1, "template")
    out.mkdir(parents=True, exist_ok=False)
    for name in ("inter-latin.woff2", "OFL-Inter.txt"):
        shutil.copyfile(Path("site/fonts") / name, out / name)
    (out / "index.html").write_text(html.replace("<!--rows-->", rows), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
