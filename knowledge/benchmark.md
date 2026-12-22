---
title: Benchmark
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-12
generated-with: Claude Code (Opus 5.5), backend operator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Architecture template
  version: 0.4
  url: https://dhcraft.org/Promptotyping/templates/architecture.md
related: [case-catalogue, data-model, reconciliation, pipeline, data, architecture, testing, plan]
---

# Benchmark

How the project measures what a Large Language Model (LLM) adds to the deterministic rules, decided in [plan.md](plan.md#llm-and-benchmark) (LLM benchmark, LLM judges). Each task has one prompt, each prompt is scored on its own benchmark case groups against the rule that would otherwise decide, and the scores come from LLM judges on the cluster. There is no human gold standard. The runs provide the evidence for the planned LLM Lab ([specification.md](specification.md#range-of-functions)).

## Prompts

The [benchmark harness](../pipeline/llm_bench.py) and [DHinfra client](../pipeline/dhinfra.py) are versioned. At the handover of 30 November both files were still uncommitted and the first S1 run was unfinished ([handover](../mission-control/handover/backend.md#llm-01-on-s1)).

Every prompt carries few-shot examples from its case group, a JSON schema for the answer and the verbatim rule: a value is an exact span of the record text and is checked against it. Every value is a proposal with origin `llm-agent` ([data-model.md](data-model.md#statement)). Which values each prompt receives follows the class assignment of [case-catalogue.md](case-catalogue.md#classes) and its list of [case groups per prompt](case-catalogue.md#case-groups-per-prompt).

| Prompt | Task | Case group | Rule alternative it is scored against | What a value carries |
|---|---|---|---|---|
| P1 | places in text | the catalogue's P1 place values ([classes](case-catalogue.md#classes)), and places in title or description | the gazetteer match `rule:gazetteer-text` ([pipeline.md](pipeline.md#enrichment-in-detail)) and the label rules of stage 2 | verbatim span, source field, `kp:concerns`, place role, granularity |
| P2 | times in text | the catalogue's P2 date values ([classes](case-catalogue.md#classes)), and times in title or description | the date rules of `pipeline/timespan.py` (`rule:date-*`) | verbatim span, source field, `kp:concerns`, time role; the EDTF form is derived by rule from the span |
| P1+2 | places and times in one call | the records of the P1 and P2 groups | P1 and P2 run separately, and the rules above | the values of P1 and P2 together |
| P3 | role of a place field | the catalogue's P3 values: `spatial` values without a documented role, which fall back to `kp:place`, the Freud Museum `coverage` places and the Graz Museum subject concepts | the per-provider role table of `pipeline/roles.py` ([plan.md](plan.md#places-and-time), Place roles) | the place role for the field value, with `kp:concerns` |
| P4 | choice among authority candidates | the catalogue's P4 values, hierarchies whose parents must choose among candidates (READ-COOP "Gemeinde Reith, Tirol, Österreich", Naturhistorisches Museum, Künstlerhaus "Wien, Künstlerhaus"), and the labels stage 4 leaves open with candidates: the GND/Wikidata disagreements of the reconciliation test, München, Weimar, Marburg/Maribor and Mödling ([reconciliation.md](reconciliation.md#open-cases-by-reason)) | the region rule `rule:gnd-provider-region`; the reranker `qwen3-reranker-4b` is a candidate second model alternative, in no code yet, and gets a register entry only with the first P4 run | the verbatim label and the chosen authority URI among the candidates, or none |
| P5 | complex date strings | the P5 groups that no new rule covers: expedition dates, epoch phrases, photograph notes | the date rules of `pipeline/timespan.py` and the new rules the catalogue proposes | verbatim span, `kp:concerns`, time role; EDTF by rule |

`kp:concerns` takes `object`, `depicted_object`, `person` or `provenance`. The place roles are the place predicates of [data-model.md](data-model.md#statement) and the time roles the `kp:timeRole` values of [data-model.md](data-model.md#record). Only a value that concerns the object, or a depicted place that concerns a depicted object, may position a record, and the others stand in the detail view.

## Judged sample and metrics

A benchmark case group aggregates catalogue groups for one prompt: the values of one of P1 to P5, possibly split further by provider family where providers write differently. It is far coarser than the catalogue's case groups, of which there are tens of thousands (signature × field × provider, `data/analysis/case_catalogue_A3.summary.json`); the shape of a judged item is defined in [data-model.md](data-model.md#judged-sample).

Sample size and unit, defined here once (`pipeline/llm_bench.py`):

- The candidate pool is `tests/fixtures/benchmark/sample.jsonl`: every record of the sample stage (S1) in case group P1 or P2. The P1 and P2 value classes come from `analysis/case_catalogue.py` (`place_class`, `date_class`), the single source of the class assignment; unparsed date strings with digits are P5 there and stay out. Two text reasons the catalogue does not cover are added: a record without a structured place whose title or description has text counts as P1, a record without a primary time span whose title or description has text as P2. Both models extract over the whole pool.
- The judged sample is drawn from the extracted values, not from records: per case group up to `JUDGE_SAMPLE` LLM values (100) and `RULE_SAMPLE` rule values (30), in the order of the SHA-256 of the value id. When the request budget of the run (`REQUEST_BUDGET`, 600 requests for S1, extraction included) does not suffice, both numbers shrink in steps until it does.

- Judges are assigned as decided in [plan.md](plan.md#llm-and-benchmark) (LLM judges), never the model that produced the value: a rule value gets both cluster models as judges, an LLM value the other model. A value both models produced identically is not judged and is reported as a count without verdict (`identicalWithoutVerdict`).
- Each judge gives a verdict `supported`, `unsupported` or `contradicted` with the record text as evidence and quotes the evidence span, which is checked verbatim like any LLM value.
- The judge prompt is versioned and hashed like the task prompts, and every judge run is recorded and frozen like any LLM run (`prov:Plan`, `prov:Activity`).
- Verdicts are estimates labelled "LLM judgement". They confirm nothing: every value stays a proposal, and no rule is adopted from them (`ADOPTED_RULES` stays empty, [plan.md](plan.md#principles), principle 2).

Each run is scored per case group by:

- verbatim hit rate, the share of proposed values that are exact spans of their source field;
- the share of values judged supported, unsupported and contradicted, as an estimate of precision; recall is estimated from values a rule or the other model found and the judges supported;
- judge agreement, the share of items with two judges (rule values only) on which both give the same verdict, with Cohen's kappa;
- agreement between the two producing models on the same prompt version;
- tokens per record.

Known limits of LLM judges, reported with every score: an LLM value has a single judge, so its verdict has no agreement measure and no second opinion, and judge agreement describes rule values only; two models of similar training can share the same error, so agreement is not correctness; a judge reads only the record text and cannot detect a homonym the text does not resolve; a judge may favour fluent or longer answers; and a judge that sees the answer may anchor on it. A disagreement between the two judges of a rule value marks the item for a person to look at, but the score does not wait for that.

## Models and settings

`deepseek-v4.1-flash` is the default model and `glm-5.3-flash` the second model for agreement, both on the DHinfra.at cluster ([architecture.md](architecture.md)). Where else they ran is recorded in [operators.md](operators.md#agents-and-llms). Thinking is switched off with `chat_template_kwargs` `{"thinking": false}`, because in the orchestrator's trial of 2026-11-30 the model spent the whole budget of 4,000 output tokens on thinking without answering. The benchmark decides whether thinking brings a gain.

Limit: `glm-5.3-flash` reasons regardless of the thinking switch. It reports reasoning tokens even on tiny prompts, and on 2026-11-30 a single record spent the whole 4,096-token budget on reasoning both with `thinking` and with `enable_thinking` set to false. Its runs therefore send `reasoning_effort` `"low"`, which brought that record to about 300 reasoning tokens, and five records per request instead of ten. The setting is part of the run's setting and of its cache key; glm answers frozen before it are not used. Each run records model, prompt hash, temperature, seed and raw answer as in [data-model.md](data-model.md#run), and its answers are frozen so that a rerun sends nothing.

## Run files

A run is one prompt version with one model and one setting.

| File | Content |
|---|---|
| `data/benchmark/runs/<runId>.json` | run id, prompt version and hash, model, setting (temperature, seed), creation time; `items` (record, kind, verbatim, source field, character span into the sample field text, concerns, role, granularity, authority, verbatim check, producer, status `proposal`, EDTF for times); `perRecord` (tokens in and out, time); `scores` per case group (verbatim hit rate, precision, recall, tokens per record, n) |
| `data/benchmark/runs/index.json` | the list of run files and `comparisons`, each naming two runs of one prompt version with the agreement per case group; a case group with one model has no entry |
| `data/benchmark/judgements/<runId>.json` | per judged item: the item, each judge's model (two for a rule value, one for an LLM value), verdict, quoted evidence span and its verbatim check, the judge prompt hash; per case group the verdict shares and, for rule values, judge agreement |
| `tests/fixtures/benchmark/sample.jsonl` | the candidate pool: one line per record of the P1 and P2 case groups, with case group and reasons, title, description and every field a span can point into |
| `tests/fixtures/benchmark/runs/` | the small committed set for tests and the LLM Lab view: a handful of records, two runs, one comparison and their judgements, replayed offline by `tests/pipeline/test_llm_bench.py` |

`data/benchmark/` is build output and not versioned. The shapes were agreed with the frontend lane for LLM Lab (LAB-01).

The [S2 pilot archive](../pipeline/frozen/deepseek-s2-pilot/README.md) preserves one further DeepSeek V4.1 Flash request for five Kulturpool records. All 24 proposed values match passages in the source text. Three records gain a dated map placement and one gains a place only. The list shows all five records, including a portrait whose place names refer to the person. These five examples demonstrate how proposals reach the interface. The sample provides no estimate of extraction accuracy.

## Results

One row per run and case group, filled from `scores` and `comparisons` (S1, runs of 2026-11-30, prompt `p12-v1`, prompt hash `f8c434af`). n is the records of the case group in the candidate pool / the values judged; supported and contradicted are the shares of the other model's verdicts on this run's single-producer values; model agreement is the Jaccard index over (record, kind, field, verbatim), in brackets with concerns and role. A value both models produced is not judged. Tokens are input / output per record; glm-5.3-flash ran with `reasoning_effort` low and five records per request, deepseek-v4.1-flash with ten.

| Run | Prompt | Model | Case group | n | Verbatim hit rate | Supported (LLM judgement) | Contradicted (LLM judgement) | Judge agreement | Model agreement | Tokens per record |
|---|---|---|---|---|---|---|---|---|---|---|
| p12-v1-deepseek-v4.1-flash-S1 | P1+2 | deepseek-v4.1-flash | P1 | 552 / 83 | 0.981 | 0.614 | 0.313 | none (single judge) | 0.777 (0.615) | 291 / 68 |
| p12-v1-deepseek-v4.1-flash-S1 | P1+2 | deepseek-v4.1-flash | P2 | 401 / 71 | 0.989 | 0.577 | 0.352 | none (single judge) | 0.838 (0.724) | 288 / 73 |
| p12-v1-glm-5.3-flash-S1 | P1+2 | glm-5.3-flash | P1 | 552 / 69 | 0.988 | 0.507 | 0.275 | none (single judge) | 0.777 (0.615) | 485 / 84 |
| p12-v1-glm-5.3-flash-S1 | P1+2 | glm-5.3-flash | P2 | 401 / 60 | 0.995 | 0.617 | 0.217 | none (single judge) | 0.838 (0.724) | 482 / 93 |
| rules-S1 | rule values | gazetteer, date rules | P1 | 31 values, two judges | – | 0.677 | 0.016 | 0.935, kappa 0.856 | – | – |
| rules-S1 | rule values | gazetteer, date rules | P2 | 32 values, two judges | – | 0.125 | 0.062 | 0.938, kappa 0.806 | – | – |

Reading of the table, as estimates: both models keep almost every value as an exact span; the judges contradict about a quarter to a third of the values only one model produced, which are the contested ones by construction, since the values both models agree on (most of the pool) carry no verdict. The rule time values of P2 are mostly judged unsupported, because a bare year in a date field does not say in the text that it is the creation date; this measures the judge prompt's reading of the role as much as the rule. Stage 5 takes the deepseek-v4.1-flash values into the S1 graph ([pipeline.md](pipeline.md#enrichment-in-detail)).
