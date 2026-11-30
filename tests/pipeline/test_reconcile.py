"""Reconciliation rules and an offline end-to-end run on real fixture records.

The end-to-end test runs normalise, reconcile and build on the four raw
Graz Museum records in tests/fixtures/pipeline/records against the frozen
lobid and Wikidata responses in tests/fixtures/pipeline/authority, offline.
"""

import json
from pathlib import Path

import pytest

from pipeline import build, extract, normalise, reconcile
from pipeline.reconcile import Fetcher, granularity, parse_wkt_point, unique_label_match, wikidata_coordinates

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
        (_gnd(["BuildingOrMemorial"], "Landhaus Graz", broaderTermInstantial=[{"label": "Palast"}]), "building"),
        (_gnd(["BuildingOrMemorial"], "Hauptplatz (Graz)", broaderTermInstantial=[{"label": "Platz"}]), "street"),
        (_gnd(["BuildingOrMemorial"], "Jakominiplatz (Graz)"), "street"),
        (_gnd(["WayBorderOrLine"], "Herrengasse (Graz)"), "street"),
        (_gnd(["NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit"], "Kaiser-Franz-Josef-Kai"), "street"),
        (_gnd(["NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit"], "Stadtpark Graz (Graz)"), "district"),
        (
            _gnd(
                ["NameOfSmallGeographicUnitLyingWithinAnotherGeographicUnit", "BuildingOrMemorial"],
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
            _gnd(["TerritorialCorporateBodyOrAdministrativeUnit"], "Graz-Geidorf", variantName=["Graz / Bezirk (3)"]),
            "district",
        ),
        (_gnd(["TerritorialCorporateBodyOrAdministrativeUnit"], "Graz- Innere Stadt"), "district"),
        (_gnd(["TerritorialCorporateBodyOrAdministrativeUnit"], "Bruck-Mürzzuschlag"), "settlement"),
        (_gnd(["TerritorialCorporateBodyOrAdministrativeUnit", "Country"], "Österreich"), "country"),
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


@pytest.fixture
def offline_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    for module in (normalise, reconcile, build, extract):
        monkeypatch.setattr(module, "OUT", tmp_path)
    monkeypatch.setitem(normalise.READERS, "graz-museum", lambda: normalise.read_graz_museum(FIXTURES / "records"))
    normalise.normalise("graz-museum")
    report = reconcile.reconcile("graz-museum", fetcher=Fetcher(cache_root=AUTHORITY, offline=True))
    summary = build.build("graz-museum")
    graph = [
        json.loads(line) for line in (tmp_path / "graph" / "graz-museum.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    return {"report": report, "summary": summary, "graph": graph}


def test_offline_pipeline_end_to_end(offline_run: dict) -> None:
    report, summary, graph = offline_run["report"], offline_run["summary"], offline_run["graph"]
    assert report["http"].get("fetched", 0) == 0
    assert summary["records"] == 4 and summary["withTimeSpan"] == 4
    places = {n["@id"]: n for n in graph if n["@type"] == "schema:Place"}
    graz = places["kp:place/gnd-4021912-4"]
    assert graz["schema:geo"]["prov:wasDerivedFrom"] == "https://d-nb.info/gnd/4021912-4"
    assert {"@id": "https://d-nb.info/gnd/4021912-4", "kp:origin": "authority", "kp:status": "confirmed"} in graz[
        "schema:sameAs"
    ]
    lend = places["kp:place/gnd-4238299-3"]
    assert lend["schema:geo"]["prov:wasDerivedFrom"] == "http://www.wikidata.org/entity/Q1817435"
    # Subject concepts whose GND record is not a place give no statement.
    assert "Architektur" in report["subjectCandidatesNotPlaces"]
    assert "kp:place/gnd-4002851-3" not in places


def test_natural_unit_gets_no_point() -> None:
    fetcher = Fetcher(cache_root=AUTHORITY, offline=True)
    record = fetcher.gnd("4210286-8")
    assert "NaturalGeographicUnit" in record["type"]
    geo, wikidata = reconcile._geo(fetcher, "4210286-8", record)
    assert geo is None
    assert wikidata
