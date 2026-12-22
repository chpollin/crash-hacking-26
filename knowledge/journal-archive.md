# Journal archive

Unchanged wording of the entries condensed in the [journal](journal.md), oldest first. This file is only appended to. Read it when the ground of a decision is needed.

### 2026-11-30 Data and scope

- Trigger: the CRASH 2026 hackathon, focus area Trust.
- Found: Kulturpool publishes all metadata under CC0; 770,175 records have an OPEN digital object, from 35 institutions; about a quarter have place and date, none has coordinates in the search index.
- Decided: the whole OPEN holding as material, the nightly export as source, stepwise samples S0 to S3, a space-time cube on a map of Central Europe; the work runs as a Research Mission Control with the operators data, spacetime, network, cube and regesta.
- Corrected: a rights filter excluded the Akademie der bildenden Künste (malformed CC0 URIs).
- Evidence: the API harvest and the filtered export agree on 770,175 records (`data/samples/stats.json`, `data/open/manifest.json`).

### 2026-11-30 Pipeline, contract and views

- Trigger: profiles of the data (DATA-01, DATA-03), relation measures (NETWORK-01/02) and two fresh-context reviews.
- Decided: one JSON-LD graph as the single source for cube, network and vault ([pipeline.md](pipeline.md)); origin `rule` for gazetteer text matches after three wrong placements surfaced; `kp:within` for semantic zooming; `kp:sourceValues` as interim evidence for relations on non-place fields; one canonical place for every kind of result (CLAUDE.md).
- Corrected: relations pointed at ids outside the graph and were rebuilt on spacetime's statement ids; stage descriptions, decisions and the site export contract each moved to a single document.
- Evidence: stage 7 validation and the relation resolution test on S2; agentic review of 100 time spans and 100 placements by a fresh-context agent.

### 2026-11-30 Curation and distillation of the whole knowledge base

- Trigger: the human operator's call `curate and distill` for the entire knowledge.
- Decided: specification rewritten after the Promptotyping template with requirements, Trust check, personas, epics and user stories (all agent proposals) and the range of functions; `testing.md` added after the testing template; this journal brought into the Open and Entries form; `pytest.ini` limits collection to `tests/`.
- Found: running pytest from the root collected the templates' own suites and aborted; with the fix, 260 pass and 3 fail in the pipeline.
- Evidence: `python -m pytest -q`; a fresh-context review and a grounding of external facts ran as subagents (results recorded in the next entry).

### 2026-11-30 Curate review of the whole knowledge base

- Trigger: `curate review` by a fresh-context agent (orchestrator's call).
- Found, blocking: the site exporter placed records at their holding museum through `kp:currentPlace` (30 MAK records in S1; all 82,077 on S3); rule-made authority links were stored as institution statements and confirmed by the matching rule itself; the site shows gazetteer placements although the human operator has not decided on them.
- Found, to correct: relation evidence not enforced in stage 7; detail panel lacks relations and original date strings; site still on S1; OPEN count 770,192 (API facet) against 770,175; agent checks called hand checks; contradictions in relations.md.
- Decided: a rule-made authority link is origin `rule`, status proposal, never self-confirmed; a placement's origin is the weakest along statement, link and coordinate ([data-model.md](data-model.md)).
- Changed: data-model.md, pipeline.md, testing.md, README.md; fixes routed to cube, spacetime, network and data.
- Evidence: the review report; `site/build_site_data.py` l.52 lists `kp:currentPlace` as a placing role (checked by the orchestrator).

### 2026-11-30 Widened material, API load rule, second curate review

- Trigger: the human operator admitted CC BY-NC material and asked for careful use of the Kulturpool API; then a `curate review` by a fresh-context agent before the operators' contexts are compacted.
- Decided: material = OPEN plus CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA (orchestrator's reading of "CC BY-NC", defined once in [plan.md](plan.md#material)); the S-stages stay OPEN until the human operator decides; API calls only for checks, sequential, at least one second apart, cached.
- Found (review): the S2 graph and the site export predate the new contract, so all 511 `rule:gazetteer-text` statements carry origin `authority` and rule links confirm themselves (fixed in spacetime's uncommitted round); under the weakest-origin rule no placement can be `institution`; origin `rule` mixes links made by a rule with places found in text, while the default hiding was meant only for the latter; LLM proposals are never reconciled, so they cannot place a record; the site exporter recomputes the origin instead of reading it; older harvest scripts pause less than one second and do not cache.
- Corrected: material definition and its restatements (INDEX, project, README, specification), testing.md (repeatability test, merge check, stale counts), architecture.md, operators.md, `scripts/sample.py --licensed` no longer writes into `data/samples/`, `schema/context.jsonld` coerces link properties to IRIs; cube's REVIEW-02 fixes (`1a67b8e`) and network's grounding (`8efecc0`) landed.
- Evidence: the review report; `data/samples_licensed/stats.json` (1,538,719 records from 108 providers); `python -m pytest -q` at `414e0fb` plus spacetime's working tree, 285 passed and 2 failed on the stale pipeline fixture.

### 2026-11-30 Operators merged into backend and frontend

- Trigger: the human operator's call to merge the operators once each had finished and curated its knowledge.
- Decided: `backend` (data, spacetime, network; the spacetime session continues) and `frontend` (cube); the orchestrator keeps coordination, concept, contract and the curation of the operator's vault. `regesta` closed, its knowledge in `cube-reference.md` and the vault atom "Grafikrendering großer Datenmengen im Browser".
- Changed: [operators.md](operators.md); the data and network sessions handed over (`eee23ed`, `66bfe0b`) and were archived; the regesta session was deleted on the human operator's request.
- Evidence: the handover blocks in `mission-control/lanes.md`, read by the orchestrator against the commits.

### 2026-11-30 Third curate review

- Trigger: the human operator's call to curate and to find what can be deleted; fresh-context review at `8e0edf5` (433 tests passed).
- Found: the Open section, CLAUDE.md, specification.md, INDEX.md, project.md, README.md, architecture.md and testing.md still described decided points as open (image rule, institution coordinates, relation set, persons, rendering, categorial view), the material as OPEN or CC without ND, and owners by the five old lanes; two definitions of Trust check 3; storage and `kp:concerns` written as if already emitted.
- Corrected: those documents (this commit); the register now names the depicted-place exception; Trust check 3 is the gold standard; backend got `schema/shapes.ttl` and the benchmark and case-catalogue fixtures as write paths. Routed to backend: pipeline.md role default, data.md and relations.md decided points, the figures docstring and licence classes, network figures, a regenerated vault/HOME.md. Routed to frontend: DESIGN.md decided points and one order of steps.
- Cleanup candidates, waiting for the human operator: delete `site/prototype/`, `scripts/explore_density.py`, `scripts/explore_candidates.py`, the S0–S2 PNGs in `network/figures/`, the `--licensed` mode of `scripts/sample.py` with `data/samples_licensed/`; rewrite or retire `pitch/one-pager.md`; move closed lane reports to `lanes-history.md`. Keep: the harvest scripts and `data/open/` (only source of dateMin), `knowledge/figures/collections/`, `reference/cube/`, all fixtures.
- Evidence: the review report (orchestrator's session).

### 2026-11-30 Evening decisions: judges, demo, Europe, IIIF, reconciliation

- Trigger: the human operator's answers in this session and in the frontend session.
- Decided: no human gold standard, samples judged by two LLMs on the cluster, each other than the producing model, as estimates that confirm nothing (plan.md › LLM judges); no demo cube of a single collection on the start page (No demo); the whole of Europe as map and cube floor of the main view (Europe map); one compressed time scale for band and cube, one total count with part counts at their place (Time scale, Counts); every place label reconciled once through a fixed cascade with a report per run (Reconciliation of all places); the templates stay in the public repository; PROV-O with Web Annotation and SHACL, sharded storage (earlier the same day).
- Found: the case catalogue covers 4.18 million date and place values of all records; rules read most date fields and most place fields, an LLM is needed for a few per cent; place values without a documented role come mostly from a few large providers whose collection type suggests the role; some place fields hold shelfmarks, not places. IIIF: delivered image services work for part of the holding, others only through the manifest, some not at all.
- Changed: plan.md (register grouped by topic, decisions above), data-model.md (judged sample, IIIF fields, provenance, storage), specification.md, testing.md, INDEX.md, README.md, pitch/one-pager.md; deleted superseded scripts and prototypes.
- Evidence: the operators' reports in `mission-control/lanes.md`; commits of this day.

### 2026-11-30 Curate and distill after the evening decisions

- Trigger: the human operator's call to clean up the knowledge base, CLAUDE.md and README.md.
- Corrected in the orchestrator's files: the gold standard as Trust check 3 (testing.md, architecture.md), Central Europe and the composition bar (project.md, specification.md), `cube` as owner of the export contract (data-model.md), "registered rule" as confirming (data-model.md: only an adopted rule, and none is adopted), "two judges, each other than the producer" although only two text models exist (data-model.md: two judges for a rule value, one for an LLM value, the limit reported), time roles the code does not emit yet (marked in data-model.md), the backend write paths for case-catalogue.md, reconciliation.md and benchmark.md (operators.md), stale waits on the board; restatements of the key rule, the LLM rules and the scale figures replaced by links; CLAUDE.md states that the code reads the cluster key from the process environment and loads no `.env` file.
- Routed to backend: data.md still names the deleted exploration scripts; relations.md speaks of the "spacetime stage" and leaves open whether an authority-URI match may confirm, which the LLM judges decision has settled; reconciliation.md ties the map extent to the superseded Map row.
- Evidence: `python -m pytest -q`; `pipeline/extract.py`, `.gitignore`, `pipeline/build.py` (`SHARD_SIZE`), `schema/producers.py` (`ADOPTED_RULES`).

### 2026-11-30 Curate review of the coordinator documents

- Trigger: curate (against the project) at the close; fresh-context review of the twelve coordinator documents at `3cf5562` (agentic review).
- Found: README and one-pager stated PROV-O, IIIF display and "every record" as built, while the graph and the site are built from samples of the records OPEN by aggregation rights and PROV-O and IIIF zoom are not built; the time-span example in data-model.md broke the contract (origin institution with a rule producer, free-text qualifiers, no `kp:concerns`); `kp:samePeriod` and status `confirmed` still in the relation contract; stale lines on the removed `--licensed` mode and the Graz start-page map; S0 described as the whole Graz Museum; the image-rights cascade in plan.md without the object thumbnail.
- Corrected: README (rewritten in English for the current state), one-pager, data-model.md, plan.md, specification.md (FR-03, FR-07 object type), INDEX.md, CLAUDE.md (vault write path through a vault session, tools not pinned), board row of BACKEND-01 closed.
- Left for the human operator: the decisions the review listed (plan.md › Open and the report in the orchestrator's session); the judge rule's owner sentence in benchmark.md and the colour of quantities on the site stay open.
- Evidence: the review report; this commit.

### 2026-11-30 Reconcile the journal with the expanded S2 release

The committed S2 release at `fd7b939` includes the qualified place matches and both archived DeepSeek runs from `efaf5a5`. The earlier handover records the work pending when coordination closed. Explore now provides a collection-by-period matrix and an aligned two-collection decade view. The released behavior is recorded in the [site design](../site/DESIGN.md), the enrichment counts in the [data profile](data.md#s2-placements-after-enrichment), and the offline build in the [pipeline](pipeline.md#rebuild-the-expanded-s2-site). The local archive `data/site/release/fd7b9393e82f2d1ce68f85545b5a5017fadd61d2/site.zip` matches the adjacent manifest’s SHA-256 `fb70936115086f27227d088d57664f849f406e3c335169400ebe5c2085226ab5`. This curation compared the documents with committed code and the record shards of both graphs.

### 2026-11-30 Verify linked collection histograms and S2 loading

An independent Chromium review checked the named histograms at 1280 and 360 pixels. The first collection uses a navy square and the second a plum circle, with both accents scoped to the comparison. The histograms align their decade axis and scale. They retain the named series and link populated decades to the records. The exact table is generated when opened. Switching between counts and percentages keeps the existing chart bars. See the [comparison requirement](specification.md#functional-requirements) and [site design](../site/DESIGN.md).

The verified checkout loads the active view on demand and can group geographic detail responses into validated packs. Independent runs against the `fd7b939` baseline returned the same 713 Austria records in the same order. The full default journey used fewer local requests and response-body bytes at both widths. Individual action timings varied across runs. See the [loading architecture](architecture.md#scale) and [benchmark protocol and results](testing.md).

### 2026-11-30 Build and measure the local full OPEN holding

Explore now exposes coverage across every collection before interface filters. In S2 it compares the sample with its verified full OPEN denominator. In the local full OPEN build the same table reports the actual holding. Comparing the date and place columns exposed eight S2 providers whose only placed objects have no date. See the [provider definition and counts](data.md#provider-and-collection).

The full OPEN graph and its website were built locally. The source archive, graph, detail files and type index were compared by record ID and provider. The [build instructions](pipeline.md#build-a-local-full-open-site) identify the authority inputs, and the [measurements](testing.md#full-open-build-and-desktop-measurements) record the cost of serving this export.

### 2026-11-30 Build the local collection workspace

The collection-workspace implementation starts from `8c9a4fa`. A new static export gives Collections, Map, Space-time cube and Explorer a common set of Kulturpool IDs. A candidate preview checks for keys shared by every chosen collection. Explorer can open the exact IDs behind a mark, and the basket keeps IDs independently of the applied collection selection. The new catalogue uses the stage 7 graph and the earlier site data continue to serve historical links. [Design and export](../site/DESIGN.md#collection-workspace) and [local build](pipeline.md#build-the-collection-workspace).

Explicit depicted-place claims in S3 occur in one collection. The real-data checks therefore use a photography-type connection in S2 and publication-place connections documented in the catalogue. The constructed case exercises the depicted-place workflow with known claims. [Acceptance cases](testing.md#collection-workspace).

### 2026-11-30 Reconcile documentation after the collection workspace

The public S2 release record, local workspace tests and CLOSE-01 reports refer to different revisions of the project. The README and index now link to the build and verification for each interface. The open hosting decision uses the S3 workspace shard size, and the workspace test record identifies the desktop viewport. The closed lane reports retain the state at CLOSE-01. Evidence for this repository curation comes from `219a0e3`, `8c9a4fa`, `72062ce`, the workspace browser harness and the local S2 and S3 readback reports.

### 2026-11-30 Distinguish evidence roles and repair workspace navigation

The same source role code can describe a place or a date. Explorer now distinguishes “Depicted place” from “Depicted period” when filtering objects. Collections, Map, the cube and Explorer share the English role names. A [browser test](../tests/site/workspace-explorer-browser.cjs) selects each role and checks the exact matching record.

The desktop review reproduced a page turn that left the first new result above the viewport. The [workspace acceptance test](../tests/site/workspace-browser.cjs) now checks the new first row and keyboard focus in both directions. An incomplete collection index could also survive a retry in the browser cache. [Repository tests](../tests/site/workspace-data.test.mjs) cover refetching the affected collection while reusing complete collections.

### 2026-12-01 Add object search and revise the collection selection

Collections now opens a union of holdings independently of the connection comparison. Search retrieves catalogue text across the release and preserves results through Explorer and the geographic views. The [acceptance record](testing.md#collections-and-search-desktop-acceptance-1-december-2026) covers the sample, full OPEN release, transfer measurements and outstanding review. See the [milestone plan](collections-search-plan.md).

### 2026-12-01 Distinguish cube views from camera perspectives

The coordinator compared the three-cube sketch with the geographic controls and the Wienbibliothek letter profile. The geographic cube already has three camera perspectives. The proposed categorial and relational cubes each change what the floor represents. The letter profile supplies candidate identities, while the dated subset and ambiguous surnames still need checking. The [specification](specification.md#us-07-see-the-unplaced-majority) now gives an acceptance case for each proposed cube.

### 2026-12-01 Prepare local acceptance and measure dated correspondence

The operator chose local desktop acceptance before selecting a public data host. The five [reference records](../analysis/s3-redesign-cases.md) exercise rights, place roles and proposal filtering. The Albertina date adds a sixth case. The reference export reproduces its spurious 2–1912 interval. The coordinator ran the same HTTP test on full OPEN build `22fa4ac4305126b9c6c6ec56`. All six cases passed.

The correspondence probe compared all 168,157 Wienbibliothek catalogue IDs with its 166,012 OPEN IDs. Of the 121,338 OPEN objects with a writer and a candidate addressee, 109,478 have an eligible date. For 101,412, at least one pair has two source URIs in the GND namespace. For 97,328, both identifiers also have the numerical form checked by the script. Neither count establishes the role of the addressee. The [measurement and three readings](relations.md#dated-wienbibliothek-correspondence-in-the-full-open-export) document a directed example for 1894, a letter bundle and an ambiguous name.

### 2026-12-01 Reconcile the operator reports with the local acceptance build

The independent desktop run checked the installed frontend at revision `56c63d3` against full OPEN build `22fa4ac4305126b9c6c6ec56`. It followed saved object IDs through search, group selection and CSV export, tested the three cube floors and decoded all 38 works in the About catalogue. The local acceptance report `data/qa-open-date-20261201/release-desktop-56c63d3/acceptance.json` identifies the files and the checks. The [operator board](../mission-control/board.md#integrated-local-workspace-1-december-2026) relates this build to the separate correspondence review export. The [vault home](../vault/HOME.md) identifies the smaller graph used for its generated entity notes.

### 2026-12-01 Curate the project vault and presentation workspace

The operator selected the Wienbibliothek geographic cube as the sole Home example. Earlier presentation candidates remain documented as reference cases. The project index now leads from a plotted point or a proposed place to its underlying evidence. The [S2 vault inventory](../vault/HOME.md), [workspace design](../site/DESIGN.md#collection-workspace) and [Explore browser check](../tests/site/proposal-filter-browser.cjs) identify the data and interface examined in this curation.

The S2 vault contains 235 entity notes and five maps of content. Rebuilding it from the frozen network corrected 13 stale notes. A second build reproduced all 702 generated files byte for byte. The check matched all 1,674 visible assertion rows to their S2 source evidence and resolved all 7,088 wiki links and embeds. The figure generator now labels the A3 provider figures as covering all rights classes. The 69% gazetteer estimate comes from a provider-weighted review of 100 matches. The [data profile](data.md#places-named-in-title-or-subject) gives the review method.

### 2026-12-12 Compare date selection and source roles

The December export and the local S3 graph answer different questions. [Date selection](data.md#date-selection-in-the-december-export) compares the presence of years and fields. [Date roles](data.md#date-roles-in-the-december-graph) checks which distinctions survive as queryable roles. The Academy join and two Wien Museum counterexamples precede any changes to the parser. Retain the original graph for comparison. No model or catalogue lookup ran.

### 2026-12-12 Separate provider mix and date roles

The [December date audit](../analysis/date-evidence-2026-12-12.md) compares observed rates with full provider rates at S3 weights. Repeated and nested dates pose different interpretation problems. The Kulm check distinguishes the origin of the year from the assignment of its role. The graph and UI were held fixed. The previous Wien Museum field rule is now qualified in the field table.

### 2026-12-12 Study interface variants and their production

The researcher marked repeated source links, rights and dating notes in the Kulm detail as excessive text and agreed to test switchable layers. The [interface experiment](plan.md#interface-experiment) separates the question of what readers can infer from the effort of implementing alternatives. The [current card](../site/workspace/record-detail.js) remains the baseline. No reader outcomes or implementation savings have been measured.

### 2026-12-12 Check place roles and links against S3

The [AP 1 and AP 2 report](../analysis/place-evidence-2026-12-12.md) distinguishes institutional wording, role assignment and shared links. The offline workspace supplies disputed and unknown cases for the comparison. A positive authority match requires another build. No graph, interface or rule was changed.

### 2026-12-12 Compare field and layer layouts

The [local study](../analysis/evidence-study-2026-12-12.md) checks four S3 cases against source, graph and detail. The researcher found the repeated evidence notes too verbose. The field version now groups the role and link with each value. The human attribution study is pending. The public workspace was left intact.

### 2026-12-12 Separate discovery and attribution

The [Basel pair](../analysis/evidence-study-2026-12-12.md#basel-pair) now has two scores. Everyone receives the pair after the navigation task so a missed connection does not remove a reader from the source check. No reader outcomes were collected.

### 2026-12-12 Prepare the reader kit

[Testing](testing.md#local-evidence-pilot) distinguishes the experimental layouts from Explore. Two builds of the German kit at 3024565 matched byte for byte. All 152 blank fields survived an in-memory write and read-back check. The allocation balances each case by layout and period over a full block. No reader data were collected.

### 2026-12-12 Reproduce place selection and reconstruct interface development

The [replay](../analysis/place-replay-2026-12-12.md) tests the offline selector against the export and reverses the order on a copy. The [revision history](../analysis/interface-history-2026-12-12.md) dates prior knowledge and records the shared exposure of discovery and attribution evidence. The graph, selector, study and manuscript remain unchanged.

- 2026-12-12. Checked the Basel pair in the local UI. Explore misses the exported identity warning. Kept the [source comparison](../analysis/ui-audit-2026-12-12.md) outside the reader study.

### 2026-12-12 Compare value-level selection with node selection

The [offline variant](../analysis/value-selection-2026-12-12.md) checks disputed identifiers against original positions and repeats selection with reversed candidate order. The comparison distinguishes coverage, selection stability and the unresolved question of identity. The graph, production selector and reader instrument remain fixed.

### 2026-12-12 Check Basel source values visually

The [local comparison](../analysis/value-selection-2026-12-12.md#local-visual-check) places the supplied IDs and the open print above the reversal result. The separate page is excluded from reader sessions. The wide view still leaves room for a closer comparison of sources and graph proposals.

### 2026-12-12 Trace source values through the graph and Explore

Both S3 analyses now use the same [record and statement checks](../analysis/_place_audit.py). Replay output matched byte for byte. The value selection retained all previous results and added paths to the raw identifiers. The [Basel comparison](../analysis/value-selection-2026-12-12.md#local-visual-check) now connects records to candidates side by side. Reversing the list changes the shared proposal. The regular Explore card distinguishes a disputed graph match from the place label and the date rule from the catalogue date. [Browser checks](testing.md#source-attribution). The frozen reader layouts and selection cascade stay unchanged.

### 2026-12-12 Verify withheld links and the frozen study kit

The [Graz checks](reconciliation.md#withheld-links-in-graz) distinguish local identification from the absence of an identifier, both coded `no_id` in the frozen analysis. Graz and Basel now share the single-record check for rights, build, graph, wording and exported selection. The Basel page remained byte-identical. No production selector changed.

The [reader kit](testing.md#local-evidence-pilot) and served study files matched fresh builds byte for byte. All 24 assignment targets opened with their prescribed first record and layout, all layers enabled and disclosures closed. Swapping two link targets in memory caused the check to fail. The browser check covered 128 technical states. No reader sessions were run.

### 2026-12-12 Compare coverage by provider and regional wording

The [frozen replay](../analysis/place-coverage-2026-12-12.md) separates link losses from changes on the paired set. Two providers account for most losses. The regional labels depend heavily on one provider. The local figure and both downloads matched the fresh run. The production selector and reader study remain unchanged.

### 2026-12-12 Check provider composition against the decade curves

The [two PNG drafts](../analysis/decades-2026-12-12.md) align record counts with place shares. Removing the collecting provider changes the denominator sharply. Independent checks confirmed the counts and prompted visible decade markers. Keep the original and restricted denominators together in future comparisons.

### 2026-12-12 Correct the exclusion rule

The [December comparison](../analysis/decades-2026-12-12.md#what-the-comparison-can-establish) replaces the assumption that both counts always change. The collecting exclusion leaves the numerator unchanged. The earlier sketch shows provider contributions, the new bars show denominators. Neither has reader results.

### 2026-12-12 Clarify what the pilot and the December comparisons count

A fresh agent review flagged two ambiguities. The project check compared the [layout test](../analysis/check_evidence_study.py) with the [assignment schedule](../analysis/reader_study.py) and the [December reproduction paths](data.md#reproducing-the-figures) with the historical figure commands. The frozen report uses “case” for a record in the browser exercise. The protocol groups the Basel pair. Keep the dated evidence and use the clarified units in [testing](testing.md#local-evidence-pilot).

### 2026-12-12 Reproduce the chapter profile and bind checks to the blank instrument

The [December profile](data.md#reproducing-the-figures) reproduced both reference SVGs from the full archive. A one-record change in each feature separately failed the comparison. The [blank-kit check](../analysis/check_reader_kit.py) now rejects altered click regions, swapped score names and a substituted key. The regenerated PDFs matched the frozen files. [Scoring notes](testing.md#scoring-incomplete-trials) separate missing records, unanswered tasks and B3 components. No outcomes were collected.

### 2026-12-12 Reconcile the December documentation

Read-only agent reviews and a local check of the archive digest, sample statistics, graph summary, workspace ledger and `data/log-recount.txt` distinguish the [offline recount](testing.md#provenance-view) from the fixture and the November workspace. The [reader kit](testing.md#local-evidence-pilot) passed its blank-form check. Reader outcomes remain open. The [relation audit](relations.md#kpsamecollectingevent) separates the first date label from the network search field. The [reconciliation cases](reconciliation.md#open-cases-by-reason) retain competing place readings.

