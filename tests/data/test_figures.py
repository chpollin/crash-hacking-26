"""Checks for analysis/figures.py: tokens come from the site, slugs match network/, output is well-formed SVG.

Run with: python -m pytest tests/data
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))

import figures  # noqa: E402


def tokens() -> dict[str, str]:
    return figures.load_tokens(
        next(ROOT / f for f in figures.TOKEN_FILES if (ROOT / f).exists())
    )


def test_tokens_and_ramp_ends() -> None:
    t = tokens()
    # quantities use the violet of plan.md, Colours, unless the site tokens define qty-min/qty-max
    assert figures.ramp(t, 0) == t.get("qty-min", figures.QTY_MIN).lower()
    assert figures.ramp(t, 1) == t.get("qty-max", figures.QTY_MAX).lower()


def test_origin_and_licence_tokens_come_from_declarations() -> None:
    # tokens.css quotes "--noplace-line:" inside a comment; the declaration must win
    t = tokens()
    assert t["auth"] == "#2a78d6"
    assert t["lic-nc"] == "#8fca9f"
    assert t["noplace-line"] == "#7b8794"
    # the ND / NoC-NC step lies halfway from lic-nc to the ground until tokens.css declares --lic-nd
    if "--lic-nd" not in (ROOT / "site/shared/tokens.css").read_text(encoding="utf-8"):
        assert t["lic-nd"] == "#c7e4cf"


def test_slug_matches_the_graph_collection_key() -> None:
    # stage-7 graph ids, e.g. kp:collection/ooe-landes-kultur-gmbh
    assert figures.slug("OÖ Landes-Kultur GmbH") == "ooe-landes-kultur-gmbh"
    assert (
        figures.slug("Österreichische Nationalbibliothek")
        == "oesterreichische-nationalbibliothek"
    )
    assert (
        figures.slug("MAK - Museum für angewandte Kunst, Wien")
        == "mak-museum-fuer-angewandte-kunst-wien"
    )
    assert figures.slug("Graz Museum") == "graz-museum"


def test_histogram_is_wellformed_and_titled() -> None:
    svg = figures.histogram(
        tokens(),
        "When does it begin?",
        "Source: test",
        ["1880", "1890", "undated"],
        [3, 5, 40],
        {"undated": tokens()["noplace-fill"]},
    )
    root = ET.fromstring(svg)
    titles = [el.text for el in root.iter("{http://www.w3.org/2000/svg}title")]
    assert "When does it begin?" in titles
    assert "undated: 40" in titles


def test_collection_figures_from_minimal_profile() -> None:
    eda = {
        "records_per_provider": {"Graz Museum": 315},
        "decades": {"Graz Museum": {"1880": 157, "1890": 80, "1900": 52, "undated": 0}},
        "presence": {
            "Graz Museum": {
                "place": 315,
                "date": 315,
                "dateMin": 315,
                "creator": 315,
                "description": 315,
                "subject": 315,
            }
        },
        "place_values": {"Graz Museum": {"spatial|settlement": 315}},
    }
    figs = figures.collection_figures(tokens(), eda, "Graz Museum", "S0")
    assert set(figs) == {"time.svg", "completeness.svg", "places.svg"}
    for svg in figs.values():
        ET.fromstring(svg)
