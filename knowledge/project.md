# Project

## Purpose

crash-hacking-26 investigates how knowledge that AI agents produce about a cultural heritage collection is represented in a knowledge layer, and how that layer organises an exploration application. The application is a space-time cube over the openly licensed records of Kulturpool. The knowledge layer is an Obsidian vault built from the two templates under `templates/`.

## Context

The project is built at CRASH 2026, the Cultural Heritage Advanced Search Hackathon (30 November and 1 December 2026, UNICORN Graz). The team presents a three-minute result on 1 December at 15:30, showing one check for its focus area. The focus area is Trust. The jury scores Check, Clarity, Limits and the comparison with all teams; a public demo link and a transfer to another team's dataset each add a point.

## Material

The Kulturpool holding across all providers. Its metadata are CC0, and preview images are shown only where the object rights allow it. [data.md](data.md) holds the size of the holding, its rights and its coverage of place and time. The Graz Museum photographs are the first slice, because every record there carries place, date, description and subjects with authority links, which makes them a reference for testing the layer before it extends to providers with sparser records.

## Architecture

```
Kulturpool API ──► frozen records ──► agents ──► knowledge layer (vault) ──► export ──► space-time cube
 (OPEN only)        data/, with         extract,    entity notes for          JSON        ground plane: place
                    retrieval time      resolve,    places, persons,                      vertical axis: time
                                        connect     periods, themes,                      point → note → record
                                                    collections; every
                                                    statement with origin
```

The records themselves stay in the data store. The vault holds the knowledge about them: entities, their coordinates and time spans, the connections between them and the origin of each statement. A vault of several hundred thousand object notes would not be workable in Obsidian, and the knowledge an agent adds lives at the level of entities, so the object level stays in the data and is referenced by identifier.

## Method

The grounded vault supplies the chain from frozen source to checked statement. The research vault supplies the conventions for entity notes, hubs and agent curation. Origin is recorded per statement with the values institution metadata, authority file and agent, and human verified is a separate state that only a person sets.

## Prior work

The Kulturpool API was explored agentically in March 2026 for an exploratory interface to the Volkskundemuseum Wien holdings (repository `chpollin/vkm-explorer`, local `DHCraft/kulturpool-demo`). That project built a static interface without a model at runtime and without a knowledge layer between data and interface.
