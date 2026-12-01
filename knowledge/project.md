---
title: Project
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-01
generated-with: Claude Code (Opus 5.5), research coordinator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Project template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/project.md
related: [plan, specification, data, operators, pipeline, data-model, cube-reference]
---

# Project

## Purpose

Space Time ([Kulturpool](https://kulturpool.at/)) Cube, by a team of AI agents. crash-hacking-26 puts the records of Kulturpool on a map of Europe with time on its vertical axis, and investigates how knowledge that AI agents produce about a cultural heritage holding is represented so that every point stays traceable to its source. The agents normalise time, clean, reconcile and enrich places, and link records into a network; everything flows into one JSON-LD graph in which each statement records how it was made ([data-model.md](data-model.md)). What the artefact must do is the [specification](specification.md).

## Context

The project is built at CRASH 2026, the Cultural Heritage Advanced Search Hackathon (30 November and 1 December 2026, UNICORN Graz). The team presents a three-minute result showing one check for its focus area. The focus area is Trust. The jury scores Check, Clarity, Limits and the comparison with all teams; a public demo link and a transfer to another team's dataset each add a point.

## Material

Every Kulturpool record, defined in [plan.md](plan.md#material); [data.md](data.md) describes the holding, its rights and its coverage of place and time. The Graz Museum photographs are the dense reference slice S0, because every record there carries place, date, description and subjects with authority links.

## Method

The work runs as a Research Mission Control: an orchestrator and AI operators with fixed packages ([operators.md](operators.md), `mission-control/`). Knowledge is kept as Promptotyping documents in `knowledge/` ([INDEX.md](INDEX.md)). The Grounded Vault supplies the chain from frozen source over statement to checked claim, which the JSON-LD graph carries per statement. The [project vault](../vault/HOME.md) contains a note for each collection, each entity named in the Graz Museum slice, and each correspondent who reaches the generator’s threshold of 50 letters as sender or addressee. The [selection code](../network/build_vault.py) then counts records mentioning these entities across the source network. The stages are defined in [pipeline.md](pipeline.md).

## Prior work

The Kulturpool API was explored agentically in March 2026 for an exploratory interface to the Volkskundemuseum Wien holdings (repository `chpollin/kulturpool-demo`). That project built a static interface without a model at runtime and without a knowledge layer between data and interface. The space-time cube is ported from `chpollin/regesta-assertive-edition` ([cube-reference.md](cube-reference.md)).
