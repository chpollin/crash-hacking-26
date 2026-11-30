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
related: [specification, pipeline, data-model]
---

# Testing

What the project's checks guarantee about the graph, the knowledge layer and the cube, and what they do not. Three kinds of checking stay apart: executable verification against stated conditions, agentic review by agents with a fresh context, and scholarly validation by people who know the sources. Only the first two exist so far.

## Test strategy

| Level | What it catches that the others miss | Where |
|---|---|---|
| Stage tests with real fixtures | wrong parsing, cleaning, reconciliation or export logic on small real samples | `tests/pipeline/`, `tests/network/`, `tests/site/`, `tests/data/` |
| Merge validation over the whole sample | structural errors in the real output: a statement without origin, a coordinate without authority, a non-verbatim value, an unregistered producer, a relation pointing outside the graph, unresolved evidence | stage 7 in `pipeline/build.py` and `network/check_relations.py` over the sample; `tests/network/test_build.py::test_merged_relations_resolve_in_the_graph` checks the same on a small graph |
| Reproduction of figures | counts in the knowledge documents drifting from the data | scripts in `analysis/` regenerate `data/analysis/*.md` and `knowledge/figures/` |
| Agentic review | wrong placements and dates that pass all rules, contradictions between documents and code | fresh-context subagents per lane; reports in `mission-control/lanes.md` |
| Scholarly validation | whether a place or a date is right for the source, whether the cube is adequate to the research purpose | not yet carried out |

## What is guaranteed

Snapshot of 2026-11-30 for the S2 graph built at commit `c79dccd`, before the contract change of the same day (placement origin, rule origin, time spans); the graph on disk has since been merged with a later network run, and the figures are rechecked after spacetime's fix round.

| Check | Claim | Result |
|---|---|---|
| Stage 7 validation on S2 | every statement has an @id, origin, producer and run; no preview or url object; coordinates only with authority origin; institution-delivered coordinates kept in a separate field until the human operator decides | all 7,892 records pass (spacetime, fresh-context check) |
| Relation resolution on S2 | every `kp:evidence` id is a place statement of the joined records; every place basis is a graph entity; every source value stands in the raw field | 3,537 evidence ids and 18,184 source values resolve (network, fresh-context check) |
| Agentic review of S2 (fresh-context agent) | time spans and placements match the record | time spans 0 of 100 wrong, 6 imprecise; placements 4 of 100 wrong, 2 uncertain, 8 coarse |
| OPEN count | the export filter matches the API | 770,175 records from 35 institutions by both routes |
| Full test suite | `python -m pytest -q` | not green while spacetime's fix round is open: the pipeline fixture `graph-sample.jsonl` predates the contract of 2026-11-30 (curate review); the current result is the last run, not this table |

## Acceptance

| Goal | Question | Method | Level | Evidence |
|---|---|---|---|---|
| Traceability (Trust 1) | does every point lead to its record and statements | merge validation and relation resolution | automatic | stage 7 report, network test |
| Origin shares (Trust 2) | how much rests on rules and LLMs | stage reports per provider | automatic | `data/spacetime/<sample>/report.md`, [pipeline.md](pipeline.md) |
| Faithfulness (Trust 3) | are rule and LLM values supported by the record | gold standard per case group ([data-model.md](data-model.md#gold-standard)) | professional | agentic reviews exist; the human operator's annotation is open |
| Repeatability (Trust 4) | identical output on rerun | offline rerun test | automatic | `tests/pipeline/test_reconcile.py::test_rerun_is_byte_identical` |
| Cube | does a point open to its record with its provenance | browser walk-through | visual | two fresh-context walk-throughs of design B on S1 |

## What is deliberately not checked

- Scholarly validation of places and dates: no person with knowledge of the collections has judged a sample yet. The hand checks are agentic review and stay proposals.
- The LLM step: it runs dry until cluster access is set up, so its output is not checked.
- S3 as a whole: the graph is built and validated up to S2; S3 follows.
- The samples take the smallest hashes per provider and favour easier providers, so error rates are probably optimistic for MAK, WIFAR, Volkskundemuseum and Wien Museum.
- Visual quality and accessibility of the site beyond the walk-throughs.

## How to run

```
python -m pytest -q
python -m pipeline.run --source S1 --stage build,report
python network/build.py --graph data/graph/S1 --source S1 --out data/network/S1
python analysis/figures.py
```

`pytest.ini` limits collection to `tests/`, because the templates carry test suites of their own repositories.
