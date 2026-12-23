"""Choose one real object per house that shows how its records usually look.

A house answers the four questions what, who, where and when in up to sixteen combinations.
The object comes from the most frequent one, so its blanks are the usual blanks of the house.
Among these records one with an image that may be shown and a short telling title is preferred, the id
breaks a tie. The wordings are read with the rules of house_what, house_who, house_where and
house_when, so the page never shows a value the counts do not know.

Reads data/house-records/, data/house-fields/*.ids and, for the images, the export itself.
Writes data/house-fields/typical.json, {house: {"id", "title", "values", "open", "image", "records"}}.
`values` holds one wording or null per question, `open` names the questions whose value does not
say what it stands for, by the rules of the counts, `image` its address, rights and credit or
null, `records` the number of records with the same combination.

Usage: python -X utf8 -m analysis.house_typical
"""

import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from analysis import house_what, house_when, house_where, house_who
from analysis.house_records import (
    OPEN_RIGHTS,
    QUESTIONS,
    RESULTS,
    WORKERS,
    _chunks,
    addresses,
    maker_roles,
    map_parts,
    read_part,
    texts,
)
from pipeline._common import slugify

TARGET = RESULTS / "typical.json"
CANDIDATES = 40
# The rule of the workspace for a preview (previewRights in site/workspace/record-detail.js):
# free images, and those under a licence that asks for a credit where the record gives one.
CREDITED = re.compile(r"creativecommons\.org/licenses/by(-nc)?(-sa|-nd)?/")
# One house grants a licence and adds that the picture may not be reused without its consent.
RESERVED = re.compile(r"ohne Absprache", re.IGNORECASE)
# The servers of the Wien Museum and the Belvedere refuse their images to other sites, and
# Phaidra answers with a page. Checked in the browser on 22 December 2026.
NOT_EMBEDDABLE = re.compile(
    r"https://(sammlung\.wienmuseum\.at|sammlung\.belvedere\.at|phaidra\.univie\.ac\.at)/"
)
LONG_VALUE = 48


def _rank(record: dict) -> tuple:
    title = next(iter(texts(record["cho"].get("title"))), "")
    return not record["open"], not 6 <= len(title) <= 60, record["id"]


def _outline(path: Path) -> list[tuple[str, str, tuple]]:
    return [(r["id"], r["house"], _rank(r)) for r in read_part(path)]


def _masks() -> Counter:
    masks = Counter()
    for bit, question in enumerate(QUESTIONS):
        for name in (RESULTS / f"{question}.ids").read_text(encoding="utf-8").split():
            masks[name] += 1 << bit
    return masks


def _images(job: tuple[list[bytes], frozenset[str]]) -> dict[str, tuple[dict, dict]]:
    """Return per wanted record its content and its image, if it may be shown."""
    lines, wanted = job
    found = {}
    for line in lines:
        head = re.match(rb'\{"kp_id": "([^"]+)"', line)
        if not head or head[1].decode() not in wanted:
            continue
        record = json.loads(line)
        content = record["content"]
        shown = content.get("isShownBy")
        shown = shown if isinstance(shown, dict) else {"id": shown}
        # The rights of the image come first, those of the record hold where it has none.
        rights = list(addresses(shown.get("edmRights") or content.get("edmRights")))
        image = None
        # A film delivers the address of its player here.
        url = shown.get("id") or ""
        pictured = content["aggregatedCHO"].get("edmType") == "IMAGE"
        pictured = pictured and not NOT_EMBEDDABLE.match(url)
        if url.startswith("https://") and len(rights) == 1 and pictured:
            named = texts(shown.get("dcRights")) + texts(shown.get("creator"))
            credit = next(iter(named), "")
            free = OPEN_RIGHTS.search(rights[0]) and "%3A" not in rights[0]
            licensed = credit and CREDITED.search(rights[0])
            if (free or licensed) and not RESERVED.search(credit):
                image = {"url": url, "rights": rights[0], "credit": credit}
        found[record["kp_id"]] = (content["aggregatedCHO"], image)
    return found


def _what(house: str, cho: dict) -> str | None:
    words = [
        word
        for field in house_what.FIELDS
        for word in house_what.wordings(cho.get(field))
    ]
    known = [word for word in words if house_what.form_of(word) != "unknown"]
    return min(
        known,
        key=lambda word: house_what.ORDER.index(house_what.form_of(word)),
        default=None,
    )


def _where(house: str, cho: dict) -> str | None:
    # The role stands before the place in the record. Without it the value would look unexplained.
    made = [
        f"{role.role}: {role.place}"
        for role in maker_roles(house, cho)
        if role.place and not house_where.is_unknown(role.place)
    ]
    labels = [value.label for value in house_where._values(cho, "spatial")]
    if slugify(house) not in house_where.COVERAGE_NOT_PLACE:
        labels += [
            value.label
            for value in house_where._values(cho, "coverage")
            if not house_where.coverage_is_date(value.label)
        ]
    known = [label for label in labels if not house_where.is_unknown(label)]
    return next(
        (label for label in known if house_where.place_form(label) != "other"),
        next(iter([*known, *made]), None),
    )


def _values(house: str, cho: dict, mask: int, known: house_who.Words) -> list:
    who = house_who.read_record(cho, known)
    when = house_when.read_record(slugify(house), house_when.dates_of(cho))[0]
    read = [
        _what(house, cho),
        who["best"][1].wording if "best" in who else None,
        _where(house, cho),
        when.wording if when else None,
    ]
    return [value if mask >> bit & 1 else None for bit, value in enumerate(read)]


def _open(house: str, cho: dict, values: list, known: house_who.Words) -> list[str]:
    """The answered questions that the record leaves open, counted as in the three analyses."""
    reading = house_when.read_record(slugify(house), house_when.dates_of(cho))[0]
    times = [role.time for role in maker_roles(house, cho)]
    left = {
        "who": values[1] is not None
        and house_who.read_record(cho, known)["meaning"] == "open",
        "where": values[2] is not None
        and not house_where.says_role(house_where.record_values(house, cho)),
        "when": values[3] is not None
        and reading.meaning == "open"
        and not house_when.role_repeats(reading, times),
    }
    return [question for question, silent in left.items() if silent]


def build() -> dict:
    masks = _masks()
    records = [row for part in map_parts(_outline) for row in part]
    combinations = defaultdict(Counter)
    for name, house, _ in records:
        combinations[house][masks[name]] += 1
    usual = {
        house: min(counts, key=lambda mask: (-counts[mask], -mask))
        for house, counts in combinations.items()
    }
    pools = defaultdict(list)
    for name, house, rank in records:
        if masks[name] == usual[house]:
            pools[house].append(rank)
    chosen = {
        house: [rank[-1] for rank in sorted(pool)[:CANDIDATES]]
        for house, pool in pools.items()
    }
    wanted = frozenset(name for names in chosen.values() for name in names)
    contents = {}
    with ProcessPoolExecutor(WORKERS) as pool:
        for found in pool.map(_images, ((lines, wanted) for lines in _chunks())):
            contents.update(found)
    known = house_who.learn_words()
    result = {}
    for house, names in sorted(chosen.items()):
        mask = usual[house]
        options = []
        for place, name in enumerate(names):
            cho, image = contents[name]
            values = _values(house, cho, mask, known)
            assert all(
                (value is not None) == bool(mask >> bit & 1)
                for bit, value in enumerate(values)
            ), (house, name, mask, values)
            long = sum(len(value or "") > LONG_VALUE for value in values)
            title = next(iter(texts(cho.get("title"))), "")
            options.append(((not image, long, place), name, title, values, image))
        _, name, title, values, image = min(options)
        result[house] = {
            "id": name,
            "title": title,
            "values": values,
            "open": _open(house, contents[name][0], values, known),
            "image": image,
            "records": combinations[house][mask],
        }
    return result


def main() -> None:
    result = build()
    text = json.dumps(result, ensure_ascii=False, indent=1)
    TARGET.write_text(text, encoding="utf-8")
    images = sum(bool(row["image"]) for row in result.values())
    print(f"{len(result)} houses, {images} with an image, in {TARGET}")


if __name__ == "__main__":
    main()
