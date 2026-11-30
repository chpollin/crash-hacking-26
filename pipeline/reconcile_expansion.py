"""Load frozen matches for qualified institutional labels in the flat pipeline.

Stage 7 reads the optional reconciliation-expansion.json next to resolution.json.
The baseline resolution and all existing placements take precedence.
"""

from __future__ import annotations

import json
from pathlib import Path

from schema.producers import EXPANSION_RULE, validate_place

Expansion = dict[tuple[str, str, str], dict]
FILENAME = "reconciliation-expansion.json"


def load_expansion(path: Path, resolution: dict, entities: dict) -> Expansion:
    """Validate frozen matches and load any authority places the baseline lacks."""
    if not path.exists():
        return {}
    frozen = json.loads(path.read_text(encoding="utf-8"))
    expansion: Expansion = {}
    for match in frozen["matches"]:
        label = match["label"]
        place_key = f"label:{label}"
        original = resolution.get(place_key)
        if not original or not original.get("isPlace"):
            raise ValueError(f"{path}: stage 4 has no place for {place_key!r}")
        if entities[original["placeId"]].get("schema:geo"):
            continue  # Stage 4 may resolve this label in a later build.
        target_id, uri = match["placeId"], match["authorityUri"]
        target = entities.get(target_id) or match.get("entity")
        if not target or target["@id"] != target_id or target.get("schema:geo", {}).get("kp:origin") != "authority":
            raise ValueError(f"{path}: no authority coordinates for {target_id!r}")
        if not any(link["@id"] == uri and link["kp:status"] != "doubted" for link in target["schema:sameAs"]):
            raise ValueError(f"{path}: {uri!r} is not a trusted link on {target_id!r}")
        validate_place(target)
        entities.setdefault(target_id, target)
        key = (match["provider"], match["field"], label)
        if key in expansion:
            raise ValueError(f"{path}: duplicate match for {key!r}")
        expansion[key] = {
            "placeId": target_id,
            "isPlace": True,
            "via": EXPANSION_RULE,
            "reason": None,
            "linkUri": uri,
        }
    return expansion


def for_mention(provider: str, mention: dict, expansion: Expansion) -> dict | None:
    """Match only the exact provider, field and certain source wording in the frozen list."""
    label = mention["verbatim"]
    if mention["predicate"] == "kp:place" and mention["placeKey"] == f"label:{label}":
        return expansion.get((provider, mention["field"], label))
    return None
