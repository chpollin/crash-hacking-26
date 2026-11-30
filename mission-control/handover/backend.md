# BACKEND-01 handover (CLOSE-01, 2026-11-30)

This file records the state of the lane `backend` when the collaboration with the AI operators ended. The lane covered data, pipeline, reconciliation, relations, the knowledge layer and the LLM benchmark. The knowledge it produced stands once in the owner documents in `knowledge/`:

- [data.md](../../knowledge/data.md)
- [api.md](../../knowledge/api.md)
- [case-catalogue.md](../../knowledge/case-catalogue.md)
- [pipeline.md](../../knowledge/pipeline.md)
- [reconciliation.md](../../knowledge/reconciliation.md)
- [relations.md](../../knowledge/relations.md)
- [benchmark.md](../../knowledge/benchmark.md)

The decisions it implemented stand in [plan.md](../../knowledge/plan.md#decisions). This file holds what is done, what is uncommitted, what is open and the commits. As a snapshot it may carry figures.

## Commits of the lane

| Commit | Content |
|---|---|
| aedd622 | fix round 1: rule-made places and links as proposals, `kp:within`, role-based time spans, recontest |
| fa2205f | fix round 2: content-hash statement ids, rights gate, provider-region rule, relation register, streaming stage 7, German names |
| 0718471 | pipeline.md and relations.md to the decided state |
| 7298e87 | restored BACKEND-01 section |
| 8a5f526 | parallel hierarchies merged, wrong institution links doubted, verified IIIF services, relations on the shared rule register |
| c36a97c | case catalogue over every record, licence classes by image rights, distilled knowledge documents |
| d9e38ca | the orchestrator's review REVIEW-C36 applied to data.md, case-catalogue.md and reconciliation.md |

Nothing is pushed.

## Done and verified

S2 graph at 8a5f526 (`data/graph/S2`, 7,892 records):

- Placement:
  - 3,055 records are placed, 1,490 by authority, 1,254 by rule link and 311 by rule text.
  - 6 institution links are doubted.
- Places:
  - 1,140 places, 578 of them with coordinates.
  - 8 names belong to more than one real place.
- IIIF: Image API 2 for 1,200 records, Image API 3 for 365, a manifest only for 900, and 300 dropped (WIFAR).
- Relations:
  - sameSubject 6,976
  - sameCreator 2,723
  - samePlace 1,935
  - partOf 1,201
  - correspondence 204
  
  `check_relations` reports 0 failures.
- Status: no value is `confirmed`, and `ADOPTED_RULES` is empty.
- Every placed record carries `kp:placementLink`. Its origin, status and producer are read from the entry of the place entity's `schema:sameAs` whose `@id` equals the link. This resolves for all 3,055 records (checked 2026-11-30 for UI-REVIEW-01 item 5).

At 8a5f526, pytest had 496 tests green and ruff was clean, and the offline rerun was byte-identical. Every result had a fresh-context agentic review (an agent, not a person) before its commit; the estimates are in the owner documents.

## In the working tree, not committed

### LLM-01 on S1

The S1 run finished after the knowledge commit. The fresh-context review of 2026-11-30 (an agent, not a person) blocked the commit, so the work is still not committed.

The builder reported these results, which the review confirmed where noted:

- Requests: about 273 cluster requests for S1, against a budget of 600. The final run's log is `data/benchmark/requests-2026-11-30T155458+0000.jsonl`. The authority lookups for LLM labels made 292 requests, all cached.
- Checks the review reran:
  - pytest 506 passed, twice;
  - ruff clean;
  - the offline replay sends 0 requests and reproduces `runs/` byte-identically;
  - no key or base URL appears anywhere in the data, fixtures, code or documents;
  - the S1 and S2 stage-7 builds are byte-identical on rerun;
  - the S2 gate `LLM_SAMPLES = {"S1"}` holds.
- Prompt p12-v1 on the candidate pool of 680 S1 records:
  - Verbatim hit rate: deepseek 0.981 (P1) and 0.989 (P2); glm 0.988 and 0.995.
  - Model agreement as Jaccard: P1 0.777, P2 0.838.
  - Verdict shares for deepseek values judged by glm: P1 supported 0.614 and contradicted 0.313; P2 0.577 and 0.352.
- Stage 5 effect on S1:
  - placed records 355 → 403, 50 of them by an LLM place;
  - records with a time span 529 → 597;
  - 231 LLM place statements, 68 of them resolved through the GND cascade;
  - spot check: verbatim exact at the span 10/10 for places and 10/10 for times.
- glm-5.3-flash runs with `reasoning_effort: "low"` and five records per request, because it reasons despite the thinking switch.
- Contract change for the orchestrator: LLM time spans carry `kp:span` and `kp:run` (data-model.md › Record, time span). data-model.md:143 also still calls `sample.jsonl` the judged sample, although it is the candidate pool.

Review findings to fix before the commit:

1. BLOCKER: `pipeline/extract.py` `llm_times` and `pipeline/build.py` `with_llm_times`. The LLM re-adds creation dates that `rule:date-created-equals-temporal` deliberately reads as depicted time for WIFAR. 24 of the 68 LLM primary spans do this (e.g. record `9c3d6b1c…`, "1951"). Skip a record whose stage-3 creation reasons record that rule, or skip any LLM value whose verbatim an existing span quotes in any field. Add a test.
2. MAJOR: `pipeline/llm_bench.py` `judge_assignments`. The rule draw does not exclude claims both LLMs produced, so 24 of 60 judged rule values are judged by their own producers, against B1. This inflates the judge agreement and kappa in the benchmark.md results table. It also leaks into `add_precision_recall`. Drop those claims from the rule draw, then regenerate judgements, fixture and results table offline. This needs no new requests.
3. Minor:
   - Recall is structurally biased (`llm_bench.py` `add_precision_recall`). State the bias or leave recall null.
   - `dhinfra.py` `KEYS` is dead.
   - No test asserts the `LLM_SAMPLES` gate.
   - `measure.py` `llm_geo` counts person and provenance places.
   - Stale mentions of the removed dry path: CLAUDE.md › Keys (`DHINFRA_MODEL`, `DHINFRA_JSON_SCHEMA`, "runs dry"), architecture.md:42, testing.md:69 and `tests/fixtures/pipeline/README.md:17` (`--dry-run`). A run node with `llm:dhinfra` stands in `tests/fixtures/pipeline/graph-sample.jsonl:116`.
4. At commit: remove the "in the working tree, not committed" markers in benchmark.md and pipeline.md. Rerun the replay so `data/benchmark/judgements/` carries the translated verdict label.

- New files:
  - `pipeline/dhinfra.py`, a standard-library `.env` loader and cluster client. Since the orchestrator's decision in CLAUDE.md › Keys (2026-11-30) it is the one loader of the gitignored repo `.env`. The process environment takes precedence, and the other modules get the values through it.
  - `pipeline/llm_bench.py`, with the prompt `p12-v1`, cross-model judges with the prompt `judge-v1`, run, index and judgement files, and the request budget.
  - `tests/pipeline/test_dhinfra.py` and `tests/pipeline/test_llm_bench.py`.
  - `tests/fixtures/benchmark/sample.jsonl`, the candidate pool of 690 S1 records (526 KB).
- Changed for the stage-5 integration:
  - `pipeline/extract.py`, `build.py`, `measure.py` and `run.py`;
  - `schema/producers.py`;
  - `tests/pipeline/test_extract.py`, `test_producers.py` and `test_reconcile.py`.
- The knowledge documents describe this state, and pipeline.md (stage 5) and benchmark.md mark it as not committed.
- Cache at `data/benchmark/cache/<model>/`:
  - 690 frozen deepseek-v4.1-flash answers;
  - 533 glm-5.3-flash files, including the answers frozen before the glm setting `reasoning_effort: "low"`, which the code no longer reads.
- Run files: `data/benchmark/runs/`, `judgements/` and `index.json` hold the final S1 run. The committed small set is `tests/fixtures/benchmark/runs/`.
- To finish:
  1. Fix findings 1 and 2 above, and the minor ones as far as they are cheap.
  2. Run `python -m pipeline.llm_bench run --sample S1 --offline` and `python -m pipeline.llm_bench fixture`. Neither sends anything.
  3. Rebuild S1 per pipeline.md › Running and run pytest and ruff.
  4. Have a new fresh-context review check the fixes.
  5. Commit the code separately. Commit only LLM-01 hunks where the English translation of the repository also changed a file.
  6. Run `site/build_site_data.py` and tell frontend.

### Other files in the tree

The uncommitted `site/` and `tests/site/` changes belong to frontend.

## Open, not begun

### Curation round

The round is one commit. S1 and S2 stay byte-identical except for the named changes.

Named changes:

- `rule:gazetteer-text` span offsets are shifted (93efb5ee MAK: "n Dresd" at 173–180, with "Dresden" starting at 175; also 712786bc, 47bfd6fc, 0f8e0a27 and 761aa9ee). Fix the offsets and extend the verbatim check to rule values, so that stage 7 refuses a shifted span.
- Chained rights URIs: 41 S2 records, 13 of them placed (e.g. 332ed1f7 `.../zero/1.0/deed.dehttps%3A//...`). Split them in `pipeline/normalise.py` as `scripts/sample.py` does, and let stage 7 refuse chained URIs.
- Concatenated rights strings: `normalise.py` (`rights_name`, `preview_allowed`, `_attribution`) does not apply "the most restrictive part decides", while `analysis/eda.py` and `scripts/sample.py` do. Fix this with one helper in `pipeline/values.py`.
- Contract 3cf5562: emit `kp:edmType` (edm:type as delivered, case-normalised, or null) and `kp:dcType` (dc:type values verbatim) on every record, with a stage-7 check that `kp:edmType` is an EDM value or null. Then rebuild S2 and tell frontend, which needs the facet "Objektart".
- Acknowledgement: `vault/HOME.md` (`build_vault.py`) and the graph's `summary.json` lack the cluster-paper citation, and `summary.json` also lacks the DHinfra sentence.

Behaviour-preserving changes:

- One `ORIGIN_STRENGTH` in `schema/producers.py`. It is declared today in `pipeline/build.py` (`PLACEMENT_ORIGIN`, `ORIGIN_STRENGTH`), `network/build.py` (`ORIGIN_RANK`) and `site/build_site_data.py` (`STRENGTH`, which frontend owns).
- One map extent, one `in_extent` and one unrounded distance function. Today they are duplicated between `reconcile.py` and `recontest.py`, and the haversine formula also appears in `extract.py`.
- One set of authority URI prefixes and one `USER_AGENT` in `schema/producers.py`. They are declared today in `values.py`, `reconcile.py`, `build.py` and `producers.py`.
- Dead code to delete:
  - `COORDINATE_IN_CHAIN` (`build.py`);
  - `QUALIFIER_RULES` (`timespan.py`);
  - `_summary` (`build.py`, used only by a test);
  - the ignored `--no-plots` flag of `eda.py`.
- Stale "pending contract" comments in `build.py`, `reconcile.py` and `producers.py`. Specific stale comments:
  - The `reconcile.py` comment says "confirms" where the code emits a proposal (REVIEW-C36 R6).
  - `producers.py` says "registered rule" where an adopted rule is meant.
  - `network/build.py` has "spacetime operator", "proposed addition" and "until the human operator confirms".
  - `build_vault.py` has a garbled docstring.
  - `measure.py` names SPACETIME-02.
  - `analysis/figures.py` has a stale note on the weakest-origin rule, which is copied into `knowledge/figures/index.json`.
- `network/build.py --source` reads only `data/samples/<S>.jsonl`. Route it through `normalise.canonical_sample` so that S3 works.
- `network/build.py` `PUBLICATION_PLACE_PROVIDERS` lacks Franziskanerkloster Graz. Import the table from `roles.py`.
- Small duplicated helpers:
  - JSONL readers in `build_vault.py` and `check_relations.py`;
  - `as_list` three times;
  - three HTTP fetcher classes.
  
  Do not merge network's `_write_jsonl` or `slugify`, because that would change bytes and ids.
- CLI exit codes: `iiif_probe`, `recontest`, `record_graph` and `survey` exit 0 on HTTP errors.
- ruff: 8 autofixable findings, I001 in `analysis/case_catalogue.py` and RUF100 in `tests/data/`.

Documents, open after the CLOSE-01 knowledge pass:

- Duplicated facts:
  - The place-role decision is restated in data.md and relations.md; plan.md owns it.
  - The 17 extra OPEN records and the five largest providers stand in both data.md and api.md.
  - "ADOPTED_RULES is empty" appears in four documents; data-model.md owns it.
  - The interim-storage note stands in pipeline.md and data-model.md.
  - benchmark.md › Prompts copies the `kp:concerns` placement rule.
- The masked collector name in relations.md (example key `Aichinger I. | 2010-07`) is regenerated by `network/record_graph.py`. Change the script's example choice.
- The `--no-plots` mention in data.md goes together with the eda.py fix.

Decisions of the orchestrator for this round (2026-11-30):

- (a) Delete `harvest_to_records` and its helpers in `network/build.py`, and repoint the `--network` default of `build_vault.py` to the graph-based network. Tests that only exercised it move to the graph path or are dropped.
- (b) Drop the four unemitted granularity rules from the register: `rule:label-granularity`, `rule:gnd-type-granularity`, `rule:geonames-feature-granularity` and `rule:wikidata-class-granularity`. pipeline.md states the deterministic derivation of `kp:granularity`.
- (d) Quoted names in research-data values stay. Names in prose become roles.

### Next pipeline round

- Wien:
  - Wien has `kp:within` Österreich and no Land level, so at the "Land" level about 700 records merge into Österreich. Add the Land level.
  - Districts never stand on the region level beside the Länder (Bezirk Melk shows up there).
  - Wien exists twice in S2, as GND Wien and as GeoNames Vienna. Merge them through sameAs as in 8a5f526. Add a test that the eight known multi-entity names stay distinct while Wien becomes one place.
- Placement choice: in three cases (e.g. 078a85c2, Algeciras) a text place wins although the institution states the same place as `kp:depictedPlace` with a link. Prefer the institution statement when it resolves.
- Dates:
  - A rule for the Graz Museum: "2017" as creation date on 3 records whose description says "Die Aufnahme entstand im Jänner 1904".
  - New date rules: dotted ISO, xx/## sentinels, Roman numerals, period chains, "20. Jahrhundert 4. Viertel", bracketed equivalents.
  - The ÖNB adverbs block `field_span`. Discard the ÖNB value "Geschichte".
- Catalogue rules: `rule:holding-institution` (`currentLocation` names the holder and never places) and `rule:identifier-not-place` ([case-catalogue.md](../../knowledge/case-catalogue.md)).
- Place roles by collection type: find place for the Naturhistorisches Museum, event place for Konzerthaus and eSel, depicted place for views and photographs ([plan.md](../../knowledge/plan.md#places-and-time)).
- Re-probe the ÖGM manifests.
- Documents:
  - reconciliation.md and case-catalogue.md name ARCHE URIs as adopted, but `values.canonical_authority` takes only GND, GeoNames and Wikidata.
  - The reason-code list lacks `text-state:still-ambiguous`, `…:rejected-exact-name-passed-over`, `none` and `gnd-type-not-place`. Check these against the current documents.
- MQ Raum D: 750 values land in P1 because the catalogue's qualifier test reads "Raum" as an area. Decide whether to drop "Raum" from the qualifier list.

### RECON-01

- The cascade is complete in stage 4 as [reconciliation.md](../../knowledge/reconciliation.md#cascade) describes it.
- The report goes to `data/spacetime/recon/`, with the fields listed in reconciliation.md › Report.
- The Wikidata label search for labels GND leaves ambiguous moves into stage 4, through SPARQL with a P31 class filter.
- The GND–Wikidata comparison moves into stage 4.
- The rest of the labels get one reason each from the target list.
- Compound labels (READ-COOP, Künstlerhaus-Archiv) are split.

### STORE-01 and PROV-01, within REFACTOR-01

- A provenance store replaces the interim storage noted in [data-model.md](../../knowledge/data-model.md).
- PROV-01 records runs and plans as `prov:Activity` and `prov:Plan`, including LLM and judge runs.
- `network/build.py` merged mode holds the whole graph in memory, against data-model › Storage.

### BENCH-01 beyond S1

Ask the orchestrator before any request beyond S1.

- P3: the role of a place field. The role is open for 959,101 `spatial` values, the Freud Museum `coverage` places and the Graz Museum subjects.
- P4: choice among authority candidates. The candidates are:
  - the 82 GND/Wikidata disagreements of `data/spacetime/recontest/labels.jsonl`;
  - München, Weimar, Marburg/Maribor and Mödling;
  - the comma-joined labels;
  - the known errors of `rule:gnd-unqualified-name`.
  
  P4 is compared against the region rule and the candidate reranker `qwen3-reranker-4b`.
- P5: complex date strings.

## Commands

The run order stands once in [pipeline.md](../../knowledge/pipeline.md#running). The relations and vault rerun stands in the BACKEND-01 section of [lanes.md](../lanes.md#backend-01). The LLM benchmark is run with `python -m pipeline.llm_bench sample|run|fixture --sample S1 [--offline]`. Live calls need `DHINFRA_BASE_URL` and `DHINFRA_API_KEY` in the environment, set by the human operator.
