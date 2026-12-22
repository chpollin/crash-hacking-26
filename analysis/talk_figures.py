"""Draw the figures for the talk of 28 January 2027 from the counts of the view Institutions.

Each figure makes one statement in German and is understood without the tool. Where a figure counts
houses, a square is a house, whatever its size. Every number is computed here from
site/houses/data.json, none is typed in. The figures name no house, because a single house should not
be exposed, and they say what Kulturpool received, which can be less than a house knows.

Writes one SVG of 1920 x 1080 per figure. scripts/svg-to-png.cjs turns them into PNG.

Usage: python -X utf8 -m analysis.talk_figures OUTPUT
"""

import json
import sys
from collections import Counter
from html import escape
from pathlib import Path

DATA = Path("site/houses/data.json")
ANSWERS = {"what": 1, "who": 2, "where": 4, "when": 8}
PLACE_AND_TIME = ANSWERS["where"] | ANSWERS["when"]
# The colours of the four questions in site/houses, so the talk and the tool look alike.
COLOUR = {"what": "#5b4a9e", "who": "#b8641c", "where": "#1a8f7a", "when": "#3f86d6"}
INK, MUTED, LINE = "#1d232b", "#55606e", "#7b8794"
# Between the colours of place and time.
BOTH = "#2b8ba8"
SMALL = 1000
SIZE, STEP = 22, 28


def german(number: int) -> str:
    return f"{number:,}".replace(",", ".")


def percent(part: int, whole: int) -> str:
    return f"{round(100 * part / whole)} %"


def text(
    x: float,
    y: float,
    words: str,
    size: int = 32,
    fill: str = INK,
    weight: int = 400,
    anchor: str = "start",
) -> str:
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{escape(words)}</text>'


def square(x: float, y: float, colour: str, degree: int, size: int = SIZE) -> str:
    """Degree 0 is hollow, 1 is light, 2 is full."""
    if degree == 0:
        return f'<rect x="{x + 1}" y="{y + 1}" width="{size - 2}" height="{size - 2}" rx="3" fill="#fff" stroke="{LINE}" stroke-width="2"/>'
    opacity = 1 if degree == 2 else 0.4
    return f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="3" fill="{colour}" fill-opacity="{opacity}"/>'


def block(
    x: float,
    y: float,
    count: int,
    high: int,
    colour: str,
    degree: int,
    size: int = SIZE,
    step: int = STEP,
) -> tuple[str, float]:
    """Squares in columns of `high`, and the x at which the next block can begin."""
    drawn = "".join(
        square(x + k // high * step, y + k % high * step, colour, degree, size)
        for k in range(count)
    )
    return drawn, x + -(-count // high) * step


def page(title: list[str], body: list[str], source: list[str]) -> str:
    head = [
        text(100, 120 + 68 * k, line, 56, weight=700) for k, line in enumerate(title)
    ]
    foot = [text(100, 1002, source[0], 26), text(100, 1042, source[1], 22, MUTED)]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080" font-family="Inter, Segoe UI, sans-serif">'
        '<rect width="1920" height="1080" fill="#fff"/>'
        + "\n".join([*head, *body, *foot])
        + "</svg>\n"
    )


def given(house: dict, bits: int) -> int:
    """Objects of a house that answer all questions in `bits`."""
    return sum(n for mask, n in enumerate(house["combos"]) if mask & bits == bits)


def degrees(houses: list[dict], bits: int) -> list[int]:
    """Houses that answer for at least half of their objects, for fewer, and for none."""
    count = Counter(
        2 if given(h, bits) * 2 >= h["n"] else 1 if given(h, bits) else 0
        for h in houses
    )
    result = [count[2], count[1], count[0]]
    assert sum(result) == len(houses)
    return result


def key(x: float, y: float, colour: str, labels: tuple[str, str, str]) -> str:
    parts = []
    for degree, label in zip((2, 1, 0), labels, strict=True):
        parts += [square(x, y - 22, colour, degree), text(x + 36, y, label, 28, MUTED)]
        x += 36 + len(label) * 14.6 + 50
    return "".join(parts)


HALF = (
    "bei mindestens der Hälfte der Objekte",
    "bei weniger Objekten",
    "bei keinem Objekt",
)


def rows(
    houses: list[dict],
    asks: list[tuple[str, str, str]],
    x: float,
    y: float,
    high: int,
    distance: float,
    size: int,
    step: int,
) -> list[str]:
    """One row of squares per question, with the number of houses above each block."""
    parts = []
    for name, label, gloss in asks:
        parts += (
            [
                text(100, y + 42, label, 44, weight=700),
                text(100, y + 80, gloss, 26, MUTED),
            ]
            if label
            else []
        )
        at = x
        for degree, count in zip(
            (2, 1, 0), degrees(houses, ANSWERS[name]), strict=True
        ):
            if count:
                drawn, end = block(at, y, count, high, COLOUR[name], degree, size, step)
                parts += [text(at, y - 12, str(count), 30, weight=600), drawn]
                at = max(end, at + 48) + 26
        y += distance
    return parts


def main(out: Path) -> None:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    houses = data["houses"]
    objects = sum(h["n"] for h in houses)
    year, month, day = data["export"].split("-")
    origin = (
        f"Quelle: Kulturpool, Export vom {int(day)}.{int(month)}.{year}, {german(len(houses))} Häuser, {german(objects)} Objekte. "
        "Eigene Auszählung. Heutige Standorte und Orte im Beschreibungstext zählen nicht."
    )
    unit = "Ein Quadrat ist ein Haus. Gezählt ist, was in Kulturpool ankommt. Ein Haus kann mehr wissen."
    asks = [
        ("what", "Was", "Art des Objekts"),
        ("when", "Wann", "Datierung"),
        ("where", "Wo", "Ort"),
        ("who", "Wer", "Person, Werkstatt"),
    ]
    figures = {}

    figures["1-was-wann-wo-wer"] = page(
        ["Was und Wann kommen in Kulturpool meist an.", "Wo und Wer fehlen oft."],
        [key(440, 262, MUTED, HALF), *rows(houses, asks, 440, 340, 4, 162, SIZE, STEP)],
        [unit, origin],
    )

    small = [h for h in houses if h["n"] < SMALL]
    large = [h for h in houses if h["n"] >= SMALL]
    body = [key(440, 262, MUTED, HALF)]
    for x, group, label in (
        (
            440,
            small,
            f"{len(small)} Häuser mit weniger als {german(SMALL)} Objekten in Kulturpool",
        ),
        (1350, large, f"{len(large)} Häuser mit mehr"),
    ):
        body.append(text(x, 335, label, 30, weight=700))
        shown = asks if group is small else [(name, "", "") for name, _, _ in asks]
        body += rows(group, shown, x, 400, 4, 146, 20, 25)
    figures["2-kleine-haeuser"] = page(
        ["Von kleinen Häusern kommt die Zeit meist an,", "die Person nur selten."],
        body,
        [unit, origin],
    )

    both = degrees(houses, PLACE_AND_TIME)
    body, x = [], 100.0
    for degree, count, label in zip((2, 1, 0), both, HALF, strict=True):
        drawn, end = block(x, 430, count, 7, BOTH, degree, 48, 56)
        body += [
            text(x, 360, f"{count} Häuser", 48, weight=700),
            text(x, 404, label, 28, MUTED),
            drawn,
        ]
        x = max(end, x + 14.6 * len(label)) + 40
    assert 0.45 < both[2] / len(houses) < 0.5
    figures["3-ort-und-zeit"] = page(
        [
            "Von fast der Hälfte der Häuser kommt kein Objekt",
            "mit Ort und Zeit zugleich in Kulturpool an.",
        ],
        [
            *body,
            text(
                100,
                915,
                "Auf einer Karte mit Zeitachse, wie im Space Time Cube, braucht ein Objekt beide Angaben.",
                32,
            ),
        ],
        [unit, origin],
    )

    where = [h["answers"]["where"] for h in houses]
    placed = sum(a["states"][0] for a in where)
    by_field, by_wording, left_open = (
        sum(a["meanings"][k] for a in where) for k in range(3)
    )
    assert by_field + by_wording + left_open == placed
    assert 0.78 < left_open / placed < 0.82
    assert max(a["meanings"][1] for a in where) / by_wording > 0.95
    largest = max(where, key=lambda a: a["meanings"][1])
    others = [a for a in where if a is not largest]
    assert sum(a["meanings"][2] for a in others) > 0.95 * sum(
        a["states"][0] for a in others
    )
    share = round(100 * left_open / placed)
    body = [
        text(
            100,
            265,
            f"Die 100 Quadrate stehen für alle {german(placed)} Objekte, zu denen ein Ort angekommen ist.",
            28,
            MUTED,
        )
    ]
    body += [
        square(
            100 + k % 10 * 60,
            320 + k // 10 * 60,
            COLOUR["where"],
            2 if k >= share else 1,
            50,
        )
        for k in range(100)
    ]
    body += [
        text(800, 365, f"{share} von 100", 64, weight=700),
        text(800, 415, "Es steht nur der Ort da, zum Beispiel", 32),
        text(800, 485, "„Wien“", 52, weight=700),
        text(
            800, 540, "Dort entworfen, gefunden oder dargestellt? Das bleibt offen.", 32
        ),
        text(800, 685, f"{100 - share} von 100", 64, COLOUR["where"], 700),
        text(800, 735, "Es steht dabei, was der Ort bedeutet, zum Beispiel", 32),
        text(800, 805, "„Entwurf: Wien“", 52, weight=700),
        text(
            800,
            860,
            "Fast alle aus einem einzigen Haus. Sonst bleibt es meist offen.",
            32,
        ),
    ]
    figures["4-wofuer-steht-der-ort"] = page(
        ["Bei vier von fünf Objekten mit Ort bleibt offen,", "was der Ort bedeutet."],
        body,
        [
            "Gezählt ist, was in Kulturpool ankommt. Große Sammlungen zählen nach Objekten stärker als kleine.",
            origin,
        ],
    )

    routes = Counter(h["route"] for h in houses)
    (first, _), (second, _) = routes.most_common(2)
    assert not any(given(h, ANSWERS["where"]) for h in houses if h["route"] == second)
    body = [key(100, 262, MUTED, HALF)]
    x = 100.0
    for group, label in (
        ([h for h in houses if h["route"] == first], "Gemeinsame Lieferung A"),
        ([h for h in houses if h["route"] == second], "Gemeinsame Lieferung B"),
        (
            [h for h in houses if h["route"] not in (first, second)],
            "Alle anderen Lieferungen",
        ),
    ):
        most, fewer, silent = degrees(group, ANSWERS["where"])
        body += [
            text(x, 370, label, 36, weight=700),
            text(x, 412, f"{len(group)} Häuser, {silent} ohne Ort", 28, MUTED),
        ]
        end = x
        for degree, count in ((2, most), (1, fewer), (0, silent)):
            drawn, end = block(end, 445, count, 7, COLOUR["where"], degree, 44, 54)
            body.append(drawn)
        x = max(end, x + 440) + 80
    figures["5-gemeinsame-lieferung"] = page(
        [
            "Viele Häuser liefern ihre Daten gemeinsam mit anderen.",
            "In einer dieser Lieferungen fehlt überall der Ort.",
        ],
        [
            *body,
            text(
                100,
                890,
                "Ob der Ort schon im Haus fehlt oder erst bei der Übergabe, zeigen die Daten nicht.",
                32,
            ),
            text(100, 934, "Wer gemeinsam liefert, kann es gemeinsam prüfen.", 32),
        ],
        [unit, origin],
    )

    out.mkdir(parents=True, exist_ok=True)
    for name, svg in figures.items():
        (out / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
        print(out / f"{name}.svg")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
