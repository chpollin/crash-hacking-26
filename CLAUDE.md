# CLAUDE.md

Agent instructions for crash-hacking-26, "Found in Space and Time (by a team of AI agents)". Current work is recorded in [the journal](knowledge/journal.md#open). Read the [current contracts](mission-control/lanes.md#current-contracts) and [operator ownership](knowledge/operators.md#current-sessions) for active assignments. The [mission-control handover](mission-control/handover/) documents the earlier backend and frontend collaboration.

## Read order

Everyone: the section Open of `knowledge/journal.md`, `knowledge/INDEX.md`, then `knowledge/plan.md` (Principles, Material, Decisions). Then by role:

| Role | Reads next |
|---|---|
| Data Operator | `knowledge/data-model.md`, `pipeline.md`, `reconciliation.md`, `benchmark.md`, `case-catalogue.md`, `data.md`, `relations.md`, `testing.md`; its contract in `mission-control/lanes.md` |
| Both frontend operators | [Current workspace design](site/DESIGN.md#collection-workspace), [build](knowledge/pipeline.md#build-the-collection-workspace), [desktop acceptance](knowledge/testing.md#collection-workspace), `knowledge/specification.md`, `knowledge/data-model.md` and `knowledge/architecture.md` |
| Research Coordinator | `mission-control/board.md`, `mission-control/lanes.md`, `knowledge/operators.md`, the whole of `knowledge/` |

## Rules

- **Material and image rights.** Every Kulturpool record is material; metadata are CC0, and the rights of the image decide only whether it is shown. The table and the fields every data point carries stand in `knowledge/plan.md` › Material, the record contract in `knowledge/data-model.md` › Record; stage 7 refuses a record without them.
- **LLM proposes, only a person confirms, LLM judges estimate.** Rules and LLMs propose (principle 2 in `plan.md`). An LLM value is a verbatim span of the record text and is checked against it. `confirmed` is set only by a person or by a rule the human operator has adopted, and none is adopted (`ADOPTED_RULES` in `schema/producers.py` is empty). LLM judges rate samples as estimates and change no status (`plan.md` › LLM judges, `knowledge/benchmark.md`). Coordinates come from authority records only.
- **Provenance per statement.** Every statement records origin, producer, run, source field, verbatim value and status; every LLM run records model, prompt hash, temperature, seed and raw answer and is frozen in a cache, so a rerun needs no network. The contract is `knowledge/data-model.md`.
- **Keys.** The pipeline reads `DHINFRA_BASE_URL`, `DHINFRA_API_KEY` and `DHINFRA_MODEL` (and optionally `DHINFRA_JSON_SCHEMA=1`) from the process environment, which the human operator sets. One place may also read them from the gitignored `.env` in the repository root: the stdlib loader in `pipeline/dhinfra.py`, where the process environment takes precedence and no value is ever printed, logged or written. Without key and URL the stage runs dry. `.gitignore` excludes `.env` and `.env.*`. No key appears in the repository, a notebook, a log or a chat.
- **API load.** The nightly export is the source and the Kulturpool API serves checks only: one request at a time with at least one second pause, `per_page` sized to need, never in parallel, every answer cached so a rerun sends nothing. A new harvest over the API needs the orchestrator's go. Authority services (lobid-GND, Wikidata, GeoNames) are called the same way and frozen under `data/spacetime/cache/`.
- **Acknowledgement.** Name Kulturpool and the holding institutions wherever results are shown. Published data and code carry: "The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at)." and cite the cluster paper, Atzenhofer-Baumgartner et al. (2026), Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at, arXiv:2609.10552.
- **One fact, one place.** Each fact lives in one document and others link to it. Decisions of the human operator live only in the register of `knowledge/plan.md`.
- **Result placement.** Every result goes to exactly one place, and the lane report links it:

  | Result | Place |
  |---|---|
  | Finding about the data, with numbers, examples and figures | the owner's document in `knowledge/` (`data.md`, `api.md`, `case-catalogue.md`, `relations.md`, `pipeline.md`, `reconciliation.md`, `benchmark.md`), figures in `knowledge/figures/` |
  | Decision of the human operator | register in `knowledge/plan.md` |
  | Change of the contract | `knowledge/data-model.md`, through the orchestrator |
  | Design and export contract of the site | `site/DESIGN.md` (frontend) |
  | Knowledge about one place, person, theme, period or collection | generated note in `vault/`, never hand-edited |
  | Method knowledge that holds beyond this project | proposal to the orchestrator, who hands it to a vault session of the human operator |
  | State of a lane, verification, what is open | the active contract and its evidence in `mission-control/lanes.md` and its board row |
  | What happened when | `knowledge/journal.md` (orchestrator) and the commit history |

- **Write paths.** Write only inside your package's paths (`knowledge/operators.md`). `knowledge/data-model.md`, `schema/context.jsonld` and this file change only through the orchestrator; an operator proposes in its lane report. `templates/` stays untouched.
- **Commits.** Work on `main`. Gather finished, verified work into few commits, one per coherent result, English and imperative, always with a pathspec (`git commit <paths> -m …`), because several sessions share one index. Before committing a shared file (`knowledge/plan.md`, `journal.md`, `mission-control/`), read its current diff so that no one else's change is taken along or lost. Nothing is pushed; pushing stays with the human operator.
- **Tests.** Run `python -m pytest -q` before committing code, and ruff on changed Python. What the checks guarantee stands in `knowledge/testing.md`; stage 7 validates the whole graph and must pass. Fixtures in `tests/fixtures/` are small and real; harvest and build output goes to `data/`, which is not versioned.
- **Technical baseline.** Python standard library plus the tools named here for the pipeline (pytest and ruff; `rdflib` and `pyshacl` for validation only), not yet pinned in a file. A static site without server and without runtime CDN, with vendored libraries (skill `web-style`); rendering as in `knowledge/architecture.md` › Scale.
- **Project language.** Use English throughout project-authored material, including the interface and its accessible names, CLI output, generated reports, documentation, code, comments, filenames and commit messages. Preserve source wording, institutional and personal names, authority identifiers, frozen responses and third-party materials in their original form. Label source quotations in English. Use English for new public URLs and continue resolving existing shared links.
