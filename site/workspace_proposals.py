"""Project sparse Explore proposal rows during the stdlib workspace export."""

import json
from pathlib import Path

_ROME = json.loads(
    (Path(__file__).parent / "workspace" / "rome-evidence.json").read_text(
        encoding="utf-8"
    )
)


def _method(entry: dict | None) -> int:
    entry = entry or {}
    if entry.get("status", entry.get("kp:status")) not in {"proposal", "proposed"}:
        return 0
    producer = entry.get("producer") or entry.get("kp:producer") or ""
    origin = entry.get("origin") or entry.get("kp:origin")
    if producer.startswith("llm:") or origin in {"llm", "llm-agent"}:
        return 2
    if producer.startswith("rule:") or origin == "rule":
        return 1
    return 0


def _value_mask(entry: dict | None) -> int:
    methods = _method(entry) | _method((entry or {}).get("identity"))
    return 7 if methods == 3 else methods


def with_archived_place(
    record_id: str, collection_id: str, title: str | None, places: list[dict]
) -> list[dict]:
    """Add the frozen S2 Rome claim to its full OPEN record, as rome-evidence.js does."""
    archive = _ROME["claim"]
    if (
        record_id == _ROME["recordId"]
        and collection_id == "albertina"
        and title == _ROME["title"]
        and not any(
            place["id"] == archive["id"] and place["role"] == archive["role"]
            for place in places
        )
    ):
        return [*places, archive]
    return places


def proposal_row(detail: dict, page: int) -> list | None:
    """Keep the same field and same-value bits used by proposal-filter.js."""
    time = detail.get("time")
    date_mask = _value_mask(time)
    for span in detail.get("timeSpans") or ():
        date_mask |= _value_mask(span)
    places = with_archived_place(
        detail["id"], detail["collectionId"], detail["title"], detail.get("places") or []
    )
    mask = date_mask << 3
    for place in places:
        mask |= _value_mask(place)
    if not mask:
        return None
    time = time or {}
    return [
        mask,
        detail["title"],
        detail["types"],
        time.get("start"),
        time.get("end"),
        page,
    ]
