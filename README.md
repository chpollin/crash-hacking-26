# Found in Space and Time

*(by a team of AI agents)*

crash-hacking-26 is a project for CRASH 2026, the Cultural Heritage Advanced Search Hackathon in Graz (30 November and 1 December 2026), in the focus area Trust.

## The material

Kulturpool, the Austrian cultural heritage aggregator, holds about 2.7 million records from some 180 institutions, and publishes the metadata of all of them under CC0. We use every record; whether an object's image is shown depends on the rights of that image ([knowledge/plan.md](knowledge/plan.md#material)). They range from natural history specimens and prints to townscape photographs, letters and devotional pictures. Most records carry a date. Only about a third of the institutions name a place in most of their records, the place labels run from "Europe" to a single house number, and almost no record carries coordinates (a few collections deliver them through ARCHE, MAK only for its own building). Where a place is missing, it often stands in the title or the description.

## What we build

1. A documented view of the data. We take every record from the Kulturpool nightly export, analyse its fields, and write the data structure and the behaviour of the API into the knowledge base under `knowledge/`.
2. Better places. We reconcile place names from the metadata and from titles and descriptions against GeoNames, the GND and Wikidata. Coordinates come from these authority files only.
3. Clean time. We turn the different date formats into one normalised time span per record.
4. A map with time as its vertical axis. Every record with a place and a time span becomes a point in a space-time cube, geography on the ground plane and time rising above it, built on the open-source cube of [regesta-assertive-edition](https://github.com/chpollin/regesta-assertive-edition).
5. A network. Records are linked by shared places, persons, periods and themes. Which relations the data actually support is part of the analysis.
6. A benchmark for the LLM steps. Every task an LLM takes on, such as finding places and dates in a description, has a prompt of its own, a deterministic alternative it is compared with, and a sample that two LLMs judge against the record text (an estimate, not a confirmation).

## How a user can trust it

Every point in the cube leads to its Kulturpool record, its holding institution, its source and its licence. Every place and every date records where it comes from: the institution's metadata, an authority file, a rule, or a Large Language Model (LLM) that extracted it from the text, and what it concerns (the object itself, a depicted object, a person, the provenance). Only values about the object place it. LLM values are proposals, each an exact quotation of the record text; only a person can confirm them, and LLM judges only estimate how often they hold. Six working principles guide the project ([knowledge/plan.md](knowledge/plan.md#principles)):

1. Traceable.
2. A proposal is not a confirmation.
3. Keep the meaning.
4. Show gaps and uncertainty.
5. Use what is allowed, and use it gently.
6. Measure before building.

## Data and tools

- Kulturpool export and every record ([knowledge/plan.md](knowledge/plan.md#material)). Kulturpool publishes all metadata under CC0; the object rights govern the digital objects and their preview images.
- LLMs hosted on the DHinfra.at cluster (deepseek-v4.1-flash, glm-5.3-flash, a reranker and embedding models) for extracting places and dates from text, measured in the benchmark ([knowledge/architecture.md](knowledge/architecture.md)).
- Results name Kulturpool and the holding institutions. The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at); the GPU cluster is described in Atzenhofer-Baumgartner et al. (2026), Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at, [arXiv:2609.10552](https://doi.org/10.48550/arXiv.2609.10552).

## Repository

| Path | Content |
|---|---|
| `CLAUDE.md` | rules for agents working in this repository |
| `knowledge/` | data, API, architecture, data model, operators, journal; start at `knowledge/INDEX.md` |
| `mission-control/` | the board and the lane files of the AI operators (backend and frontend, coordinated by an orchestrator) |
| `scripts/` | acquisition and sampling of the Kulturpool export |
| `analysis/` | field, EDM and API analysis |
| `pipeline/` | normalisation, place reconciliation, time spans and the merge into the JSON-LD graph |
| `network/` | relations between records and the build of the knowledge layer |
| `vault/` | the knowledge layer: one generated note per place, person, theme, period and collection |
| `site/` | the static web application with the space-time cube |
| `reference/` | benchmark of the regesta space-time cube |
| `tests/` | tests per stage with small real fixtures |
| `schema/` | JSON-LD context and producer register |
| `pitch/` | the one-pager for the CRASH pitch |
| `templates/` | Second Brain Vault and Grounded Vault templates, uninstantiated |
| `data/` | harvest and build output, not versioned, reproducible from `scripts/` and `pipeline/` |

The templates were copied on 2026-11-30 from [chpollin/second-brain-vault](https://github.com/chpollin/second-brain-vault) (`24af8a2`) and [DigitalHumanitiesCraft/grounded-vault](https://github.com/DigitalHumanitiesCraft/grounded-vault) (`e721f51`) and keep their own licence files.

## Licence

Code under MIT (`LICENSE`), documentation under CC BY 4.0. The Kulturpool records keep the rights stated in each record.
