# CLAUDE.md

Agent instructions for crash-hacking-26. Read `knowledge/INDEX.md` first; it routes to charter, data, specification and journal.

## Rules

- Use only Kulturpool records with `edmRightsReusePolicy:=OPEN` (Public Domain, CC0). Every harvested record keeps its `id`, `dataProvider`, `edmRightsName` and retrieval date.
- Every statement the search returns cites the note it rests on, and every note links to its Kulturpool record. A link or claim an agent produced is marked as agent-made until a person has checked it.
- Model output, a machine check and a human verification are three different states. Only a person sets the human state.
- Name Kulturpool and the holding institutions wherever results are shown.
- The templates under `templates/` stay untouched. The working vault is instantiated from them in its own folder once the focus is decided, and the decision is recorded in `knowledge/journal.md`.
- Harvest output goes to `data/`, which is not versioned. Scripts that produce it live in `scripts/` and run without arguments that hold credentials; the Kulturpool API needs none.
- Code, comments, file names, commit messages and `knowledge/` are English.
