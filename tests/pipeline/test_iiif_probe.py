"""IIIF probe: info.json and manifest analysis, URL patterns, longest-prefix lookup, offline rerun.

The fixtures in tests/fixtures/pipeline/iiif/ are real answers frozen by the
probe on 2026-11-30 (cache wrapper with url, status, headers, body), unchanged:
Wienbibliothek (Image API 2, working), loris.acdh (Image API 3), and ÖNB, whose
record service answers 406 while the manifest's own service works.
"""

import json
import shutil
from pathlib import Path

import pytest

from pipeline.iiif_probe import (
    Fetcher,
    analyse_info,
    analyse_manifest,
    lookup,
    run,
    same_service,
    service_base,
    url_pattern,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline" / "iiif"


def answer(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_info_v2_level_and_cors():
    frozen = answer("info-v2-wienbibliothek.json")
    info = analyse_info(frozen["body"])
    assert info["version"] == "2"
    assert info["level"] == 2
    assert frozen["headers"]["access-control-allow-origin"] == "*"


def test_info_v3_level_and_limits():
    info = analyse_info(answer("info-v3-loris.json")["body"])
    assert info["version"] == "3"
    assert info["level"] == 2
    assert info["maxWidth"] == 5000


def test_failed_info_has_no_version():
    frozen = answer("info-406-onb.json")
    assert frozen["status"] == 406
    assert analyse_info(frozen["body"]) == {"version": None}
    assert analyse_info({"title": "not an image service"})["version"] is None


def test_manifest_versions_and_declared_services():
    v2 = analyse_manifest(
        answer("manifest-v2-wienbibliothek.json")["body"], "https://www.digital.wienbibliothek.at/i3f/v20/4252677"
    )
    assert v2["version"] == "2"
    assert v2["referencesService"] is True
    onb = analyse_manifest(answer("manifest-v3-onb.json")["body"], "https://api.onb.ac.at/iiif/image/v3/131E0114")
    assert onb["version"] == "3"
    # The record's service is a prefix of the manifest's service, not the service itself.
    assert onb["referencesService"] is False
    assert onb["firstService"] == "https://api.onb.ac.at/iiif/image/v3/131E0114/AR9W4bmkT41pQhEvfwt3qs"


def test_same_service_ignores_scheme_encoding_and_info_json():
    assert same_service(
        "https://arche-iiifimage.acdh.oeaw.ac.at/https%3A%2F%2Farche.acdh.oeaw.ac.at%2Fapi%2F342",
        "http://arche-iiifimage.acdh.oeaw.ac.at/https://arche.acdh.oeaw.ac.at/api/342/info.json",
    )
    assert not same_service("https://a.example/iiif/1", "https://a.example/iiif/12")


def test_service_base_strips_info_json_and_slash():
    assert service_base("https://phaidra.univie.ac.at/api/imageserver?IIIF=o:1.tif/info.json") == (
        "https://phaidra.univie.ac.at/api/imageserver?IIIF=o:1.tif"
    )
    assert service_base("https://files.transkribus.eu/iiif/2/ABC/") == "https://files.transkribus.eu/iiif/2/ABC"


@pytest.mark.parametrize(
    ("urls", "pattern"),
    [
        (["https://loris.acdh.oeaw.ac.at/20584"], "https://loris.acdh.oeaw.ac.at/"),
        (
            [
                "https://phaidra.univie.ac.at/api/imageserver?IIIF=o:2335865.tif/info.json",
                "https://phaidra.univie.ac.at/api/imageserver?IIIF=o:2399.tif/info.json",
            ],
            "https://phaidra.univie.ac.at/api/imageserver?IIIF=",
        ),
        (
            [
                "https://digitale-bibliothek.belvedere.at/viewer/api/v1/records/1528705584378/files/images/00000001.tif",
                "https://digitale-bibliothek.belvedere.at/viewer/api/v1/records/1531/files/images/00000001.tif",
            ],
            "https://digitale-bibliothek.belvedere.at/viewer/api/v1/records/",
        ),
    ],
)
def test_url_pattern_is_the_fixed_prefix(urls, pattern):
    assert url_pattern(urls) == pattern


def test_lookup_takes_the_longest_prefix():
    table = {"services": {"https://a.example/": {"pattern": "https://a.example/"}, "https://a.example/iiif/": {"pattern": "https://a.example/iiif/"}}}
    assert lookup(table, "https://a.example/iiif/7")["pattern"] == "https://a.example/iiif/"
    assert lookup(table, "https://a.example/other/7")["pattern"] == "https://a.example/"
    assert lookup(table, "https://b.example/iiif/7") is None


def test_offline_miss_sends_nothing(tmp_path):
    fetcher = Fetcher(cache_root=tmp_path, offline=True)
    assert fetcher.get("https://loris.acdh.oeaw.ac.at/1/info.json", "info") is None
    assert fetcher.sent == 0


def test_offline_run_over_frozen_answers_is_reproducible(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    fetcher = Fetcher(cache_root=cache, offline=True)
    for path in FIXTURES.glob("*.json"):
        shutil.copy(path, fetcher.path(json.loads(path.read_text(encoding="utf-8"))["url"]))
    # Stage-1 records: the probe reads the delivered values, never the table-filtered ones.
    records = tmp_path / "records.jsonl"
    onb = {
        "id": "cc18d3c1-da95-4ce0-b164-bb1d645ebca9",
        "provider": "Österreichische Nationalbibliothek",
        "providerSlug": "oesterreichische-nationalbibliothek",
        "iiifService": None,
        "iiifManifest": "https://api.onb.ac.at/iiif/presentation/v3/manifest/131E0114",
        "iiifDelivered": {
            "service": "https://api.onb.ac.at/iiif/image/v3/131E0114",
            "manifest": "https://api.onb.ac.at/iiif/presentation/v3/manifest/131E0114",
        },
    }
    wb = {
        "id": "25ca7baf-e55b-43c8-8903-b4df481dbc0c",
        "provider": "Wienbibliothek im Rathaus",
        "providerSlug": "wienbibliothek-im-rathaus",
        "iiifDelivered": {
            "service": "https://www.digital.wienbibliothek.at/i3f/v20/4252677",
            "manifest": "https://www.digital.wienbibliothek.at/i3f/v20/4252676/manifest",
        },
    }
    records.write_text("".join(json.dumps(r) + "\n" for r in (onb, wb)), encoding="utf-8")
    first = run(records, tmp_path / "out", offline=True, cache=cache)
    services = tmp_path / "out" / "services.json"
    table = json.loads(services.read_text(encoding="utf-8"))
    assert first["sent"] == 0

    onb_entry = lookup(table, onb["iiifDelivered"]["service"])
    assert onb_entry["working"] is False
    assert onb_entry["manifestVersion"] == "3"
    assert onb_entry["manifestService"]["working"] is True
    assert onb_entry["manifestService"]["imageApi"] == "3"

    wb_entry = lookup(table, wb["iiifDelivered"]["service"])
    assert wb_entry["working"] is True
    assert wb_entry["imageApi"] == "2"
    assert wb_entry["manifestService"] is None

    text = services.read_bytes()
    run(records, tmp_path / "out", offline=True, cache=cache)
    assert services.read_bytes() == text


def test_timeout_is_retried_once_and_never_frozen(tmp_path, monkeypatch):
    # The ACDH manifest that timed out in the first probe of 2026-11-30.
    url = "https://arche-iiifmanifest.acdh.oeaw.ac.at/?mode=manifest&id=https%3A%2F%2Fhdl.handle.net%2F21.11115%2F0000-000E-5B5C-1"
    waits = []

    def timing_out(_request, timeout):
        waits.append(timeout)
        raise TimeoutError

    monkeypatch.setattr("pipeline.iiif_probe.urllib.request.urlopen", timing_out)
    fetcher = Fetcher(cache_root=tmp_path, min_interval=0.0)
    answer = fetcher.get(url, "manifest")
    assert answer["error"] == "TimeoutError"
    assert waits == [20, 60]
    assert not fetcher.path(url).exists()


def test_manifest_ok_by_majority(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    fetcher = Fetcher(cache_root=cache, offline=True)
    frozen = answer("manifest-v2-wienbibliothek.json")
    shutil.copy(FIXTURES / "manifest-v2-wienbibliothek.json", fetcher.path(frozen["url"]))
    rows = [{"id": f"kp:record/{i}", "provider": "kp:collection/x", "service": None,
             "manifest": frozen["url"] if i < 2 else "https://a.example/missing"} for i in range(3)]  # fmt: skip
    from pipeline.iiif_probe import probe_group

    group = probe_group(rows, "manifest", fetcher)
    assert group["manifestLoaded"] == "2/3"
    assert group["manifestOk"] is True
    one = probe_group(rows[2:], "manifest", fetcher)
    assert one["manifestOk"] is False
