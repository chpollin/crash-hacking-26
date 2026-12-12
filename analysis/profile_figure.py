"""Reproduce the two internal December chapter 4 SVGs from date_selection JSON."""

import argparse
import json
from pathlib import Path

INK, MUTED = "#162f42", "#465f70"
FEATURES = {
    "medium:IMAGE": "Image record",
    "year": "Four-digit year",
    "vocabulary:GeoNames": "GeoNames URI",
    "multiple_fields": "Multiple date fields",
    "spatial_label": "Spatial label",
}
DIGEST = "22dd20b1ed81c4b3c6376ce710f48d7bcedd6e0efd75e64b9cdbdd55e2932f4c"


def render(report, mobile):
    groups = ("all", "selected")
    totals = [report["totals"][g] for g in groups]
    sizes = [
        (t["records"], len(report["providers"][g]))
        for t, g in zip(totals, groups, strict=True)
    ]
    if report["sha256"] != DIGEST or sizes != [(2662452, 178), (770282, 36)]:
        raise ValueError("Expected the frozen 8 December export and S3 selection")
    width, height = (390, 660) if mobile else (960, 444)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Kulturpool records in the export and the open subset</title>',
        '<desc id="desc">Shares rise for images and fall for spatial labels, multiple date fields and GeoNames links. The year match rate changes by less than a quarter of a percentage point.</desc>',
    ]

    def rect(x, y, w, h, color):
        lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')

    def text(
        x,
        y,
        value,
        size,
        color=INK,
        weight=400,
        anchor="start",
        font="Arial, sans-serif",
    ):
        lines.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}" font-family="{font}">{value}</text>'
        )

    rect(0, 0, width, height, "white")
    rect(0, 0, width, 3, INK)
    text(
        14,
        27 if mobile else 30,
        "KULTURPOOL    /    8 DEC 2026",
        12 if mobile else 15,
        MUTED,
        700,
    )
    text(
        14,
        56 if mobile else 69,
        "What selection changes",
        26 if mobile else 35,
        INK,
        700,
        "start",
        "Georgia, serif",
    )
    for i, (n, providers) in enumerate(sizes):
        label = ("Export", "Open")[i]
        if mobile:
            text(14, 86 + 24 * i, label, 15, INK, 700)
            text(
                376,
                86 + 24 * i,
                f"{n:,} records  /  {providers} provider labels",
                14,
                MUTED,
                400,
                "end",
            )
        else:
            text(504 + 242 * i, 35, f"{n:,}", 26, INK, 700)
            text(
                504 + 242 * i, 66, f"{label}  /  {providers} provider labels", 16, MUTED
            )
    if mobile:
        text(14, 145, "Share of records", 14, MUTED, 700)
        text(376, 145, "Export → Open", 14, MUTED, 700, "end")
    else:
        rect(0, 89, 960, 42, "#edf2f2")
        for x, label in [
            (14, "Record feature"),
            (320, "Export"),
            (435, "Open"),
            (473, "Change in percentage points"),
        ]:
            text(x, 116, label, 18, INK, 700, "end" if x in (320, 435) else "start")
    zero, step = (126, 73) if mobile else (619, 110)
    ticks = [zero + step * i for i in (-1, 0, 1, 2)]
    for i, (metric, label) in enumerate(FEATURES.items()):
        a, b = [t[metric] * 100 / t["records"] for t in totals]
        delta = b - a
        color = "#006c68" if delta > 0 else "#a74221"
        if mobile:
            y = 181 + 93 * i
            rect(14, y - 24, 362, 1, "#ced8da")
            text(14, y, label, 16, INK, 700)
            text(376, y, f"{a:.2f}% → {b:.2f}%", 15, INK, 400, "end")
        else:
            y = 182 + 47 * i
            rect(0, y + 16, 960, 1, "#ced8da")
            text(14, y, label, 20)
            text(320, y, f"{a:.2f}%", 20, MUTED, 400, "end")
            text(435, y, f"{b:.2f}%", 20, INK, 700, "end")
        for x in ticks:
            rect(
                x,
                y + 17 if mobile else y - 30,
                1.6 if x == zero else 1,
                34 if mobile else 47,
                INK if x == zero else "#dde5e6",
            )
        length = abs(delta) * (step / 10)
        rect(
            zero if delta > 0 else zero - length,
            y + 27 if mobile else y - 14,
            length,
            14,
            color,
        )
        text(
            width - (14 if mobile else 11),
            y + 40 if mobile else y - 1,
            f"{delta:+.2f}".replace("-", "\u2212"),
            16 if mobile else 20,
            color,
            700,
            "end",
        )
    for x, label in zip(ticks, ("\u221210", "0", "+10", "+20"), strict=True):
        text(
            x, 621 if mobile else 411, label, 13 if mobile else 16, MUTED, 400, "middle"
        )
    if mobile:
        text(
            14,
            647,
            "Open minus export in percentage points, before rounding.",
            13,
            MUTED,
        )
    else:
        text(
            14,
            436,
            "Open minus export, calculated before rounding. Each row uses all records in its respective population.",
            16,
            MUTED,
        )
    return "\n".join([*lines, "</svg>", ""]).encode()


def reproduce(report, reference, out):
    files = {}
    for mobile in (False, True):
        name = "december-profile-mobile.svg" if mobile else "december-profile.svg"
        svg = render(report, mobile)
        if svg != (reference / name).read_bytes().replace(b"\r\n", b"\n"):
            raise ValueError(f"{name} differs from the frozen figure")
        files[name] = svg
    out.mkdir(parents=True, exist_ok=False)
    for name, svg in files.items():
        (out / name).write_bytes(svg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    reproduce(
        json.loads(args.report.read_text(encoding="utf-8-sig")),
        args.reference,
        args.out,
    )
