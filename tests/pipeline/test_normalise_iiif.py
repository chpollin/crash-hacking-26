"""Stage 1 IIIF rule: the probed endpoint table decides kp:iiifService, kp:iiifImageApi and kp:iiifManifest.

The table is tests/fixtures/pipeline/iiif/table/services.json, trimmed from the
real probe of 2026-11-30 (Wienbibliothek, ÖNB, Albertina, loris.acdh, WIFAR).
"""

import copy
import json
from pathlib import Path

import pytest

from pipeline.normalise import (
    IIIF_MANIFEST_RULE,
    canonical_record,
    iiif_fields,
    load_iiif_table,
)
from schema.producers import PRODUCERS

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline"
TABLE = load_iiif_table(FIXTURES / "iiif" / "table" / "services.json")
INC = "http://rightsstatements.org/vocab/InC/1.0/"


def test_working_service_keeps_service_version_and_manifest():
    out = iiif_fields(
        "https://www.digital.wienbibliothek.at/i3f/v20/4252677",
        "https://www.digital.wienbibliothek.at/i3f/v20/4252676/manifest",
        "kp:collection/wienbibliothek-im-rathaus",
        TABLE,
    )
    assert out == {
        "iiifService": "https://www.digital.wienbibliothek.at/i3f/v20/4252677",
        "iiifImageApi": "2",
        "iiifManifest": "https://www.digital.wienbibliothek.at/i3f/v20/4252676/manifest",
        "iiifDecision": "service-working",
    }


@pytest.mark.parametrize(
    ("provider", "manifest_kept"),
    [
        ("kp:collection/internationale-gustav-mahler-gesellschaft", True),
        # Same loris server, but ACDH's probed manifests timed out: service kept, manifest dropped.
        ("kp:collection/austrian-centre-for-digital-humanities", False),
    ],
)
def test_shared_pattern_judges_the_manifest_by_provider(provider, manifest_kept):
    manifest = "https://arche-iiifmanifest.acdh.oeaw.ac.at/?mode=manifest&id=x"
    out = iiif_fields("https://loris.acdh.oeaw.ac.at/2228015", manifest, provider, TABLE)
    assert out["iiifService"] == "https://loris.acdh.oeaw.ac.at/2228015"
    assert out["iiifImageApi"] == "3"
    assert out["iiifManifest"] == (manifest if manifest_kept else None)


def test_failing_service_with_working_manifest_service_keeps_the_manifest_alone():
    out = iiif_fields(
        "https://api.onb.ac.at/iiif/image/v3/131E0114",
        "https://api.onb.ac.at/iiif/presentation/v3/manifest/131E0114",
        "kp:collection/oesterreichische-nationalbibliothek",
        TABLE,
    )
    assert out["iiifService"] is None
    assert out["iiifImageApi"] is None
    assert out["iiifManifest"] == "https://api.onb.ac.at/iiif/presentation/v3/manifest/131E0114"
    assert out["iiifDecision"] == IIIF_MANIFEST_RULE
    assert IIIF_MANIFEST_RULE in PRODUCERS


@pytest.mark.parametrize(
    ("service", "manifest", "provider", "decision"),
    [
        (
            "https://sammlungenonline.albertina.at/apis/iiif/image/v2/61610",
            "https://sammlungenonline.albertina.at/apis/iiif/presentation/v2/1-objects-117219/manifest",
            "kp:collection/albertina",
            "service-not-working",
        ),
        (
            None,
            "https://www.wifar.at/context/AT-WFR-PIC-GL1S491/LAT_150/AT-WFR-PIC-GL1S491-LAT_150_053.html",
            "kp:collection/wifar-wiener-filmarchiv-der-arbeiterbewegung",
            "manifest-not-ok",
        ),
        ("https://iiif.unprobed.example/iiif/1", None, "kp:collection/x", "service-unprobed"),
    ],
)
def test_no_working_endpoint_drops_every_iiif_field(service, manifest, provider, decision):
    out = iiif_fields(service, manifest, provider, TABLE)
    assert (out["iiifService"], out["iiifImageApi"], out["iiifManifest"]) == (None, None, None)
    assert out["iiifDecision"] == decision


def test_without_table_the_delivered_values_pass():
    out = iiif_fields("https://a.example/iiif/1", "https://a.example/m/1", "kp:collection/x", None)
    assert out == {
        "iiifService": "https://a.example/iiif/1",
        "iiifImageApi": None,
        "iiifManifest": "https://a.example/m/1",
        "iiifDecision": "no-table",
    }


def _wienbibliothek_line() -> dict:
    for line in (FIXTURES / "samples" / "S1-mini.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if "hasService" in json.dumps(row["content"].get("isShownBy")) and "wienbibliothek" in json.dumps(row):
            return row
    raise AssertionError("no Wienbibliothek line with an image service in S1-mini.jsonl")


def test_canonical_record_applies_the_table_behind_the_rights_gate():
    line = _wienbibliothek_line()
    record, _ = canonical_record(line, "2026-11-26T00:03:20+00:00", TABLE)
    assert record["iiifService"].startswith("https://www.digital.wienbibliothek.at/i3f/v20/")
    assert record["iiifImageApi"] == "2"

    hidden = copy.deepcopy(line)
    hidden["content"]["edmRights"] = INC
    for item in hidden["content"].get("isShownBy") or []:
        if isinstance(item, dict):
            item["edmRights"] = INC
    if isinstance(hidden["content"].get("isShownBy"), dict):
        hidden["content"]["isShownBy"]["edmRights"] = INC
    record, _ = canonical_record(hidden, "2026-11-26T00:03:20+00:00", TABLE)
    assert record["preview"] is None
    assert (record["iiifService"], record["iiifImageApi"], record["iiifManifest"]) == (None, None, None)
