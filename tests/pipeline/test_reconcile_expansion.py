"""The frozen S2 match applies only to its exact source context."""

import json
from pathlib import Path

from pipeline.reconcile_expansion import FILENAME, for_mention, load_expansion
from schema.producers import EXPANSION_RULE, initial_status


def test_hall_match_keeps_uncertain_and_current_places_out(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[2] / "pipeline" / "frozen" / "qualified-places-s2" / FILENAME
    frozen = json.loads(source.read_text(encoding="utf-8"))
    hall = next(match for match in frozen["matches"] if match["placeId"] == "kp:place/gnd-4023019-3")
    path = tmp_path / FILENAME
    path.write_text(json.dumps({"matches": [hall]}), encoding="utf-8")
    key = f"label:{hall['label']}"
    original = {"placeId": "kp:place/label-gemeinde-hall-tirol-oesterreich", "isPlace": True}
    entities = {original["placeId"]: {}}
    expansion = load_expansion(path, {key: original}, entities)
    mention = {"predicate": "kp:place", "verbatim": hall["label"], "field": hall["field"], "placeKey": key}

    result = for_mention(hall["provider"], mention, expansion)
    assert result is not None and result["placeId"] == hall["placeId"]
    assert result["via"] == EXPANSION_RULE and initial_status(result["via"]) == "proposal"
    assert entities[result["placeId"]]["schema:geo"]["prov:wasDerivedFrom"] == hall["authorityUri"]
    assert for_mention("Another provider", mention, expansion) is None
    assert for_mention(hall["provider"], {**mention, "field": "coverage"}, expansion) is None
    assert for_mention(hall["provider"], {**mention, "predicate": "kp:currentPlace"}, expansion) is None
    assert for_mention(hall["provider"], {**mention, "verbatim": f"[{hall['label']}?]"}, expansion) is None
