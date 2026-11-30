# crash-hacking-26

A project for CRASH 2026, the Cultural Heritage Advanced Search Hackathon in Graz (30 November and 1 December 2026), in the focus area Trust.

## Abstract

crash-hacking-26 asks how knowledge that AI agents produce about a cultural heritage collection can be represented in a knowledge layer, so that an exploration application can be organised by it. The material is the holding of Kulturpool, the Austrian cultural heritage aggregator, whose metadata are published under CC0. Images are shown only where the object rights allow it. Most records carry a date, but few carry a place, and none carries coordinates. Places sit in titles, descriptions and subject terms instead. Agents read the records, extract places, persons, periods and themes, resolve them against authority files such as the GND and GeoNames, and write the result as an Obsidian vault of entity notes and connections. Every coordinate, date and connection in that vault records whether it comes from the institution's metadata, from an authority file or from an agent, and whether a person has checked it. The application reads the knowledge layer and places the records in a space-time cube, with geography on the ground plane and time on the vertical axis. A user who selects a point can follow it back to the entity note, the origin of its place and date, and the Kulturpool record. The check measures how many points in the cube rest on agent-made placements and whether a sample of them holds against the sources.

## Goals

1. Acquire the Kulturpool records with their full EDM metadata and keep each one with its retrieval date as the frozen source.
2. Represent agentic knowledge in a vault: entity notes for places, persons, periods, themes and collections, connections between them, and for every statement its origin as institution metadata, authority file or agent, with a separate human verified state.
3. Give places coordinates and records a normalised time span, so that the knowledge layer can drive a space-time cube.
4. Build the space-time cube as an exploration interface that reads an export of the knowledge layer and lets every point be traced to its entity note and record.
5. Check the layer in the focus area Trust: the share of points whose place or date was set by an agent, the agreement of a human-judged sample with the sources, and identical results on repeated runs.
6. Publish code and a demo that opens from a link without an account.

## Layout

| Path | Content |
|---|---|
| `CLAUDE.md` | instructions for agents working in this repository |
| `knowledge/` | project knowledge: charter, data, specification, journal; start at `knowledge/INDEX.md` |
| `scripts/` | exploration and harvesting scripts for the Kulturpool API |
| `templates/research-vault/` | Second Brain Vault template, uninstantiated |
| `templates/grounded-vault/` | Grounded Vault template, uninstantiated |
| `data/` | local harvest output, not versioned, reproducible from `scripts/` |

## Data and rights

Only records whose `edmRightsReusePolicy` is `OPEN` are used, which in Kulturpool means Public Domain or CC0. Results name Kulturpool and the holding institutions. Kulturpool data serve scientific work only.

## Templates

| Folder | Source | Commit |
|---|---|---|
| `templates/research-vault/` | [chpollin/second-brain-vault](https://github.com/chpollin/second-brain-vault) | `24af8a2` (2026-11-26) |
| `templates/grounded-vault/` | [DigitalHumanitiesCraft/grounded-vault](https://github.com/DigitalHumanitiesCraft/grounded-vault) | `e721f51` (2026-11-18) |

Both were copied on 2026-11-30 from a shallow clone of `main`, with their Git history removed. Each keeps its own licence files.

## Licence

Code under MIT (`LICENSE`), documentation under CC BY 4.0. The Kulturpool records keep the rights stated in each record.
