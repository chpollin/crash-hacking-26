"""Project searchable metadata and write versioned lexical search shards.

The flat workspace pipeline calls this module during the same validated record
walk that produces the object and detail indexes. Posting lists nominate
candidates, and object pages retain the source text for matching and display.
The aliases are a small authority-attested query expansion, independent of
person assertions in the graph.
"""

from __future__ import annotations

import re
import unicodedata
from array import array
from collections import Counter
from collections.abc import Callable
from heapq import nlargest

from pipeline.values import texts

SCHEMA_VERSION = 1
PAGE_SIZE = 512
DIRECT_PAGE_SIZE = 4096
# This query spread 70,730 S3 postings across 1,004 of 1,505 generic pages.
_DIRECT_TERMS = ("wien",)
_WORD = re.compile(r"[^\W_]+")
_UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_ACCEPTED = frozenset({"asserted", "confirmed"})
_ALIAS_SOURCE = "https://www.deutsche-biographie.de/gnd118560034.html"
# The authority attests “Carl der Große”. The ss spelling folds to the same term.
_ALIAS_LABELS = (
    "Karl der Große",
    "Carl der Grosse",
    "Carolus Magnus",
    "Karolus Magnus",
    "Karl I. der Große",
    "Charlemagne",
)
_INFLECTED_NAMES = (
    "Karl des Großen",
    "Karls des Großen",
    "Karl den Großen",
    "Karl dem Großen",
    "Carl des Großen",
    "Carls des Großen",
    "Carl den Großen",
    "Carl dem Großen",
)
_OMIT_SUGGESTIONS = frozenset(
    {"anonymous", "anonym", "keine angabe", "n. n.", "n.n.", "unbekannt", "unknown"}
)


def _words(text: str) -> list[str]:
    if not text.isascii():
        text = "".join(
            char
            for char in unicodedata.normalize("NFKD", text)
            if not unicodedata.category(char).startswith("M")
        )
    return _WORD.findall(text.lower().replace("ß", "ss"))


def _bucket(term: str) -> str:
    # FNV-1a modulo 256 is the low byte of the normal 32-bit hash.
    code = 197
    for byte in term.encode("utf-8"):
        code = ((code ^ byte) * 147) & 255
    return f"{code:02x}"


_NAMES = tuple(" ".join(_words(name)) for name in (*_ALIAS_LABELS, *_INFLECTED_NAMES))
_NAME_PATTERN = re.compile(
    r"(?<!\S)(?:" + "|".join(map(re.escape, _NAMES)) + r")(?!\S)"
)
_NAME_STARTS = frozenset(name.split()[0] for name in _NAMES)


def _unique(values: list[str], exclude: str | None = None) -> list[str]:
    return list(dict.fromkeys(value for value in values if value != exclude))


def _plottable(claim: dict) -> bool:
    return (
        claim["role"] == "depicted"
        and bool(claim["id"])
        and claim["status"] in _ACCEPTED
        and claim["identityStatus"] in _ACCEPTED
        and type(claim["lat"]) in (int, float)
        and abs(claim["lat"]) <= 90
        and type(claim["lon"]) in (int, float)
        and abs(claim["lon"]) <= 180
    )


def project(row: dict, detail: dict, source: dict | None, raw: dict | None) -> list:
    """Keep verbatim searchable fields alongside the shared navigation metadata."""
    source = source or {}
    cho = raw["content"]["aggregatedCHO"] if raw is not None else {}
    original = detail["originalFields"]
    people = [
        claim["value"]
        for claim in detail["people"]
        if claim["origin"] == "institution"
        and claim.get("sourceField") in {"creator", "contributor", "subject"}
        and isinstance(claim.get("value"), str)
        and claim["value"].strip()
    ]
    for field in ("creator", "contributor"):
        people.extend(texts(cho.get(field)) or texts(original.get(field)))
    time = row["time"] or {}
    start, end = time.get("start"), time.get("end")
    dated = type(start) is int and type(end) is int and start <= end
    mapped = any(_plottable(claim) for claim in row["places"])
    return [
        row["id"],
        row["collectionId"],
        row["title"],
        row["types"],
        start if dated else None,
        end if dated else None,
        _unique(people),
        _unique(
            texts(cho.get("subject"))
            or texts(source.get("subject"))
            or texts(original.get("subject"))
        ),
        _unique(texts(cho.get("description")) or texts(source.get("description"))),
        _unique(
            texts(cho.get("identifier"))
            + texts(source.get("identifier"))
            + texts((raw or {}).get("src_id") or source.get("srcId")),
            row["id"],
        ),
        mapped,
        mapped and dated and time.get("status") in _ACCEPTED,
        _unique(texts(cho.get("title")) or texts(source.get("title")), row["title"]),
    ]


def _terms(row: list) -> set[str]:
    record_id = row[0].lower()
    terms = {record_id} if _UUID.fullmatch(record_id) else set(_words(record_id))
    for value in (row[2], *row[6], *row[7], *row[8], *row[9], *row[12]):
        if not value:
            continue
        if _UUID.fullmatch(value.lower()):
            terms.add(value.lower())
        else:
            words = _words(value)
            terms.update(words)
            if not _NAME_STARTS.isdisjoint(words):
                terms.update(
                    match[0] for match in _NAME_PATTERN.finditer(" ".join(words))
                )
    return terms


class Search:
    """Buffer text pages and accumulate compact ascending posting lists."""

    def __init__(self, publish: Callable[[str, dict], str]) -> None:
        self._publish = publish
        self._pages: list[str] = []
        self._objects: list[list] = []
        self._postings: dict[str, array[int]] = {}
        self._direct_objects: dict[str, list[list]] = {term: [] for term in _DIRECT_TERMS}
        self._direct_pages: dict[str, list[str]] = {term: [] for term in _DIRECT_TERMS}
        self._people: Counter[str] = Counter()
        self._labels: Counter[str] = Counter()
        self._count = 0

    def add(self, row: list) -> None:
        terms = _terms(row)
        for term in terms:
            posting = self._postings.get(term)
            if posting is None:
                posting = self._postings[term] = array("I")
            posting.append(self._count)
        for term in self._direct_objects.keys() & terms:
            objects = self._direct_objects[term]
            objects.append(row)
            if len(objects) == DIRECT_PAGE_SIZE:
                self._flush_direct(term)
        self._people.update(self._suggestible(row[6]))
        self._labels.update(self._suggestible((row[2], *row[7], *row[12])))
        self._count += 1
        self._objects.append(row)
        if len(self._objects) == PAGE_SIZE:
            self._flush_objects()

    def _suggestible(self, values: tuple | list) -> set[str]:
        return {
            value.strip()
            for value in values
            if value
            and 3 <= len(value) <= 80
            and value[0].isalpha()
            and value.lower() not in _OMIT_SUGGESTIONS
            and "\n" not in value
            and "://" not in value
        }

    def _suggestions(self) -> str:
        labels = nlargest(
            700, self._people, key=lambda label: (self._people[label], label)
        )
        labels.extend(
            nlargest(700, self._labels, key=lambda label: (self._labels[label], label))
        )
        vocabulary = nlargest(
            600,
            (
                term
                for term in self._postings
                if 4 <= len(term) <= 40 and term.isalpha()
            ),
            key=lambda term: (len(self._postings[term]), term),
        )
        return self._publish(
            "search-suggestions", {"labels": _unique([*labels, *vocabulary])}
        )

    def _flush_objects(self) -> None:
        if self._objects:
            self._pages.append(
                self._publish(
                    "search-page",
                    {
                        "start": self._count - len(self._objects),
                        "objects": self._objects,
                    },
                )
            )
            self._objects.clear()

    def _flush_direct(self, term: str) -> None:
        objects = self._direct_objects[term]
        if objects:
            self._direct_pages[term].append(
                self._publish(
                    "search-direct",
                    {
                        "term": term,
                        "start": len(self._direct_pages[term]) * DIRECT_PAGE_SIZE,
                        "objects": objects,
                    },
                )
            )
            objects.clear()

    def export(self) -> dict:
        """Publish the complete search index before its parent manifest."""
        self._flush_objects()
        direct = {}
        for term in _DIRECT_TERMS:
            self._flush_direct(term)
            if self._direct_pages[term]:
                direct[term] = {
                    "count": len(self._postings[term]),
                    "pageSize": DIRECT_PAGE_SIZE,
                    "pages": self._direct_pages[term],
                }
        suggestions = self._suggestions()
        buckets: dict[str, list[str]] = {}
        prefix_buckets: dict[str, list[str]] = {}
        for term in self._postings:
            buckets.setdefault(_bucket(term), []).append(term)
            if len(term) >= 3 and term.isalnum():
                prefix_buckets.setdefault(_bucket(term[:2]), []).append(term)
        prefixes = {
            key: self._publish("search-prefix", {"words": sorted(words)})
            for key, words in sorted(prefix_buckets.items())
        }
        terms = {
            key: self._publish(
                "search-terms",
                {
                    "terms": {
                        term: self._postings.pop(term).tolist() for term in buckets[key]
                    }
                },
            )
            for key in sorted(buckets)
        }
        return {
            "schemaVersion": SCHEMA_VERSION,
            "encoding": "tuple-v1",
            "count": self._count,
            "pageSize": PAGE_SIZE,
            "pages": self._pages,
            "terms": terms,
            "direct": direct,
            "prefixes": prefixes,
            "suggestions": suggestions,
            "aliases": {
                name: [other for other in _NAMES if other != name] for name in _NAMES
            },
            "aliasLabels": list(_ALIAS_LABELS),
            "aliasSource": _ALIAS_SOURCE,
        }
