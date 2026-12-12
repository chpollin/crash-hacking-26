"""Check a blank CRASH kit without opening, writing or scoring any responses."""

import argparse
import hashlib
from itertools import combinations, permutations
from pathlib import Path

from pypdf import PdfReader

# ReportLab invariant output, independently reproduced from the frozen instrument.
# Bind clickable areas, field names, tooltips and scoring text to the same revision.
FROZEN = {
    "guide.pdf": "9132a44dd5efa5200866d528c6ec274681d5bc000a546ee190ed3bc9973a6976",
    "key.pdf": "21872fc079f2059a3d65f9eb2d5737cfee60a96ae3f2403d636ca97f3af81e9d",
    "sheet.pdf": "5e745d1d0c4cce79a5c816ed642e4b1e479361a65606cc73bb825b509a8eb5b2",
}


def check(directory: Path):
    guide = PdfReader(directory / "guide.pdf")
    page = guide.pages[1]
    links = [ref.get_object()["/A"]["/URI"] for ref in page["/Annots"]]
    cases = {"Kulm": "kulm", "Marseille": "letter", "Basel": "print"}
    layouts = {"A / Feld": "field", "B / Ebene": "layer"}
    expected = []
    labels = []
    for first, second in permutations(cases, 2):
        for a, b in permutations(layouts, 2):
            for case, layout in ((first, a), (second, b)):
                labels.extend((case, layout))
                expected.append(
                    f"http://127.0.0.1:8786/?view={layouts[layout]}&record={cases[case]}"
                    "&layers=Catalogue,Interpretation,Enrichment"
                )
    shown = [
        v.strip()
        for v in page.extract_text().splitlines()
        if v.strip() in cases or v.strip() in layouts
    ]
    if shown != labels or links != expected:
        raise ValueError("Printed assignment or link differs from the frozen schedule")
    sheet = PdfReader(directory / "sheet.pdf")
    names = set()
    for pg in sheet.pages:
        boxes = []
        for ref in pg.get("/Annots", []):
            field = ref.get_object()
            if field.get("/V") or field["/T"] in names:
                raise ValueError("Expected distinct empty fields")
            names.add(field["/T"])
            x, y, r, t = field["/Rect"]
            if not (
                0 <= x < r <= pg.mediabox.width and 0 <= y < t <= pg.mediabox.height
            ):
                raise ValueError("Field outside page")
            boxes.append((x, y, r, t))
        for (x, y, r, t), (a, b, c, d) in combinations(boxes, 2):
            if max(x, a) < min(r, c) and max(y, b) < min(t, d):
                raise ValueError("Overlapping fields")
    if (
        len(names) != 152
        or len(sheet.pages) != 9
        or len(guide.pages) != 3
        or len(PdfReader(directory / "key.pdf").pages) != 3
    ):
        raise ValueError("Incomplete frozen reader kit")
    for name, expected_digest in FROZEN.items():
        if (
            hashlib.sha256((directory / name).read_bytes()).hexdigest()
            != expected_digest
        ):
            raise ValueError(f"{name} differs from the frozen blank kit")
    print(len(links), "assignment links and", len(names), "blank fields checked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    check(parser.parse_args().directory)
