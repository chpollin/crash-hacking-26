"""Five overview plots of all OPEN Kulturpool records, straight from the export sample S3.

Reads data/samples/S3/*.jsonl.gz (built by scripts/sample.py) and writes to data/overview/:
  1-bestand.png       OPEN records per institution, split by whether they carry a place and a date
  2-fuellgrad.png     share of records with each field, per institution
  3-zeit.png          records per decade, from the years found in the date fields
  4-orte.png          the most frequent place labels, marked by whether they carry an authority URI
  5-ort-zeit.png      the most frequent places against time, as a flat preview of the space-time cube
  summary.json        the counts behind the plots

The export has no dateMin/dateMax, so years are parsed here from created, date, issued, temporal and coverage
with a deliberately simple rule (four-digit years, "NN. Jh." as a century). It is an overview, not the
normalisation the spacetime operator builds.

Usage: .venv/Scripts/python scripts/overview.py
"""

import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SRC = Path("data/samples/S3")
OUT = Path("data/overview")
DATE_FIELDS = ("created", "date", "issued", "temporal", "coverage")
FIELDS = ("Titel", "Beschreibung", "Urheber", "Schlagwort", "Ort", "Datum", "Bild", "Normdaten")
YEAR = re.compile(r"(?<!\d)(1[0-9]{3}|20[0-2][0-9])(?!\d)")
CENTURY = re.compile(r"(?<!\d)(1[0-9]|20|[1-9])\.\s*(?:Jh|Jahrhundert)", re.IGNORECASE)
AUTHORITY = re.compile(r"geonames\.org|d-nb\.info/gnd|wikidata\.org|viaf\.org|vocab\.getty\.edu|iconclass")
ACCENT, GREY, OCHRE = "#0097a7", "#b9b3aa", "#c8962e"


def labels(value):
    """Return (label, id) pairs from EDM values: strings, language maps, entities or lists of them."""
    items = value if isinstance(value, list) else [value]
    out = []
    for item in items:
        if isinstance(item, str):
            out.append((item.strip(), ""))
        elif isinstance(item, dict):
            pref = item.get("prefLabel") or item.get("@value") or ""
            if isinstance(pref, list):
                pref = pref[0] if pref else ""
            if isinstance(pref, dict):
                pref = pref.get("@value", "")
            out.append((str(pref).strip(), str(item.get("id") or "")))
    return [(lab, uri) for lab, uri in out if lab or uri]


def years(cho):
    found = []
    for field in DATE_FIELDS:
        for text, _ in labels(cho.get(field) or []):
            found += [int(y) for y in YEAR.findall(text)]
            for c in CENTURY.findall(text):
                found += [(int(c) - 1) * 100, (int(c) - 1) * 100 + 99]
    return (min(found), max(found)) if found else None


def scan():
    per_inst = defaultdict(Counter)
    decades = defaultdict(Counter)
    places, place_uri = Counter(), Counter()
    place_time = defaultdict(Counter)
    total = 0
    for path in sorted(SRC.glob("*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                content = json.loads(line)["content"]
                cho = content.get("aggregatedCHO") or {}
                inst = labels(content.get("dataProvider"))
                inst = inst[0][0] if inst else "unbekannt"
                c = per_inst[inst]
                c["records"] += 1
                total += 1
                spatial = labels(cho.get("spatial") or [])
                span = years(cho)
                uris = [u for f in ("spatial", "creator", "subject", "contributor") for _, u in labels(cho.get(f) or [])]
                has = {
                    "Titel": bool(labels(cho.get("title") or [])),
                    "Beschreibung": bool(labels(cho.get("description") or [])),
                    "Urheber": bool(labels(cho.get("creator") or [])),
                    "Schlagwort": bool(labels(cho.get("subject") or [])),
                    "Ort": bool(spatial),
                    "Datum": span is not None,
                    "Bild": bool(content.get("isShownBy") or content.get("object")),
                    "Normdaten": any(AUTHORITY.search(u) for u in uris),
                }
                for f, ok in has.items():
                    c[f] += ok
                c["Ort+Datum" if has["Ort"] and has["Datum"] else "nur Datum" if has["Datum"] else "nur Ort" if has["Ort"] else "weder"] += 1
                if span:
                    decades[inst][span[0] // 10 * 10] += 1
                for label, uri in spatial[:1]:
                    places[label] += 1
                    place_uri[label] += bool(AUTHORITY.search(uri))
                    if span:
                        place_time[label][span[0] // 25 * 25] += 1
    return total, per_inst, decades, places, place_uri, place_time


def plot_bestand(per_inst):
    insts = sorted(per_inst, key=lambda i: per_inst[i]["records"])[-35:]
    parts = [("Ort+Datum", ACCENT), ("nur Datum", "#7fc6cf"), ("nur Ort", OCHRE), ("weder", GREY)]
    fig, ax = plt.subplots(figsize=(10, 11))
    left = [0] * len(insts)
    for name, colour in parts:
        vals = [per_inst[i][name] for i in insts]
        ax.barh(insts, vals, left=left, color=colour, label=name)
        left = [a + b for a, b in zip(left, vals)]
    ax.set_xscale("log")
    ax.set_xlabel("frei lizenzierte Records (log)")
    ax.set_title("Bestand je Institution, nach Ort und Datum")
    ax.legend(loc="lower right", frameon=False)
    _save(fig, "1-bestand.png")


def plot_fuellgrad(per_inst):
    insts = sorted(per_inst, key=lambda i: per_inst[i]["records"])[-35:][::-1]
    grid = [[per_inst[i][f] / per_inst[i]["records"] for f in FIELDS] for i in insts]
    fig, ax = plt.subplots(figsize=(9, 11))
    im = ax.imshow(grid, aspect="auto", cmap="GnBu", vmin=0, vmax=1)
    ax.set_xticks(range(len(FIELDS)), FIELDS, rotation=35, ha="right")
    ax.set_yticks(range(len(insts)), insts)
    for y, row in enumerate(grid):
        for x, v in enumerate(row):
            ax.text(x, y, f"{v:.0%}", ha="center", va="center", fontsize=6.5, color="white" if v > 0.6 else "black")
    fig.colorbar(im, ax=ax, fraction=0.03, label="Anteil der Records")
    ax.set_title("Füllgrad der Felder je Institution")
    _save(fig, "2-fuellgrad.png")


def plot_zeit(decades, per_inst):
    top = sorted(per_inst, key=lambda i: sum(decades[i].values()))[-6:][::-1]
    keys = sorted({d for inst in decades for d in decades[inst] if 1400 <= d <= 2020})
    fig, ax = plt.subplots(figsize=(12, 5))
    bottom = [0] * len(keys)
    colours = ["#005c64", ACCENT, "#7fc6cf", OCHRE, "#8c6d46", "#5f6b73"]
    for inst, colour in zip(top, colours):
        vals = [decades[inst][k] for k in keys]
        ax.bar(keys, vals, width=9, bottom=bottom, color=colour, label=inst)
        bottom = [a + b for a, b in zip(bottom, vals)]
    rest = [sum(decades[i][k] for i in decades if i not in top) for k in keys]
    ax.bar(keys, rest, width=9, bottom=bottom, color=GREY, label="übrige")
    ax.set_yscale("log")
    ax.set_xlabel("Jahrzehnt des frühesten Jahres im Datumsfeld")
    ax.set_ylabel("Records (log)")
    ax.set_title("Zeitliche Verteilung, 1400 bis 2020")
    ax.legend(frameon=False, fontsize=8, ncol=2)
    _save(fig, "3-zeit.png")


def plot_orte(places, place_uri):
    top = places.most_common(30)[::-1]
    fig, ax = plt.subplots(figsize=(9, 9))
    names = [p for p, _ in top]
    with_uri = [place_uri[p] for p, _ in top]
    without = [n - place_uri[p] for p, n in top]
    ax.barh(names, with_uri, color=ACCENT, label="mit Normdaten-URI")
    ax.barh(names, without, left=with_uri, color=GREY, label="nur Text")
    ax.set_xscale("log")
    ax.set_xlabel("Records (log), erstes Ortsfeld")
    ax.set_title("Die 30 häufigsten Ortsangaben")
    ax.legend(frameon=False, loc="lower right")
    _save(fig, "4-orte.png")


def plot_ort_zeit(places, place_time):
    top = [p for p, _ in places.most_common(25)]
    bins = sorted({b for p in top for b in place_time[p] if 1500 <= b <= 2000})
    grid = [[place_time[p][b] for b in bins] for p in top]
    fig, ax = plt.subplots(figsize=(13, 8))
    im = ax.imshow([[v if v else float("nan") for v in row] for row in grid], aspect="auto", cmap="GnBu",
                   norm=matplotlib.colors.LogNorm())
    ax.set_xticks(range(len(bins)), [str(b) for b in bins], rotation=90, fontsize=7)
    ax.set_yticks(range(len(top)), top)
    fig.colorbar(im, ax=ax, fraction=0.025, label="Records (log)")
    ax.set_title("Ort × Zeit (25-Jahres-Schritte), die 25 häufigsten Orte")
    _save(fig, "5-ort-zeit.png")


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=140)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    total, per_inst, decades, places, place_uri, place_time = scan()
    plot_bestand(per_inst)
    plot_fuellgrad(per_inst)
    plot_zeit(decades, per_inst)
    plot_orte(places, place_uri)
    plot_ort_zeit(places, place_time)
    summary = {
        "records": total,
        "institutions": len(per_inst),
        "fields": {f: sum(c[f] for c in per_inst.values()) for f in FIELDS},
        "place_date": {k: sum(c[k] for c in per_inst.values()) for k in ("Ort+Datum", "nur Datum", "nur Ort", "weder")},
        "distinct_places": len(places),
        "top_places": places.most_common(30),
        "per_institution": {i: dict(c) for i, c in sorted(per_inst.items(), key=lambda x: -x[1]["records"])},
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("records", "institutions", "fields", "place_date", "distinct_places")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
