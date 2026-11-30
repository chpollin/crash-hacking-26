# Operators

The project runs as a Research Mission Control on the agentic level. One research coordinator and five AI operators work in parallel, each operator in its own Claude Code session on Opus 5.5. The board, the lane contracts and the reporting rules are in `mission-control/`. This document fixes who owns what.

## Roles

- **Research coordinator** (working address `orchestrator`). Owns the shared contracts, decides data model proposals, checks returned results against their evidence, integrates them, and keeps the board current. It does not build inside an operator's paths.
- **AI operator.** One LLM in one session with one lane. It builds, verifies and writes back its own result, and runs building and checking steps as subagents with fresh context inside its session. A check counts as independent only when an agent that took no part in building ran it.
- **Human operator.** Sets goals, approves lanes and large downloads, holds the DHinfra key, accepts content results, pushes.

## Packages

| Working address | Role title | Goal | Writes only |
|---|---|---|---|
| `data` | Data and API | analyse the harvested records field by field and document the data structure and the API | `knowledge/data.md`, `knowledge/api.md`, `knowledge/figures/`, `analysis/`, `tests/data/` |
| `spacetime` | Place and Time | normalise time spans, extract and reconcile places, give every record a place with coordinates and a time span where the sources allow it, each with its origin | `knowledge/pipeline.md`, `pipeline/`, `schema/producers.py`, `tests/pipeline/`, `tests/fixtures/pipeline/` |
| `network` | Relations and Knowledge Layer | find which relations between records the data support, model them, and build the network and the knowledge layer from the place, time and entity statements | `knowledge/relations.md`, `network/`, `vault/`, `tests/network/` |
| `cube` | Space-Time Cube | port the cube, build the aggregated export it reads, and show places, time, network and origin | `site/`, `tests/site/` |
| `regesta` | Cube Reference Analysis | analyse technology and architecture of the regesta-assertive-edition cube and propose adaptation, optimisation and improvement | `knowledge/cube-reference.md`, `reference/cube/` |
| `orchestrator` | Research Coordination | contracts, board, integration, journal | `knowledge/` except the files above, `schema/context.jsonld`, `mission-control/`, `README.md`, `CLAUDE.md`, `scripts/`, `pitch/` |

`data/` is shared and not versioned. The orchestrator writes `data/raw/` (the nightly export), `data/samples/` (S0 to S3, OPEN) and `data/samples_licensed/` (the same stages over the widened material), which all operators read. Each operator writes only below its own subfolders: `data/analysis/` (data), `data/spacetime/` and `data/graph/` (spacetime), `data/network/` (network), `data/site/` (cube). `data/open/` and `data/graz-museum/` are earlier API harvests kept for checks.

## Interfaces

- `data` delivers the field inventory and the API description first, because the other three build on it.
- `spacetime` delivers records with normalised place and time statements in the shape of `knowledge/data-model.md`, and early a small real fixture `tests/fixtures/pipeline/graph-sample.jsonl`.
- `network` reads the statements and delivers relations and the vault; it never changes them.
- `cube` reads statements and relations, or the fixture before they exist, and writes `site/data/`.

## Changes to shared contracts

`knowledge/data-model.md`, `schema/context.jsonld` and `CLAUDE.md` change only through the orchestrator. An operator that needs a change writes a proposal into its lane's report and continues with the current contract.
