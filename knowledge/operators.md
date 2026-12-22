---
title: Operators
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-09
generated-with: Claude Code (Opus 5.5), research coordinator; revised with Claude Fable 5.2
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Architecture template
  version: 0.4
  url: https://dhcraft.org/Promptotyping/templates/architecture.md
related: [project, architecture, pipeline, data-model, journal]
---

# Operators

During the initial build, one research coordinator and two AI operators, `backend` and `frontend`, worked in parallel in separate sessions. Their [handover](../mission-control/handover/) records the close of that phase. The [journal](journal.md#open) lists current work. Which agents and LLMs took part is recorded under [Agents and LLMs](#agents-and-llms). The original responsibilities follow below.

## Current sessions

The sessions set up on 1 December 2026 ([journal](journal.md#2026-12-01-reopen-research-mission-control)):

| Session | Durable responsibility |
|---|---|
| Research Coordinator | Cross-view contracts, shared routing and selection, integration, board and journal. Assign one writer when several lanes need the same file. |
| Data Operator — Sources and Enrichment | Sources, modelling, normalization, enrichment provenance and data regression checks. |
| Frontend Operator — Collections and Explore | Collection selection UI, search, Explore results, record detail, basket and their desktop checks. |
| Frontend Operator — Map and Cube | Geographic views, spatial and temporal encodings, plotting diagnostics, rendering performance and geographic checks. |

[Active assignments](../mission-control/lanes.md#current-contracts) identify each writer for this round. The November packages below describe the initial collaboration.

## Roles

- **Research coordinator** (working address `orchestrator`). Owns the shared contracts, decides data model proposals, checks returned results against their evidence, integrates them, and keeps the board current. It does not build inside an operator's paths.
- **AI operator.** One LLM in one session with one lane. It builds, verifies and writes back its own result, and runs building and checking steps as subagents with fresh context inside its session. A check counts as independent only when an agent that took no part in building ran it.
- **Human operator.** Sets goals, decides (register in [plan.md](plan.md#decisions)), approves lanes and downloads, holds the DHinfra key, accepts content results, pushes.

## Packages

| Working address | Role title | Goal | Writes only |
|---|---|---|---|
| `backend` | Data, modelling and pipeline | analyse the records and the API, normalise time, extract and reconcile places, model the JSON-LD graph, derive the relations, build the knowledge layer, run the LLM benchmark, each statement with its origin | `knowledge/data.md`, `api.md`, `case-catalogue.md`, `pipeline.md`, `reconciliation.md`, `benchmark.md`, `relations.md`, `knowledge/figures/`, `analysis/`, `pipeline/`, `network/`, `vault/`, `schema/producers.py`, `schema/shapes.ttl`, `tests/data/`, `tests/pipeline/`, `tests/network/`, `tests/fixtures/pipeline/`, `tests/fixtures/benchmark/`, `tests/fixtures/case_catalogue/` |
| `frontend` | Frontend, design and UI | build the export the site reads, the start page and the views, the design and the colour system | `site/` (including `site/DESIGN.md`), `tests/site/` |
| `orchestrator` | Research Coordination | contracts, board, integration, journal | every other file of `knowledge/`, `reference/cube/`, `schema/context.jsonld`, `mission-control/`, `README.md`, `CLAUDE.md`, `scripts/`, `pitch/` |

`data/` is shared and not versioned. The orchestrator writes `data/raw/` (the nightly export), `data/samples/` (S0 to S3, OPEN) and `data/samples_all/` (the same stages over every record), which all operators read; `data/open/` and `data/graz-museum/` are earlier API harvests kept for checks. `backend` writes `data/analysis/`, `data/spacetime/`, `data/graph/`, `data/network/` and `data/benchmark/`, `frontend` writes `data/site/`.

## Interfaces

- `backend` delivers the graph in the shape of [data-model.md](data-model.md) with relations merged, a small real fixture `tests/fixtures/pipeline/graph-sample.jsonl`, the figures in `knowledge/figures/`, and the benchmark run files of [benchmark.md](benchmark.md#run-files).
- `frontend` reads only the graph (or the fixture) through its exporter `site/build_site_data.py`, and for the LLM Lab view the benchmark run files, and writes `site/data/`; it never changes statements.

## Changes to shared contracts

`knowledge/data-model.md`, `schema/context.jsonld` and `CLAUDE.md` change only through the orchestrator. An operator that needs a change writes a proposal into its lane's report and continues with the current contract.

## Board vocabulary

Lane states are `assigned`, `running`, `blocked`, `done` and `accepted`. Verification is recorded as `unrecorded`, `reported`, `verified` or `accepted`. Attention entries use `running`, `discuss` or `direction`.

## Agents and LLMs

This section is the one place that records which agents and LLMs built and reviewed the project and which LLMs ran in the pipeline. It states what the project documents and the Git history show and says where they are silent.

### Building

- 30 November 2026, from the first commit `ddcfaa5` to `80c54a7`. The research coordinator and the AI operators worked in Claude Code on Opus 5.5, as the `generated-with` field of the knowledge documents states. Every commit of this stretch carries the trailer `Co-Authored-By: Claude Opus 5.5`.
- 30 November 2026 from `f089f8b`, and 1 December 2026. These commits cover the stabilised S2 demo, the collection workspace and the full OPEN workspace, and none carries a co-author trailer. The documents name no tool or LLM for most of this work. The journal entry [Reconcile the knowledge base after the workspace refactor](journal.md#2026-12-01-reconcile-the-knowledge-base-after-the-workspace-refactor) names Codex for one check and its documentation, without an LLM name. [Current sessions](#current-sessions) lists the sessions of 1 December by role only.
- 9 December 2026. The citation file commit `0a19135` and the curation of this knowledge base carry the trailer `Co-Authored-By: Claude Fable 5.2`.
- 12 to 22 December 2026. The co-author trailers of the commits name the LLM of each. The analysis of all institutions and the view Institutions of 22 December were made by agents in Claude Code.

### Reviewing

- Building and checking ran as subagents with fresh context inside each operator's session ([Roles](#roles), [board rules](../mission-control/board.md#rules)). The documents name no LLM for these subagents apart from their session's. Their reviews are agentic review by an agent, not by a person ([testing.md](testing.md#test-strategy)).
- Two independent Chromium reviews of 30 November ran on Astra 6.2, of the readable map for milestone 3 and of the shared object type facet ([milestone 3](journal.md#2026-11-30-verify-the-readable-map-for-milestone-3), [type facet](journal.md#2026-11-30-verify-the-shared-object-type-facet-in-s2)). The other independent desktop and browser runs of 30 November and 1 December name no LLM.
- No person with knowledge of the collections has judged a statement of the graph ([testing.md](testing.md#what-is-deliberately-not-checked)).

### In the pipeline

- `deepseek-v4.1-flash` (DeepSeek V4.1 Flash) is the project's default LLM for extraction and `glm-5.3-flash` the second LLM for agreement, both on the DHinfra.at cluster ([architecture.md](architecture.md#llm-on-the-dhinfra-cluster), settings in [benchmark.md](benchmark.md#models-and-settings)).
- Both ran the S1 benchmark, and each judges the values the other produced as well as the rule values ([benchmark.md](benchmark.md#results), [data-model.md](data-model.md#judged-sample)). Stage 5 takes the DeepSeek values into the S1 graph.
- The public S2 graph contains the values of two frozen DeepSeek V4.1 Flash requests ([pilot](../pipeline/frozen/deepseek-s2-pilot/README.md), [extension](../pipeline/frozen/deepseek-s2-extension/README.md)). The local full OPEN workspace carries one of these values, the archived Rome claim ([data.md](data.md#how-explore-counts-proposals)).

## History

Until 2026-11-30 the work ran in five lanes. The human operator merged three of them into `backend` and one into `frontend`; the fifth, the analysis of the regesta cube, closed with [cube-reference.md](cube-reference.md). Their reports are in `mission-control/lanes-history.md`, the merge in the journal entry "Operators merged into backend and frontend".
