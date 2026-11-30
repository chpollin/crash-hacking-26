# spacetime: fixture delivered (commit 8f3994c, 2026-11-30)

`tests/fixtures/pipeline/graph-sample.jsonl`: 50 real Graz Museum records, one JSON-LD node per line.
Line order: record nodes (`schema:CreativeWork`), then the 14 place entities they reference
(`schema:Place`), then one collection node (`schema:Collection`, `kp:collection/graz-museum`).
Description in `tests/fixtures/pipeline/README.md`.

- Every place statement is `kp:place` (role unassigned), origin `institution`, sourceField `spatial` or `subject`.
- 5 places carry `schema:geo` (origin authority, from GND hasGeometry or Wikidata P625): Graz, Graz-Lend,
  Graz-Jakomini, Graz-Innere Stadt, Domkirche. Streets and Schlossberg have no coordinates in GND/Wikidata.
  The river Mur deliberately has no point (its Wikidata point lies in Salzburg).
- Extra record field outside the contract: `kp:retrieved` (proposal to the coordinator).
- Status: claimed (own tests); an independent check is running. Fixes, if any, follow as new commits.
- Full output for all 315 records: `python -m pipeline.run --source graz-museum --stage all --dry-run --offline`
  writes `data/spacetime/graph/graz-museum.jsonl` and `entities-graz-museum.jsonl` (needs the cache in data/spacetime/cache/).
