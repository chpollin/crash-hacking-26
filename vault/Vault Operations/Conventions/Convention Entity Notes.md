---
type: knowledge
tags: [knowledge, workflow]
query-topics: [entity-note, assertion-form, decision-note, grounding]
---

# Convention Entity Notes

## Trigger

Consult before reading a generated note as evidence, before changing the generator, and before writing a decision note.

## Origin of the form

The note combines two templates. From the research-vault template (`Template Concept Note`, `Convention Curation Round`) it takes one note per entity with summary, connections and related links, the closed tag vocabulary and the curation round run by the operator with agents as reading lanes. From the grounded-vault template (`knowledge/schema.md` § Assertion) it takes the rule that every statement carries a resolvable anchor and that checking states are set only by a check that ran.

The grounded-vault chain `sources → markdown → distillates → assertions → output` is not copied. The Kulturpool record is the source and the source field its anchor, so the distillate layer has nothing to add, and one file per assertion would mean hundreds of thousands of files. Each statement is therefore one table row in the note of its object entity, in the assertion form.

## Sections of an entity note

| Section | Content |
|---|---|
| Frontmatter | `type`, `kp-id`, `tags`, `status: generated`, `same-as` (authority URI with origin and status), `human-verified: false`, `generated-by` |
| Summary | entity id, number of statements and records, records per collection, authority links |
| Statements | one row per statement: claim, source record, source field, verbatim, origin, status, human verified; at most 50 rows with the total |
| Records | title linked to the institution's page (`isShownAt`), Kulturpool id, collection; at most 50 with the total |
| Connections | entities named in the same records, with the number of shared records; wikilink where the entity has a note |
| Correspondents | persons only: letters sent to and received from, by the rule `letter-edge` |
| Related | the folder's map of content and [[HOME]] |

## Status mapping

| Data model | Grounded vault | Meaning here |
|---|---|---|
| `stated-by-source` | `grounded` | the verbatim stands in the named field of the record |
| `confirmed` by a registered rule | `validated` | a rule in `network/build.py` RULES checked it |
| `kp:humanVerified: true` | `verified` | a person decided, recorded in a decision note |
| `doubted` | `contested` | a person or rule raised a conflict |

## Decisions

A person's decision is a separate note in `decisions/`, never an edit of a generated note. File name `YYYY-MM-DD <entity or statement> <verb>.md`, frontmatter `type: decision`, `tags: [decision, <entity tag>]`, `decides` (the statement or entity id), `verdict` (`confirmed`, `doubted`, `rejected`, `merge-with <id>`), `decided-by` (role), `created`. The body states the reason with the record evidence. The pipeline reads decision notes and sets `kp:humanVerified` and `kp:status`; the next build shows the result.

## Scope of the generated layer

All entities named by the Graz Museum slice, one collection note per provider in `data/open/` and the Graz Museum, and every Wienbibliothek person with at least 50 letters as sender or addressee. Other entities exist in `data/network/entities.jsonl` and appear as plain text in connections.

## Related

- [[Convention Frontmatter Field Profiles]]
- [[Convention Curation Round]]
- [[CLAUDE]]
