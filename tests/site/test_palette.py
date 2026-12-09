"""Contrast and colour-vision separation of the origin palette in site/shared/tokens.css
(site/DESIGN.md › Colour semantics): WCAG contrast on the ground and the smallest pairwise
CIEDE2000 under normal vision and Machado 2009 protan, deutan and tritan simulation at severity 1.
Fails when a token change makes two origins hard to tell apart."""

from __future__ import annotations

import itertools
import math
import re
from pathlib import Path

TOKENS = Path(__file__).resolve().parents[2] / "site" / "shared" / "tokens.css"
MIN_DE = 13.0  # smallest pairwise CIEDE2000 accepted in every vision mode

M = {
    "protan": [
        [0.152286, 1.052583, -0.204868],
        [0.114503, 0.786281, 0.099216],
        [-0.003882, -0.048116, 1.051998],
    ],
    "deutan": [
        [0.367322, 0.860646, -0.227968],
        [0.280085, 0.672501, 0.047413],
        [-0.011820, 0.042940, 0.968881],
    ],
    "tritan": [
        [1.255528, -0.076749, -0.178779],
        [-0.078411, 0.930809, 0.147602],
        [0.004733, 0.691367, 0.303900],
    ],
}


def lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(h):
    h = h.lstrip("#")
    return [int(h[i : i + 2], 16) for i in (0, 2, 4)]


def lum(h):
    r, g, b = [lin(x) for x in rgb(h)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = sorted([lum(a), lum(b)], reverse=True)
    return (x + 0.05) / (y + 0.05)


def lab_from_lin(r, g, b):
    X = 0.4124 * r + 0.3576 * g + 0.1805 * b
    Y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    Z = 0.0193 * r + 0.1192 * g + 0.9505 * b

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(X / 0.95047), f(Y), f(Z / 1.08883)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def sim(h, kind):
    v = [lin(x) for x in rgb(h)]
    if kind == "normal":
        return v
    m = M[kind]
    return [max(0, min(1, sum(m[i][j] * v[j] for j in range(3)))) for i in range(3)]


def de2000(l1, l2):
    L1, a1, b1 = l1
    L2, a2, b2 = l2
    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb**7 / (Cb**7 + 25**7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dL = L2 - L1
    dC = C2p - C1p
    dh = h2p - h1p
    if C1p * C2p == 0:
        dh = 0
    elif dh > 180:
        dh -= 360
    elif dh < -180:
        dh += 360
    dH = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dh / 2))
    Lb = (L1 + L2) / 2
    Cbp = (C1p + C2p) / 2
    if C1p * C2p == 0:
        hb = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hb = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hb = (h1p + h2p + 360) / 2
    else:
        hb = (h1p + h2p - 360) / 2
    T = (
        1
        - 0.17 * math.cos(math.radians(hb - 30))
        + 0.24 * math.cos(math.radians(2 * hb))
        + 0.32 * math.cos(math.radians(3 * hb + 6))
        - 0.20 * math.cos(math.radians(4 * hb - 63))
    )
    dth = 30 * math.exp(-(((hb - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cbp**7 / (Cbp**7 + 25**7))
    Sl = 1 + 0.015 * (Lb - 50) ** 2 / math.sqrt(20 + (Lb - 50) ** 2)
    Sc = 1 + 0.045 * Cbp
    Sh = 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(2 * dth)) * Rc
    return math.sqrt(
        (dL / Sl) ** 2 + (dC / Sc) ** 2 + (dH / Sh) ** 2 + Rt * (dC / Sc) * (dH / Sh)
    )


def tokens() -> dict[str, str]:
    css = re.sub(r"/\*.*?\*/", "", TOKENS.read_text(encoding="utf-8"), flags=re.DOTALL)
    raw = {k: v.strip() for k, v in re.findall(r"--([a-z0-9-]+):\s*([^;]+);", css)}
    return {k: raw[v[6:-1]] if v.startswith("var(--") else v for k, v in raw.items()}


def min_de(pal: list[str]) -> dict[str, float]:
    out = {}
    for kind in ("normal", "protan", "deutan", "tritan"):
        labs = [lab_from_lin(*sim(h, kind)) for h in pal]
        out[kind] = min(de2000(a, b) for a, b in itertools.combinations(labs, 2))
    return out


def test_light_origins_are_distinct_and_visible() -> None:
    t = tokens()
    pal = [t["inst"], t["auth"], t["rule"], t["llm"], t["noplace-line"]]
    assert all(v >= MIN_DE for v in min_de(pal).values()), min_de(pal)
    for k in ("inst", "auth", "llm", "noplace-line"):
        assert contrast(t[k], t["ground"]) >= 3.0, k
    # --rule stays below 3:1 by decision; it never stands without its shape cue.
    assert contrast(t["rule"], t["ground"]) >= 2.5


def test_dark_origins_are_distinct_and_visible() -> None:
    t = tokens()
    pal = [t[f"dark-{k}"] for k in ("inst", "auth", "rule", "llm", "noplace-line")]
    assert all(v >= MIN_DE for v in min_de(pal).values()), min_de(pal)
    assert all(contrast(h, t["dark-ground"]) >= 4.5 for h in pal)


def test_licence_steps_are_distinct() -> None:
    t = tokens()
    pal = [t["lic-open"], t["lic-by"], t["lic-nc"]]
    assert all(v >= MIN_DE for v in min_de(pal).values()), min_de(pal)
    assert (
        contrast(t["lic-open"], t["ground"])
        > contrast(t["lic-by"], t["ground"])
        > contrast(t["lic-nc"], t["ground"])
    )


def test_provenance_hatching_stays_visible_on_both_grounds() -> None:
    # site/DESIGN.md#provenance-view: normalised is --rule hatching on --inst, a rule proposal
    # the same hatching on white; both pairs keep the stripes visible.
    t = tokens()
    assert contrast(t["rule"], t["inst"]) >= 3.0
    assert contrast(t["rule"], t["ground"]) >= 2.5
    assert contrast(t["noplace-line"], t["noplace-fill"]) >= 1.8


def test_provenance_state_solids_form_a_greyscale_ladder() -> None:
    # site/DESIGN.md#provenance-view: the solid fills of the seven states (supplied ink, LLM,
    # stated none, no field on the ground) stay apart by lightness alone, as in a greyscale print;
    # the frame that marks a collection reaches 3:1 on the ground.
    raw = tokens()
    t = {k: raw[v[6:-1]] if v.startswith("var(--") else v for k, v in raw.items()}
    ladder = [t["state-supplied"], t["state-llm"], t["state-absent"], t["ground"]]
    lums = [lum(h) for h in ladder]
    assert lums == sorted(lums), lums
    for darker, lighter in itertools.pairwise(ladder):
        assert contrast(darker, lighter) >= 1.6, (darker, lighter)
    assert contrast(t["state-frame"], t["ground"]) >= 3.0
