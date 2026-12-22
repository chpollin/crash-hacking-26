---
title: Project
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
  name: Project template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/project.md
related: [plan, specification, data, operators, pipeline, data-model, cube-reference]
---

# Project

## Purpose

Space Time ([Kulturpool](https://kulturpool.at/)) Cube is the name of the whole tool, a static web application that consists of a knowledge graph built from the Kulturpool records and several views on that graph. The tool serves the exploration of the Kulturpool records by place and time. It shows what the records hold when they are arranged in this way, what has to be added to bring records of different institutions into one view, and which values the institutions supplied and which a rule or an LLM (Large Language Model) added. The graph is one JSON-LD graph in which each statement records its source field, wording, producer and status ([data-model.md](data-model.md)). The views are Map, Space-time cube, Explore, Provenance and Institutions, opened from Home and Collections; the space-time cube is the main view, with geography on its floor and time on its vertical axis. What the tool must do is the [specification](specification.md).

Since 22 December 2026 the project also studies the metadata themselves. It asks how the institutions describe their objects and what can be asked across all of them ([field use analysis](field-use-analysis.md)). The result is a further view of the same tool, [Institutions](../site/DESIGN.md#institutions), which shows what a cube of place and time leaves out.

## Context

The tool was built at CRASH 2026, the Cultural Heritage Advanced Search Hackathon (30 November and 1 December 2026, UNICORN Graz), in the focus area Trust. The jury scored Check, Clarity, Limits and the comparison with all teams; a public demo link and a transfer to another team's dataset each added a point.

## Material

Every Kulturpool record, defined in [plan.md](plan.md#material). The graph and the views are built so far from the records OPEN by aggregation rights, the public demo from the sample S2 of them ([data.md](data.md#terms)). Only Institutions counts the records of all rights classes. [data.md](data.md) describes the holding, its rights and its coverage of place and time. The Graz Museum photographs are the dense reference slice S0, because every record there carries place, date, description and subjects with authority links.

## Method

The work ran as a Research Mission Control, a research coordinator and AI operators with fixed packages ([operators.md](operators.md), `mission-control/`). Which agents and LLMs built, reviewed and ran in the pipeline is recorded once, in [operators.md](operators.md#agents-and-llms). Knowledge is kept as Promptotyping documents in `knowledge/` ([INDEX.md](INDEX.md)). The Grounded Vault supplies the chain from frozen source over statement to checked claim, which the JSON-LD graph carries per statement. The [project vault](../vault/HOME.md) holds generated notes for collections and selected entities, chosen by the [vault selection rules](../vault/CLAUDE.md#what-the-vault-is). The stages are defined in [pipeline.md](pipeline.md).

## Prior work

The space-time cube was built first for the regesta of Frederick Barbarossa in `chpollin/regesta-assertive-edition`, where the dated places of issue of one ruler form an itinerary. Its cube code was ported into this project. [cube-reference.md](cube-reference.md) records what was adopted, adapted or replaced and where the regesta approach stops scaling.

The Kulturpool API was explored agentically in March 2026 for an exploratory interface to the Volkskundemuseum Wien holdings (repository `chpollin/kulturpool-demo`). That project built a static interface without a model at runtime and without a knowledge layer between data and interface.

## Downstream use

The findings of this repository are the material of a paper on CRASH 2026, of a talk for the Museumsbund Österreich in January 2027 and of a blog article, which the human operator develops in a separate repository. This knowledge base is their source. Their text and their argument are kept there and are not repeated here.
