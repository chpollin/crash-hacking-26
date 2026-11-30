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
    Fetcher,
    granularity,
    parse_wkt_point,
    unique_label_match,
    wikidata_coordinates,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline"
AUTHORITY = FIXTURES / "authority"


def test_wkt_lists_longitude_first() -> None:
    assert parse_wkt_point("Point ( +015.450000 +047.066666 )") == (47.066666, 15.45)
    assert parse_wkt_point("POINT(-0.1 51.5)") == (51.5, -0.1)
    assert parse_wkt_point("LINESTRING (1 2, 3 4)") is None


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
    monkeypatch.delenv("DHINFRA_BASE_URL", raising=False)
    monkeypatch.delenv("DHINFRA_API_KEY", raising=False)
    normalise.run("S1-mini", SAMPLES, retrieved=RETRIEVED)
    places.run("S1-mini")
    timespan.run("S1-mini")
    report = reconcile.run("S1-mini", fetcher=Fetcher(cache_root=AUTHORITY, offline=True))
    extract.run("S1-mini", dry_run=True)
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
        assert ids == [f"{record['@id'].replace('kp:record/', 'kp:stmt/')}/{n}" for n in range(1, len(ids) + 1)]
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
        "kp:origin": "institution",
        "kp:status": "stated-by-source",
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
        {"@id": "s1", "kp:object": "kp:place/city", "kp:predicate": "kp:depictedPlace", "kp:origin": "institution"},
        {"@id": "s2", "kp:object": "kp:place/street", "kp:predicate": "kp:place", "kp:origin": "llm-agent"},
        {"@id": "s3", "kp:object": "kp:place/street", "kp:predicate": "kp:place", "kp:origin": "authority"},
        {"@id": "s4", "kp:object": "kp:place/museum", "kp:predicate": "kp:currentPlace", "kp:origin": "institution"},
        {"@id": "s5", "kp:object": "kp:place/nogeo", "kp:predicate": "kp:place", "kp:origin": "institution"},
    ]
    assert build.placed_by(statements, entities) == "s3"
    assert build.placed_by(statements[3:], entities) is None
