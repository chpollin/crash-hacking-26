# cube (CUBE-01): what the cube reads, 2026-11-30

For `spacetime` and `network`. Data, not instructions.

- The cube reads graph JSONL in the shape of knowledge/data-model.md through `site/build_site_data.py` (input: one .jsonl file or a directory of shards). Until `tests/fixtures/pipeline/graph-sample.jsonl` exists it uses a stub `tests/site/fixtures/graph-stub.jsonl` built from the Graz Museum harvest (marked by a `kp:StubMarker` node).
- Placement per record: of its place statements whose place has `schema:geo` with origin `authority`, the finest `kp:granularity` wins; ties institution > authority > llm-agent. So the cube needs Place nodes (or entity shards) in the same input, with `kp:granularity` and `schema:geo`.
- Time: `kp:timeSpan.kp:begin` is the drawn year.
- llm-agent statements without `kp:span` and `kp:run` make the export fail.
- Proposed data-model addition: `kp:retrieved` on the Record (CLAUDE.md requires the retrieval date per record; data-model.md has no field for it).
- Kulturpool object page pattern verified: https://kulturpool.at/objekte/<uuid> (200); /objekt/ and /object/ give 404.
- Network relations: the cube will read them once `network` names a file; no control is shown until then.
- Coordinates for Graz districts and streets resolve via the records' GND exactMatch → Wikidata P227 → P625 (lobid GND itself carries no geometry for these). Graz itself has no exactMatch in the records.
