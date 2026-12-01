import pytest

from analysis.provenance_preview import evidence, locate_text, proposal


def test_joined_offsets_resolve_to_the_original_value() -> None:
    values = ["", "Wien", {"@value": "😀 Wien", "@language": "de"}]
    assert locate_text(values, [7, 11], "Wien") == (2, "😀 Wien", [2, 6])
    assert locate_text(values, [2, 6], "en\n😀") is None


def test_proposal_keeps_source_and_generation_as_independent_links() -> None:
    source = evidence(
        "object", "urn:sha256:snapshot", "title", "in Wien", 0, "Wien", [3, 7]
    )
    run = {"@id": "urn:sha256:run"}
    claim = proposal(
        "object",
        source,
        run,
        "kp:place",
        {"@id": "https://d-nb.info/gnd/4066009-6"},
        "old",
    )
    selectors = claim["prov:wasDerivedFrom"]["oa:hasSelector"]
    assert selectors[0] == {"@type": "oa:TextQuoteSelector", "oa:exact": "Wien"}
    assert selectors[1] == {
        "@type": "oa:TextPositionSelector",
        "oa:start": 3,
        "oa:end": 7,
    }
    assert claim["prov:wasGeneratedBy"] == run
    assert claim["kp:status"] == "proposal"
    assert "schema:sameAs" not in claim
    with pytest.raises(ValueError, match="invalid evidence span"):
        evidence("object", "urn:sha256:snapshot", "title", "in Wien", 0, "Wien", [2, 6])
