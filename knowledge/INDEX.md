---
title: Index
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-22
generated-with: Claude Code (Opus 5.5), research coordinator; revised with Claude Fable 5.2
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Index template
  version: 0.5
  url: https://dhcraft.org/Promptotyping/templates/index.md
related: [project, plan, specification, data, field-use-analysis, api, case-catalogue, pipeline, reconciliation, architecture, data-model, relations, cube-reference, testing, benchmark, operators, journal]
---

# INDEX

For the paper, start with the [field use analysis](field-use-analysis.md) of all institutions and the count of [who fixes the meaning](data.md#who-fixes-the-meaning-of-a-date-or-a-place) in the open records. For the earlier material, see the [December selection](data.md#date-selection-in-the-december-export) and [place evidence](data.md#place-evidence-in-the-december-graph). The [November figures](data.md#reproducing-the-figures) use an earlier export. The [reader comparison](testing.md#local-evidence-pilot) has technical checks only.

## Documents

| Document | Function | Question it answers |
|---|---|---|
| [project.md](project.md) | Charter | What is the Space Time (Kulturpool) Cube, for whom, with which material and method, and where are its findings used? |
| [plan.md](plan.md) | Planning | Which principles hold, in which sample stages does the work proceed, what is decided, what is open? |
| [specification.md](specification.md) | Specification | What must graph, views and knowledge layer do, for whom, and how is Trust checked? |
| [data-model.md](data-model.md) | Specification | What is the JSON-LD contract between the stages, including provenance, storage and the judged sample? |
| [Value-level selection](../analysis/value-selection-2026-12-12.md) | Evaluation | Which disputed identifiers can be attributed to an individual source value and what coverage is lost? |
| [Place coverage](../analysis/place-coverage-2026-12-12.md) | Evaluation | Which providers and regional labels lose links, and which remaining IDs change on reversal? |
| [Decade comparisons](../analysis/decades-2026-12-12.md) | Evaluation | How do provider exclusions change the denominator and the share with a structured place? |
| [Place link replay](../analysis/place-replay-2026-12-12.md) | Analysis | What changes with candidate order or authority normalisation? |
| [Withheld links in Graz](reconciliation.md#withheld-links-in-graz) | Evaluation | Which source values have multiple authority IDs, a local ID or only a literal? |
| [Basel comparison](../analysis/value-selection-2026-12-12.md#local-visual-check) | Evaluation | Which source links survive a reversal of the shared node? Keep this answer view outside reader sessions. |
| [Interface history](../analysis/interface-history-2026-12-12.md) | Evaluation | Which questions predate the study layouts and which checks followed? |
| [Basel UI audit](../analysis/ui-audit-2026-12-12.md) | Evaluation | Which warning did Explore omit, how was it corrected and where is the source link checked? |
| [Reader kit](../analysis/reader_study.py) | Evaluation | Which German instructions, blank forms, scoring key and balanced assignments implement the pilot? |
| [Evidence study](../analysis/evidence-study-2026-12-12.md) | Evaluation | How do the [three reader cases](testing.md#local-evidence-pilot) test attribution across four records and two layouts? |
| [December date audit](../analysis/date-evidence-2026-12-12.md) | Analysis | How do selection and field roles affect the interpretation of dates? |
| [data.md](data.md) | Material | What does the holding contain, under which rights, and how are its fields used per provider? |
| [field-use-analysis.md](field-use-analysis.md) | Domain knowledge | How do all institutions say what, who, where and when, by which rules is this compared, and what can be asked across all of them? |
| [api.md](api.md) | Material | How do the Kulturpool API and the nightly export behave? |
| [case-catalogue.md](case-catalogue.md) | Material | Which patterns do the date and place values of every record follow, and which go to a rule, an LLM prompt, a placeholder or discard? |
| [relations.md](relations.md) | Domain knowledge | Which relations between records do the data support, measured how? |
| [reconciliation.md](reconciliation.md) | Domain knowledge | By which cascade of rules is a place label linked to an authority place, what does each run report, and which cases stay open? |
| [pipeline.md](pipeline.md) | Architecture | Which stages turn records into one JSON-LD graph, in which order, owned by whom? |
| [architecture.md](architecture.md) | Architecture | Which components, which LLM infrastructure, which limits of scale? |
| [cube-reference.md](cube-reference.md) | Architecture | What do we adopt, adapt or replace from the regesta space-time cube, and where are the measured rendering limits? |
| [benchmark.md](benchmark.md) | Quality assurance | How are the LLM prompts P1 to P5 scored against their rule alternatives on a sample judged by LLMs, with which models and run files? |
| [testing.md](testing.md) | Quality assurance | Which checks exist, what do they guarantee, and what is not checked? |
| [operators.md](operators.md) | Governance | Which operator owns which package and which paths, and which agents and LLMs built, reviewed and ran in the pipeline? |
| [journal.md](journal.md) | Provenance | What is open, and how did we get here? Read its section Open first. |
| [journal-archive.md](journal-archive.md) | Provenance | What was the full wording of a condensed journal entry? |

The [Collections and Search plan](collections-search-plan.md) distinguishes working sets from release-wide retrieval. The [site design](../site/DESIGN.md#collection-workspace) describes the interface and export. The [coordination board](../mission-control/board.md) records the assignments and lane closures of 30 November and 1 December 2026. The [vault home](../vault/HOME.md) introduces the generated knowledge layer, and [the data profile](data.md) explains the figures in `knowledge/figures/`. The five German figures for the talk of 28 January 2027 are described in the [field use analysis](field-use-analysis.md#figures-for-the-talk).

## Reading paths

- Start with [open work](journal.md#open), then read the [project charter](project.md), [decisions](plan.md#decisions), [requirements](specification.md) and [graph contract](data-model.md).
- For the integrated local version, the [operator synthesis](../mission-control/board.md#integrated-local-workspace-1-december-2026) brings together the data evidence, Explore and Basket checks, geographic selection and cube prototypes. The [project vault reading guide](../vault/CLAUDE.md#reading-the-workspace-evidence) connects the generated entity notes to those findings.
- To see what a point counts, open the records behind a mark and read the place role and catalogue date. The [Mahler collection example](data.md#place-coverage-in-the-full-open-workspace) accounts for the difference between objects with resolved places and objects plotted with proposals enabled. For an S2 entity note, check the graph identified in [Vault Home](../vault/HOME.md) before comparing counts with Explore.
- To see why Explore calls a place a proposal, read the [Rome record](../site/workspace/rome-evidence.json). The LLM extracted “Rom” from the title, and a rule then proposed a GND identity for that value. Compare the [reconciliation cascade](reconciliation.md#cascade) with the [browser check](../tests/site/proposal-filter-browser.cjs), which verifies that the metadata card displays both producers.
- To see why Vienna stands out in 1848, open the [publication-place case](data.md#vienna-publication-places-18401855) with the year bounds, evidence rules and count behind the cluster.
- To judge an LLM value, read its case group in [case-catalogue.md](case-catalogue.md), the prompt, judges and scores in [benchmark.md](benchmark.md) and the [judged sample](data-model.md#judged-sample).
- To see which agents and LLMs built, reviewed and ran in the pipeline, read [operators.md](operators.md#agents-and-llms). What the interface does not yet show of the graph is listed in [plan.md](plan.md#display-and-provenance).
- To see how the recorded dates are written, read the [tests of what they refer to](data.md#what-the-dates-refer-to), then the view [Institutions](../site/DESIGN.md#institutions).
- Rebuild the [published S2 demo](pipeline.md#rebuild-the-expanded-s2-site) from the frozen source and model runs. The [release record](journal.md#2026-11-30-publish-the-verified-s2-milestone) identifies the deployed revision.
- Build the [local collection workspace](pipeline.md#build-the-collection-workspace) for S2 or S3. See the [workspace export](../site/DESIGN.md#workspace-export) and [acceptance checks](testing.md#collection-workspace).
- To see where the values of each collection come from, open Provenance in the workspace. Its mosaic and the seven state styles shared by legend, mosaic and table are described in the [site design](../site/DESIGN.md#provenance-view). Then read [how its shares differ from the data profile](data.md#provenance-shares-in-the-workspace) and [what is checked](testing.md#provenance-view).
- To understand a decision, read [plan.md](plan.md#decisions), then the journal entry of its date.

## Terms

- **House**: in the field use analysis and its view, one provider label with all its records ([field-use-analysis.md](field-use-analysis.md)).
- **Case group**: in the case catalogue, a class of place or time wording defined by its signature, field and provider (for places also whether an authority URI is present); the catalogue holds tens of thousands of them. A benchmark case group aggregates catalogue groups for one prompt; it is the unit by which the judged sample is drawn and scored ([case-catalogue.md](case-catalogue.md), [benchmark.md](benchmark.md#prompts)).
- **Judged sample**: per benchmark case group a sample whose rule and LLM values LLM judges rate as supported, unsupported or contradicted, never by the producing model (two judges for a rule value, one for an LLM value); an estimate, never a confirmation ([data-model.md](data-model.md#judged-sample), [benchmark.md](benchmark.md)).
- **Cascade**: the fixed order of tiers by which every distinct place label is reconciled once, from the institution's authority link to a rest that stays open with its reason ([reconciliation.md](reconciliation.md#cascade)).
- **Knowledge layer**: the generated notes in `vault/` cover all collections in the source graph and selected places, persons, themes and periods. The [vault guide](../vault/CLAUDE.md) explains the selection.
- **kp:concerns**: what a place or time value is about, `object`, `depicted_object`, `person` or `provenance`; it decides whether the value may place a record in the cube ([data-model.md](data-model.md#statement)).
- **Kulturpool**: the Austrian cultural heritage aggregator; API at `https://api.kulturpool.at`, nightly export of all records.
- **Material**: every Kulturpool record. Kulturpool publishes all metadata under CC0; images are shown by their own rights ([plan.md](plan.md#material)).
- **OPEN**: two readings, defined in [data.md](data.md#terms). OPEN by aggregation rights (Public Domain Mark or CC0 in the aggregation's `edmRights`) selects the sample stages S0 to S3 in `data/samples/`, which the pipeline reads; image class OPEN is read from the image's own rights and decides whether an image is shown. The project's material is every record ([plan.md](plan.md#material)).
- **Origin**: who made a statement, `institution`, `authority`, `rule` or `llm-agent`; a placement takes the weakest origin along statement, link and coordinate ([data-model.md](data-model.md#statement)).
- **PROV-O and Web Annotation**: the W3C vocabularies chosen for the planned provenance migration and SHACL validation ([data-model.md](data-model.md#provenance-in-prov-o-and-web-annotation)).
- **Sample stages S0 to S3**: deterministic samples; S0 is the Graz Museum records OPEN by aggregation rights, S1 ⊂ S2 ⊂ S3 reach from 30 records per provider to the whole OPEN holding ([plan.md](plan.md#sample-stages)).
- **Space Time (Kulturpool) Cube**: the name of the whole tool, a web application with a knowledge graph and several views ([project.md](project.md#purpose)).
- **Space-time cube**: the main view of the tool, with geography on the ground plane and time on the vertical axis, ported from the regesta cube ([cube-reference.md](cube-reference.md), `site/DESIGN.md`).
- **Statement**: one claim about a record, such as a place in a role, with its source field, verbatim value, origin, producer, run and status ([data-model.md](data-model.md#statement)).
- **Trust**: the CRASH focus area asking whether a user can see why a result is there; the jury scores Check, Clarity and Limits ([project.md](project.md#context)). The project's four measures are the Trust check of [specification.md](specification.md#trust-check).
