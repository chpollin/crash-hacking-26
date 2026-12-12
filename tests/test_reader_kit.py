"""Exercise the frozen instrument only. No participant responses are needed."""

import shutil

import pytest

pytest.importorskip("pypdf")
pytest.importorskip("reportlab")

from analysis.check_reader_kit import check
from analysis.reader_study import build


def test_frozen_kit(tmp_path):
    build(tmp_path)
    check(tmp_path)


@pytest.mark.parametrize("file", ["guide", "sheet", "key"])
def test_changed_kit_is_rejected(tmp_path, file):
    from pypdf import PdfWriter
    from pypdf.generic import NameObject

    source = tmp_path / "source"
    build(source)
    for path in source.glob("*.pdf"):
        shutil.copyfile(path, tmp_path / path.name)
    target = tmp_path / f"{file}.pdf"
    if file == "key":
        shutil.copyfile(source / "guide.pdf", target)
    else:
        pdf = PdfWriter(clone_from=source / target.name)
        fields = [ref.get_object() for ref in pdf.pages[1]["/Annots"]]
        if file == "guide":
            a, b = fields[:2]
            key = NameObject("/Rect")
        else:
            a, b = [v for v in fields if v["/T"] in ("p2_score0", "p2_score1")]
            key = NameObject("/T")
        a[key], b[key] = b[key], a[key]
        pdf.write(target)
    with pytest.raises(ValueError, match=file):
        check(tmp_path)
