# CLAUDE.md

Agent instructions for crash-hacking-26. Read `knowledge/INDEX.md` first; it routes to charter, data, architecture, data model, operators and journal.

## Rules

- Kulturpool metadata are CC0 for every record and may be processed and published. A preview image is shown only where the object rights allow it: OPEN without conditions, CC BY and CC BY-SA with the attribution from the record. Every record keeps its `id`, `dataProvider`, object rights and retrieval date.
- An LLM proposes; only a person or a registered rule confirms. Every LLM value is a verbatim span of the record text and is checked against it. Coordinates come from authority records, never from a model. The full contract is `knowledge/data-model.md`.
- Every LLM run records model, prompt hash, temperature, seed and raw answer, and its results are frozen in a cache so that reruns need no network.
- The cluster API key and base URL are read from the environment variables `DHINFRA_API_KEY` and `DHINFRA_BASE_URL`, which the operator sets. They never appear in the repository, a notebook, a log or a chat. Data processed on the cluster stays there unless the organisers' rules allow otherwise.
- Name Kulturpool and the holding institutions wherever results are shown, and add the DHinfra.at acknowledgement to published data and code: "The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at)."
- Work packages and their write paths are fixed in `knowledge/operators.md`. Write only inside your package's paths. A change to `knowledge/data-model.md` or `schema/` goes through the coordinator.
- The templates under `templates/` stay untouched.
- Work on `main`, stage files by explicit path, commit each verified unit with an English imperative message. Pushing stays with the operator.
- Harvest and build output goes to `data/` and is not versioned; fixtures for tests live in `tests/fixtures/` and are small and real.
- Code, comments, file names, commit messages and `knowledge/` are English.
