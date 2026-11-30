"""Checks for analysis/case_catalogue.py on values and export lines taken from the Kulturpool records.

The fixture tests/fixtures/case_catalogue/sample.jsonl holds 46 real export lines (S2 of data/samples_all),
cut to dataProvider and the title, date, place and subject fields.

Run with: python -m pytest tests/data
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))

import case_catalogue as cc  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "case_catalogue" / "sample.jsonl"


def lines() -> list[dict]:
    return [
        json.loads(line)
        for line in FIXTURE.read_text(encoding="utf-8").splitlines()
        if line
    ]


def test_signature_keeps_signal_words() -> None:
    assert cc.signature("um 1900") == "um 9999"
    assert cc.signature("Entwurf: 1817 - 1818") == "Entwurf: 9999 - 9999"
    assert cc.signature("2. Hälfte 18. Jahrhundert") == "9. Hälfte 99. Jahrhundert"
    assert cc.signature("vor 1908 (Aufnahmedatum)") == "vor 9999 (Aufnahmedatum)"
    assert cc.signature("1790er Jahre") == "9999er Jahre"
    assert cc.signature("[ohne Jahresangabe]") == "[ohne Jahresangabe]"


def test_signature_bce_and_brackets() -> None:
    assert cc.signature("100 v. Chr. - 200 n. Chr.") == "999 v. Chr. - 999 n. Chr."
    assert cc.signature("ca 800 v. Chr.") == "ca 999 v. Chr."
    assert cc.signature("[1770-1801]") == "[9999-9999]"
    assert cc.signature("[Wien?]") == "[A?]"
    assert cc.signature("800 BC - 450 BC") == "999 BC - 999 BC"
    # Latin "ad" in a locality is no era
    assert cc.signature("ad murum") == "A+"
    # Nationalbibliothek: a Roman numeral is no word
    assert cc.signature("MDCCLXXXXIV") == "R"
    assert cc.signature("anfangs") == "A"


def test_signature_places() -> None:
    assert cc.signature("1. Bezirk: Innere Stadt, Wien") == "9. Bezirk: A+, A"
    assert cc.signature("Herstellungsort: Frankfurt am Main") == "Herstellungsort: A+"
    assert cc.signature("Schloss Hetzendorf bei Wien") == "A+ bei A"
    # a signal word inside a longer word stays a letter run: "um" in "Museum"
    assert cc.signature("Museum") == "A"
    assert cc.signature("Wien,\n  Künstlerhaus") == "A, A"


def test_date_classes() -> None:
    assert cc.date_class("um 1900")[0] == "rule:date-approximate"
    assert cc.date_class("Entwurf: 1817 - 1818") == (
        "rule:date-range",
        ("rule:date-role-prefix",),
    )
    assert cc.date_class("[ohne Jahresangabe]")[0] == "placeholder"
    assert cc.date_class("Hallstattzeit")[0] == "P2"
    # Färbermuseum Gutau: century before its quarter, which no rule reads yet
    assert cc.date_class("20. Jahrhundert 4. Viertel")[0] == "P5"
    assert cc.date_class("MDCCLXXXXIV")[0] == "P5"
    # the Nationalbibliothek's "anfangs" beside "1763-1933" carries no time
    assert cc.date_class("anfangs")[0] == "discard"


def test_place_classes() -> None:
    assert cc.place_class("o.O.", "spatial")[0] == "placeholder"
    assert cc.place_class("; H.I.N.-220904", "currentLocation")[0] == (
        cc.IDENTIFIER_RULE
    )
    assert cc.place_class("1. Bezirk: Innere Stadt, Wien", "spatial")[0] == (
        "rule:vienna-district-gnd"
    )
    assert cc.place_class("Dargestellter Ort: Rom", "spatial") == (
        "rule:label-prefix-role",
        "Dargestellter Ort",
    )
    assert cc.place_class("Schloss Hetzendorf bei Wien", "spatial")[0] == "P1"
    assert cc.place_class("Wien, Künstlerhaus", "spatial")[0] == "P4"
    assert cc.place_class("Wien", "spatial")[0] == "rule:gnd-exact-unique-label"
    # Naturhistorisches Museum localities
    assert cc.place_class("Namibia, Am Lazingua. 1275 m.", "spatial")[0] == "P1"
    # "of" alone is no qualifier, the levels are names
    socotra = "Socotra Governorate | Republic of Yemen | Asia"
    assert cc.place_class(socotra, "spatial")[0] == "P4"
    assert cc.place_class("5 km N of Graz", "spatial")[0] == "P1"
    assert cc.place_class("NULL | Lower Austria | AUSTRIA", "spatial")[0] == "P4"
    assert cc.place_class("NULL", "spatial")[0] == "placeholder"


def test_identifier() -> None:
    for value in (
        "; neg/14823",
        "ÖMV/10400",
        "1.3.1.33.74",
        "B-VID Skio-Urania 405/35",
    ):
        assert cc.place_class(value, "spatial")[0] == cc.IDENTIFIER_RULE, value
    # places with digits stay places
    for value in (
        "2332 Hennersdorf",
        "Wien 1., Heldenplatz",
        "1070 Wien, Pollakgasse 3",
        # esel.at writes addresses in capitals and positions with coordinates
        "BURGGASSE 34 / 1070 WIEN",
        "M21 @ 48.482500N 15.664722E",
    ):
        assert not cc.is_identifier(value), value


def test_overrides_and_coverage_split() -> None:
    def record(provider: str, cho: dict) -> dict:
        return {
            "kp_id": "x",
            "content": {"dataProvider": provider, "aggregatedCHO": cho},
        }

    cat = cc.build(
        [
            # an inverted coverage span is a date (P5), never a place
            record("Technisches Museum Wien", {"coverage": ["500-400"]}),
            record(
                "Wiener Konzerthausgesellschaft",
                {"currentLocation": ["Wiener Konzerthaus Archiv"]},
            ),
            record("Stift Heiligenkreuz", {"coverage": ["Frank Kirchbach"]}),
            record("Österreichische Nationalbibliothek", {"issued": [""]}),
        ],
        [],
    )
    got = {(r["kind"], r["field"]): r["proposal"] for r in cat.rows()}
    assert got == {
        ("date", "coverage"): "P5",
        ("place", "currentLocation"): "rule:holding-institution",
        ("place", "coverage"): "discard",
        ("date", "issued"): "placeholder",
    }
    assert cat.skipped["issued:empty-literal-as-placeholder"] == 1


def test_akademie_english_duplicate_dropped() -> None:
    cat = cc.build(
        [r for r in lines() if "Akademie" in r["content"]["dataProvider"]], []
    )
    assert cat.skipped["spatial:english-prefix-duplicate"] >= 2
    sigs = {r["signature"] for r in cat.rows() if r["field"] == "spatial"}
    assert not any(s.startswith("depicted site") for s in sigs)


def test_proposal() -> None:
    assert cc.proposal(cc.Counter({"placeholder": 3})) == ("placeholder", None, None)
    assert cc.proposal(cc.Counter({"rule:date-year": 4, "placeholder": 1})) == (
        "rule:date-year",
        1.0,
        "rule:date-year",
    )
    assert cc.proposal(cc.Counter({"rule:date-year": 1, "P5": 3})) == (
        "rule-partial",
        0.25,
        "rule:date-year",
    )


def test_grouping_is_deterministic_and_complete() -> None:
    forward = cc.build(lines(), []).rows()
    backward = cc.build(list(reversed(lines())), []).rows()
    assert forward == backward
    assert {r["proposalClass"] for r in forward} >= {"rule", "placeholder", "P2"}
    for r in forward:
        assert r["examples"] == sorted(
            r["examples"], key=lambda v: (cc.zlib.crc32(v.encode("utf-8")), v)
        )
        assert len(r["examples"]) <= cc.EXAMPLES
        assert sum(r["classes"].values()) == r["count"] >= r["records"]
        assert sum(n for _, n in r["frequent"]) <= r["count"]
        assert set(r["classExamples"]) == set(r["classes"])
        if r["kind"] == "place":
            assert len(r["classes"]) == 1  # place groups are split by class
