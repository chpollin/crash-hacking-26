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

### Report

```
Lane ID: FRONTEND-01, frontend, site and export
State: RUN
Result: site/ titled "Found in Space and Time"; minimal start page (title, one line, entries; no demo cube, decision No demo; the showcase cube of the Graz Museum kept in site/shared/showcube.js for the Würfel view); main view without composition bar (total in the chip line, undated named "mit Ort"/"ohne Ort" in the band). Design B with the decided hue scheme and UI-01 ( sidebar "Auswahl", chips, map controls with zoom breadcrumb, band with brushing, "Ohne Ort" as its own view through views.js, credits in an info dialog). site/build_site_data.py reads kp:placedBy, kp:placementOrigin, kp:placementRuleKind and kp:placementLink and never chooses or recomputes a placement; it refuses kp:currentPlace placements, placed records without origin or rule kind, and records without source link, provider, rights URI or metadata licence, or a CC image without attribution. site/data is built from the real S2 (backend fix round 2, fa2205f).
Evidence: commits 85ef88a, 516496c, 1a67b8e, db6898c, b322859, 0b3e7f4, 59039db, 38863f6 (prototypes removed), and the start-page commit; site/DESIGN.md; tests/site (25 passed, incl. the pipeline sample and the showcase export).
Verification: geprüft: independent fresh-context walk-through of UI-01, 2026-11-30, on the S2 harness (no HIGH; two MEDIUM fixed since, behauptet; one open by data: records without place are exported as counts only, record files come with TILES-01). Start page and main view (FEEDBACK-01 to -04): independent walk-through 2026-11-30 on the real S2 (no HIGH; counts N von M and o. J. recomputed exactly; the cube's MEDIUM findings recorded in site/DESIGN.md for its reuse in the Würfel view; the o. J. naming fixed since, behauptet); the demo removal (FEEDBACK-06) checked by me in the browser and the density check.
Deviation: relations are not shown in the site (the relation set follows knowledge/relations.md › Recommendation; FR-03 and US-08 open for the site).
Next action, in this order: (1) UI-02 together with REFACTOR-01, TILES-01 and IIIF-01, with the decisions of the human operator (Europe map with edge markers, coarse units as rings, capped ring size; band and cube on one compressed time scale with the cube's height from the band; one total with a tooltip of what is hidden, "−"/"+" chips; story card and trust switch from showcube.js into the Würfel view); fresh-context audit first; (2) UI feedback session with the human operator (numbered screenshots of every screen and state); (3) LAB-01 and ABGLEICH-01.
LAB-01 input shapes, agreed with backend 2026-11-30: tests/fixtures/benchmark/sample.jsonl {record, caseGroup, title, description, fields}; run files data/benchmark/runs/<runId>.json {run, promptVersion, promptHash, model, setting, createdAt, items[gold item shape + producer, status "proposal", verbatimOk, edtf for time; span = character offsets into the sample field], perRecord[tokensIn, tokensOut, ms], scores[caseGroup, verbatimHitRate, precision, recall, tokensPerRecord, n]}; data/benchmark/runs/index.json lists runs and "comparisons" [{runs:[a,b], promptVersion, perCaseGroup:[{caseGroup, agreement, n}]}]; a committed small set in tests/fixtures/benchmark/runs/; gold in tests/fixtures/benchmark/gold.jsonl.
Notes for the real graph: every time span has origin rule (no time-origin filter, nothing hidden); kp:dateGap feeds the undated groups of band and list; creator life spans never place, drawer only; statement ids are content hashes. Exporter cut agreed with backend: the exporter stays frontend; linkOrigin, finer_proposal and resolve_within stay derived here.
Attention: none open with the human operator. The browser caches the ES modules of the local server: reload with the cache cleared after a rebuild.
Blocker: downloads waiting for the human operator's consent: three Natural Earth 1:50m files for the Europe map (ne_50m_coastline.zip 446 KB, ne_50m_rivers_lake_centerlines.zip 493 KB, ne_50m_admin_0_boundary_lines_land.zip 302 KB, naciscdn.org), and OpenSeadragon for IIIF-01. IIIF fields in the graph: kp:iiifService, kp:iiifImageApi, kp:iiifManifest (ÖNB, Phaidra, Belvedere manifest only; load the image through the manifest's service)
Proposal: none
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

