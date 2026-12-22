"""Checks of network/build.py on small real fixtures copied from the harvest and sample S1.

Fixtures: six Graz Museum EDM records sharing the subject "Tummelplatz (Graz)"; OÖ Landes-Kultur specimens of
one collecting event, a pair with the same isShownBy image and an "anonym" specimen; Wienbibliothek letters,
three to August Silberstein by one sender, one whose addressee's surname is not in the title (case differs),
one to Josef Lewinsky with spatial "o.O."; S-mini.jsonl, export lines with Albrecht Dürer under one GND URI in two providers,
Wien Museum records with placeholder# entity ids and an "Unbekannt" creator.
"""

import collections
import gzip
import json
from pathlib import Path

import pytest
from build import (
    ORIGIN_RANK,
    Entities,
    _correspondence,
    build,
    harvest_to_records,
    linkable,
    project,
    rule,
)
from record_graph import label_of

FX = Path(__file__).parent / "fixtures"
GRAZ, OPEN, EXPORT = FX / "graz-museum" / "records", FX / "open", FX / "S-mini.jsonl"


def read(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line
    ]


@pytest.fixture(scope="module")
def harvest(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("harvest")
    summary = build(out, graz_dir=GRAZ, open_dir=OPEN, candidates=True)
    assert summary["errors"] == []
    return out


@pytest.fixture(scope="module")
def export(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("export")
    assert build(out, source=EXPORT, candidates=True)["errors"] == []
    return out


def raw_values() -> dict[str, dict[str, list[str]]]:
    """Source field values per Kulturpool id, from the fixture files themselves."""
    docs = {}
    for f in GRAZ.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))["search"]
        docs[d["id"]] = d
    for f in OPEN.glob("*.jsonl.gz"):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                d = json.loads(line)
                docs[d["id"]] = d
    for line in read(EXPORT):
        cho = line["content"]["aggregatedCHO"]
        docs[line["kp_id"]] = {
            k: [label_of(x) for x in (v if isinstance(v, list) else [v])]
            for k, v in cho.items()
            if k != "id"
        }
    return docs


def test_placeholder_values_never_link() -> None:
    for value in (
        "o.O.",
        "[o.O.]",
        "unbekannt",
        "Unbekannt",
        "anonym",
        "UNBEKANNT (Person)",
        "Salinenverwaltung (Jahr unbekannt)",
        "s.l.",
    ):
        assert not linkable(value), value
    assert linkable("Graz") and linkable("Bude, Leopold (Fotograf)")


def test_placeholder_creates_no_statement_and_no_relation(
    harvest: Path, export: Path
) -> None:
    for out in (harvest, export):
        records = read(out / "records.jsonl")
        assert all(
            linkable(s["kp:verbatim"])
            for r in records
            for s in r["kp:statements"]
            if s["kp:predicate"] != "kp:period"
        )
        entities = {e["@id"]: e for e in read(out / "entities.jsonl")}
        assert not any(
            "placeholder" in e.get("kp:sourceUri", "") for e in entities.values()
        )
        for rel in read(out / "relations.jsonl"):
            assert linkable(
                entities.get(rel["kp:basis"], {}).get("schema:name", rel["kp:basis"])
            )
    # the letter with spatial "o.O." still exists as a record, only without a place statement
    letter = next(
        r for r in read(harvest / "records.jsonl") if "Lewinsky" in r["schema:name"]
    )
    assert not any(s["kp:sourceField"] == "spatial" for s in letter["kp:statements"])


def test_letter_edge_requires_title_confirmation(harvest: Path) -> None:
    edges = read(harvest / "correspondence.jsonl")
    assert sorted((e["kp:target"], e["kp:letters"]) for e in edges) == [
        ("kp:person/wienbibliothek-im-rathaus/lewinsky-josef", 1),
        ("kp:person/wienbibliothek-im-rathaus/silberstein-august", 3),
    ]
    unconfirmed = next(
        r
        for r in read(harvest / "records.jsonl")
        if r["schema:name"] == "Brief an Marie Eugenie delle Grazie"
    )
    assert any(
        s["kp:sourceField"] == "subject" and s["kp:predicate"] == "kp:person"
        for s in unconfirmed["kp:statements"]
    )
    assert _correspondence(unconfirmed) == []
    confirmed = next(
        r
        for r in read(harvest / "records.jsonl")
        if r["schema:name"] == "Brief an August Silberstein"
    )
    assert _correspondence(confirmed)
    assert _correspondence({**confirmed, "schema:name": "Brief an einen Freund"}) == []


def test_hub_key_above_threshold_yields_no_record_pairs(tmp_path: Path) -> None:
    build(tmp_path, graz_dir=GRAZ, open_dir=tmp_path / "none", specific=3)
    hubs = json.loads((tmp_path / "hubs.json").read_text(encoding="utf-8"))["hubs"]
    hub_keys = {h["kp:basis"] for h in hubs}
    assert any(h["schema:name"] == "Bude, Leopold" for h in hubs) and all(
        h["records"] > 3 for h in hubs
    )
    assert not [
        r for r in read(tmp_path / "relations.jsonl") if r["kp:basis"] in hub_keys
    ]


def test_groups_replace_pairs_above_pair_max(tmp_path: Path) -> None:
    build(tmp_path, graz_dir=GRAZ, open_dir=tmp_path / "none", pair_max=3)
    groups = read(tmp_path / "groups.jsonl")
    tummelplatz = next(
        g
        for g in groups
        if g["kp:size"] == 6 and g["kp:relationType"] == "kp:samePlace"
    )
    members = [
        r
        for r in read(tmp_path / "relations.jsonl")
        if r["kp:target"] == tummelplatz["@id"]
    ]
    assert len(members) == 6 and all(
        r["kp:basis"] == tummelplatz["kp:basis"] for r in members
    )
    assert not [
        r
        for r in read(tmp_path / "relations.jsonl")
        if r["kp:basis"] == tummelplatz["kp:basis"]
        and r["kp:target"].startswith("kp:record/")
    ]


def test_institution_verbatim_equals_a_source_value(
    harvest: Path, export: Path
) -> None:
    docs = raw_values()
    checked = 0
    for out in (harvest, export):
        for rec in read(out / "records.jsonl"):
            doc = docs[rec["schema:identifier"]]
            for s in rec["kp:statements"]:
                assert s["kp:origin"] == "institution"
                if s["kp:sourceField"] == "dateMin/dateMax":
                    assert s["kp:verbatim"] == f"{doc['dateMin']}/{doc['dateMax']}"
                else:
                    assert s["kp:verbatim"] in doc[s["kp:sourceField"]], (
                        s,
                        doc.get(s["kp:sourceField"]),
                    )
                checked += 1
    assert checked > 50


def test_every_relation_rests_on_existing_statements_and_entities(
    harvest: Path, export: Path
) -> None:
    for out in (harvest, export):
        statements = {
            s["@id"] for r in read(out / "records.jsonl") for s in r["kp:statements"]
        }
        records = {r["@id"] for r in read(out / "records.jsonl")}
        entities = {e["@id"] for e in read(out / "entities.jsonl")}
        groups = {g["@id"] for g in read(out / "groups.jsonl")}
        relations = read(out / "relations.jsonl")
        assert relations
        for rel in relations:
            assert set(rel["kp:evidence"]) <= statements
            assert rel["kp:source"] in records and (
                rel["kp:target"] in records or rel["kp:target"] in groups
            )
            assert rel["@id"].startswith(
                f"kp:rel/{rel['kp:relationType'].split(':')[1]}/"
            )
            if rel["kp:basis"].startswith(
                ("kp:place/", "kp:person/", "kp:theme/", "kp:period/")
            ):
                assert rel["kp:basis"] in entities


def test_explicit_links_of_the_specimens(harvest: Path) -> None:
    relations = read(harvest / "relations.jsonl")
    assert sum(r["kp:relationType"] == "kp:sameCollectingEvent" for r in relations) == 3
    assert sum(r["kp:relationType"] == "kp:sameDigitalObject" for r in relations) == 1


def test_authority_uri_joins_providers_strings_do_not(export: Path) -> None:
    records = {r["@id"]: r for r in read(export / "records.jsonl")}
    cross = [
        r
        for r in read(export / "relations.jsonl")
        if records[r["kp:source"]]["schema:provider"]
        != records[r["kp:target"]]["schema:provider"]
    ]
    assert cross and all(r["kp:relationType"] == "kp:sameCreator" for r in cross)
    entities = {e["@id"]: e for e in read(export / "entities.jsonl")}
    assert all(
        entities[r["kp:basis"]].get("schema:sameAs")
        for r in cross
        if r["kp:relationType"] == "kp:sameCreator"
    )


@pytest.mark.parametrize("weak", ["llm-agent", "rule"])
def test_relation_origin_is_the_weakest_of_its_basis(tmp_path: Path, weak: str) -> None:
    ents = Entities()
    items = list(
        harvest_to_records(
            GRAZ, tmp_path / "none", None, ents, {}, [], collections.Counter()
        )
    )
    target = next(
        s
        for r, _, _ in items
        for s in r["kp:statements"]
        if s["kp:verbatim"] == "Tummelplatz (Graz)"
    )
    target["kp:origin"], target["kp:status"] = weak, "proposal"
    project(items, ents, tmp_path)
    statements = {s["@id"]: s for r, _, _ in items for s in r["kp:statements"]}
    for rel in read(tmp_path / "relations.jsonl"):
        # a shared-key match is the rule's claim: origin at most rule, status proposal; a record's own reference is stated
        origins = [statements[s]["kp:origin"] for s in rel["kp:evidence"]]
        if rel["kp:relationType"] != "kp:references":
            origins.append("rule")
            assert rel["kp:status"] == "proposal"
        assert rel["kp:origin"] == min(
            origins, key=ORIGIN_RANK.__getitem__, default="institution"
        )
        if target["@id"] in rel["kp:evidence"]:
            assert rel["kp:origin"] == weak and rel["kp:status"] == "proposal"
    assert any(
        target["@id"] in r["kp:evidence"] for r in read(tmp_path / "relations.jsonl")
    )


def test_places_join_only_within_one_role(tmp_path: Path) -> None:
    """A publication place never links a record to one that names the same place in another role."""
    ents = Entities()
    items = list(
        harvest_to_records(
            GRAZ, tmp_path / "none", None, ents, {}, [], collections.Counter()
        )
    )
    moved = next(
        s
        for r, _, _ in items
        for s in r["kp:statements"]
        if s["kp:verbatim"] == "Tummelplatz (Graz)"
    )
    moved["kp:predicate"] = "kp:publicationPlace"
    project(items, ents, tmp_path)
    statements = {s["@id"]: s for r, _, _ in items for s in r["kp:statements"]}
    places = [
        r
        for r in read(tmp_path / "relations.jsonl")
        if r["kp:relationType"] == "kp:samePlace"
    ]
    assert places
    for rel in places:
        roles = {statements[s]["kp:predicate"] for s in rel["kp:evidence"]}
        assert roles == {rel["kp:placeRole"]}
    assert not [r for r in places if moved["@id"] in r["kp:evidence"]]


def test_rule_register_rejects_unknown_rule() -> None:
    # Relation rules come from the producer register and are written with their prefix.
    assert rule("same-place") == "rule:same-place"
    assert rule("graz-gnd-entity-type") == "graz-gnd-entity-type"
    with pytest.raises(ValueError, match="unregistered rule"):
        rule("same-anything")
    with pytest.raises(ValueError, match="unregistered rule"):
        rule("same-period")  # withdrawn


def test_build_is_deterministic(tmp_path: Path) -> None:
    for name in ("a", "b"):
        build(tmp_path / name, graz_dir=GRAZ, open_dir=OPEN)
        build(tmp_path / name / "export", source=EXPORT)
    files = sorted(
        p.relative_to(tmp_path / "a")
        for p in (tmp_path / "a").rglob("*")
        if p.is_file()
    )
    assert files
    for f in files:
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes(), f


GRAPH_MINI, EXPORT_GRAPH = FX / "graph-mini", FX / "S-graph.jsonl"
PLACE_PREDICATES = {
    "kp:place",
    "kp:depictedPlace",
    "kp:creationPlace",
    "kp:currentPlace",
    "kp:publicationPlace",
}


def test_merged_relations_resolve_in_the_graph(tmp_path: Path) -> None:
    """Every kp:evidence id is a statement of the graph on the relation's own records with a fitting predicate,
    every place basis is a graph entity, and every value the graph lacks is cited as a source value of the record."""
    summary = build(tmp_path, graph=[GRAPH_MINI], source=EXPORT_GRAPH)
    assert summary["mode"] == "merged" and summary["errors"] == []
    assert summary["source_graph"] == [GRAPH_MINI.as_posix()]
    # the default build writes only the recommended set; a candidates build writes the rest, counted alike
    cand = build(
        tmp_path / "cand", graph=[GRAPH_MINI], source=EXPORT_GRAPH, candidates=True
    )
    outside = cand["relation_set"]["outside_recommendation"]
    assert outside == _outside(tmp_path / "cand") and outside
    assert summary["relation_set"]["outside_recommendation"] == outside
    assert _outside(tmp_path) == {}
    written = len(list(read(tmp_path / "relations.jsonl")))
    assert written == len(list(read(tmp_path / "cand" / "relations.jsonl"))) - sum(
        outside.values()
    )
    assert not any(
        r["kp:relationType"] == "kp:samePeriod"
        for r in read(tmp_path / "cand" / "relations.jsonl")
    )
    statements, entities = {}, set()
    for line in read(GRAPH_MINI / "records-0000.jsonld"):
        for s in line["kp:statements"]:
            statements[s["@id"]] = (line["@id"], s["kp:predicate"])
    entities = {e["@id"] for e in read(GRAPH_MINI / "entities.jsonld")}
    raw = {
        "kp:record/" + line["kp_id"]: line["content"]["aggregatedCHO"]
        for line in read(EXPORT_GRAPH)
    }
    relations = read(
        tmp_path / "cand" / "relations.jsonl"
    )  # every candidate type resolves
    assert {r["kp:relationType"] for r in relations} >= {
        "kp:samePlace",
        "kp:sameSubject",
    }
    for rel in relations:
        ends = {rel["kp:source"], rel["kp:target"]}
        for e in rel["kp:evidence"]:
            record, predicate = statements[e]
            assert record in ends
            assert (
                predicate in PLACE_PREDICATES
                and rel["kp:relationType"] == "kp:samePlace"
            )
        if rel["kp:relationType"] == "kp:samePlace":
            assert rel["kp:basis"] in entities and rel["kp:evidence"]
        cited = {statements[e][0] for e in rel["kp:evidence"]} | {
            sv["kp:record"] for sv in rel.get("kp:sourceValues", [])
        }
        assert cited == (
            {rel["kp:source"]} if rel["kp:target"].startswith("kp:group/") else ends
        )  # every record the relation joins carries its evidence
        for sv in rel.get("kp:sourceValues", []):
            assert sv["kp:record"] in ends
            if sv["kp:sourceField"] != "kp:timeSpan":
                values = [
                    label_of(x) for x in raw[sv["kp:record"]][sv["kp:sourceField"]]
                ]
                assert sv["kp:verbatim"] in values
    written = {r["@id"]: r for r in read(tmp_path / "records.jsonl")}
    assert all("@id" in s for r in written.values() for s in r["kp:statements"])


def _outside(out: Path) -> dict:
    """Relations of a build outside the recommendation of knowledge/relations.md, recomputed from its files."""
    provider = {r["@id"]: r["schema:provider"] for r in read(out / "records.jsonl")}
    level = {e["@id"]: e.get("kp:granularity") for e in read(out / "entities.jsonl")}
    rels = list(read(out / "relations.jsonl"))
    members = collections.defaultdict(set)
    for rel in rels:
        if rel["kp:target"].startswith("kp:group/"):
            members[rel["kp:target"]].add(provider[rel["kp:source"]])
    found = collections.Counter()
    for rel in rels:
        rtype, target = rel["kp:relationType"], rel["kp:target"]
        providers = members.get(target) or {
            provider[rel["kp:source"]],
            provider[target],
        }
        if (
            rtype in ("kp:samePeriod", "kp:references", "kp:sameDigitalObject")
            or (rtype == "kp:sameSubject" and len(providers) > 1)
            or (
                rtype == "kp:samePlace"
                and (
                    rel["kp:placeRole"] in ("kp:publicationPlace", "kp:currentPlace")
                    or level.get(rel["kp:basis"]) in ("country", "region")
                )
            )
        ):
            found[rtype] += 1
    return dict(found)


def test_graz_concepts_take_their_kind_from_the_gnd_entity_type(tmp_path: Path) -> None:
    """A GND person or place among the Graz Museum subjects is classified by its authority type, not its label."""
    from build import gnd_kind

    cache = tmp_path / "lobid"
    cache.mkdir()
    for gnd, types in (
        ("11869510X", ["AuthorityResource", "DifferentiatedPerson", "Person"]),
        (
            "4210286-8",
            ["AuthorityResource", "NaturalGeographicUnit", "PlaceOrGeographicName"],
        ),
        (
            "4037363-0",
            ["AuthorityResource", "SubjectHeading", "SubjectHeadingSensoStricto"],
        ),
    ):
        (cache / f"{gnd}.json").write_text(
            json.dumps({"body": {"type": types}}), encoding="utf-8"
        )

    def kind(uri: str) -> str | None:
        return gnd_kind({"id": "urn:x", "exactMatch": uri}, cache)

    assert (
        kind("https://d-nb.info/gnd/11869510X") == "person"
    )  # Girardi, Alexander; the label rule said theme
    assert (
        kind("https://d-nb.info/gnd/4210286-8") == "place"
    )  # Mur; the label rule said theme
    assert kind("https://d-nb.info/gnd/4037363-0") == "theme"  # Mann
    assert (
        kind("https://d-nb.info/gnd/0000000-0") is None
    )  # not cached: the label rule decides
    assert gnd_kind({"id": "urn:x"}, cache) is None
