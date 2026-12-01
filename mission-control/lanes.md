# Lanes

## Current contracts

The [local acceptance board](board.md#integrated-local-workspace-1-december-2026) records the delivered workspace. The remaining questions belong to these operators.

| Operator | Continuation |
|---|---|
| Sources and Enrichment | Maintain the type and place-role pilot and the separate technically checked correspondence proposals. Preserve the source wording, role, processing run and review status through the graph and workspace exports. |
| Collections and Explore | Use the integrated search, inline record and Basket workflow for desktop feedback. Keep the 51-hit search and image-rights cases reproducible as the interface changes. |
| Map and Cube | Check geographic coverage against the place-role setting. Assess each proposed cube extension against the evidence required for its floor and time axis. |
| Research Coordinator | Reconcile the operator findings with the project knowledge and vault. Record the human desktop assessment and subsequent hosting decision. |

### First curation round, 1 December

- **DATA-02** owns the data profile correction in `knowledge/data.md`. Bind counts to the S3 build and source evidence. Preserve unresolved place roles.
- **EXPLORE-01** owns the Search and Explorer section of `site/DESIGN.md`. Distinguish current routes from the proposed merged view. Preserve existing local edits.
- **GEO-01** owns the geographic acceptance section of `knowledge/testing.md`. Exercise actual geographic selection logic and identify where a refactor would change coverage.

The coordinator assigned GEO-01 a follow-up in `site/workspace/selection.js` to share the explicit-role predicate between geographic rendering and connection selection. Independent verification covered the full frontend unit suite. The next discovery refactor concerns the distinction between the selected collections and the full set of search matches. The next data pilot concerns source-grounded place roles and biographical counterexamples.

### Integration sequence

Inventory the release, local working tree and full OPEN data separately. Trace affected claims to an export, source record, implementation or executable test. Correct the canonical knowledge documents. Refactor in bounded changes with one writer per file. Compare before and after against the same examples, run cross-view desktop checks and record remaining decisions in the project journal. Human review decides scholarly interpretation and UI acceptance.

## Historical contracts

The contracts and reports record the operator lanes through CLOSE-01 on 30 November 2026. For work since the lanes closed, see the [project journal](../knowledge/journal.md#open).

## DATA-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#data-01).

## SPACETIME-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#spacetime-01).

## NETWORK-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#network-01).

## CUBE-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#cube-01).

## FRONTEND-01

- Operator: `frontend` (the cube session after MERGE-01): site, export, design, UI, colour system.
- Purpose: You explore the holding on a map with time rising above it, open any point to its record, source and licence, and see how its place was made.
- Acceptance: content approval
- Inputs: the graph of `backend` (`data/graph/<sample>`, record contract in `knowledge/data-model.md`), the decision register in `knowledge/plan.md`, `site/DESIGN.md`.
- Outputs: `site/`, `site/build_site_data.py`, `tests/site/`, screenshots in `data/site/design/`.
- Verification: tests/site green; density check of every changed view; an independent fresh-context walk-through before each report.
- History: CUBE-01 and CUBE-02 in [lanes-history.md](lanes-history.md#cube-01).
- Handover (CLOSE-01): [handover/frontend.md](handover/frontend.md); unbuilt plans [phase 1](handover/frontend-phase-1.md), [phase 2](handover/frontend-phase-2.md), [phase 3](handover/frontend-phase-3.md).

### Report

```
Lane ID: FRONTEND-01, frontend, site and export
State: DONE (closed by CLOSE-01; the collaboration with the AI operators ended)
Result: site/ "Found in Space and Time" over the export of data/graph/S2 (backend 8a5f526): minimal start page; the Map, Cube, List and Without place views; one selection model counting every view from exact joint cells per bin; place filter through the within chain; chips "−"/"+" and a total with what the defaults hide; map marks openable by keyboard; drawer with the record's own placement link and its producer in words, licence and source. site/build_site_data.py reads the placement, link, rights and time fields of the record contract and refuses records that break it. Europe base map cut (fd827d2) and OpenSeadragon vendored (3cb8cf2), both not yet used. Design and export contract in site/DESIGN.md.
Evidence: commits 85ef88a, 516496c, 1a67b8e, db6898c, b322859, 0b3e7f4, 59039db, 38863f6, the start-page commit, fd827d2, 3cb8cf2, bc81448 (phase 0), and the CLOSE-01 handover commit; site/DESIGN.md; mission-control/handover/frontend.md; tests/site (34 passed at bc81448, incl. the golden recount and the S2 producer split).
Verification: verified: phase 0 by an independent fresh-context diff review (six points, all fixed, the golden checks proven by mutation), a three-persona walk (counts reconcile exactly in five states) and UI-REVIEW-01 points 1 and 3 checked in the browser on the S2 export. reported: the remaining UI-REVIEW-01 points are open and listed in the handover. Density: List over the work profile, as before.
Deviation: relations are not shown in the site (FR-03, US-08). Widening a filter keeps the records without place in the total (open for the human operator in site/DESIGN.md › Open points).
Next action: none in this lane. For a successor: phase 1, 2, 3 as in the handover plans; the UI feedback session with the human operator (site/DESIGN.md › Open points); then phase 4, LAB-01, ABGLEICH-01.
LAB-01 input shapes, agreed with backend 2026-11-30, changed by the human operator (no human gold standard): tests/fixtures/benchmark/sample.jsonl {record, caseGroup, title, description, fields}; run files data/benchmark/runs/<runId>.json {run, promptVersion, promptHash, model, setting, createdAt, items[item shape + producer, status "proposal", verbatimOk, edtf for time; span = character offsets into the sample field], perRecord[tokensIn, tokensOut, ms], scores[caseGroup, verbatimHitRate, supported and contradicted shares labelled "LLM judgement", tokensPerRecord, n]}; judgements data/benchmark/judgements/<runId>.json (per item: item ref, two judge models never the producer, verdict supported | unsupported | contradicted, quoted evidence span with verbatim check, judge prompt hash; per case group: verdict shares, judge agreement as share and Cohen's kappa); data/benchmark/runs/index.json with "comparisons" between runs; a committed small set with judgements in tests/fixtures/benchmark/runs/. Verdicts confirm nothing; every value stays a proposal. No annotation export (gold.jsonl falls away); the view shows runs, single cases with spans and both judges' verdicts. Definition: knowledge/benchmark.md (backend).
Notes for the real graph: every time span has origin rule (no time-origin filter, nothing hidden); kp:dateGap feeds the undated groups of band and list; creator life spans never place, drawer only; statement ids are content hashes. Exporter cut agreed with backend: the exporter stays frontend; linkOrigin, finer_proposal and resolve_within stay derived here.
Attention: open with the human operator (site/DESIGN.md › Open points › For the human operator's review): place search as chip or open, the fourth place status "Place without a year", the widening rule, how to show proposed authority links, "Depicted" by default, the map legend, glossary terms; hosting of the full export (phase 2 plan). Open with backend: kp:edmType/kp:dcType in S2 (contract 3cf5562), the STORE-01 manifest schema, Wien counted twice. The browser caches the ES modules of the local server: reload with the cache cleared after a rebuild.
Blocker: none.
Proposal: none
```

## BACKEND-01

- Operator: `backend` (the spacetime session after MERGE-01): data, modelling, pipeline, reconciliation, relations, knowledge layer, LLM benchmark
- Purpose: One backend delivers the whole graph: records with place and time statements carrying their origin, relations merged, the knowledge layer built, and the data findings behind every rule.
- Acceptance: release approval
- Inputs: `knowledge/data-model.md`, `pipeline.md`, `reconciliation.md`, `benchmark.md`, `data.md`, `case-catalogue.md`, `relations.md`, `plan.md`; handovers of the closed lanes in lanes-history.md ([SPACETIME-02](lanes-history.md#spacetime-02), [NETWORK-02](lanes-history.md#network-02), [DATA-03](lanes-history.md#data-03)).
- Final handover: [handover/backend.md](handover/backend.md), with what is open in full, the code findings and the commits.

Relations and vault, run from the repository root after any change of statement ids (the full run order stands in knowledge/pipeline.md › Running):

```
for S in S0 S1 S2:
  python -m pipeline.run --source <S> --stage build --without-relations
  python network/build.py --graph data/graph/<S> --source <S> --out data/network/<S>
  python network/check_relations.py --graph data/graph/<S> --network data/network/<S>   # exit 1 on any failure
  python -m pipeline.run --source <S> --stage build,report
python network/build_vault.py --network data/network/S2          # vault/HOME.md is versioned, the notes are not
python -m pytest -q
```

### Report

```
Lane ID: backend (BACKEND-01)
State: CLOSED (CLOSE-01, 2026-11-30)
Result, done and verified:
  - aedd622, fa2205f: fix rounds 1 and 2;
  - 0718471, 7298e87: decided-state documents, restored lane section;
  - 8a5f526: pipeline (parallel hierarchies merged, doubted institution links, verified IIIF services, relations on the shared rule register);
  - c36a97c: case catalogue, licence classes by image rights, distilled knowledge documents;
  - d9e38ca: REVIEW-C36 document fixes;
  - the knowledge commit of CLOSE-01 (this section, handover/backend.md, the owner documents).
  S2 graph at 8a5f526: 3,055 of 7,892 records placed, 0 relation-check failures, no confirmed value; every placed record carries kp:placementLink with resolvable provenance.
Result, done but unverified (in the working tree, not committed):
  - LLM-01 on S1: pipeline/dhinfra.py, pipeline/llm_bench.py, their tests, tests/fixtures/benchmark/sample.jsonl; stage-5 integration in pipeline/extract.py, build.py, measure.py, run.py, schema/producers.py and tests/pipeline/. The live S1 run was unfinished at handover; state, cache and requests in handover/backend.md › LLM-01 on S1.
Evidence: the commits above; data/graph/S2/summary.json; data/network/S2/; data/analysis/case_catalogue_A3.*; data/spacetime/recontest/; data/benchmark/ (cache, partial run files).
Verification: every committed result had a fresh-context agentic review (an agent, not a person) before its commit; pytest and ruff green at 8a5f526 and c36a97c; offline reruns byte-identical unless named. LLM-01 has had no review.
Deviation: none against the contract in committed work. pipeline/dhinfra.py as the one .env loader is allowed by CLAUDE.md › Keys (orchestrator, 2026-11-30).
Next action, in this order:
  1. finish LLM-01 on S1 (complete run within the ~600-request budget, --offline replay, fixture, S1 rebuild, review incl. REVIEW-C36 B1/B2/B4, separate code commit, site export, tell frontend);
  2. curation round (named changes: gazetteer span offsets, chained and concatenated rights, kp:edmType/kp:dcType per contract 3cf5562, acknowledgement citation; behaviour-preserving deduplication; orchestrator decisions a, b, d);
  3. next pipeline round (Wien Land level and GND/GeoNames double, institution depictedPlace preference, date rules, catalogue rules, place roles by collection type);
  4. RECON-01; 5. STORE-01 and PROV-01 within REFACTOR-01; 6. BENCH-01 beyond S1 (P3, P4, P5), only with the orchestrator's go.
  Details for each: handover/backend.md.
Attention: closed.
Blocker: none
Proposal: none open. Open with the human operator: none (ADOPTED_RULES stays empty; LLM judges replace a human gold standard).
```

## SPACETIME-02

Completed; contract and final report in [lanes-history.md](lanes-history.md#spacetime-02).

## NETWORK-02

Completed; contract and final report in [lanes-history.md](lanes-history.md#network-02).

## CUBE-02

Completed; contract and final report in [lanes-history.md](lanes-history.md#cube-02).

## REGESTA-01

Completed; contract and final report in [lanes-history.md](lanes-history.md#regesta-01).

### Report (follow-up A6, 2026-11-30)

```
Lane ID: regesta, Cube Reference Analysis (REGESTA-01, follow-up A6: uncapped WebGL frame rate)
State: DONE
Result: WebGL draws all points at the full display rate at full scale: 223,000 and 770,000 points each at 8.3 ms median / 8.6 ms p95 per turning frame (about 120 fps, Intel Arc integrated GPU, mains power), JavaScript at most 0.1 ms per frame, 241 frames per cell, repeated three times per size. Valid intervals up to 50,000 points for the other renderers: Canvas fillRect 8.3 ms up to 10,000, 25 ms at 20,000, 50 ms at 50,000; SVG 16.5 ms at 2,000, 50 ms at 10,000.
Evidence: knowledge/cube-reference.md (Addendum 2026-11-30, later; Addendum 2026-11-30, evening); reference/cube/results/browser-2026-11-30-webgl-fullscale.json, browser-2026-11-30-mains.json; earlier commits 7770b70, 2b050a6, 20591fe, cd672e8.
Verification: frame intervals read from the result JSON in this session, visibility visible at start and end of every counted cell; no independent check of the addenda.
Deviation: Chrome's occlusion detection reported the operator's front window as hidden, so Chrome ran with occlusion detection and background throttling switched off.
Next action: none for this lane. For the cube: point mode with WebGL plus grid or id-buffer picking, measured again once marks carry colour by origin and size.
Attention: running, the full-scale question is answered.
Blocker: none
Proposal: none
```

## DATA-03

Completed; contract and final report in [lanes-history.md](lanes-history.md#data-03).

