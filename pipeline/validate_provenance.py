"""Run SHACL on the candidate JSON-LD provenance examples (flat script pipeline).

Run python -m pipeline.validate_provenance after analysis.provenance_preview.
RDFLib and pySHACL are validation dependencies.
"""

import json
from copy import deepcopy
from pathlib import Path

ROOT = Path("data/analysis/provenance-preview")
SHAPES = Path("schema/shapes.ttl")


def validate_examples(root: Path = ROOT) -> dict:
    """Check all candidate examples and verify that broken references fail."""
    from pyshacl import validate
    from rdflib import Graph

    inputs = json.loads((root / "runs.jsonld").read_bytes())
    cases = json.loads((root / "before-after.json").read_bytes())
    claims = [claim for case in cases.values() for claim in case["after"]["proposals"]]
    if not claims:
        raise ValueError("No provenance claims in candidate cases")
    shapes = Graph().parse(SHAPES, format="turtle")

    def check(nodes: list[dict], expected: bool, label: str) -> None:
        document = {**inputs, "@graph": [*inputs["@graph"], *nodes]}
        graph = Graph().parse(data=json.dumps(document), format="json-ld")
        conforms, _, report = validate(graph, shacl_graph=shapes)
        if conforms != expected:
            raise ValueError(f"{label}: unexpected SHACL result\n{report}")

    check(claims, True, "positive cases")
    broken_run = deepcopy(claims[0])
    broken_run["prov:wasGeneratedBy"] = {"@id": "urn:missing:activity"}
    check([broken_run], False, "dangling run")
    broken_source = deepcopy(claims[0])
    broken_source["prov:wasDerivedFrom"]["oa:hasSource"] = {
        "@id": "urn:missing:evidence"
    }
    check([broken_source], False, "dangling source")
    wrong_quote = deepcopy(claims[0])
    wrong_quote["prov:wasDerivedFrom"]["oa:hasSelector"][0]["oa:exact"] = "Broken"
    check([wrong_quote], False, "incorrect quote")
    return {"positiveClaims": len(claims), "rejectedNegativeCases": 3}


if __name__ == "__main__":
    print(json.dumps(validate_examples()))
