# Working in crash-hacking-26

Read [open work](knowledge/journal.md#open), the [knowledge index](knowledge/INDEX.md) and the [project plan](knowledge/plan.md). Check the [active contract](mission-control/lanes.md#current-contracts) and [write ownership](knowledge/operators.md#current-sessions) before editing.

## Evidence and data access

- Keep every record eligible for study. Metadata are CC0. Apply image rights per item and name Kulturpool and the holding institution wherever results appear. Stage 7 must pass [record validation](knowledge/data-model.md#record).
- Preserve each statement’s source field, verbatim wording, origin, producer, run and status. Check model extractions against the source span. Rules and models propose. Confirmation requires a person or an explicitly adopted rule. Model judges estimate quality. Obtain coordinates from authority records. [Data contract](knowledge/data-model.md), [producer register](schema/producers.py)
- Freeze LLM runs with model, prompt hash, temperature, seed and raw answer. Use the environment for DHinfra settings. Only [the loader](pipeline/dhinfra.py) may read the ignored root `.env`; environment values take precedence. Run dry without credentials. Never expose a key in files, logs or chat.
- Use the nightly export as the primary source. For API checks and authority lookups, request sequentially, wait at least one second between requests, size pages to need and cache responses. A new API harvest requires the orchestrator’s approval. [API rules](knowledge/api.md)
- Include the exact [DHinfra acknowledgement and citation](README.md#licence-and-credits) in published data and code.

## Where work belongs

| Work | Destination |
|---|---|
| Data findings and figures | The owning document in [knowledge/](knowledge/INDEX.md) and `knowledge/figures/`. Data operators follow the data model, pipeline, reconciliation, benchmark, case catalogue, data, relations and testing documents. |
| Frontend | [Workspace design and export contract](site/DESIGN.md), [specification](knowledge/specification.md), [data model](knowledge/data-model.md), [architecture](knowledge/architecture.md), [build](knowledge/pipeline.md#build-the-collection-workspace) and [acceptance checks](knowledge/testing.md#collection-workspace). |
| Coordination | The coordinator reviews the whole knowledge base, records human decisions in the [decision register](knowledge/plan.md#decisions), history in the [journal](knowledge/journal.md), and lane status and evidence in the [contracts](mission-control/lanes.md) and [board](mission-control/board.md). |
| Entity corrections | Follow the [vault rules](vault/CLAUDE.md). Correct the source or generator. Route methods of wider use through the coordinator to the human operator’s vault. |

Keep each finding in one place and link to it from the lane report. Propose changes to `knowledge/data-model.md`, `schema/context.jsonld` and this file through the coordinator. Leave `templates/` untouched.

## Build and handoff

- Use standard-library Python for the pipeline and a static frontend with vendored dependencies. Use `rdflib` and `pyshacl` for validation. Keep small real fixtures in `tests/fixtures/` and unversioned build output in `data/`.
- Before committing code, run `python -m pytest -q` and Ruff on changed Python. Use the [test guide](knowledge/testing.md#how-to-run) for feature-specific checks.
- Work on `main`. Inspect the current diff of shared files before committing. Use explicit pathspecs and an English imperative message for each coherent change. The human operator owns pushes.
- Write project material, UI and accessible labels, CLI output, code, filenames and commits in English. Preserve source quotations, names, identifiers, frozen responses and third-party material in their original form. Label quotations in English. Keep existing shared URLs working when introducing English routes.
