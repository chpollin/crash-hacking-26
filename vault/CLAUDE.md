---
type: vault-organisation
tags: [workflow, kulturpool]
query-topics: [claude, rules, entity-notes, curation, provenance]
---

# CLAUDE

Rules for agents working in the knowledge layer of crash-hacking-26. Adapted from the research-vault template (`templates/research-vault/CLAUDE.md`) for the working mode and the curation round, and from the grounded-vault template (`templates/grounded-vault/CLAUDE.md`) for the grounding of every statement. The repository rules in `../CLAUDE.md` and the data contract in `../knowledge/data-model.md` take precedence over this file.

You work here together with the operator, who decides what is accepted. The default mode is execution. When a rule does not hold or is repeatedly bypassed, say so and propose a change; rules change only by the operator's decision. A report by another agent counts as unverified until its claims have been checked against the files.

## Session start

1. Read [[HOME]] for navigation and [[Convention Entity Notes]] for the form of a note.
2. Read [[VAULT-OPERATIONS]] for a task type, a term or a question of roles, [[TAG-TAXONOMY]] before assigning a tag.
3. For anything that touches statements, read `../knowledge/data-model.md`.

## Topography

| Folder | Purpose | Written by |
|---|---|---|
| `places/`, `persons/`, `themes/`, `periods/`, `collections/` | one entity note per entity, plus one map of content per folder | `network/build_vault.py` only |
| `decisions/` | one decision note per human decision on a statement or an entity | a person, or an agent on the operator's explicit instruction |
| `Vault Operations/` | conventions and the decision log of the vault | the operator's vault session |
| root | [[HOME]] (generated), this file, [[AGENTS]], [[VAULT-OPERATIONS]], [[TAG-TAXONOMY]] | the operator's vault session, HOME by the generator |

## Hard rules

- Generated notes are never edited by hand. They are rebuilt from `data/network/` by `python network/build.py` and `python network/build_vault.py`, and every edit is lost on the next build. A correction is a decision note in `decisions/`, see [[Convention Entity Notes#Decisions]].
- Every statement row names its source record, source field and the verbatim string it rests on (grounded-vault assertion form). A statement without that anchor is not entered.
- An LLM proposes, only a person or a registered rule confirms. `human-verified` and `kp:humanVerified` become true only through a decision note made by a person.
- Coordinates come from authority records, never from a model.
- Metadata are CC0 and may be quoted. No preview image is embedded in a note.
- Name Kulturpool and the holding institution wherever results are shown. [[HOME]] carries the DHinfra.at acknowledgement.

## Rule tiers

Hard rules above are checked by the generator and the tests in `tests/network/`. Measured rules, such as dead wikilinks and notes unreachable from [[HOME]], are a work list for a curation round. Heuristic rules, such as whether a theme should be split or merged, stay judgement and go through [[Convention Curation Round]].

## Convention index

- [[Convention Entity Notes]], the form of an entity note and of a decision note
- [[Convention Frontmatter Field Profiles]], which fields a note type carries
- [[Convention Curation Round]], how agents and the operator curate the layer
