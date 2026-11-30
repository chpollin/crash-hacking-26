# Project

## Purpose

crash-hacking-26 builds an Obsidian vault from openly licensed Kulturpool records and a search on that vault whose every answer can be traced to the records it rests on. The vault is curated by an agent, and each connection it adds carries its origin: taken from the metadata, proposed by the agent, or checked by a person.

## Context

The project is built at CRASH 2026, the Cultural Heritage Advanced Search Hackathon (30 November and 1 December 2026, UNICORN Graz). The team presents a three-minute result on 1 December at 15:30, showing one check for its focus area. The focus area is Trust. The jury scores Check, Clarity, Limits and the comparison with all teams; a public demo link and a transfer to another team's dataset each add a point.

## Material

Records from the Kulturpool API with `edmRightsReusePolicy:=OPEN`. The focus collection is the Graz Museum: Leopold Bude's photographs of the Graz townscape from the late nineteenth century, every record with creator, description and subjects, small enough to harvest and model completely. The reasons are in [data.md](data.md). A second collection, such as the Wiener Filmarchiv der Arbeiterbewegung or the Volkskundemuseum Wien, can serve to show that the pipeline transfers. The event also provides a Kulturpool sample with ready-made image and text vectors, usable for comparison.

## Method

The two knowledge structures under `templates/` divide the work. The grounded vault holds the chain from the frozen API record to the verified assertion. The research vault conventions organise object notes, hubs and agent-proposed connections on top of it. The working vault is instantiated once the focus is decided.

## Prior work

The Kulturpool API was explored agentically in March 2026 for an exploratory interface to the Volkskundemuseum Wien holdings (repository `chpollin/vkm-explorer`, local `DHCraft/kulturpool-demo`). That project built a static interface without a model at runtime. This project adds the model to the search itself and checks its answers.
