---
title: Pipeline
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-12
generated-with: Claude Code (Opus 5.5), backend operator; revised with Claude Fable 5.2
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Architecture template
  version: 0.4
  url: https://dhcraft.org/Promptotyping/templates/architecture.md
related: [data-model, reconciliation, benchmark, data, relations, architecture, testing]
---

# Pipeline

## Goal

One JSON-LD graph that brings together every Kulturpool record with its normalised time span, its places with coordinates, its persons, themes and collections, and the relations between records. Every statement in the graph carries its origin and status as defined in [data-model.md](data-model.md). The cube, the network views and the knowledge layer are all built from this graph and from nothing else.

## Working rules of the stages

The project principles stand in [plan.md](plan.md#principles). The stages add three rules of their own.

- One stage, one input, one output. Every stage reads files of the previous stage and writes its own, so it can be rerun alone and checked on its own output. Deterministic steps run before generative ones, and each report states the share its step contributes.
- Frozen external lookups. Authority lookups and LLM answers are cached with their input hash, so a rerun needs no network and gives identical output.
- Samples first. A stage runs on S0, S1 and S2 before S3 ([plan.md](plan.md#sample-stages)) and moves to the next sample when its tests pass and its report shows no unexplained loss.

## Stages

| # | Stage | Module | Input | Output | Owner |
|---|---|---|---|---|---|
| 0 | acquire and sample | `scripts/sample.py` | `data/raw/records_export_full.tar.gz` | `data/samples/S0…S3` | orchestrator |
| 1 | normalise | `pipeline/normalise.py` | a sample in export form, `data/spacetime/iiif/services.json` | `data/spacetime/<sample>/records.jsonl`: canonical records with institution statements; `kp:iiifService` kept only where the probe verified it, with `kp:iiifImageApi`, and `rule:iiif-manifest-service` where only the manifest's own service works | backend |
| 1a | probe IIIF | `pipeline/iiif_probe.py` | the delivered IIIF service and manifest of every shown image (`iiifDelivered` of stage 1) | `data/spacetime/iiif/services.json`: one entry per service URL pattern, verified by `info.json`, manifest and one derivative, answers frozen | backend |
| 2 | clean places | `pipeline/places.py` | distinct place labels of stage 1 | `data/spacetime/<sample>/places.jsonl`: label, cleaned form, placeholder flag, granularity guess; `mentions.jsonl`: per record each place value with its place key, role and verbatim label, read by stages 5, 7 and the report | backend |
| 3 | time | `pipeline/timespan.py` | date strings of stage 1 | time span per record with EDTF form, original string, rule id | backend |
| 4 | reconcile | `pipeline/reconcile.py` | cleaned place labels | place entities with authority id and coordinates, frozen lookups | backend |
| 5 | text places and times | `pipeline/extract.py` | records without a structured place; for times, records without a primary span | proposals from a deterministic gazetteer match, then the frozen LLM values of the benchmark run (`extract/llm.jsonl`, `llm-times.jsonl`, `llm-entities.jsonl`) | backend |
| 6 | relations | `network/build.py` | records and entities of stages 1 to 5 | `data/network/<sample>/relations.jsonl`, groups, hubs; the relation set and its measures are in [relations.md](relations.md) | backend |
| opt-in | correspondence role proposals | `pipeline/correspondence_roles.py` | frozen source rows | separate JSON-LD claim file and manifest under `data/spacetime/<sample>/correspondence-roles/`. See [participant claims](relations.md#participant-claims-and-the-counting-unit). | backend |
| 7 | merge and validate | `pipeline/build.py` | stages 1 to 6 | `data/graph/<sample>/*.jsonld` shards plus `summary.json` | backend |
| 7a | report | `pipeline/measure.py` | the outputs of stages 1 to 5 under `data/spacetime/<sample>/` and the graph's `summary.json` | `data/spacetime/<sample>/report.json` and `report.md`: what each enrichment step adds per provider, and placements by origin as the merged graph counts them | backend |
| 8 | layer | `network/build_vault.py` | `data/network/` | entity notes in `vault/` | backend |
| 9 | site | `site/build_site_data.py` | graph | `site/data/` bins and per-bin records | frontend |

Stages 2 to 5 run in this order because each narrows what the next has to do: cleaning removes placeholders before any lookup, reconciliation resolves what a label already says, and the text step only sees records still without a place. Stage 1a reads the IIIF values stage 1 delivered (`iiifDelivered`) and runs once per change of them; stage 1 reads its table offline at its next run, and a record whose image the rights hide carries no IIIF field ([data-model.md](data-model.md#record)). Persons are decided as graph entities, joined through the GND URIs institutions deliver ([plan.md](plan.md#data-and-modelling), Relations and persons); stage 4 does not reconcile person labels, and until the pipeline emits persons as entities, relations cite their raw values. What the place and date fields contain per provider, and why the stages read them as they do, is in [data.md](data.md).

## Enrichment in detail

Places take the first source that applies, and the statement records which one:

1. An authority URI the institution delivers in the place field (origin `institution`).
2. A cleaned place label resolved against GND, Wikidata or GeoNames by the reconciliation cascade of [reconciliation.md](reconciliation.md), which also holds the reconciliation test of frequent place labels. A link a registered rule makes carries origin `rule`, a link read from an authority record origin `authority`. Both stay `proposal`, because no rule has been adopted as confirming (`ADOPTED_RULES` in `schema/producers.py`).
3. A place name found in title, description or subject by a deterministic gazetteer match against the places the sample's own labels resolved to (origin `rule`, producer `rule:gazetteer-text`, status `proposal`; the authority supplies only the coordinates). It grew out of the analysis gazetteer of [data.md](data.md#places-named-in-title-or-subject), which matched against frequent raw labels without context filters. The match skips person origins ("aus X", "geb. in X"), quoted work titles, imprints and publishers, provenance and holding phrases, "Theater an der Wien", a Land after a municipality, and building names without their settlement nearby; within one value the finest place wins. Fresh-context agentic reviews of S2 matches (agents, not a person) judged its precision on 2026-11-30 at 81 % before the rules were tightened and at 90 % after the second round (45 of 50 random matches, Wilson 95 % 78.6–95.7 %, or 84 % when matches picked from long place lists count as wrong), with reference places ("zwischen Wien und …", "nächst Klagenfurt"), surnames, use and provenance phrases as the remaining errors.
4. A place the cluster LLM found in the record text. Statements carry origin `llm-agent`, status `proposal`, producer `llm:<model>`, the model's `kp:concerns`, `kp:span` and `kp:run`. Stage 5 replays the frozen P1+2 benchmark answers of `deepseek-v4.1-flash` for S1, or a sample-specific archive selected with `--llm-replay`. Only values that pass the verbatim check enter the pipeline. A place the cascade resolves to an authority record the sample already holds under another id takes the sample's entity. The LLM place name is resolved first against the places of the sample that have authority coordinates and a name no other place carries, then by the stage-4 label cascade (lobid GND, cached under `data/spacetime/cache/`); otherwise it stays a label entity without coordinates. Places the cascade adds carry no `kp:within` yet (shortcut; upgrade: feed LLM labels into stage 4). When the benchmark has a second model, `extract-report.json` records its agreement. Only a value that concerns the object, or a depicted place of a depicted object, may position a record. [Benchmark](benchmark.md), [S2 pilot](../pipeline/frozen/deepseek-s2-pilot/README.md)

`kp:placedBy` takes the finest place, then the strongest origin (institution > authority > rule > llm-agent); a country never places a record that has another place. `kp:placementOrigin` is the weakest origin along statement, sameAs link and coordinate, and `kp:placementLink` names the link the coordinate came from (contract in [data-model.md](data-model.md)). Enclosing places (`kp:within`) come from Wikidata P131, the GeoNames parent chain or GND broader terms, so the cube can aggregate by district, settlement, region and country.

The role of a place statement comes from a per-provider table in `pipeline/roles.py`, as decided in [plan.md](plan.md#decisions) (Place roles).

The granularity of a place (`kp:granularity`) is derived deterministically in stage 4 and carries no statement of its own: from the GND record's type (table `GRANULARITY_ORDER` in `pipeline/reconcile.py`), else from the GeoNames feature code, else from the Wikidata P31 class, else from the label guess of stage 2. An enclosing place added for `kp:within` takes the granularity of its authority record, else `district` below a street, building or address and `region` otherwise. No node records which of these set the value. The orchestrator decided on 2026-11-30 to drop the four registered but never emitted rule ids that would name them (`rule:gnd-type-granularity`, `rule:geonames-feature-granularity`, `rule:wikidata-class-granularity`, `rule:label-granularity`); the code change is open ([handover](../mission-control/handover/backend.md#curation-round)), and a view that needs this provenance comes back as a contract change.

Time spans parse every date field with documented rules, keep the original string and the EDTF form, give each span a role and mark spans derived from centuries, open bounds ("vor 1900") or vague expressions with their rule id. Which span is the record's primary one is fixed in [data-model.md](data-model.md). A record the rules leave without a primary span takes LLM time values of stage 5 (committed in `f089f8b`): the verbatim span is read by the same date rules (EDTF and bounds from the rule, its id in `kp:qualifiers`), the span carries origin `llm-agent`, `kp:span` and `kp:run` (a contract proposal for time spans), and only an object value of role creation, publication or collecting becomes the primary span. Values of the roles the validator does not admit yet ([data-model.md](data-model.md#record)) are left out.

The contribution of each stage is regenerated with every run in `data/spacetime/<sample>/report.md` and `data/graph/<sample>/summary.json`. A first measurement of 2026-11-30, made on the graph of commit c79dccd before the stricter label and gazetteer rules, stands in the section "Measured contribution of the stages" of this document as of commit 717a41c.

## Merge and validation

Stage 7 writes one record node per line, entity nodes, relation nodes and run nodes, all with `schema/context.jsonld`. It fails when a statement has no origin, a coordinate has no authority origin, a verbatim value is not found in the raw export line (an institution value as a whole list item, an LLM value as a token-bounded span), a producer is not registered or a rule-made value claims more than `proposal`, or a relation points to a record, statement or place outside the graph. Its summary reports per provider how many records have a place and a time span, by origin, and how many relations of each type exist. The shards it writes today and the decided storage are described in [data-model.md](data-model.md#storage).

## Running

The network step reads the merged graph, and the merge includes the relations, so the merge runs twice. This is safe because relations never change records. The first merge runs without relations, because stage 7 fails on relations whose evidence cites statements of an older graph:

```
python scripts/sample.py
python -m pipeline.run --source S1 --stage normalise
python -m pipeline.iiif_probe                      # only when the delivered IIIF values change; reads data/spacetime/S2/records.jsonl, cached
python -m pipeline.run --source S1 --stage normalise,places,time,reconcile,extract
python -m pipeline.run --source S1 --stage build --without-relations
python network/build.py --graph data/graph/S1 --source S1 --out data/network/S1
python network/check_relations.py --graph data/graph/S1 --network data/network/S1
python -m pipeline.run --source S1 --stage build,report
python network/build_vault.py --network data/network/S1
python site/build_site_data.py --graph data/graph/S1
python site/build_explore_records.py --graph data/graph/S1  # optional Explore leaf details
```

The `--source` names follow the samples; `graz-museum` stays as an alias of S0. Relations cite statement ids of the merged graph; values the graph has no statements for yet (persons, themes, periods) are cited as `kp:sourceValues`.

The [frozen DeepSeek S2 pilot](../pipeline/frozen/deepseek-s2-pilot/README.md#replay) gives the commands to include the five-record run in an S2 rebuild. Stage 5 reads the archive through `--llm-replay` and checks it against the current sample. Its `review.json` records the source-reading decision that withholds the calendar year from the primary timeline.

### Rebuild the expanded S2 site

After stage 4, activate the [qualified institutional names](reconciliation.md#qualified-source-labels-in-s2) and replay both model archives. Run the network checks before the final merge. The two site companions extend the base index with links to source records and reviewed evidence.

```powershell
Copy-Item pipeline/frozen/qualified-places-s2/reconciliation-expansion.json data/spacetime/S2/
python -m pipeline.run --source S2 --stage extract --offline --llm-replay pipeline/frozen/deepseek-s2-pilot --llm-replay pipeline/frozen/deepseek-s2-extension
python -m pipeline.run --source S2 --stage build --without-relations
python network/build.py --graph data/graph/S2 --source S2 --out data/network/S2
python network/check_relations.py --graph data/graph/S2 --network data/network/S2
python -m pipeline.run --source S2 --stage build,report
python site/build_site_data.py --graph data/graph/S2 --out site/data --detail-packs
python site/build_explore_records.py --graph data/graph/S2 --out site/data --full-open-stats data/samples/stats.json
python site/build_model_records.py --graph data/graph/S2 --out site/data --pilot pipeline/frozen/deepseek-s2-pilot --pilot pipeline/frozen/deepseek-s2-extension
```

Stages 1 to 4 come first, with `python -m pipeline.run --source S2 --stage normalise,places,time,reconcile --offline`. They read `data/samples/S2.jsonl` and the response headers of the export under the name `data/raw/records_export_full.headers.txt`. The current download keeps these headers as `export.headers.txt`, so they need a copy under the older name.

The expanded site needs the complete authority cache in `data/spacetime/cache/`. A trial on 23 December 2026 in a separate clone had only part of it. The build then refused the qualified institutional names with "no authority coordinates for 'kp:place/gnd-4004168-2'". Without `reconciliation-expansion.json` all steps ran in a few minutes and without a web request, but many places had no coordinates. Such an export starts the site and does not reproduce the published S2 site. Keep it outside `site/data` of this checkout, because tests that find an export there compare it with the published figures.

### Package the public workspace for two hosts

For local acceptance, package the full workspace into a new output directory, serve that directory on loopback and open [the packaged workspace](http://127.0.0.1:8852/pages/).

```sh
node scripts/prepare-pages-release.mjs data/site/full-open/data PACKAGE
python -m http.server 8852 --bind 127.0.0.1 --directory PACKAGE
```

The workspace exporter writes a content-addressed proposal index for each collection. The packager fills in missing indexes for older exports. Explore reads the indexes to find records with proposed places or dates. The same-value test combines methods on an individual claim before grouping by record. [Exporter projection](../site/workspace_proposals.py), [older export indexing](../scripts/index-workspace-proposals.mjs), [matching rules](../site/workspace/proposal-filter.js).

The HTML in `pages/` resolves its versioned catalogue relative to the sibling `data/` directory, including when the package is mounted beneath a URL prefix. To prepare a public release, supply the actual HTTPS data root as the last argument.

```sh
node scripts/prepare-pages-release.mjs data/site/full-open/data data/site/public-release https://data.example.invalid/releases/
```

Upload the contents of the generated `data/` directory under the data root, preserving the build-version directory. Serve JSON with browser-readable CORS headers for the Pages origin and HTTP compression. Publish the contents of `pages/` to GitHub Pages after the versioned catalogue and shards are available. Keep the preceding data version available for clients using the earlier HTML. The Pages bundle includes the local pilot files used by legacy deep links. An unconfigured checkout continues to read the workspace from its own `data/` directory.

### Build a local full OPEN site

The local S3 site uses the OPEN records of the frozen nightly archive. Its graph and website have separate output directories from the S2 demo. Offline results depend on the cache available at build time. The [December build](journal.md#2026-12-09-count-the-provenance-view-over-the-open-holding) had no authority cache hits and no model replay. A later cache can change the result even with the same archive. The published S2 graph also includes a reviewed place-name expansion and DeepSeek replay specific to that sample. The local S3 website uses the stage 7 merge without network relations.

```powershell
python -m pipeline.run --source S3 --stage normalise,places,time,reconcile,extract --offline
python -m pipeline.run --source S3 --stage build,report --without-relations --offline
robocopy site data/site/full-open /E /XD data __pycache__ /XF .gitignore
python site/build_site_data.py --graph data/graph/S3 --out data/site/full-open/data --detail-packs
python site/build_explore_records.py --graph data/graph/S3 --out data/site/full-open/data
python site/verify_full_open.py --archive data/raw/records_export_full.tar.gz --graph data/graph/S3 --out data/site/full-open/data --mark
python -m http.server 8775 --bind 127.0.0.1 --directory data/site/full-open
```

The current local build places records without asking an authority service. `development/full.py` builds the graph with the coordinates of the cache and of the published S2 site, which it reads from the Git history. A name takes a place only where that site gave it exactly one, and the link keeps its producer and stays a proposal. Give it a new directory outside the repository, then run the site commands above with its `graph/S3`. The results of 22 December 2026 lie in `data/graph/S3-places` and `data/site/full-open-places/data`. `data/graph/S3` and `data/site/full-open` stay as they are, because the analyses refer to them.

```powershell
python -X utf8 -m development.full OUTPUT
```

The scope check compares the OPEN record identifiers and their providers with the graph, the detail files used by all three views and the object-type index. After it passes, Explore identifies this export as the full OPEN holding. The S2 coverage view instead shows its sample and the corresponding OPEN denominators.

### Continue on another computer

Git holds code and knowledge, and the folder `data/` is ignored. The local views of the whole open holding therefore run only on the desktop computer. In a fresh clone the site reports that the catalogue could not be loaded, and this includes Institutions. On another computer, use the [public demo](https://chpollin.github.io/crash-hacking-26/), the documents and the [talk figures](field-use-analysis.md#figures-for-the-talk).

On the desktop computer, start the preview and open http://127.0.0.1:5198/.

```powershell
python scripts/preview_local.py site data/site/full-open-places/data 5198
```

Building the same data elsewhere needs `data/raw/records_export_full.tar.gz`, the export of 8 December 2026, and `data/spacetime/cache/`. Kulturpool replaces its export every night, so this state cannot be downloaded again.

### Build the collection workspace

The collection workspace uses the stage 7 graph. Build it alongside the earlier site data to keep historical URLs available. The stage 1 records supply original fields, including date strings the graph cannot normalize. The optional raw sample supplies creator, contributor and subject values from the same frozen sources as stage 1. The workspace exporter checks the order and record IDs of its joins before writing the catalogue. The coverage index supplies the sample and holding labels from the earlier checked export.

Run the S2 export after the [expanded S2 site rebuild](#rebuild-the-expanded-s2-site).

```powershell
python -X utf8 site/build_workspace.py data/graph/S2 --out site/data --source-records data/spacetime/S2/records.jsonl --raw-sample S2 --coverage-index site/data/bins.json
python -m http.server 8772 --bind 127.0.0.1 --directory site
```

Open [Collections in the S2 site](http://127.0.0.1:8772/?view=collections). After the [local full OPEN build](#build-a-local-full-open-site), add the S3 workspace to its own data directory.

```powershell
python -X utf8 site/build_workspace.py data/graph/S3 --out data/site/full-open/data --source-records data/spacetime/S3/records.jsonl --raw-sample S3 --coverage-index data/site/full-open/data/bins.json
python -m http.server 8775 --bind 127.0.0.1 --directory data/site/full-open
```

Open [Collections in the full OPEN site](http://127.0.0.1:8775/?view=collections). Then run `node scripts/count-cube.mjs data/site/full-open/data`, which writes into the catalogue how many objects of each collection the cube can draw. The [Institutions view](../site/DESIGN.md#institutions) names this number, and the packager for a release runs the same step. `python scripts/preview_local.py site data/site/full-open-places/data 5198` serves the current code with this data without a copy. Re-copy the site code with the `robocopy` command above when it changes. The workspace schema, shard layout and role rules are documented in the [site design](../site/DESIGN.md#workspace-export). The [workspace tests](testing.md#collection-workspace) take the two generated data directories as input.
