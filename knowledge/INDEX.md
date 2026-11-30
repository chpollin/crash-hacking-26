---
title: Index
project:
  name: crash-hacking-26 (Found in Space and Time)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-11-30
generated-with: Claude Code (Opus 5.5), research coordinator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Index template
  version: 0.5
  url: https://dhcraft.org/Promptotyping/templates/index.md
related: [project, plan, specification, data, api, case-catalogue, pipeline, reconciliation, architecture, data-model, relations, cube-reference, testing, benchmark, operators, journal]
---

# INDEX

Knowledge base of crash-hacking-26, following the Promptotyping document functions. It serves the human operator, the AI operators and anyone checking a result of the project; it points to the documents and holds the shared terms, and the documents hold the content.

## Documents

| Document | Function | Question it answers |
|---|---|---|
| [project.md](project.md) | Charter | What is this project, for whom, with which material and method? |
| [plan.md](plan.md) | Planning | Which principles hold, in which sample stages does the work proceed, what is decided, what is open? |
| [specification.md](specification.md) | Specification | What must graph, cube and knowledge layer do, and how is Trust checked? |
| [data-model.md](data-model.md) | Specification | What is the JSON-LD contract between the stages, including provenance, storage and the gold standard format? |
| [data.md](data.md) | Material | What does the holding contain, under which rights, and how are its fields used per provider? |
| [api.md](api.md) | Material | How do the Kulturpool API and the nightly export behave? |
| [case-catalogue.md](case-catalogue.md) | Data | Which patterns do the date and place values of every record follow, and which go to a rule, an LLM prompt, a placeholder or discard? |
| [relations.md](relations.md) | Domain knowledge | Which relations between records do the data support, measured how? |
| [reconciliation.md](reconciliation.md) | Domain knowledge | By which cascade of rules is a place label linked to an authority place, what does each run report, and which cases stay open? |
| [pipeline.md](pipeline.md) | Architecture | Which stages turn records into one JSON-LD graph, in which order, owned by whom? |
| [architecture.md](architecture.md) | Architecture | Which components, which LLM infrastructure, which limits of scale? |
| [cube-reference.md](cube-reference.md) | Architecture | What do we adopt, adapt or replace from the regesta space-time cube, and where are the measured rendering limits? |
| [testing.md](testing.md) | Quality assurance | Which checks exist, what do they guarantee, and what is not checked? |
| [benchmark.md](benchmark.md) | Architecture | How are the LLM prompts P1 to P5 scored against their rule alternatives on the gold standard, with which models and run files? |
| [operators.md](operators.md) | Governance | Which operator owns which package and which paths? |
| [journal.md](journal.md) | Provenance | What is open, and how did we get here? Read its section Open first. |

Outside this folder: `site/DESIGN.md` (design and export contract of the cube), `mission-control/` (board, lane contracts and reports), `vault/HOME.md` (knowledge layer), `knowledge/examples/` (ten records for modelling), `knowledge/figures/` (figures of the holding).

## Reading paths

- **Onboarding.** journal.md › Open, project.md, plan.md, specification.md, data-model.md: what is open, what the project is, what is decided, what it must do and in which shape.
- **Checking a point in the cube.** data-model.md (statement, origin, placement), pipeline.md (which stage made it), testing.md (what is checked): the chain from the point back to its record.
- **Understanding a decision.** plan.md › Decisions, then the journal entry of its date.

## Terms

- **Case group**: a class of place or time wording, defined by its signature, field and provider (for places also whether an authority URI is present); the unit by which the gold standard is drawn and the benchmark is scored ([case-catalogue.md](case-catalogue.md)).
- **Gold standard**: values the human operator has judged per record in the LLM-Labor view, stored as confirmed decisions; the yardstick of the benchmark and Trust check 3 ([data-model.md](data-model.md#gold-standard), [plan.md](plan.md#decisions)).
- **Knowledge layer**: the generated notes in `vault/`, one per place, person, theme, period and collection.
- **kp:concerns**: what a place or time value is about, `object`, `depicted_object`, `person` or `provenance`; it decides whether the value may place a record in the cube ([data-model.md](data-model.md#statement)).
- **Kulturpool**: the Austrian cultural heritage aggregator; API at `https://api.kulturpool.at`, nightly export of all records.
- **Material**: every Kulturpool record. Kulturpool publishes all metadata under CC0; images are shown by their own rights ([plan.md](plan.md#material)).
- **OPEN**: records whose digital object is Public Domain or CC0; the basis of the sample stages so far.
- **Origin**: who made a statement: `institution` (the record carries the value), `authority` (resolved against GND, GeoNames or Wikidata), `rule` (a deterministic rule found the value in text or made the authority link) or `llm-agent` (a model extracted or linked it). A placement takes the weakest origin along statement, link and coordinate; human verified is a separate state set only by a person ([data-model.md](data-model.md#statement)).
- **PROV-O and Web Annotation**: the W3C vocabularies in which the graph expresses how each value was made and where it stands in the record, checked by SHACL shapes ([data-model.md](data-model.md#provenance-in-prov-o-and-web-annotation)).
- **Sample stages S0 to S3**: deterministic samples; S0 is the whole Graz Museum, S1 ⊂ S2 ⊂ S3 reach from 30 records per provider to the whole OPEN holding ([plan.md](plan.md#sample-stages)).
- **Space-time cube**: the exploration interface, with geography on the ground plane and time on the vertical axis.
- **Statement**: one claim about a record, such as a place in a role, with its source field, verbatim value, origin, producer, run and status.
- **Trust**: the CRASH focus area asking whether a user can see why a result is there; the jury scores Check, Clarity and Limits.
