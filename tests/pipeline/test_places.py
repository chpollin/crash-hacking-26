"""Stage 1 value shapes and stage 2 place cleaning; labels and lines are real (S1, S2, S3 profile)."""

import json
from pathlib import Path

import pytest

from pipeline import roles
from pipeline.normalise import canonical_record, preview_allowed, rights_name
from pipeline.places import (
    _record_mentions,
    clean_label,
    granularity_guess,
    reconcile_label,
)
from pipeline.values import canonical_authority, pref_label, texts

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline" / "samples" / "S1-mini.jsonl"
RETRIEVED = "2026-11-26T00:03:20+00:00"


def lines() -> dict[str, dict]:
    out = {}
    for line in SAMPLES.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        record, _ = canonical_record(row, RETRIEVED)
        out.setdefault(record["provider"], []).append(record)
    return out


def test_value_shapes() -> None:
    assert texts(
        [
            "Wien",
            {"@value": "Graz", "@language": "de"},
            {"id": "x", "prefLabel": ["Linz"]},
        ]
    ) == [
        "Wien",
        "Graz",
        "Linz",
    ]
    entity = {
        "prefLabel": [
            {"@value": "Vienna", "@language": "en"},
            {"@value": "Wien", "@language": "de"},
        ]
    }
    assert pref_label(entity) == ("Wien", "de")


@pytest.mark.parametrize(
    ("uri", "canonical"),
    [
        ("http://d-nb.info/gnd/4066009-6", "https://d-nb.info/gnd/4066009-6"),
        ("http://www.geonames.org/2761367", "https://sws.geonames.org/2761367/"),
        (
            "https://www.geonames.org/2761369/vienna.html",
            "https://sws.geonames.org/2761369/",
        ),
        ("https://www.wikidata.org/wiki/Q1741", "http://www.wikidata.org/entity/Q1741"),
    ],
)
def test_canonical_authority(uri: str, canonical: str) -> None:
    assert canonical_authority(uri)[2] == canonical
    assert canonical_authority("placeholder#place-515443") is None


def test_rights_and_preview() -> None:
    assert rights_name("http://creativecommons.org/publicdomain/zero/1.0/") == "CC0"
    assert rights_name("http://creativecommons.org/licenses/by-nc/4.0/") == "CC BY-NC 4.0"


@pytest.mark.parametrize(
    ("uri", "shown"),
    [
        ("http://creativecommons.org/publicdomain/mark/1.0/", True),
        ("http://creativecommons.org/publicdomain/zero/1.0/deed.de", True),
        ("http://creativecommons.org/licenses/by/4.0/", True),
        ("http://creativecommons.org/licenses/by-sa/4.0/", True),
        ("http://creativecommons.org/licenses/by-nc/4.0/", True),
        ("http://creativecommons.org/licenses/by-nc-sa/4.0/", True),
        ("http://creativecommons.org/licenses/by-nd/4.0/", True),
        ("http://creativecommons.org/licenses/by-nc-nd/4.0/", True),
        ("http://rightsstatements.org/vocab/NoC-NC/1.0/", True),
        ("http://rightsstatements.org/vocab/InC/1.0/", False),
        ("http://rightsstatements.org/vocab/InC-EDU/1.0/", False),
        ("http://rightsstatements.org/vocab/NKC/1.0/", False),
        ("https://example.org/rights", False),
        (None, False),
    ],
)
def test_rights_table_is_the_one_image_gate(uri: str | None, shown: bool) -> None:
    # knowledge/plan.md, Material; the S2 values are CC0, PDM, CC BY-NC 4.0 and one InC image.
    assert preview_allowed(uri) is shown


def test_record_keeps_provenance_fields() -> None:
    records = [r for group in lines().values() for r in group]
    assert len(records) == 11
    for record in records:
        assert record["id"] and record["provider"] and record["objectRights"] and record["retrieved"] == RETRIEVED
        assert record["metadataRights"] == "http://creativecommons.org/publicdomain/zero/1.0/"
    # OÖ Landes-Kultur: CC0 aggregation, CC BY-NC image: the image's rights decide, it is
    # shown with an attribution line that names the licence and its URI.
    ooe = lines()["OÖ Landes-Kultur GmbH"][0]
    assert ooe["objectRightsUri"] == "http://creativecommons.org/licenses/by-nc/4.0/"
    assert ooe["objectRights"] == "CC BY-NC 4.0" and ooe["preview"]
    assert ooe["attribution"].endswith("CC BY-NC 4.0 (http://creativecommons.org/licenses/by-nc/4.0/)")
    assert ooe["attribution"].startswith(ooe["title"][0])


@pytest.mark.parametrize(
    ("label", "field", "cleaned", "placeholder", "flags"),
    [
        ("[Wien]", "spatial", "Wien", None, {"bracketed"}),
        (
            "[S.l. Wien?]",
            "spatial",
            "Wien",
            None,
            {"bracketed", "uncertain", "sine_loco"},
        ),
        ("o.O.", "spatial", "o.O.", "o.o.", set()),
        ("[S.l.]", "spatial", "", "s.l.", {"bracketed", "sine_loco"}),
        ("unbekannt", "spatial", "unbekannt", "unbekannt", set()),
        (
            "[Erscheinungsort nicht ermittelbar]",
            "spatial",
            "Erscheinungsort nicht ermittelbar",
            "x",
            {"bracketed"},
        ),
        (" ; H.I.N.-63774", "currentLocation", "", "shelfmark-only", set()),
        (
            "Bibliothek des Belvedere, Wien ; 1381 II",
            "currentLocation",
            "Bibliothek des Belvedere, Wien",
            None,
            set(),
        ),
        ("Dargestellter Ort: Rio de Janeiro", "spatial", "Rio de Janeiro", None, set()),
    ],
)
def test_clean_label(label: str, field: str, cleaned: str, placeholder: str | None, flags: set) -> None:
    got = clean_label(label, field)
    assert got.cleaned == cleaned
    assert (got.placeholder is None) == (placeholder is None)
    assert {f for f in ("bracketed", "uncertain", "sine_loco") if getattr(got, f)} == flags


@pytest.mark.parametrize(
    ("label", "level", "reconcile"),
    [
        ("1. Bezirk: Innere Stadt, Wien", "district", "Wien-Innere Stadt"),
        ("Wien 3", "district", "Wien-Landstraße"),
        ("1030 Wien", "district", "Wien-Landstraße"),
        ("Wien, Landstraße", "district", "Wien-Landstraße"),
        ("Wien 8., Laudongasse 15-19", "address", "Wien 8., Laudongasse 15-19"),
        (
            "Gemeinde Reith, Tirol, Österreich",
            "settlement",
            "Gemeinde Reith, Tirol, Österreich",
        ),
        ("Wien, Künstlerhaus", "building", "Wien, Künstlerhaus"),
        ("Österreich", "country", "Österreich"),
        ("Salzburg", None, "Salzburg"),
        ("Augsburg", None, "Augsburg"),
    ],
)
def test_granularity_guess(label: str, level: str | None, reconcile: str) -> None:
    assert granularity_guess(label) == level
    assert reconcile_label(label) == reconcile


def test_mentions_pair_uri_and_drop_english_duplicates() -> None:
    by_provider = lines()
    wb = next(r for r in by_provider["Wienbibliothek im Rathaus"] if any(v["uris"] for v in r["placeValues"]))
    mentions = [m for m in _record_mentions(wb) if m["field"] == "spatial"]
    # "Wien" as a string and as a GND entity are one mention carrying the GND key.
    assert len({m["cleaned"].cleaned for m in mentions}) == len(mentions)
    assert any(m["authorityKey"] and m["authorityKey"].startswith("gnd:") for m in mentions)
    assert all(m["predicate"] == "kp:publicationPlace" for m in mentions)
    akademie = by_provider["Kunstsammlungen der Akademie der bildenden Künste Wien"][0]
    labels = [m["verbatim"] for m in _record_mentions(akademie) if m["field"] == "spatial"]
    assert labels and not any(label.startswith(tuple(roles.ENGLISH_PREFIXES)) for label in labels)


def test_mak_coverage_period_is_not_a_place() -> None:
    mak = lines()["MAK - Museum für angewandte Kunst, Wien"][0]
    fields = {m["field"] for m in _record_mentions(mak)}
    assert "coverage" not in fields and "currentLocation" in fields


def test_roles_table() -> None:
    # Without a documented role a spatial value is kp:place (PRINCIPLES-01, principle 3).
    assert roles.role_of("spatial", "graz-museum") == ("kp:place", "rule:kp-spatial-place")
    assert roles.role_of("subject", "graz-museum") == ("kp:place", "rule:kp-subject-place")
    assert roles.role_of("spatial", "franziskanerkloster-graz")[0] == "kp:publicationPlace"
    assert roles.role_of("spatial", "wienbibliothek-im-rathaus")[0] == "kp:publicationPlace"
    assert roles.role_of("spatial", "kuenstlerhaus-archiv-wien")[0] == "kp:place"
    assert roles.role_of("spatial", "x", "Herstellungsort")[0] == "kp:creationPlace"
    assert roles.role_of("currentLocation", "x")[0] == "kp:currentPlace"
    assert roles.role_of("coverage", "x")[0] == "kp:place"
