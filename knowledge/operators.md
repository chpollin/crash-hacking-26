# Operators

Three AI operators build the project in parallel, each in its own session, coordinated by the research coordinator. Each package owns its write paths and codes against `knowledge/data-model.md`. Shared contracts change only through the coordinator.

| Package | Goal | Writes only | Reads |
|---|---|---|---|
| pipeline | acquire, normalise, extract with the cluster LLM, reconcile, build the JSON-LD graph | `pipeline/`, `schema/producers.py`, `tests/pipeline/`, `tests/fixtures/pipeline/`, `data/` | `knowledge/`, `schema/context.jsonld`, `scripts/` |
| layer | instantiate the knowledge layer from the templates and build entity notes from the graph | `vault/`, `layer/`, `tests/layer/` | `knowledge/`, `schema/`, `templates/`, `data/graph/` |
| site | port the space-time cube and build the bin export the cube reads | `site/`, `tests/site/` | `knowledge/`, `schema/`, `data/graph/`, `chpollin/regesta-assertive-edition` |
| coordinator | contracts, architecture, integration, journal | `knowledge/`, `schema/context.jsonld`, `README.md`, `CLAUDE.md`, `scripts/` | everything |

## Interfaces

- pipeline delivers `data/graph/*.jsonld` shards and `data/entities/*.jsonl` in the shape of `knowledge/data-model.md`, plus a small real fixture under `tests/fixtures/pipeline/graph-sample.jsonl` that layer and site use before the full graph exists.
- layer reads the graph and writes notes; it never changes the graph.
- site reads the graph or the fixture and writes `site/data/`; it never changes the graph.

## Coordination

- Each operator keeps its own section in `knowledge/journal.md` up to date: what is done, what is verified, what blocks it.
- A needed change to the data model is written as a proposal in the operator's journal section; the coordinator decides and updates `knowledge/data-model.md`.
- Each operator commits only its own paths, by explicit path, on `main`.
- Steps that need the human operator: setting `DHINFRA_API_KEY` and `DHINFRA_BASE_URL`, reading model IDs, rate limits and token budget in the DHinfra console, approving large downloads, pushing.
