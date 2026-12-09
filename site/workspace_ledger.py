"""Classify where each object's date, place, person and type values came from.

Flat script pipeline module, standard library only. `build_workspace.build` calls
`classify()` once per record after `workspace_evidence.evidence()` and adds the
result to a `Ledger`, which publishes one count per collection, column and state.

Every object receives exactly one state per column. Several values of an object
are resolved by the fixed precedence in `PRECEDENCE`, so the states are disjoint
and every cell sums to the collection's object count. The state definitions and
the coordinating session's decisions of 9 December 2026 that they implement are
in site/DESIGN.md#provenance-view. Two of those decisions are settings rather
than facts about the data: a plain year or ISO date read by a rule counts as
supplied (`PLAIN_DATE_RULES`), and the workspace's type mapping counts as
normalised, so object type has no supplied state.

Absent (the source states none) needs the stage-one source records for places
and the raw sample for persons, because placeholders never become statements.
`classify()` therefore requires both, and the build publishes no aggregate
without them.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from workspace_evidence import _person_label, _strings

from pipeline.places import clean_label
from pipeline.timespan import parse_value

COLUMNS = ("date", "place", "person", "objectType")
# Drawing order of the bar: what the institution supplied, what was added, what is missing.
STATES = ("supplied", "normalised", "unreadable", "rule", "llm", "absent", "none")
# Strongest first: the value through which an object enters the shared view decides.
PRECEDENCE = ("supplied", "normalised", "rule", "llm", "unreadable", "absent", "none")
# Reasons within a state, most specific first; an object counts under its first reason.
REASONS = (
    "unreadable",
    "depicted-only",
    "open-bound",
    "invalid-span",
    "disputed",
    "not-linked",
    "no-coordinate",
    "no-statement",
    "untyped-name",
    "unmapped",
)
# Decision 1 of 9 December 2026: these rules read a year or ISO date without interpretation.
PLAIN_DATE_RULES = frozenset(
    {"rule:date-year", "rule:date-range", "rule:date-iso-day", "rule:date-iso-month"}
)
_DATE_GAPS = {
    "unreadable": ("unreadable", "unreadable"),
    "depicted-only": ("unreadable", "depicted-only"),
    "undated-by-institution": ("absent", None),
    "no-date-given": ("none", None),
}
_ADMITTED = frozenset({"asserted", "confirmed"})
_PLACE_SOURCES = ("spatial", "coverage")
_PERSON_SOURCES = ("creator", "contributor")


@dataclass(frozen=True)
class Value:
    """The state of one column of one object, with its producers and reason."""

    state: str
    producers: tuple[str, ...] = ()
    reason: str | None = None


def _llm(entry: dict, origin_key: str, producer_key: str) -> bool:
    producer = entry.get(producer_key) or ""
    return entry.get(origin_key) in {"llm", "llm-agent"} or producer.startswith("llm:")


def _strongest(values: list[Value]) -> Value:
    """Combine the values of one column by precedence, keeping every producer of that state."""
    state = min((value.state for value in values), key=PRECEDENCE.index)
    chosen = [value for value in values if value.state == state]
    producers = tuple(sorted({p for value in chosen for p in value.producers}))
    reasons = [value.reason for value in chosen if value.reason]
    reason = min(reasons, key=REASONS.index) if reasons else None
    return Value(state, producers, reason)


def date_state(node: dict, time: dict | None) -> Value:
    """State of the primary dating; `time` is the projection of workspace_evidence._time."""
    primary = node.get("kp:timeSpan") or {}
    if primary:
        producer = primary.get("kp:producer") or ""
        qualifiers = tuple(primary.get("kp:qualifiers") or ())
        producers = tuple(p for p in (producer, *qualifiers) if p)
        if time is None:
            begin, end = primary.get("kp:begin"), primary.get("kp:end")
            # _time drops a valid span only for an open bound ("vor 1883", "1100/").
            valid = type(begin) is int and type(end) is int and begin <= end
            return Value("unreadable", producers, "open-bound" if valid else "invalid-span")
        if _llm(primary, "kp:origin", "kp:producer"):
            return Value("llm", producers)
        if producer.startswith("rule:date-"):
            plain = producer in PLAIN_DATE_RULES and not qualifiers
            return Value("supplied" if plain else "normalised", producers)
        return Value("rule", producers)
    gap = node.get("kp:dateGap")
    if gap not in _DATE_GAPS:
        # Stage 7 gives every record without a primary span one of four reasons.
        raise ValueError(f"record without primary time span has kp:dateGap {gap!r}")
    state, reason = _DATE_GAPS[gap]
    return Value(state, (), reason)


def _claim_state(claim: dict, *, place: bool) -> Value:
    producer = claim.get("producer")
    own = (producer,) if producer else ()
    if _llm(claim, "origin", "producer"):
        return Value("llm", own)
    if claim.get("origin") == "rule":
        return Value("rule", own)
    status = claim.get("identityStatus")
    if status == "disputed":
        return Value("unreadable", own, "disputed")
    if status not in {*_ADMITTED, "proposed"} or not claim.get("id"):
        return Value("unreadable", own, "not-linked")
    if place and claim.get("lat") is None:
        return Value("unreadable", own, "no-coordinate")
    if status in _ADMITTED and claim.get("origin") == "institution":
        return Value("supplied", own)
    link = (claim.get("identity") or {}).get("producer")
    return Value("normalised", (link,) if link else own)


def place_state(places: list[dict], source: dict) -> Value:
    """State of the place column; the current location is not a place of the object."""
    claims = [claim for claim in places if claim.get("role") != "current"]
    if claims:
        return _strongest([_claim_state(claim, place=True) for claim in claims])
    values = [
        (name, value)
        for name in _PLACE_SOURCES
        for value in _strings(source.get(name))
        # A coverage value that parses as a date is a date, as in workspace_evidence.
        if not (name == "coverage" and parse_value(value).parsed is not None)
    ]
    if not values:
        return Value("none")
    if all(clean_label(value, name).placeholder for name, value in values):
        return Value("absent")
    return Value("unreadable", (), "no-statement")


def person_state(people: list[dict], original: dict) -> Value:
    """State of the person column from graph and source claims, then the supplied names."""
    if people:
        return _strongest([_claim_state(claim, place=False) for claim in people])
    names = [value for name in _PERSON_SOURCES for value in original.get(name, [])]
    if not names:
        return Value("none")
    if not any(_person_label(value) for value in names):
        return Value("absent")
    return Value("unreadable", (), "untyped-name")


def type_state(mapped: list[dict], raw: list[dict]) -> Value:
    """State of the object type column; decision 7 leaves it without a supplied state."""
    if mapped:
        return Value("normalised", tuple(sorted({entry["ruleId"] for entry in mapped})))
    terms = [entry["value"] for entry in raw if entry["sourceField"] == "dc:type"]
    if not terms:
        return Value("none")
    if all(parse_value(term).placeholder for term in terms):
        return Value("absent")
    return Value("unreadable", (), "unmapped")


def classify(node: dict, values: dict, places: list[dict], source: dict) -> dict:
    """Return one Value per column for a record and its workspace evidence.

    `places` is `values["places"]` with the archived claim added as in Explore, and
    `values["people"]` must include the raw sample's source claims.
    """
    if source is None:
        raise ValueError("provenance states need the stage-one source record")
    return {
        "date": date_state(node, values["time"]),
        "place": place_state(places, source),
        "person": person_state(values["people"], values["originalFields"]),
        "objectType": type_state(values["typeEvidence"], values["rawTypes"]),
    }


@dataclass
class _Row:
    count: int = 0
    cells: dict[str, list[int]] = field(
        default_factory=lambda: {column: [0] * len(STATES) for column in COLUMNS}
    )
    producers: dict[str, dict[str, Counter]] = field(
        default_factory=lambda: {column: {} for column in COLUMNS}
    )
    reasons: dict[str, dict[str, Counter]] = field(
        default_factory=lambda: {column: {} for column in COLUMNS}
    )

    def export(self, collection_id: str) -> dict:
        def counters(table: dict[str, dict[str, Counter]]) -> dict:
            return {
                column: {state: dict(counts) for state, counts in states.items()}
                for column, states in table.items()
                if states
            }

        return {
            "collectionId": collection_id,
            "count": self.count,
            "cells": self.cells,
            "producers": counters(self.producers),
            "reasons": counters(self.reasons),
        }


@dataclass
class Ledger:
    """Per-collection accumulator of the column states."""

    rows: dict[str, _Row] = field(default_factory=dict)

    def add(self, collection_id: str, states: dict[str, Value]) -> None:
        row = self.rows.setdefault(collection_id, _Row())
        row.count += 1
        for column in COLUMNS:
            value = states[column]
            row.cells[column][STATES.index(value.state)] += 1
            if value.producers:
                row.producers[column].setdefault(value.state, Counter()).update(
                    value.producers
                )
            if value.reason:
                row.reasons[column].setdefault(value.state, Counter())[value.reason] += 1

    def export(self, counts: dict[str, int]) -> dict:
        """Check every cell against the collection counts before publishing."""
        if set(counts) != set(self.rows):
            raise ValueError("provenance rows and workspace collections disagree")
        rows = []
        for collection_id in sorted(self.rows):
            row = self.rows[collection_id]
            if row.count != counts[collection_id] or any(
                sum(cell) != row.count for cell in row.cells.values()
            ):
                raise ValueError(f"provenance counts of {collection_id} do not add up")
            rows.append(row.export(collection_id))
        return {
            "schemaVersion": 1,
            "unit": "object",
            "columns": list(COLUMNS),
            "states": list(STATES),
            "precedence": list(PRECEDENCE),
            "reasons": list(REASONS),
            "rows": rows,
            "total": {
                "count": sum(row["count"] for row in rows),
                "cells": {
                    column: [
                        sum(row["cells"][column][i] for row in rows)
                        for i in range(len(STATES))
                    ]
                    for column in COLUMNS
                },
            },
        }
