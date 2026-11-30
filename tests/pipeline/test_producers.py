"""Producer register and contract validators (schema/producers.py).

The statements and places here are built inline because each case breaks one
contract rule on purpose; the texts are taken from Graz Museum FOT-00083.
"""

import pytest

from schema.producers import (
    initial_status,
    may_confirm,
    origin_of,
    producer_class,
    validate_place,
    validate_relation,
    validate_statement,
    validate_time_span,
    validate_within,
)

DESCRIPTION = (
    "Leopold Bude dokumentierte in den letzten beiden Jahrzehnten des 19. Jahrhunderts fotografisch "
    "die Veränderungen im Grazer Stadtbild. Die Aufnahme entstand im Juni 1883 und zeigt die alte "
    "hölzerne Albrechtsbrücke während des Baus der neuen Brücke (heute: Tegetthoffbrücke), Blick auf den Schlossberg."
)
FIELDS = {
    "spatial": ["Graz"],
    "subject": ["Schlossberg Graz", "Mur"],
    "description": [DESCRIPTION],
    "title": [],
}


def institution_stmt(**changes) -> dict:
    stmt = {
        "@id": "kp:stmt/f48ea48a-4db3-46d2-85cd-b37c840de105/1",
        "kp:predicate": "kp:place",
        "kp:object": "kp:place/gnd-4021912-4",
        "kp:origin": "institution",
        "kp:status": "stated-by-source",
        "kp:sourceField": "spatial",
        "kp:verbatim": "Graz",
        "kp:humanVerified": False,
    }
    stmt.update(changes)
    return stmt


def llm_stmt(**changes) -> dict:
    at = DESCRIPTION.index("Schlossberg")
    stmt = institution_stmt(
        **{
            "kp:predicate": "kp:depictedPlace",
            "kp:object": "kp:place/label-schlossberg",
            "kp:origin": "llm-agent",
            "kp:status": "proposal",
            "kp:sourceField": "description",
            "kp:verbatim": "Schlossberg",
            "kp:span": [at, at + len("Schlossberg")],
            "kp:run": "kp:run/test",
        }
    )
    stmt.update(changes)
    return stmt


def test_register_classes_and_status() -> None:
    assert producer_class("kulturpool:edm") == "institution"
    # A label rule's match is the rule's proposal; no rule confirms its own match (REVIEW-02 R1).
    assert origin_of("rule:gnd-exact-unique-label") == "rule"
    assert initial_status("rule:gnd-exact-unique-label") == "proposal"
    assert origin_of("rule:date-year") == "institution"
    assert initial_status("rule:date-year") == "stated-by-source"
    assert initial_status("kulturpool:search") == "stated-by-source"
    assert initial_status("llm:dhinfra") == "proposal"
    assert initial_status("authority:gnd") == "proposal"
    assert origin_of("rule:gnd-sameas-wikidata") == "authority"
    assert initial_status("rule:gnd-sameas-wikidata") == "proposal"
    assert may_confirm("person:operator")
    assert not may_confirm("rule:gnd-type-granularity") and not may_confirm("rule:gnd-exact-unique-label")
    assert not may_confirm("llm:dhinfra")


def test_unregistered_producer_raises() -> None:
    with pytest.raises(ValueError, match="not registered"):
        producer_class("llm:somewhere-else")
    with pytest.raises(ValueError, match="not registered"):
        validate_statement(institution_stmt(), FIELDS, "kulturpool:unknown")


def test_valid_statements_pass() -> None:
    validate_statement(institution_stmt(), FIELDS, "kulturpool:search")
    validate_statement(llm_stmt(), FIELDS, "llm:dhinfra")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("kp:origin", "museum"),
        ("kp:status", "accepted"),
        ("kp:predicate", "kp:somewhere"),
        ("kp:sourceField", "coverage"),
    ],
)
def test_unknown_values_rejected(key: str, value: str) -> None:
    with pytest.raises(ValueError):
        validate_statement(institution_stmt(**{key: value}), FIELDS, "kulturpool:search")


def test_confirmed_by_llm_agent_rejected() -> None:
    with pytest.raises(ValueError, match="confirming producer"):
        validate_statement(llm_stmt(**{"kp:status": "confirmed"}), FIELDS, "llm:dhinfra")
    with pytest.raises(ValueError, match="confirming producer"):
        validate_statement(institution_stmt(**{"kp:status": "confirmed"}), FIELDS, "kulturpool:search")


def test_llm_value_not_at_span_rejected() -> None:
    with pytest.raises(ValueError, match="kp:span"):
        validate_statement(llm_stmt(**{"kp:span": [0, 11]}), FIELDS, "llm:dhinfra")


def test_llm_statement_needs_span_and_run() -> None:
    stmt = llm_stmt()
    del stmt["kp:run"]
    with pytest.raises(ValueError, match="kp:run"):
        validate_statement(stmt, FIELDS, "llm:dhinfra")
    stmt = llm_stmt()
    del stmt["kp:span"]
    with pytest.raises(ValueError, match="kp:span"):
        validate_statement(stmt, FIELDS, "llm:dhinfra")


def test_institution_value_not_in_field_rejected() -> None:
    with pytest.raises(ValueError, match="not a whole item"):
        validate_statement(institution_stmt(**{"kp:verbatim": "Wien"}), FIELDS, "kulturpool:search")


def test_origin_must_match_producer() -> None:
    with pytest.raises(ValueError, match="does not match producer"):
        validate_statement(institution_stmt(**{"kp:origin": "authority"}), FIELDS, "kulturpool:search")


def place(**geo_changes) -> dict:
    geo = {
        "schema:latitude": 47.066666,
        "schema:longitude": 15.45,
        "kp:origin": "authority",
        "prov:wasDerivedFrom": "https://d-nb.info/gnd/4021912-4",
    }
    geo.update(geo_changes)
    return {
        "@id": "kp:place/gnd-4021912-4",
        "@type": "schema:Place",
        "schema:name": "Graz",
        "kp:granularity": "settlement",
        "schema:sameAs": [
            {
                "@id": "https://d-nb.info/gnd/4021912-4",
                "kp:origin": "rule",
                "kp:status": "proposal",
                "kp:producer": "rule:gnd-exact-unique-label",
            }
        ],
        "schema:geo": geo,
        "kp:humanVerified": False,
    }


def test_place_with_authority_geo_passes() -> None:
    validate_place(place())
    validate_place(place(**{"prov:wasDerivedFrom": "http://www.wikidata.org/entity/Q13298"}))


@pytest.mark.parametrize("origin", ["llm-agent", "institution"])
def test_coordinates_without_authority_origin_rejected(origin: str) -> None:
    with pytest.raises(ValueError, match="origin authority"):
        validate_place(place(**{"kp:origin": origin}))


def test_coordinates_without_authority_uri_rejected() -> None:
    with pytest.raises(ValueError, match="derived"):
        validate_place(place(**{"prov:wasDerivedFrom": "https://example.org/geo"}))


def test_producer_is_required() -> None:
    with pytest.raises(ValueError, match="no producer"):
        validate_statement(institution_stmt(), FIELDS, None)


def test_institution_substring_of_item_rejected() -> None:
    # "ra" occurs in "Graz" but is not a label the institution states.
    with pytest.raises(ValueError, match="whole item"):
        validate_statement(institution_stmt(**{"kp:verbatim": "ra"}), FIELDS, "kulturpool:search")


def test_llm_span_across_list_items_rejected() -> None:
    fields = {"description": ["Blick auf Graz", "Wien im Hintergrund"]}
    text = "\n".join(fields["description"])
    probe = "z" + "\n" + "W"
    at = text.index(probe)
    stmt = llm_stmt(**{"kp:verbatim": probe, "kp:span": [at, at + 3]})
    with pytest.raises(ValueError, match="list-item boundary"):
        validate_statement(stmt, fields, "llm:dhinfra")


def test_llm_span_inside_a_word_rejected() -> None:
    fields = {"description": ["Ein Kalender von 1890"]}
    at = "Ein Kalender von 1890".index("lend")
    stmt = llm_stmt(**{"kp:verbatim": "lend", "kp:span": [at, at + 4]})
    with pytest.raises(ValueError, match="token-bounded"):
        validate_statement(stmt, fields, "llm:dhinfra")


@pytest.mark.parametrize("origin", ["llm-agent", "institution", "rule"])
def test_confirmed_same_as_needs_a_confirming_producer(origin: str) -> None:
    entity = place()
    entity["schema:sameAs"] = [
        {
            "@id": "https://d-nb.info/gnd/4021912-4",
            "kp:origin": origin,
            "kp:status": "confirmed",
        }
    ]
    with pytest.raises(ValueError, match="sameAs confirmed"):
        validate_place(entity)


def test_same_as_id_must_be_authority_uri_or_institution_urn() -> None:
    entity = place()
    entity["schema:sameAs"] = [
        {
            "@id": "https://example.org/place/1",
            "kp:origin": "institution",
            "kp:status": "stated-by-source",
        }
    ]
    with pytest.raises(ValueError, match="neither an authority URI"):
        validate_place(entity)
    entity["schema:sameAs"] = [
        {
            "@id": "urn:GrazMuseum5:place:x",
            "kp:origin": "llm-agent",
            "kp:status": "proposal",
        }
    ]
    with pytest.raises(ValueError, match="neither an authority URI"):
        validate_place(entity)
    entity["schema:sameAs"] = [
        {
            "@id": "urn:GrazMuseum5:place:x",
            "kp:origin": "institution",
            "kp:status": "stated-by-source",
        }
    ]
    validate_place(entity)


def gazetteer_stmt(**changes) -> dict:
    at = DESCRIPTION.index("Schlossberg")
    stmt = llm_stmt(
        **{
            "kp:predicate": "kp:place",
            "kp:object": "kp:place/gnd-4119874-8",
            "kp:origin": "rule",
            "kp:status": "proposal",
            "kp:span": [at, at + len("Schlossberg")],
            "kp:producer": "rule:gazetteer-text",
        }
    )
    del stmt["kp:run"]
    stmt.update(changes)
    return stmt


def test_gazetteer_proposes_with_span_and_never_confirms() -> None:
    # A gazetteer match in free text is the rule's claim (origin rule), not the authority's.
    assert origin_of("rule:gazetteer-text") == "rule"
    assert initial_status("rule:gazetteer-text") == "proposal"
    validate_statement(gazetteer_stmt(), FIELDS, "rule:gazetteer-text")
    with pytest.raises(ValueError, match="does not match producer"):
        validate_statement(gazetteer_stmt(**{"kp:origin": "authority"}), FIELDS, "rule:gazetteer-text")
    with pytest.raises(ValueError, match="cannot be stated-by-source"):
        validate_statement(gazetteer_stmt(**{"kp:status": "stated-by-source"}), FIELDS, "rule:gazetteer-text")
    stmt = gazetteer_stmt()
    del stmt["kp:span"]
    with pytest.raises(ValueError, match="kp:span"):
        validate_statement(stmt, FIELDS, "rule:gazetteer-text")
    with pytest.raises(ValueError, match="kp:span"):
        validate_statement(gazetteer_stmt(**{"kp:span": [0, 11]}), FIELDS, "rule:gazetteer-text")


def test_role_rule_states_and_must_match_kp_producer() -> None:
    stmt = institution_stmt(
        **{
            "kp:predicate": "kp:depictedPlace",
            "kp:producer": "rule:kp-spatial-depicted",
        }
    )
    validate_statement(stmt, FIELDS, "rule:kp-spatial-depicted")
    assert initial_status("rule:kp-spatial-depicted") == "stated-by-source"
    with pytest.raises(ValueError, match="is not the statement's producer"):
        validate_statement(stmt, FIELDS, "rule:kp-coverage-place")


def test_time_span_contract() -> None:
    span = {
        "kp:begin": 1883,
        "kp:end": 1930,
        "kp:origin": "institution",
        "kp:sourceField": "created",
        "kp:edtf": "1883/1930",
        "kp:original": "1883 - 1930",
        "kp:producer": "rule:date-range",
    }
    validate_time_span(span, "kp:record/x")
    with pytest.raises(ValueError, match="ordered integers"):
        validate_time_span({**span, "kp:begin": 1931}, "kp:record/x")
    with pytest.raises(ValueError, match="keys"):
        validate_time_span({**span, "kp:extra": 1}, "kp:record/x")
    with pytest.raises(ValueError, match="not registered"):
        validate_time_span({**span, "kp:producer": "rule:guess"}, "kp:record/x")
    # A producer whose origin is not the span's raises ValueError (not KeyError).
    with pytest.raises(ValueError, match="does not match origin"):
        validate_time_span({**span, "kp:producer": "rule:gazetteer-text"}, "kp:record/x")
    with pytest.raises(ValueError, match="role"):
        validate_time_span({**span, "kp:timeRole": "subject"}, "kp:record/x")


def test_relation_outside_graph_rejected() -> None:
    relation = {
        "@id": "kp:rel/samePlace/1",
        "@type": "kp:Relation",
        "kp:relationType": "kp:samePlace",
        "kp:source": "kp:record/a",
        "kp:target": "kp:group/samePlace/g",
        "kp:origin": "institution",
        "kp:status": "stated-by-source",
        "kp:humanVerified": False,
    }
    validate_relation(relation, {"kp:record/a", "kp:group/samePlace/g"})
    with pytest.raises(ValueError, match="outside the graph"):
        validate_relation(relation, {"kp:record/a"})
    with pytest.raises(ValueError, match="origin"):
        validate_relation({**relation, "kp:origin": "guess"}, {"kp:record/a", "kp:group/samePlace/g"})


def test_institution_geo_stays_apart_from_authority_geo() -> None:
    entity = place()
    del entity["schema:geo"]
    entity["kp:institutionGeo"] = {
        "schema:latitude": 38.5,
        "schema:longitude": 33.0,
        "kp:origin": "institution",
        "prov:wasDerivedFrom": "https://arche.acdh.oeaw.ac.at/api/1",
    }
    validate_place(entity)
    with pytest.raises(ValueError, match="beside authority coordinates"):
        validate_place({**place(), "kp:institutionGeo": entity["kp:institutionGeo"]})
    entity["kp:institutionGeo"] = {**entity["kp:institutionGeo"], "kp:origin": "authority"}
    with pytest.raises(ValueError, match="origin institution"):
        validate_place(entity)


def test_within_links_need_origin_source_target_and_no_cycle() -> None:
    # Graz (GND 4021912-4) lies within Steiermark (GND 4057138-5) by the GND superior relation.
    graz = {**place(), "kp:within": [{"@id": "kp:place/gnd-4057138-5", "kp:origin": "authority",
                                      "prov:wasDerivedFrom": "https://d-nb.info/gnd/4021912-4"}]}  # fmt: skip
    validate_place(graz)
    steiermark = {**place(), "@id": "kp:place/gnd-4057138-5", "schema:name": "Steiermark"}
    validate_within({graz["@id"]: graz, steiermark["@id"]: steiermark})
    with pytest.raises(ValueError, match="not an entity of the graph"):
        validate_within({graz["@id"]: graz})
    cyclic = {**steiermark, "kp:within": [{**graz["kp:within"][0], "@id": graz["@id"]}]}
    with pytest.raises(ValueError, match="cycle"):
        validate_within({graz["@id"]: graz, cyclic["@id"]: cyclic})
    for broken, message in (
        ({"kp:origin": "llm-agent"}, "neither institution nor authority"),
        ({"prov:wasDerivedFrom": None}, "wasDerivedFrom"),
        ({"@id": graz["@id"]}, "not another kp:place"),
    ):
        with pytest.raises(ValueError, match=message):
            validate_place({**graz, "kp:within": [{**graz["kp:within"][0], **broken}]})
