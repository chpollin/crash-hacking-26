# Lanes

One section per lane. The contract stays fixed once approved; the operator keeps its report block current.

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
- Zweck: You explore the holding on a map with time rising above it, open any point to its record, source and licence, and see how its place was made.
- Abnahme: inhaltlich
- Inputs: the graph of `backend` (`data/graph/<sample>`, record contract in `knowledge/data-model.md`), the decision register in `knowledge/plan.md`, `site/DESIGN.md`.
- Outputs: `site/`, `site/build_site_data.py`, `tests/site/`, screenshots in `data/site/design/`.
- Verification: tests/site green; density check of every changed view; an independent fresh-context walk-through before each report.
- History: CUBE-01 and CUBE-02 in [lanes-history.md](lanes-history.md#cube-01).
- Handover (CLOSE-01): [handover/frontend.md](handover/frontend.md); unbuilt plans [phase 1](handover/frontend-phase-1.md), [phase 2](handover/frontend-phase-2.md), [phase 3](handover/frontend-phase-3.md).

### Report

```
Lane ID: FRONTEND-01, frontend, site and export
State: DONE (closed by CLOSE-01; the collaboration with the AI operators ended)
Result: site/ "Found in Space and Time" over the export of data/graph/S2 (backend 8a5f526): minimal start page; views Karte, Würfel, Liste, Ohne Ort; one selection model counting every view from exact joint cells per bin; place filter through the within chain; chips "−"/"+" and a total with what the defaults hide; map marks openable by keyboard; drawer with the record's own placement link and its producer in words, licence and source. site/build_site_data.py reads the placement, link, rights and time fields of the record contract and refuses records that break it. Europe base map cut (fd827d2) and OpenSeadragon vendored (3cb8cf2), both not yet used. Design and export contract in site/DESIGN.md.
Evidence: commits 85ef88a, 516496c, 1a67b8e, db6898c, b322859, 0b3e7f4, 59039db, 38863f6, the start-page commit, fd827d2, 3cb8cf2, bc81448 (phase 0), and the CLOSE-01 handover commit; site/DESIGN.md; mission-control/handover/frontend.md; tests/site (34 passed at bc81448, incl. the golden recount and the S2 producer split).
Verification: geprüft: phase 0 by an independent fresh-context diff review (six points, all fixed, the golden checks proven by mutation), a three-persona walk (counts reconcile exactly in five states) and UI-REVIEW-01 points 1 and 3 checked in the browser on the S2 export. behauptet: the remaining UI-REVIEW-01 points are open and listed in the handover. Density: Liste over the work profile, as before.
Deviation: relations are not shown in the site (FR-03, US-08). Widening a filter keeps the records without place in the total (open for the human operator in site/DESIGN.md › Open points).
Next action: none in this lane. For a successor: phase 1, 2, 3 as in the handover plans; the UI feedback session with the human operator (site/DESIGN.md › Open points); then phase 4, LAB-01, ABGLEICH-01.
LAB-01 input shapes, agreed with backend 2026-11-30, changed by the human operator (no human gold standard): tests/fixtures/benchmark/sample.jsonl {record, caseGroup, title, description, fields}; run files data/benchmark/runs/<runId>.json {run, promptVersion, promptHash, model, setting, createdAt, items[item shape + producer, status "proposal", verbatimOk, edtf for time; span = character offsets into the sample field], perRecord[tokensIn, tokensOut, ms], scores[caseGroup, verbatimHitRate, supported and contradicted shares labelled "LLM-Urteil", tokensPerRecord, n]}; judgements data/benchmark/judgements/<runId>.json (per item: item ref, two judge models never the producer, verdict supported | unsupported | contradicted, quoted evidence span with verbatim check, judge prompt hash; per case group: verdict shares, judge agreement as share and Cohen's kappa); data/benchmark/runs/index.json with "comparisons" between runs; a committed small set with judgements in tests/fixtures/benchmark/runs/. Verdicts confirm nothing; every value stays a proposal. No annotation export (gold.jsonl falls away); the view shows runs, single cases with spans and both judges' verdicts. Definition: knowledge/benchmark.md (backend).
Notes for the real graph: every time span has origin rule (no time-origin filter, nothing hidden); kp:dateGap feeds the undated groups of band and list; creator life spans never place, drawer only; statement ids are content hashes. Exporter cut agreed with backend: the exporter stays frontend; linkOrigin, finer_proposal and resolve_within stay derived here.
Attention: open with the human operator (site/DESIGN.md › Open points › For the human operator's review): place search as chip or open, the fourth place status "Ort ohne Jahr", the widening rule, how to show proposed authority links, "dargestellt" by default, the map legend, glossary terms; hosting of the full export (phase 2 plan). Open with backend: kp:edmType/kp:dcType in S2 (contract 3cf5562), the STORE-01 manifest schema, Wien counted twice. The browser caches the ES modules of the local server: reload with the cache cleared after a rebuild.
Blocker: none.
Proposal: knowledge/specification.md still names site/shared/showcube.js as the source of the Cube view; it was deleted in bc81448.
```

## BACKEND-01

- Operator: `backend` (the spacetime session after MERGE-01), Data, modelling and pipeline
- Zweck: One backend delivers the whole graph: records with place and time statements carrying their origin, relations merged, the knowledge layer built, and the data findings behind every rule.
- Abnahme: Freigabe
- Inputs:
  - knowledge: `knowledge/data-model.md`, `pipeline.md`, `reconciliation.md`, `benchmark.md`, `data.md`, `case-catalogue.md`, `relations.md`, `plan.md` (Principles, Decisions);
  - data: `data/samples/`, `data/samples_all/`;
  - handovers of the closed lanes in lanes-history.md: [SPACETIME-02](lanes-history.md#spacetime-02), [NETWORK-02](lanes-history.md#network-02), [DATA-03](lanes-history.md#data-03).
- Goal, in content order:
  1. follow-up round and relations on the shared rule register;
  2. case catalogue;
  3. next pipeline round (place roles by collection type, rule:identifier-not-place, new date rules);
  4. RECON-01;
  5. STORE-01;
  6. PROV-01 within REFACTOR-01;
  7. LLM-01 and BENCH-01 with LLM judges.
- Verification: pytest and ruff after every step; offline reruns byte-identical unless a change is named; a fresh-context agentic review per result before its commit.

Relations and vault, from the NETWORK-02 handover, run from the repository root after any change of statement ids:

```
for S in S0 S1 S2:
  python -m pipeline.run --source <S> --stage build --without-relations
  python network/build.py --graph data/graph/<S> --source <S> --out data/network/<S>
  python network/check_relations.py --graph data/graph/<S> --network data/network/<S>   # exit 1 on any failure
  python -m pipeline.run --source <S> --stage build,report
python network/build_vault.py --network data/network/S2          # vault/HOME.md is versioned, the notes are not
python -m pytest -q tests/network
```

For S3, once data/graph/S3 exists, use the same commands with S3, run the network build in the background, regenerate vault/HOME.md from it, and have a fresh-context agent check the vault.

### Report

```
Lane ID: backend (BACKEND-01)
State: RUN
Result:
  - fix round 2 committed in fa2205f (content-hash ids, rights gate, PRINCIPLES-01, provider-region rule, relation register, streaming stage 7, German names);
  - curation committed in 0718471.
  Uncommitted, under review:
  - follow-up round: merged parallel hierarchies, rule:institution-link-doubt, region rule for publication places, rule:gnd-unqualified-name, kp:concerns, correspondence with persons;
  - network on the shared register, relations in stage 7 (S2: 13,024 relations, check_relations 0 failures);
  - IIIF-01: kp:iiifService only where verified, kp:iiifImageApi, rule:iiif-manifest-service;
  - case catalogue and knowledge/case-catalogue.md;
  - licence classes by image rights;
  - DISTILL-01.
Evidence: commits aedd622, fa2205f, 0718471; data/graph/S0-S2/summary.json; data/spacetime/recontest/, iiif/; data/analysis/case_catalogue_A3.*; knowledge/pipeline.md, reconciliation.md, benchmark.md.
Verification: fa2205f geprüft by a fresh-context agentic review, no blocking finding. Gazetteer 45 of 50 correct (90 %, Wilson 95 % 78.6-95.7 %); provider-region rule 25 of 29. Case catalogue: a fresh-context recount matched within 0.01 %; one blocking misclassification is being fixed. The follow-up round and IIIF are in review.
Deviation: none open against the contract.
Next action: reviews → pipeline commit → analysis and DISTILL commit; then the next pipeline round, RECON-01, STORE-01, PROV-01 in REFACTOR-01, LLM-01/BENCH-01.
Attention: läuft.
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
Attention: läuft, the full-scale question is answered.
Blocker: none
Proposal: none
```

## DATA-03

Completed; contract and final report in [lanes-history.md](lanes-history.md#data-03).

