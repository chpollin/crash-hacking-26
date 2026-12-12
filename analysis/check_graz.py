"""Check three S3 abstentions against the same disputed Graz entry."""

from analysis._place_audit import authority_candidates, disputed_case
from analysis.evidence_study import GRAPH, require
from analysis.place_roles import records
from analysis.value_selection import select, source_paths, source_value

CASES = (
    (
        (
            "4c4d28ee-f139-40d5-ab35-decb13ded68e",
            "oeaw-arche",
            "a6991a7badc2545bfbf88cdc5f63f940",
        ),
        24,
        "multiple_ids",
    ),
    (
        (
            "eb50e5fe-eeec-408a-96eb-d46fe20647bc",
            "graz-museum-core",
            "f38501e6abc5f50631ba275efd5e1111",
        ),
        14,
        "local_urn",
    ),
    (
        (
            "e074f87a-991c-41bd-a8a6-f2b1ca8430c2",
            "mmnoe",
            "1d41a3d6bea803c2070328517fddce5e",
        ),
        23,
        "literal",
    ),
)


def check():
    (entity,) = (
        e
        for e in records([GRAPH / "entities.jsonld"])
        if e["@id"] == "kp:place/label-graz"
    )
    candidates = authority_candidates(entity)
    for case, shard, kind in CASES:
        key = case[0]
        raw, field, wording, old, reverse = disputed_case(case, shard, "Graz", entity)
        require(
            (old, reverse)
            == ("sws.geonames.org/2778067", "www.wikidata.org/entity/Q13298"),
            key,
        )
        evidence = source_value(raw, field, wording)
        require(field == "spatial" and evidence[1] == 0, key)
        item = raw[field][0]
        paths = source_paths(raw, field, evidence)["identifier_paths"]
        if kind == "multiple_ids":
            require(
                [p["path"][-2:] for p in paths] == [["sameAs", i] for i in (2, 3, 4)],
                key,
            )
            require(
                {p["normalized"] for p in paths}
                == {
                    "www.wikidata.org/entity/Q13298",
                    "d-nb.info/gnd/2028261-8",
                    "d-nb.info/gnd/4021912-4",
                }
                <= set(candidates),
                key,
            )
        elif kind == "local_urn":
            require(
                item["id"]
                == "urn:GrazMuseum5:place:3267ed0a-10a3-4225-afd7-7ae8b446361e"
                and not paths,
                key,
            )
        else:
            require(item == {"@value": "Graz", "@language": "de"} and not paths, key)
        reason = "multiple_ids" if kind == "multiple_ids" else "no_id"
        require(
            select(evidence, candidates)
            == select(evidence, candidates[::-1])
            == (reason, None),
            key,
        )
        print(key, kind, old, reverse, reason)


if __name__ == "__main__":
    check()
