# Found in Space and Time

*(by a team of AI agents)*

crash-hacking-26 is a project for CRASH 2026, the Cultural Heritage Advanced Search Hackathon in Graz (30 November and 1 December 2026), in the focus area Trust. It places the records of Kulturpool on a map of Europe with time rising above it, and shows for every point how its place and its date were made. The work is done by AI agents, an orchestrator and two operators for backend and frontend, under the direction of a human operator.

## The material

Kulturpool, the Austrian cultural heritage aggregator, held 2,662,345 records from 177 collections in its nightly export of 26 November 2026, and publishes the metadata of all of them under CC0. We use every record; whether an object's image is shown depends on the rights of that image ([knowledge/plan.md](knowledge/plan.md#material)). The records range from natural history specimens and prints to townscape photographs, letters and devotional pictures. Most carry a date, far fewer a place; the place labels run from "Europe" to a single house number, and almost none carries coordinates. Where a place is missing, it often stands in the title or the description. The holding is described in [knowledge/data.md](knowledge/data.md).

## What we build

1. **A documented view of the data.** Every record from the nightly export, its fields read against their EDM meaning, the behaviour of the API, and a catalogue of the patterns in which dates and places are written.
2. **Reconciled places.** Every distinct place label is resolved once through one fixed cascade: an authority link the institution delivers, a unique GND name, a region rule among GND homonyms, Wikidata, and a rest that stays open with its reason. Each run reports which share each tier resolved. Coordinates come from GND, GeoNames and Wikidata only ([knowledge/reconciliation.md](knowledge/reconciliation.md)).
3. **Clean time.** The date fields are parsed into one normalised time span per record, with the original wording, an EDTF form and a role (creation, publication, depicted time and others).
4. **One graph.** Everything flows into one JSON-LD graph in which every statement records how it was made, expressed in PROV-O and W3C Web Annotation and checked by SHACL shapes ([knowledge/data-model.md](knowledge/data-model.md)).
5. **Views.** A map of Europe with a time band, a space-time cube with geography on the ground plane and time on the vertical axis, a view of the records without a place, and a detail panel that opens every record to its source. Images are shown through IIIF where the rights allow. The cube builds on the open-source cube of [regesta-assertive-edition](https://github.com/chpollin/regesta-assertive-edition).
6. **A network.** Records are linked by shared creators, places, subjects, collecting events and correspondence, as far as the data support it ([knowledge/relations.md](knowledge/relations.md)).
7. **An LLM benchmark.** Every task a Large Language Model (LLM) may take on, such as finding places and dates in a description or choosing among authority candidates, has a prompt of its own and is compared with the rule that would otherwise decide. Samples are judged against the record text by LLMs other than the one that produced the value; their verdicts are estimates, not confirmations ([knowledge/benchmark.md](knowledge/benchmark.md)).

## How a user can trust it

Every point leads to its Kulturpool record, its holding institution, its source and its licence. Every place and every date says who made it (the institution, an authority file, a rule or an LLM), from which wording, and what it concerns (the object itself, a depicted object, a person, the provenance); only values about the object place it. What the sources state or an authority resolves is shown by default, proposals from text rules and LLMs can be switched on. An LLM value quotes the record exactly and stays a proposal: only a person can confirm it, and LLM judges only estimate how often such values hold. Records without place or date are part of the result and have a view of their own. Because the provenance is written in standard vocabularies, anyone can check it with standard RDF tools, and a rerun from the frozen caches gives the same graph.

Six working principles guide the project ([knowledge/plan.md](knowledge/plan.md#principles)): traceable; a proposal is not a confirmation; keep the meaning; show gaps and uncertainty; use what is allowed, and use it gently; measure before building.

## Data and tools

- The Kulturpool nightly export as source; the Kulturpool API only for checks, sequential and cached.
- GND (through lobid), Wikidata and GeoNames for places and coordinates; IIIF image services and manifests as the institutions deliver them.
- LLMs hosted on the DHinfra.at cluster for extraction, candidate choice and judging ([knowledge/architecture.md](knowledge/architecture.md#llm-on-the-dhinfra-cluster)).
- A Python pipeline and a static web application without server or runtime CDN.

## Repository

| Path | Content |
|---|---|
| `CLAUDE.md` | instructions for the agents working in this repository |
| `knowledge/` | the project's knowledge base; start at `knowledge/INDEX.md` |
| `mission-control/` | board, lane contracts and reports of the AI operators |
| `scripts/` | acquisition of the export, the API harvests for checks, and the deterministic samples |
| `analysis/` | field, EDM and API analysis, the case catalogue and the figures in `knowledge/figures/` |
| `pipeline/` | normalisation, place cleaning and reconciliation, time spans, text extraction, IIIF probe, and the merge into the validated JSON-LD graph |
| `network/` | relations between records and the build of the knowledge layer |
| `schema/` | JSON-LD context and producer register |
| `vault/` | the knowledge layer: one generated note per place, person, theme, period and collection (the notes are generated and not versioned; `HOME.md`, the vault rules and its decision log are) |
| `site/` | the static web application and its export builder |
| `reference/` | measurements of the regesta space-time cube at scale |
| `tests/` | tests per stage with small real fixtures |
| `pitch/` | the one-pager for the CRASH pitch |
| `templates/` | the Grounded Vault and Second Brain (research vault) templates, uninstantiated, with their own licence files |
| `data/` | harvest and build output, not versioned, reproducible from `scripts/` and `pipeline/` |

The templates were copied on 2026-11-30 from [chpollin/second-brain-vault](https://github.com/chpollin/second-brain-vault) (`24af8a2`) and [DigitalHumanitiesCraft/grounded-vault](https://github.com/DigitalHumanitiesCraft/grounded-vault) (`e721f51`).

## Licence

Code under MIT (`LICENSE`), documentation under CC BY 4.0. The Kulturpool records keep the rights stated in each record; the templates keep their own licences.

## Acknowledgement

Data: Kulturpool and the holding institutions named in each record; metadata under CC0. The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at). The GPU cluster is described in Atzenhofer-Baumgartner et al. (2026), Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at, [arXiv:2609.10552](https://doi.org/10.48550/arXiv.2609.10552).
