# Journal

## Open

- Decisions of the human operator listed in [plan.md](plan.md#open): relation types, place roles, rendering technology, time semantics (three DATA-03 questions), persons and themes as graph entities, image rule and institution coordinates, a categorial and a relational cube, external sources and a GeoNames account.
- Content acceptance of [data.md](data.md) and [api.md](api.md) by the human operator.
- All personas and user stories in [specification.md](specification.md) are agent proposals and wait for adoption.
- Scholarly validation of a sample of rule and LLM placements is not yet planned with a person ([testing.md](testing.md)).
- Three pipeline tests fail during spacetime's fix round (A1); the offline rerun test is the check behind Trust 4.
- Running lanes: A1 spacetime (fix round, then graphs S2 and S3), A2/A3 cube (shared core, semantic zooming, S2/S3), A4 data (figures done; per-collection figures with network), A5 network (vault from S2/S3), A6 regesta (benchmark on mains power, needs the human operator), A7/A8 research subagents (space-time cube and zooming; WebGL, EDTF, metadata quality, reconciliation).
- After A1: an independent check of the S2 graph against the raw records (A9).
- After A7/A8: knowledge atoms in the operator's Obsidian vault, a project overview and a Repo-Verzeichnis entry there, and `knowledge/technology-baseline.md` (A10).
- Cluster access and the push to GitHub stay with the human operator.

## Entries

### 2026-11-30 Curation and distillation of the whole knowledge base

- Trigger: the human operator's call `curate and distill` for the entire knowledge.
- Decided: specification rewritten after the Promptotyping template with requirements, Trust check, personas, epics and user stories (all agent proposals) and the range of functions; `testing.md` added after the testing template; this journal brought into the Open and Entries form; `pytest.ini` limits collection to `tests/`.
- Found: running pytest from the root collected the templates' own suites and aborted; with the fix, 260 pass and 3 fail in the pipeline.
- Evidence: `python -m pytest -q`; a fresh-context review and a grounding of external facts ran as subagents (results recorded in the next entry).

### 2026-11-30 Pipeline, contract and views

- Trigger: profiles of the data (DATA-01, DATA-03), relation measures (NETWORK-01/02) and two fresh-context reviews.
- Decided: one JSON-LD graph as the single source for cube, network and vault ([pipeline.md](pipeline.md)); origin `rule` for gazetteer text matches after three wrong placements surfaced; `kp:within` for semantic zooming; `kp:sourceValues` as interim evidence for relations on non-place fields; one canonical place for every kind of result (CLAUDE.md).
- Corrected: relations pointed at ids outside the graph and were rebuilt on spacetime's statement ids; stage descriptions, decisions and the site export contract each moved to a single document.
- Evidence: stage 7 validation and the relation resolution test on S2; hand check of 100 time spans and 100 placements.

### 2026-11-30 Data and scope

- Trigger: the CRASH 2026 hackathon, focus area Trust.
- Found: Kulturpool publishes all metadata under CC0; 770,175 records have an OPEN digital object, from 35 institutions; about a quarter have place and date, none has coordinates in the search index.
- Decided: the whole OPEN holding as material, the nightly export as source, stepwise samples S0 to S3, a space-time cube on a map of Central Europe; the work runs as a Research Mission Control with the operators data, spacetime, network, cube and regesta.
- Corrected: a rights filter excluded the Akademie der bildenden Künste (malformed CC0 URIs).
- Evidence: the API harvest and the filtered export agree on 770,175 records (`data/samples/stats.json`, `data/open/manifest.json`).
