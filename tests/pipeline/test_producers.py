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
    validate_record,
    validate_relation,
    validate_span_original,
    validate_time_span,
    validate_within,
)
from schema.producers import validate_statement as _validate_statement


def validate_statement(stmt: dict, fields: dict, producer: object) -> None:
    """The validator with kp:producer filled from the producer when a case leaves it out."""
    _validate_statement({"kp:producer": producer, **stmt}, fields, producer)


def test_statement_requires_kp_producer() -> None:
    with pytest.raises(ValueError, match="lacks kp:producer"):
        _validate_statement(institution_stmt(), FIELDS, "kulturpool:search")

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
        "@id": "kp:stmt/f48ea48a-4db3-46d2-85cd-b37c840de105/0a1b2c3d4e5f",
        "kp:predicate": "kp:place",
        "kp:object": "kp:place/gnd-4021912-4",
        "kp:origin": "institution",
        "kp:status": "stated-by-source",
        "kp:sourceField": "spatial",
        "kp:verbatim": "Graz",
        "kp:concerns": "object",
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
    # The pipeline parses the date strings itself: a span is the rule's reading (PRINCIPLES-01).
    assert origin_of("rule:date-year") == "rule"
    assert initial_status("rule:date-year") == "proposal"
    assert initial_status("rule:kp-spatial-place") == "stated-by-source"
    assert initial_status("kulturpool:search") == "stated-by-source"
    assert initial_status("llm:deepseek-v4.1-flash") == "proposal"
    assert initial_status("authority:gnd") == "proposal"
    assert origin_of("rule:gnd-sameas-wikidata") == "authority"
    assert initial_status("rule:gnd-sameas-wikidata") == "proposal"
    assert may_confirm("person:operator")
    assert not may_confirm("rule:gnd-type-granularity") and not may_confirm("rule:gnd-exact-unique-label")
    assert not may_confirm("llm:deepseek-v4.1-flash")


def test_unregistered_producer_raises() -> None:
    with pytest.raises(ValueError, match="not registered"):
        producer_class("llm:somewhere-else")
    with pytest.raises(ValueError, match="not registered"):
        validate_statement(institution_stmt(), FIELDS, "kulturpool:unknown")


def test_valid_statements_pass() -> None:
    validate_statement(institution_stmt(), FIELDS, "kulturpool:search")
    validate_statement(llm_stmt(), FIELDS, "llm:deepseek-v4.1-flash")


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
        validate_statement(llm_stmt(**{"kp:status": "confirmed"}), FIELDS, "llm:deepseek-v4.1-flash")
    with pytest.raises(ValueError, match="confirming producer"):
        validate_statement(institution_stmt(**{"kp:status": "confirmed"}), FIELDS, "kulturpool:search")


def test_llm_value_not_at_span_rejected() -> None:
    with pytest.raises(ValueError, match="kp:span"):
        validate_statement(llm_stmt(**{"kp:span": [0, 11]}), FIELDS, "llm:deepseek-v4.1-flash")


def test_llm_statement_needs_span_and_run() -> None:
    stmt = llm_stmt()
    del stmt["kp:run"]
    with pytest.raises(ValueError, match="kp:run"):
        validate_statement(stmt, FIELDS, "llm:deepseek-v4.1-flash")
    stmt = llm_stmt()
    del stmt["kp:span"]
    with pytest.raises(ValueError, match="kp:span"):
        validate_statement(stmt, FIELDS, "llm:deepseek-v4.1-flash")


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
        validate_statement(stmt, fields, "llm:deepseek-v4.1-flash")


def test_llm_span_inside_a_word_rejected() -> None:
    fields = {"description": ["Ein Kalender von 1890"]}
    at = "Ein Kalender von 1890".index("lend")
    stmt = llm_stmt(**{"kp:verbatim": "lend", "kp:span": [at, at + 4]})
    with pytest.raises(ValueError, match="token-bounded"):
        validate_statement(stmt, fields, "llm:deepseek-v4.1-flash")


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
            "kp:predicate": "kp:place",
            "kp:producer": "rule:kp-spatial-place",
        }
    )
    validate_statement(stmt, FIELDS, "rule:kp-spatial-place")
    with pytest.raises(ValueError, match="is not the statement's producer"):
        validate_statement(stmt, FIELDS, "rule:kp-coverage-place")


def test_time_span_contract() -> None:
    span = {
        "kp:begin": 1883,
        "kp:end": 1930,
        "kp:origin": "rule",
        "kp:sourceField": "created",
        "kp:edtf": "1883/1930",
        "kp:original": "1883 - 1930",
        "kp:producer": "rule:date-range",
        "kp:concerns": "object",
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
        validate_time_span({**span, "kp:producer": "kulturpool:edm"}, "kp:record/x")
    with pytest.raises(ValueError, match="role"):
        validate_time_span({**span, "kp:timeRole": "subject"}, "kp:record/x")


def test_relation_outside_graph_rejected() -> None:
    relation = {
        "@id": "kp:rel/samePlace/1",
        "@type": "kp:Relation",
        "kp:relationType": "kp:samePlace",
        "kp:source": "kp:record/a",
        "kp:target": "kp:group/samePlace/g",
        "kp:basis": "kp:place/gnd-4021912-4",
        "kp:rule": "rule:same-place",
        "kp:origin": "rule",
        "kp:status": "proposal",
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
        "kp:producer": "kulturpool:edm",
    }
    validate_place(entity)
    # Beside authority coordinates where they conflict (reconcile keeps it only then).
    validate_place({**place(), "kp:institutionGeo": entity["kp:institutionGeo"]})
    with pytest.raises(ValueError, match="institution producer"):
        validate_place({**entity, "kp:institutionGeo": {**entity["kp:institutionGeo"], "kp:producer": "authority:gnd"}})
    entity["kp:institutionGeo"] = {**entity["kp:institutionGeo"], "kp:origin": "authority"}
    with pytest.raises(ValueError, match="origin institution"):
        validate_place(entity)


def test_doubted_institution_link_validates() -> None:
    # S2 Mahler: "Aldeburgh" with GeoNames 3435910 (Buenos Aires): the link stays, doubted.
    entity = {**place(), "schema:sameAs": [{"@id": "https://sws.geonames.org/3435910/", "kp:origin": "institution",
                                           "kp:status": "doubted", "kp:producer": "rule:institution-link-doubt"}]}  # fmt: skip
    del entity["schema:geo"]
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


def _record(**changes: object) -> dict:
    # Graz Museum FOT-00083: url, provider and CC0 rights as the export states them.
    node = {
        "@id": "kp:record/f48ea48a-4db3-46d2-85cd-b37c840de105",
        "schema:url": "https://www.grazmuseumonline.at/objekt/FOT-00083",
        "schema:provider": "kp:collection/graz-museum",
        "kp:objectRightsUri": "http://creativecommons.org/publicdomain/zero/1.0/",
        "kp:metadataRights": "http://creativecommons.org/publicdomain/zero/1.0/",
        "kp:attribution": None,
        "kp:placedBy": "kp:stmt/f48ea48a-4db3-46d2-85cd-b37c840de105/0a1b2c3d4e5f",
        "kp:placementOrigin": "authority",
        "kp:statements": [{"@id": "kp:stmt/f48ea48a-4db3-46d2-85cd-b37c840de105/0a1b2c3d4e5f",
                           "kp:origin": "institution", "kp:predicate": "kp:place", "kp:concerns": "object"}],
    }  # fmt: skip
    node.update(changes)
    return {k: v for k, v in node.items() if v != "DROP"}


@pytest.mark.parametrize("key", ["schema:url", "schema:provider", "kp:objectRightsUri", "kp:metadataRights"])
def test_record_requires_source_and_rights(key: str) -> None:
    validate_record(_record())
    with pytest.raises(ValueError, match=f"lacks {key}"):
        validate_record(_record(**{key: "DROP"}))
    with pytest.raises(ValueError, match=f"lacks {key}"):
        validate_record(_record(**{key: None}))


def test_record_with_cc_image_requires_attribution() -> None:
    by_nc = "http://creativecommons.org/licenses/by-nc/4.0/"
    with pytest.raises(ValueError, match="attribution"):
        validate_record(_record(**{"kp:objectRightsUri": by_nc}))
    validate_record(_record(**{"kp:objectRightsUri": by_nc, "kp:attribution": "Titel, OÖ Landes-Kultur GmbH, CC BY-NC 4.0"}))
    with pytest.raises(ValueError, match="CC0"):
        validate_record(_record(**{"kp:metadataRights": by_nc}))


def test_record_accepts_object_types_alongside_legacy_records() -> None:
    validate_record(_record())
    validate_record(_record(**{"kp:edmType": None, "kp:dcType": []}))
    validate_record(_record(**{"kp:edmType": "IMAGE", "kp:dcType": ["Druckgraphik"]}))
    with pytest.raises(ValueError, match="kp:edmType"):
        validate_record(_record(**{"kp:edmType": "OTHER"}))
    with pytest.raises(ValueError, match="kp:dcType"):
        validate_record(_record(**{"kp:dcType": ["Druckgraphik", " "]}))


def test_iiif_image_api_only_beside_a_service() -> None:
    service = "https://www.digital.wienbibliothek.at/i3f/v20/4252677"
    validate_record(_record(**{"kp:iiifService": service, "kp:iiifImageApi": "2"}))
    validate_record(_record(**{"kp:iiifService": service, "kp:iiifImageApi": None}))
    with pytest.raises(ValueError, match="kp:iiifImageApi"):
        validate_record(_record(**{"kp:iiifService": None, "kp:iiifImageApi": "3"}))
    with pytest.raises(ValueError, match="kp:iiifImageApi"):
        validate_record(_record(**{"kp:iiifService": service, "kp:iiifImageApi": "1"}))


def test_placement_rule_kind_only_on_rule_placements() -> None:
    stmt_id = "kp:stmt/f48ea48a-4db3-46d2-85cd-b37c840de105/0a1b2c3d4e5f"
    link = _record(**{"kp:placementOrigin": "rule", "kp:placementRuleKind": "link"})
    validate_record(link)
    text = _record(**{"kp:placementOrigin": "rule", "kp:placementRuleKind": "text",
                      "kp:statements": [{"@id": stmt_id, "kp:origin": "rule", "kp:predicate": "kp:place",
                                         "kp:concerns": "object"}]})  # fmt: skip
    validate_record(text)
    with pytest.raises(ValueError, match="concerns 'person'"):
        validate_record({**text, "kp:statements": [{**text["kp:statements"][0], "kp:concerns": "person"}]})
    with pytest.raises(ValueError, match="primary kp:timeSpan"):
        validate_record(_record(**{"kp:timeSpan": {"kp:concerns": "person"}}))
    with pytest.raises(ValueError, match="does not fit"):
        validate_record({**text, "kp:placementRuleKind": "link"})
    with pytest.raises(ValueError, match="neither text nor link"):
        validate_record(_record(**{"kp:placementOrigin": "rule"}))
    with pytest.raises(ValueError, match="not rule"):
        validate_record(_record(**{"kp:placementRuleKind": "link"}))


# Relations as network/build.py writes them on S1 (fix round 2 register).
GRAPH = {"kp:record/2d72ff32-ffd9-4c35-9ff7-1959bfac591c", "kp:record/42641771-39a6-4056-ae31-913468fe2cec"}
SAME_CREATOR = {
    "@id": "kp:rel/sameCreator/164ffeaa24ffcef5", "@type": "kp:Relation", "kp:relationType": "kp:sameCreator",
    "kp:source": "kp:record/2d72ff32-ffd9-4c35-9ff7-1959bfac591c",
    "kp:target": "kp:record/42641771-39a6-4056-ae31-913468fe2cec",
    "kp:basis": "kp:person/austrian-centre-for-digital-humanities/i-a94d202cc762", "kp:evidence": [],
    "kp:origin": "rule", "kp:rule": "rule:same-creator", "kp:status": "proposal", "kp:humanVerified": False,
    "kp:sourceValues": [
        {"kp:record": "kp:record/2d72ff32-ffd9-4c35-9ff7-1959bfac591c", "kp:sourceField": "creator",
         "kp:verbatim": "Karl Baedeker"},
        {"kp:record": "kp:record/42641771-39a6-4056-ae31-913468fe2cec", "kp:sourceField": "creator",
         "kp:verbatim": "Karl Baedeker"},
    ],
}  # fmt: skip


def test_relation_rule_register() -> None:
    validate_relation(SAME_CREATOR, GRAPH)
    with pytest.raises(ValueError, match="lacks the prefix 'rule:'"):
        validate_relation({**SAME_CREATOR, "kp:rule": "same-creator"}, GRAPH)
    with pytest.raises(ValueError, match="not a registered relation rule"):
        validate_relation({**SAME_CREATOR, "kp:rule": "rule:same-anything"}, GRAPH)
    with pytest.raises(ValueError, match="does not produce"):
        validate_relation({**SAME_CREATOR, "kp:rule": "rule:same-place"}, GRAPH)
    assert origin_of("rule:same-creator") == "rule" and origin_of("rule:stated-reference") == "institution"


def test_relation_origin_and_status() -> None:
    with pytest.raises(ValueError, match="confirmed"):
        validate_relation({**SAME_CREATOR, "kp:status": "confirmed"}, GRAPH)
    with pytest.raises(ValueError, match="proposal with origin rule"):
        validate_relation({**SAME_CREATOR, "kp:origin": "institution", "kp:status": "stated-by-source"}, GRAPH)
    validate_relation({**SAME_CREATOR, "kp:origin": "llm-agent"}, GRAPH)
    reference = {**SAME_CREATOR, "kp:relationType": "kp:references", "kp:rule": "rule:stated-reference",
                 "kp:basis": "https://example.org/object/1"}  # fmt: skip
    with pytest.raises(ValueError, match="stated-by-source"):
        validate_relation(reference, GRAPH)
    validate_relation({**reference, "kp:origin": "institution", "kp:status": "stated-by-source"}, GRAPH)


def test_relation_basis_shapes() -> None:
    with pytest.raises(ValueError, match="kp:sourceValues"):
        validate_relation({**SAME_CREATOR, "kp:sourceValues": []}, GRAPH)
    with pytest.raises(ValueError, match="kp:sourceValues"):
        validate_relation({**SAME_CREATOR, "kp:sourceValues": [{"kp:record": "kp:record/x", "kp:verbatim": "K"}]},
                          GRAPH)  # fmt: skip
    with pytest.raises(ValueError, match="non-empty string"):
        validate_relation({**SAME_CREATOR, "kp:basis": 7}, GRAPH)
    letters = {**SAME_CREATOR, "kp:relationType": "kp:correspondence", "kp:rule": "rule:letter-edge",
               "kp:basis": sorted(GRAPH)}  # fmt: skip
    validate_relation(letters, GRAPH)
    with pytest.raises(ValueError, match="letters outside"):
        validate_relation({**letters, "kp:basis": ["kp:record/x"]}, GRAPH)


def test_person_may_confirm_a_same_as() -> None:
    entity = place()
    entity["schema:sameAs"] = [{"@id": "https://d-nb.info/gnd/4021912-4", "kp:origin": "rule",
                                "kp:status": "confirmed", "kp:producer": "person:operator"}]  # fmt: skip
    validate_place(entity)


def test_time_span_years_are_integers_not_bools_and_name_a_producer() -> None:
    span = {"kp:begin": 1883, "kp:end": 1930, "kp:origin": "rule", "kp:sourceField": "created",
            "kp:producer": "rule:date-range", "kp:concerns": "object"}  # fmt: skip
    validate_time_span(span, "kp:record/x")
    with pytest.raises(ValueError, match="ordered integers"):
        validate_time_span({**span, "kp:begin": True, "kp:end": True}, "kp:record/x")
    with pytest.raises(ValueError, match="keys"):
        validate_time_span({k: v for k, v in span.items() if k != "kp:producer"}, "kp:record/x")


def test_span_original_is_the_raw_date_value() -> None:
    # Graz Museum FOT-00083 states created "1883 - 1930".
    span = {"kp:sourceField": "created", "kp:original": "1883 - 1930"}
    validate_span_original(span, {"created": ["1883 - 1930"]}, "kp:record/x")
    with pytest.raises(ValueError, match="not in the raw field"):
        validate_span_original(span, {"created": ["1883"]}, "kp:record/x")


def test_within_cites_an_authority_uri() -> None:
    entity = {**place(), "kp:within": [{"@id": "kp:place/wikidata-Q41358", "kp:origin": "institution",
                                        "prov:wasDerivedFrom": "spatial"}]}  # fmt: skip
    with pytest.raises(ValueError, match="no authority URI"):
        validate_place(entity)
    entity["kp:within"][0]["prov:wasDerivedFrom"] = "http://www.wikidata.org/entity/Q41358"
    validate_place(entity)


def test_correspondence_joins_persons_with_letters_in_the_graph() -> None:
    # S2 network output: a Wienbibliothek letter edge from writer to addressee, its letter in kp:basis.
    letter = "kp:record/5f040012-8e90-49c3-aaf7-ccbcea83f6b8"
    edge = {
        "@id": "kp:rel/correspondence/af603c9bf1256f5a", "@type": "kp:Relation",
        "kp:relationType": "kp:correspondence", "kp:source": "kp:person/a-026c57728c67",
        "kp:target": "kp:person/a-a49f042df53b", "kp:basis": [letter], "kp:letters": 1, "kp:origin": "rule",
        "kp:rule": "rule:letter-edge", "kp:status": "proposal", "kp:humanVerified": False,
    }  # fmt: skip
    validate_relation(edge, {letter})
    with pytest.raises(ValueError, match="letters outside the graph"):
        validate_relation(edge, set())
    # Person ends are admitted for correspondence only.
    with pytest.raises(ValueError, match="outside the graph"):
        validate_relation({**SAME_CREATOR, "kp:target": "kp:person/a-a49f042df53b"}, GRAPH)


def test_within_rejects_a_child_coarser_than_its_parent() -> None:
    # S2 before fix round 3: GeoNames "Vienna" (A.ADM2, region) within the settlement Wien.
    vienna = {**place(), "@id": "kp:place/geonames-2761333", "kp:granularity": "region",
              "kp:within": [{"@id": "kp:place/gnd-4066009-6", "kp:origin": "authority",
                             "prov:wasDerivedFrom": "https://sws.geonames.org/2761333/"}]}  # fmt: skip
    wien = {**place(), "@id": "kp:place/gnd-4066009-6", "kp:granularity": "settlement"}
    with pytest.raises(ValueError, match="lies within the finer settlement"):
        validate_within({vienna["@id"]: vienna, wien["@id"]: wien})
    validate_within({vienna["@id"]: {**vienna, "kp:granularity": "district"}, wien["@id"]: wien})
