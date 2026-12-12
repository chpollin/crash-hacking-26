"""Render the internal review PNGs from analysis.decades output."""

import argparse
import csv
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.lines import Line2D

INK = "#143447"
RUST = "#ab4606"


def draw(path, collecting):
    with (path / "comparison.csv").open(encoding="utf-8") as stream:
        data = list(csv.DictReader(stream))

    def series(name):
        return [r for r in data if r["subset"] == name]

    full = series("all")
    subset = series("without collecting" if collecting else "without pair")
    years = [int(r["decade"]) for r in full]
    if years != [int(r["decade"]) for r in subset] or years != list(
        range(1800, 2020, 10)
    ):
        raise ValueError("Incomplete decade series")
    fig = Figure(figsize=(5.4, 6.8), dpi=200)
    top, bottom = fig.subplots(2, sharex=True)
    fig.subplots_adjust(left=0.14, right=0.98, top=0.86, bottom=0.07, hspace=0.22)
    for ax in [top, bottom]:
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelsize=11, colors=INK, pad=5)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#d6e0e4", lw=0.7)
        ax.set_xlim(1794, 2016)
    top.set_ylim(0, 49000)
    top.set_yticks([0, 20000, 40000], ["0", "20.000", "40.000"])
    if collecting:
        control = series("without OÖ Landes-Kultur GmbH")
        if [(r["records"], r["place"]) for r in control] != [
            (r["records"], r["place"]) for r in subset
        ]:
            raise ValueError("Collecting and provider exclusions no longer agree")
    for group, color in [(full, "#b7c8d1"), (subset, "#d7793c")]:
        top.bar(years, [int(r["records"]) for r in group], width=8, color=color)
    bottom.set_ylim(0, 111)
    bottom.set_yticks([0, 50, 100], ["0 %", "50 %", "100 %"])
    bottom.set_xticks(range(1800, 2010, 50))
    for group, color, style in [(full, INK, "-"), (subset, RUST, "--")]:
        rates = [100 * int(r["place"]) / int(r["records"]) for r in group]
        bottom.plot(years, rates, color=color, lw=2.2, ls=style)
        j = years.index(2000 if collecting else 1900)
        bottom.scatter(
            years[j], rates[j], s=42, color=color, zorder=3, edgecolors="white"
        )

    def label(ax, x, y, t, color=INK, align="center"):
        ax.text(x, y, t, color=color, ha=align, va="bottom", fontsize=12, weight="bold")

    for y, c, ls in [(0.958, INK, "-"), (0.912, RUST, "--")]:
        fig.add_artist(
            Line2D(
                [0.025, 0.115],
                [y, y],
                transform=fig.transFigure,
                color=c,
                ls=ls,
                lw=2.2,
            )
        )
    fig.text(
        0.14, 0.945, "Alle (volle Säulenhöhe)", color=INK, fontsize=13, weight="bold"
    )
    fig.text(
        0.14,
        0.9,
        "Ohne OÖ Landes-Kultur (Sammeljahr)"
        if collecting
        else "Ohne Wienbibliothek und Wien Museum",
        color=RUST,
        fontsize=12,
        weight="bold",
    )

    def count(group, year):
        return f"{int(group[years.index(year)]['records']):,}".replace(",", ".")

    def rate(group, year):
        r = group[years.index(year)]
        return f"{100 * int(r['place']) / int(r['records']):.1f} %".replace(".", ",")

    label(top, 1900, 44500, count(full, 1900))
    label(top, 1795, 31000, "Datensätze", INK, "left")
    label(bottom, 1795, 87, "Mit Ortsangabe", INK, "left")
    if collecting:
        label(top, 2000, 22100, count(full, 2000))
        label(top, 2000, 2600, count(subset, 2000), RUST)
        label(bottom, 2000, 98, rate(subset, 2000), RUST)
        label(bottom, 1995, 6, rate(full, 2000))
    else:
        label(top, 1900, 11000, count(subset, 1900), "#893804")
        label(bottom, 1900, 72, rate(full, 1900))
        label(bottom, 1900, 23, rate(subset, 1900), RUST)
    fig.savefig(path / ("collecting.png" if collecting else "pair.png"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    folder = parser.parse_args().path
    for flag in (False, True):
        draw(folder, flag)
