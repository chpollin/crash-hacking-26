# CLAUDE.md

Agent instructions for crash-hacking-26. Read `knowledge/INDEX.md` first; it routes to the Promptotyping documents. Operators also read `knowledge/operators.md`, `mission-control/board.md` and their contract in `mission-control/lanes.md`.

## Rules

- The material is every Kulturpool record whose digital object is OPEN (Public Domain or CC0). Metadata are CC0 for every record. Whether a preview image may be shown is decided by the rights of the digital object; the exact rule (rights of `isShownBy` against the record's `edmRights`) is open with the human operator, see `knowledge/plan.md`. Every record keeps its `id`, `dataProvider`, object rights and retrieval date.
- An LLM proposes; only a person or a registered rule confirms. Every LLM value is a verbatim span of the record text and is checked against it. Coordinates that the pipeline adds come from authority records, never from a model; whether institution-delivered coordinates without an authority link are kept is open with the human operator. The full contract is `knowledge/data-model.md`.
- Every statement records how it was made: origin, producer, run, verbatim value, source field, status.
- Every LLM run records model, prompt hash, temperature, seed and raw answer, and its results are frozen in a cache so that reruns need no network.
- The cluster API key and base URL are read from the environment variables `DHINFRA_API_KEY` and `DHINFRA_BASE_URL`, which the human operator sets. They never appear in the repository, a notebook, a log or a chat.
- Name Kulturpool and the holding institutions wherever results are shown, and add the DHinfra.at acknowledgement to published data and code: "The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at)."
- Each fact lives in one document; others link to it. Decisions of the human operator live only in the register of `knowledge/plan.md`.
- Write only inside your package's paths (`knowledge/operators.md`). A change to `knowledge/data-model.md`, `schema/context.jsonld` or this file goes through the orchestrator.
- The templates under `templates/` stay untouched.
- Work on `main` and commit each verified unit with an English imperative message, always with a pathspec (`git commit <paths> -m …`), because several operators share one index and a plain `git commit` takes their staged files too. Pushing stays with the human operator.
- Harvest and build output goes to the top-level `data/` and is not versioned; fixtures for tests live in `tests/fixtures/` and are small and real.
- Code, comments, file names, commit messages and `knowledge/` are English.
