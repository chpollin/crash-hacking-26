"""Checks of network/build_vault.py on the network built from the fixtures of test_build.py."""

import json
import re
from pathlib import Path

from build import build
from build_vault import ACKNOWLEDGEMENT, MARKER, _records, build_vault

FX = Path(__file__).parent / "fixtures"


def test_vault_notes_are_valid_deterministic_and_attributed(tmp_path: Path) -> None:
    build(
        tmp_path / "network",
        graz_dir=FX / "graz-museum" / "records",
        open_dir=FX / "open",
    )
    texts = []
    for name in ("a", "b"):
        build_vault(tmp_path / "network", tmp_path / name, tmp_path / "none")
        texts.append(
            {
                p.relative_to(tmp_path / name): p.read_text(encoding="utf-8")
                for p in (tmp_path / name).rglob("*.md")
            }
        )
    assert texts[0] == texts[1]
    notes = texts[0]
    assert {p.parts[0] for p in notes if len(p.parts) > 1} == {
        "places",
        "persons",
        "themes",
        "periods",
        "collections",
    }
    assert all(not re.search(r'[\:*?"<>|]', p.name) for p in notes)
    assert len({str(p).lower() for p in notes}) == len(notes)
    home = notes[Path("HOME.md")]
    assert ACKNOWLEDGEMENT in home and "Kulturpool" in home
    for path, text in notes.items():
        assert MARKER in text
        assert "previewImage" not in text and "static.kulturpool.at" not in text
        if path.parts[0] == "collections" and "MOC" not in path.name:
            assert "Kulturpool" in text and "Holding institution" in text
    tummelplatz = next(t for p, t in notes.items() if p.name == "Tummelplatz (Graz).md")
    assert (
        "| Claim | Source record | Source field | Verbatim | Origin | Status | Human verified |"
        in tummelplatz
    )
    assert "human-verified: false" in tummelplatz


def test_vault_from_merged_graph_cites_values_and_embeds_figures(
    tmp_path: Path,
) -> None:
    """Built from the merged mode, notes carry the values the graph lacks and embed the data operator's figures."""
    build(tmp_path / "network", graph=[FX / "graph-mini"], source=FX / "S-graph.jsonl")
    figures = tmp_path / "figures"
    (figures / "collections" / "albertina").mkdir(parents=True)
    (figures / "01-place-and-date.svg").write_text("<svg/>", encoding="utf-8")
    (figures / "03-vocabularies.svg").write_text("<svg/>", encoding="utf-8")
    (figures / "collections" / "albertina" / "time.svg").write_text(
        "<svg/>", encoding="utf-8"
    )
    index = {
        "overview": [
            {
                "file": "01-place-and-date.svg",
                "title": "Place and date?",
                "caption": "Kulturpool.",
            },
            {"file": "03-vocabularies.svg", "title": "Not on HOME", "caption": "x"},
        ],
        "collections": {
            "kp:collection/albertina": [
                {
                    "file": "collections/albertina/time.svg",
                    "title": "When?",
                    "caption": "Albertina in Kulturpool.",
                },
                {
                    "file": "collections/albertina/places.svg",
                    "title": "Where?",
                    "caption": "x",
                },
            ]
        },
    }
    (figures / "index.json").write_text(json.dumps(index), encoding="utf-8")
    result = build_vault(tmp_path / "network", tmp_path / "vault", figures)
    vault = tmp_path / "vault"
    assert result["figures"]["overview"] == 1 and result["figures"]["collections"] == 1
    assert any(m.endswith("places.svg") for m in result["figures"]["missing"])
    assert (vault / "figures" / "collections" / "albertina" / "time.svg").exists()
    home = (vault / "HOME.md").read_text(encoding="utf-8")
    assert "![[figures/01-place-and-date.svg]]" in home and "Place and date?" in home
    assert "03-vocabularies" not in home
    albertina = (vault / "collections" / "Albertina.md").read_text(encoding="utf-8")
    assert (
        "![[figures/collections/albertina/time.svg]]" in albertina
        and "When?" in albertina
    )
    records = list(_records(tmp_path / "network"))
    cited = [st for r in records for st in r["kp:statements"] if "@id" not in st]
    assert cited and {st["kp:sourceField"] for st in cited} >= {
        "subject",
        "kp:timeSpan",
    }


def test_collection_figures_match_by_graph_id_or_harvest_slug() -> None:
    from build_vault import Note, collection_figures

    ooe = [{"file": "a", "provider": "OÖ Landes-Kultur GmbH"}]
    albertina = [{"file": "b"}]
    per = {
        "kp:collection/o-landes-kultur-gmbh": ooe,
        "kp:collection/albertina": albertina,
    }
    note = Note(
        "kp:collection/ooe-landes-kultur-gmbh", "collection", "OÖ Landes-Kultur GmbH"
    )
    assert collection_figures(per, note) == ooe  # provider name
    assert collection_figures(
        {"kp:collection/o-landes-kultur-gmbh": [{"file": "a"}]}, note
    ) == [{"file": "a"}]  # harvest slug of the name
    assert (
        collection_figures(
            per, Note("kp:collection/albertina", "collection", "Albertina")
        )
        == albertina
    )
