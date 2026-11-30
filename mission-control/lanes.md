# Lanes

One section per lane. The contract stays fixed once approved; the operator keeps its report block current.

## DATA-01

- Operator: `data`, Data and API
- Zweck: You know exactly what Kulturpool delivers and how the API behaves, so that every later step builds on documented facts.
- Abnahme: inhaltlich
- Inputs: `data/open/*.jsonl.gz` and `data/open/manifest.json` (all OPEN search documents), `data/graz-museum/records/*.json` (search document plus EDM object record), the API at `https://api.kulturpool.at` and its documentation pages, the nightly export in `data/raw/records_export_full.tar.gz` (approved and downloaded by the orchestrator on 2026-11-30), the samples S0 to S3 in `data/samples/` defined in `knowledge/plan.md`.
- Goal: a field-by-field inventory of the records across all providers, covering fill rates, value formats and examples per field, especially every date field (`dateMin`, `dateMax`, `created`, `date`, `temporal`, `issued`) and every place field (`spatial`, `coverage`, place names in title and description), the entity URIs in the EDM records and their authorities, and the behaviour of the API (endpoints, parameters, filter syntax, paging, limits, the object endpoint, OAI-PMH, the export).
- Questions the profile of S1 and S2 must answer, because the human operator decides place roles, time semantics and relation types from them: which places occur and at which granularity (country, region, settlement, district, street, building, address, unknown), and which of them carry an authority URI; which roles the place fields express (depicted, creation, current, publication); which time formats occur and what a date refers to (creation, depicted event, publication, acquisition); how many records lack a place or a date, per provider; which fields could link records (creator, subject, series, parts, identifiers).
- Outputs: `knowledge/data.md` extended with the inventory, `knowledge/api.md` new, the analysis scripts in `analysis/`, results in `data/analysis/`.
- Verification: every figure in the documents is reproducible by a named script; a fresh-context subagent re-runs one script and compares.
- Next action: profile S1 as soon as `data/samples/S1.jsonl` exists, starting with places and dates.

### Report

```
Lane ID: DATA-01, Data and API
State: DONE
Result: knowledge/data.md rebuilt as the field inventory of all 770,175 OPEN records (35 providers) in export and search form, with decision inputs for place roles, time semantics and linking fields; knowledge/api.md new (endpoints, filter syntax, paging cap at offset 1,000,000, dateMin/dateMax convention, object endpoint, sourceRecord bulk EDM, OAI-PMH coverage, export).
Evidence: analysis/profile_fields.py, profile_edm.py, eda.py, sample_edm.py, probe_api.py; outputs in data/analysis/ (field_profile, edm_profile_S3, eda_S1/S2/S3, plots/S3/*.png, api_probe.json); tests/data (57 tests); commits d892ec6, a563f2f, d60fa17, 200ca0b.
Verification: two fresh-context subagents. One re-ran profile_fields.py (identical output) and recounted the key figures with its own code (6 small text discrepancies, fixed). One re-ran eda.py on S2 and S3 (identical), recounted quadrants, vocabularies, linking fields and letters independently (one logic bug of 47 records, fixed; figures now equal) and sampled 60 place and 60 date classifications (17 % and 3 % wrong; place classes stated as heuristic upper bound in data.md). ruff and pytest green.
Deviation: DuckDB and UpSetPlot not installed; standard-library streaming and a matplotlib UpSet-style plot instead. Plots live in data/ (not versioned). tests/data/ is matched by the .gitignore pattern data/; files added with git add -f.
Next action: DATA-03 (date-field conflicts, date roles, dates in text, place-label cleaning, places in titles and subjects).
Attention: Richtung, the human operator decides place roles and time semantics from the Decision inputs section of data.md.
Blocker: none
Proposal: (1) data-model.md: allow schema:geo with origin institution where an EDM Place carries wgs84 lat/long (Mahler, Franziskanerkloster, ACDH via ARCHE) and keep MAK currentLocation as kp:currentPlace, never as a placement. (2) data-model.md: a time span from dateMin/dateMax is derived by Kulturpool, not stated by the institution; record kp:sourceField plus the original string and mark the derivation (origin value or kp:derivedBy "kulturpool"). (3) CLAUDE.md image rule: decide by the rights of isShownBy (normalised URI), not by edmRightsReusePolicy, because OÖ Landes-Kultur images are CC BY-NC inside OPEN records. (4) .gitignore: change data/ to /data/ so tests/data/ and similar paths are not ignored. (5) Support cube's kp:retrieved on the Record.
```

## SPACETIME-01

- Operator: `spacetime`, Place and Time
- Zweck: Every record that can be placed gets a clean place with coordinates and a clean time span, and you can see for each one where the place and the date come from.
- Abnahme: Freigabe
- Inputs: the harvests in `data/open/` and `data/graz-museum/`, `knowledge/data.md`, `knowledge/data-model.md`, `schema/context.jsonld`; read-only references `C:\Users\chris\Documents\GitHub\klawiter-rescue` (`pipeline/lib/producers.py`, `pipeline/lib/llm_extract.py`, `pipeline/reconcile_locations.py`).
- Goal: a pipeline under `pipeline/` that normalises time spans for all records, turns the institutions' place labels and EDM place URIs into statements with origin `institution`, reconciles places to GeoNames, GND or Wikidata with frozen lookups and coordinates from the authority only, and extracts places from title and description with the DHinfra LLM as verbatim-checked proposals with origin `llm-agent`. Place roles stay distinct (depicted, creation, current, unassigned), and each place records its granularity.
- Outputs: `pipeline/` modules and runner, the producer register `schema/producers.py`, statements in `data/spacetime/`, the fixture `tests/fixtures/pipeline/graph-sample.jsonl` (about 50 Graz Museum records) as early as possible, tests in `tests/pipeline/`.
- Constraints: the LLM client reads `DHINFRA_BASE_URL` and `DHINFRA_API_KEY` from the environment and never prints or writes them; without them it runs in a dry mode that writes the planned requests. Temperature 0, a seed, several records per request, compact field JSON, frozen cache keyed by record id, `contentHash` and prompt hash. Measure tokens per record on about a thousand records before any large run.
- Verification: pytest on shapes, verbatim rejection, unregistered producer rejection, coordinate without authority origin rejected; a fresh-context subagent checks a sample of placements against the records.
- Next action: build time normalisation and institution place statements on the Graz Museum slice.

### Report

```
Lane ID: spacetime, Place and Time
State: DONE
Result: pipeline/ (normalise, timespan, reconcile, extract dry mode, build, run) and the closed producer register schema/producers.py run end to end on the Graz Museum slice: all 315 records with a time span (dateMin/dateMax) and at least one institution place statement; 14 places reconciled to GND, 5 with authority coordinates (Graz, three districts, Domkirche); fixture tests/fixtures/pipeline/graph-sample.jsonl with 50 records and their places delivered to network and cube.
Evidence: commits 8f3994c, d3e5683; python -m pytest tests/pipeline -q (69 passed); python -m pipeline.run --source graz-museum --stage all --dry-run --offline gives byte-identical graph twice; data/spacetime/summary-graz-museum.json; dry-mode extract plans 32 requests, about 360 payload characters per record (chars/4 proxy, not a measurement).
Verification: geprüft by a fresh-context subagent, 2026-11-30: all 50 fixture records and 79 statements checked against the raw records, all 5 coordinates against frozen GND/Wikidata, trust probes; its defects (validator gaps, district granularity, model missing in the extract cache key, exception text) fixed in d3e5683 and re-checked by the same subagent.
Deviation: output under data/spacetime/ instead of data/graph/ (moves to data/graph/<sample>/ in SPACETIME-02); 93 subject places without GND link (mostly Graz streets) are not yet placed; rivers get no point coordinate (Wikidata point of the Mur lies in Salzburg).
Next action: SPACETIME-02, sample reader and stages 1 to 4 on S1.
Attention: läuft, the remaining work is in SPACETIME-02.
Blocker: none
Proposal: kp:retrieved on records; shape for kp:collection nodes; kp:producer on statements and sameAs so the confirming rule is visible; institution URNs allowed in schema:sameAs; kp:begin in astronomical year numbering; an attribution field for CC BY previews; kp:publicationPlace for providers that use spatial as publication place (Wienbibliothek).
```

## NETWORK-01

- Operator: `network`, Relations and Knowledge Layer
- Zweck: You see which connections between objects the data really carry, and the objects are linked into a network you can explore, with every link showing where it comes from.
- Abnahme: inhaltlich for `knowledge/relations.md`, Freigabe for the code
- Inputs: `knowledge/data.md`, `knowledge/data-model.md`, the harvests, the statements and fixture of `spacetime`, the templates in `templates/`.
- Goal: an analysis of the relation types the records support, from shared place, person, institution, period and theme to explicit references between records, with how often each occurs and how reliable it is; a model of these relations as statements with origin; code that builds the network; the knowledge layer instantiated from the templates under `vault/` with entity notes for places, persons, periods, themes and collections.
- Outputs: `knowledge/relations.md`, `network/`, `vault/`, results in `data/network/`, tests in `tests/network/`.
- Verification: relation counts reproducible by script; a fresh-context subagent checks a sample of relations against the records.
- Next action: survey candidate relations on the Graz Museum slice and the OPEN search documents.

### Report

```
Lane ID: network, Relations and Knowledge Layer (NETWORK-01)
State: DONE
Result: knowledge/relations.md lists the candidate relation types with frequency, reliability and Metadata Record Graph
  measures on S0 to S3. Creator is the only relation that links collections in volume (401 cross-provider components on
  S3, GND URIs unify name forms); isPartOf stays inside a provider; relation/isRelatedTo/isReferencedBy point only to
  external resources; cross-provider subjects are generic (Mann, Frau, Pferd); place labels bridge at city and country
  level and are often publication places. The Wienbibliothek letters give a sender-addressee network (about 31,500
  directed person pairs). network/build.py emits kp:Relation nodes, groups, hubs and correspondence under a closed
  rule register for the harvest and for S0 to S2 (data/network/<sample>/); vault/ holds conventions adapted from both
  templates and generated entity notes for places, persons, themes, periods and collections (generated notes unversioned).
Evidence: commits 1369c07, 603b062, 1e6f2fc, ffe37c3 and the report commit; network/survey.py, network/record_graph.py,
  network/build.py, network/build_vault.py; data/network/survey.json, record_graph_S0..S3.json, S0..S2/summary.json;
  network/figures/record_graph_S3_degree.png; python -m pytest tests/network -q (13 passed); ruff check and format clean.
Verification: geprüft by a fresh-context subagent on 2026-11-30: 60 S2 and 20 harvest relations and 15 correspondence
  edges traced to the raw records, all 23,071 S2 statements against their source fields, raw creator and place graphs on
  S1 re-implemented with identical counts, 10 vault notes against records and summaries, templates unchanged. Its two
  defects (missing retrieval date in sample builds, ambiguous partOf hub keys) and one wrong count in relations.md were
  fixed before commit.
Deviation: relation types and fields follow the Relation section added on 2026-11-30, not the original statement-only
  contract; the vault was built from the harvest and the samples, since the merged graph does not exist yet; keys of 11 to
  50 records become group nodes instead of pairs to keep relations.jsonl within a few hundred MB.
Next action: none for NETWORK-01; continued as NETWORK-02.
Attention: reden, the human operator chooses the relation set from knowledge/relations.md, and the proposals below need
  the coordinator's decision.
Blocker: none
Proposal: (1) kp:evidence with the statement ids on kp:Relation; (2) candidate types kp:sameCollectingEvent and
  kp:sameDigitalObject; (3) kp:correspondence as a person-person edge with kp:letters and a list of letter records as
  basis; (4) a kp:RecordGroup node (relationType, basis, size, rule) for kp:group/...; (5) statement sourceField values
  dateMin/dateMax, created, date, isPartOf; (6) a record field kp:retrieved; (7) isShownBy and raw dateMin on the record
  so --graph mode can derive sameDigitalObject and sameCollectingEvent; (8) predicates for contributor and publisher
  roles; (9) kp:rule on statements typed by a rule (graz-place-subject, decade-bin, letter-subject-person).
```

## CUBE-01

- Operator: `cube`, Space-Time Cube
- Zweck: You can explore the objects on a good map with time rising above it, open any point to its record, and see whether its place came from the institution, an authority file or an LLM.
- Abnahme: inhaltlich
- Inputs: `knowledge/data-model.md`, `knowledge/architecture.md`, the fixture and outputs of `spacetime` and `network`, the cube of `chpollin/regesta-assertive-edition` (clone it read-only with `gh repo clone chpollin/regesta-assertive-edition` into your scratchpad; code MIT).
- Goal: a static web application under `site/` that ports the regesta cube (projection, camera, facets in the URL, design tokens) and draws build-time aggregates of place and time bins instead of one SVG element per record, opens a bin to its records, shows network relations of a selected record, and offers a view of only the LLM-placed points. Follow the skill `web-style`; no runtime CDN, vendored libraries only.
- Outputs: `site/`, the export builder for `site/data/`, tests in `tests/site/`.
- Verification: the cube renders the fixture in a browser; a fresh-context subagent walks through opening a point and checks the record link and origin display.
- Next action: clone the regesta cube, read its `knowledge/design.md` and `js/itinerary.js`, and render the fixture or a stub of it.

### Report

```
Lane ID: CUBE-01, cube, Space-Time Cube
State: RUN
Result: The site under site/ renders the Graz Museum stub (315 real records, 8 places, Wikidata coordinates) on a canvas cube with Central Europe floor window and zoom, bins or single records, origin and role facets, time band, place search, Orte list as text equivalent, records panel with placement, verbatim, span and links to Kulturpool and the institution, all state in the URL. The export builder writes site/data/ from graph JSONL (stub until spacetime's graph exists; accepts --graph data/graph/<sample>). Paused for CUBE-02.
Evidence: commits b20b0bd, b3c831c, 65049f7, 778d26f; site/DESIGN.md; tests/site/test_build_site_data.py (9 passed); tests/site/fixtures/graph-stub.jsonl and wikidata-coords.json; density check at 1280 and 360 px within the work profile.
Verification: independent walk-through subagent 2026-11-30: all 315 records match the harvest in links, rights, preview, retrieval date; all 68 agent verbatims at their spans; coordinates equal the frozen Wikidata answer; pointer and keyboard opening, Escape, URL restore, LLM-only filter pass. Its main defect (a finer LLM proposal hid the institution's place) is fixed in 778d26f. Fresh-reader test passed on the core reading.
Deviation: the LLM statements of the stub are a string-match stand-in, run kp:run/stub-string-match, marked in the stub tag; network relations not shown (no relations yet); interface plan presented and built without a separate approval stop, for hackathon speed.
Next action: after the operator's CUBE-02 decision, apply the chosen design to site/ and switch the builder to data/graph/<sample>/.
Attention: Richtung, the placement rule (finest place vs most trusted place) decides whether an LLM proposal can move a record; recommendation in site/DESIGN.md.
Blocker: none
Proposal: kp:retrieved on Record (CLAUDE.md requires the retrieval date; data-model has no field); an attribution field for CC BY / CC BY-SA previews.
```

## SPACETIME-02

- Operator: `spacetime`, Place and Time
- Zweck: The enrichment runs as one clean pipeline over growing samples, and you can see how much each step adds before the LLM is used.
- Abnahme: Freigabe
- Inputs: `knowledge/pipeline.md`, `knowledge/data-model.md`, `data/samples/S0…S3` (export form, built by `scripts/sample.py`), the findings of DATA-01 in `knowledge/data.md`, the overview in `data/overview/summary.json`.
- Goal: readers in `pipeline/normalise.py` for the sample files (S0 as alias `graz-museum`); stage 2 `pipeline/places.py` that deduplicates all place values (all values, not only the first), flags placeholders (`o.O.`, `unbekannt`, `[S.l.]`, bracketed forms) and classifies granularity; stage 3 time spans with EDTF form, original string and rule id; stage 4 reconciliation of cleaned labels with frozen lookups; stage 5 first as a deterministic gazetteer match in title and description, the LLM in dry mode; stage 7 merge of records, entities, runs and the relations of `network` into `data/graph/<sample>/`, with the validation rules of `knowledge/pipeline.md`.
- Measurement: a report per stage and sample with the share of records that gain a place or a time span at that step, per provider and by origin. The share found by the gazetteer step in records without a structured place estimates what the LLM step can still add.
- Verification: pytest per stage; a fresh-context subagent checks a sample of cleaned labels, time spans and gazetteer matches against the records.
- Added 2026-11-30 (approved by the human operator): carry over the existing coordinates of Freud Museum (GeoNames), Mahler, Franziskanerkloster and ACDH (ARCHE); a reconciliation test on the most frequent labels covering about 90 % of place values against GeoNames, Wikidata and lobid-GND, measuring hit rate, ambiguity and granularity of the match; ambiguous names (Baden, Neustadt …) and whether the provider's region decides them; gazetteer precision on a 100-record sample of titles and subjects; time normalisation with data's string classes, rerouting MAK dates from `coverage`, a separate time role for OÖ collecting dates; a fresh-context hand check of 100 time spans and 100 place assignments with error rate and error types. Report the error rates and what remains without a place after the rule stages, as the estimate of what the LLM step can add.
- Next action: add the sample reader and run stages 1 to 4 on S1.

### Report

```
Lane ID: spacetime, Place and Time (SPACETIME-02), interim report 2026-11-30 on request REPORT-NOW
State: RUN
Result: the pipeline reads the sample files (S0 as alias graz-museum) and runs stages 1 to 5 and 7 into data/spacetime/<sample>/ and data/graph/<sample>/ for S0, S1 and S2. S1: 924 records, 417 with a place (45 %), 374 with authority coordinates (40 %), 507 without place, 552 with a creation or collecting time span (60 %). S2: 7,892 records, 3,675 with a place (47 %), 3,224 with coordinates (41 %), 4,217 without place, 5,234 with a time span (66 %). Gain in place with coordinates per step on S2: institution URI 11.0 %, resolved label 24.0 %, gazetteer 5.9 %; the gazetteer places 9.2 % of the records without a structured place.
Evidence: data/spacetime/S0|S1|S2/report.md and report.json, data/graph/S0|S1|S2/; nothing of SPACETIME-02 is committed yet (last pipeline commit d3e5683 is SPACETIME-01).
Verification: claimed only. The S1 output on disk passes GRAPH-S1-FIX (previews and urls are strings, every statement has an @id and kp:producer, 3 run nodes); the S2 output on disk is older and still has 913 preview objects, 1,822 url objects, no kp:producer and no run nodes, so it must be rebuilt. No independent check yet; the hand check of 100 time spans and 100 places is planned after the build.
Deviation: none against the contract so far; additional fields are listed below as proposals.
Next action: the building subagent finishes the extension items (coordinate carry-over for Freud, Mahler, Franziskanerkloster and ACDH; time classes; MAK dates from coverage; OÖ collecting role; gazetteer sample), rebuilds S2 and runs the tests; a separate subagent runs the reconciliation test of frequent labels and ambiguous names (pipeline/recontest.py).
Attention: reden, the role table needs a decision (below).
Blocker: none
Proposal: kp:placedBy on Record (the statement that positions the record); kp:edtf, kp:original, kp:rule and kp:timeRole (collecting) on kp:timeSpan; kp:institutionGeo for institution coordinates without an authority link.
```

## NETWORK-02

- Operator: `network`, Relations and Knowledge Layer
- Zweck: You see, with numbers, which kinds of connection really link objects across collections, and the chosen ones flow into the shared JSON-LD graph.
- Abnahme: inhaltlich for the measurements in `knowledge/relations.md`, Freigabe for the code
- Inputs: `knowledge/pipeline.md`, `knowledge/data-model.md` (section Relation, added 2026-11-30), `data/samples/`, the records and entities of `spacetime` once `data/graph/<sample>/` exists.
- Goal: Metadata Record Graph measures (Phillips et al. 2019) per candidate relation type on S1 and S2 (unconnected nodes, density, degree distribution, largest component, components spanning providers, after excluding generic values and placeholders); relations written as `kp:Relation` nodes to `data/network/<sample>/relations.jsonl` for the merge in stage 7; the vault built from the merged graph.
- Verification: measures reproducible by script; a fresh-context subagent checks a sample of relations against the records.
- Next action: read the samples in export form and compute the measures on S1.

### Report

```
Lane ID: network, Relations and Knowledge Layer (NETWORK-02)
State: RUN
Result: every candidate relation type is measured as a Metadata Record Graph on S2 and S3, with place measures split by
  role (kp:place, kp:publicationPlace), one table per type, one real example each and a recommendation in
  knowledge/relations.md section "Measures per relation type". Separating publication places cuts cross-provider place
  components from 215 to 56 and shared place values from 503 to 118. Recommended for the graph: sameCreator (GND URI
  across providers), correspondence (person-person), samePlace for role kp:place below country level, partOf as group
  membership, sameCollectingEvent; sameSubject within providers only; not samePeriod, references, sameDigitalObject.
  kp:Relation nodes for S0 to S2 in data/network/<sample>/relations.jsonl, place relations joined only within one role.
Evidence: commits 1e6f2fc, ffe37c3, 359bf22, 4206193; network/record_graph.py, network/build.py; data/network/
  record_graph_S0..S3.json (unversioned); pytest tests/network 14 passed; ruff clean.
Verification: geprüft by fresh-context subagents on 2026-11-30: the NETWORK-01 state, then the per-type measures (all 34
  table rows against the JSON, S2 types re-implemented with identical results, S3 place graphs by role recomputed by
  streaming all records within 2 to 3 records, all 18 example records traced). One wrong sentence on sameDigitalObject
  was corrected before commit.
Deviation: none
Next action: build relations and the vault from data/graph/<sample>/ once spacetime's stage 7 delivers it.
Attention: reden, the human operator decides the relation set from the recommendation.
Blocker: data/graph/<sample>/ does not exist yet
Proposal: kp:placeRole on kp:samePlace relations; open NETWORK-01 proposals 2 to 9 stand.
```

## CUBE-02

- Operator: `cube`, Space-Time Cube
- Zweck: Before features are built, you decide on a very good design: you see the structure, colours and type of the interface as images and choose.
- Abnahme: inhaltlich
- Direct assignment of the human operator, 2026-11-30: build a first prototype with test data and rethink design, UI and UX; a very good design comes first, without text, only structures, colours and fonts.
- Inputs: `site/DESIGN.md`, the regesta design tokens and `knowledge/design.md` of `chpollin/regesta-assertive-edition`, the findings of REGESTA-01 as they arrive, `data/overview/` (what the data contain: about 29 % of records with place and date, 54 % date only, 15 % neither; Central Europe map), the stub graph.
- Goal: two or three design variants of the whole screen as a text-free prototype: layout zones (map and cube, time axis, histogram with an undated bin, the view of records without place, detail panel, filters), colour system including the encoding of origin (institution, authority, LLM), type scale and fonts, line and mark styles. Text is replaced by neutral bars or blocks. Each variant renders the test data so that density and colour can be judged.
- Outputs: the variants under `site/prototype/`, a screenshot of each variant at desktop and phone width in `data/site/design/`, the design decisions and open questions in `site/DESIGN.md`.
- Verification: rendered in a browser; contrast of colour pairs checked; a fresh-context subagent compares the variants against the web-style rules.
- Next action: pause feature work on CUBE-01, build the first variant on the stub, send screenshots.

### Report

```
Lane ID: CUBE-02, cube, Space-Time Cube
State: DONE
Result: Three text-free variants of the whole screen under site/prototype/ (A cube with time wall, B map and time band, C confirmed or proposed), each rendering the Graz stub on map or cube and all 770,175 OPEN records in the time and without-place views, with origin encodings, type and fonts; screenshots at desktop, desktop with detail and phone in data/site/design/.
Evidence: commit 46db0a6 and the following DESIGN commit; data/site/design/*.png and contrast.md; site/prototype/aggregate_open.py → data/site/prototype/open-agg.json.
Verification: rendered with Playwright, no console errors, no horizontal overflow, no visible text outside the specimen; contrast: all text ≥ 4.5:1 and marks ≥ 3:1; independent web-style review subagent recommends B with C's composition bar and hollow proposal ring.
Deviation: site/DESIGN.md records decisions instead of a separate design document; the map shows only the Graz stub while the time views show the national holding.
Next action: the human operator chooses the leading variant and answers the four open questions in site/DESIGN.md.
Attention: Richtung, the design choice is the operator's.
Blocker: none
Proposal: none
```

## REGESTA-01

- Operator: `regesta`, Cube Reference Analysis
- Zweck: You know exactly how your existing space-time cube is built, and what to keep, change and improve before it carries 770,000 records.
- Abnahme: inhaltlich
- Inputs: `chpollin/regesta-assertive-edition` (clone read-only into the scratchpad with `gh repo clone`; code MIT), its `knowledge/` folder, `index.html`, `js/`, `css/`, the build scripts, `knowledge/design.md`, `knowledge/architecture.md`, `ui-feedback.md`; this repository's `knowledge/architecture.md`, `knowledge/data-model.md`, `knowledge/pipeline.md`, `site/DESIGN.md`.
- Goal: a reference analysis of technology and architecture: stack, module structure, data contract, projection and camera, rendering, interaction, filters and selection, provenance display, design system, accessibility, build and deploy; measured limits (render a synthetic dataset of growing size and time frames and hit-testing); what to adopt as is, what to adapt, what to replace, with concrete options for scale (aggregation, canvas or WebGL instancing, spatial index, typed arrays, level of detail) and for improvements the operator's feedback in `ui-feedback.md` names.
- Outputs: `knowledge/cube-reference.md` in this repository; measurement scripts and results under `reference/cube/`.
- Constraints: read-only towards the regesta repository; write only `knowledge/cube-reference.md`, `reference/cube/`, your board row and your report block.
- Verification: every claim about the regesta code cites file and function; measurements reproducible by the script; a fresh-context subagent checks a sample of claims against the code.
- Next action: clone the repository and read its knowledge folder and `js/itinerary.js`.

### Report

```
Lane ID: regesta, Cube Reference Analysis
State: DONE
Result: knowledge/cube-reference.md analyses the regesta cube with an adopt/adapt/replace table, scale options and the operator's ui-feedback points; reference/cube/ holds a seeded synthetic benchmark. Follow-up REGESTA-01-FOLLOWUP: dated addendum with frame intervals from a visible window. WebGL shows every record as an individual point at full scale, holding the 30 fps cap at 223,000 and 770,000 points (p95 33.6 and 33.5 ms, JS under 0.2 ms per frame); Canvas reaches about 5 fps at 223,000, SVG about 15 fps already at 10,000.
Evidence: knowledge/cube-reference.md (Measured limits, Addendum 2026-11-30); reference/cube/results/node-2026-11-30.json, browser-2026-11-30.json, browser-2026-11-30-visible.json; regesta at 0e9e2cf.
Verification: 30 code claims checked by a fresh-context subagent (corrected where imprecise); benchmark numbers cross-read against the result JSON in this session; frame intervals measured in a visible, focused Chrome window.
Deviation: the laptop ran on battery at 5 % charge and the frame rate was capped at 30 fps for every renderer, so the uncapped WebGL rate is not measured; Claude in Chrome was not connected, so a separate Chrome window with its own profile was used.
Next action: rerun reference/cube/bench.html?suite=1 on mains power in a visible window for the uncapped rate.
Attention: Richtung, point mode at full scale is feasible only with WebGL plus grid or id-buffer picking; bins on canvas stay within budget up to about 20,000 marks.
Blocker: none
Proposal: architecture.md (Scale) says the regesta cube suits about ten thousand points; the visible run gives 15 fps at 10,000 and 60 fps at 2,000, so the sentence should say a few thousand. Orchestrator's file, not changed.
```

## DATA-03

- Operator: `data`, Data and API
- Zweck: You can decide how dates and places are normalised, because you see with numbers and examples where the fields conflict, what roles they carry and where better values sit in the text.
- Abnahme: inhaltlich
- Inputs: `data/samples/S1…S3`, `knowledge/data.md`, `knowledge/plan.md`, `knowledge/examples/ten-records.jsonl`.
- Goal: (1) date-field conflicts: per provider, how often `created`, `date`, `temporal` and `issued` disagree in one record, with examples; (2) roles inside date strings (Akademie prefixes such as "Entwurf"/"Aufnahme"/"Drucklegung", Albertina sketchbooks and similar), with counts and a proposal of time roles; (3) dates in the description that are finer than the date field, per provider; (4) place-label cleaning: prefixes that carry a role, cataloguer brackets, comma hierarchies, historical names, language variants, with counts and examples; (5) records without a place field that name a place in title or subject, per provider.
- Report: per item a small table with numbers and three to five real examples, plus a one-sentence recommendation for the pipeline, in `knowledge/data.md` (sections Time and Place); in the chat report the three findings that need a decision of the human operator.
- Verification: every figure reproducible by a script in `analysis/`; a fresh-context subagent re-runs one script and checks a sample of the classifications.
- Next action: finish DATA-01's report, then start with item 1 on S2.

### Report

Not started.
