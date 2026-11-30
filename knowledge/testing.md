---
title: Testing
project:
  name: crash-hacking-26 (Found in Space and Time)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-11-30
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Testing template
  url: https://dhcraft.org/Promptotyping/templates/testing.md
related: [specification, pipeline, data-model, benchmark, reconciliation, case-catalogue]
---

# Testing

What the project's checks guarantee about the graph, the knowledge layer and the site, where each check reports its current result, and what is not checked. Four kinds of checking stay apart: executable verification against stated conditions, the LLM benchmark against a sample judged by LLMs, agentic review by agents with a fresh context, and scholarly validation by people who know the sources. This document names the checks and their claims; their results stand in the reports they write, not here.

## Test strategy

| Level | What it catches that the others miss | Where |
|---|---|---|
| Stage tests with real fixtures | wrong parsing, cleaning, reconciliation, relation or export logic on small real samples | `tests/pipeline/`, `tests/network/`, `tests/site/`, `tests/data/` |
| Validation over the whole sample | structural errors in the real output that small fixtures do not contain | stage 7 in `pipeline/build.py` per shard, `network/check_relations.py` |
| Reconciliation report per run | a cascade tier that resolves too little or disagrees with Wikidata | stage 4 reports under `data/spacetime/<sample>/` ([reconciliation.md](reconciliation.md#report)) |
| Reproduction of figures | counts in the knowledge documents drifting from the data | scripts in `analysis/` regenerate `data/analysis/` and `knowledge/figures/` ([data.md](data.md)) |
| LLM benchmark | rule and LLM values that are well formed but not supported by the record, as estimated by LLM judges | [benchmark.md](benchmark.md), judged sample in [data-model.md](data-model.md#judged-sample) |
| Agentic review | wrong placements and dates that pass all rules, contradictions between documents and code | fresh-context subagents per lane; reports in `mission-control/lanes.md` |
| Scholarly validation | whether a place or a date is right for the source, whether the cube serves the research purpose | not carried out |

## What is guaranteed

Each check states its claim; the result of the last run stands where the check reports it. A result counts as `geprüft` only when an agent that took no part in building ran or re-ran the check (`mission-control/board.md`, Rules).

| Check | Claim | Current result in |
|---|---|---|
| Stage 7 validation, per shard | the graph meets the contract: the conditions listed in [pipeline.md](pipeline.md#merge-and-validation) (origin, registered producer, verbatim values in the raw export line, coordinates only from authorities, relations inside the graph), and every record carries source link, rights statement and, for a CC-licensed image, attribution (`schema/producers.py`, `validate_record`) | stage report on stdout (exit code 1 on any error) and `data/graph/<sample>/summary.json`; the lane report in `mission-control/lanes.md` |
| Provenance in standard vocabulary, per shard (coming with backend's refactoring) | the checks of [data-model.md](data-model.md#provenance-in-prov-o-and-web-annotation): every term defined in the context, a JSON-LD to RDF round trip keeps every node, the SHACL shapes of `schema/shapes.ttl` hold, a SPARQL constraint confirms every `oa:exact` against its source field; deliberately broken copies fail | stage 7 report, once the checks exist |
| Relation resolution | every `kp:evidence` id is a place statement on the relation's own records, every place basis is a graph entity, every `kp:sourceValues` entry names one of the relation's records | `network/check_relations.py` counts on stdout (exit code 1 on failure); on a small graph `tests/network/test_build.py::test_merged_relations_resolve_in_the_graph` |
| Offline rerun byte identity | two offline runs from frozen caches give identical bytes | test run, `tests/pipeline/test_reconcile.py::test_rerun_is_byte_identical` |
| Site export | the exporter links every record to Kulturpool, refuses an LLM placement without span, a coordinate without authority and a record without source or rights, reads the placement and its origin from the graph, and writes deterministic output | test run, `tests/site/test_build_site_data.py` |
| Origin palette | the origin colours of `site/shared/tokens.css` keep contrast on the ground and stay apart under simulated colour-vision deficiencies, in light and dark mode | test run, `tests/site/test_palette.py` |
| Full suite | all stage tests pass | test run, `python -m pytest -q` |

## Acceptance

One row per Trust check of [specification.md](specification.md#trust-check), plus the cube.

| Goal | Question | Method | Level | Evidence |
|---|---|---|---|---|
| Traceability (Trust 1) | does every point resolve to its record and to the statements that place and date it, with metadata values verbatim in the cited field | stage 7 validation, relation resolution, site export tests | automatic | stage 7 report, `check_relations.py` output, test run |
| Origin shares (Trust 2) | how many placed records rest on institution, authority, rule and LLM, per provider and stage | stage summaries and the measurement report | automatic | `data/graph/<sample>/summary.json`, `data/spacetime/<sample>/report.md` |
| Faithfulness (Trust 3) | how often are rule and LLM values supported by the record, as LLM judges other than the producing model estimate | the judged sample per case group, scored by the benchmark | LLM judgement, an estimate | the Results table of [benchmark.md](benchmark.md#results); agentic reviews are proposals and do not count as this measure |
| Repeatability (Trust 4) | identical output on the same sample | offline rerun test | automatic | test run |
| Cube | does a point open to its record with its provenance | browser walk-through on the rendered state | visual | `site/DESIGN.md`, Checks; lane report of `frontend` |

## LLM benchmark

The benchmark is a level of its own: per task and case group it estimates whether a rule or a model finds values that LLM judges find supported by the record (two judges for a rule value, one for an LLM value, [data-model.md](data-model.md#judged-sample)). Prompts, metrics, the known limits of LLM judges, run files and results stand in [benchmark.md](benchmark.md), the case groups in [case-catalogue.md](case-catalogue.md). Its scores are Trust check 3, always labelled as LLM judgements; they confirm nothing (plan.md › LLM judges).

## What is deliberately not checked

- Scholarly validation of places and dates. No person with knowledge of the collections has judged a sample; agentic hand checks stay proposals.
- Confirmation. There is no human gold standard; Trust check 3 rests on LLM judgements, which estimate and do not confirm.
- Dry model runs only exercise the pipeline mechanics. The two frozen S2 runs also exercise real model output. Browser checks follow individual proposals to their catalogue evidence. A passing check establishes that the proposal is traceable.
- The provenance checks in standard vocabulary (SHACL, SPARQL, round trip) until backend's refactoring adds them to stage 7.
- Samples beyond the largest one built and validated, and the full material; stage 7 and `check_relations.py` are written to run at any sample size, but a run counts only where its report exists.
- Representativeness of the samples. They take the smallest hashes per provider and favour easier providers, so error rates are probably optimistic for MAK, WIFAR, Volkskundemuseum and Wien Museum.
- Performance on readers' devices and across the full 177-provider export. The S2 and full OPEN measurements below cover local desktop Chromium. Earlier renderer experiments are documented in [cube-reference.md](cube-reference.md#measured-limits).
- Visual quality and accessibility of the site beyond the walk-throughs.

## S2 browser measurements

The same Austria selection (`?view=map&open=gnd-4043271-3`) returned 713 records in the same display order in the archived site and the current export. The table counts only the local JSON response bodies needed to open that group in a fresh browser. It excludes page assets, HTTP headers and compression.

| Austria detail data | Requests | Bytes |
|---|---:|---:|
| Before the type facet and packs (`fd7b939`) | 110 | 1,236,010 |
| With type fields, individual files | 110 | 1,293,090 |
| With type fields, grouped files | 9 | 1,307,888 |

The last row includes one manifest and eight packs. The grouped response costs 14,798 additional bytes over the same individual files. The export retains those files for small selections and recovery. All 94 optional packs and their manifest occupy 2,658,222 additional uncompressed bytes on disk. Elapsed times on the local machine varied between runs. These measurements establish request and byte counts for this selection.

The longer path opened Start, Map, the Austria records, the cube, Explore and the two-collection comparison, then switched to percentages. Across that sequence, requests fell from 178 to 66 and local response bodies from 3,048,768 to 2,958,627 bytes. Opening the new type facet added one request of 986,620 bytes. Choosing a type then reused the downloaded index. Request and byte counts were identical in five cold-cache runs per viewport on Windows 11 with Chromium 156. A phone-sized viewport used the same desktop hardware. The median time to open Austria changed from 559 to 330 ms at desktop width and from 318 to 322 ms at phone width.

Independent Chromium checks at 1280 × 800 and 360 × 740 exercised Map, Space-time cube and Explore. With the default filters, all three showed 171 records for the exact catalogue term *Handzeichnung*. Restricting the missing-type results in Explore gave 261 undated records or 148 without a place. The two scopes can overlap.

## Full OPEN build and desktop measurements

The local S3 rebuild used the November nightly archive and cached authority lookups. The [build recipe](pipeline.md#build-a-local-full-open-site) includes the verification command. The source, graph, site details and object-type index agreed on the identifiers and providers of all 770,175 records. Each record occurs in one of 3,798 geographic detail files or one of 32 supplementary Explore files. Optional packs contain additional copies of existing geographic files.

| Local stage | Elapsed seconds |
|---|---:|
| Normalise, places, time | 143, 62, 76 |
| Offline reconciliation, extraction | 21, 70 |
| Validated graph merge | 258 |
| Graph report | 70 |
| Geographic site export with detail packs | 346 |
| Explore and object-type export | 83 |

The graph occupies 1.52 GB and the website's data occupy 662.14 MB across 4,282 files (decimal units). The main index is 1.26 MB. The optional object-type index is 110.13 MB and the largest Explore detail file, for OÖ Landes-Kultur GmbH, is 74.26 MB. Each of these files loads when requested. Measuring the overview alone excludes the cost of those actions.

The pipeline and the two site exports took 17 min 41 s elapsed with the graph report running alongside the geographic export. Two further integrity checks brought the elapsed time to 21 min 54 s. In three fresh Chromium sessions per export at 1280 × 800, Playwright served uncompressed local files. The values below are medians to a visible result on the same machine.

| Action | S2 sample | Full OPEN |
|---|---:|---:|
| Open Explore | 243 ms | 522 ms |
| Open collection coverage | 66 ms | 105 ms |
| Open Albertina records without a place for 1900–1909 | 50 ms | 1,740 ms |

The last action matched four records in S2 and 2,903 in full OPEN. It loads the collection-wide Explore file for the Albertina, 103,874 bytes in S2 and 48,266,558 bytes in full OPEN. The size of that request makes collection details a candidate for partitioning by date or scope. Run `node tests/site/full-open-browser.cjs site sample data/open/manifest.json` and `node tests/site/full-open-browser.cjs data/site/full-open full data/open/manifest.json` to repeat the two measurements.

A separate desktop Chromium session accessed the local HTTP server on port 8775. Explore, Map and Space-time cube rendered at 1280 × 800. Opening Object type took 3,812 ms to display its options on one cold request of 110,132,066 bytes. The local server served the index uncompressed.

## How to run

For the [local full OPEN build](pipeline.md#build-a-local-full-open-site), run `node tests/site/full-open-browser.cjs data/site/full-open full data/open/manifest.json`. To measure the same desktop path on S2, use `node tests/site/full-open-browser.cjs site sample data/open/manifest.json`. Both open Explore in fresh Chromium contexts, read the 35 coverage rows and drill into an Albertina period, decade and record group. The optional harvest manifest supplies independent expected OPEN counts.

Read the pytest summary together with the skip reasons (`python -m pytest -q -rs`). The S2 placement-link check needs the local S2 graph, and the full site recount needs its generated site export. Both are outside Git. The small geographic and collection-group examples run against the production JavaScript model with Node and hand-counted fixture data. They check the data passed to the views. Browser checks cover what the reader can select, see and open.

When assessing a proposed test, name a plausible wrong result and show that the assertion rejects it. A source quotation, a manually counted fixture or an independently computed result supplies an expected answer. Comparing two outputs of the same implementation establishes repeatability but can preserve the same mistake in both runs.

```
python -m pytest -q                                                    # all stage tests; target: all pass
python -m pipeline.run --source S1 --stage build                       # stage 7 over the sample; exit code 1 on any validation error
python -m pipeline.run --source S1 --stage all --offline               # all stages from frozen caches only, no network
python network/check_relations.py --graph data/graph/S1 --network data/network/S1   # relation resolution; exit code 1 on failure
python -m pipeline.run --source S1 --stage report                      # measurement report with origin shares
python analysis/figures.py                                             # regenerate knowledge/figures/ from data/analysis/
```

The full run order, including the two merges around the network step, is in [pipeline.md](pipeline.md#running); `--source` takes S0 to S3. `pytest.ini` limits collection to `tests/`, because the templates carry test suites of their own repositories.

Run `node tests/site/selection-browser.cjs` with a generated S2 export in `site/data`, a locally installed Playwright package and Chromium. Set `NODE_PATH` if Playwright lives outside the project and `CHROMIUM_EXECUTABLE_PATH` to use an existing Chromium executable. The test reads site assets from the checkout and blocks external requests. It verifies the Melk decade and the five Burghausen records by ID, the layout before and after opening records, keyboard focus, rapid date edits, autocomplete and the source filters. Desktop and phone screenshots go to `data/site/qa/`.

The same browser check removes a Burghausen detail file for one request. It verifies that the surviving record stays visible and Retry restores the other four records, keyboard focus and the original URL. Run `node tests/site/model-pilot-browser.cjs` after exporting the [S2 pilot](../pipeline/frozen/deepseek-s2-pilot/README.md) to check all five model records, their evidence and the authority links shared by the geographic views and Explore. Both browser checks run at desktop and phone widths.

Run `node --test tests/site/*.test.mjs` for the complete JavaScript unit suite. Some of these cases also run through pytest wrappers.

Run `node tests/site/routes-browser.cjs` on the S2 export built with `--detail-packs` for cold entry into each route, navigation during a delayed load and recovery from a failed view module. It opens Austria in two fresh browser sessions, once with packs and once through the standalone files, compares every displayed ID in order and reports requests and bytes. The fixture tests in `tests/site/detail-packs.test.mjs` and `tests/site/test_detail_packs.py` cover absent or malformed packs, simultaneous requests, byte limits and standalone fallback.

The selection browser test checks that visiting Map leaves the optional object type index unloaded. It opens the facet, switches from an EDM class to a source term containing punctuation, reloads the URL and removes the filter. A simulated failed type request verifies that a bookmarked filter offers Retry and cannot display an unfiltered count while waiting.

Run `node tests/site/comparison-browser.cjs` against the generated S2 site to verify that both collections share a decade scale, percentages use the matching collection total and drill-down links return to the chosen pair and scope. The model browser checks the union of both frozen S2 samples.

Run `node tests/site/geography-browser.cjs` against the same S2 export to search for Bezirk Melk, Wien, Berlin, Hamburg and Burghausen. The test checks named rivers at local zoom, map attribution, an uncovered area and the fallback when a local map file fails. It also checks that cities beyond the Melk window do not acquire a label on the cube floor.

The selection browser test opens the shared Klein-Pöchlarn mark by keyboard and by click or tap. It compares the 292 record IDs before and after reloading the link. Their catalogue dates span 1901–2000. The selection URL preserves 1901 as the start year. A unit test also covers a group with differing end years.
