---
title: Benchmark
project:
  name: crash-hacking-26 (Found in Space and Time)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-11-30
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

How the project measures what a Large Language Model (LLM) adds to the deterministic rules, decided in [plan.md](plan.md#llm-and-benchmark) (LLM benchmark, LLM judges). Each task has one prompt, each prompt is scored on its own benchmark case groups against the rule that would otherwise decide, and the scores come from LLM judges on the cluster. There is no human gold standard. The runs feed the view "LLM-Labor" of the site ([specification.md](specification.md#range-of-functions)).

## Prompts

Every prompt carries few-shot examples from its case group, a JSON schema for the answer and the verbatim rule: a value is an exact span of the record text and is checked against it. Every value is a proposal with origin `llm-agent` ([data-model.md](data-model.md#statement)). Which values each prompt receives follows the class assignment of [case-catalogue.md](case-catalogue.md#classes) and its list of [case groups per prompt](case-catalogue.md#case-groups-per-prompt).

| Prompt | Task | Case group | Rule alternative it is scored against | What a value carries |
|---|---|---|---|---|
| P1 | places in text | the catalogue's P1 place values (a qualifier such as "bei", "Umgebung" or "oder", a distance or compass point, habitat text, a hierarchy level of more than three words or more than five words), and places in title or description | the gazetteer match `rule:gazetteer-text` ([pipeline.md](pipeline.md#enrichment-in-detail)) and the label rules of stage 2 | verbatim span, source field, `kp:concerns`, place role, granularity |
| P2 | times in text | the catalogue's P2 date values (letters only, unparsed: period, style and epoch names), and times in title or description | the date rules of `pipeline/timespan.py` (`rule:date-*`) | verbatim span, source field, `kp:concerns`, time role; the EDTF form is derived by rule from the span |
| P1+2 | places and times in one call | the records of the P1 and P2 groups | P1 and P2 run separately, and the rules above | the values of P1 and P2 together |
| P3 | role of a place field | the catalogue's P3 values: `spatial` values without a documented role, which fall back to `kp:place`, the Freud Museum `coverage` places and the Graz Museum subject concepts | the per-provider role table of `pipeline/roles.py` ([plan.md](plan.md#places-and-time), Place roles) | the place role for the field value, with `kp:concerns` |
| P4 | choice among authority candidates | the catalogue's P4 values, hierarchies whose parents must choose among candidates (READ-COOP "Gemeinde Reith, Tirol, Österreich", Naturhistorisches Museum, Künstlerhaus "Wien, Künstlerhaus"), and the labels stage 4 leaves open with candidates: the GND/Wikidata disagreements of the reconciliation test, München, Weimar, Marburg/Maribor and Mödling ([reconciliation.md](reconciliation.md#open-cases-by-reason)) | the region rule `rule:gnd-provider-region`; the reranker `qwen3-reranker-4b` is scored beside the prompt as a second model alternative | the verbatim label and the chosen authority URI among the candidates, or none |
| P5 | complex date strings | the P5 groups that no new rule covers: expedition dates, epoch phrases, photograph notes | the date rules of `pipeline/timespan.py` and the new rules the catalogue proposes | verbatim span, `kp:concerns`, time role; EDTF by rule |

`kp:concerns` takes `object`, `depicted_object`, `person` or `provenance`. The place roles are the place predicates of [data-model.md](data-model.md#statement) and the time roles the `kp:timeRole` values of [data-model.md](data-model.md#record). Only a value that concerns the object, or a depicted place that concerns a depicted object, may position a record, and the others stand in the detail view.

## Judged sample and metrics

A benchmark case group aggregates catalogue groups for one prompt: the values of one of P1 to P5, possibly split further by provider family where providers write differently. It is far coarser than the catalogue's case groups, of which there are tens of thousands (signature × field × provider, `data/analysis/case_catalogue_A3.summary.json`). About 20 records per benchmark case group, spread over providers, are drawn into `tests/fixtures/benchmark/sample.jsonl`; the shape of a judged item is defined in [data-model.md](data-model.md#judged-sample).

- A value is never judged by the model that produced it. With two text models, a rule value gets two judges (`deepseek-v4.1-flash` and `glm-5.3-flash`) and an LLM value one judge, the other model: `glm-5.3-flash` judges `deepseek-v4.1-flash` output and the other way round.
- Each judge gives a verdict `supported`, `unsupported` or `contradicted` with the record text as evidence and quotes the evidence span, which is checked verbatim like any LLM value.
- The judge prompt is versioned and hashed like the task prompts, and every judge run is recorded and frozen like any LLM run (`prov:Plan`, `prov:Activity`).
- Verdicts are estimates labelled "LLM-Urteil". They confirm nothing: every value stays a proposal, and no rule is adopted from them (`ADOPTED_RULES` stays empty, [plan.md](plan.md#principles), principle 2).

Each run is scored per case group by:

- verbatim hit rate, the share of proposed values that are exact spans of their source field;
- the share of values judged supported, unsupported and contradicted, as an estimate of precision; recall is estimated from values a rule or the other model found and the judges supported;
- judge agreement, the share of items with two judges (rule values only) on which both give the same verdict, with Cohen's kappa;
- agreement between the two producing models on the same prompt version;
- tokens per record.

Known limits of LLM judges, reported with every score: an LLM value has a single judge, so its verdict has no agreement measure and no second opinion, and judge agreement describes rule values only; two models of similar training can share the same error, so agreement is not correctness; a judge reads only the record text and cannot detect a homonym the text does not resolve; a judge may favour fluent or longer answers; and a judge that sees the answer may anchor on it. A disagreement between the two judges of a rule value marks the item for a person to look at, but the score does not wait for that.

## Models and settings

`deepseek-v4.1-flash` is the default model and `glm-5.3-flash` the second model for agreement, both on the DHinfra.at cluster ([architecture.md](architecture.md)). Thinking is switched off with `chat_template_kwargs` `{"thinking": false}`, because in the orchestrator's trial of 2026-11-30 the model spent the whole budget of 4,000 output tokens on thinking without answering. The benchmark decides whether thinking brings a gain. Each run records model, prompt hash, temperature, seed and raw answer as in [data-model.md](data-model.md#run), and its answers are frozen so that a rerun sends nothing.

## Run files

A run is one prompt version with one model and one setting.

| File | Content |
|---|---|
| `data/benchmark/runs/<runId>.json` | run id, prompt version and hash, model, setting (temperature, seed), creation time; `items` (record, kind, verbatim, source field, character span into the sample field text, concerns, role, granularity, authority, verbatim check, producer, status `proposal`, EDTF for times); `perRecord` (tokens in and out, time); `scores` per case group (verbatim hit rate, precision, recall, tokens per record, n) |
| `data/benchmark/runs/index.json` | the list of run files and `comparisons`, each naming two runs of one prompt version with the agreement per case group; a case group with one model has no entry |
| `data/benchmark/judgements/<runId>.json` | per judged item: the item, each judge's model (two for a rule value, one for an LLM value), verdict, quoted evidence span and its verbatim check, the judge prompt hash; per case group the verdict shares and, for rule values, judge agreement |
| `tests/fixtures/benchmark/sample.jsonl` | one line per sampled record: record, case group, title, description and every field a span can point into |
| `tests/fixtures/benchmark/runs/` (planned) | the small committed set for tests and the LLM-Labor view: a handful of records, two runs, one comparison and their judgements |

`data/benchmark/` is build output and not versioned. The shapes were agreed with the frontend lane for LLM-Labor (LAB-01).

## Results

One row per run and case group, filled from `scores` and `comparisons` once runs exist.

| Run | Prompt | Model | Case group | n | Verbatim hit rate | Supported (LLM-Urteil) | Contradicted (LLM-Urteil) | Judge agreement | Model agreement | Tokens per record |
|---|---|---|---|---|---|---|---|---|---|---|
