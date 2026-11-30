# CLAUDE.md

Agent instructions for crash-hacking-26. Read the section Open at the beginning of `knowledge/journal.md` first, then `knowledge/INDEX.md`, which routes to the Promptotyping documents. Operators also read `knowledge/operators.md`, `mission-control/board.md` and their contract in `mission-control/lanes.md`.

## Rules

- The material is every Kulturpool record: metadata are CC0 for all of them, and the rights of the image decide only whether it is shown (table in `knowledge/plan.md`, Material). Every data point carries its Kulturpool id, holding institution, source link (`isShownAt`), metadata licence, image rights with URI, attribution where a CC licence asks for it, and retrieval date; a record without source link or rights statement fails stage 7.
- An LLM proposes; only a person or a registered rule confirms. Every LLM value is a verbatim span of the record text and is checked against it. Coordinates that the pipeline adds come from authority records, never from a model; coordinates an institution delivers without an authority link are kept apart as `kp:institutionGeo` and never place a record. The full contract is `knowledge/data-model.md`.
- Every statement records how it was made: origin, producer, run, verbatim value, source field, status.
- Every LLM run records model, prompt hash, temperature, seed and raw answer, and its results are frozen in a cache so that reruns need no network.
- The cluster API key and base URL are read from the environment variables `DHINFRA_API_KEY` and `DHINFRA_BASE_URL`, which the human operator sets. They never appear in the repository, a notebook, a log or a chat.
- Name Kulturpool and the holding institutions wherever results are shown, and add the DHinfra.at acknowledgement to published data and code: "The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at)."
- Each fact lives in one document; others link to it. Decisions of the human operator live only in the register of `knowledge/plan.md`.
- Every result of a work step goes to exactly one canonical place, and the lane report links it:

  | Result | Place |
  |---|---|
  | Finding about the data, with numbers, examples and figures | the owner's document in `knowledge/` (`data.md`, `api.md`, `relations.md`, `pipeline.md`), figures in `knowledge/figures/` |
  | Decision of the human operator | register in `knowledge/plan.md` |
  | Change of the contract | `knowledge/data-model.md`, through the orchestrator |
  | Knowledge about one place, person, theme, period or collection | generated note in `vault/`, never hand-edited |
  | Method or technology knowledge that holds beyond this project | proposal to the orchestrator, who writes it as an atom in the operator's Obsidian vault |
  | State of a lane, verification, what is open | the lane's report block in `mission-control/lanes.md` and its board row |
  | What happened when | `knowledge/journal.md` (orchestrator) and the commit history |

- Write only inside your package's paths (`knowledge/operators.md`). A change to `knowledge/data-model.md`, `schema/context.jsonld` or this file goes through the orchestrator.
- The templates under `templates/` stay untouched.
- Work on `main` and gather finished, verified work into few meaningful commits (one per coherent result, not per edit), each with an English imperative message, always with a pathspec (`git commit <paths> -m …`), because several operators share one index and a plain `git commit` takes their staged files too. Pushing stays with the human operator; nothing is pushed until the human operator says so.
- Use the Kulturpool API sparingly, so that the project puts no noticeable load on its servers. Work from the nightly export and local data first; call the API only for checks that the export cannot answer, one request at a time with a pause of at least one second, with `per_page` sized to need, never in parallel, and cache every answer so that a rerun sends nothing. A new harvest over the API needs the orchestrator's go.
- Harvest and build output goes to the top-level `data/` and is not versioned; fixtures for tests live in `tests/fixtures/` and are small and real.
- Run `python -m pytest -q` before committing code; the checks and what they guarantee stand in `knowledge/testing.md`. Stage 7 of the pipeline validates the whole graph and must pass.
- Technical baseline: Python standard library plus the project's pinned tools for the pipeline; a static site without runtime CDN and with vendored libraries (skill `web-style`); rendering as in `knowledge/architecture.md` (canvas aggregates, WebGL only for single points at full scale).
- Code, comments, file names, commit messages and `knowledge/` are English.
