---
type: vault-organisation
tags: [workflow, kulturpool]
---

# CLAUDE

Rules for agents in the knowledge layer of crash-hacking-26. The repository rules in `../CLAUDE.md` and the data contract in `../knowledge/data-model.md` take precedence. Terms such as statement, origin, status and relation are defined there and in `../knowledge/relations.md`; [[Decision Log]] records why the vault has this form.

## What the vault is

One note per place, person, theme, period and collection. `python network/build_vault.py --network data/network/<S>` generates the notes from `data/network/<S>/`, which `python network/build.py --graph data/graph/<S> --source <S>` writes from the merged graph of stage 7. The folders `places/`, `persons/`, `themes/`, `periods/` and `collections/` are rebuilt on every run and are not versioned. [[HOME]] is generated as well and is versioned as the entry point. No generated note is edited by hand. Only this file, [[Decision Log]] and the notes in `decisions/` are written by people or by agents on the operator's instruction.

## Note form

| Section | Content |
|---|---|
| Frontmatter | `type` (place, person, theme, period, collection, moc), `kp-id`, `tags` (the entity type plus a scope tag: `graz-museum`, `wienbibliothek` or `kulturpool`), `status: generated`, `same-as` with origin and status, `human-verified: false`, `generated-by` |
| Summary | entity id, number of statements and records, records per collection, authority links |
| Statements | one row per statement in the assertion form of the grounded-vault template: claim, source record, source field, verbatim, origin, status, human verified; at most 50 rows with the total |
| Records | title linked to the institution's page, Kulturpool id, collection; at most 50 with the total |
| Connections | entities named in the same records with the number of shared records |
| Correspondents | persons only: letters sent and received, by the rule `letter-edge` |

Every statement row names its record, field and verbatim string. A statement without that anchor is not entered. Metadata are CC0 and may be quoted; no preview image is embedded. Kulturpool and the holding institution are named wherever results are shown, and [[HOME]] carries the DHinfra.at acknowledgement.

## Corrections

A correction, confirmation or doubt is a decision note in `decisions/`, a folder created with its first note, never an edit of a generated note. File name `YYYY-MM-DD <entity or statement> <verb>.md`; frontmatter `type: decision`, `decides` (statement or entity id), `verdict` (`confirmed`, `doubted`, `rejected`, `merge-with <id>`), `decided-by` (role), `created`; the body gives the reason with the record evidence. Only a person's decision sets `human-verified`. The build does not read decision notes yet, so a decision is recorded but changes the generated notes only once the pipeline applies it (open).

A curation round rebuilds the layer, reads the notes and the records they cite, and returns findings as a numbered list with note, id and record evidence. The operator decides by number. Accepted findings become decision notes or rule changes in `network/build.py`.

## Known error classes

- Two providers write the same string for different things, so string entities are scoped per provider and only an authority URI joins providers.
- A comma list of themes ("Burg, Schloß") looks like "Surname, Forename", so subjects become persons only in letters of the Wienbibliothek.
- A Graz Museum concept without a GND link is typed by its label (rule `graz-place-subject`), so a street or building without "Graz" in its label becomes a theme. Concepts with a GND link take their GND entity type (rule `graz-gnd-entity-type`).
- A key shared by more than 50 records (Graz, the photographer Bude) is a hub and is never expanded into record pairs.
- A period note groups records by decade; decades link no records, because the cube's time axis shows time.
