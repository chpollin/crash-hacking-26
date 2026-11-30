# Pipeline

## Goal

One JSON-LD graph that brings together every OPEN Kulturpool record with its normalised time span, its places with coordinates, its persons, themes and collections, and the relations between records. Every statement in the graph carries its origin and status as defined in [data-model.md](data-model.md). The cube, the network views and the knowledge layer are all built from this graph and from nothing else.

## Principles

- Deterministic before generative. Each enrichment step first uses what the record and the authority files say, and only then lets an LLM propose for the remainder. The share each step contributes is reported, so the value of the LLM step is measured before it is paid for.
- One stage, one input, one output. Every stage reads files of the previous stage and writes its own, so it can be rerun alone and checked on its own output.
- Samples first. Every stage runs on S0, then S1, then S2, and only then on S3 (see [plan.md](plan.md)). A stage moves to the next sample when its tests pass and its report shows no unexplained loss.
- Frozen external lookups. Authority lookups and LLM answers are cached with their input hash, so a rerun needs no network and gives identical output.

## Stages

| # | Stage | Module | Input | Output | Owner |
|---|---|---|---|---|---|
| 0 | acquire and sample | `scripts/sample.py` | `data/raw/records_export_full.tar.gz` | `data/samples/S0…S3` | orchestrator |
| 1 | normalise | `pipeline/normalise.py` | a sample in export form | `data/spacetime/<sample>/records.jsonl`: canonical records with institution statements | spacetime |
| 2 | clean places | `pipeline/places.py` | distinct place labels of stage 1 | `data/spacetime/<sample>/places.jsonl`: label, cleaned form, placeholder flag, granularity | spacetime |
| 3 | time | `pipeline/timespan.py` | date strings of stage 1 | time span per record with EDTF form, original string, rule id | spacetime |
| 4 | reconcile | `pipeline/reconcile.py` | cleaned place labels, person labels | entities with authority id and coordinates, frozen lookups | spacetime |
| 5 | text places | `pipeline/extract.py` | records without a structured place | proposals from a deterministic gazetteer match, then from the cluster LLM | spacetime |
| 6 | relations | `network/build.py` | records and entities of stages 1 to 5 | `data/network/<sample>/relations.jsonl`, groups, hubs | network |
| 7 | merge and validate | `pipeline/build.py` | stages 1 to 6 | `data/graph/<sample>/*.jsonld` shards plus `summary.json` | spacetime |
| 8 | layer | `network/build_vault.py` | `data/network/` | entity notes in `vault/` | network |
| 9 | site | `site/build_site_data.py` | graph | `site/data/` bins and per-bin records | cube |

Stages 2 to 5 run in this order because each narrows what the next has to do: cleaning removes placeholders before any lookup, reconciliation resolves what a label already says, and the text step only sees records still without a place.

## Enrichment in detail

Places take the first source that applies, and the statement records which one:

1. An authority URI the institution delivers in the place field (origin `institution`).
2. A cleaned place label resolved against GeoNames, GND or Wikidata (origin `authority`, status `proposal` until a rule or a person confirms it).
3. A place name found in title or description by a deterministic gazetteer match against the resolved places (origin `rule`, rule id `gazetteer-text`, status `proposal`; the authority supplies only the coordinates).
4. A place proposed by the cluster LLM from title or description, as a verbatim span (origin `llm-agent`, status `proposal`).

Time spans take the date fields in the order the data profile fixes (`created` before `date`, `issued`, `temporal`, `coverage` unless the profile shows otherwise), parse them with documented rules, keep the original string, and mark spans derived from centuries or vague expressions with their rule id.

## Measured contribution of the stages, 2026-11-30

From `data/spacetime/<sample>/report.md` (commit c79dccd) and a fresh-context agentic review (fresh-context agent, not a person) of `data/graph/S2`. The samples take the smallest hashes per provider and are dominated by easier providers, so the error rates are probably optimistic for MAK, WIFAR, Volkskundemuseum and Wien Museum.

- Before any LLM, the rule stages place about 40 % of records with coordinates (S1 374 of 924, S2 3,237 of 7,892): an institution URI about 11–13 %, a resolved place label about 24 %, the gazetteer about 4–6 %.
- The gazetteer finds a place in 6.8 % (S1) and 9.4 % (S2) of the records without a structured place; its precision before tightening was 81 % (20 false of 106: imprints, provenance, "aus X", holding institutions, homonyms).
- About 59 % of records remain without a place for the LLM step. Their texts are short (about 214 characters), about 466 requests per 10,000 records at ten records per request.
- `currentLocation` holds mostly shelfmarks and never places a record.
- Agentic review (fresh-context agent, not a person) on S2: time spans 0 of 100 wrong, 6 imprecise; placements 4 of 100 wrong, 2 uncertain homonyms, 8 coarse.
- In S3, 82 % of records get a time span (spacetime's stage report on S3 time spans; the S3 graph is not yet built); 18 % of these are OÖ collecting dates. MAK's `coverage` periods are the largest single gain.

## Merge and validation

Stage 7 writes one record node per line, entity nodes, relation nodes and run nodes, all with `schema/context.jsonld`. It fails when a statement has no origin, a coordinate has no authority origin, an LLM value is not a verbatim span, a producer is not registered, or a relation points to a record outside the graph. Its summary reports per provider how many records have a place and a time span, by origin, and how many relations of each type exist.

## Running

The network step reads the merged graph, and the merge includes the relations, so the merge runs twice. This is safe because relations never change records:

```
python scripts/sample.py
python -m pipeline.run --source S1 --stage normalise,places,time,reconcile,extract,build
python network/build.py --graph data/graph/S1 --source S1 --out data/network/S1
python network/check_relations.py
python -m pipeline.run --source S1 --stage build,report
python network/build_vault.py --network data/network/S1
python site/build_site_data.py --graph data/graph/S1
```

The `--source` names follow the samples; `graz-museum` stays as an alias of S0. Relations cite statement ids of the merged graph; values the graph has no statements for yet (persons, themes, periods) are cited as `kp:sourceValues`.
