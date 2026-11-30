"""Checks of network/build_vault.py on the network built from the fixtures of test_build.py."""

import re
from pathlib import Path

from build import build
from build_vault import ACKNOWLEDGEMENT, MARKER, build_vault

FX = Path(__file__).parent / "fixtures"


def test_vault_notes_are_valid_deterministic_and_attributed(tmp_path: Path) -> None:
    build(
        tmp_path / "network",
        graz_dir=FX / "graz-museum" / "records",
        open_dir=FX / "open",
    )
    texts = []
    for name in ("a", "b"):
        build_vault(tmp_path / "network", tmp_path / name)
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
