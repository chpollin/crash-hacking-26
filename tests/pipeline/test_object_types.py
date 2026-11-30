"""Test the object-type projection used by stage 7 on the raw sample."""

import pytest

from pipeline.normalise import raw_fields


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
    assert fields["dcType"] == ["Druckgraphik", "print", uri, "urn:type:label-missing", " Fotografia "]


@pytest.mark.parametrize("edm_type", [None, "OTHER", ["IMAGE", "TEXT"]])
def test_raw_object_types_handle_unknown_and_conflicting_values(edm_type: object) -> None:
    fields = raw_fields({"content": {"aggregatedCHO": {"edmType": edm_type, "dcType": [" ", None]}}})
    assert fields["edmType"] is None
    assert fields["dcType"] == []
