"""Label cleaning, selection and the provider-region rule of the reconciliation test, offline.

The lookup test runs three real labels against frozen lobid, Wikidata and
GeoNames responses in tests/fixtures/pipeline/recontest/cache, twice, and
compares the results.
"""

import json
from collections import Counter
from pathlib import Path

from pipeline import recontest as rt

CACHE = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline" / "recontest" / "cache"
LABELS = ["Baden", "Rabensburg", "1. Bezirk: Innere Stadt, Wien"]
VALUES = {
    "Baden": Counter({"Wienbibliothek im Rathaus": 5, "Volkskundemuseum Wien": 2}),
    "Rabensburg": Counter({"Richard Simoncic-Museum": 3}),
    "1. Bezirk: Innere Stadt, Wien": Counter({"Wien Museum": 4}),
}


def test_clean_label_kinds() -> None:
    assert rt.clean_label("[Wien]") == ("Wien", "place", True)
    assert rt.clean_label("Herstellungsort: Frankfurt am Main") == ("Frankfurt am Main", "place", False)
    assert rt.clean_label("o.O.")[1] == "placeholder"
    assert rt.clean_label("[S.l.]")[1] == "placeholder"
    assert rt.clean_label("[unbekannt?]")[1] == "placeholder"
    assert rt.clean_label("1701-1800", "coverage")[1] == "date"
    assert rt.clean_label(" ; C-67099", "currentLocation")[1] == "shelfmark"


def test_select_labels_stops_at_target() -> None:
    chosen, covered = rt.select_labels(Counter({"Wien": 80, "Graz": 15, "Linz": 5}), target=0.9)
    assert chosen == ["Wien", "Graz"] and covered == 95


def test_vienna_district_query_forms() -> None:
    forms = rt.query_forms("1. Bezirk: Innere Stadt, Wien")
    assert forms["gnd"] == "Wien / 1. Bezirk" and forms["wikidata"] == "Innere Stadt"
    assert rt.query_forms("Baden")["rule"] is None


def test_decide_prefers_provider_state_then_austria() -> None:
    candidates = [
        {"id": "a", "areaCodes": ["XA-CH-AG"], "coords": [47.47, 8.31], "granularity": "settlement"},
        {"id": "b", "areaCodes": ["XA-AT-3"], "coords": [48.0, 16.23], "granularity": "settlement"},
    ]
    assert rt.decide(candidates, "Niederösterreich", rt.gnd_in_state, rt.gnd_in_austria)["rule"] == "provider-state"
    assert rt.decide(candidates, "Wien", rt.gnd_in_state, rt.gnd_in_austria) == {"rule": "austria", "pick": "b"}


def run_offline() -> list[dict]:
    entries, fetcher = rt.run(LABELS, VALUES, CACHE, offline=True)
    assert fetcher.stats["cache-miss-offline"] == 0
    return entries


def test_lookup_on_frozen_responses() -> None:
    entries = {e["label"]: e for e in run_offline()}
    baden = entries["Baden"]
    assert baden["gnd"]["class"] == ">1"
    wien_bib = baden["decisions"]["Wienbibliothek im Rathaus"]
    assert wien_bib["gnd"] == {"rule": "austria", "pick": "4004168-2"}  # Baden (Niederösterreich)
    assert wien_bib["wikidata"]["pick"] == "Q486450"  # Baden bei Wien
    assert baden["agreement"]["same"]
    district = entries["1. Bezirk: Innere Stadt, Wien"]
    assert district["gnd"]["uniqueWithCoords"]
    assert district["decisions"]["Wien Museum"]["wikidata"]["pick"] == "Q267329"
    assert entries["Rabensburg"]["gnd"]["uniqueWithCoords"]


def test_offline_rerun_is_identical() -> None:
    first = json.dumps(run_offline(), sort_keys=True, ensure_ascii=False)
    assert first == json.dumps(run_offline(), sort_keys=True, ensure_ascii=False)
