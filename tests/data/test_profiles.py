"""Checks for the field and EDM profilers in analysis/, on small real fixtures from the harvest.

The fixtures are three Graz Museum search documents, two OÖ Landes-Kultur specimens with day-precise dates,
one Wienbibliothek record whose aggregator-derived dateMin falls in year 0, and two Graz Museum object records.
Run with: python -m pytest tests/data
"""

import gzip
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))

import profile_edm  # noqa: E402
import profile_fields  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


def test_epoch_decoding_matches_known_kulturpool_values() -> None:
    # FOT-00083: created "1883 - 1930", dateMin -2745446400, dateMax -1230854400
    assert profile_fields.civil_from_epoch(-2745446400) == (1883, 1, 1, 0)
    assert profile_fields.civil_from_epoch(-1230854400) == (1930, 12, 31, 0)
    assert profile_fields.civil_from_epoch(0) == (1970, 1, 1, 0)
    # astronomical year 0 (1 BCE), outside the range of datetime
    assert profile_fields.civil_from_epoch(-62167219200) == (0, 1, 1, 0)


def test_shape_reduces_values_to_their_format() -> None:
    assert profile_fields.shape("1883 - 1930") == "9999 - 9999"
    assert profile_fields.shape("[ohne Jahresangabe]") == "[a a]"
    assert profile_fields.shape("16.-27.1.1928") == "99.-99.9.9999"


def test_precision_classes() -> None:
    year_start, year_end = [1, 1, 0], [12, 31, 0]
    assert profile_fields._precision(year_start, 0, year_end, False) == "year"
    assert (
        profile_fields._precision(year_start, 47, year_end, False) == "decade-century"
    )
    assert profile_fields._precision([5, 3, 0], 0, [5, 3, 0], True) == "day"
    assert (
        profile_fields._precision([1, 16, 0], 1928, [1, 27, 0], False)
        == "sub-year range"
    )


def test_truncated_stream_is_read_up_to_the_cut(tmp_path: Path) -> None:
    source = FIXTURES / "open" / "graz-museum.jsonl.gz"
    data = source.read_bytes()
    cut = tmp_path / "cut.jsonl.gz"
    cut.write_bytes(
        data[: len(data) - 20]
    )  # drop the gzip trailer and the last deflate bytes
    records, complete, errors = profile_fields.read_jsonl_gz(cut)
    assert not complete
    assert errors
    full, full_complete, _ = profile_fields.read_jsonl_gz(source)
    assert full_complete
    assert len(full) == 3
    assert len(records) <= len(full)


def test_field_profile_on_fixture() -> None:
    profile, errors = profile_fields.build(FIXTURES / "open")
    assert errors == []
    assert profile["records"] == 6
    assert profile["duplicate_ids_across_files"] == 0
    # no manifest in the fixture folder, so nothing is confirmed final
    assert profile["providers_final"] == 0
    graz = next(p for p in profile["providers"] if p["provider"] == "Graz Museum")
    assert graz["fields"]["spatial"]["filled_pct"] == 100.0
    assert graz["dates"]["dateMax_position"] == {"dec31_00:00": 3}
    specimens = next(
        p for p in profile["providers"] if p["file"].startswith("o-landes")
    )
    assert specimens["dates"]["precision"] == {"day": 2}
    # the Wienbibliothek record is dated to year 0 by the aggregator and must be flagged
    assert profile["dates"]["suspect"] >= 1
    assert any(e["years"][0] == 0 for e in profile["dates"]["suspect_examples"])
    markdown = profile_fields.render_markdown(profile)
    assert "| `dateMin` |" in markdown


def test_manifest_marks_provider_final(tmp_path: Path) -> None:
    shutil.copy(FIXTURES / "open" / "graz-museum.jsonl.gz", tmp_path)
    (tmp_path / "manifest.json").write_text(
        '{"providers": [{"file": "graz-museum.jsonl.gz", "unique": 3}]}',
        encoding="utf-8",
    )
    profile, _ = profile_fields.build(tmp_path)
    assert profile["providers_final"] == 1


def test_uri_scheme_and_link_target() -> None:
    assert (
        profile_edm.uri_scheme(
            "urn:GrazMuseum5:place:3267ed0a-10a3-4225-afd7-7ae8b446361e"
        )
        == "urn:GrazMuseum5:place"
    )
    assert profile_edm.uri_scheme("https://d-nb.info/gnd/4002851-3") == "d-nb.info/gnd"
    assert profile_edm.link_target("https://d-nb.info/gnd/4002851-3") == "d-nb.info/gnd"


def test_edm_profile_on_fixture() -> None:
    profiles, errors = profile_edm.build_slice(FIXTURES / "slice")
    assert errors == []
    (profile,) = profiles
    assert profile["provider"] == "Graz Museum"
    assert profile["records"] == 2
    assert profile["properties"]["spatial"]["uri_schemes"] == {
        "urn:GrazMuseum5:place": 2
    }
    assert profile["edm_spatial_label_in_search_spatial"] == {"equal": 2}
    assert profile["image_rights_vs_record_rights"] == {"same": 2}
    subject = profile["properties"]["subject"]
    assert any(k.startswith("exactMatch -> d-nb.info/gnd") for k in subject["links"])


def test_edm_profile_on_export_lines(tmp_path: Path) -> None:
    # the export wraps the aggregation as "content"; dataProvider may be a language map
    aggregation = json.loads(
        (FIXTURES / "slice" / "records" / "FOT-00083.json").read_text(encoding="utf-8")
    )["object"]["metadata"]
    aggregation = {
        **aggregation,
        "dataProvider": {"@value": "Graz Museum", "@language": "de"},
    }
    path = tmp_path / "S.jsonl"
    lines = [json.dumps({"kp_id": "x", "content": aggregation}), "not json"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    profiles, errors = profile_edm.build_export([path])
    assert [p["provider"] for p in profiles] == ["Graz Museum"]
    assert len(errors) == 1


def test_bare_label_and_fragment_ids() -> None:
    assert profile_edm.uri_scheme("Anonym") == "(bare label as id)"
    assert profile_edm.uri_scheme("placeholder#place-515443") == "placeholder#"


def test_fixture_files_are_valid_gzip() -> None:
    for path in (FIXTURES / "open").glob("*.jsonl.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            assert fh.read()
