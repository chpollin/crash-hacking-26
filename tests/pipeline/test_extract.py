"""Extract step: gazetteer and the integration of the frozen LLM values.

No test touches the network. Records are real export lines from
tests/fixtures/pipeline/samples/S1-mini.jsonl (Graz Museum, Jüdisches Museum);
the LLM items are shaped as pipeline/llm_bench.py writes them.
"""

import json
import re
from pathlib import Path

import pytest

from pipeline import extract
from pipeline.normalise import canonical_record

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "pipeline" / "samples" / "S1-mini.jsonl"


def _record(institution: str) -> dict:
    for line in SAMPLES.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["institution_id"] == institution:
            return canonical_record(row, "2026-11-26T00:03:20+00:00")[0]
    raise AssertionError(institution)


@pytest.fixture
def record() -> dict:
    return _record("graz-museum")


def _names(*pairs: tuple[str, str]) -> tuple[dict, re.Pattern]:
    names = {name: (pid, None, "settlement") for name, pid in pairs}
    return names, extract.name_pattern(names)


def test_gazetteer_is_token_bounded_and_skips_boilerplate(record: dict) -> None:
    # "Graz" occurs only inside "Grazer", and only in the boilerplate sentence.
    names, pattern = _names(("Graz", "kp:place/gnd-4021912-4"), ("Neutorgasse", "kp:place/x"))
    found = [f for f in extract.gazetteer_match(record, names, pattern) if f["sourceField"] != "subject"]
    assert [f["verbatim"] for f in found] == ["Neutorgasse"]
    text = "\n".join(record["description"])
    begin, end = found[0]["span"]
    assert text[begin:end] == "Neutorgasse" and begin > len(extract.BOILERPLATE["graz-museum"])


def test_gazetteer_qualifier_must_co_occur(record: dict) -> None:
    names = {"Neutorgasse": ("kp:place/x", "Linz", "street")}
    assert extract.gazetteer_match(record, names, extract.name_pattern(names)) == []
    names = {"Neutorgasse": ("kp:place/x", "Graz", "street")}  # "Graz" is a spatial value of the record
    assert len(extract.gazetteer_match(record, names, extract.name_pattern(names))) == 1


def test_gazetteer_ignores_the_holding_institution_name() -> None:
    record = _record("juedisches-museum-der-stadt-wien")
    record = {**record, "description": ["Geschenk an das " + record["provider"] + "."]}
    names, pattern = _names(("Wien", "kp:place/gnd-4066009-6"))
    found = extract.gazetteer_match(record, names, pattern)
    assert [f["sourceField"] for f in found] == ["title"]  # "Palästina und Wien" in the title only


def test_stoplist_holds_common_words() -> None:
    assert {"Neubau", "Landstraße"} <= extract.STOPLIST


def test_gazetteer_reads_subject_labels(record: dict) -> None:
    # The Graz Museum subject "... (Graz)" names the settlement in its qualifier.
    names, pattern = _names(("Graz", "kp:place/gnd-4021912-4"))
    found = extract.gazetteer_match(record, names, pattern)
    assert [f["sourceField"] for f in found] == ["subject"]


def _skip(marked: str, field: str = "description", known: frozenset[str] = frozenset()) -> str | None:
    """skip_reason for the name between [[ ]] in a real field text (S2 unless noted)."""
    begin = marked.index("[[")
    end = marked.index("]]") - 2
    text = marked.replace("[[", "").replace("]]", "")
    return extract.skip_reason(text, begin, end, text[begin:end], field, known)


@pytest.mark.parametrize(
    ("marked", "field", "reason"),
    [
        ("[[Wien]] Umgebung - Laxenburg - Park - Marianneninsel", "title", "district-name"),
        ("Hessen-[[Darmstadt]]", "title", "compound-part"),
        ("Theater an der [[Wien]]", "title", "theatre-an-der-wien"),
        ("Freiburg im Breisgau, [[Münster]] und Mainz", "description", "conditional-name"),
        ("Bildnis eines Mannes aus [[Wien]]", "title", "person-origin"),
        ("Prof. Eduard Novotny, [[Wien]]", "title", "person-origin"),
        ("Bischof Lupus von [[Regensburg]], umgeben von Gläubigen", "title", "person-origin"),
        ("in der Amtsrobe des Lord Mayor of [[London]]. Samuel war", "description", "person-origin"),
        ("an den scheidenden Bürgermeister von [[Wien]], Dr. Helmut Zilk.", "description", "person-origin"),
        ("'Eigth:v:J.C.Schmidt. / H.Simon, aus [[Breslau]]. / Abgeordneter", "description", "person-origin"),
        ("Operette „Eine Nacht in [[Venedig]]“", "title", "quoted-title"),
        ("Karl Baedeker: Konstantinopel und Kleinasien. [[Leipzig]], 1905. | Image", "description", "imprint"),
        ("Pocket Score; Boosey & Hawkes in [[London]] (1943, Weinberger-Plattennummer 9)", "description", "imprint"),
        ("Studienpartitur; Universal Edition ([[London]], nach 1952, UE 946 L W)", "description", "imprint"),
        ("Sterbeandenken aus dem Verlag Franz Schemm in [[Nürnberg]] für Josef Werndl,", "description", "imprint"),
        ("pos/64020 /// Druck // Leopold Türkel, [[Wien]]", "description", "imprint"),
        ("Fotografie von C. Pietzner, Verlag von R Lechner (Wilh. Müller) [[Wien]].", "description", "imprint"),
        ("A. Machek gedr. in [[Prag]]'.", "description", "imprint"),
        ("Satz ab Zif. 55).  Weinberger, [[Wien]] 1899. Aufführungsmaterial", "description", "imprint"),
        ("Menschenliebe. 4. Bd. [[Leipzig]] und Winterthur 1778. | Disclaimer", "description", "imprint"),
        ("Mit 95 Abbildungen. BLV [[München]]-Basel-Wien 1970", "description", "imprint"),
        ("M. Haberlandt: Österreich. Volkskunst II. [[Wien]] 1911.Tafel 101.", "description", "imprint"),
        ("Christi. [[Antwerpen]] 1576–1587. | Disclaimer", "description", "imprint"),
        ("Literatur von Heinrich Gross [[Augsburg]] 1908, 1 Bd. in-8°", "description", "imprint"),
        ("dem ehem. Historischen Museum Dresden (heute: Staatl. Kunstsammlungen [[Dresden]]).", "title", "provenance"),
        ("Nach 1945 wurde es der Israelitischen Kultusgemeinde [[Wien]] restituiert.", "description", "provenance"),
        ("Dr. Alfred Stern, Präsident der IKG [[Wien]] und Dr. Moritz", "description", "provenance"),
        ("Das Objekt wurde am 14. Februar 1896 bei J. M. in [[London]] gekauft.", "description", "provenance"),
        ("Spende d. H. Kalman Langsner aus Nadwórna (in Gal.) dtz. [[Wien]] II.", "description", "provenance"),
        ("Wandmalerei im Stil von [[Pompeji]]", "title", "style-reference"),
        ("Notgeldschein des Landes [[Salzburg]]", "title", "land-not-city"),
        ("H. Maria in der Albm negst Salfelden des Hochen Erzstifft [[Salzburg]], Ein Schild", "title", "land-not-city"),
        ("50 Heller, Notgeldschein der Marktgemeinde St. Veit im Pongau, [[Salzburg]]", "title", "land-not-city"),
        ("Gebetszettel: St. Johann im Pongau ([[Salzburg]]): Ein kräftiges Gebeth", "title", "land-not-city"),
        ("Andachtsbild: Maria Kirchental bei St. Martin bei Lofer ([[Salzburg]]): Maria", "title", "land-not-city"),
        ("Maria Alm am Steinernen Meer (Pinzgau, [[Salzburg]]): H. Maria", "title", "land-not-city"),
        # Places that do place the object stay.
        ("Feierlicher Empfang Kaiser Franz Joseph I. in [[Wien]] bei der Rückkehr", "title", None),
        ("Trauerarchitektur in der Basilica San Lorenzo, [[Florenz]] 1598, anlässlich", "title", None),
        ("Papiergeld Österreich. Österreichische Nationalbank . [[Wien]] 1945 und 1946", "description", None),
        ("5 Kronen, Notgeldschein der Stadt [[Salzburg]], Salzburg", "title", None),
        ("Akademie der bildenden Künste [[Wien]], Historische Aufstellung der Glyptothek", "title", None),
        ("Planzeichung für die Synagoge in der Turnergasse 22 in [[Wien]] XV.: Anbau Betsaal", "title", None),
    ],
)
def test_skip_reason_classes(marked: str, field: str, reason: str | None) -> None:
    assert _skip(marked, field) == reason


def test_land_after_a_known_place() -> None:
    assert _skip("Saalfelden, [[Salzburg]]", "title", frozenset({"Saalfelden"})) == "land-not-city"
    assert _skip("Saalfelden, [[Salzburg]]", "title") is None


def test_qualifier_counts_as_adjective_unless_it_opens_another_place() -> None:
    assert extract.qualifier_present("Schreiben der Wiener Secession", "Wien")
    assert not extract.qualifier_present("Ansicht von Wiener Neustadt", "Wien", frozenset({"Wiener Neustadt"}))
    assert extract.qualifier_present("Wiener Neustadt und Wien", "Wien", frozenset({"Wiener Neustadt"}))


def test_most_specific_keeps_the_finest_and_drops_a_place_after_bei() -> None:
    def match(field: str, verbatim: str, text: str, level: str) -> dict:
        at = text.index(verbatim)
        return {"sourceField": field, "verbatim": verbatim, "span": [at, at + len(verbatim)], "granularity": level}

    title = "Wien I, Hofburg, Augustinergangtrakt"  # S2 Albertina
    kept, dropped = extract._most_specific(
        [match("title", "Wien", title, "settlement"), match("title", "Hofburg", title, "building")], {"title": title}
    )
    assert [m["verbatim"] for m in kept] == ["Hofburg"] and dropped == 1
    title = "mit vergoldeter Silberfassung in Schloss Laxenburg bei Wien von Valentin Teirich"  # S2 MAK
    kept, dropped = extract._most_specific(
        [match("title", "Laxenburg", title, "settlement"), match("title", "Wien", title, "settlement")], {"title": title}
    )
    assert [m["verbatim"] for m in kept] == ["Laxenburg"] and dropped == 1


def test_building_qualifier_is_the_nearest_settlement_within_the_radius() -> None:
    # S2 entities: Künstlerhaus (GeoNames 12504005), Wien (GND 4066009-6), Salzburg (GeoNames 2766824).
    building = {"schema:geo": {"schema:latitude": 48.20121, "schema:longitude": 16.37168}}
    wien = {"schema:name": "Wien", "schema:geo": {"schema:latitude": 48.208199, "schema:longitude": 16.37169}}
    salzburg = {"schema:name": "Salzburg", "schema:geo": {"schema:latitude": 47.79941, "schema:longitude": 13.04399}}
    assert extract.building_qualifier(building, [salzburg, wien]) == "Wien"
    assert extract.building_qualifier(building, [salzburg]) is None


# LLM values in stage 5


def _bench_row(fields: dict) -> dict:
    return {"record": "rec-1", "caseGroup": "P1+P2", "providerSlug": "test", "contentHash": "h", "provider": "Test",
            "fields": {k: v if isinstance(v, list) else [v] for k, v in fields.items()}}  # fmt: skip


def _llm_items(fields: dict, values: list[dict]) -> list[dict]:
    from pipeline import llm_bench

    items, _ = llm_bench.verify(_bench_row(fields), values, extract.LLM_PRODUCER, "kp:run/test")
    return items


GEO = {"schema:latitude": 48.2, "schema:longitude": 16.37, "kp:origin": "authority",
       "prov:wasDerivedFrom": "https://d-nb.info/gnd/4066009-6"}  # fmt: skip
WIEN = {"@id": "kp:place/gnd-4066009-6", "@type": "schema:Place", "schema:name": "Wien", "kp:granularity": "settlement",
        "schema:sameAs": [{"@id": "https://d-nb.info/gnd/4066009-6", "kp:origin": "rule", "kp:status": "proposal",
                           "kp:producer": "rule:gnd-exact-unique-label"}],
        "schema:geo": GEO, "kp:humanVerified": False}  # fmt: skip


def _statements(rows: list[dict], fields: dict) -> list[dict]:
    from pipeline import build
    from schema.producers import validate_statement

    record = {"id": "rec-1"}
    pairs = build._statements(record, [], {}, [], [{**r, "recordId": "rec-1"} for r in rows])
    for stmt, producer in pairs:
        validate_statement(stmt, fields, producer)
    return [stmt for stmt, _ in pairs]


def test_llm_places_keep_only_verbatim_values_and_their_concerns() -> None:
    fields = {"title": "Ansicht von Wien, Geschenk aus Prag"}
    values = [
        {"kind": "place", "verbatim": "Wien", "field": "title", "name": "Wien", "concerns": "depicted_object",
         "role": "kp:depictedPlace", "granularity": "settlement"},
        {"kind": "place", "verbatim": "Prag", "field": "title", "name": "Prag", "concerns": "provenance",
         "role": "kp:place", "granularity": "settlement"},
        {"kind": "place", "verbatim": "Wiener Neustadt", "field": "title", "name": "Wiener Neustadt",
         "concerns": "object", "role": "kp:place"},
    ]  # fmt: skip
    rows = extract.llm_places(_llm_items(fields, values), {"Wien": WIEN["@id"]}, {})
    assert [(r["verbatim"], r["placeId"], r["via"]) for r in rows] == [
        ("Wien", WIEN["@id"], "sample-place"),
        ("Prag", "kp:place/label-prag", None),
    ]
    statements = _statements(rows, fields)
    assert all(s["kp:origin"] == "llm-agent" and s["kp:status"] == "proposal" for s in statements)
    assert [s["kp:concerns"] for s in statements] == ["depicted_object", "provenance"]


def test_only_an_object_llm_place_positions_a_record_and_its_origin_is_llm_agent() -> None:
    from pipeline import build

    fields = {"title": "Wien"}
    for concerns, role, placed in (
        ("person", "kp:place", False),
        ("provenance", "kp:place", False),
        ("depicted_object", "kp:place", False),
        ("object", "kp:currentPlace", False),
        ("object", "kp:place", True),
        ("depicted_object", "kp:depictedPlace", True),
    ):
        value = {
            "kind": "place",
            "verbatim": "Wien",
            "field": "title",
            "name": "Wien",
            "concerns": concerns,
            "role": role,
        }
        statements = _statements(extract.llm_places(_llm_items(fields, [value]), {"Wien": WIEN["@id"]}, {}), fields)
        by = build.placed_by(statements, {WIEN["@id"]: WIEN})
        assert (by is not None) == placed, (concerns, role)
        if by:
            assert build.placement(statements[0], WIEN)[0] == "llm-agent"


def test_llm_times_take_the_rule_edtf_and_an_object_primary_span() -> None:
    from schema.producers import validate_span_original, validate_time_span

    fields = {"description": "Geschenk im April 1937, Aufnahme um 1900", "date": "Wien 1899?"}
    values = [
        {"kind": "time", "verbatim": "April 1937", "field": "description", "concerns": "provenance", "role": "acquisition"},
        {"kind": "time", "verbatim": "um 1900", "field": "description", "concerns": "object", "role": "creation"},
        {"kind": "time", "verbatim": "1899", "field": "date", "concerns": "person", "role": "lifetime"},
        {"kind": "time", "verbatim": "1890", "field": "description", "concerns": "object", "role": "creation"},
    ]  # fmt: skip
    items = _llm_items(fields, values)
    found = extract.llm_times(items, {"id": "rec-1", "creation": None, "spans": []})
    primary = found["primary"]
    assert (primary["kp:original"], primary["kp:edtf"], primary["kp:origin"]) == ("um 1900", "1900~", "llm-agent")
    assert primary["kp:qualifiers"] == ["rule:date-approximate"]
    assert [s["kp:timeRole"] for s in found["spans"]] == ["creation", "lifetime"]  # acquisition is no contract role
    raw = {"dates": {"date": ["Wien 1899?"]}, "description": [fields["description"]]}
    for span in found["spans"]:
        validate_time_span(span, "kp:record/rec-1")
        validate_span_original(span, raw["dates"], "kp:record/rec-1", raw)
    # A record with a primary span keeps it; a person's date never becomes primary.
    assert extract.llm_times(items, {"id": "rec-1", "creation": {"kp:begin": 1}, "spans": []}) is None
    assert extract.llm_times(items[2:3], {"id": "rec-1", "creation": None, "spans": []})["primary"] is None


def test_llm_time_span_needs_span_and_run() -> None:
    from schema.producers import validate_time_span

    items = _llm_items({"title": "um 1900"}, [{"kind": "time", "verbatim": "um 1900", "field": "title",
                                               "concerns": "object", "role": "creation"}])  # fmt: skip
    span = extract.llm_span(items[0])
    validate_time_span(span, "kp:record/rec-1")
    with pytest.raises(ValueError, match="kp:span"):
        validate_time_span({k: v for k, v in span.items() if k != "kp:span"}, "kp:record/rec-1")
    with pytest.raises(ValueError, match="only on an llm-agent"):
        validate_time_span({**span, "kp:origin": "rule", "kp:producer": "rule:date-approximate"}, "kp:record/rec-1")
