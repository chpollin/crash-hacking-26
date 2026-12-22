# Space Time ([Kulturpool](https://kulturpool.at/)) Cube

Explore Austrian cultural heritage by place and time. Select a point to inspect its catalogue records, the wording behind a place or date, and the institution, rule or model that supplied it. A human operator directed a team of AI agents to build the project for the Trust track at CRASH 2026 in Graz.

[Open the public S2 demo](https://chpollin.github.io/crash-hacking-26/)

## What you can explore

The November pilot (S2) uses 7,892 catalogue records. The November OPEN workspace (S3) covered 770,175 records from 35 collections. The [8 December analysis](knowledge/data.md#date-selection-in-the-december-export) uses a separate export. Its local S3 build takes coordinates from the published demo and draws 143,398 of 770,282 objects in the Space-time cube. Many places are still missing. OPEN describes the aggregation rights used to select those records. Each image has its own display conditions. [Data and rights](knowledge/data.md#terms)

In the full workspace of the November build, start with **Vienna through time in the Wienbibliothek**. The map on the cube floor gives the place and the vertical axis gives the catalogue date. Zoom in and open a group to see the records it contains. Collections lets you choose your own holdings. Explore lets you search them, save objects to the Basket and filter proposed places or dates. A single place can have two proposals: a model extracts its name from a title, then a rule links that name to a GND record. The metadata card shows both steps. Institutions begins with one real record and shows in how many of the institutions in Kulturpool its answers are the same. [Worked example](knowledge/data.md#how-explore-counts-proposals)

## Run locally

The catalogue in `site/data/` is generated locally. On a fresh checkout, follow the [pipeline setup](knowledge/pipeline.md#running), [S2 replay](knowledge/pipeline.md#rebuild-the-expanded-s2-site) and [workspace export](knowledge/pipeline.md#build-the-collection-workspace). Once the catalogue exists, serve the site from the repository root:

```sh
python -m http.server 8772 --bind 127.0.0.1 --directory site
```

Open [the local site](http://127.0.0.1:8772/). The [full OPEN build](knowledge/pipeline.md#build-a-local-full-open-site) uses a separate output directory. It runs only on the desktop computer that holds its data. [What works elsewhere](knowledge/pipeline.md#continue-on-another-computer)

## Project documentation

The [reader comparison](knowledge/testing.md#local-evidence-pilot) has a tested blank kit. No participant observations have been collected.

The [knowledge index](knowledge/INDEX.md) covers the data, reconciliation, LLM benchmark and tests. The [project vault](vault/HOME.md) indexes selected S2 entities and their catalogue evidence. Contributors start with the [repository instructions](CLAUDE.md).

## Licence and credits

Code is [MIT-licensed](LICENSE). Documentation is CC BY 4.0. Kulturpool and the holding institutions supply CC0 metadata. Images and bundled third-party materials retain their own licences. The cube builds on [regesta-assertive-edition](https://github.com/chpollin/regesta-assertive-edition).

The computational results have been achieved using the Digital Humanities Infrastructure Austria (DHinfra.at). [Atzenhofer-Baumgartner et al. (2026), *Design and Operation of a Federated GPU Cluster for Digital Humanities within DHinfra.at*](https://doi.org/10.48550/arXiv.2609.10552).
