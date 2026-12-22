"""Print each count of houses beside the number of delivery routes behind it.

Houses on one route can share a system or a mapping, so a habit found in many houses may be one
decision. A count of houses is therefore only quoted together with its routes. Nine houses deliver on
more than one route. Each house counts here with its largest one, so all houses together have fewer
routes than the export (data/house-records/routes.json). The thresholds are
those of the view Institutions: none, at least half, at least 95 percent of the records.

Reads site/houses/data.json, writes nothing.

Usage: python -X utf8 -m analysis.house_routes
"""

import json
from collections import Counter
from collections.abc import Callable
from pathlib import Path

DATA = Path("site/houses/data.json")
ASKS = {"what": 1, "who": 2, "where": 4, "when": 8}
WHERE_AND_WHEN = ASKS["where"] | ASKS["when"]


def _with(house: dict, bits: int) -> int:
    """Records of a house that answer all questions in `bits`."""
    return sum(
        n for combination, n in enumerate(house["combos"]) if combination & bits == bits
    )


def main() -> None:
    houses = json.loads(DATA.read_text(encoding="utf-8"))["houses"]
    large = {
        route for route, _ in Counter(house["route"] for house in houses).most_common(2)
    }

    def line(label: str, test: Callable[[dict], bool]) -> None:
        found = [house for house in houses if test(house)]
        routes = {house["route"] for house in found}
        in_large = sum(house["route"] in large for house in found)
        records = sum(house["n"] for house in found)
        print(f"{label:<44}{len(found):>7}{len(routes):>8}{in_large:>12}{records:>11}")

    print(f"{'':<44}{'houses':>7}{'routes':>8}{'two largest':>12}{'records':>11}")
    line("all", lambda house: True)
    for name, bits in [
        *ASKS.items(),
        ("where and when", WHERE_AND_WHEN),
        ("all four", 15),
    ]:
        line(f"{name}: no record", lambda h, b=bits: _with(h, b) == 0)
        line(f"{name}: at least half", lambda h, b=bits: _with(h, b) * 2 >= h["n"])
        line(
            f"{name}: at least 95 percent",
            lambda h, b=bits: _with(h, b) * 100 >= h["n"] * 95,
        )
    for name in ("where", "when"):
        for place, meaning in enumerate(
            ("named by the field", "named in the wording", "left open")
        ):

            def most(house: dict, name: str = name, place: int = place) -> bool:
                answer = house["answers"][name]
                return (
                    bool(answer["states"][0])
                    and answer["meanings"][place] * 2 > answer["states"][0]
                )

            line(f"{name}: meaning mostly {meaning}", most)
        line(f"{name}: any link", lambda h, name=name: h["answers"][name]["linked"] > 0)


if __name__ == "__main__":
    main()
