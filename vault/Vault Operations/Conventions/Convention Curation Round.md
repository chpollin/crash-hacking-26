---
type: knowledge
tags: [knowledge, workflow]
query-topics: [curation-round, agent-curation, findings, write-boundaries]
---

# Convention Curation Round

## Trigger

Consult for every curation or audit round over the knowledge layer and for every rule change. Adapted from the research-vault convention of the same name to a layer whose notes are generated.

## Order of a round

1. Rebuild the layer so the notes match `data/network/`.
2. Read the notes of the scope and the Kulturpool records they cite before judging. A critique made without looking is a guess.
3. Collect findings as a numbered list, each with the note, the statement or entity id and the record evidence.
4. The operator accepts, rejects or changes findings by number.
5. Accepted findings become decision notes in `decisions/` or changes to a rule in `network/build.py`, never edits of generated notes.

## Known error classes

String identity across providers
: Two providers write the same string for different things ("Karl", "Lang"). String entities are therefore scoped per provider; a cross-provider join needs an authority URI.

Subject mistaken for a person
: A comma list of themes ("Burg, Schloß") matches the "Surname, Forename" pattern. The person rule for subjects applies only to letters of providers listed in `LETTER_PROVIDERS`.

Place subject typed as theme
: A Graz Museum subject that names a street or building without "Graz" in its label falls under `theme` by the rule `graz-place-subject`. A decision note can retype it.

Hub read as relation
: A key shared by thousands of records (Graz, a decade, Bude) links everything and says nothing. It is shown as a hub, never as record pairs.

## Write boundaries

- Generated folders are written only by `network/build_vault.py`.
- Agents in a curation lane read and return findings; they do not write decision notes unless the operator instructs it for named findings.
- Rule changes in `network/build.py` go through the lane that owns `network/`; contract changes in `knowledge/data-model.md` go through the coordinator.

## Related

- [[Convention Entity Notes]]
- [[Decision Log]]
- [[CLAUDE]]
