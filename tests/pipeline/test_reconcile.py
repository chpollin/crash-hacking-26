"""Reconciliation rules and an offline end-to-end run on real fixture records.

The end-to-end test runs every stage on eleven real S1/S2 export lines from
ten providers (tests/fixtures/pipeline/samples/S1-mini.jsonl) against the
frozen lobid, GeoNames and Wikidata responses in
tests/fixtures/pipeline/authority, offline, twice, and compares the bytes.
"""

import json
from pathlib import Path

import pytest

from pipeline import (
    _common,
    build,
    extract,
    measure,
    normalise,
    places,
    reconcile,
    timespan,
)
from pipeline.reconcile import (
    GND_PREFIX,
    Fetcher,
    competing_candidates,
    granularity,
    parse_wkt_point,
    unique_label_match,
    wikidata_coordinates,
)
from schema.producers import MUNICIPAL_UNIT_RULE

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline"
AUTHORITY = FIXTURES / "authority"


def test_wkt_lists_longitude_first() -> None:
    assert parse_wkt_point("Point ( +015.450000 +047.066666 )") == (47.066666, 15.45)
    assert parse_wkt_point("POINT(-0.1 51.5)") == (51.5, -0.1)
    assert parse_wkt_point("LINESTRING (1 2, 3 4)") is None


@pytest.mark.parametrize(
    ("key", "via", "bridge", "expected"),
    [
        ("label:Österreich", "rule:gnd-exact-unique-label", None, "rule"),
        ("gnd:4043271-3", "institution-uri", None, "authority"),
        ("gnd:4043271-3", "institution-uri", MUNICIPAL_UNIT_RULE, "rule"),
    ],
)
def test_placement_keeps_its_reconciliation_link_through_coordinate_crosswalk(
    key: str, via: str, bridge: str | None, expected: str
) -> None:
    """A shared URI retains both claims while Wikidata supplies the coordinates."""
    gnd, wikidata = GND_PREFIX + "4043271-3", "http://www.wikidata.org/entity/Q40"
    place = {
        "schema:sameAs": [
            {"@id": gnd, "kp:origin": "institution", "kp:producer": "kulturpool:edm"},
            {"@id": wikidata, "kp:origin": "authority", "kp:producer": "rule:gnd-sameas-wikidata"},
        ],
        "schema:geo": {"kp:origin": "authority", "prov:wasDerivedFrom": wikidata},
    }
    link = build.reconciliation_link(key, {"via": via, "linkUri": gnd, "coordinateBridge": bridge}, place)
    assert link is not None
    assert link["kp:producer"] == ("kulturpool:edm" if via == "institution-uri" else via)
    assert link.get("kp:coordinateBridge") == bridge
    assert build.placement({"kp:origin": "institution", "kp:reconciliationLink": link}, place) == (expected, gnd)


def _gnd(types: list, name: str, **extra) -> dict:
    return {"type": ["PlaceOrGeographicName", *types], "preferredName": name, **extra}


GRAZ_SUPERIOR = [{"id": "https://d-nb.info/gnd/4021912-4", "label": "Graz"}]


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (
            _gnd(
                ["BuildingOrMemorial"],
                "Landhaus Graz",
                broaderTermInstantial=[{"label": "Palast"}],
            ),
            "building",
        ),
        (
            _gnd(
                ["BuildingOrMemorial"],
                "Hauptplatz (Graz)",
                broaderTermInstantial=[{"label": "Platz"}],
            ),
            "street",
        ),
        (_gnd(["BuildingOrMemorial"], "Jakominiplatz (Graz)"), "street"),
        (_gnd(["WayBorderOrLine"], "Herrengasse (Graz)"), "street"),
        (
            _gnd(
                ["NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit"],
                "Kaiser-Franz-Josef-Kai",
            ),
            "street",
        ),
        (
            _gnd(
                ["NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit"],
                "Stadtpark Graz (Graz)",
            ),
            "district",
        ),
        (
            _gnd(
                [
                    "NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit",
                    "BuildingOrMemorial",
                ],
                "Schlossberg Graz",
                broaderTermInstantial=[{"label": "Park"}, {"label": "Festung"}],
            ),
            "building",
        ),
        (_gnd(["TerritorialCorporateBodyOrAdministrativeUnit"], "Graz"), "settlement"),
        (
            _gnd(
                ["TerritorialCorporateBodyOrAdministrativeUnit"],
                "Graz- Sankt Leonhard",
                hierarchicalSuperiorOfPlaceOrGeographicName=GRAZ_SUPERIOR,
            ),
            "district",
        ),
        (
            _gnd(
                ["TerritorialCorporateBodyOrAdministrativeUnit"],
                "Graz-Geidorf",
                variantName=["Graz / Bezirk (3)"],
            ),
            "district",
        ),
        (
            _gnd(["TerritorialCorporateBodyOrAdministrativeUnit"], "Graz- Innere Stadt"),
            "district",
        ),
        (
            _gnd(["TerritorialCorporateBodyOrAdministrativeUnit"], "Bruck-Mürzzuschlag"),
            "settlement",
        ),
        (
            _gnd(
                ["TerritorialCorporateBodyOrAdministrativeUnit", "Country"],
                "Österreich",
            ),
            "country",
        ),
        (_gnd(["NaturalGeographicUnit"], "Mur"), "region"),
        (_gnd([], "Graz (Region)"), None),
    ],
)
def test_granularity_mapping(record: dict, expected: str | None) -> None:
    def superior_is_settlement(gid: str) -> bool:
        return gid == "4021912-4"

    assert granularity(record, superior_is_settlement, frozenset({"Graz"})) == expected


def test_label_rule_needs_one_exact_hit() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    body = fetcher.gnd_search("Graz")
    assert body is not None, "frozen lobid search for Graz is missing from the fixture"
    assert unique_label_match(body, "Graz") == ("4021912-4", 1)
    assert unique_label_match(body, "graz") == (None, 0)


@pytest.mark.parametrize(
    ("label", "competitors"),
    [
        # "Zimpel" in Saxony has a homonym "Zimpel (Breslau)": the label names neither for sure.
        ("Zimpel", ["https://d-nb.info/gnd/7548109-1"]),
        # Maribor states "Marburg (Maribor)", Marburg an der Drau "Marburg (Drau)".
        ("Marburg", ["https://d-nb.info/gnd/4114985-3", "https://d-nb.info/gnd/84460-3"]),
        # GND's region constructs "Wien (Region, Nordost)" and the river "Wien (Fluss)" do not compete.
        ("Wien", []),
        ("Graz", []),
        # "Hamburg-Altstadt" ("Hamburg (Altstadt)") is a district of Hamburg itself; the deserted
        # village "Hamburg (Wüstung)", typed only PlaceOrGeographicName, competes (fix round 2).
        ("Hamburg", ["https://d-nb.info/gnd/7821035-5"]),
        # Same class: "Bernhardsthal (Neuhaus am Rennweg)", a deserted village in Thuringia.
        ("Bernhardsthal", ["https://d-nb.info/gnd/7555536-0"]),
        # A state's settlement homonyms compete: "Berlin (Seedorf, Segeberg)" lies in another
        # state (XA-DE-SH), "Tirol (Ort)" names a locality. "Berlin (West)" and the sectors are excluded.
        ("Berlin", ["https://d-nb.info/gnd/4087298-1"]),
        ("Tirol", ["https://d-nb.info/gnd/4136145-3", "https://d-nb.info/gnd/4724888-9",
                   "https://d-nb.info/gnd/7836022-5"]),
        # Historical forms of a Country stay out ("Deutschland (Östliche Länder)").
        ("Deutschland", []),
        # Strict uniqueness: the village "Salzburg (Coppenbrügge)" and Ocna Sibiului ("Salzburg
        # (Rumänien)") compete, so the label stays unresolved (open decision: a region rule).
        ("Salzburg", ["https://d-nb.info/gnd/4105249-3", "https://d-nb.info/gnd/7543511-1"]),
    ],
)
def test_label_rule_counts_qualified_and_variant_homonyms(label: str, competitors: list[str]) -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    gid, hits = unique_label_match(fetcher.gnd_search(label), label)
    assert hits == 1
    members = fetcher.gnd_label_candidates(label)
    assert members is not None, f"frozen label query for {label} is missing from the fixture"
    assert sorted(competing_candidates(members, label, GND_PREFIX + gid)) == competitors


def test_offline_miss_is_unresolved_not_fetched() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    assert fetcher.gnd("0000000-0") is None
    assert fetcher.stats["cache-miss-offline"] == 1


def test_wikidata_p625() -> None:
    body = json.loads((AUTHORITY / "wikidata" / "Q1817435.json").read_text(encoding="utf-8"))["body"]
    assert wikidata_coordinates(body) == (47.0781, 15.4258)


SAMPLES = FIXTURES / "samples"
RETRIEVED = "2026-11-26T00:03:20+00:00"


def _run_all(root: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Every stage on S1-mini under root, offline against the frozen authority responses."""
    monkeypatch.setattr(_common, "OUT", root / "spacetime")
    monkeypatch.setattr(build, "GRAPH_OUT", root / "graph")
    monkeypatch.setattr(build, "NETWORK", root / "network")
    monkeypatch.setattr(build, "SAMPLES", SAMPLES)
    monkeypatch.delenv("DHINFRA_BASE_URL", raising=False)
    monkeypatch.delenv("DHINFRA_API_KEY", raising=False)
    normalise.run("S1-mini", SAMPLES, retrieved=RETRIEVED)
    places.run("S1-mini")
    timespan.run("S1-mini")
    report = reconcile.run("S1-mini", fetcher=Fetcher(cache_root=AUTHORITY, offline=True))
    # No frozen LLM answers for S1-mini: the empty cache keeps the run independent of data/benchmark/.
    extract.run(
        "S1-mini", offline=True, llm_cache=root / "no-llm-cache", fetcher=Fetcher(cache_root=AUTHORITY, offline=True)
    )
    summary = build.run("S1-mini")
    measured = measure.run("S1-mini")
    graph = [
        json.loads(line)
        for path in sorted((root / "graph" / "S1-mini").glob("*.jsonld"))
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    return {"report": report, "summary": summary, "measure": measured, "graph": graph}


@pytest.fixture
def offline_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    return _run_all(tmp_path, monkeypatch)


def test_offline_pipeline_end_to_end(offline_run: dict) -> None:
    report, graph = offline_run["report"], offline_run["graph"]
    assert report["http"].get("fetched", 0) == 0 and "cache-miss-offline" not in report["http"]
    records = [n for n in graph if n["@type"] == "schema:CreativeWork"]
    places_ = {n["@id"]: n for n in graph if n["@type"] == "schema:Place"}
    assert len(records) == 11
    # Wien Museum's "1. Bezirk: Innere Stadt, Wien" resolves by the district rule to GND "Wien- Innere Stadt".
    assert report["resolvedVia"].get("rule:vienna-district-gnd") == 1
    # Mahler's ARCHE place with a GeoNames URI gets GeoNames coordinates.
    assert any(p["schema:geo"]["prov:wasDerivedFrom"].startswith("https://sws.geonames.org/")
               for p in places_.values() if "schema:geo" in p)  # fmt: skip
    for record in records:
        assert record["schema:url"] is None or isinstance(record["schema:url"], str)
        assert record["kp:preview"] is None or isinstance(record["kp:preview"], str)
        ids = [s["@id"] for s in record["kp:statements"]]
        uuid = record["schema:identifier"]
        assert ids == [build.statement_id(uuid, s, s["kp:producer"]) for s in record["kp:statements"]]
        assert len(set(ids)) == len(ids)
        for stmt in record["kp:statements"]:
            assert stmt["@type"] == "kp:Statement" and stmt["kp:producer"]
        if record["kp:placedBy"]:
            placing = next(s for s in record["kp:statements"] if s["@id"] == record["kp:placedBy"])
            assert "schema:geo" in places_[placing["kp:object"]]
            assert placing["kp:predicate"] != "kp:currentPlace"
    # Wienbibliothek spatial is a publication place.
    assert any(s["kp:predicate"] == "kp:publicationPlace" for r in records for s in r["kp:statements"])
    # MAK states only its own building as current place: never a placement.
    mak = next(r for r in records if r["schema:provider"].startswith("kp:collection/mak"))
    assert mak["kp:placedBy"] is None and mak["kp:timeSpan"]["kp:sourceField"] == "coverage"
    runs = {n["@id"] for n in graph if n["@type"] == "prov:Activity"}
    for record in records:
        for stmt in record["kp:statements"]:
            assert "kp:run" not in stmt or stmt["kp:run"] in runs
    # kp:within: every link resolves to a place of the graph, and the chains reach a country.
    assert any(p.get("kp:within") for p in places_.values())
    for place in places_.values():
        for within in place.get("kp:within", []):
            assert within["@id"] in places_ and within["kp:origin"] in {"institution", "authority"}
    assert any(p.get("kp:granularity") == "country" for p in places_.values())
    # The placement origin is never stronger than the placing statement.
    strength = ("institution", "authority", "rule", "llm-agent")
    for record in records:
        if record["kp:placedBy"]:
            placing = next(s for s in record["kp:statements"] if s["@id"] == record["kp:placedBy"])
            assert strength.index(record["kp:placementOrigin"]) >= strength.index(placing["kp:origin"])
            assert record["kp:placementLink"]
        else:
            assert record["kp:placementOrigin"] is None
        assert record["kp:timeSpan"] is None or record["kp:timeSpan"]["kp:timeRole"] != "depicted"


def test_rerun_is_byte_identical(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def snapshot(root: Path) -> dict[str, bytes]:
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}

    _run_all(tmp_path / "a", monkeypatch)
    _run_all(tmp_path / "b", monkeypatch)
    first, second = snapshot(tmp_path / "a"), snapshot(tmp_path / "b")
    assert first.keys() == second.keys()
    assert [k for k in first if first[k] != second[k]] == []


def test_build_fails_on_relation_outside_graph(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _run_all(tmp_path, monkeypatch)
    network = tmp_path / "network" / "S1-mini"
    network.mkdir(parents=True)
    relation = {
        "@id": "kp:rel/samePlace/x",
        "@type": "kp:Relation",
        "kp:relationType": "kp:samePlace",
        "kp:source": "kp:record/not-in-this-sample",
        "kp:target": "kp:record/also-not",
        "kp:basis": "kp:place/gnd-4021912-4",
        "kp:rule": "rule:same-place",
        "kp:origin": "rule",
        "kp:status": "proposal",
        "kp:humanVerified": False,
    }
    (network / "relations.jsonl").write_text(json.dumps(relation) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="outside the graph"):
        build.run("S1-mini")


def test_natural_unit_gets_no_point() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    record = fetcher.gnd("4210286-8")
    assert "NaturalGeographicUnit" in record["type"]
    entity = reconcile._new_entity("kp:place/gnd-4210286-8", "Mur")
    reconcile.Reconciler(fetcher)._geo(entity, record, "4210286-8", {}, "gnd", "4210286-8")
    assert "schema:geo" not in entity
    # The GND record's own Wikidata link is still adopted, by its rule.
    assert any(s["kp:producer"] == "rule:gnd-sameas-wikidata" for s in entity["schema:sameAs"])


def test_placed_by_prefers_finest_then_origin() -> None:
    entities = {
        "kp:place/city": {"kp:granularity": "settlement", "schema:geo": {}},
        "kp:place/street": {"kp:granularity": "street", "schema:geo": {}},
        "kp:place/museum": {"kp:granularity": "building", "schema:geo": {}},
        "kp:place/nogeo": {"kp:granularity": "building"},
    }
    statements = [
        {"@id": "s1", "kp:object": "kp:place/city", "kp:predicate": "kp:depictedPlace", "kp:origin": "institution", "kp:concerns": "object"},
        {"@id": "s2", "kp:object": "kp:place/street", "kp:predicate": "kp:place", "kp:origin": "llm-agent", "kp:concerns": "object"},
        {"@id": "s3", "kp:object": "kp:place/street", "kp:predicate": "kp:place", "kp:origin": "authority", "kp:concerns": "object"},
        {"@id": "s4", "kp:object": "kp:place/museum", "kp:predicate": "kp:currentPlace", "kp:origin": "institution", "kp:concerns": "object"},
        {"@id": "s5", "kp:object": "kp:place/nogeo", "kp:predicate": "kp:place", "kp:origin": "institution", "kp:concerns": "object"},
    ]
    assert build.placed_by(statements, entities) == "s3"
    assert build.placed_by(statements[3:], entities) is None


def test_country_never_places_beside_another_place() -> None:
    # Wienbibliothek: spatial "Wien" (no coordinates in this case) beside the GND heading "Österreich".
    entities = {
        "kp:place/gnd-4043271-3": {"kp:granularity": "country", "schema:geo": {}},
        "kp:place/label-wien": {"kp:granularity": "settlement"},
        "kp:place/gnd-4066009-6": {"kp:granularity": "settlement", "schema:geo": {}},
    }
    country = {"@id": "s1", "kp:object": "kp:place/gnd-4043271-3", "kp:predicate": "kp:publicationPlace",
               "kp:origin": "institution", "kp:concerns": "object"}  # fmt: skip
    wien = {**country, "@id": "s2", "kp:object": "kp:place/label-wien"}
    assert build.placed_by([country, wien], entities) is None
    assert build.placed_by([country], entities) == "s1"
    assert build.placed_by([country, {**wien, "kp:object": "kp:place/gnd-4066009-6"}], entities) == "s2"


def test_placed_by_tie_break_institution_authority_rule_llm() -> None:
    entities = {"kp:place/gnd-4066009-6": {"kp:granularity": "settlement", "schema:geo": {}}}
    origins = ["llm-agent", "rule", "authority", "institution"]
    statements = [
        {"@id": f"s{n}", "kp:object": "kp:place/gnd-4066009-6", "kp:predicate": "kp:place", "kp:origin": origin,
         "kp:concerns": "object"}
        for n, origin in enumerate(origins)
    ]
    for keep in range(len(origins), 0, -1):
        assert build.placed_by(statements[:keep], entities) == f"s{keep - 1}"


def test_only_a_value_about_the_object_places_the_record() -> None:
    # kp:concerns (knowledge/data-model.md): a person's or provenance place never places;
    # a depicted object's place places only as kp:depictedPlace.
    entities = {"kp:place/gnd-4066009-6": {"kp:granularity": "settlement", "schema:geo": {}}}
    stmt = {"@id": "s1", "kp:object": "kp:place/gnd-4066009-6", "kp:predicate": "kp:place", "kp:origin": "institution"}
    for concerns, predicate, placed in (("person", "kp:place", None), ("provenance", "kp:place", None),
                                        ("depicted_object", "kp:place", None),
                                        ("depicted_object", "kp:depictedPlace", "s1"), ("object", "kp:place", "s1")):
        assert build.placed_by([{**stmt, "kp:concerns": concerns, "kp:predicate": predicate}], entities) == placed


def test_authority_hierarchy_steps() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    # Wikidata P131: Graz -> Steiermark -> Österreich, which has no parent.
    assert reconcile.wikidata_parent(fetcher.wikidata("Q13298")) == "Q41358"
    assert reconcile.wikidata_parent(fetcher.wikidata("Q41358")) == "Q40"
    assert reconcile.wikidata_parent(fetcher.wikidata("Q40")) is None
    # GeoNames states the whole chain of the MAK building, nearest first, ending at Austria (2782113).
    assert reconcile.geonames_parents(fetcher.geonames("8604499"), "8604499")[-1] == "2782113"


@pytest.mark.parametrize(
    ("name", "label", "guess", "parent"),
    [
        ("Neutorgasse (Graz)", "Neutorgasse (Graz)", "street", "Graz"),
        ("1. Bezirk: Innere Stadt, Wien", "Wien-Innere Stadt", "district", "Wien"),
        ("Graz", "Graz", "settlement", None),
    ],
)
def test_institution_parent_from_the_label(name: str, label: str, guess: str, parent: str | None) -> None:
    row = {"name": name, "reconcileLabel": label, "granularityGuess": guess}
    assert reconcile.institution_parent_label(row) == parent


def test_build_checks_verbatims_against_the_raw_export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # A stage-1 record and its mentions that drifted together from the export pass the stage-1
    # check; the raw export check must still fail.
    _run_all(tmp_path, monkeypatch)
    out = tmp_path / "spacetime" / "S1-mini"
    for name in ("records.jsonl", "mentions.jsonl"):
        path = out / name
        path.write_text(path.read_text(encoding="utf-8").replace('"Graz"', '"Grax"'), encoding="utf-8")
    with pytest.raises(SystemExit, match="Raw export: .*Grax"):
        build.run("S1-mini")


def test_build_fails_on_stale_relation_evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    result = _run_all(tmp_path, monkeypatch)
    records = [n["@id"] for n in result["graph"] if n["@type"] == "schema:CreativeWork"]
    network = tmp_path / "network" / "S1-mini"
    network.mkdir(parents=True)
    relation = {
        "@id": "kp:rel/samePlace/x", "@type": "kp:Relation", "kp:relationType": "kp:samePlace",
        "kp:source": records[0], "kp:target": records[1], "kp:basis": "kp:place/gnd-0000000-0",
        "kp:evidence": [records[0].replace("kp:record/", "kp:stmt/") + "/99"], "kp:rule": "rule:same-place",
        "kp:origin": "rule", "kp:status": "proposal", "kp:humanVerified": False,
    }  # fmt: skip
    (network / "relations.jsonl").write_text(json.dumps(relation) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="stale"):
        build.run("S1-mini")
    # The first merge of the run order reads no relations.
    assert build.run("S1-mini", with_relations=False)["relations"]["source"] is None


def test_rule_kind_names_text_or_link_for_rule_placements_only() -> None:
    assert build.rule_kind({"kp:origin": "rule"}, "rule") == "text"
    assert build.rule_kind({"kp:origin": "institution"}, "rule") == "link"
    assert build.rule_kind({"kp:origin": "institution"}, "authority") is None
    assert build.rule_kind(None, None) is None


def test_statement_id_hashes_content_not_position() -> None:
    stmt = {"kp:predicate": "kp:depictedPlace", "kp:object": "kp:place/gnd-4021912-4",
            "kp:sourceField": "spatial", "kp:verbatim": "Graz"}  # fmt: skip
    first = build.statement_id("u", stmt, "rule:kp-spatial-place")
    assert first == build.statement_id("u", dict(reversed(stmt.items())), "rule:kp-spatial-place")
    assert first.startswith("kp:stmt/u/") and len(first.rsplit("/", 1)[1]) == 12
    # A statement that now names another place is another statement, so old evidence goes stale.
    assert first != build.statement_id("u", {**stmt, "kp:object": "kp:place/gnd-4066009-6"}, "rule:kp-spatial-place")
    assert first != build.statement_id("u", stmt, "rule:kp-coverage-place")


def test_build_fails_when_same_place_evidence_states_another_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The evidence id resolves, but its statement names a different place than the relation's basis.
    result = _run_all(tmp_path, monkeypatch)
    records = [n for n in result["graph"] if n["@type"] == "schema:CreativeWork"]
    placed = [r for r in records if r["kp:statements"]][:2]
    stmt = placed[0]["kp:statements"][0]
    other = next(p["@id"] for p in result["graph"] if p["@type"] == "schema:Place" and p["@id"] != stmt["kp:object"])
    network = tmp_path / "network" / "S1-mini"
    network.mkdir(parents=True)
    relation = {
        "@id": "kp:rel/samePlace/y", "@type": "kp:Relation", "kp:relationType": "kp:samePlace",
        "kp:source": placed[0]["@id"], "kp:target": placed[1]["@id"], "kp:basis": other,
        "kp:evidence": [stmt["@id"]], "kp:rule": "rule:same-place",
        "kp:origin": "rule", "kp:status": "proposal", "kp:humanVerified": False,
    }  # fmt: skip
    (network / "relations.jsonl").write_text(json.dumps(relation) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="stale.*states"):
        build.run("S1-mini")
    relation["kp:basis"] = stmt["kp:object"]
    relation["kp:placeRole"] = stmt["kp:predicate"]
    (network / "relations.jsonl").write_text(json.dumps(relation) + "\n", encoding="utf-8")
    assert build.run("S1-mini")["relations"]["relations"] == 1


def test_summary_counts_levels_without_placement() -> None:
    # A Graz Museum street without coordinates within Graz: the record reaches the settlement
    # level through kp:within, is not placed, and counts once per level.
    places = [
        {"@id": "kp:place/label-neutorgasse-graz", "kp:granularity": "street",
         "kp:within": [{"@id": "kp:place/gnd-4021912-4", "kp:origin": "institution", "prov:wasDerivedFrom": "subject"}]},
        {"@id": "kp:place/gnd-4021912-4", "kp:granularity": "settlement", "schema:geo": {},
         "kp:within": [{"@id": "kp:place/wikidata-Q40", "kp:origin": "authority",
                        "prov:wasDerivedFrom": "http://www.wikidata.org/entity/Q13298"}]},
        {"@id": "kp:place/wikidata-Q40", "kp:granularity": "country", "schema:geo": {}},
    ]  # fmt: skip
    node = {
        "@id": "kp:record/x", "schema:provider": "kp:collection/volkskundemuseum-wien", "schema:name": "x",
        "kp:timeSpan": None, "kp:timeSpans": [], "kp:placedBy": None, "kp:placementOrigin": None,
        "kp:statements": [{"@id": "kp:stmt/x/1", "kp:object": "kp:place/label-neutorgasse-graz",
                           "kp:predicate": "kp:depictedPlace", "kp:origin": "institution",
                           "kp:status": "stated-by-source", "kp:sourceField": "spatial", "kp:verbatim": "Neutorgasse"}],
    }  # fmt: skip
    totals = build._summary("t", [node], places, {})["totals"]
    assert totals["reachesLevel:settlement"] == 1 and totals["reachesLevel:country"] == 1
    assert "placed" not in totals and "placedByPrinterLikePlace" not in totals


def test_marseille_en_beauvaisis_is_no_district_of_marseille() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    members = fetcher.gnd_label_candidates("Marseille")
    assert members is not None
    found = competing_candidates(members, "Marseille", GND_PREFIX + "4037694-1")
    named = {m["id"]: m["preferredName"] for m in members}
    assert "Marseille-en-Beauvaisis" in {named[f] for f in found}


def test_provider_region_rule_picks_the_candidate_in_austria() -> None:
    # S2: "Bernhardsthal" (Richard Simoncic-Museum, Niederösterreich) has a deserted-village
    # homonym in Thuringia. The provider's state picks the Lower Austrian municipality.
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    row = {"byProvider": {"Richard Simoncic-Museum": 3}}
    assert reconciler.by_region("Bernhardsthal", row) == "4005797-5"
    decision = reconciler.region_decisions["Bernhardsthal"]
    assert decision["rule"] == "provider-state" and decision["state"] == "Niederösterreich"
    # For providers in two federal states, decisions start at the Austria tier.
    reconciler.by_region("Bernhardsthal", {"byProvider": {"Richard Simoncic-Museum": 1, "Graz Museum": 1}})
    assert reconciler.region_decisions["Bernhardsthal"]["rule"] == "austria"


def test_wikidata_parent_is_none_when_the_country_is_ambiguous() -> None:
    # GND Tirol's item Q153809 (historical Tyrol) lists Austria and Italy in P17 at equal rank.
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    assert reconcile.wikidata_parent(fetcher.wikidata("Q153809")) is None


def test_geonames_import_stub_is_recognised() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    assert reconcile.geonames_stub(fetcher.wikidata("Q21863743"))  # a cebwiki-only "Villach"
    assert not reconcile.geonames_stub(fetcher.wikidata("Q598"))  # Rzeszów


def test_wikidata_class_beats_the_gnd_town_heuristic() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    assert reconcile.wikidata_facts(fetcher.wikidata("Q12130"))[1] == "region"  # Bretagne, region of France
    assert reconcile.wikidata_facts(fetcher.wikidata("Q598"))[1] == "settlement"  # Rzeszów
    reconciler = reconcile.Reconciler(fetcher)
    for gid, qid in (("4008220-9", "Q12130"), ("4220234-6", "Q598")):
        pid = f"kp:place/gnd-{gid}"
        reconciler.entities[pid] = {"@id": pid, "schema:name": gid, "schema:sameAs": [
            {"@id": reconcile.WIKIDATA_PREFIX + qid, "kp:producer": "rule:gnd-sameas-wikidata"}]}
        reconciler.gnd_records[pid] = fetcher.gnd(gid)
    reconciler.assign_granularity()
    assert reconciler.entities["kp:place/gnd-4008220-9"]["kp:granularity"] == "region"
    assert reconciler.entities["kp:place/gnd-4220234-6"]["kp:granularity"] == "settlement"


def test_country_and_natural_units_in_gnd_types() -> None:
    assert granularity(_gnd(["Country", "NaturalGeographicUnit", "TerritorialCorporateBodyOrAdministrativeUnit"],
                            "Irland")) == "country"  # fmt: skip
    assert granularity(_gnd(["NaturalGeographicUnit", "TerritorialCorporateBodyOrAdministrativeUnit"],
                            "Iberische Halbinsel")) == "region"  # fmt: skip


def test_gnd_district_without_superior_lies_in_its_named_settlement() -> None:
    # GND Graz-Geidorf names no superior; its name "Graz-Geidorf" names Graz.
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    reconciler = reconcile.Reconciler(fetcher)
    geidorf = {"@id": "kp:place/gnd-4464011-0", "schema:name": "Graz-Geidorf", "kp:granularity": "district",
               "schema:sameAs": []}  # fmt: skip
    reconciler.entities = {
        geidorf["@id"]: geidorf,
        "kp:place/gnd-4021912-4": {"@id": "kp:place/gnd-4021912-4", "schema:name": "Graz",
                                   "kp:granularity": "settlement", "schema:sameAs": []},
    }  # fmt: skip
    assert reconciler._authority_parent(geidorf) == (GND_PREFIX + "4021912-4", GND_PREFIX + "4464011-0")


def test_german_names_from_frozen_answers() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    reconciler = reconcile.Reconciler(fetcher)
    reconciler.entities = {
        # A GeoNames-only place: GeoNames calls it "Vienna", its German officialName is "Wien".
        "kp:place/geonames-2761369": {"@id": "kp:place/geonames-2761369", "schema:name": "Vienna",
                                      "schema:sameAs": []},
        # A GND place keeps the GND preferredName.
        "kp:place/gnd-4464011-0": {"@id": "kp:place/gnd-4464011-0", "schema:name": "Geidorf", "schema:sameAs": []},
        # A label entity keeps the institution's label.
        "kp:place/label-x": {"@id": "kp:place/label-x", "schema:name": "Nadwórna", "schema:sameAs": []},
    }  # fmt: skip
    assert reconciler.german_names() == 2
    names = {pid: e["schema:name"] for pid, e in reconciler.entities.items()}
    assert names == {"kp:place/geonames-2761369": "Wien", "kp:place/gnd-4464011-0": "Graz-Geidorf",
                     "kp:place/label-x": "Nadwórna"}  # fmt: skip


def test_one_within_link_per_enclosing_place() -> None:
    entity = {"@id": "kp:place/gnd-4238299-3"}
    assert reconcile._add_within(entity, "kp:place/gnd-4021912-4", "institution", GND_PREFIX + "4021912-4")
    assert not reconcile._add_within(entity, "kp:place/gnd-4021912-4", "authority", GND_PREFIX + "4238299-3")
    assert [w["kp:origin"] for w in entity["kp:within"]] == ["institution"]


def test_build_with_unprefixed_relation_rules_fails_with_a_clear_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Network writes "same-place" until it imports the register; the message names the prefix.
    result = _run_all(tmp_path, monkeypatch)
    records = [n for n in result["graph"] if n["@type"] == "schema:CreativeWork"]
    network = tmp_path / "network" / "S1-mini"
    network.mkdir(parents=True)
    relation = {
        "@id": "kp:rel/partOf/z", "@type": "kp:Relation", "kp:relationType": "kp:partOf",
        "kp:source": records[0]["@id"], "kp:target": records[1]["@id"], "kp:basis": "Graphische Sammlung",
        "kp:rule": "part-of", "kp:origin": "rule", "kp:status": "proposal", "kp:humanVerified": False,
    }  # fmt: skip
    (network / "relations.jsonl").write_text(json.dumps(relation) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="lacks the prefix 'rule:'"):
        build.run("S1-mini")


@pytest.mark.parametrize(
    ("label", "provider", "pick", "rule"),
    [
        # S2 Wienbibliothek: Prag is the one settlement among the homonyms in the map extent.
        ("Prag", "Wienbibliothek im Rathaus", "4076310-9", "map-extent+single-settlement"),
        # S2 Volkskundemuseum: only the Spanish "Galicien" has a point; the crown land has none,
        # so "the only candidate in the map extent" is not established.
        ("Galizien", "Volkskundemuseum Wien", None, "map-extent:rejected-position-unknown"),
        # S2 Wienbibliothek: "single settlement" would pass over Monaco for München ("Monaco" variant).
        # München competes only as "Monaco (Bayern)": rule:gnd-unqualified-name picks the country.
        ("Monaco", "Wienbibliothek im Rathaus", "4040031-1",
         "map-extent+single-settlement:rejected-exact-name-passed-over+unqualified-name"),
        # S2 WIFAR: no tier applies; decide's fallback would pick the Vereinigte Arabische Republik.
        ("Ägypten", "WIFAR - Wiener Filmarchiv der Arbeiterbewegung", None, "single-settlement:rejected-no-tier"),
    ],
)
def test_provider_region_rule_keeps_to_its_three_tiers(label: str, provider: str, pick: str | None, rule: str) -> None:
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    assert reconciler.by_region(label, {"byProvider": {provider: 1}}) == pick
    assert reconciler.region_decisions[label]["rule"] == rule


def test_hierarchy_passes_over_a_second_record_of_the_place_itself() -> None:
    # GeoNames: the populated place Villach (2762372) lies in the municipality "Villach"
    # (7871492, A.ADM3, also a settlement); the link goes on to the next enclosing unit.
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    pid = "kp:place/geonames-2762372"
    reconciler.entities[pid] = {"@id": pid, "schema:name": "Villach", "kp:granularity": "settlement",
                                "schema:sameAs": [{"@id": "https://sws.geonames.org/2762372/"}]}  # fmt: skip
    stats = reconciler.hierarchy()
    parent = reconciler.entities[pid]["kp:within"][0]["@id"]
    assert parent == "kp:place/geonames-2762366" and stats["sameNameSameLevelPassedOver"] == 1
    assert reconciler.entities[parent]["schema:name"] != "Villach" or reconciler.entities[parent]["kp:granularity"] != "settlement"


@pytest.mark.parametrize(
    ("label", "row", "pick", "rule"),
    [
        # S2: title "Marterl in Hafning, Steiermark"; GND knows Hafning only in Bavaria and Lower Austria.
        ("Hafning", {"byProvider": {"Museum Kaumberg": 1}, "textStates": {"Steiermark": 1}}, None,
         "text-state:no-candidate"),
        # S2 Wienbibliothek printing place: without the Austria tier Meiningen (Vorarlberg) loses.
        ("Meiningen", {"byProvider": {"Wienbibliothek im Rathaus": 1}, "byPredicate": {"kp:publicationPlace": 1}},
         "4038453-6", "map-extent:rejected-position-unknown+unqualified-name"),
        # S2 Richard Simoncic-Museum: Feldsberg (no point) is Valtice by GND's preceding/succeeding names.
        ("Feldsberg", {"byProvider": {"Richard Simoncic-Museum": 1}}, "4211306-4", "provider-state+coordinates"),
        # S2 Wien: the village Penzing (no point) went to Wien-Penzing.
        ("Penzing", {"byProvider": {"Wien Museum": 1}}, "4108811-6", "provider-state+single-settlement+coordinates"),
        # S2 Wien: Wien-Mödling belonged to Vienna 1938-1954; its co-referent Mödling lies in Lower Austria.
        ("Mödling", {"byProvider": {"Wien Museum": 1}}, None, "provider-state:rejected-historic-boundary"),
        # S2 big cities: every competitor matches only through a qualified name.
        ("Berlin", {"byProvider": {"Wienbibliothek im Rathaus": 1}}, "4005728-8",
         "map-extent:still-ambiguous+unqualified-name"),
        ("Rom", {"byProvider": {"Wienbibliothek im Rathaus": 1}}, "4050471-2",
         "map-extent:still-ambiguous+unqualified-name"),
        ("Paris", {"byProvider": {"Wienbibliothek im Rathaus": 1}}, "4044660-8",
         "map-extent:rejected-position-unknown+unqualified-name"),
        ("Mailand", {"byProvider": {"Wienbibliothek im Rathaus": 1}}, "4037100-1",
         "map-extent:rejected-position-unknown+unqualified-name"),
    ],
)
def test_region_rule_tiers_of_fix_round_3(label: str, row: dict, pick: str | None, rule: str) -> None:
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    assert reconciler.by_region(label, row) == pick
    decision = reconciler.region_decisions[label]
    assert decision["rule"] == rule
    assert decision["producer"] == ("rule:gnd-unqualified-name" if rule.endswith("unqualified-name")
                                    else "rule:gnd-provider-region")  # fmt: skip


def test_text_states_read_the_land_after_the_label() -> None:
    assert places.text_states("Hafning", ["Marterl in Hafning, Steiermark"]) == {"Steiermark"}
    assert places.text_states("Lienz", ["Lienz (Tirol), Hauptplatz"]) == {"Tirol"}
    assert places.text_states("Hafning", ["Hafning und Steiermark"]) == set()
    assert places.text_states("Lienz", ["Lienz, Tirol"]) == {"Tirol"}
    # Wien and Salzburg also name cities. After a comma, use the city.
    assert places.text_states("Linz", ["Linz, Wien"]) == set()
    # S2 Volkskundemuseum titles put the photographer's city after a comma and the state in parentheses.
    assert places.text_states("Strobl", ['Schmuckkarton, bezeichnet mit "Marianne Strobl, Wien."']) == set()
    assert places.text_states("Strobl", ["Walter Csonka in Strobl (Salzburg) im Sommer 1919"]) == {"Salzburg"}
    assert places.text_states("Abtenau", ["Abtenau, Land Salzburg"]) == {"Salzburg"}


def test_institution_link_doubt_on_real_rows() -> None:
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    # S2 Mahler: "Aldeburgh" with GeoNames 3435910, which is Buenos Aires: no shared name.
    aldeburgh = {"name": "Aldeburgh", "labels": {"Aldeburgh": 2}, "altLabels": [], "candidateOnly": False,
                 "institutionCoordinates": ["-34.61315", "-58.37723"],
                 "authorities": {"gnd": [], "geonames": ["https://sws.geonames.org/3435910/"], "wikidata": []}}  # fmt: skip
    doubted, trusted, points = reconciler._doubt_links(aldeburgh)
    assert doubted == ["https://sws.geonames.org/3435910/"] and trusted["geonames"] == []
    assert reconcile.km(points[0], (-34.61315, -58.37723)) < 1  # the institution copied Buenos Aires' point
    # S2 ACDH: "Palestina" with Palestine, Illinois (10,000 km off) and the State of Palestine.
    palestina = {"name": "Palestina", "labels": {"Palestina": 1}, "altLabels": ["Palestine", "Palästina"],
                 "candidateOnly": False, "institutionCoordinates": ["31.92157", "35.20329"],
                 "authorities": {"gnd": [], "geonames": ["https://sws.geonames.org/4246560/",
                                                          "https://sws.geonames.org/6254930/"], "wikidata": []}}  # fmt: skip
    doubted, trusted, _points = reconciler._doubt_links(palestina)
    assert doubted == ["https://sws.geonames.org/4246560/"]
    assert trusted["geonames"] == ["https://sws.geonames.org/6254930/"]
    assert [d["reason"] for d in reconciler.doubts] == ["name", "distance"]
    assert reconcile.link_doubt(["Bereschany"], None, ["Berezhany"], None) is None  # a transliteration


def test_doubted_link_neither_names_nor_places() -> None:
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    row = {"key": "geonames:3435910", "name": "Aldeburgh", "reconcileLabel": "Aldeburgh", "slug": "aldeburgh",
           "granularityGuess": None, "labels": {"Aldeburgh": 2}, "mentions": 2, "candidateOnly": False,
           "byProvider": {"Internationale Gustav Mahler Gesellschaft": 2}, "altLabels": [], "institutionIds": [],
           "institutionCoordinates": ["-34.61315", "-58.37723"],
           "authorities": {"gnd": [], "geonames": ["https://sws.geonames.org/3435910/"], "wikidata": []}}  # fmt: skip
    result = reconciler.resolve(row)
    entity = reconciler.entities[result["placeId"]]
    assert result["placeId"] == "kp:place/label-aldeburgh" and result["via"] is None
    # The institution's pair is the doubted GeoNames point itself, so it is no evidence of its own.
    assert "schema:geo" not in entity and "kp:institutionGeo" not in entity
    assert reconciler.echoes == ["Aldeburgh"]
    assert [(s["kp:status"], s["kp:producer"]) for s in entity["schema:sameAs"]] == [
        ("doubted", "rule:institution-link-doubt")
    ]
    assert reconciler.german_names() == 0 and entity["schema:name"] == "Aldeburgh"


def test_materialised_parent_joins_the_place_of_the_records() -> None:
    # S2: GeoNames Kärnten (2774686), materialised as Villach's parent, and GND Kärnten, whose
    # Wikidata item Q37985 states GeoNames 2774686 in P1566, are one place.
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    gnd = {"@id": "kp:place/gnd-4029175-3", "schema:name": "Kärnten", "kp:granularity": "region",
           "schema:sameAs": [{"@id": "http://www.wikidata.org/entity/Q37985", "kp:origin": "authority",
                              "kp:status": "proposal", "kp:producer": "rule:gnd-sameas-wikidata"}]}  # fmt: skip
    geonames = {"@id": "kp:place/geonames-2774686", "schema:name": "Kärnten", "kp:granularity": "region",
                "schema:sameAs": [{"@id": "https://sws.geonames.org/2774686/", "kp:origin": "authority",
                                   "kp:status": "proposal", "kp:producer": "rule:authority-within"}]}  # fmt: skip
    villach = {"@id": "kp:place/geonames-2762372", "schema:name": "Villach", "kp:granularity": "settlement",
               "schema:sameAs": [], "kp:within": [{"@id": geonames["@id"], "kp:origin": "authority",
                                                   "prov:wasDerivedFrom": "https://sws.geonames.org/2762372/"}]}  # fmt: skip
    reconciler.entities = {e["@id"]: e for e in (gnd, geonames, villach)}
    reconciler.weight[gnd["@id"]] = 3
    assert reconciler.merge() == {pid: pid for pid in reconciler.entities}  # no shared URI of their own
    remap = reconciler.merge(linked=True)
    assert remap[geonames["@id"]] == gnd["@id"] and geonames["@id"] not in reconciler.entities
    assert reconciler.entities[villach["@id"]]["kp:within"][0]["@id"] == gnd["@id"]


def test_admin_unit_of_the_city_joins_it_and_its_districts_are_districts() -> None:
    # GeoNames ADM2 2761333 ("Vienna", German "Wien") lies within the city Wien; Landstraße
    # (A.ADM3 2773040) within it is a district of Wien, not a settlement.
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    wien = {"@id": "kp:place/gnd-4066009-6", "schema:name": "Wien", "kp:granularity": "settlement", "schema:sameAs": [],
            "schema:geo": reconcile._geo_node((48.208199, 16.37169), "https://d-nb.info/gnd/4066009-6")}
    reconciler.entities = {wien["@id"]: wien}
    index = reconciler._uri_index()
    unit = reconciler._materialise("https://sws.geonames.org/2761333/", "settlement", index)
    district = reconciler._materialise("https://sws.geonames.org/2773040/", "street", index)
    assert reconciler.entities[unit]["schema:name"] == "Wien"  # German name before any comparison
    reconcile._add_within(reconciler.entities[unit], wien["@id"], "authority", "https://sws.geonames.org/2761333/")
    reconcile._add_within(reconciler.entities[district], unit, "authority", "https://sws.geonames.org/2773040/")
    reconciler.weight[wien["@id"]] = 5
    assert reconciler.same_place_units() == [(unit, wien["@id"])]
    reconciler.merge(pairs=reconciler.same_place_units())
    assert unit not in reconciler.entities
    assert reconciler.entities[district]["kp:within"][0]["@id"] == wien["@id"]
    assert reconciler.consistent_levels()["setToDistrict"] == 1
    assert reconciler.entities[district]["kp:granularity"] == "district"
    assert reconciler.entities[district]["schema:name"] == "Landstraße"


def _place(pid: str, name: str, level: str, point: tuple[float, float] | None, *, uris=(), within=()) -> dict:
    entity = {"@id": pid, "@type": "schema:Place", "schema:name": name, "kp:granularity": level,
              "schema:sameAs": [{"@id": u, "kp:origin": "institution", "kp:status": "stated-by-source",
                                 "kp:producer": "kulturpool:edm"} for u in uris]}  # fmt: skip
    if point:
        entity["schema:geo"] = reconcile._geo_node(point, uris[0] if uris else pid)
    if within:
        entity["kp:within"] = [{"@id": w, "kp:origin": "authority", "prov:wasDerivedFrom": "x"} for w in within]
    return entity


def test_municipality_of_a_city_is_the_city_but_a_first_level_division_is_not() -> None:
    # S2, points from the frozen answers. Freud Museum's GeoNames 2988506 (A.ADM3 "Paris") is the
    # commune around GND Paris, whose GeoNames record 2988507 names it a parent. Wikidata Q9899
    # (GeoNames 2759793, A.ADM2 Gemeente Amsterdam) holds Amsterdam. Istanbul province Q534799
    # (GeoNames 745042, A.ADM1) lies 2.4 km from the city and stays a place of its own, and so does
    # the Regierungsbezirk Münster (A.ADM2), 13.5 km from the city.
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    places_ = [
        _place("kp:place/geonames-2988506", "Paris", "settlement", (48.85339, 2.34864),
               uris=["https://sws.geonames.org/2988506/"]),
        _place("kp:place/gnd-4044660-8", "Paris", "settlement", (48.853, 2.349),
               uris=["https://sws.geonames.org/2988507/"]),
        _place("kp:place/wikidata-Q9899", "Amsterdam", "region", (52.366667, 4.883333),
               uris=["http://www.wikidata.org/entity/Q9899"], within=["kp:place/wikidata-Q701"]),
        _place("kp:place/geonames-2759794", "Amsterdam", "settlement", (52.37403, 4.88969),
               within=["kp:place/wikidata-Q9899"]),
        _place("kp:place/wikidata-Q701", "Nordholland", "region", None),
        _place("kp:place/wikidata-Q534799", "Istanbul", "region", (41.012222, 28.976111),
               uris=["http://www.wikidata.org/entity/Q534799"]),
        _place("kp:place/gnd-4027821-9", "Istanbul", "settlement", (41.014, 28.949),
               within=["kp:place/wikidata-Q534799"]),
        _place("kp:place/geonames-2867539", "Münster", "region", (51.9666, 7.4333)),
        _place("kp:place/geonames-2867543", "Münster", "settlement", (51.962, 7.626),
               within=["kp:place/geonames-2867539"]),
    ]  # fmt: skip
    reconciler.entities = {e["@id"]: e for e in places_}
    reconciler.weight["kp:place/gnd-4044660-8"] = 40
    pairs = reconciler.same_place_units()
    assert pairs == [("kp:place/geonames-2988506", "kp:place/gnd-4044660-8"),
                     ("kp:place/wikidata-Q9899", "kp:place/geonames-2759794")]  # fmt: skip
    remap = reconciler.merge(pairs=pairs)
    assert remap["kp:place/wikidata-Q9899"] == "kp:place/geonames-2759794"
    assert remap["kp:place/geonames-2988506"] == "kp:place/gnd-4044660-8"
    # The city takes the unit's enclosing place; the link to the unit itself falls away.
    assert [w["@id"] for w in reconciler.entities["kp:place/geonames-2759794"]["kp:within"]] == ["kp:place/wikidata-Q701"]
    assert "kp:place/wikidata-Q534799" in reconciler.entities and "kp:place/geonames-2867539" in reconciler.entities


def test_district_finds_its_settlement_once_gnd_and_geonames_graz_are_one() -> None:
    # S2: GND names Graz-Geidorf without a superior; GND Graz and GeoNames Graz 2778067 (which GND
    # Graz states in sameAs) are two settlements until the linked merge joins them.
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    graz_gnd = _place("kp:place/gnd-4021912-4", "Graz", "settlement", (47.066666, 15.45))
    graz_geonames = _place("kp:place/geonames-2778067", "Graz", "settlement", (47.06667, 15.45),
                           uris=["https://sws.geonames.org/2778067/"])  # fmt: skip
    geidorf = _place("kp:place/gnd-4464011-0", "Graz-Geidorf", "district", None)
    reconciler.entities = {e["@id"]: e for e in (graz_gnd, graz_geonames, geidorf)}
    reconciler.weight[graz_gnd["@id"]] = 9
    assert reconciler._authority_parent(geidorf) is None  # two Graz settlements: no single parent
    reconciler.merge(linked=True)
    assert reconciler._authority_parent(geidorf) == ("https://d-nb.info/gnd/4021912-4", "https://d-nb.info/gnd/4464011-0")


def test_unreadable_institution_link_is_doubted_and_generic_words_do_not_match() -> None:
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    # S2 Belvedere files a GeoNames id under the GND prefix (lobid answers 500); Freud Museum's
    # GeoNames 3203301 (Brijuni) is gone and no Wikidata item states it.
    for label, uri, kind in (("Künstlerhaus Wien", "https://d-nb.info/gnd/12504005", "gnd"),
                             ("Brijuni", "https://sws.geonames.org/3203301/", "geonames")):  # fmt: skip
        row = {"name": label, "labels": {label: 1}, "altLabels": [], "candidateOnly": False,
               "institutionCoordinates": None, "authorities": {"gnd": [], "geonames": [], "wikidata": [], kind: [uri]}}  # fmt: skip
        doubted, trusted, _points = reconciler._doubt_links(row)
        assert doubted == [uri] and trusted[kind] == []
    assert [d["reason"] for d in reconciler.doubts] == ["unreadable", "unreadable"]
    # Shared generic or enclosing words name no place: "Sankt" and "Wien" alone do not tie these.
    assert reconcile.link_doubt(["Sankt Marx"], None, ["Sankt Pölten"], None) == "name"
    assert reconcile.link_doubt(["Theater an der Wien"], None, ["Wien (Fluss)"], None) == "name"
    assert reconcile.link_doubt(["Wien 1."], None, ["Wien-Innere Stadt"], None) is None
    assert reconcile.link_doubt(["Absam, Basilika Sankt Michael"], None, ["Basilika Sankt Michael (Absam)"], None) is None


def test_repeated_qualifier_leaves_the_display_name() -> None:
    # S2 Wien Museum: GND "Schmerzhafte Mutter Gottes (Wien)" lies within Wien.
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    wien = _place("kp:place/gnd-4066009-6", "Wien", "settlement", None)
    church = _place("kp:place/gnd-x", "Schmerzhafte Mutter Gottes (Wien)", "building", None, within=[wien["@id"]])
    other = _place("kp:place/gnd-y", "Neutorgasse (Graz)", "street", None, within=[wien["@id"]])
    reconciler.entities = {e["@id"]: e for e in (wien, church, other)}
    assert reconciler.drop_repeated_qualifiers() == 1
    assert church["schema:name"] == "Schmerzhafte Mutter Gottes"
    assert other["schema:name"] == "Neutorgasse (Graz)"


def test_shared_name_takes_back_the_more_specific_institution_label() -> None:
    # S2 Mahler: "London, Canada" (GeoNames 6058560) became "London" beside the British capital.
    reconciler = reconcile.Reconciler(Fetcher(cache_root=AUTHORITY, offline=True))
    uk = _place("kp:place/geonames-2643743", "London", "settlement", (51.50853, -0.12574))
    ca = _place("kp:place/geonames-6058560", "London", "settlement", (42.98339, -81.23304))
    reconciler.entities = {e["@id"]: e for e in (uk, ca)}
    reconciler.labels = {uk["@id"]: "London", ca["@id"]: "London, Canada"}
    assert reconciler.disambiguate_names() == 1
    assert (uk["schema:name"], ca["schema:name"]) == ("London", "London, Canada")
