---
type: vault-organisation
tags: [workflow, kulturpool]
---

# CLAUDE

Rules for agents in the knowledge layer of crash-hacking-26. The repository rules in `../CLAUDE.md` and the data contract in `../knowledge/data-model.md` take precedence. Terms such as statement, origin, status and relation are defined there and in `../knowledge/relations.md`; [[Decision Log]] records why the vault has this form.

## What the vault is

[[HOME]] identifies the source graph and the number of records in its build. The vault includes every collection in that graph, entities named by its Graz Museum records, and correspondents meeting the generator’s threshold. Each folder has a map of content that lists its entity notes. `python network/build_vault.py --network data/network/<S>` reads the corresponding network export and regenerates these folders and HOME. An entity note counts statements and distinct catalogue records separately. For a table limited to 50 statements, the record IDs connect it to the full `records.jsonl` and supplementary `cited.jsonl` in the same network export. [Generator and selection criteria](../network/build_vault.py).

## Reading the workspace evidence

The collection counts in [[HOME]] describe S2. Its overview figures use A3, the export across all rights classes. Explore, Map and the Cube use the selected workspace release. In each view, read the active selection and its unit before comparing a number with a vault note. A collection can hold many records that mention the same place. [Data and counting units](../knowledge/data.md), [workspace build and acceptance](../knowledge/testing.md#integrated-local-full-open-checks).

To check an Explore proposal, open its metadata card and follow the marked value to its source wording. In the Albertina record for the Marcellus Theatre, the model extracts “Rom” from the title. A rule proposes the GND identity for that same word. The filter “Both on the same value” counts the record once. The identity link and its coordinates alone cannot establish what occurred at the place. [Record and frozen evidence](../site/workspace/rome-evidence.json), [filter behaviour](../tests/site/proposal-filter-browser.cjs).

- An enrichment claim needs its exact source value and field, the activity that generated it and a review status. The activity identifies the source dataset and the versioned procedure. Character offsets resolve against the individual source value. For example, an exact Getty Art & Architecture Thesaurus identifier yields drawing proposals for Keltenmuseum Hallein. The broad term “Historisches Artefakt” also occurs on documents and is insufficient on its own. [Provenance contract](../knowledge/data-model.md#provenance-in-prov-o-and-web-annotation), [type evidence](../analysis/s3-type-findings.md).
- Explore follows distinct catalogue identifiers across collections, search and Basket. The Charlemagne search and the Wiener Andachtsbild exercise retrieval, source metadata, image rights and the return to the same results. The image cube uses catalogue dating for height. A title or subject match is evidence for retrieval. A depiction or an event in Charlemagne’s life requires further evidence. [Workspace design](../site/DESIGN.md#collection-workspace), [desktop search checks](../knowledge/testing.md#collections-and-search-desktop-acceptance-1-december-2026), [image catalogue](../site/workspace/charlemagne-works.json).
- Geographic eligibility depends on the place role, with a separate option for unknown-role proposals. A reconciled place identity leaves the role open when the source does. The Gloriette case exercises that boundary. The Albertina value “1912, 2” survives as catalogue wording and yields no primary date. The object can still have a proposed map point, while the time cube requires an eligible date. A dated object can appear in the object-type cube even when it lacks coordinates. [Reference cases](../analysis/s3-redesign-cases.md), [Albertina role evidence](../analysis/albertina-place-sample.md), [cube requirements](../knowledge/specification.md#us-07-see-the-unplaced-majority).
- Correspondence requires independently traceable evidence for the writer, addressee and date. A catalogue creator can supply a writer proposal, a catalogue date can support a dated view and one catalogue identifier can refer to a bundle. Sending requires evidence for a dispatch event. The opt-in export preserves the technically checked role proposals separately. Its review status is `not-human-reviewed`. [Correspondence role evidence](../knowledge/relations.md#participant-claims-and-the-counting-unit), [scope of confirmation](../knowledge/plan.md#decisions).

The [integrated browser checks](../knowledge/testing.md#integrated-local-full-open-checks) document the image cube's date axis and the passing legacy Basket check at revision `56c63d3`.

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
