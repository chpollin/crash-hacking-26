"""Verify the Provenance state function for every state of every column.

Expected states come from the source wording of real fixture records, quoted in
the comments. Where no fixture holds a state, the test takes a real record and
replaces only the value that decides the state, using a real date string run
through the pipeline's own `record_spans` where possible; each such case names
its substitution. States that no current stage can produce are asserted as
reachable by mapping only, so a later producer is counted where it belongs.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "site"))
sys.path.insert(0, str(REPO / "tests" / "site" / "fixtures"))

import workspace_ledger as ledger  # noqa: E402
from make_ledger_fixture import build_fixture  # noqa: E402
from workspace_evidence import evidence  # noqa: E402
from workspace_people import project_people  # noqa: E402

from pipeline.timespan import record_spans  # noqa: E402

GRAPH_SAMPLE = REPO / "tests" / "fixtures" / "pipeline" / "graph-sample.jsonl"
PEOPLE = REPO / "tests" / "network" / "fixtures" / "S-mini.jsonl"
ROME = json.loads((REPO / "site" / "workspace" / "rome-evidence.json").read_text("utf-8"))
STATES = ledger.STATES


def _graph_sample() -> tuple[list[dict], dict]:
    records, entities = [], {}
    for line in GRAPH_SAMPLE.read_text(encoding="utf-8").splitlines():
        node = json.loads(line)
        if node["@type"] == "schema:CreativeWork":
            records.append(node)
        else:
            entities[node["@id"]] = node
    return records, entities


RECORDS, ENTITIES = _graph_sample()
# Graz Museum, "Alte Albrechtsbrücke, 1883", created "1883 - 1930".
ALBRECHTSBRUECKE = RECORDS[0]


def _dated(node: dict, dates: dict[str, list[str]]) -> dict:
    """The real record with its date fields replaced and re-read by the pipeline."""
    spans = record_spans(dates, 2026)
    return {
        **copy.deepcopy(node),
        "kp:timeSpan": spans["creation"],
        "kp:timeSpans": spans["spans"],
        "kp:dateGap": None if spans["creation"] else spans["dateGap"],
    }


def _date(node: dict) -> ledger.Value:
    return ledger.date_state(node, evidence(node, ENTITIES)["time"])


@pytest.fixture(scope="module")
def fixture_build(tmp_path_factory: pytest.TempPathFactory) -> tuple[dict, dict]:
    root = tmp_path_factory.mktemp("ledger-fixture")
    catalog = build_fixture(root)
    aggregate = json.loads((root / "data" / catalog["ledger"]).read_bytes())
    return catalog, aggregate


def test_date_states_follow_the_primary_span_and_the_gap_reason() -> None:
    # Real wording, read by the pipeline's own record_spans.
    assert _date(ALBRECHTSBRUECKE) == ledger.Value("supplied", ("rule:date-range",))
    assert _date(_dated(ALBRECHTSBRUECKE, {"created": ["um 1750"]})) == ledger.Value(
        "normalised", ("rule:date-approximate",)
    )
    # Volkskundemuseum wording in the case catalogue: an open bound the cube cannot place.
    opened = _date(_dated(ALBRECHTSBRUECKE, {"created": ["vor 1899 (Aufnahmedatum)"]}))
    assert (opened.state, opened.reason) == ("unreadable", "open-bound")
    assert "rule:date-before" in opened.producers
    # "19. Jahrhundert 4. Viertel" is a real created value no rule reads.
    unread = _dated(ALBRECHTSBRUECKE, {"created": ["19. Jahrhundert 4. Viertel"]})
    assert unread["kp:dateGap"] == "unreadable"
    assert _date(unread) == ledger.Value("unreadable", (), "unreadable")
    # A real temporal value as the only date: a depicted time, never the object's own.
    depicted = _dated(ALBRECHTSBRUECKE, {"temporal": ["[1914-1918]"]})
    assert _date(depicted) == ledger.Value("unreadable", (), "depicted-only")
    assert _date(_dated(ALBRECHTSBRUECKE, {"created": ["o. J."]})) == ledger.Value("absent")
    assert _date(_dated(ALBRECHTSBRUECKE, {})) == ledger.Value("none")


def test_date_states_without_a_current_producer_map_by_origin() -> None:
    # No stage makes a primary span from a non-date rule or an LLM today (knowledge/data.md);
    # these substitutions show where such spans would count.
    lifespan = {"kp:begin": 1801, "kp:end": 1870, "kp:producer": "rule:creator-lifespan"}
    rule = {**ALBRECHTSBRUECKE, "kp:timeSpan": {**lifespan, "kp:origin": "rule"}}
    assert ledger.date_state(rule, {"start": 1801}).state == "rule"
    span = {**ALBRECHTSBRUECKE["kp:timeSpan"], "kp:origin": "llm-agent", "kp:producer": "llm:x"}
    assert ledger.date_state({"kp:timeSpan": span}, {"start": 1883}).state == "llm"
    broken = {**ALBRECHTSBRUECKE["kp:timeSpan"], "kp:begin": 1930, "kp:end": 1883}
    assert ledger.date_state({"kp:timeSpan": broken}, None).reason == "invalid-span"
    with pytest.raises(ValueError, match="kp:dateGap"):
        ledger.date_state({"kp:timeSpan": None, "kp:dateGap": None}, None)


def test_place_states_of_real_claims_and_the_archived_model_claim() -> None:
    places = [evidence(node, ENTITIES)["places"] for node in RECORDS]
    claims = [claim for record in places for claim in record]
    # Graz Museum places reach their authority through a shared entity: a proposed link.
    linked = next(c for c in claims if c["lat"] is not None and c["identityStatus"] == "proposed")
    assert ledger.place_state([linked], {}).state == "normalised"
    supplied = {**linked, "identityStatus": "asserted"}
    assert ledger.place_state([supplied], {}) == ledger.Value("supplied", (linked["producer"],))
    # The fixture covers places that no authority resolved.
    loose = next(c for c in claims if c["id"] is None)
    assert ledger.place_state([loose], {}).reason == "not-linked"
    uncoordinated = {**linked, "lat": None, "lon": None}
    assert ledger.place_state([uncoordinated], {}).reason == "no-coordinate"
    assert ledger.place_state([{**linked, "identityStatus": "disputed"}], {}).reason == "disputed"
    # The archived Rome claim: DeepSeek on the title, GND link by rule. Beside a linked
    # catalogue place the object counts at that stronger value and its link producer.
    assert ledger.place_state([ROME["claim"], linked], {}) == ledger.Value(
        "normalised", (linked["identity"]["producer"],)
    )
    assert ledger.place_state([ROME["claim"]], {}).state == "llm"
    rule = {**loose, "origin": "rule", "producer": "rule:gazetteer-text"}
    assert ledger.place_state([rule, loose], {}).state == "rule"


def test_place_without_claims_reads_the_source_fields() -> None:
    # Decision 2: the current location is not a place of the object.
    current = {**ROME["claim"], "role": "current", "origin": "institution"}
    assert ledger.place_state([current], {"currentLocation": ["Wien"]}) == ledger.Value("none")
    # Volkskundemuseum "unbekannt" and Wienbibliothek "o.O." in S1-mini are placeholders.
    assert ledger.place_state([], {"spatial": ["unbekannt", "o.O."]}).state == "absent"
    # MAK states its period in coverage; a date there is no place.
    assert ledger.place_state([], {"coverage": ["1880-1890"]}).state == "none"
    # Substitution: a supplied place that produced no statement.
    assert ledger.place_state([], {"spatial": ["Graz"]}).reason == "no-statement"


def test_person_states_from_source_claims_and_names() -> None:
    raw = json.loads(PEOPLE.read_text(encoding="utf-8").splitlines()[0])
    durer = project_people(raw)["people"]
    # The Albertina supplies Albrecht Dürer with GND 11852786X.
    assert ledger.person_state(durer, {}).state == "supplied"
    proposed = {**durer[0], "identityStatus": "proposed", "identity": {"producer": "rule:x"}}
    assert ledger.person_state([proposed], {}) == ledger.Value("normalised", ("rule:x",))
    unlinked = {**durer[0], "id": None, "identityStatus": "unknown"}
    assert ledger.person_state([unlinked], {}).reason == "not-linked"
    assert ledger.person_state([{**unlinked, "origin": "rule"}], {}).state == "rule"
    assert ledger.person_state([{**unlinked, "origin": "llm-agent"}], {}).state == "llm"
    # S1-mini: the Akademie gives "Unbekannt" twice, Graz Museum a photographer's name.
    assert ledger.person_state([], {"creator": ["Unbekannt", "Unbekannt"]}).state == "absent"
    named = ledger.person_state([], {"creator": ["Bude, Leopold (Fotograf)"]})
    assert (named.state, named.reason) == ("unreadable", "untyped-name")
    assert ledger.person_state([], {"subject": ["Graz"]}).state == "none"


def test_object_type_states_never_claim_a_supplied_type() -> None:
    node = {"schema:provider": "kp:collection/graz-museum", "kp:dcType": "Fotografie"}
    values = evidence(node, {})
    mapped = ledger.type_state(values["typeEvidence"], values["rawTypes"])
    assert mapped.state == "normalised" and mapped.producers
    assert ledger.type_state([], [{"sourceField": "dc:type", "value": "Objekt"}]).reason == "unmapped"
    assert ledger.type_state([], [{"sourceField": "dc:type", "value": "o. J."}]).state == "absent"
    assert ledger.type_state([], [{"sourceField": "edm:type", "value": "IMAGE"}]).state == "none"


def test_fixture_build_counts_each_object_once_per_column(fixture_build: tuple) -> None:
    catalog, aggregate = fixture_build
    assert catalog["testData"] is True
    assert aggregate["buildVersion"] == catalog["buildVersion"]
    counts = {row["id"]: row["count"] for row in catalog["collections"]}
    assert {row["collectionId"]: row["count"] for row in aggregate["rows"]} == counts
    assert aggregate["total"]["count"] == sum(counts.values()) == 11
    for row in aggregate["rows"]:
        for column in ledger.COLUMNS:
            assert sum(row["cells"][column]) == row["count"]
            for state, reasons in row["reasons"].get(column, {}).items():
                assert sum(reasons.values()) == row["cells"][column][STATES.index(state)]


def _state(aggregate: dict, collection: str, column: str) -> list[str]:
    row = next(row for row in aggregate["rows"] if row["collectionId"] == collection)
    return [state for state, n in zip(STATES, row["cells"][column], strict=True) for _ in range(n)]


@pytest.mark.parametrize(
    ("collection", "column", "expected"),
    [
        ("graz-museum", "date", ["supplied"]),  # created "1888 - 1907"
        ("kunstsammlungen-der-akademie-der-bildenden-kuenste-wien", "date", ["normalised"]),  # "Entwurf: 16. Jahrhundert"
        ("ooe-landes-kultur-gmbh", "date", ["supplied"]),  # date "1989-04-16"
        ("sigmund-freud-museum-dokumentarchiv", "date", ["normalised"]),  # "25.05.1937"
        ("wienbibliothek-im-rathaus", "date", ["supplied", "supplied"]),  # issued "1848", created "1900"
        ("volkskundemuseum-wien", "place", ["absent"]),  # spatial "unbekannt"
        ("wienbibliothek-im-rathaus", "place", ["supplied", "absent"]),  # "[Wien]" and "o.O."
        ("mak-museum-fuer-angewandte-kunst-wien", "place", ["none"]),  # coverage period, current location only
        ("sigmund-freud-museum-dokumentarchiv", "place", ["none"]),  # coverage "25.05.1937" is a date
        ("juedisches-museum-der-stadt-wien-gmbh", "place", ["rule"]),  # no place field, found in text
        ("wien-museum", "place", ["normalised"]),  # "2. Bezirk: Leopoldstadt, Wien" by the district rule
        ("kunstsammlungen-der-akademie-der-bildenden-kuenste-wien", "person", ["absent"]),  # "Unbekannt"
        ("mak-museum-fuer-angewandte-kunst-wien", "person", ["unreadable"]),  # contributor without authority
        ("internationale-gustav-mahler-gesellschaft", "person", ["none"]),  # no creator or contributor
    ],
)
def test_fixture_states_match_the_source_wording(
    fixture_build: tuple, collection: str, column: str, expected: list[str]
) -> None:
    assert _state(fixture_build[1], collection, column) == expected


def test_build_without_source_joins_publishes_no_aggregate(tmp_path: Path) -> None:
    import build_workspace

    graph = tmp_path / "graph.jsonl"
    graph.write_text(
        "".join(json.dumps(node) + "\n" for node in [*ENTITIES.values(), *RECORDS[:2]]),
        encoding="utf-8",
    )
    assert "ledger" not in build_workspace.build(graph, tmp_path / "out")


def test_independent_recount_agrees_and_rejects_a_changed_cell(
    tmp_path_factory: pytest.TempPathFactory, capsys: pytest.CaptureFixture
) -> None:
    sys.path.insert(0, str(REPO / "analysis"))
    import ledger_recount

    root = tmp_path_factory.mktemp("ledger-recount")
    catalog = build_fixture(root)
    arguments = [
        str(root / "graph" / "S1-mini"),
        str(root / "spacetime" / "S1-mini" / "records.jsonl"),
        "S1-mini",
        str(root / "data" / "workspace.json"),
        "--samples-dir",
        str(REPO / "tests" / "fixtures" / "pipeline" / "samples"),
    ]
    assert ledger_recount.main(arguments) == 0
    assert "0 disagreements" in capsys.readouterr().out
    path = root / "data" / catalog["ledger"]
    aggregate = json.loads(path.read_bytes())
    cells = aggregate["rows"][0]["cells"]["date"]
    cells[0], cells[1] = cells[0] - 1, cells[1] + 1
    path.write_text(json.dumps(aggregate), encoding="utf-8")
    assert ledger_recount.main(arguments) == 1
    assert "date.supplied: recount" in capsys.readouterr().out
