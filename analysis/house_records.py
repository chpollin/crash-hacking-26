"""Read every record of the Kulturpool export the same way for the four house questions.

The analyses house_what, house_who, house_where and house_when ask the same things of
every house. Does the record answer the question, how is the answer written, who says
what it means, and does it link to an authority. This module gives them one reading of
the export, one contract for their results and one check of the sums.

`build` unpacks data/raw/records_export_full.tar.gz into data/house-records/*.jsonl,
one line per record with the keys id, house, open, link and cho. `open` marks the records
under the Public Domain Mark or CC0 on the aggregation. These are the subset S3 of the project and
21 records of the Akademie that name CC BY beside CC0 (knowledge/data.md, Rights).
It also writes data/house-records/routes.json, the pipeline through which Kulturpool takes
in each house, as {house: {pipeline: records}}. Houses on one route can share a system or a mapping, so their habits are no
independent observations.

A result file data/house-fields/<question>.json has this form:

    {"question": "when",
     "forms": [{"key", "en", "de", "rule"}],      most specific first, at most five
     "meanings": [{"key", "en", "de", "rule"}],   named by the field, named in the wording, open
     "houses": {house: {
        "n": records, "filled": usable answers, "unknown": the record says it is unknown,
        "aside": a value that answers another question, "empty": nothing,
        "forms": {key: records},                  adds up to filled
        "meanings": {key: records},               adds up to filled, or {} when not decidable
        "fields": {field: records},               one record can count in several fields
        "linked": {"any": records, vocabulary: records},
        "top": [[value, records]],                at most ten
        "examples": [{"form", "field", "value", "title", "id"}],  at most two per form
        "detail": free}}}

A second file data/house-fields/<question>.ids holds the ids of the filled records, one
per line, sorted, so that the questions can be combined record by record.

Usage: python -X utf8 -m analysis.house_records
"""

import json
import re
import sys
import tarfile
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

EXPORT = Path("data/raw/records_export_full.tar.gz")
RECORDS = Path("data/house-records")
RESULTS = Path("data/house-fields")
ROUTES = RECORDS / "routes.json"
QUESTIONS = ("what", "who", "where", "when")
STATES = ("filled", "unknown", "aside", "empty")
WORKERS = 6
CHUNK = 20_000
OPEN_RIGHTS = re.compile(r"creativecommons\.org/publicdomain/(mark|zero)/")
VOCABULARIES = {
    "GND": re.compile(r"d-nb\.info/gnd/"),
    "GeoNames": re.compile(r"geonames\.org/"),
    "AAT": re.compile(r"vocab\.getty\.edu/(?:page/)?aat/"),
    "ULAN": re.compile(r"vocab\.getty\.edu/(?:page/)?ulan/"),
    "Iconclass": re.compile(r"iconclass\.org/"),
    "Wikidata": re.compile(r"wikidata\.org/"),
    "VIAF": re.compile(r"viaf\.org/"),
    "ARCHE": re.compile(r"arche\.acdh\.oeaw\.ac\.at/"),
}


def items(value: object) -> Iterator[object]:
    """Yield the single values of a field, which the export writes alone or as a list."""
    if isinstance(value, list):
        for item in value:
            yield from items(item)
    elif value not in (None, "", {}):
        yield value


def texts(value: object) -> list[str]:
    """Return the readable wordings of a field: literals and labels, no identifiers.

    One value can carry its label in several languages. All of them are returned, so a
    count per record has to deduplicate.
    """
    found = []
    for item in items(value):
        if isinstance(item, str):
            wording = item
        elif isinstance(item, (int, float)):
            wording = str(item)
        elif "@value" in item:
            wording = str(item["@value"])
        else:
            found += texts(item.get("prefLabel"))
            continue
        if wording.strip() and not wording.startswith(("http://", "https://")):
            found.append(wording.strip())
    return found


def addresses(value: object) -> Iterator[str]:
    """Yield every web address in a field, in links and identifiers of its entities too."""
    for item in items(value):
        if isinstance(item, str):
            if item.startswith(("http://", "https://")):
                yield item
        elif isinstance(item, dict):
            for part in item.values():
                yield from addresses(part)


def vocabularies(value: object) -> set[str]:
    """Name the authority vocabularies a field links to."""
    return {
        name
        for link in addresses(value)
        for name, rule in VOCABULARIES.items()
        if rule.search(link)
    }


# "Joseph Ulrich Danhauser (Entwurf: Wien, 1814-1829)". Only this house writes places and
# years into the label of a maker. Elsewhere the same brackets hold other names ("auch: …").
ROLES_AT_MAKER = frozenset({"MAK - Museum für angewandte Kunst, Wien"})
ROLE_AT_MAKER = re.compile(r"\(([^():]{2,80}):\s*([^()]*(?:\([^()]*\)[^()]*)*)\)\s*$")


@dataclass(frozen=True)
class MakerRole:
    """What the label of a maker says about the part they had: role, place and time."""

    field: str
    role: str
    place: str
    time: str


def maker_roles(house: str, cho: dict) -> list[MakerRole]:
    """Read role, place and time from the labels of makers, in the house that writes them there."""
    if house not in ROLES_AT_MAKER:
        return []
    found = []
    for field in ("creator", "contributor", "publisher"):
        for label in texts(cho.get(field)):
            if not (match := ROLE_AT_MAKER.search(label)):
                continue
            parts = [part.strip() for part in match[2].split(",") if part.strip()]
            # The place comes first. Everything from the first part with a figure on is time.
            first = next(
                (i for i, part in enumerate(parts) if re.search(r"\d", part)),
                len(parts),
            )
            found.append(
                MakerRole(
                    field,
                    match[1].strip(),
                    ", ".join(parts[:first]),
                    ", ".join(parts[first:]),
                )
            )
    return found


def _unpack(job: tuple[int, list[bytes]]) -> Counter:
    number, lines = job
    routes = Counter()
    with (RECORDS / f"part-{number:04}.jsonl").open("w", encoding="utf-8") as out:
        for line in lines:
            record = json.loads(line)
            content = record["content"]
            rights = " ".join(addresses(content.get("edmRights")))
            row = {
                "id": record["kp_id"],
                "house": texts(content["dataProvider"])[0],
                "open": bool(OPEN_RIGHTS.search(rights)),
                "link": next(addresses(content.get("isShownAt")), None),
                "cho": content["aggregatedCHO"],
            }
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            routes[row["house"], record["pipeline_id"]] += 1
    return routes


def _chunks() -> Iterator[list[bytes]]:
    with tarfile.open(EXPORT, "r|gz") as archive:
        for member in archive:
            handle = archive.extractfile(member) if member.isfile() else None
            while handle and (lines := list(islice(handle, CHUNK))):
                yield [line for line in lines if line.strip()]


def build() -> int:
    if not EXPORT.exists():
        sys.exit(
            f"{EXPORT} is missing. Download the nightly export first (knowledge/api.md)."
        )
    RECORDS.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(WORKERS) as pool:
        counts = sum(pool.map(_unpack, enumerate(_chunks())), Counter())
    routes: dict[str, dict[str, int]] = defaultdict(dict)
    for (house, route), n in sorted(counts.items()):
        routes[house][route] = n
    ROUTES.write_text(
        json.dumps(routes, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return counts.total()


def read_part(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def map_parts(count: Callable[[Path], object]) -> Iterable[object]:
    """Apply a top-level function to every part in parallel and return the partial results."""
    parts = sorted(RECORDS.glob("part-*.jsonl"))
    if not parts:
        sys.exit(
            f"{RECORDS} is empty. Run python -X utf8 -m analysis.house_records first."
        )
    with ProcessPoolExecutor(WORKERS) as pool:
        return list(pool.map(count, parts))


def check(result: dict) -> None:
    """Stop when a result breaks the contract in the head of this module."""
    forms = {form["key"] for form in result["forms"]}
    meanings = {meaning["key"] for meaning in result["meanings"]}
    assert result["question"] in QUESTIONS and len(forms) <= 5
    for name, house in result["houses"].items():
        assert sum(house[state] for state in STATES) == house["n"], (name, "states")
        assert sum(house["forms"].values()) == house["filled"], (name, "forms")
        assert set(house["forms"]) <= forms and set(house["meanings"]) <= meanings, (
            name,
            "keys",
        )
        assert (
            not house["meanings"] or sum(house["meanings"].values()) == house["filled"]
        ), (name, "meanings")
        assert max([0, *house["linked"].values()]) <= house["n"], (name, "linked")
        assert len(house["top"]) <= 10, (name, "top")


def write(result: dict, filled: Iterable[str]) -> None:
    check(result)
    ids = sorted(filled)
    assert (
        len(ids)
        == len(set(ids))
        == sum(house["filled"] for house in result["houses"].values())
    )
    RESULTS.mkdir(parents=True, exist_ok=True)
    name = result["question"]
    (RESULTS / f"{name}.ids").write_text("\n".join(ids) + "\n", encoding="utf-8")
    text = json.dumps(result, ensure_ascii=False, indent=1)
    (RESULTS / f"{name}.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    print(f"{build():,} records in {RECORDS}")
