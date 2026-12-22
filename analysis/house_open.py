"""Compare the four house questions between the whole export and the open subset S3.

The counts of the houses cover every record, the graph of the Cube only those whose aggregation
carries the Public Domain Mark or CC0. This script applies one set of rules to both, so a
difference comes from the records and not from the rules. The last column gives the shares each
house has in the whole export, weighted by its number of open records. Where it lies close to the
open share, the change comes mostly from which houses are in the subset.

Reads data/house-records/ and data/house-fields/*.ids, writes nothing.

Usage: python -X utf8 -m analysis.house_open
"""

import re
import sys
from collections import Counter, defaultdict

from analysis.house_records import QUESTIONS, RECORDS
from analysis.house_typical import _masks

HEAD = re.compile(
    r'\{"id": "([^"]+)", "house": ("(?:[^"\\]|\\.)*"), "open": (true|false)'
)
# S3 in knowledge/data.md and the 21 records of the Akademie that name CC0 and CC BY in one value.
OPEN_RECORDS = 770_282 + 21


def main() -> None:
    masks = _masks()
    whole: dict[str, Counter] = defaultdict(Counter)
    opened: dict[str, Counter] = defaultdict(Counter)
    for path in sorted(RECORDS.glob("part-*.jsonl")):
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                name, house, is_open = HEAD.match(line).groups()
                whole[house][masks[name]] += 1
                if is_open == "true":
                    opened[house][masks[name]] += 1
    everything = sum(counts.total() for counts in whole.values())
    total = sum(counts.total() for counts in opened.values())
    if total != OPEN_RECORDS:
        sys.exit(f"{total} open records, expected {OPEN_RECORDS}")
    print(
        f"{len(whole)} houses with {everything} records, {len(opened)} with {total} open ones"
    )

    def having(counts: Counter, bits: int) -> int:
        return sum(n for mask, n in counts.items() if mask & bits == bits)

    bits_of = {name: 1 << place for place, name in enumerate(QUESTIONS)}
    bits_of |= {"where and when": bits_of["where"] | bits_of["when"], "all four": 15}
    print(
        f"{'':<16}{'whole':>16}{'open':>16}{'reweighted':>12}{'open houses with none':>24}"
    )
    for name, bits in bits_of.items():
        a = sum(having(counts, bits) for counts in whole.values())
        b = sum(having(counts, bits) for counts in opened.values())
        weighted = sum(
            having(whole[house], bits) / whole[house].total() * counts.total()
            for house, counts in opened.items()
        )
        none = sum(having(counts, bits) == 0 for counts in opened.values())
        print(
            f"{name:<16}{a:>9} {a / everything:>6.1%}{b:>9} {b / total:>6.1%}"
            f"{weighted / total:>12.1%}{none:>24}"
        )


if __name__ == "__main__":
    main()
