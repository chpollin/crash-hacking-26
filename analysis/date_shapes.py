"""Export the recorded dates of S3 for the view site/date-shapes.

Each record counts once, through its primary time span in the graph, in the form
analysis.date_patterns gives its wording. A date is a pair of years. The view
draws a pair of two years as a range and a pair of one year as a year, so
"um 1870-1880" is a range here and "um 1900" is a year. A range is taken as
written, "1590-1867" on a copy included. "18. Jh." counts as 1701-1800, the
reading of the pipeline, and `words` keeps the wordings behind a frequent range.

Usage: python -X utf8 -m analysis.date_shapes > site/date-shapes/data.json
"""

import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from analysis.date_patterns import FORMS, GRAPH, date_form
from analysis.date_readings import APPROXIMATE, RANGE, RECORDS, WORKERS

ALL = "all"
WORDS_FROM = 30
WORDS_KEPT = 3
# Short names for the panels; the full names stand in the graph.
SHORT = {
    "ooe-landes-kultur-gmbh": "OÖ Landes-Kultur",
    "mak-museum-fuer-angewandte-kunst-wien": "MAK",
    "kunstsammlungen-der-akademie-der-bildenden-kuenste-wien": "Akademie der bildenden Künste",
    "sigmund-freud-museum-dokumentarchiv": "Sigmund Freud Museum",
    "wifar-wiener-filmarchiv-der-arbeiterbewegung": "Filmarchiv der Arbeiterbewegung",
    "juedisches-museum-der-stadt-wien-gmbh": "Jüdisches Museum Wien",
    "read-coop-sce": "READ-COOP",
    "internationale-gustav-mahler-gesellschaft": "Gustav Mahler Gesellschaft",
    "schaubetrieb-ofenkachelmanufaktur-erndt": "Ofenkachelmanufaktur Erndt",
    "oesterreichische-gesellschaft-fuer-mittelalter-und-neuzeitarchaeologie": (
        "Gesellschaft für Mittelalter- und Neuzeitarchäologie"
    ),
    "austrian-centre-for-digital-humanities": "Austrian Centre for Digital Humanities",
}


def years_of(form: str, span: dict | None) -> tuple[int, int]:
    """Return the pair of years a date writes, or (0, 0) without a usable date."""
    if not span:
        return 0, 0
    text = span["kp:original"].strip()
    written = RANGE.match(text)
    if form == "range" and written:
        return int(written[1]), int(written[2])
    hedged = APPROXIMATE.match(text.strip("[] "))
    if form == "approximate" and hedged:
        return int(hedged[1]), int(hedged[1])
    return span["kp:begin"], span["kp:end"]


def count(path: Path) -> tuple[Counter, Counter]:
    dates, words = Counter(), Counter()
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            node = json.loads(line)
            if node.get("@type") != "schema:CreativeWork":
                continue
            house = node["schema:provider"].removeprefix("kp:collection/")
            span = node["kp:timeSpan"]
            form = date_form(span)
            begin, end = years_of(form, span)
            dates[house, form, begin, end] += 1
            if begin != end:
                words[house, form, begin, end, span["kp:original"]] += 1
    return dates, words


def house_names() -> dict[str, str]:
    names = {}
    with (GRAPH / "entities.jsonld").open(encoding="utf-8") as handle:
        for line in handle:
            node = json.loads(line)
            if node.get("@id", "").startswith("kp:collection/"):
                slug = node["@id"].removeprefix("kp:collection/")
                names[slug] = SHORT.get(slug) or node["schema:name"]
    return names


def export(dates: Counter, words: Counter, names: dict[str, str]) -> dict:
    """Group the dates by house, the whole holding first, then by size."""
    houses: dict[str, Counter] = defaultdict(Counter)
    wordings: dict[str, dict] = defaultdict(lambda: defaultdict(Counter))
    for (house, *date), n in dates.items():
        for key in (ALL, house):
            houses[key][tuple(date)] += n
    for (house, *date, text), n in words.items():
        for key in (ALL, house):
            wordings[key][tuple(date)][text] += n
    result = []
    for key, counted in sorted(houses.items(), key=lambda i: (-i[1].total(), i[0])):
        rows = sorted(counted.items(), key=lambda i: (-i[1], i[0]))
        result.append(
            {
                "id": key,
                "name": "" if key == ALL else names[key],
                "records": counted.total(),
                "dates": [[FORMS.index(f), b, e, n] for (f, b, e), n in rows],
                "words": {
                    f"{FORMS.index(date[0])}|{date[1]}|{date[2]}": found.most_common(
                        WORDS_KEPT
                    )
                    for date, found in sorted(wordings[key].items())
                    if found.total() >= WORDS_FROM
                },
            }
        )
    return {"forms": FORMS, "houses": result}


def main() -> int:
    dates, words = Counter(), Counter()
    with ProcessPoolExecutor(WORKERS) as pool:
        for part_dates, part_words in pool.map(
            count, sorted(GRAPH.glob("records-*.jsonld"))
        ):
            dates += part_dates
            words += part_words
    result = export(dates, words, house_names())
    whole, *houses = result["houses"]
    if not whole["records"] == sum(h["records"] for h in houses) == RECORDS:
        sys.exit(f"{whole['records']} records, expected {RECORDS}")
    if backwards := [key for key in dates if key[2] > key[3]]:
        sys.exit(f"ranges that end before they begin: {backwards[:5]}")
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
