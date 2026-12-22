---
title: Architecture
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
related: [pipeline, data-model, specification, data, api, cube-reference, operators, reconciliation, benchmark]
---

# Architecture

A static Python pipeline turns the Kulturpool nightly export into one JSON-LD graph, and a static site without server reads a prebuilt export of it. The stages, their order, files and outputs are defined in [pipeline.md](pipeline.md), the contract between them in [data-model.md](data-model.md), the design and export contract of the site in [site/DESIGN.md](../site/DESIGN.md). This document holds the components with their owners, the LLM infrastructure, the scale of the interface and the rules carried over from earlier projects. Write paths per owner are fixed in [operators.md](operators.md).

## Components

| Component | Responsibility | Owner |
|---|---|---|
| `scripts/` | acquisition of the nightly export, the API harvests kept for checks, and the deterministic sample stages | orchestrator |
| `analysis/` | field, EDM and API analysis, the case catalogue, the analysis of all institutions ([field-use-analysis.md](field-use-analysis.md)) and the figures behind [data.md](data.md), [api.md](api.md) and [case-catalogue.md](case-catalogue.md) | backend |
| `pipeline/` | one module per stage, run from `pipeline/run.py`: normalise records, clean places, reconcile them ([reconciliation.md](reconciliation.md)), normalise time, extract places from text (rules, then LLM), probe IIIF services, merge and validate into `data/graph/<sample>/` | backend |
| `schema/` | `context.jsonld`, the JSON-LD context shared by all stages; `producers.py`, the closed producer register | orchestrator (context), backend (register) |
| `network/` | relations between records, their check against the graph, and the generated knowledge layer in `vault/` | backend |
| `site/` | the static web application and the graph exports, with companions for Explore record details and frozen model evidence, and the view of all institutions in `site/houses/` | frontend |
| `development/` | the local retrospective of the cube editions, among them the regional one ([journal](journal.md#2026-12-21-local-crash-retrospective)), and `full.py`, which builds the December graph with the coordinates already at hand ([pipeline](pipeline.md#build-a-local-full-open-site)). It is not part of the site | orchestrator |
| `reference/cube/` | the benchmark of the regesta cube ([cube-reference.md](cube-reference.md)) | orchestrator |
| `tests/` | checks per stage with small real fixtures ([testing.md](testing.md)) | owner of the tested component |

## LLM on the DHinfra cluster

The public pages of DHinfra.at (<https://dhinfra.at/gpu-cluster>, <https://dhinfra.at/policy/technical>, read 2026-11-30) describe an OpenAI-compatible chat and embedding API reached with a project key, behind a gateway that checks key validity, group budget, model access and per-model concurrency; rate limits are set per key. The cluster paper (Atzenhofer-Baumgartner et al., 2026, arXiv:2609.10552, §5.4–5.5) adds that the models are served by vLLM and that each group has daily and weekly token budgets. The named hosted models are Qwen 3.5 (397B, multimodal) and DeepSeek V4.1 Flash; smaller models are mentioned without names. Batch jobs run through Slurm on H200, RTX PRO 6000 and L40S GPUs, and the GPU cluster is reserved for CRASH from 30 November 08:00 to 1 December 18:00, with the model APIs staying available. Endpoint URL, model IDs, numeric limits, token budget and support for JSON schema output are shown only in the console. The console of the CRASH project listed on 2026-11-30 (screenshot of the human operator): `deepseek-v4.1-flash` (text, vision, tools, reasoning, 1,048,576 tokens context), `glm-5.3-flash` (text, vision, tools, reasoning, 524,288), the embedding models `qwen3-embedding-8b`, `qwen3-vl-embedding-8b`, `nemotron-3-embed-1b`, `nemotron-3-embed-8b` and `embeddinggemma-2`, and the reranker `qwen3-reranker-4b`. Default model of the project for extraction: `deepseek-v4.1-flash`; `glm-5.3-flash` serves as a second model for agreement checks. Candidates for reconciliation can be ranked with `qwen3-reranker-4b` against the record's context, always ending in a proposal.

Which of these LLMs ran in the pipeline, and which agents built and reviewed it, is recorded in [operators.md](operators.md#agents-and-llms). The benchmark sends requests through the OpenAI-compatible standard-library client in `pipeline/dhinfra.py`. The Keys rule in [CLAUDE.md](../CLAUDE.md) governs credentials. The extract stage reads frozen benchmark or sample-specific answers. The S2 release can be rebuilt offline from those archives and the frozen authority cache. See the [pipeline run order](pipeline.md#rebuild-the-expanded-s2-site).

Consequences for the pipeline: the LLM returns compact field JSON for several records per request, and code builds the JSON-LD. Which tasks an LLM takes over is measured in the benchmark, against the rule alternative and with LLM judges, before it runs at scale ([benchmark.md](benchmark.md)). The token budget decides how much of the material gets LLM extraction; the institution statements cover every record without an LLM.

## Scale

Decided under the principles (journal, 2026-11-30, "Details derived from the principles"):

- The historical S2 geographic view draws prebuilt place and time bins on Canvas 2D and fetches their records on demand. The local collection workspace reads the selected collections’ object indexes and groups the eligible records in the browser. At overview scale its geographic cube combines groups from the same place and decade. An interval crossing a decade boundary keeps its original dates. Zooming in restores the finer groups. [Workspace geography model](../site/workspace/geography-model.js)
- In the historical geographic view, the shared object type facet loads a content-addressed per-record index when the facet opens or a link applies a type. This index supplies exact memberships for aggregate marks and record details. The default view uses the compact aggregate data. The client retains the membership for the selected criterion and refreshes counts when the applicable filter scope changes. See the [site export contract](../site/DESIGN.md).
- The workspace imports the active view. Map and Space-time cube map route parameters to a shared set of geographic options. The geographic renderer uses separate modules for the role legend, camera controls and source details. Explore loads independently. [Route adapter](../site/workspace/routes.js), [geographic options](../site/workspace/geography-options.js), [controls](../site/workspace/geography-controls.js), [source details](../site/workspace/geography-evidence.js).
- In the historical view, optional content-addressed detail packs group geographic bin files. The client uses a pack for a wide selection only when every member is requested. It validates the returned bins and falls back to the individual files when a pack is absent or fails. See [testing](testing.md) for the measured paths.
- WebGL comes in only where single records are drawn as individual points at full scale, with a screen grid or a GPU id buffer for picking.

The measurements behind this, with their conditions and what they do not establish (among it the full material), are in [cube-reference.md](cube-reference.md#measured-limits): SVG ends at a few thousand points, Canvas 2D covers aggregates, and WebGL kept 770,000 synthetic points fluid on one laptop.

## Rules carried over from earlier projects

- The LLM rules of `CLAUDE.md` and [data-model.md](data-model.md#statement) (proposal only, verbatim span, recorded and frozen runs) come from Klawiter-Rescue (closed producer register, `occurs_in_source`) and Charlemagne (frozen lookups); stage 7 enforces them ([pipeline.md](pipeline.md#merge-and-validation)).
- Places keep their role, and a provider's use of a place field is recorded per provider (from Charlemagne, extended by the role table in [data.md](data.md)).
