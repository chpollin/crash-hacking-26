# Backend curate review (fresh context, read-only)

Scope: knowledge/data.md, api.md, pipeline.md, relations.md, case-catalogue.md, reconciliation.md, benchmark.md; pipeline/*.py, network/*.py, analysis/*.py, schema/producers.py. No repository file was changed.

Concurrency note: during the review another agent was editing knowledge/data.md, case-catalogue.md and reconciliation.md (uncommitted diffs). Findings were re-checked against the current state; issues that agent already fixed (case-catalogue "checked by hand", "the new rule:...", a personal name from Stift Heiligenkreuz) are dropped. Line numbers in those three files may shift; sections are named.

## Baseline

- `python -m pytest -q` (system Python 3.11; the .venv has no pytest): 501 passed, 1 failed, 1 error, both in tests/pipeline/test_llm_bench.py (`tests/fixtures/benchmark/runs/sample.jsonl` missing). This belongs to the LLM work in progress (may be superseded).
- `python -m ruff check .`: 8 findings, all autofixable: I001 analysis/case_catalogue.py:81, and RUF100 unused `# noqa: E402` in tests/data/test_case_catalogue.py:16, test_eda.py:14, test_figures.py:13, test_profiles.py:17/18, test_time_place_detail.py:12, test_undated.py:12. There is no root ruff config; only analysis/ruff.toml selects a broad rule set, so pipeline/ and network/ are linted with ruff's defaults. `ruff format --check`: 31 files would be reformatted (not required by CLAUDE.md).
- All relative links and #anchors in the seven docs resolve (scripted check, rerun after the concurrent edits).

## Part B, code (ranked by value)

### 1. Concatenated rights statements are read three ways; the pipeline does not apply "most restrictive part decides" (latent correctness bug)
- Where: pipeline/normalise.py:158 `rights_name`, :224 `preview_allowed`, :173 `_attribution`; analysis/eda.py:479-503 `licence_class`; scripts/sample.py:53-59 `is_open` (orchestrator-owned).
- What: eda and sample.py split Akademie concatenations ("…zero/1.0/deed.dehttps%3A//…by/4.0…") and take the most restrictive part. normalise does not: `rights_name` returns "CC0" for any string containing "publicdomain/zero", `preview_allowed` uses `SHOWN_RIGHTS.search` (any shown part wins), and `_attribution` would write "CC0 (<concatenation>)" for the 21 CC0+CC BY records data.md counts as CC BY. data.md (intro/Terms) claims the pipeline reads image rights this way ("as the pipeline reads objectRightsUri … the most restrictive part deciding"), which the code does not do.
- Why it matters: under the "Material, all" decision those 21 records would carry `kp:objectRights` CC0 and a wrong licence in the attribution line; a CC0+InC concatenation would be shown.
- Fix: one shared `rights_parts(uri)` / `most_restrictive(uri)` in pipeline/values.py, used by normalise (name, shown, attribution) and eda (and offered to the orchestrator for sample.py). Keep `kp:objectRightsUri` verbatim.
- Risk: S1/S2 contain only CC0+CC0 concatenations (41 records in S2, checked in data/graph/S2), so name, preview and attribution stay identical; S1/S2 graphs byte-identical. Output changes only for records outside OPEN.

### 2. Origin strength order declared four times
- Where: pipeline/build.py:112 `PLACEMENT_ORIGIN` and :266 `ORIGIN_STRENGTH` (identical tuples in one file); network/build.py:157 `ORIGIN_RANK` (inverse dict); site/build_site_data.py:57 `STRENGTH` (frontend).
- Fix: `ORIGIN_STRENGTH = ("institution", "authority", "rule", "llm-agent")` in schema/producers.py beside `ORIGINS`; build.py and network/build.py import it (network: `key=ORIGIN_STRENGTH.index` with `max` instead of `min` over ORIGIN_RANK, or derive the dict). Tell frontend.
- Also delete the dead toggle `COORDINATE_IN_CHAIN = True` (build.py:263) and inline `"authority"` at :295; the decision is recorded in plan.md (Placement origin), so the flag is overengineering.
- Risk: none; byte-identical.

### 3. Map extent and great-circle distance duplicated in the reconciliation code
- Where: pipeline/reconcile.py:121 `EXTENT` duplicates pipeline/recontest.py:62; reconcile.py imports `in_extent` from recontest yet re-implements the box test inline at :505 (`_outside_extent`) and :788-790 (`_in_extent`). Haversine three times: reconcile.py:635 `km`, recontest.py:457 `distance_km` (rounded), extract.py:519 `_km`.
- Fix: import `EXTENT` from recontest; `_outside_extent` returns `not in_extent(point)`; `_in_extent(geo)` becomes `in_extent((geo["schema:latitude"], geo["schema:longitude"]))`. Move the unrounded `km` into recontest (reconcile already depends on it), define `distance_km = round(km(a, b), 2)`, and let extract call `km`. The float operations are identical (2*6371.0 and 6371.0*2 are both exact).
- Risk: none; byte-identical. reconciliation.md (Cascade, step 3) then names the constant's real home.

### 4. Canonical authority URI prefixes declared four times
- Where: pipeline/values.py:114-127 (`canonical_authority` hardcodes the three forms); pipeline/reconcile.py:117-119 and :214 `AUTHORITY_PREFIXES`; pipeline/build.py:269 `AUTHORITY_PREFIXES` (verbatim duplicate of reconcile's); schema/producers.py:231 `AUTHORITY_URI` regex. USER_AGENT is also declared three times (reconcile.py:116, recontest.py:61, iiif_probe.py:52).
- Fix: define `GND_PREFIX`, `GEONAMES_PREFIX`, `WIKIDATA_PREFIX`, `AUTHORITY_PREFIXES` once (schema/producers.py, since the docstring of canonical_authority already names producers as the owner of the canonical forms; build/reconcile/values import it). Build `AUTHORITY_URI` from them.
- Risk: none.

### 5. Stale "pending contract" comments and docstrings
All of these fields are now in knowledge/data-model.md, so the comments contradict the contract:
- pipeline/build.py:46-53 "Additions beyond the contract, all pending data-model proposals" (kp:iiif*, @type kp:Statement, time-span kp:edtf/kp:original/kp:producer/kp:qualifiers, sameAs kp:producer, sourceField currentLocation/coverage, kp:institutionGeo, run nodes, collection nodes); :236 "contract proposal" (kp:placedBy); :331 (kp:iiifImageApi); :343 (kp:dateGap).
- pipeline/reconcile.py:804 "(contract proposal)" for sameAs kp:producer.
- schema/producers.py:209-210 currentLocation/coverage "additions beyond the contract (pending data-model proposal)".
- schema/producers.py:9 "Only a registered rule or a person confirms" contradicts :31-34 and data-model (only an adopted rule, ADOPTED_RULES empty). Should read "Only a rule the human operator has adopted (ADOPTED_RULES) or a person confirms".
- network/build.py:23 kp:evidence "(proposed addition)"; :172-174 RECOMMENDED "until the human operator confirms it" (the relation set was adopted 2026-11-30, plan.md); :17 and :1005 "spacetime operator" / "proposal to spacetime" (roles are backend/frontend now); :102 DATE_FIELDS "order of knowledge/pipeline.md 'Time spans'" (no such section).
- network/build_vault.py:5-7 garbled docstring "and the figure index / the data operator's figure index knowledge/figures/index.json" and :38 "data operator".
- pipeline/measure.py:1 "(SPACETIME-02)" old lane id.
- Fix: rewrite the comments. Risk: none.

### 6. Stale figure note propagates into a durable file
- analysis/figures.py:862: note of 08-place-sources says the weakest-origin rule is something "the human operator is still deciding" (decided: plan.md, Placement origin) and cites "69 % precision" (that is the analysis gazetteer of data.md, not the pipeline rule). It is copied into knowledge/figures/index.json (verified).
- Fix: correct the note and regenerate index.json. Risk: no graph change; index.json text changes.

### 7. network/build.py cannot read S3 or the graz-museum alias
- network/build.py:1491-1496 resolves `--source S` as `data/samples/<S>.jsonl`, and `export_to_records` (:882) opens that one file. S3 is a directory of `*.jsonl.gz` (data/samples/S3/), so the merged mode for S3 stops with "missing"; pipeline.md says `--source` names follow the samples with the graz-museum alias.
- Fix: route through `pipeline.normalise.canonical_sample` and `read_sample` / `sample_files` (one sample reader). Merged mode also loads all graph records into a dict (:1008), against data-model › Storage ("never over all records in memory"); note it for STORE-01.
- Risk: S1/S2 read the same file in the same order; byte-identical (read_sample skips blank lines, which the samples do not contain).

### 8. Publication-place providers declared twice, one copy stale
- network/build.py:94 `PUBLICATION_PLACE_PROVIDERS = {"wienbibliothek-im-rathaus"}` duplicates pipeline/roles.py:44 `SPATIAL_PUBLICATION`, which also has franziskanerkloster-graz (plan.md, Place roles). `LETTER_PROVIDERS` (:91) is a separate concept and stays.
- Fix: `PUBLICATION_PLACE_PROVIDERS = frozenset(roles.SPATIAL_PUBLICATION)`.
- Risk: merged mode drops export place statements (GRAPH_GAP_PREDICATES, :963), so relations and the S1/S2 graphs stay byte-identical; only the adapter counter `publication-place-provider` in data/network/<S>/summary.json changes.

### 9. Interim adapters of network/build.py are now overengineering (decision needed)
- `harvest_to_records` and its helpers (:400-668, about 270 lines: `_graz_record`, `_search_record*`, `_search_period`, `_search_links`) and the export-only mode run only in tests/network/test_build.py and produce the root-level files in data/network/ (records.jsonl, relations.jsonl …). pipeline.md runs only the merged mode. build_vault.py:36 still defaults `--network` to `data/network`, the harvest output, not a sample.
- Fix (needs the orchestrator's go, since relations.md measures came from these paths): delete the harvest mode, keep export mode only as the merged mode's sample reader, default build_vault to an explicit `--network`.
- Risk: no graph change.

### 10. Rule register: dead and unemitted entries, unregistered rule-style ids
- pipeline/timespan.py:178 `QUALIFIER_RULES` is never used; its ids are already in producers.TIME_RULES, and timespan.RULE_RANK repeats the rest. Fix: delete QUALIFIER_RULES and add a test asserting `set(RULE_RANK) <= set(TIME_RULES)`. Risk: none.
- Every `rule:` literal in pipeline/, network/, site/, scripts/ is registered (scripted check). Registered but never emitted: `rule:label-granularity`, `rule:gnd-type-granularity`, `rule:geonames-feature-granularity`, `rule:wikidata-class-granularity` (named in reconcile.py:68-70 docstrings only; no node records who set `kp:granularity`). Either record the granularity producer (graph change, needs a data-model entry) or mark them in producers.py as documentation names. Flag only.
- analysis/case_catalogue.py:182, :453, :461 and case-catalogue.md (Classes table) use producer-style ids `rule:identifier-not-place`, `rule:holding-institution`, `rule:institution-authority` that are not in the register (the curator now flags the first one in the doc, not the other two). Fix: rename the catalogue classes to a non-producer prefix (for example `class:`) or register them through the orchestrator. Risk: analysis outputs and knowledge/figures/case-catalogue.csv change; no graph change.
- Test-only names in production modules: pipeline/build.py:766 `_summary` (used only by tests/pipeline/test_reconcile.py:492); analysis/profile_fields.py:54 `EPOCH_FIELDS` unused; analysis/eda.py:1087 `--no-plots` is an "ignored" flag still passed in data.md › Reproducing the figures. Delete flag and doc mention. Risk: none.

### 11. Duplicated small helpers
- JSONL readers: network/build_vault.py:135 `_read_jsonl` and network/check_relations.py:27 `_jsonl` duplicate pipeline/_common.py:62 `read_jsonl` (check_relations' is identical). Import from _common (network/build.py already imports schema via sys.path). Risk: none.
- `as_list` three times: pipeline/values.py:34, network/build.py:669 `_as_list`, network/record_graph.py:203 `_as_list`. Import values.as_list. Risk: none.
- network/build.py:1095 `_write_jsonl` writes compact separators and non-atomically, unlike _common.write_jsonl. Do not merge without a `separators` option: the network files would change bytes (the graph would not, since stage 7 re-serialises relations with _common.write_jsonl, build.py:588).
- network/build.py:223 `slugify` differs from _common.slugify (no umlaut expansion, "x" fallback). Merging would change entity ids in relations and therefore the graph. Keep, and name the difference in a comment.
- network/build.py:743 `export_retrieved` reads the HTTP `Date` header, _common.export_date the `Last-Modified` header (the documented kp:retrieved). Only the interim adapters use the former; merged records take kp:retrieved from the graph. Route to export_date if the adapters stay.
- Three rate-limited cached HTTP Fetchers (recontest.py:277, reconcile.py:342, iiif_probe.py:70). Consolidating needs identical cache keys and layouts, or a rerun would hit the network; medium effort, no graph effect. Low priority.
- `records-*.jsonld` globbed directly in pipeline/build.py:784 and network/check_relations.py:37; a `graph_shards(graph)` helper in _common would make STORE-01 a one-place change.

### 12. CLI consistency
- pipeline uses `python -m pipeline.run` with REPO-anchored paths; network/ is not a package, imports siblings through sys.path (network/build.py:59-79) and uses cwd-relative paths (`Path("data/network")`), so it only works from the repo root.
- Exit codes: pipeline.run, network/build.py and check_relations.py return 1 on errors; pipeline/iiif_probe.py:558, pipeline/recontest.py:1080, network/record_graph.py:472 and network/survey.py:345 always exit 0 even with HTTP errors.
- record_graph takes positional stages, analysis scripts `--stage/--name`, network `--source/--graph/--out`. The commands in pipeline.md › Running and data.md › Reproducing the figures match the argparse definitions (checked).
- pipeline/extract.py, llm_bench.py, dhinfra.py (may be superseded): pipeline/dhinfra.py:27 `KEYS` and pipeline/llm_bench.py:75 `PRIMARY_TIME_ROLES` are unused; extract.py:519 `_km` see item 3; pipeline/build.py imports `ROLE_PREDICATE` from extract, so build depends on the module under edit.

### 13. Acknowledgement
- network/build_vault.py:54/492 writes only the DHinfra sentence into vault/HOME.md, without the cluster paper citation CLAUDE.md requires for published data; pipeline/build.py:758-761 `summary.json` attribution names Kulturpool and authorities but neither DHinfra nor the paper. The sentence is also duplicated in site/build_site_data.py:29. Fix: one constant (with the citation) imported by build_vault and build. Risk: summary.json and HOME.md text change; graph shards unchanged.

## Part A, knowledge docs (ranked by value)

### A1. Contradictions with code
- reconciliation.md › Cascade step 1 and case-catalogue.md › Classes (`rule:institution-authority`): "A GND, GeoNames, Wikidata or ARCHE URI the institution delivers is adopted". The code adopts only GND, GeoNames and Wikidata (pipeline/values.py `canonical_authority`); an ARCHE entity's own id is not adopted, only the authority URIs in its sameAs. Reword.
- reconciliation.md › Cascade step 5, reason codes: the list omits codes the code emits: `text-state:still-ambiguous` (reconcile.py:1149), `<tier>:rejected-exact-name-passed-over` (:629-631 via :1122), `none` (recontest.py:606) and the resolution reason `gnd-type-not-place` (reconcile.py:1341). Either list them or say "for example".
- reconciliation.md › Cascade step 3: the extent "in `pipeline/reconcile.py`"; it is declared in both reconcile.py:121 and recontest.py:62 (code item 3).
- pipeline.md › Stages: the table lacks the `report` stage (`pipeline/measure.py`) that › Running calls (`--stage build,report`), and stage 2's output omits `mentions.jsonl`, which stages 5 and report read.
- data.md (intro / new Terms › Image class OPEN): "as the pipeline reads objectRightsUri … the most restrictive part deciding" is true of eda, not of the pipeline (code item 1).
- benchmark.md › Prompts P4 (may be superseded): reranker `qwen3-reranker-4b` appears in no code.
- benchmark.md › Run files (may be superseded): `tests/fixtures/benchmark/runs/` is "(planned)", but tests already expect it and fail.

### A2. One fact, one place
- Place-role decision restated in full: data.md › Fields read against their EDM meaning (para after the table) and › Place roles per provider (intro), relations.md › Relation set (para after the table) and › Effect of the publication place role. Owner: plan.md register (Place roles). Keep one sentence with the link.
- The 17 extra OPEN records of the v2 filter (Mahler Gesellschaft and UNESCO-Kommission, rights order): data.md › Rights and api.md › Facet counts on 2026-11-30. Owner: api.md (observed facets); data.md links.
- The five largest providers with counts: data.md › Holding overview and api.md › Facet counts. Owner: data.md; api.md links.
- "ADOPTED_RULES is empty / no rule confirms" restated in pipeline.md › Enrichment in detail (item 2), reconciliation.md › Cascade (after step 5), relations.md › Reliability, benchmark.md › Judged sample (may be superseded). Owner: data-model.md › Statement (plus plan.md principle 2); others link.
- Interim storage ("until STORE-01 … uncompressed shards of 10,000 records"): pipeline.md › Merge and validation and data-model.md › Storage. Owner: data-model.md.
- benchmark.md › Prompts, the paragraph after the table, restates data-model's kp:concerns placement rule (may be superseded). Owner: data-model.md.
- Term OPEN: INDEX.md › Terms defines it as "records whose digital object is Public Domain or CC0", which contradicts data.md's new Terms (OPEN by aggregation rights vs image class OPEN; the OÖ specimens are OPEN by aggregation but CC BY-NC by image). data.md now also carries its own Terms section, a function INDEX.md declares as its own. Owner of shared terms: INDEX.md (orchestrator); data.md keeps the definitions only if INDEX links them, and INDEX's OPEN entry needs correcting.
- relations.md › Relation set and › First survey both state the correspondence figure of about 29,600 pairs; minor.
- pipeline/run.py docstring repeats pipeline.md › Running; acceptable as usage text, but a change must touch both.

### A3. Changing quantities in durable prose
- relations.md › Relation set, para after the table: "On S2 the relation set holds 1,920 place relations … 1,877 … 30 … 13" (build output, no date or commit). › Reliability: "On S2, 102 of 194 concepts carry a GND link". › Open questions: "(109 on S2 in the relation set)". Make them qualitative with a pointer to `data/network/S2/summary.json`, or date them with the commit.
- The other figures (data.md snapshot header, case-catalogue run of 2026-11-30, reconciliation test 2026-11-30, api.md state of 2026-11-30, pipeline.md gazetteer review 2026-11-30) are dated and may stay.

### A4. Personal names of third parties in prose
- relations.md › Reliability: "two pairs (Schiele, Egon) join on a Getty ULAN URI"; › Excluded values: "The rule also removes Max Slevogt as creator … a real person whose share …". Replace by role ("an Austrian painter", "the painter whose works dominate that collection").
- relations.md › kp:sameCollectingEvent example `Aichinger I. | 2010-07`: a collector of 2010 specimens, plausibly a living private person; pick an example without a personal key or mask it (generated by network/record_graph.py; fix the example selection there).
- Doubtful case for the operator (quoted data values of historical public figures): relations.md examples `August Stauda`, `A. Pichler's Witwe & Sohn -> Frankl, Ludwig August`, `Alt, Rudolf von`, `Raffaello Santi`; case-catalogue.md "Girardi, Alexander", "Grönlandreise Rudolf Trebitsch und Gustav Stiasny 1906"; api.md "Bude, Leopold (Fotograf)".
- "Mahler" as shorthand for the Internationale Gustav Mahler Gesellschaft (data.md › Rights, Fields, Time, Place roles, Places in the EDM records; reconciliation.md › Open cases "Mahler 'Aldeburgh'") reads as a person; write "Mahler Gesellschaft".

## Not verified
- Whether the commit-pinned references (717a41c, c79dccd, fa2205f, b322859) all exist; 717a41c and its section "Measured contribution of the stages" were verified.
- Runtime behaviour of any proposed refactor; byte-identity claims rest on reading the code paths, not on a rebuild of S1/S2.
