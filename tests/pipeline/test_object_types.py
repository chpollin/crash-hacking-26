"""Test the object-type projection used by stage 7 on the raw sample."""

import pytest

from pipeline.normalise import canonical_record, raw_fields


def test_raw_object_types_keep_vocab_labels_and_identifiers() -> None:
    uri = "http://vocab.getty.edu/aat/300041273"
    cho = {
        "edmType": ["image", {"@value": "IMAGE", "@language": "und"}],
        "dcType": [
            {"@value": "Druckgraphik", "@language": "de"},
            {
                "id": uri,
                "prefLabel": ["Druckgraphik", {"@value": "print", "@language": "en"}],
            },
            {"id": "urn:type:label-missing"},
            {"@value": " Fotografia ", "@language": "it"},
            {"@value": " ", "@language": "de"},
            uri,
        ],
    }
    fields = raw_fields({"content": {"aggregatedCHO": cho}})
    assert fields["edmType"] == "IMAGE"
    assert fields["dcType"] == [
        "Druckgraphik",
        "print",
        uri,
        "urn:type:label-missing",
        " Fotografia ",
    ]


@pytest.mark.parametrize("edm_type", [None, "OTHER", ["IMAGE", "TEXT"]])
def test_raw_object_types_handle_unknown_and_conflicting_values(
    edm_type: object,
) -> None:
    fields = raw_fields(
        {"content": {"aggregatedCHO": {"edmType": edm_type, "dcType": [" ", None]}}}
    )
    assert fields["edmType"] is None
    assert fields["dcType"] == []


def test_has_type_keeps_original_paths_labels_and_authority_id() -> None:
    cho = {
        "hasType": [
            " ",
            {
                "@id": "http://vocab.getty.edu/aat/300034787",
                "prefLabel": [
                    {"@value": "Architekturzeichnung", "@language": "de"},
                    {"@value": "architectural drawings", "@language": "en"},
                ],
            },
            "Historisches Artefakt",
        ],
    }
    line = {"kp_id": "test", "content": {"aggregatedCHO": cho}}
    fields = raw_fields(line)
    record, _ = canonical_record(line, "2026-11-30")
    path = ["content", "aggregatedCHO", "hasType"]
    assert (
        record["hasType"]
        == fields["hasType"]
        == [
            {
                "sourcePath": [*path, 1],
                "id": "http://vocab.getty.edu/aat/300034787",
                "labels": [
                    {"value": "Architekturzeichnung", "language": "de"},
                    {"value": "architectural drawings", "language": "en"},
                ],
            },
            {
                "sourcePath": [*path, 2],
                "id": None,
                "labels": [
                    {"value": "Historisches Artefakt", "language": None},
                ],
            },
        ]
    )
