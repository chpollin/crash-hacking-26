# Found in Space and Time

*(by a team of AI agents)*

crash-hacking-26 is a project for CRASH 2026, the Cultural Heritage Advanced Search Hackathon in Graz (30 November and 1 December 2026), in the focus area Trust. It places the records of Kulturpool on a map of Europe with time rising above it, and shows for every point how its place and its date were made. The question behind it is how knowledge that AI agents produce about a cultural heritage holding can be represented so that every point stays traceable to its source.

The first day's work was done by AI agents, a research coordinator and two operators for backend and frontend, under the direction of a human operator. That collaboration ended on the evening of 30 November 2026. Its final state and the open work are recorded in [mission-control/handover/](mission-control/handover/).

## The material

Kulturpool, the Austrian cultural heritage aggregator, held 2,662,345 records from 177 providers in its nightly export of 26 November 2026, and publishes the metadata of all of them under CC0. Every record is material of the project. The graph and the site are built so far from deterministic samples of the records that are OPEN by the rights of their aggregation ([knowledge/plan.md](knowledge/plan.md#sample-stages)). The records range from natural history specimens and prints to townscape photographs, letters and devotional pictures. Most carry a date, far fewer a place. The place labels run from "Europe" to a single house number, almost none carries coordinates, and where a place is missing it sometimes stands in the title or the description. The holding is described in [knowledge/data.md](knowledge/data.md).

Whether an image is shown depends on the rights of that image, read from `isShownBy`, else the preview, else the aggregation, with the most restrictive part of a combined statement deciding ([knowledge/plan.md](knowledge/plan.md#material)).

| Image rights | Shown |
|---|---|
| Public Domain Mark, CC0, NoC-NC | yes |
| CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA | yes, with an attribution line |
| licences with a no-derivatives clause | only unchanged |
| InC, InC-EDU, NKC, other or missing | no, a link to the institution's page only |

"OPEN" has two readings in this project, the rights of the aggregation and the rights of the image, and they differ for a large part of the holding ([knowledge/data.md](knowledge/data.md#terms)).

## What we build

1. A documented view of the data. Every record of the nightly export, its fields read against their EDM meaning, the behaviour of the API, and a catalogue of the patterns in which dates and places are written ([knowledge/case-catalogue.md](knowledge/case-catalogue.md)).
2. Reconciled places. Every distinct place label is resolved once through one fixed cascade, from an authority link the institution delivers, through a unique GND name, a region rule among GND homonyms and Wikidata, to a rest that stays open with its reason. The Wikidata tier so far supplies coordinates through the GND link, and each run reports what the tiers built so far resolved. Coordinates come from GND, GeoNames and Wikidata only ([knowledge/reconciliation.md](knowledge/reconciliation.md)).
3. Clean time. The date fields are parsed into normalised time spans with the original wording, an EDTF form and a role (creation, publication, depicted time and others). One primary span per record places it on the time axis ([knowledge/pipeline.md](knowledge/pipeline.md)).
4. One graph. Everything flows into one JSON-LD graph in which every statement records who made it, from which wording and with what status ([knowledge/data-model.md](knowledge/data-model.md)). The contract also defines provenance in PROV-O and W3C Web Annotation with SHACL shapes, and storage in shards per institution.
5. Views. A map of Europe with a time band, a space-time cube with geography on the ground plane and time on the vertical axis, a view of the records without a place, and a detail panel that opens every record to its source. A semantic zoom changes the unit of a mark from country and region through city and district to street and record, and a coarse record stays as a ring "somewhere in X". Preview images are shown where the rights allow, and IIIF deep zoom is planned ([site/DESIGN.md](site/DESIGN.md)). The cube builds on the open-source cube of [regesta-assertive-edition](https://github.com/chpollin/regesta-assertive-edition).
6. A network. Records are linked by shared creators, places, subjects, part-whole relations and correspondence, as far as the data support it ([knowledge/relations.md](knowledge/relations.md)).
7. An LLM benchmark. Every task a Large Language Model (LLM) may take on, such as finding places and dates in a description or choosing among authority candidates, has a prompt of its own and is compared with the rule that would otherwise decide. Samples are judged against the record text by LLMs other than the one that produced the value. A rule value gets both models as judges, an LLM value only the model that did not produce it. The verdicts are labelled as LLM judgements and are estimates, never confirmations ([knowledge/benchmark.md](knowledge/benchmark.md)).

## How a user can trust it

Every point leads to its Kulturpool record, its holding institution, its source and its licence. Every place and every date says who made it (the institution, an authority file, a rule or an LLM), from which wording, and what it concerns (the object itself, a depicted object, a person, the provenance). Only values about the object, and the depicted place of what the object shows, place a record. A placement is as strong as its weakest link among statement, authority link and coordinate, and the detail panel names the rule or institution that made the link.

Placements from the sources, from authority files and from rules that link a stated place label to an authority record are shown by default. Places a rule found in free text and LLM proposals can be switched on, and each origin has its own colour and mark. An LLM value quotes the record exactly and stays a proposal, and so does every rule value: only a person can confirm a value, and no value is confirmed today. Records without place or date are part of the result, and the reasons for a gap are kept in the graph. A rerun from the frozen caches gives the same graph. Once the provenance is expressed in PROV-O and Web Annotation, as the contract decides, anyone can check it with standard RDF tools.

Six working principles guide the project ([knowledge/plan.md](knowledge/plan.md#principles)).

1. Traceable.
2. A proposal is not a confirmation.
3. Keep the meaning.
4. Show gaps and uncertainty.
5. Use what is allowed, and use it gently.
6. Measure before building.

## State

As of 30 November 2026 the pipeline runs on the sample stages of the records OPEN by aggregation rights, and the graph of the stage with 300 records per provider is built and checked. The site shows that graph with exact counts, keyboard access and a detail panel with the provenance chain of each placement. Three independent reviews of interface and design by fresh-context agents found the basis sound and named the next fixes. They are planned in [mission-control/handover/frontend-phase-1.md](mission-control/handover/frontend-phase-1.md) to `-3.md`, together with tiles for the full holding and IIIF deep zoom. The first LLM run, the provenance in PROV-O, the sharded storage and a measurement at full scale are not done ([mission-control/handover/backend.md](mission-control/handover/backend.md)). Open questions with the human operator are listed in [knowledge/plan.md](knowledge/plan.md#open), the open work in [knowledge/journal.md](knowledge/journal.md).

## Running it

The pipeline needs Python and the Kulturpool nightly export in `data/raw/`. A run over a sample stage, here S1, follows [knowledge/pipeline.md](knowledge/pipeline.md#running):

```
python scripts/sample.py
python -m pipeline.run --source S1 --stage normalise,places,time,reconcile,extract
python -m pipeline.run --source S1 --stage build --without-relations
python network/build.py --graph data/graph/S1 --source S1 --out data/network/S1
python network/check_relations.py --graph data/graph/S1 --network data/network/S1
python -m pipeline.run --source S1 --stage build,report
python site/build_site_data.py data/graph/S1 --out site/data
python -m http.server 8772 --bind 127.0.0.1
```

Then open `http://127.0.0.1:8772/site/` or go directly to the cube at `http://127.0.0.1:8772/site/?view=cube`. After a rebuild, reload with the browser cache cleared. Tests run with `python -m pytest -q`. The LLM steps read `DHINFRA_API_KEY` and `DHINFRA_BASE_URL` from the environment or from a gitignored `.env`, and run dry without them.

## Data and tools

- The Kulturpool nightly export as source, and the Kulturpool API only for checks, sequential and cached.
- GND (through lobid), Wikidata and GeoNames for places and coordinates, and IIIF image services and manifests as the institutions deliver them.
- LLMs hosted on the DHinfra.at GPU cluster for extraction, candidate choice and judging ([knowledge/architecture.md](knowledge/architecture.md#llm-on-the-dhinfra-cluster)).
- A Python pipeline and a static web application without server or runtime CDN, with vendored OpenSeadragon and a base map cut from Natural Earth.

## Repository

| Path | Content |
|---|---|
| `CLAUDE.md` | instructions for the agents working in this repository |
| `knowledge/` | the project's knowledge base, starting at `knowledge/INDEX.md` |
| `mission-control/` | board, lane contracts and reports of the AI operators, and their handover with the notes of 30 November 2026 |
| `scripts/` | acquisition of the export, the API harvests for checks, and the deterministic samples |
| `analysis/` | field, EDM and API analysis, the case catalogue and the figures in `knowledge/figures/` |
| `pipeline/` | normalisation, place cleaning and reconciliation, time spans, text extraction, IIIF probe, and the merge into the validated JSON-LD graph |
| `network/` | relations between records and the build of the knowledge layer |
| `schema/` | JSON-LD context and producer register |
| `vault/` | the knowledge layer, one generated note per place, person, theme, period and collection (the notes are generated and not versioned, `HOME.md` and the vault rules are) |
| `site/` | the static web application, its export builder and `DESIGN.md` |
| `reference/` | measurements of the regesta space-time cube at scale |
| `tests/` | tests per stage with small real fixtures |
| `pitch/` | the one-pager for the CRASH pitch |
| `templates/` | the Grounded Vault and Second Brain (research vault) templates, uninstantiated, with their own licence files |
| `data/` | harvest and build output, not versioned, reproducible from `scripts/` and `pipeline/` |

The templates were copied on 2026-11-30 from [chpollin/second-brain-vault](https://github.com/chpollin/second-brain-vault) (`24af8a2`) and [DigitalHumanitiesCraft/grounded-vault](https://github.com/DigitalHumanitiesCraft/grounded-vault) (`e721f51`).

## Licence

Code under MIT (`LICENSE`), documentation under CC BY 4.0. The Kulturpool records keep the rights stated in each record, and the templates, OpenSeadragon and Natural Earth keep their own licences.

## Acknowledgement

Data: Kulturpool and the holding institutions named in each record, metadata under CC0. The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at). The GPU cluster is described in Atzenhofer-Baumgartner et al. (2026), Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at, [arXiv:2609.10552](https://doi.org/10.48550/arXiv.2609.10552).
