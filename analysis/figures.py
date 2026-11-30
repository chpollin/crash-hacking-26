# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Render the data figures of the project as SVG, one figure per question, in the cube's design tokens.

Reads the analysis outputs of a sample stage (data/analysis/eda_<stage>.json from analysis/eda.py and
data/analysis/detail_<stage>.json from analysis/time_place_detail.py) and the colour tokens of the site
(site/shared/tokens.css). Writes:
- the curated holding figures into --out (default knowledge/figures/), versioned and linked from knowledge/data.md;
- three figures per collection (time, completeness, places) into --out/collections/<slug>/;
- --out/index.json, the interface network/build_vault.py reads (agreed with network, FIGURES-01):
  {"overview": [{"file", "title", "caption", "source"}],
   "collections": {"kp:collection/<slug>": [{"file", "title", "caption", "provider"}]}}, paths relative to --out;
  network matches by "provider", the dataProvider name.

Design decisions:
- Hand-written SVG instead of a plotting library: the figures use the site's tokens exactly, the text stays text
  (Inter, then system fonts), and every mark carries a <title> that browsers and Obsidian show on hover.
  Interactive filters are out of scope for figures embedded in Markdown.
- Colour values are read from the site's tokens.css at run time, so the tokens file stays their only source.
- Colours follow plan.md, Decisions, Colours (supersedes the grey FIGURES-02 scheme). Origin is encoded by hue
  from the site tokens, as in the cube: institution in ink, authority in blue (--auth), rule as aqua hatching
  (--rule), open for LLM as an empty box with a dashed orange outline (--llm), no place in the light no-place fill
  with its outline. Licence classes are steps of one green (--lic-open, --lic-by, --lic-nc, and a lighter
  ND / NoC-NC step derived from --lic-nc until the tokens declare --lic-nd); records whose image the site does not
  show are an empty box with a muted outline. Quantities and ordered classes (completeness, place-and-date
  quadrants, granularity, interval width, decades, heatmap cells) use one violet ramp (qty-min to qty-max from the
  tokens, else the plan's values), finest or largest darkest; placeholders and missing values stay light grey.
- FIGURES-02 layout approved by the human operator: no explanation or source line inside the image (they stand in
  <desc> and in index.json as caption and source), one compact legend in stack order with short terms, composition
  figures as 100 % bars with the absolute n at the bar end.
- --slides DIR also writes German, untitled 1920x1080 JPG versions for slides, rendered through headless Edge and
  converted with Pillow (the one exception to the standard library, only for --slides).

Script pipeline regime (standard library only). Usage:
    python analysis/figures.py [--stage S3] [--out knowledge/figures]
"""

import argparse
import json
import math
import re
import sys
from datetime import UTC, datetime
from html import escape
from pathlib import Path

# the site keeps its tokens in site/shared/ (earlier site/css/); the first file that exists is read
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TOKEN_FILES = (Path("site/shared/tokens.css"), Path("site/css/tokens.css"))
WIDTH = 760
LABEL_W = 230
ROW = 18
FONT = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif"
TOP_PROVIDERS = 25
FIELDS = (
    ("place", "place"),
    ("place_authority", "place with URI"),
    ("date", "date"),
    ("dateMin", "derived span"),
    ("creator", "creator"),
    ("description", "description"),
    ("subject", "subject"),
)
VOCABS = ("GND", "GeoNames", "AAT", "ULAN", "Iconclass", "Wikidata", "VIAF", "ARCHE")
WIDTHS = ("day", "≤1 y", "2-10 y", "11-50 y", "51-100 y", "101-500 y", ">500 y")
UNPLACEABLE = frozenset({"OÖ Landes-Kultur GmbH"})
OPEN_FOR_LLM = "url(#llmopen)"
# a rule placement: aqua hatching, the hatched form the cube uses for rule origin (plan.md, Decisions, Colours)
RULE_HATCH = "url(#rulehatch)"
# records whose image the site does not show: an empty box with a muted outline (pattern id kept from the earlier
# "other rights" class so that every figure's <defs> stays unchanged)
NOT_SHOWN = "url(#otherrights)"
YEAR_RANGE = re.compile(r"^\d{3,4}\s*-\s*\d{3,4}$")
LICENCE_KEYS = ("OPEN", "CC BY", "CC BY-NC", "ND / NoC-NC", "not shown")  # eda.LICENCES
GRANULARITY = (
    "address",
    "street",
    "building",
    "district",
    "settlement",
    "region",
    "country",
)


LANG = {"code": "en"}
DE = {
    "place and date": "Ort und Datum",
    "only a date": "nur Datum",
    "only a place": "nur Ort",
    "neither": "weder noch",
    "Institution": "Institution",
    "Authority": "Normdatei",
    "Rule": "Regel",
    "LLM": "LLM",
    "Open for LLM": "offen für LLM",
    "No place": "ohne Ort",
    "not placeable": "nicht verortbar",
    "OPEN": "OPEN",
    "bce": "v. Chr.",
    "year-open-range": "offene Spanne",
    "year-range-abbreviated": "Kurzspanne",
    "decade": "Jahrzehnt",
    "ND / NoC-NC": "ND / NoC-NC",
    "not shown": "nicht gezeigt",
    "CC BY": "CC BY",
    "CC BY-NC": "CC BY-NC",
    "place": "Ort",
    "place with URI": "Ort mit URI",
    "date": "Datum",
    "derived span": "abgeleitete Spanne",
    "creator": "Urheber",
    "description": "Beschreibung",
    "subject": "Schlagwort",
    "day": "Tag",
    "≤1 y": "≤1 J",
    "2-10 y": "2-10 J",
    "11-50 y": "11-50 J",
    "51-100 y": "51-100 J",
    "101-500 y": "101-500 J",
    ">500 y": ">500 J",
    "undated": "undatiert",
    "address": "Adresse",
    "street": "Straße",
    "building": "Gebäude",
    "district": "Bezirk",
    "settlement": "Ort",
    "region": "Region",
    "country": "Land",
    "placeholder": "Platzhalter",
    "date pattern": "Datumsmuster",
    "no date or unparsed": "kein Datum",
    "place label": "Ortsangabe",
    "placeholder, no place": "Platzhalter",
    "in one record": "in einem Datensatz",
    "in 2+ records": "in 2+ Datensätzen",
    "across collections": "sammlungsübergreifend",
    "fields carried": "vorhandene Felder",
    "routes to a date (overlapping)": "Wege zu einem Datum (überlappend)",
    "title": "Titel",
    "isPartOf": "Teil von",
    "identifier": "Inventarnr.",
    "year in title": "Jahr im Titel",
    "year in description": "Jahr in Beschreibung",
    "creator life dates": "Lebensdaten Urheber",
    "creator authority id": "Urheber mit Normdaten",
    "dated siblings": "datierte Serie",
    "inventory no. year": "Jahr in Inventarnr.",
    "any route but inv. no.": "ohne Inv.",
    "date not derived": "nicht abgeleitet",
    "no date": "ohne Datum",
    "contributor": "Mitwirkende",
    "spatial": "Ort (spatial)",
    "publisher": "Verlag",
    "year": "Jahr",
    "year-range": "Jahresspanne",
    "iso-day": "ISO-Tag",
    "approximate-year": "um Jahr",
    "text-with-year": "Text mit Jahr",
    "day-german": "Tag (TT.MM.JJJJ)",
    "after-before": "vor / nach",
    "bracketed-year-range": "[Spanne]",
    "century-part": "Teil eines Jh.",
    "approximate-range": "um Spanne",
    "century": "Jahrhundert",
    "iso-month": "ISO-Monat",
    "bracketed-year": "[Jahr]",
    "year-with-note": "Jahr mit Notiz",
    "period-name": "Epochenname",
    "empty": "leer",
    "month-german": "Monat (MM.JJJJ)",
    "month-name": "Monatsname",
    "century-range": "Jh.-Spanne",
    "uncertain-year": "Jahr?",
    "other": "sonstige",
}


NARROW = frozenset("iljtfrI.,:;'|![]() ")
WIDE = frozenset("mwMW%")


def text_width(text: str, size: float) -> float:
    """Approximate width of a sans-serif label, so legend gaps stay even for narrow words such as Institution."""
    em = sum(
        0.28
        if c in NARROW
        else 0.85
        if c in WIDE
        else 0.66
        if c.isupper() or c.isdigit()
        else 0.54
        for c in text
    )
    return em * size


def L(text: str) -> str:
    """Translate a label for the German slide versions; provider names and numbers pass unchanged."""
    return DE.get(text, text) if LANG["code"] == "de" else text


def load_tokens(path: Path) -> dict[str, str]:
    # comments may quote a token ("--noplace-line: ..."), so they go before the declarations are read
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    tokens = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;", text))
    missing = {
        "ground",
        "ink",
        "muted",
        "faint",
        "hairline",
        "llm",
        "noplace-fill",
        "noplace-line",
        "heat-min",
        "heat-max",
        "auth",
        "rule",
        "lic-open",
        "lic-by",
        "lic-nc",
    } - tokens.keys()
    if missing:
        sys.exit(
            f"{path} lacks tokens {sorted(missing)}; the figures read their colours from the site tokens"
        )
    # the ND / NoC-NC licence class needs a fourth, lightest green step; the site has no token for it yet, so the
    # figures halve lic-nc towards the ground until tokens.css declares --lic-nd
    tokens.setdefault("lic-nd", mix(tokens["lic-nc"], tokens["ground"], 0.5))
    return tokens


def mix(a: str, b: str, t: float) -> str:
    """Point t in [0, 1] between two hex colours (sRGB interpolation)."""
    ca = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(
        f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb, strict=True)
    )


# plan.md, Colours, fixes the violet for figures; the site keeps its own matrix ramp (heat-min/heat-max), so the
# figures read qty-min/qty-max from the tokens if cube adds them and fall back to the plan's values
QTY_MIN, QTY_MAX = "#e6e2fb", "#3b2fa0"


def ramp(tokens: dict[str, str], t: float) -> str:
    """Point t in [0, 1] on the violet quantity ramp, light to dark (sRGB interpolation)."""
    return mix(tokens.get("qty-min", QTY_MIN), tokens.get("qty-max", QTY_MAX), t)


def violet(tokens: dict[str, str]) -> str:
    """The base violet for single-series bars, about #6250d6 on the ramp."""
    return ramp(tokens, 0.62)


def ordered_step(tokens: dict[str, str], i: int, n: int) -> str:
    """Step i of n ordered classes, finest darkest; the first step keeps a wider gap so day and year stay apart."""
    return ramp(tokens, 1.0 if i == 0 else 0.8 - (i - 1) / max(n - 2, 1) * 0.68)


def text_on(tokens: dict[str, str], t: float) -> str:
    return tokens["ground"] if t > 0.55 else tokens["ink"]


def slug(name: str) -> str:
    """The collection slug of the graph (kp:collection/<slug>), taken from the pipeline's own slugify so the
    figure index and the graph cannot drift apart; it expands umlauts ("OÖ" -> "ooe")."""
    from pipeline._common import slugify

    return slugify(name)


SHORT_NAMES = {
    "Kunstsammlungen der Akademie der bildenden Künste Wien": "Akademie der bildenden Künste",
    "MAK - Museum für angewandte Kunst, Wien": "MAK Wien",
    "MAK - Museum für angewandte Kunst": "MAK Wien",
    "Sigmund Freud Museum, Dokumentarchiv": "Sigmund Freud Museum",
    "Museum der Moderne Salzburg": "Museum der Moderne Salzburg",
    "Österreichische Nationalbibliothek": "Nationalbibliothek",
    "Österreichische Galerie Belvedere": "Belvedere",
    "Wienbibliothek im Rathaus": "Wienbibliothek",
    "Jüdisches Museum der Stadt Wien GmbH": "Jüdisches Museum Wien",
    "WIFAR - Wiener Filmarchiv der Arbeiterbewegung": "WIFAR Filmarchiv",
    "Künstlerhaus-Archiv, Wien": "Künstlerhaus-Archiv",
}


def short(name: str, n: int = 34) -> str:
    name = SHORT_NAMES.get(name, name)
    return name if len(name) <= n else name[: n - 1] + "…"


def fmt(n: float) -> str:
    return f"{n:,.0f}"


class Svg:
    """A minimal SVG canvas with the shared header, title, source line and hatch pattern."""

    def __init__(
        self,
        tokens: dict[str, str],
        title: str,
        source: str,
        height: int,
        width: int = WIDTH,
    ) -> None:
        self.t = tokens
        self.w = width
        self.h = height
        self.parts: list[str] = []
        self.title = title
        self.source = source
        self.notes: list[str] = []

    def text(
        self,
        x: float,
        y: float,
        s: str,
        size: int = 11,
        fill: str | None = None,
        anchor: str = "start",
        weight: int = 400,
    ) -> None:
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{fill or self.t["ink"]}" text-anchor="{anchor}">{escape(L(s))}</text>'
        )

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill: str,
        tip: str = "",
        stroke: str = "",
        rx: float = 0,
    ) -> None:
        if w <= 0 or h <= 0:
            return
        st = f' stroke="{stroke}" stroke-width="1"' if stroke else ""
        if fill == OPEN_FOR_LLM:
            st = f' stroke="{self.t["llm"]}" stroke-width="1.2" stroke-dasharray="3 2"'
        elif fill == NOT_SHOWN:
            st = f' stroke="{self.t["muted"]}" stroke-width="1"'
        elif fill == RULE_HATCH:
            st = f' stroke="{self.t["rule"]}" stroke-width="1"'
        elif fill in (self.t["lic-nc"], self.t["lic-nd"]):
            st = f' stroke="{self.t["lic-by"]}" stroke-width="1"'
        title = f"<title>{escape(tip)}</title>" if tip else ""
        self.parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}"{st}>{title}</rect>'
        )

    def line(
        self, x1: float, y1: float, x2: float, y2: float, stroke: str | None = None
    ) -> None:
        self.parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke or self.t["hairline"]}" stroke-width="1"/>'
        )

    def legend(self, x: float, y: float, items: list[tuple[str, str]]) -> float:
        """Draw swatch-label pairs in one row; return the y below the legend."""
        cx = x
        for fill, label in items:
            stroke = (
                self.t["noplace-line"]
                if fill in (self.t["noplace-fill"], "url(#hatch)", self.t["ground"])
                else ""
            )
            self.rect(cx, y - 9, 10, 10, fill, stroke=stroke, rx=2)
            self.text(cx + 13, y, label, 11, self.t["muted"])
            cx += 13 + text_width(L(label), 11) + 14
        return y + 12

    def render(self) -> str:
        t = self.t
        head = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
            f'font-family="{FONT}" role="img" aria-label="{escape(self.title)}">'
            f'<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<rect width="6" height="6" fill="{t["ground"]}"/><line x1="0" y1="0" x2="0" y2="6" stroke="{t["noplace-line"]}" stroke-width="2"/></pattern>'
            f'<pattern id="llmopen" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="4" fill="{t["ground"]}"/></pattern>'
            f'<pattern id="otherrights" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="4" fill="{t["ground"]}"/></pattern>'
            f'<pattern id="rulehatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<rect width="6" height="6" fill="{t["ground"]}"/><line x1="0" y1="0" x2="0" y2="6" stroke="{t["rule"]}" stroke-width="2.5"/></pattern></defs>'
            f'<rect width="100%" height="100%" fill="{t["ground"]}"/><title>{escape(self.title)}</title>'
            f"<desc>{escape(' '.join([*self.notes, self.source]))}</desc>"
        )
        title = (
            ""
            if LANG["code"] == "de"
            else f'<text x="16" y="26" font-size="15" font-weight="600" fill="{t["ink"]}">{escape(self.title)}</text>'
        )
        return head + title + "".join(self.parts) + "</svg>\n"


def heatmap(
    tokens: dict[str, str],
    title: str,
    source: str,
    rows: list[str],
    cols: list[str],
    values: list[list[float]],
    unit: str,
    log: bool = False,
    groups: list[tuple[str, int]] | None = None,
    note: str = "",
) -> str:
    """Rows by columns of shares (0-100) or counts (log scale), every cell labelled and titled.

    Column labels that do not fit their cell are set at an angle; `groups` names runs of columns above them."""
    keep = [j for j in range(len(cols)) if any(row[j] for row in values)] or list(
        range(len(cols))
    )
    if groups:
        owner = [label for label, span in groups for _ in range(span)]
        runs: list[tuple[str, int]] = []
        for j in keep:
            if runs and runs[-1][0] == owner[j]:
                runs[-1] = (owner[j], runs[-1][1] + 1)
            else:
                runs.append((owner[j], 1))
        groups = runs
    cols = [cols[j] for j in keep]
    values = [[row[j] for j in keep] for row in values]
    cell_w = (WIDTH - LABEL_W - 24) / len(cols)
    longest = max((len(c) for c in cols), default=0)
    rotate = longest * 5.6 > cell_w
    top = (60 + longest * 4.2 if rotate else 74) + (16 if groups else 0)
    svg = Svg(tokens, title, source, int(top + ROW * len(rows) + 44))
    if note:
        svg.notes.append(note)
    vmax = max((v for row in values for v in row), default=1) or 1
    for j, c in enumerate(cols):
        x = LABEL_W + j * cell_w + cell_w / 2
        if rotate:
            svg.parts.append(
                f'<text x="{x:.1f}" y="{top - 6:.1f}" font-size="10" fill="{tokens["muted"]}" '
                f'transform="rotate(-40 {x:.1f} {top - 6:.1f})">{escape(L(c))}</text>'
            )
        else:
            svg.text(x, top - 8, c, 10, tokens["muted"], "middle")
    if groups:
        start = 0
        gy = 60
        for label, span in groups:
            x0, x1 = LABEL_W + start * cell_w + 2, LABEL_W + (start + span) * cell_w - 2
            svg.line(x0, gy + 4, x1, gy + 4, tokens["noplace-line"])
            svg.text(x0, gy, label, 10, tokens["ink"], weight=600)
            start += span
    for i, (r, row) in enumerate(zip(rows, values, strict=True)):
        y = top + i * ROW
        svg.text(LABEL_W - 8, y + 13, short(r), 11, tokens["ink"], "end")
        for j, v in enumerate(row):
            if log:
                frac = math.log10(v + 1) / math.log10(vmax + 1) if v else 0
            else:
                frac = v / 100
            fill = ramp(tokens, frac) if v else tokens["ground"]
            svg.rect(
                LABEL_W + j * cell_w + 1,
                y + 1,
                cell_w - 2,
                ROW - 2,
                fill,
                f"{r}, {cols[j]}: {fmt(v)}{unit}",
                stroke=tokens["hairline"] if not v else "",
            )
            if not log and cell_w >= 30 and v:
                svg.text(
                    LABEL_W + j * cell_w + cell_w / 2,
                    y + 13,
                    "<1" if v < 0.5 else f"{v:.0f}",
                    10,
                    text_on(tokens, frac),
                    "middle",
                )
    return svg.render()


def stacked(
    tokens: dict[str, str],
    title: str,
    source: str,
    rows: list[str],
    parts: list[str],
    fills: list[str],
    values: list[list[float]],
    absolute: bool,
    note: str = "",
) -> str:
    """Horizontal stacked bars, one per row; absolute bars share one scale, relative bars fill 100 %."""
    top = 62
    svg = Svg(tokens, title, source, 0)
    y = svg.legend(16, top - 14, list(zip(fills, parts, strict=True)))
    top = y + 6
    if note:
        svg.notes.append(note)
    bar_w = WIDTH - LABEL_W - 80
    vmax = max((sum(row) for row in values), default=1) or 1
    for i, (r, row) in enumerate(zip(rows, values, strict=True)):
        yy = top + i * ROW
        total = sum(row) or 1
        scale = bar_w / (vmax if absolute else total)
        svg.text(LABEL_W - 8, yy + 13, short(r), 11, tokens["ink"], "end")
        x = LABEL_W
        for part, fill, v in zip(parts, fills, row, strict=True):
            w = v * scale
            stroke = (
                tokens["noplace-line"]
                if fill in (tokens["noplace-fill"], "url(#hatch)")
                else ""
            )
            svg.rect(
                x,
                yy + 2,
                max(w - 1, 0),
                ROW - 4,
                fill,
                f"{r}, {part}: {fmt(v)} ({100 * v / total:.0f} %)",
                stroke=stroke,
            )
            x += w
        svg.text(
            (x if absolute else LABEL_W + bar_w) + 6,
            yy + 13,
            fmt(sum(row)),
            10,
            tokens["muted"],
        )
    svg.h = int(top + ROW * len(rows) + 30)
    return svg.render()


def bars(
    tokens: dict[str, str],
    title: str,
    source: str,
    labels: list[str],
    values: list[float],
    fills: list[str],
    tips: list[str],
    legend: list[tuple[str, str]] | None = None,
    label_w: int = LABEL_W,
    suffix: str = "",
) -> str:
    """Horizontal bars on one scale, value at the bar end."""
    svg = Svg(tokens, title, source, 0)
    top = 52
    if legend:
        top = svg.legend(16, top, legend) + 4
    bar_w = WIDTH - label_w - 90
    vmax = max(values, default=1) or 1
    for i, (lab, v, fill, tip) in enumerate(
        zip(labels, values, fills, tips, strict=True)
    ):
        yy = top + i * ROW
        svg.text(label_w - 8, yy + 13, short(lab, 40), 11, tokens["ink"], "end")
        stroke = (
            tokens["noplace-line"]
            if fill in (tokens["noplace-fill"], "url(#hatch)")
            else ""
        )
        svg.rect(
            label_w, yy + 2, v / vmax * bar_w, ROW - 4, fill, tip, stroke=stroke, rx=2
        )
        svg.text(
            label_w + v / vmax * bar_w + 6,
            yy + 13,
            fmt(v) + suffix,
            10,
            tokens["muted"],
        )
    svg.h = int(top + ROW * len(labels) + 30)
    return svg.render()


def histogram(
    tokens: dict[str, str],
    title: str,
    source: str,
    keys: list[str],
    values: list[float],
    special: dict[str, str],
    tick_every: int = 5,
    width: int = WIDTH,
    height: int = 260,
    note: str = "",
) -> str:
    """Vertical bars over ordered bins; bins named in `special` get their own fill (e.g. undated)."""
    svg = Svg(tokens, title, source, height, width)
    if note:
        svg.notes.append(note)
    left, right, top, bottom = 56, 16, 44, height - 56
    n = len(keys)
    bw = (width - left - right) / n
    # the scale follows the ordinary bins; a special bin (undated) above it is cut at the top and labelled
    ordinary = [v for k, v in zip(keys, values, strict=True) if k not in special]
    vmax = max(ordinary or values, default=1) or 1
    for frac in (0.5, 1.0):
        yy = bottom - frac * (bottom - top)
        svg.line(left, yy, width - right, yy)
        svg.text(left - 6, yy + 4, fmt(vmax * frac), 10, tokens["faint"], "end")
    for i, (k, v) in enumerate(zip(keys, values, strict=True)):
        h = min(v / vmax, 1.08) * (bottom - top)
        if v > vmax * 1.08:
            svg.text(
                left + i * bw + bw / 2,
                bottom - h - 4,
                fmt(v),
                9,
                tokens["muted"],
                "end" if i > n - 4 else "middle",
            )
        fill = special.get(k, violet(tokens))
        stroke = (
            tokens["noplace-line"]
            if fill in (tokens["noplace-fill"], "url(#hatch)")
            else ""
        )
        svg.rect(
            left + i * bw + 0.5,
            bottom - h,
            max(bw - 1, 1),
            h,
            fill,
            f"{k}: {fmt(v)}",
            stroke=stroke,
        )
        if i % tick_every == 0 or k in special:
            svg.text(
                left + i * bw + bw / 2, bottom + 14, k, 9, tokens["muted"], "middle"
            )
    svg.line(left, bottom, width - right, bottom, tokens["noplace-line"])
    return svg.render()


MATERIAL = {"label": "OPEN records"}


def _source(script: str, stage: str, records: int) -> str:
    return f"Source: {script}, {stage} ({fmt(records)} {MATERIAL['label']}), Kulturpool export of 26 Nov 2026, metadata CC0. Figure: analysis/figures.py, {datetime.now(UTC):%Y-%m-%d}."


def _sorted_by_share(
    rows: list[str], values: list[list[float]]
) -> tuple[list[str], list[list[float]]]:
    """Order 100 % bars by the share of their first part, largest first."""
    pairs = sorted(
        zip(rows, values, strict=True), key=lambda rv: -(rv[1][0] / (sum(rv[1]) or 1))
    )
    return [r for r, _ in pairs], [v for _, v in pairs]


def holding_figures(
    tokens: dict[str, str],
    eda: dict,
    detail: dict,
    stage: str,
    undated: dict | None = None,
) -> dict[str, str]:
    """The curated set for knowledge/figures/, keyed by file name."""
    t = tokens
    n = eda["records"]
    providers = eda["providers"][:TOP_PROVIDERS]
    recs = eda["records_per_provider"]
    src = _source("analysis/eda.py", stage, n)
    lic_fills = [t["lic-open"], t["lic-by"], t["lic-nc"], t["lic-nd"], NOT_SHOWN]
    quad_fills = [ramp(t, 1), ramp(t, 0.6), ramp(t, 0.25), t["noplace-fill"]]
    origin = {
        "Institution": t["ink"],
        "Authority": t["auth"],
        "Rule": RULE_HATCH,
        "Open for LLM": OPEN_FOR_LLM,
        "No place": t["noplace-fill"],
    }
    out = {}

    if eda.get("licence"):
        out["00-holding-by-licence.svg"] = stacked(
            t,
            "How many records does each collection hold, by licence class?",
            src,
            providers,
            list(LICENCE_KEYS),
            lic_fills,
            [[eda["licence"][p].get(k, 0) for k in LICENCE_KEYS] for p in providers],
            absolute=True,
            note=f"{TOP_PROVIDERS} largest of {len(eda['providers'])} collections, each record classed by the rights of its image (isShownBy, else the thumbnail, else the aggregation). OPEN: Public Domain and CC0. CC BY includes CC BY-SA, CC BY-NC includes CC BY-NC-SA. ND / NoC-NC: CC BY-ND, CC BY-NC-ND and No Copyright - Non-Commercial Use Only, images shown unchanged or non-commercially. Not shown: In Copyright, In Copyright - Educational Use, No Known Copyright, other and missing statements.",
        )
        lq = eda["licence_quadrants"]
        out["01b-place-and-date-by-licence.svg"] = stacked(
            t,
            "Do licensed records carry places and dates as often as OPEN ones?",
            src,
            [k for k in LICENCE_KEYS if k in lq],
            ["place and date", "only a date", "only a place", "neither"],
            quad_fills,
            [
                [
                    lq[k].get(q, 0)
                    for q in ("place and date", "only date", "only place", "neither")
                ]
                for k in LICENCE_KEYS
                if k in lq
            ],
            absolute=False,
        )
    rows, vals = _sorted_by_share(
        providers,
        [
            [
                eda["place_date_quadrants"][p][k]
                for k in ("place and date", "only date", "only place", "neither")
            ]
            for p in providers
        ],
    )
    out["01-place-and-date.svg"] = stacked(
        t,
        "How many records of each collection carry a place, a date, both or neither?",
        src,
        rows,
        ["place and date", "only a date", "only a place", "neither"],
        quad_fills,
        vals,
        absolute=False,
        note=f"{TOP_PROVIDERS} largest of {len(eda['providers'])} collections, sorted by the share with both. Placeholders such as o.O. and dates in coverage count as no place; a date is dateMin or a year in a date field.",
    )
    out["02-completeness.svg"] = heatmap(
        t,
        "How full are the records of each collection?",
        src,
        providers,
        [label for _, label in FIELDS],
        [
            [100 * eda["presence"][p].get(k, 0) / recs[p] for k, _ in FIELDS]
            for p in providers
        ],
        " %",
        note="Share of records with each field. Derived span: Kulturpool's dateMin, present for harvested OPEN records only.",
    )
    out["03-vocabularies.svg"] = heatmap(
        t,
        "Which authority vocabularies does each collection link to?",
        src,
        providers,
        list(VOCABS),
        [
            [100 * eda["vocabularies"][p].get(v, 0) / recs[p] for v in VOCABS]
            for p in providers
        ],
        " % of records",
        note="Share of records with at least one URI of the vocabulary anywhere in the object description.",
    )
    decades = [str(d) for d in range(1400, 2030, 10)]
    totals: dict[str, int] = {}
    for p in eda["providers"]:
        for k, v in eda["decades"][p].items():
            totals[k] = totals.get(k, 0) + v
    keys = ["<1400", *decades, "undated"]
    out["04-decades.svg"] = histogram(
        t,
        "In which decade does each record's time span begin?",
        src,
        keys,
        [totals.get(k, 0) for k in keys],
        {"<1400": ramp(t, 0.35), "undated": t["noplace-fill"]},
        note="Start of Kulturpool's dateMin, else the earliest year in the date fields. Undated: no year in any date field.",
    )
    heat_keys = [str(d) for d in range(1500, 2030, 10)]
    out["05-provider-decade.svg"] = heatmap(
        t,
        "Which periods does each collection cover?",
        src,
        providers,
        [k if int(k) % 50 == 0 else "" for k in heat_keys],
        [[eda["decades"][p].get(k, 0) for k in heat_keys] for p in providers],
        " records",
        log=True,
        note="Records per start decade, log scale.",
    )
    width_keys = (*WIDTHS, "undated")
    width_fills = [
        *[ordered_step(t, i, len(WIDTHS)) for i in range(len(WIDTHS))],
        t["noplace-fill"],
    ]
    rows, vals = _sorted_by_share(
        providers, [[eda["widths"][p].get(k, 0) for k in width_keys] for p in providers]
    )
    out["06-interval-width.svg"] = stacked(
        t,
        "How precise are the dates?",
        src,
        rows,
        list(width_keys),
        width_fills,
        vals,
        absolute=False,
        note="Width of the time span. Darker is more precise.",
    )
    gran_keys = (*GRANULARITY, "placeholder")
    gran_fills = [
        *[ordered_step(t, i, len(GRANULARITY)) for i in range(len(GRANULARITY))],
        t["noplace-fill"],
    ]
    gran_rows = []
    for p in providers:
        c: dict[str, int] = {}
        for key, v in eda["place_values"][p].items():
            prop, g = key.split("|", 1)
            if prop != "currentLocation":
                c[g] = c.get(g, 0) + v
        gran_rows.append([c.get(g, 0) for g in gran_keys])
    keep = [i for i, row in enumerate(gran_rows) if sum(row)]
    rows, vals = _sorted_by_share(
        [providers[i] for i in keep], [gran_rows[i] for i in keep]
    )
    out["07-place-granularity.svg"] = stacked(
        t,
        "At which granularity do the collections name places?",
        src,
        rows,
        list(gran_keys),
        gran_fills,
        vals,
        absolute=False,
        note="Values of spatial and coverage, dates in coverage left out. Darker is finer. Classes are a pattern heuristic (data.md, Place).",
    )
    rows, values = [], []
    for p in providers:
        pr = eda["presence"][p]
        tp = detail["text_places"].get(p, {})
        uri = pr.get("place_authority", 0)
        label = pr.get("place", 0) - uri
        rule = (
            tp.get("title", 0) + tp.get("subject", 0) + tp.get("title and subject", 0)
        )
        rest = max(recs[p] - uri - label - rule, 0)
        # specimens carry a taxon as title and no locality anywhere in Kulturpool data (data.md, Place)
        unplaceable = rest if p in UNPLACEABLE else 0
        rows.append(p)
        values.append([label, uri, rule, rest - unplaceable, unplaceable])
    rows, values = _sorted_by_share(rows, values)
    out["08-place-sources.svg"] = stacked(
        t,
        "Where could each record's place come from?",
        _source("analysis/eda.py and analysis/time_place_detail.py", stage, n),
        rows,
        list(origin),
        list(origin.values()),
        values,
        absolute=False,
        note="Institution: the institution delivers a place value without an authority URI, to be reconciled; counted here regardless of the weakest-origin rule, which the human operator is still deciding. Authority: the institution's place carries an authority URI. Rule: a place name of the holding found in title or subject, a proposal with 69 % precision. Open for LLM: no place found, what remains for the LLM step; no place in this figure was made by an LLM. No place: not placeable from Kulturpool data (OÖ specimens).",
    )
    classes = {}
    for _prop, cls, v in eda["date_class_total"]:
        classes[cls] = classes.get(cls, 0) + v
    ordered = sorted(classes.items(), key=lambda kv: -kv[1])[:18]
    out["09-date-formats.svg"] = bars(
        t,
        "In which formats do the institutions write their dates?",
        src,
        [k for k, _ in ordered],
        [v for _, v in ordered],
        [
            t["noplace-fill"] if k in ("placeholder", "empty", "other") else violet(t)
            for k, _ in ordered
        ],
        [
            f"{k}: {fmt(v)} values in created, date, issued, temporal and coverage"
            for k, _ in ordered
        ],
        legend=[
            (violet(t), "date pattern"),
            (t["noplace-fill"], "no date or unparsed"),
        ],
    )
    top = [
        (lab, n_)
        for lab, n_ in eda["place_top_labels"]
        if lab and not YEAR_RANGE.match(lab)
    ][:25]
    out["10-top-places.svg"] = bars(
        t,
        "Which place labels do the collections use most often?",
        src,
        [lab for lab, _ in top],
        [v for _, v in top],
        [
            t["noplace-fill"] if lab in ("o.O.", "unbekannt", "[S.l.]") else violet(t)
            for lab, _ in top
        ],
        [f"{lab}: {fmt(v)} values" for lab, v in top],
        legend=[
            (violet(t), "place label"),
            (t["noplace-fill"], "placeholder, no place"),
        ],
    )
    link_props = [
        p
        for p in ("creator", "subject", "contributor", "spatial", "publisher")
        if p in eda["links"]
    ]
    out["11-linking-identifiers.svg"] = stacked(
        t,
        "How many entity identifiers recur, and how many link collections?",
        src,
        link_props,
        ["across collections", "in 2+ records", "in one record"],
        [ramp(t, 1), ramp(t, 0.6), ramp(t, 0.25)],
        [
            [
                eda["links"][p]["ids_across_providers"],
                eda["links"][p]["ids_in_2_or_more_records"]
                - eda["links"][p]["ids_across_providers"],
                eda["links"][p]["distinct_ids"]
                - eda["links"][p]["ids_in_2_or_more_records"],
            ]
            for p in link_props
        ],
        absolute=True,
        note="Distinct entity ids per property, GND ids normalised for http and https.",
    )
    if undated:
        out["12-undated.svg"] = undated_figure(t, undated, "S3")
    return out


UNDATED_CARRIED = (
    "title",
    "creator",
    "isPartOf",
    "description",
    "subject",
    "identifier",
)
UNDATED_ROUTES = (
    ("year or century in title", "year in title"),
    ("year or century in description", "year in description"),
    ("creator life dates in the record", "creator life dates"),
    ("creator with authority id", "creator authority id"),
    ("dated series siblings", "dated siblings"),
    ("year in inventory number", "inventory no. year"),
    ("any route except inventory number", "any route but inv. no."),
)


def undated_figure(t: dict[str, str], u: dict, stage: str) -> str:
    """Share of the truly undated records of each collection that carry a field or have a route to a date."""
    rows = []
    for p in u["providers"]:
        d = u["per_provider"][p]
        n = sum(
            d["groups"].get(g, 0)
            for g in ("period name only", "placeholder only", "no date field")
        )
        if n >= 50:
            rows.append((p, n, d))
    labels = [f"{short(p, 24)} ({fmt(n)})" for p, n, _ in rows]
    values = [
        [100 * d["carried"].get(c, 0) / n for c in UNDATED_CARRIED]
        + [100 * d["routes"].get(r, 0) / n for r, _ in UNDATED_ROUTES]
        for _, n, d in rows
    ]
    return heatmap(
        t,
        "What do undated records carry, and which routes to a date exist?",
        f"Source: analysis/undated.py, {stage}, {fmt(u['truly_undated'])} of {fmt(u['records'])} OPEN records without any date, Kulturpool export 26 Nov 2026, CC0.",
        labels,
        [*UNDATED_CARRIED, *(label for _, label in UNDATED_ROUTES)],
        values,
        " % of the undated records",
        groups=[
            ("fields carried", len(UNDATED_CARRIED)),
            ("routes to a date (overlapping)", len(UNDATED_ROUTES)),
        ],
        note="Collections with at least 50 records without any date; the number of such records in brackets. Inventory years mostly date the acquisition.",
    )


def collection_figures(
    tokens: dict[str, str], eda: dict, provider: str, stage: str
) -> dict[str, str]:
    """Three small figures for one collection: time distribution, completeness, place granularity."""
    t = tokens
    n = eda["records_per_provider"][provider]
    src = f"Source: analysis/eda.py, sample {stage}, {fmt(n)} OPEN records of {provider}, Kulturpool export of 26 Nov 2026. Figure: analysis/figures.py."
    dec = eda["decades"][provider]
    years = sorted(int(k) for k in dec if k.isdigit())
    if years:
        lo, hi = max(years[0], 1400), years[-1]
        keys = (
            ["<1400"]
            if any(int(k) < 1400 for k in dec if k.isdigit()) or dec.get("<1400")
            else []
        )
        keys += [str(d) for d in range(lo, hi + 10, 10)]
    else:
        keys = []
    keys.append("undated")
    figs = {
        "time.svg": histogram(
            t,
            f"When does the derived time span of the {short(provider, 40)} records begin?",
            src,
            keys,
            [dec.get(k, 0) for k in keys],
            {"<1400": ramp(t, 0.35), "undated": t["noplace-fill"]},
            tick_every=max(1, len(keys) // 8),
            width=640,
            height=240,
        )
    }
    pr = eda["presence"][provider]
    figs["completeness.svg"] = bars(
        t,
        f"How full are the {short(provider, 40)} records?",
        src,
        [label for _, label in FIELDS],
        [100 * pr.get(k, 0) / n for k, _ in FIELDS],
        [violet(t)] * len(FIELDS),
        [
            f"{label}: {100 * pr.get(k, 0) / n:.0f} % of {fmt(n)} records"
            for k, label in FIELDS
        ],
        label_w=140,
        suffix=" %",
    )
    c: dict[str, int] = {}
    for key, v in eda["place_values"][provider].items():
        prop, g = key.split("|", 1)
        if prop != "currentLocation":
            c[g] = c.get(g, 0) + v
    gran = [g for g in (*GRANULARITY, "placeholder", "date in place field") if c.get(g)]
    if gran:
        figs["places.svg"] = bars(
            t,
            f"At which granularity does {short(provider, 40)} name places?",
            src + " Classes are a pattern heuristic.",
            gran,
            [c[g] for g in gran],
            [
                t["noplace-fill"]
                if g in ("placeholder", "date in place field")
                else violet(t)
                for g in gran
            ],
            [f"{g}: {fmt(c[g])} values" for g in gran],
            legend=[
                (violet(t), "place values"),
                (t["noplace-fill"], "placeholder or date, no place"),
            ],
            label_w=150,
        )
    return figs


def _title(svg: str) -> str:
    return (
        re.search(r'aria-label="([^"]*)"', svg)
        .group(1)
        .replace("&#x27;", "'")
        .replace("&amp;", "&")
    )


def _script(svg: str) -> str:
    m = re.search(r"Source: ([^,]*)", svg)
    return m.group(1) if m else "analysis/figures.py"


SLIDE_NAMES = {
    "00-holding-by-licence.svg": "00-bestand-je-institution-nach-lizenz",
    "01-place-and-date.svg": "01-ort-und-datum-je-institution",
    "01b-place-and-date-by-licence.svg": "01b-ort-und-datum-nach-lizenz",
    "02-completeness.svg": "02-vollstaendigkeit-der-felder",
    "03-vocabularies.svg": "03-normdaten-vokabulare",
    "04-decades.svg": "04-beginn-nach-jahrzehnt",
    "05-provider-decade.svg": "05-zeitraeume-je-institution",
    "06-interval-width.svg": "06-genauigkeit-der-datierung",
    "07-place-granularity.svg": "07-genauigkeit-der-ortsangaben",
    "08-place-sources.svg": "08-herkunft-der-orte",
    "09-date-formats.svg": "09-datumsformate",
    "10-top-places.svg": "10-haeufigste-ortsangaben",
    "11-linking-identifiers.svg": "11-verknuepfende-identifikatoren",
    "12-undated.svg": "12-undatierte-datensaetze",
}
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")


def _caption(svg: str) -> str:
    """The figure's explanation, which lives in <desc> before its source line."""
    m = re.search(r"<desc>(.*?)</desc>", svg, re.S)
    text = m.group(1).replace("&#x27;", "'").replace("&amp;", "&") if m else ""
    return (
        text.split(" Source: ")[0].removeprefix("Source: ").strip()
        if "Source:" in text
        else text
    )


def _render_slides(svgs: dict[str, str], folder: Path, scratch: Path) -> list[Path]:
    """Render German, untitled SVGs to 1920x1080 PNGs with white ground and wide margins through headless Edge."""
    import subprocess

    # deliberate exception to the standard library: JPG output needs Pillow, only for --slides
    from PIL import Image

    if not EDGE.exists():
        sys.exit(f"{EDGE} not found; slide JPGs need headless Edge")
    folder.mkdir(parents=True, exist_ok=True)
    scratch.mkdir(parents=True, exist_ok=True)
    written = []
    for name, svg in svgs.items():
        stem = SLIDE_NAMES.get(name, name.removesuffix(".svg"))
        (scratch / f"{stem}.svg").write_text(svg, encoding="utf-8")
        html = scratch / f"{stem}.html"
        html.write_text(
            "<!doctype html><html><head><meta charset='utf-8'><style>html,body{margin:0;background:#fff}"
            "div{box-sizing:border-box;width:1920px;height:1080px;padding:72px 120px;display:flex;align-items:center;justify-content:center}"
            f"img{{max-width:100%;max-height:100%;width:100%;height:100%;object-fit:contain}}</style></head><body><div><img src='{stem}.svg'></div></body></html>",
            encoding="utf-8",
        )
        png = (
            scratch / f"{stem}.png"
        ).resolve()  # Edge resolves a relative path against its own cwd
        subprocess.run(
            [
                str(EDGE),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                "--window-size=1920,1080",
                f"--screenshot={png}",
                html.resolve().as_uri(),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
        out = folder / f"{stem}.jpg"
        with Image.open(png) as im:
            im.convert("RGB").save(out, "JPEG", quality=92, optimize=True)
        written.append(out)
    return written


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--stage",
        default="S3",
        help="analysis name: eda_<stage>.json and detail_<stage>.json",
    )
    parser.add_argument("--analysis", type=Path, default=Path("data/analysis"))
    parser.add_argument("--out", type=Path, default=Path("knowledge/figures"))
    parser.add_argument(
        "--slides",
        type=Path,
        help="also write German slide JPGs (1920x1080) into this folder",
    )
    args = parser.parse_args(argv)
    found = [p for p in TOKEN_FILES if p.exists()]
    if not found:
        sys.exit(
            f"no site tokens in {[str(p) for p in TOKEN_FILES]}; the figures read their colours from the site"
        )
    tokens = load_tokens(found[0])
    paths = {
        name: args.analysis / f"{name}_{args.stage}.json" for name in ("eda", "detail")
    }
    for name, path in paths.items():
        if not path.exists():
            sys.exit(
                f"{path} missing; run analysis/{'eda' if name == 'eda' else 'time_place_detail'}.py --name {args.stage} first"
            )
    eda = json.loads(paths["eda"].read_text(encoding="utf-8"))
    detail = json.loads(paths["detail"].read_text(encoding="utf-8"))
    licensed = any(
        c.get("CC BY") or c.get("CC BY-NC") for c in eda.get("licence", {}).values()
    )
    every = any(
        c.get("ND / NoC-NC") or c.get("not shown")
        for c in eda.get("licence", {}).values()
    )
    MATERIAL["label"] = (
        "records under every rights statement"
        if every
        else "OPEN and CC BY, BY-SA, BY-NC, BY-NC-SA records"
        if licensed
        else "OPEN records"
    )
    # the undated profile needs Kulturpool's dateMin, which exists for the harvested OPEN records only
    undated_path = args.analysis / "undated_S3.json"
    undated = (
        json.loads(undated_path.read_text(encoding="utf-8"))
        if undated_path.exists()
        else None
    )
    args.out.mkdir(parents=True, exist_ok=True)
    index: dict = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "stage": args.stage,
        "material": MATERIAL["label"],
        "overview": [],
        "collections": {},
    }
    figures = holding_figures(tokens, eda, detail, args.stage, undated)
    for name, svg in figures.items():
        (args.out / name).write_text(svg, encoding="utf-8")
        index["overview"].append(
            {
                "file": name,
                "title": _title(svg),
                "caption": _caption(svg),
                "source": _script(svg),
            }
        )
    for provider in eda["providers"]:
        key = slug(provider)
        folder = args.out / "collections" / key
        folder.mkdir(parents=True, exist_ok=True)
        caption = f"{fmt(eda['records_per_provider'][provider])} {MATERIAL['label']} of {provider} in Kulturpool, export of 26 November 2026, metadata CC0."
        entries = []
        for name, svg in collection_figures(tokens, eda, provider, args.stage).items():
            (folder / name).write_text(svg, encoding="utf-8")
            # network matches collections by name, because graph ids may transliterate umlauts
            entries.append(
                {
                    "file": f"collections/{key}/{name}",
                    "title": _title(svg),
                    "caption": caption,
                    "provider": provider,
                }
            )
        index["collections"][f"kp:collection/{key}"] = entries
    (args.out / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(
        f"{len(index['overview'])} holding figures, {len(index['collections'])} collections in {args.out}"
    )
    if args.slides:
        LANG["code"] = "de"
        try:
            slides = holding_figures(tokens, eda, detail, args.stage, undated)
        finally:
            LANG["code"] = "en"
        written = _render_slides(slides, args.slides, Path("data/figures/slides-svg"))
        print(f"{len(written)} slide JPGs in {args.slides}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
