---
title: Operators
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
related: [project, architecture, pipeline, data-model, journal]
---

# Operators

The project runs as a Research Mission Control on the agentic level. One research coordinator and two AI operators work in parallel, backend and frontend, each operator in its own Claude Code session on Opus 5.5. The board, the lane contracts and the reporting rules are in `mission-control/`. This document fixes who owns what.

## Roles

- **Research coordinator** (working address `orchestrator`). Owns the shared contracts, decides data model proposals, checks returned results against their evidence, integrates them, and keeps the board current. It does not build inside an operator's paths.
- **AI operator.** One LLM in one session with one lane. It builds, verifies and writes back its own result, and runs building and checking steps as subagents with fresh context inside its session. A check counts as independent only when an agent that took no part in building ran it.
- **Human operator.** Sets goals, approves lanes and large downloads, holds the DHinfra key, accepts content results, pushes.

## Packages

| Working address | Role title | Goal | Writes only |
|---|---|---|---|
| `backend` | Data, modelling and pipeline | analyse the records and the API, normalise time, extract and reconcile places, model the JSON-LD graph, derive the relations and build the knowledge layer, each statement with its origin | `knowledge/data.md`, `knowledge/api.md`, `knowledge/pipeline.md`, `knowledge/relations.md`, `knowledge/figures/`, `analysis/`, `pipeline/`, `network/`, `vault/`, `schema/producers.py`, `schema/shapes.ttl`, `tests/data/`, `tests/pipeline/`, `tests/network/`, `tests/fixtures/pipeline/`, `tests/fixtures/benchmark/`, `tests/fixtures/case_catalogue/` |
| `frontend` | Frontend, design and UI | build the export the site reads, the start page and the views (map, cube, list), the design and the colour system | `site/`, `tests/site/` |
| `orchestrator` | Research Coordination | contracts, board, integration, journal | `knowledge/` except the files above, `knowledge/cube-reference.md`, `reference/cube/`, `schema/context.jsonld`, `mission-control/`, `README.md`, `CLAUDE.md`, `scripts/`, `pitch/` |

`data/` is shared and not versioned. The orchestrator writes `data/raw/` (the nightly export), `data/samples/` (S0 to S3, OPEN) and `data/samples_all/` (the same stages over every record), which all operators read. Each operator writes only below its own subfolders: `data/analysis/`, `data/spacetime/`, `data/graph/`, `data/network/` and `data/benchmark/` (backend), `data/site/` (frontend). The orchestrator also writes `data/samples_all/` (every record). `data/open/` and `data/graz-museum/` are earlier API harvests kept for checks.

## Interfaces

- `backend` delivers the graph in the shape of `knowledge/data-model.md` with relations merged, a small real fixture `tests/fixtures/pipeline/graph-sample.jsonl`, and the figures in `knowledge/figures/`.
- `frontend` reads only the graph (or the fixture) through its exporter `site/build_site_data.py` and writes `site/data/`; it never changes statements.

## History

Until 2026-11-30 the work ran in five lanes, `data`, `spacetime`, `network`, `cube` and `regesta`. The human operator merged them into `backend` (data, spacetime, network; the spacetime session continues) and `frontend` (cube); `regesta` closed after its analysis went into `cube-reference.md` and an atom in the operator's vault. Their reports are in `mission-control/lanes.md` and `lanes-history.md`.

## Changes to shared contracts

`knowledge/data-model.md`, `schema/context.jsonld` and `CLAUDE.md` change only through the orchestrator. An operator that needs a change writes a proposal into its lane's report and continues with the current contract.
