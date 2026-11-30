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
- Origin is encoded as in the cube (site/DESIGN.md): institution in ink, an authority link in muted ink, a rule in
  a hatched grey, the LLM in its one colour, no place in the light no-place fill. Ordered classes (granularity,
  interval width) use the single-hue heat ramp, light to ink, so no categorical palette is needed and the figures
  stay readable without colour vision and in greyscale print.
- Every figure carries its question as title and a source line naming script, sample, date and Kulturpool.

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
GRANULARITY = (
    "address",
    "street",
    "building",
    "district",
    "settlement",
    "region",
    "country",
)


def load_tokens(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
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
    } - tokens.keys()
    if missing:
        sys.exit(
            f"{path} lacks tokens {sorted(missing)}; the figures read their colours from the site tokens"
        )
    return tokens


def ramp(tokens: dict[str, str], t: float) -> str:
    """Point t in [0, 1] on the single-hue ramp from heat-min to heat-max (sRGB interpolation)."""
    a, b = tokens["heat-min"], tokens["heat-max"]
    ca = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(
        f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb, strict=True)
    )


def text_on(tokens: dict[str, str], t: float) -> str:
    return tokens["ground"] if t > 0.55 else tokens["ink"]


def slug(name: str) -> str:
    """The collection slug of the graph (kp:collection/<slug>), taken from the pipeline's own slugify so the
    figure index and the graph cannot drift apart; it expands umlauts ("OÖ" -> "ooe")."""
    from pipeline._common import slugify

    return slugify(name)


def short(name: str, n: int = 34) -> str:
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
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{fill or self.t["ink"]}" text-anchor="{anchor}">{escape(s)}</text>'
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
            self.text(cx + 14, y, label, 11, self.t["muted"])
            cx += 14 + 6.4 * len(label) + 14
            if cx > self.w - 120:
                cx, y = x, y + 16
        return y + 14

    def render(self) -> str:
        t = self.t
        head = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
            f'font-family="{FONT}" role="img" aria-label="{escape(self.title)}">'
            f'<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            f'<rect width="6" height="6" fill="{t["ground"]}"/><line x1="0" y1="0" x2="0" y2="6" stroke="{t["noplace-line"]}" stroke-width="2"/></pattern></defs>'
            f'<rect width="100%" height="100%" fill="{t["ground"]}"/><title>{escape(self.title)}</title>'
        )
        title = f'<text x="16" y="26" font-size="15" font-weight="600" fill="{t["ink"]}">{escape(self.title)}</text>'
        source = f'<text x="16" y="{self.h - 10}" font-size="10" fill="{t["faint"]}">{escape(self.source)}</text>'
        return head + title + "".join(self.parts) + source + "</svg>\n"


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
    cell_w = (WIDTH - LABEL_W - 24) / len(cols)
    longest = max((len(c) for c in cols), default=0)
    rotate = longest * 5.6 > cell_w
    top = (
        (60 + longest * 4.2 if rotate else 74)
        + (16 if groups else 0)
        + (12 if note else 0)
    )
    svg = Svg(tokens, title, source, int(top + ROW * len(rows) + 44))
    if note:
        svg.text(16, 44, note, 10, tokens["faint"])
    vmax = max((v for row in values for v in row), default=1) or 1
    for j, c in enumerate(cols):
        x = LABEL_W + j * cell_w + cell_w / 2
        if rotate:
            svg.parts.append(
                f'<text x="{x:.1f}" y="{top - 6:.1f}" font-size="10" fill="{tokens["muted"]}" '
                f'transform="rotate(-40 {x:.1f} {top - 6:.1f})">{escape(c)}</text>'
            )
        else:
            svg.text(x, top - 8, c, 10, tokens["muted"], "middle")
    if groups:
        start = 0
        gy = 60 + (12 if note else 0)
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
            if not log and cell_w >= 30:
                svg.text(
                    LABEL_W + j * cell_w + cell_w / 2,
                    y + 13,
                    f"{v:.0f}",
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
        svg.text(16, top, note, 10, tokens["faint"])
        top += 12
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
        label = fmt(sum(row)) if absolute else ""
        if label:
            svg.text(x + 6, yy + 13, label, 10, tokens["muted"])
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
) -> str:
    """Vertical bars over ordered bins; bins named in `special` get their own fill (e.g. undated)."""
    svg = Svg(tokens, title, source, height, width)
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
        fill = special.get(k, tokens["ink"])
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


def _source(script: str, stage: str, records: int) -> str:
    return f"Source: {script}, sample {stage} ({fmt(records)} OPEN records), Kulturpool export of 26 Nov 2026, metadata CC0. Figure: analysis/figures.py, {datetime.now(UTC):%Y-%m-%d}."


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
    out = {}

    out["01-place-and-date.svg"] = stacked(
        t,
        "How many records of each collection carry a place, a date, both or neither?",
        src,
        providers,
        ["place and date", "only a date", "only a place", "neither"],
        [t["ink"], t["muted"], "url(#hatch)", t["noplace-fill"]],
        [
            [
                eda["place_date_quadrants"][p][k]
                for k in ("place and date", "only date", "only place", "neither")
            ]
            for p in providers
        ],
        absolute=True,
        note=f"{TOP_PROVIDERS} largest of {len(eda['providers'])} collections. Placeholders such as o.O. and dates in coverage count as no place.",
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
    )

    decades = [str(d) for d in range(1400, 2030, 10)]
    totals: dict[str, int] = {}
    for p in eda["providers"]:
        for k, v in eda["decades"][p].items():
            totals[k] = totals.get(k, 0) + v
    keys = ["<1400", *decades, "undated"]
    values = [totals.get(k, 0) for k in keys]
    special = {"<1400": t["muted"], "undated": t["noplace-fill"]}
    if undated:
        # the records without dateMin split into dates Kulturpool did not derive and records without any date
        not_derived = undated["groups"].get("date not derived", 0)
        keys = [*keys[:-1], "date not derived", "no date"]
        values = [*values[:-1], not_derived, undated["truly_undated"]]
        special = {
            "<1400": t["muted"],
            "date not derived": "url(#hatch)",
            "no date": t["noplace-fill"],
        }
    out["04-decades.svg"] = histogram(
        t,
        "In which decade does the derived time span of each record begin?",
        src + (" Records without dateMin: analysis/undated.py." if undated else ""),
        keys,
        values,
        special,
    )
    heat_keys = [str(d) for d in range(1500, 2030, 10)]
    out["05-provider-decade.svg"] = heatmap(
        t,
        "Which periods does each collection cover? (records per start decade, log scale)",
        src,
        providers,
        [k if int(k) % 50 == 0 else "" for k in heat_keys],
        [[eda["decades"][p].get(k, 0) for k in heat_keys] for p in providers],
        " records",
        log=True,
    )
    width_fills = [
        ramp(t, 1 - i / (len(WIDTHS) - 1) * 0.85) for i in range(len(WIDTHS))
    ]
    out["06-interval-width.svg"] = stacked(
        t,
        "How precise are the dates? (width of the derived time span)",
        src,
        providers,
        [*WIDTHS, "undated"],
        [*width_fills, t["noplace-fill"]],
        [[eda["widths"][p].get(k, 0) for k in (*WIDTHS, "undated")] for p in providers],
        absolute=False,
        note="Darker is more precise.",
    )
    gran_fills = [
        ramp(t, 1 - i / (len(GRANULARITY) - 1) * 0.85) for i in range(len(GRANULARITY))
    ]
    gran_rows = []
    for p in providers:
        c: dict[str, int] = {}
        for key, v in eda["place_values"][p].items():
            prop, g = key.split("|", 1)
            if prop != "currentLocation":
                c[g] = c.get(g, 0) + v
        gran_rows.append([c.get(g, 0) for g in (*GRANULARITY, "placeholder")])
    keep = [i for i, row in enumerate(gran_rows) if sum(row)]
    out["07-place-granularity.svg"] = stacked(
        t,
        "At which granularity do the collections name places?",
        src,
        [providers[i] for i in keep],
        [*GRANULARITY, "placeholder"],
        [*gran_fills, "url(#hatch)"],
        [gran_rows[i] for i in keep],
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
        values.append([uri, label, rule, rest - unplaceable, unplaceable])
    out["08-place-sources.svg"] = stacked(
        t,
        "Where could each record's place come from?",
        _source("analysis/eda.py and analysis/time_place_detail.py", stage, n),
        rows,
        [
            "institution, with authority URI",
            "institution label, to reconcile",
            "rule: name in title or subject",
            "no place found: LLM candidates",
            "not placeable from Kulturpool data",
        ],
        [t["ink"], t["muted"], "url(#hatch)", t["llm"], t["noplace-fill"]],
        values,
        absolute=True,
        note="Rule matches are proposals with 69 % precision in an independent sample (data.md, Places named in title or subject).",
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
            t["noplace-fill"] if k in ("placeholder", "empty", "other") else t["ink"]
            for k, _ in ordered
        ],
        [
            f"{k}: {fmt(v)} values in created, date, issued, temporal and coverage"
            for k, _ in ordered
        ],
        legend=[(t["ink"], "date pattern"), (t["noplace-fill"], "no date or unparsed")],
    )
    top = [(lab, n_) for lab, n_ in eda["place_top_labels"] if lab][:25]
    out["10-top-places.svg"] = bars(
        t,
        "Which place labels do the collections use most often?",
        src,
        [lab for lab, _ in top],
        [v for _, v in top],
        [
            t["noplace-fill"] if lab in ("o.O.", "unbekannt", "[S.l.]") else t["ink"]
            for lab, _ in top
        ],
        [f"{lab}: {fmt(v)} values" for lab, v in top],
        legend=[
            (t["ink"], "place label"),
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
        [
            "in one record only",
            "in 2+ records of one collection",
            "shared across collections",
        ],
        [t["noplace-fill"], t["muted"], t["ink"]],
        [
            [
                eda["links"][p]["distinct_ids"]
                - eda["links"][p]["ids_in_2_or_more_records"],
                eda["links"][p]["ids_in_2_or_more_records"]
                - eda["links"][p]["ids_across_providers"],
                eda["links"][p]["ids_across_providers"],
            ]
            for p in link_props
        ],
        absolute=True,
        note="Distinct entity ids per property, GND ids normalised for http and https.",
    )
    if undated:
        out["12-undated.svg"] = undated_figure(t, undated, stage)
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
            {"<1400": t["muted"], "undated": t["noplace-fill"]},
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
        [t["ink"]] * len(FIELDS),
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
                else t["ink"]
                for g in gran
            ],
            [f"{g}: {fmt(c[g])} values" for g in gran],
            legend=[
                (t["ink"], "place values"),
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


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", default="S3")
    parser.add_argument("--analysis", type=Path, default=Path("data/analysis"))
    parser.add_argument("--out", type=Path, default=Path("knowledge/figures"))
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
                f"{path} missing; run analysis/{'eda' if name == 'eda' else 'time_place_detail'}.py --stage {args.stage} first"
            )
    eda = json.loads(paths["eda"].read_text(encoding="utf-8"))
    detail = json.loads(paths["detail"].read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    caption_all = f"OPEN records of all {len(eda['providers'])} collections in Kulturpool, export of 26 November 2026, metadata CC0."
    index: dict = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "stage": args.stage,
        "overview": [],
        "collections": {},
    }
    undated_path = args.analysis / f"undated_{args.stage}.json"
    undated = (
        json.loads(undated_path.read_text(encoding="utf-8"))
        if undated_path.exists()
        else None
    )
    for name, svg in holding_figures(tokens, eda, detail, args.stage, undated).items():
        (args.out / name).write_text(svg, encoding="utf-8")
        index["overview"].append(
            {
                "file": name,
                "title": _title(svg),
                "caption": caption_all,
                "source": _script(svg),
            }
        )
    for provider in eda["providers"]:
        key = slug(provider)
        folder = args.out / "collections" / key
        folder.mkdir(parents=True, exist_ok=True)
        caption = f"{fmt(eda['records_per_provider'][provider])} OPEN records of {provider} in Kulturpool, export of 26 November 2026, metadata CC0."
        entries = []
        for name, svg in collection_figures(tokens, eda, provider, args.stage).items():
            (folder / name).write_text(svg, encoding="utf-8")
            entries.append(
                {
                    "file": f"collections/{key}/{name}",
                    "title": _title(svg),
                    "caption": caption,
                    # network matches collections by name, because graph ids may transliterate umlauts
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
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
