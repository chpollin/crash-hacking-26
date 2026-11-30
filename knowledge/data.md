# Data

## Source

Two routes lead to the records. The nightly full export at `https://s3.kpool.at/nightly/records_export_full.tar.gz` holds one JSON Lines file per institution with the full EDM records, including the institutions' entity URIs; on 2026-11-30 the file was dated 26 November 2026 and about 676 MB large, without a published checksum. The search API at `https://api.kulturpool.at/search/` uses Typesense syntax, accepts `per_page` from 1 to 250 and allows deep paging (tested to page 739 of the largest provider); `scripts/harvest_open.py` uses it.

## Rights of metadata and objects

The Kulturpool API landing page states that metadata are published as open data under CC0 (read on 2026-11-30). The rights in `edmRights`, `edmRightsName` and `edmRightsReusePolicy` apply to the digital object and its preview image. The metadata of every record may therefore be processed and published. A preview image is shown only where the object rights allow it: OPEN (Public Domain, CC0) without conditions, CC BY and CC BY-SA with the attribution stated in the record. Records with other object rights appear in the cube without an image and link to the institution.

## Search document

Each hit carries `id`, `title`, `creator`, `description`, `subject`, `medium`, `dcType` (all arrays), `dataProvider`, `edmType`, `edmRightsName`, `dateMin`/`dateMax`, `isShownAt`, `isShownBy` and `previewImage`.

## Place and time coverage, 2026-11-30

Share of 100 sampled OPEN records per provider with a `spatial` value and with `dateMin`, for the 25 largest OPEN providers. No record carries coordinates; the search document has no coordinate field.

- Time is widely available. Most providers date most of their records; MAK, Museum der Moderne Salzburg and Universität Wien are the main exceptions in the sample.
- Place is sparse. Only Wienbibliothek, Volkskundemuseum Wien, READ-COOP, Wiener Filmarchiv der Arbeiterbewegung, Gustav Mahler Gesellschaft, Belvedere, Graz Museum and a few small museums fill `spatial` in most records. Albertina, Wien Museum, MAK, ÖNB, Salzburg Museum and the Jüdisches Museum fill it rarely or never.
- Where place is missing in `spatial`, it often stands in the title or the description, for example a view of an abbey in an Albertina print title. Extracting and resolving these places is the main work an agent contributes to the space-time cube, and the main source of agent-made placements the Trust check has to count.
- Labels range from countries and regions to districts and addresses, and some are `unbekannt`. A place note has to record the granularity of a placement.

## Harvest scale

About 770,000 OPEN search documents at 250 per page means roughly 3,100 search requests. The EDM object record needs one request per record and is fetched only for slices where its entity identifiers are needed, such as the Graz Museum. Whether deep pagination of the search API is capped is untested; partitioning the harvest by provider avoids the question. The OAI-PMH endpoint is the alternative for bulk EDM.

## First slice: Graz Museum

All OPEN records of the Graz Museum are harvested with `python scripts/harvest.py "Graz Museum" graz-museum` into `data/graz-museum/`, one file per record holding the search document, the EDM object record from `/object/` and the retrieval time, plus `manifest.json`. Harvested on 2026-11-30: 315 records, all CC0, each with its object record.

- **Content.** Photographs of the Graz townscape by Leopold Bude, a few with a studio or publisher as manufacturer. The descriptions date most photographs to the late 1880s and 1890s and often add what happened to the place later, including demolitions in the 1900s.
- **Object record.** The EDM record adds what the search document lacks: creator, place and every subject as an entity with its own identifier (`urn:GrazMuseum5:agent:…`, `…:place:…`, `…:concept:…`), and about half of the distinct subjects with an `exactMatch` to the GND. These identifiers are the backbone for entity notes in the vault.
- **Subjects.** Roughly two hundred distinct subjects. About ninety name streets, squares, buildings or addresses in Graz, the rest are districts, building types and depicted content. A large share recur in five or more records, which gives the vault hubs with real density.
- **Descriptions.** Every description opens with the same sentence about Bude documenting the changing townscape; the record-specific content follows after it. Statements must be cited from the specific part, and a search that quotes the opening sentence proves nothing about the record.
- **Dates.** The `created` field gives wide ranges such as 1888–1913, while the description usually names month and year of the shot. The two disagree in precision, and a Trust check has to say which one an answer rests on.

## Object rights in the holding

In Kulturpool, the object rights OPEN coincide with Public Domain and CC0. CC BY and CC BY-SA objects are classed RESTRICTED by the API, NC, ND and in-copyright objects as RESTRICTED or CLOSED. These classes govern the preview images only; see the section on rights of metadata and objects above.

## Exploration snapshot, 2026-11-30

Counts from the facets of the search API on this date; they change as Kulturpool grows.

- Whole holding about 2.66 million records, of which about 770,000 OPEN (about 440,000 Public Domain, about 330,000 CC0). A further about 380,000 records are CC BY or CC BY-SA.
- OPEN records are images (about 590,000) and texts (about 180,000). No 3D, video or sound is OPEN.
- Five providers hold most OPEN records: OÖ Landes-Kultur (natural history specimens), Wienbibliothek im Rathaus (books and letters), Albertina (prints and drawings), Wien Museum, MAK. About thirty smaller providers follow, from the Österreichische Nationalbibliothek and the Volkskundemuseum Wien down to local museums with a few records.

## Record density per provider

Share of 100 sampled OPEN records per provider (page 3 of the unordered result) with a filled field, and the median description length in characters. Produced with `scripts/explore_density.py`. A sample of one result page, not a census.

| Provider | creator | description | subject | medium | date | median description |
|---|---|---|---|---|---|---|
| OÖ Landes-Kultur | 100 | 100 | 0 | 0 | 58 | 50 |
| Wienbibliothek im Rathaus | 100 | 0 | 98 | 42 | 93 | 0 |
| Albertina | 100 | 0 | 0 | 100 | 80 | 0 |
| Wien Museum | 100 | 0 | 100 | 0 | 100 | 0 |
| MAK | 0 | 23 | 17 | 100 | 0 | 0 |
| Österreichische Nationalbibliothek | 25 | 100 | 100 | 0 | 98 | 99 |
| Volkskundemuseum Wien | 12 | 100 | 99 | 100 | 99 | 270 |
| Akademie der bildenden Künste | 100 | 0 | 0 | 100 | 100 | 0 |
| Salzburg Museum | 100 | 100 | 100 | 0 | 99 | 212 |
| READ-COOP (Franziscean cadastre) | 0 | 0 | 0 | 0 | 100 | 0 |
| Sigmund Freud Museum | 0 | 0 | 0 | 0 | 100 | 0 |
| Wiener Filmarchiv der Arbeiterbewegung | 73 | 99 | 100 | 100 | 100 | 53 |
| Museum der Moderne Salzburg | 100 | 0 | 0 | 0 | 0 | 0 |
| Jüdisches Museum Wien | 20 | 61 | 98 | 0 | 99 | 128 |
| Künstlerhaus-Archiv | 100 | 100 | 0 | 0 | 58 | 56 |
| Internationale Gustav Mahler Gesellschaft | 45 | 100 | 100 | 0 | 100 | 851 |
| Keltenmuseum Hallein | 100 | 34 | 100 | 0 | 64 | 0 |
| Graz Museum | 100 | 100 | 100 | 0 | 100 | 299 |

## Reading of the density table

The large providers mostly deliver title, creator and a type, with little or no description text. For a Trust check, which compares generated statements with their sources, a record needs text a statement can rest on. Collections with descriptions and subjects in most records are therefore the stronger candidates.

## Candidate profiles, 2026-11-30

Produced with `scripts/explore_candidates.py`, which samples up to four pages of 100 OPEN records spread across each provider's result list; Graz Museum is covered completely. Centuries are derived from `dateMin` and approximate.

| Provider | creator | description | subject | median description | Time span | Character |
|---|---|---|---|---|---|---|
| Graz Museum | 100 | 100 | 100 | 300 | 19th century, some 20th | photographs of the Graz townscape, many by Leopold Bude from the 1880s and 1890s; subjects name streets, buildings and vanished places |
| Volkskundemuseum Wien | 57 | 60 | 99 | 146 | 19th and 20th century | small devotional pictures with fine iconographic subjects, studio portraits, correspondence |
| Salzburg Museum | 100 | 100 | 100 | 162 | Roman, 18th to 20th century | archaeological objects, coins and emergency money, seal stamps |
| Jüdisches Museum Wien | 39 | 67 | 98 | 80 | 19th and 20th century | photographs, postcards, prints and archival records on Jewish life, synagogues and cemeteries |
| Gustav Mahler Gesellschaft | 58 | 100 | 100 | 749 | 20th century | concert programmes listing works with Mahler work numbers, performers and dates; long but formulaic |
| Österreichische Nationalbibliothek | 48 | 100 | 77 | 136 | mainly 18th century | physiognomic drawings and prints, books |
| Wiener Filmarchiv der Arbeiterbewegung | 36 | 100 | 100 | 106 | mainly 19th and 20th century | city views, graphic novels by Frans Masereel, theatre, Second World War |
| Keltenmuseum Hallein | 100 | 33 | 100 | 0 | 17th to 20th century | salt-works plans and files; sparse |

Shared subjects in the samples are few and generic (horse, fountain, street), with one exception: Graz Museum and the Wiener Filmarchiv share two dozen townscape subjects (bastion, bridge, monument, inner city, courtyard). Cross-collection links will mostly have to come from places, persons and dates in the descriptions, not from the subject fields.
