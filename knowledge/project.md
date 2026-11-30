# Project

## Purpose

Found in Space and Time, by a team of AI agents. crash-hacking-26 puts the openly licensed records of Kulturpool into a space-time cube, a map of Central Europe with time on its vertical axis, and investigates how knowledge that AI agents produce about a cultural heritage holding is represented so that every point stays traceable to its source. The agents normalise time, clean, reconcile and enrich places, and link records into a network; everything flows into one JSON-LD graph in which each statement records how it was made.

## Context

The project is built at CRASH 2026, the Cultural Heritage Advanced Search Hackathon (30 November and 1 December 2026, UNICORN Graz). The team presents a three-minute result on 1 December at 15:30, showing one check for its focus area. The focus area is Trust. The jury scores Check, Clarity, Limits and the comparison with all teams; a public demo link and a transfer to another team's dataset each add a point.

## Material

All Kulturpool records whose digital objects carry an admitted licence, defined in [plan.md](plan.md#material): first OPEN (Public Domain or CC0), since 2026-11-30 also CC BY, CC BY-SA, CC BY-NC and CC BY-NC-SA. Kulturpool publishes all metadata under CC0. [data.md](data.md) describes the holding, its rights and its coverage of place and time. The Graz Museum photographs are the first slice (S0), because every record there carries place, date, description and subjects with authority links.

## Method

The work runs as a Research Mission Control: a coordinator and AI operators with fixed packages ([operators.md](operators.md), `mission-control/`). Knowledge is kept as Promptotyping documents in `knowledge/`. The Grounded Vault supplies the chain from frozen source over statement to checked claim, which the JSON-LD graph carries per statement. The Second Brain Vault supplies the knowledge layer in `vault/`, one note per place, person, theme, period and collection, generated from the graph. The stages are defined in [pipeline.md](pipeline.md), the contract in [data-model.md](data-model.md).

## Prior work

The Kulturpool API was explored agentically in March 2026 for an exploratory interface to the Volkskundemuseum Wien holdings (repository `chpollin/kulturpool-demo`). That project built a static interface without a model at runtime and without a knowledge layer between data and interface. The space-time cube is ported from `chpollin/regesta-assertive-edition` ([cube-reference.md](cube-reference.md)).
