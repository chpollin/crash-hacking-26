---
title: Architecture
project:
  name: crash-hacking-26 (Found in Space and Time)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-11-30
generated-with: Claude Code (Opus 5.5), research coordinator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Architecture template
  version: 0.4
  url: https://dhcraft.org/Promptotyping/templates/architecture.md
related: [pipeline, data-model, specification, data, api, cube-reference, operators]
---

# Architecture

A static Python pipeline turns the Kulturpool nightly export into one JSON-LD graph, and a static site without server reads a prebuilt export of it. The stages, their order, files and outputs are defined in [pipeline.md](pipeline.md), the contract between them in [data-model.md](data-model.md), the design and export contract of the site in `site/DESIGN.md`. This document holds the components with their owners, the LLM infrastructure, the scale of the interface and the rules carried over from earlier projects. Write paths per owner are fixed in [operators.md](operators.md).

## Components

| Component | Responsibility | Owner |
|---|---|---|
| `scripts/` | acquisition of the nightly export and the deterministic sample stages | orchestrator |
| `analysis/` | field, EDM and API analysis and the figures behind [data.md](data.md) and [api.md](api.md) | backend |
| `pipeline/` | one module per stage, run from `pipeline/run.py`: normalise records, clean and reconcile places, normalise time, extract places from text (rules, then LLM), merge and validate into `data/graph/<sample>/` | backend |
| `schema/` | `context.jsonld`, the JSON-LD context shared by all stages; `producers.py`, the closed producer register | orchestrator (context), backend (register) |
| `network/` | relations between records, their check against the graph, and the generated knowledge layer in `vault/` | backend |
| `site/` | the static web application (map, cube, list, records without place) and its export builder `site/build_site_data.py`, which reads only the graph | frontend |
| `reference/cube/` | the benchmark of the regesta cube ([cube-reference.md](cube-reference.md)) | orchestrator |
| `tests/` | checks per stage with small real fixtures ([testing.md](testing.md)) | owner of the tested component |

## LLM on the DHinfra cluster

The public pages of DHinfra.at (<https://dhinfra.at/gpu-cluster>, <https://dhinfra.at/policy/technical>, read 2026-11-30) describe an OpenAI-compatible chat and embedding API reached with a project key, behind a gateway that checks key validity, group budget, model access and per-model concurrency; rate limits are set per key. The cluster paper (Atzenhofer-Baumgartner et al., 2026, arXiv:2609.10552, §5.4–5.5) adds that the models are served by vLLM and that each group has daily and weekly token budgets. The named hosted models are Qwen 3.5 (397B, multimodal) and DeepSeek V4.1 Flash; smaller models are mentioned without names. Batch jobs run through Slurm on H200, RTX PRO 6000 and L40S GPUs, and the GPU cluster is reserved for CRASH from 30 November 08:00 to 1 December 18:00, with the model APIs staying available. Endpoint URL, model IDs, numeric limits, token budget and support for JSON schema output are shown only in the console. The console of the CRASH project listed on 2026-11-30 (screenshot of the human operator): `deepseek-v4.1-flash` (text, vision, tools, reasoning, 1,048,576 tokens context), `glm-5.3-flash` (text, vision, tools, reasoning, 524,288), the embedding models `qwen3-embedding-8b`, `qwen3-vl-embedding-8b`, `nemotron-3-embed-1b`, `nemotron-3-embed-8b` and `embeddinggemma-2`, and the reranker `qwen3-reranker-4b`. Default model of the project for extraction: `deepseek-v4.1-flash`; `glm-5.3-flash` serves as a second model for agreement checks. Candidates for reconciliation can be ranked with `qwen3-reranker-4b` against the record's context, always ending in a proposal.

The extract stage reaches the cluster through an OpenAI-compatible client. Key, base URL and model are read from the environment variables `DHINFRA_API_KEY`, `DHINFRA_BASE_URL` and `DHINFRA_MODEL`, which the human operator sets (`pipeline/extract.py`); without them the stage runs dry and writes only its planned requests. `.gitignore` excludes `.env` files; no value is printed, logged or committed.

Consequences for the pipeline: the LLM returns compact field JSON for several records per request, and code builds the JSON-LD. Which tasks an LLM takes over is measured against the gold standard before it runs at scale ([plan.md](plan.md), LLM benchmark). The token budget decides how much of the material gets LLM extraction; the institution statements cover every record without an LLM.

## Scale

Decided under the principles (journal, 2026-11-30, "Details derived from the principles"):

- The site draws build-time aggregates on Canvas 2D: one mark per place and time bin, records fetched per bin, so the number of marks follows the occupied place-time cells and not the number of records. Graph and export are stored in shards and tiles loaded on demand ([data-model.md](data-model.md#storage)).
- WebGL comes in only where single records are drawn as individual points at full scale, with a screen grid or a GPU id buffer for picking.

The measurements behind this, with their conditions, are in [cube-reference.md](cube-reference.md#measured-limits): SVG ends at a few thousand points, Canvas 2D covers aggregates, and WebGL kept 770,000 synthetic points fluid on one laptop. The full material of every Kulturpool record has not been measured.

## Rules carried over from earlier projects

- The LLM rules, that an LLM proposes and only a person or a validated rule confirms, that every LLM value is a verbatim span checked against the record, and that every run is recorded and frozen in a cache, are the contract of [data-model.md](data-model.md#statement) and the Rules of `CLAUDE.md`. They come from Klawiter-Rescue (closed producer register, `occurs_in_source`) and Charlemagne (frozen lookups); stage 7 enforces them ([pipeline.md](pipeline.md#merge-and-validation)).
- Places keep their role, and a provider's use of a place field is recorded per provider (from Charlemagne, extended by the role table in [data.md](data.md)).
