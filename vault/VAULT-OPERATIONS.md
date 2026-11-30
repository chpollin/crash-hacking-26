---
type: vault-organisation
tags: [hub, workflow]
query-topics: [vault-operations, task-types, roles, glossary]
---

# VAULT-OPERATIONS

Task types, roles and terms of the knowledge layer, adapted from `templates/research-vault/VAULT-OPERATIONS.md`. The reasons behind a rule stand in [[Decision Log]].

## Task types

| Task | Procedure |
|---|---|
| Rebuild the layer after a new harvest or graph | `python network/build.py`, then `python network/build_vault.py`, from the repository root |
| Rebuild from the pipeline's graph instead of the harvest | `python network/build.py --graph data/graph`, then `python network/build_vault.py` |
| Check a note or a folder | [[Convention Curation Round]], findings as a numbered list |
| Correct, confirm or doubt a statement | a decision note, [[Convention Entity Notes#Decisions]] |
| Merge two entities, for example a Graz theme and a place | a decision note naming both ids; the pipeline applies it, the note is not edited |

## Roles

The operator is the person accountable for the layer and owns every judgement on content. The generator (`network/build_vault.py`) is the only writer of entity notes. A curation lane is an agent that reads notes and returns numbered findings, which count as unverified until checked against `data/network/` and the Kulturpool record.

## Glossary

Statement
: One claim about a record, `kp:Statement` in `knowledge/data-model.md`: predicate, object entity, origin, status, source field, verbatim.

Assertion form
: The grounded-vault shape of a statement row: claim, source record, source field, verbatim, origin, status, human verified. The record and field are the anchor; the verbatim proves it.

Relation
: A record-record or record-group link derived by a registered rule from statements both records carry, typed `kp:samePlace`, `kp:sameCreator`, `kp:sameSubject`, `kp:samePeriod`, `kp:partOf`, `kp:references` or `kp:correspondence` as `knowledge/data-model.md` § Relation lists them (`data/network/relations.jsonl`, `groups.jsonl`, `correspondence.jsonl`).

Hub
: A key shared by more than 50 records, such as Graz or a decade. It stays an entity note and is never expanded into record pairs.

Origin
: Who made a statement: `institution`, `authority` or `llm-agent`. A relation takes the weakest origin of its basis.

Status
: `stated-by-source`, `proposal`, `doubted` or `confirmed`. Only a person or a registered rule sets `confirmed`.
