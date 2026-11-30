---
type: vault-organisation
tags: [workflow, knowledge]
query-topics: [decision-log, template-combination]
---

# Decision Log

## 2026-11-30 Template combination for the knowledge layer

The vault combines `templates/research-vault` and `templates/grounded-vault`. Research-vault supplies the working mode, the entity note with connections, the controlled tags and the curation round with agents as reading lanes. Grounded-vault supplies the anchor discipline: every statement row names record, field and verbatim, and a checking state is set only by a check that ran. The grounded-vault layer chain is not copied, because the Kulturpool record already is the source with field-level anchors and one file per statement would not scale to the holding. See [[Convention Entity Notes#Origin of the form]].

## 2026-11-30 Generated notes are not edited

Entity notes are rebuilt from `data/network/` on every run. Human decisions live in separate decision notes, as `knowledge/data-model.md` requires for `kp:humanVerified`, so a rebuild never erases a decision.

## 2026-11-30 Size cap on record pairs

A key shared by more than ten records is written as one group node in `data/network/groups.jsonl` with one record-to-group relation per member (`kp:target` `kp:group/...`, as the data model allows) instead of all its pairs, because the full pair expansion up to 50 records gave 2.35 million pairs and 1.2 GB on the harvest of 2026-11-30. Keys above 50 records remain hubs.
