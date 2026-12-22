---
title: Testing
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-22
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Testing template
  url: https://dhcraft.org/Promptotyping/templates/testing.md
related: [specification, pipeline, data-model, benchmark, reconciliation, case-catalogue]
---

# Testing

What the project's checks guarantee about the graph, the knowledge layer and the site, where each check reports its current result, and what is not checked. Four kinds of checking stay apart: executable verification against stated conditions, the LLM benchmark against a sample judged by LLMs, agentic review by agents with a fresh context, and scholarly validation by people who know the sources. This document names the checks and their claims. Results stand in the reports the checks write, and dated measurements stand here only where no report holds them.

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

Each check states its claim; the result of the last run stands where the check reports it. A result counts as `verified` only when an agent that took no part in building ran or re-ran the check (`mission-control/board.md`, Rules).

| Check | Claim | Current result in |
|---|---|---|
| Stage 7 validation, per shard | the graph meets the contract: the conditions listed in [pipeline.md](pipeline.md#merge-and-validation) (origin, registered producer, verbatim values in the raw export line, coordinates only from authorities, relations inside the graph), and every record carries source link, rights statement and, for a CC-licensed image, attribution (`schema/producers.py`, `validate_record`) | stage report on stdout (exit code 1 on any error) and `data/graph/<sample>/summary.json`; the lane report in `mission-control/lanes.md` |
| Provenance in standard vocabulary, planned per shard. So far `python -m pipeline.validate_provenance` runs the shapes on candidate examples only, and stage 7 does not call it | the checks of [data-model.md](data-model.md#provenance-in-prov-o-and-web-annotation): every term defined in the context, a JSON-LD to RDF round trip keeps every node, the SHACL shapes of `schema/shapes.ttl` hold, a SPARQL constraint confirms every `oa:exact` against its source field; deliberately broken copies fail | stage 7 report, once the checks exist |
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

## Source attribution

Use the current workspace scripts with the frozen December S3 packs. Run `node tests/site/workspace-record-provenance-browser.cjs http://127.0.0.1:8794/` against that local preview with Playwright. The test opens real search results, checks the Basel link and its disputed status, checks the date and rule on the Kulm record, and exercises keyboard focus at desktop and mobile widths. The expected values are fixed observations. The browser does not read the graph itself.

Run the separate [Basel comparison](../analysis/value-selection-2026-12-12.md#local-visual-check) for the source-to-graph check. The analyses share a [join](../analysis/_place_audit.py) that checks build, record and statement identities, wording, field and selection. Inspect `identifier_paths` in the value selection trace for the delivered URI. A supplied URI does not establish a correct identification.

## Local evidence pilot

The [four-record study](../analysis/evidence-study-2026-12-12.md) pairs exported catalogue fields with graph roles and workspace detail packs. The local browser check covers the selected evidence in the experimental layouts. It does not inspect a physical object or certify an authority match.

Run `python -m analysis.reader_study data/reader-study` from the repository root with ReportLab 4.4.9 and pypdf 6.10.0 in a fresh output directory. The [generator](../analysis/reader_study.py) produces guide.pdf, sheet.pdf and key.pdf in German. Its checks enforce balance by period, unique blank fields and the link count. Run `python -m analysis.check_reader_kit data/reader-study` on the blank kit only. The [independent check](../analysis/check_reader_kit.py) compares the printed schedule with the ordered URI targets, checks field geometry and checks the page counts. It also compares the bytes of each document with the frozen blank release. This detects a replaced key, altered click areas and reassigned widgets even when page and field counts survive. A different PDF writer version or a resaved form can fail this check. It cannot judge the key or reader answers. Keep the key away from participants and completed sheets outside the repository. The pilot server must be running for the links to open.

The [browser check](../analysis/check_evidence_study.py) calls each of the four records a case. Its 128 states combine four records, eight layer settings, two layouts and two viewport sizes. The [assignment schedule](../analysis/reader_study.py) instead uses three cases. Kulm and the letter each use one record. The Basel print and concert form one case with separate discovery and attribution tasks. The [third Basel record](../analysis/basel_check.py) belongs only to the technical comparison.

Assigned links open all three layers. Reset returns to Catalogue alone. The same reader changes both case and layout. Compare a given task across readers by layout and period. The Basel objects form one case. Record discovery before showing both records to everyone for attribution. Report assisted, unsuccessful and technically unavailable trials separately. Interpret steps among successful trials alongside success rates and the paths of unsuccessful attempts.

### Scoring incomplete trials

Use the separate key in the [frozen instrument](../analysis/reader_study.py). Retain the first response and route before assistance. Record later help separately. Do not enter completed forms in the blank-kit check.

- REG and STOP are executable. K requires the requested evidence. A reasoned limit earns K where the key allows it. An incorrect or unsupported claim earns F. Lack of an assessable answer earns O. A missing recording does not establish that the reader gave no answer. Flag the documentation gap and leave the affected measure unresolved.
- Report TECH, AUS and NV separately with the reason. They have no executable first score. A prompt giving away the evidence before an independent attempt leaves that attempt NV. A missing step count is distinct from a recorded zero. Leave a rate undefined for an empty denominator.
- Record B1 before supplying the pair for B2. Retain the observed score when its counterpart is unavailable. Cross-tabulate the two including separate missing statuses. Do not infer false attribution from a missed link.
- For B3 keep the manufacture and depiction codes in that order. Report each component with its own denominator. A mixed pair has no agreed overall success code. Count the route once and leave combined success-only effort undefined. Do not turn either component into a second trial.
- Keep ambiguous evidence for adjudication with the original wording. Do not impute agreement or silently exclude unresolved cases. Report their number alongside the assigned and executable counts.

## What is deliberately not checked

- Scholarly validation of places and dates. No person with knowledge of the collections has judged a sample; agentic hand checks stay proposals.
- Confirmation. There is no human gold standard; Trust check 3 rests on LLM judgements, which estimate and do not confirm.
- The rendered interface against the graph. The [Explore checks](#source-attribution) cover specific examples. No browser test compares every card directly with its graph statements. `site/verify_workspace.py` compares the export with the graph, and the browser tests compare displayed IDs and selected values with fixtures. The task is recorded in [plan.md](plan.md#display-and-provenance).
- Dry model runs only exercise the pipeline mechanics. The two frozen S2 runs also exercise real model output. Browser checks follow individual proposals to their catalogue evidence. A passing check establishes that the proposal is traceable.
- The provenance checks in standard vocabulary (SHACL, SPARQL, round trip) over the graph. A script checks candidate examples, and stage 7 does not call it.
- Samples beyond the largest one built and validated, and the full material; stage 7 and `check_relations.py` are written to run at any sample size, but a run counts only where its report exists.
- Representativeness of the samples. They take the smallest hashes per provider and favour easier providers, so error rates are probably optimistic for MAK, WIFAR, Volkskundemuseum and Wien Museum.
- Performance on readers' devices and across the November export with 177 providers. The S2 and full OPEN measurements below cover local desktop Chromium. Earlier renderer experiments are documented in [cube-reference.md](cube-reference.md#measured-limits).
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

## Collections and Search desktop acceptance, 1 December 2026

The release search exercised in Chromium used 7,892 records in S2 and 770,175 records from 35 collections in S3. In the [desktop search harness](../tests/site/search-browser.cjs) the same Charlemagne query returned one object in S2 and 51 in S3. Keyboard completion, date refinement, empty results, recovery from a missing shard, object navigation, browser Back and reload passed. The S3 alias group included the MAK record with the title “Carl der Grosse” and an Albertina record with “Karolus Magnus”. These results measure textual retrieval.

On S3 the 51 matching objects stayed in Explore. Eight had an eligible place with all explicit roles enabled, six had a current location and zero had an eligible depicted place. The same numbers qualified for the cube under those three settings. An exact UUID lookup preserved the record ID through all three views. With proposals off, the release-wide depicted-place filter used in that run returned zero. Enabling all explicit roles gave 87,816 mappable and 87,028 cube-eligible objects across the release. The [presentation workspace measurements](data.md#place-coverage-in-the-full-open-workspace) include proposals and unspecified roles.

Desktop Chromium at 1280 by 800 pixels used local intercepted file responses. Cold interactive search for Karl der Große took 68 ms and 16 requests for 503,159 uncompressed bytes on S2, and 240 ms and 60 requests for 16,176,866 bytes on S3. Separately, a Node cold-cache retrieval of Wien took 2.81 seconds to read, parse and rank 70,730 S3 results across 1,005 requests for 179,826,347 bytes. Refinements to that same query reuse the ranked results. Browser timings on a remote network remain open. S3 result transfer, especially for common terms, is the main performance limitation.

The Collections browser checks covered native mixed checkboxes, unique counts, hidden selections, disjoint holdings, comparison criteria and keyboard focus during asynchronous updates. The screenshot review compared the large Albertina collection, five unclassified objects at the Austrian Centre for Digital Humanities and the mixed Graz Museum collection. A desktop density check still flagged the number of headings and text elements in the Collections grid and the three selectors on the search results page. Researcher evaluation of retrieval relevance and findability remains open.

## Collection workspace

The checks recorded here apply to the local workspace at `72062ce`. The independent readback reproduced build fingerprints `2e0d34839b76a5ed38a3dc67` for S2 and `9cee96f037c57d56483b4233` for S3. For S3 it matched all 770,175 object IDs across the source, graph, object index, details, ID directory and historical export. It also checked 202,003 person-claim references against their source records and the bounds of 32,597 candidate groups. The generated reports are `data/site/qa/workspace-s2-readback.json` and `data/site/qa/workspace-s3-readback.json`.

The [constructed selection checks](../tests/site/workspace-browser.cjs) use three collections with known memberships to test profiles, exact shared keys across all selected collections, distinct IDs despite duplicate evidence, map and cube coverage, date bounds, focus and basket membership. The Chromium harness uses a 1280 × 800 viewport and also exercises URL navigation and reload, keyboard focus, tooltip actions and recovery from missing detail and index shards. These runs cover desktop. Public delivery remains unverified for the workspace.

### Integrated local full OPEN checks

The [HTTP reference check](../tests/site/full-open-reference-cases.mjs) exercises five catalogue records and the corrected Albertina date against build `22fa4ac4305126b9c6c6ec56`. It reads source and image-rights fields, compares the exact ID sets behind map and cube groups, and verifies the preserved original date and empty primary time. A Chromium run checked the visible Explore state for the [Albertina date](data.md#how-far-the-derived-span-can-be-trusted), its map and cube eligibility with the unresolved-place proposal layer enabled, and a publication-place record that remains visible in both views. The browser report is at `data/qa-open-date-20261201/desktop-acceptance.json`.

A separate Chromium run on the same data build carried the positive Vienna publication-place group to its five selected records and downloaded the Wiener Andachtsbild from Basket as CSV. The live browser report is at `data/qa-open-date-20261201/live-basket-desktop.json`. The [search regression](../tests/site/search-browser.cjs) exercises the Charlemagne result list, the saved record and the return to the result context.

In the operator's About check at frontend revision `56c63d3`, all 38 local previews decoded at desktop and mobile widths and under a simulated deployment subpath. Six undated images remained selectable. The image catalogue links to source records and records preview rights. The 32 dated works span 1473–1912. Height follows the midpoint of each dating interval. Horizontal placement separates the pictures. The catalogue matches a title or subject, so identifying depictions remains an interpretation of the evidence. [Image catalogue](../site/workspace/charlemagne-works.json).

At the same revision the legacy Basket deep link passed with the updated empty-state assertion, “0 saved objects, 0 collections”. The frozen browser log, locally `data/qa-open-date-20261201/release-desktop-56c63d3/search.log`, closes the earlier failure on “Basket (0 objects)”.

Human desktop acceptance and public transfer measurements remain open for the integrated local workspace. The Charlemagne itinerary in the workspace Map and Space-time cube follows the frozen workspace acceptance build. Its historical event dates and locations require their own source checks, independently of catalogue dates and About's image previews.

Run `node tests/site/itinerary-browser.cjs http://127.0.0.1:8849` on the working full OPEN preview. The [browser test](../tests/site/itinerary-browser.cjs) follows the workspace navigation, station selection, old itinerary link, later MAK depiction and return to catalogue data at desktop and mobile widths. The Wienbibliothek search for “Revolution” with a catalogue interval intersecting 1848 returns 2,656 distinct objects in this build. The publication-place map draws 2,530 of them at 39 places with proposals switched off.

The workspace Python checks passed for export integrity and evidence projection, and the site JavaScript unit suite passed for the shared selection, routes, data loading and geography.

In the [multiple-place selection fixture](../tests/site/workspace-selection.test.mjs), choosing Graz and Vienna across two collections retains four objects. Two of them also have a Linz claim. Map and cube both draw on [place claims filtered by the selected keys](../site/workspace/selection.js). Disabling that filter in memory preserved all four object IDs but added Linz to the eligible places, which failed the fixture’s place-set assertion. Checking object counts alone would miss this error.

The desktop S2 run matched all 28 IDs in the Albertina and Museum der Moderne Salzburg photography subsets, 11 and 17 respectively. It also checked the Viennese publication-place intersection between the Franziskanerkloster Graz collection and Wienbibliothek im Rathaus books. Its map returned all 14 expected IDs, and the cube plotted eight with bounds of 1514–1848.

The production selector found a common person in S2 through the institution-supplied [Dagobert Peche identity](https://d-nb.info/gnd/118881701). The Albertina catalogues one object with Peche as creator (`88eebe04-872a-4c83-a07b-de65a89a2de1`). The MAK, Museum of Applied Arts, supplies contributor evidence on two (`36ffca00-0635-47ec-a838-2799e3c9d579` and `6ef1a059-640c-4ad0-ad3b-e615bc8cd22c`). The general person connection includes all three. The creator-only constraint excludes this common key. The same key in S3 connects 87 Albertina objects as creator with 351 MAK objects as contributor. [Person evidence in the S3 export](data.md#entities-and-linking-fields).

The desktop S3 run checked the publication place Graz. It matched 31 objects from the Franziskanerkloster Graz collection and six letters from Wienbibliothek im Rathaus. Map and Explore matched all 37 expected IDs, and the cube drilldown returned the six dated letters with bounds of 1865–1900. Explore also exposed an expected verbatim statement and its reference. The expected IDs, statement references and date bounds are in the [real-data fixture](../tests/site/fixtures/workspace-real-pair.json). The choice of role follows the [coverage of depicted-place roles in the graph](data.md#place-roles-per-provider).

Run the Python provenance and export checks and the JavaScript unit suite from the checkout. The desktop harness also accepts the built S2 and S3 data directories. It serves the generated shards locally, exercises the constructed case and checks the real pairings. When given S3 it also records startup, selection and rotation timings with the loaded response sizes.

```powershell
python -m pytest -q tests/site/test_build_workspace.py tests/site/test_workspace_evidence.py tests/site/test_workspace_people.py
python -X utf8 site/verify_workspace.py S2
python -X utf8 site/verify_workspace.py S3
node --test tests/site/*.test.mjs
node tests/site/workspace-browser.cjs site/data data/site/full-open-places/data
node tests/site/workspace-explorer-browser.cjs
```

Set `NODE_PATH` when Playwright is installed outside the checkout and `CHROMIUM_EXECUTABLE_PATH` when using a local Chromium executable. The [build recipe](pipeline.md#build-the-collection-workspace) prepares both inputs.

The [readback tool](../site/verify_workspace.py) reads the frozen nightly archive in `data/raw/records_export_full.tar.gz`. Use `--archive PATH` for another local copy. It compares all OPEN ID and provider pairs with S3 and checks that every sampled S2 pair occurs in the archive. For S2 it takes the sample membership from the saved sample file.

### Proposal filter checks

Run `node tests/site/proposal-filter-browser.cjs http://127.0.0.1:8849/` against the local full OPEN presentation build. The fixture selects photographs from Albertina, Graz Museum, Jüdisches Museum der Stadt Wien, MAK and Museum der Moderne Salzburg, plus all objects from Universität Wien. It expects 21,296 distinct objects and reads the number with rule-based place proposals from the page, because it depends on the coordinates of the build. The November build had 4,811, the build `33da7d99374a9805d9390283` has 308. The same selection yields zero LLM places, zero places with both methods on the same value and zero proposed datings. The test opens a marked value, reloads the selection, clears the filters and checks the layout at a width of 360 pixels. A release-wide search with both methods active finds the archived Rome claim, and the card identifies the LLM wording and the GND match. [Browser test](../tests/site/proposal-filter-browser.cjs) and [scope and counting unit](data.md#how-explore-counts-proposals).

### Presentation link regression

The [same browser suite](../tests/site/proposal-filter-browser.cjs) asserts that Home links to the cube and that the link opens the Wienbibliothek geographic cube. In data build `22fa4ac4305126b9c6c6ec56` it held 90,211 of 166,012 objects. It also opens the separate Vienna 1848 link, checks 3,027 plotted objects, switches to Map, reloads, visits Explore and returns through browser history. The geographic filters remain in the URL while Explore shows the collection's full record set. [Link definitions](../site/workspace/presentation-examples.js), [interpretation and counts](data.md#vienna-publication-places-18401855).

The regular exporter produced the same proposal rows as the earlier index generator for Albertina (8,816 rows), Internationale Gustav Mahler Gesellschaft (113) and Wienbibliothek im Rathaus (88,891). The comparison covered all detail pages for those three collections in the presentation build.

### Local workspace export size

The workspace export over the full OPEN graph, source records and raw archive took 9 minutes 26 seconds on the local Windows checkout. The S3 catalogue contained 35 collections and 770,175 records. The table counts files reachable from the generated S3 catalogue.

| Export | Bytes | Files |
|---|---:|---:|
| Catalogue | 402,322 | 1 |
| Candidate shards | 9,436,783 | 35 |
| Object index | 415,984,033 | 211 |
| Detail shards | 2,142,971,857 | 6,037 |
| ID directory | 52,276,437 | 256 |
| Total | 2,621,071,432 | 6,540 |

The S2 catalogue is 52,686 bytes and the files it references total 26,425,191 bytes including the catalogue. The S2 and S3 catalogue files compress with gzip to 15,305 and 144,389 bytes. The local browser harness serves uncompressed files. Details and the object index are fetched when needed.

### Public V1 delivery preflight (1 December 2026)

The local full OPEN catalogue for build `3d8a330607a84fb572449d00` is 517,066 bytes. All 8,301 distinct workspace JSON paths referenced directly in it exist on disk. Including the catalogue, these files total 3,055,182,438 bytes. The count includes 1,762 search files in addition to the candidate, detail, object index and ID files counted above. This checks file presence and size. Content and cross-origin delivery require separate checks.

Cold desktop Chromium sessions on local port 8847 opened Explore directly with each query. The measurement reads same-origin data resource timings after the first result row appears. Body sizes exclude HTTP headers. The final column measures the end of the last data response from navigation start.

| Query | Unique results | Data requests | Encoded body bytes | Last data response |
|---|---:|---:|---:|---:|
| Karl der Große | 51 | 60 | 16,672,944 | 331 ms |
| Wien | 70,730 | 1,006 | 180,361,090 | 3,741 ms |

Encoded and decoded sizes matched on this local server. Repeat on the chosen host with compression and cold caches before accepting public performance.

The candidate-row index for the single-word query “Wien” was replayed against the same 770,175 records in build `2cc0b0b8683a35469ad5be3c`. Both paths returned the same 70,730 ordered IDs, match fields, snippets and facet counts. The control query “Karl der Große” returned 51 results through the existing index. In fresh Chromium contexts with local file responses, “Wien” fell from 1,006 to 19 data requests and from 180,361,090 to 35,405,919 uncompressed bytes. Compressing each response offline with gzip level 6 reduced the respective totals to 44.68 MB and 7.91 MB. The median time to the first result row across three desktop runs per path was 4.81 s before and 2.71 s after. This timing includes the local browser harness. At 360 × 740, the same comparison yielded 5.38 s and 2.49 s in one run per path. The export costs 18 additional immutable shards totaling 34.86 MB before HTTP compression. The replay report is at `data/site/qa/search-direct-replay/performance.json`.

Two independent full exports of build `22fa4ac4305126b9c6c6ec56` produced byte-identical catalogues and direct shards. All 18 direct shard fingerprints matched their filenames. In the new build, the same local harness recorded 1,006 versus 19 requests and 180,361,190 versus 35,393,551 uncompressed bytes. One fresh desktop run per path reached the first result row in 5.07 s and 2.36 s respectively. The report is at `data/site/qa/search-direct-s3/performance.json`.

### S3 desktop workspace measurements

At 1280 × 800, Collections opened in 341 ms and loaded 599,621 uncompressed bytes. The 402,322-byte catalogue was the only data file in the startup path. Adding OÖ Landes-Kultur GmbH, the largest collection with 184,713 objects, loaded 46,493,397 bytes and took 1,638 ms to show the draft. Opening the working set took a further 1,738 ms and loaded 17,583 bytes. Explore reused the index shards already loaded for the draft. Searching for “al” returned 34,833 objects in 173 ms. Clearing the search restored the full set in 1 ms.

The Wienbibliothek map plotted 92,488 of 166,012 objects under the roles and evidence enabled by the test. The median time from a drag event to the animation frame after the redraw was 7 ms, and the 95th percentile was 33 ms. The cube represented 89,597 objects in 5,877 place and date groups. A separate direct cube load fetched 90.45 MB, and the first frame appeared after 2.19 s. During rotation, simplified drawing took 23 ms at the median and 30 ms at the 95th percentile. The full marks return when the gesture ends. The harness measures local Chromium with uncompressed files and writes the map and Explore results to `data/site/qa/workspace-desktop/performance.json`. Public delivery would depend on hosting, compression, network conditions and the reader's device.

## Provenance view

The view and its counts were built on 9 December 2026 ([site design](../site/DESIGN.md#provenance-view), [data](data.md#provenance-shares-in-the-workspace)). Every check below ran on the fixture build of the eleven real export lines in `tests/fixtures/pipeline/samples/S1-mini.jsonl`, run offline through all pipeline stages against the frozen authority cache (`tests/site/fixtures/make_ledger_fixture.py`). The fixture build carries the test marker, and the view labels it "Fixture build, not the Kulturpool holding". The [separate December S3 recount](journal.md#2026-12-09-count-the-provenance-view-over-the-open-holding) covered the OPEN selection without usable authority responses.

What is guaranteed:

- `tests/site/test_workspace_ledger.py` checks every state of every column. Fixture records give the states they hold, with the source wording quoted in the test. Rarer states come from a real record with one value replaced. Where possible the replacement is a real date string from the case catalogue, read by the pipeline's own `record_spans` ("vor 1899 (Aufnahmedatum)" gives an open bound, "o. J." a placeholder, "[1914-1918]" a depicted-only date). States that no stage produces today are checked only by their mapping: a date or type from a rule other than a date rule or the type mapping, a person from a rule or LLM, and a date from an LLM. Two deliberate mutations, counting the current location as a place and switching off decision 1, each make the tests fail.
- The same file builds the fixture and checks that every cell sums to its row's object count, that the rows match the catalogue, and that fourteen collection and column combinations across eleven records have their expected states. It also checks that a build without source records and raw sample publishes no aggregate.
- `analysis/ledger_recount.py` recounts the aggregate from the graph, the source records and the raw sample without importing the module. On the fixture it compared 355 integers over 11 objects in 10 collections with 0 disagreements. A test changes one cell and requires the recount to fail.
- `tests/site/workspace-ledger.test.mjs` checks on structural test values that every collection becomes a row and the total pools them, that an aggregate disagreeing with the catalogue is refused, that the squarified layout fills its panel without overlap with areas proportional to the counts (on sizes as unequal as the holding's), that a collection below the minimum area is raised to it, that the states of an area are bands in the state order, that arrow keys reach the nearest area in their direction, and the URL parameters, including that an earlier `ledgerRows=all` opens the table.
- `tests/site/test_palette.py` checks that the rule hatching stays visible on the institution fill and on white, and that the solid state fills form a lightness ladder with at least 1.6:1 between neighbours and a frame of at least 3:1 on the ground, so they stay apart in greyscale. Setting Stated none to the lighter `--noplace-fill` makes it fail.

Browser checks of the mosaic (9 December 2026), Chrome through Playwright on the fixture build at 1280 × 800 and 390 × 800, with the harness kept outside the repository:

- Picture: all four panels hold one area per collection at identical positions, and every legend swatch has the computed fill of the areas of its state. A greyscale rendering keeps the seven states apart. A synthetic aggregate of forty invented collections between 24 and about 150,000 objects, labelled as synthetic on screen and never committed, showed the smallest collections as small selectable areas.
- Keyboard: Tab reaches the mosaic as one stop, arrows move between areas and from a panel's edge to the next panel, up reaches the column word, End the smallest collection, Enter opens the detail and writes `ledgerCell`, Escape closes it and returns to the same area. The legend writes `ledgerState`, fades the other states and outlines the chosen one. A column word opens all collections without an Explore action. The form switch writes `ledgerForm=table`; in the table arrows, Enter and Escape behave the same. An earlier `ledgerRows=all` link opens the table with its detail, and the Explore action opens the collection's working set.
- Reflow: at 320 px and at 1280 px with 200 % zoom neither form scrolls the page sideways and no heading, control, legend entry or column word overlaps another. The error state ("The provenance counts could not be loaded." with Retry) and the empty state ("No collections in this build.") hold. The runs logged no console errors.
- Density, profile `work`, with the layout plan (two rows before the figure, figure top at most 220 px wide and 360 px narrow, width at least 90 %): mosaic at 1280 px 1 heading, 6 text styles, 30 text elements, 61 words, 1 box, 10 controls, figure top 164 px, width 94 %; at 360 px 20 text elements, 34 words, 10 controls, figure top 322 px, width 93 %. With a detail open 39 text elements and 73 words at 1280 px. The table form at 1280 px has 44 text elements and 88 words. All within limits. The first table form had 142 words at 1280 px.
- Two fresh readers given only screenshots described the view as intended (areas are collections sized by objects, same position in all panels, bands are the states). The first confused LLM with Stated none in greyscale, read faded states as Stated none and the producer line "via rule" as a contradiction to "By rule"; Stated none received horizontal rules, faded states fade to near white, and producers read "read by", "normalised by" or "added by". The second found mixed band directions hard to compare; bands now run top to bottom everywhere. Both still named "Provenance", "Fixture build", "Mosaic", the difference between Stated none and No field and the producer identifiers as unexplained on screen; the info panel explains the first four.
- A read-only smoke run on the local OPEN build `ced31085697fc0346ea94570` (36 collections) drew 414 shapes and redrew a legend change in about 10 ms, without console errors. Its place column reflects the missing authority cache ([journal](journal.md#2026-12-09-count-the-provenance-view-over-the-open-holding)).

Not verified: the cube point styles, which are proposed only ([site design](../site/DESIGN.md#state-styles-in-the-space-time-cube-proposal)), the mosaic with a screen reader, and the screenshot for the paper. The count over the holding is recorded in the [journal](journal.md#2026-12-09-count-the-provenance-view-over-the-open-holding). The full build and recount need the `data/` folder:

```
python -X utf8 site/build_workspace.py data/graph/S3 --out data/site/full-open/data --source-records data/spacetime/S3/records.jsonl --raw-sample S3 --coverage-index data/site/full-open/data/bins.json
python -X utf8 analysis/ledger_recount.py data/graph/S3 data/spacetime/S3/records.jsonl S3 data/site/full-open/data/workspace.json
```

## How to run

For the local full OPEN acceptance preview, run `node tests/site/full-open-reference-cases.mjs http://127.0.0.1:8849/`. It reads the served catalogue and immutable shards through the workspace loader, checks the five reference IDs under three combinations of place role and proposal visibility, and verifies the associated map and cube group IDs. The image cases cover the devotional print's Public Domain Mark and the Mahler typescript's InC status. A sixth case checks the literal Albertina date and its missing primary interval. The older export fails on that final assertion with 2–1912.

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

Serve the workspace with a generated catalogue, for instance with `python scripts/preview_local.py site data/site/full-open-places/data 5198`, and run `node tests/site/houses-browser.cjs http://127.0.0.1:5198/` for the [Institutions view](../site/DESIGN.md#institutions). It recounts the expected figures from `data.json` without the code of the page, then drives questions, checks, pointer, keyboard, reload, language, reduced motion, a failed load, the phone width, and the way from a house into the cube and back. `tests/test_house_view.py` compares the same file with the figures in the [field use analysis](field-use-analysis.md).

Run `node tests/site/routes-browser.cjs` on the S2 export built with `--detail-packs` for cold entry into each route, navigation during a delayed load and recovery from a failed view module. It opens Austria in two fresh browser sessions, once with packs and once through the standalone files, compares every displayed ID in order and reports requests and bytes. The fixture tests in `tests/site/detail-packs.test.mjs` and `tests/site/test_detail_packs.py` cover absent or malformed packs, simultaneous requests, byte limits and standalone fallback.

The selection browser test checks that visiting Map leaves the optional object type index unloaded. It opens the facet, switches from an EDM class to a source term containing punctuation, reloads the URL and removes the filter. A simulated failed type request verifies that a bookmarked filter offers Retry and cannot display an unfiltered count while waiting.

Run `node tests/site/comparison-browser.cjs` against the generated S2 site to verify that both collections share a decade scale, percentages use the matching collection total and drill-down links return to the chosen pair and scope. The model browser checks the union of both frozen S2 samples.

Run `node tests/site/geography-browser.cjs` against the same S2 export to search for Bezirk Melk, Wien, Berlin, Hamburg and Burghausen. The test checks named rivers at local zoom, map attribution, an uncovered area and the fallback when a local map file fails. It also checks that cities beyond the Melk window do not acquire a label on the cube floor.

The selection browser test opens the shared Klein-Pöchlarn mark by keyboard and by click or tap. It compares the 292 record IDs before and after reloading the link. Their catalogue dates span 1901–2000. The selection URL preserves 1901 as the start year. A unit test also covers a group with differing end years.
