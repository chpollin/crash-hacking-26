# Data

What the Kulturpool holding delivers, field by field. The behaviour of the API that serves it is in [api.md](api.md). Figures are a snapshot of 2026-11-30 and come from the scripts named at each table, run over the full harvest of OPEN search documents (`data/open/`, manifest of 2026-11-30 09:43 UTC) and over the OPEN records of the nightly export (`data/samples/S3/`, built by `scripts/sample.py` from the export dated 26 November 2026).

## Source

Three routes lead to the records.

- The search API (`/search` legacy, `/v2/search` current) returns search documents, flat records with Kulturpool's derived fields such as `dateMin`. `scripts/harvest_open.py` harvests all OPEN search documents through the legacy endpoint, partitioned by provider.
- The object endpoint and the `sourceRecord` field of `/v2/search` return the EDM record as the institution delivered it, with its entities and their identifiers.
- The nightly full export at `https://s3.kpool.at/nightly/records_export_full.tar.gz` (675,797,751 bytes, dated 26 November 2026, no published checksum) holds one JSON Lines file per pipeline. Each line is `{"kp_id", "src_id", "institution_id", "pipeline_id", "content"}`, with `content` the EDM aggregation in the same compact JSON-LD keys as the object endpoint. `scripts/sample.py` streams it into deterministic samples and writes `data/raw/records_export_full.sha256` as a local checksum.

The search document and the EDM record are two views of one record and carry different information. Time as integers exists only in the search document, entities and their authority identifiers only in the EDM record. The pipeline needs both, joined by the Kulturpool UUID (`id`/`kp_id` in search, `kp_id` in the export, `https://id.kulturpool.at/<uuid>/aggregation` in EDM).

## Rights of metadata and objects

The Kulturpool API reference states that metadata are published as open data under CC0 (read on 2026-11-30). The metadata of every record may therefore be processed and published. The rights in `edmRights`, `edmRightsName` and `edmRightsReusePolicy` apply to the digital object and its images.

A record can carry several rights statements, and `edmRightsReusePolicy:=OPEN` matches a record where at least one of them allows free reuse ([api.md](api.md), facet counts). The OPEN flag therefore does not decide whether the preview image may be shown. In the OPEN records of the export, the image named in `isShownBy` carries the same rights as the aggregation for Albertina, Wien Museum, Volkskundemuseum Wien, WIFAR, Graz Museum and the ARCHE-hosted collections. For OÖ Landes-Kultur the aggregation is CC0 while every `isShownBy` image is CC BY-NC, and seven Mahler records have InC images. Most smaller providers state no rights on `isShownBy` at all (`analysis/profile_edm.py`, overview table in `data/analysis/edm_profile_S3.md`). The legacy search document lists only the first rights name, so a CC0 OÖ record looks unconditionally open there.

The image rule follows from this. A preview image is shown when the rights of the image itself (`isShownBy.edmRights`, or the aggregation's `edmRights` where `isShownBy` states none) are Public Domain or CC0, or CC BY or CC BY-SA with the attribution from the record. Records with other image rights appear in the cube without an image and link to the institution.

## The OPEN holding

770,175 OPEN search documents from 35 providers, every provider complete against the API's `found` count, no duplicate ids across providers (`data/open/manifest.json`, `analysis/profile_fields.py`). The export's OPEN records, counted by the aggregation's rights statement, give the same per-provider figures (`data/samples/stats.json`). The records are images and texts only.

Five providers hold most of the records, and each delivers a different kind of record.

| Provider | OPEN records | Kind of record |
|---|---|---|
| OÖ Landes-Kultur GmbH | 184,713 | herbarium and zoological specimens from ZOBODAT, title is the taxon |
| Wienbibliothek im Rathaus | 166,012 | letters and printed books, catalogue records without description |
| Albertina | 137,747 | prints and drawings, title, artist and date |
| Wien Museum | 105,923 | prints, photographs and objects with Iconclass subjects |
| MAK - Museum für angewandte Kunst, Wien | 82,077 | applied arts and design, period as text |

Thirty smaller providers follow, from the Österreichische Nationalbibliothek, the Volkskundemuseum Wien and the Kunstsammlungen der Akademie der bildenden Künste down to local museums with a handful of records.

## Search document fields

Fill rate is the share of all OPEN search documents with a non-empty value (`data/analysis/field_profile.md`). Every field is present in every document, empty ones as `[]`. List fields hold strings.

| Field | Filled % | Content |
|---|---|---|
| `id`, `kp_id` | 100 | Kulturpool UUID, identical |
| `title`, `titleSort` | 100 | title as list, sort form |
| `dataProvider`, `institution_id`, `db`, `pipeline_id` | 100 | provider name and Kulturpool's institution and pipeline keys |
| `edmType` | 100 | IMAGE or TEXT |
| `edmRights`, `edmRightsName`, `edmRightsReusePolicy` | 100 | first rights statement only, see Rights |
| `isShownAt`, `isShownBy`, `previewImage`, `fullViewMetadata` | 100 | institution page, image, Kulturpool preview, legacy object URL |
| `identifier` | 100 | institution's inventory number or URL |
| `dcType` | 94 | object type in the provider's vocabulary |
| `creator` | 80 | creator names as strings |
| `isPartOf` | 71 | collection or database name |
| `dateMin`, `dateMax` | 70 | derived time span as integers, see Time |
| `language` | 67 | language codes |
| `object` | 55 | thumbnail URL |
| `iiifManifest` | 45 | IIIF manifest URL |
| `subject` | 43 | subjects as strings |
| `created` | 42 | creation date as written by the institution |
| `medium` | 37 | material and technique |
| `description` | 34 | free text |
| `spatial` | 31 | place labels |
| `date` | 31 | date as written by the institution |
| `dcRights` | 28 | rights holder statement |
| `intermediateProvider` | 25 | aggregator between institution and Kulturpool (JACQ for OÖ) |
| `contributor` | 17 | further persons |
| `coverage` | 11 | period or place labels, see Time and Place |
| `temporal` | 3 | period labels |
| `disclaimer`, `issued`, `publisher` | 2 to 3 | |
| `alternative`, `isReferencedBy`, `triggerWarning` | under 1 | |

The search document has no coordinates and no entity identifiers.

## Time

### What `dateMin` and `dateMax` mean

`dateMin` and `dateMax` are Unix epoch seconds in UTC, derived by Kulturpool from the institution's date text. `dateMin` is 1 January 00:00 of the first year. `dateMax` is 31 December 00:00 of the last year, the start of the last day of the end year, in 406,480 of the 535,060 dated records. The others are day-precise, with `dateMin` equal to `dateMax` in 118,012 records, or sub-year ranges. The year of either bound is the UTC year of the decoded value. Python's `datetime` cannot decode values before year 1 and fails for negative values on Windows, so `analysis/profile_fields.py` decodes with integer arithmetic (`civil_from_epoch`, tested in `tests/data/`).

Classified by the span they express, the dated records fall into single years (327,150), days (118,012), spans up to a decade (20,124), decades to a century (56,822), sub-year ranges (11,687) and spans over a century (1,265). Most dates fall in the 19th and 20th centuries, followed by the 18th, 17th and 16th. Earlier dates are rare and include prehistoric spans.

### How far the derived span can be trusted

In 523,233 of the 526,572 dated records that also have a year in `created`, `date`, `temporal` or `issued`, the year of `dateMin` equals the earliest year in that text. The derivation is therefore mostly faithful to the source text. It is still an interpretation by the aggregator, and it loses information in four observed ways.

- Hedges are dropped. "um 1900", "nach 1860" and "1887 (?)" become plain years, so the precision has to be read from the text.
- Parsing fails on some forms. "16.-27.1.1928" yields `dateMin` in year 0 (Albertina, a sketchbook series), "18. - 19. Jh. (?)" also year 0, a periodical's issue run "1.1807,1 - 3.1809,118" yields year 118 (Wienbibliothek). `analysis/profile_fields.py` lists 243 records with a `dateMin` before year 1000 without a BCE period, a span over 500 years or an inverted span (`dates.suspect` in `field_profile.json`), most of them in the Salzburg Museum, the Albertina and WIFAR.
- BCE values are off by a day and a year against the CE convention ([api.md](api.md), date convention).
- Kulturpool falls back to `temporal` when no creation date exists, and `temporal` names the period an object is about ("Geschichte 1848", "Grönlandreise … 1906", "Hallstattzeit"), which is a different statement from its creation.

A time statement built from these fields therefore keeps the source text and the field it came from, and treats `dateMin`/`dateMax` as a derived reading of that text.

### Which field carries the date

The human-readable date sits in different fields per provider, and 30 % of the OPEN records have no `dateMin` (`data/analysis/field_profile.md`, table per provider).

- `created` is the main field for Wienbibliothek, Albertina, the Nationalbibliothek, the Volkskundemuseum and the Akademie. Its values are mostly a year or a year range. "[ohne Jahresangabe]" (15,939 records, Wienbibliothek) states that no date exists.
- `date` carries the date for Wien Museum, Salzburg Museum, Keltenmuseum, Künstlerhaus-Archiv, READ-COOP and the Sigmund Freud Museum, and for OÖ Landes-Kultur the collection date of the specimen as ISO date. In v2 search the legacy `created` also appears in `date`.
- `coverage` holds the period for MAK as a year range ("1701-1800", a single year as "1550-1550") in 99.6 % of its records. Kulturpool derives no `dateMin` from it, so all 82,077 MAK records are undated in the search document although nearly all state a period. Parsing MAK `coverage` is the largest single gain in dated records.
- `temporal` holds period names (Salzburg Museum, Keltenmuseum, WIFAR, READ-COOP, Mahler) and, for READ-COOP, the survey years of the Franziscean cadastre.
- `issued` is the publication year of printed works (Wienbibliothek, Belvedere), often bracketed ("[s.a. 1848]").
- In EDM, the Sigmund Freud Museum puts `TimeSpan` entities with `begin` and `end` into `coverage`.

Museum der Moderne Salzburg, Universität Wien, Musealverein Waidhofen/Ybbs and a few small museums deliver no date in any field.

## Place

### Place fields in the search document

`spatial` is filled in 31 % of the OPEN records and `coverage` carries places only for the Sigmund Freud Museum. 328,563 records have a place label in one of the two, 225,627 have none but a description, and 215,985 have only a title (`place` in `field_profile.json`). The labels' shapes range from a single name (most values) to district strings and comma-separated hierarchies (`data/analysis/field_profile.md`, value shapes).

What a place label means differs per provider, and the record rarely says it.

| Provider | `spatial` content | Role |
|---|---|---|
| Wienbibliothek im Rathaus | city of writing or printing ("Wien", "Berlin"), "o.O." (ohne Ort) in 33,446 records | creation place; "o.O." means no place |
| Wien Museum | Vienna district strings ("1. Bezirk: Innere Stadt, Wien") in 40 % | not stated |
| Volkskundemuseum Wien | places and regions, "unbekannt" in 3,951 records | not stated |
| Kunstsammlungen der Akademie | prefixed labels ("Dargestellter Ort: Rom", "Herstellungsort: Brasilien") | stated in the label |
| Internationale Gustav Mahler Gesellschaft | concert cities | event place |
| Österreichische Galerie Belvedere | exhibition venues ("Galerie Miethke Wien") | exhibition place |
| Künstlerhaus-Archiv | exhibition venues ("Wien, Künstlerhaus") | exhibition place |
| READ-COOP SCE | cadastral municipalities ("Gemeinde Reith, Tirol, Österreich") | mapped area of the cadastral sheet |
| Graz Museum | "Graz" in every record, the specific places in `subject` | depicted |
| Richard Simoncic-Museum, Otto Berger Heimatmuseum, Ofenkachelmanufaktur Erndt and other local museums | the museum's own village in most records | not stated, likely find or holding place |

"o.O.", "unbekannt" and empty strings are explicit statements of absence and must not become places. The Akademie's prefixes are the only place roles the holding states explicitly.

Four of the five largest providers deliver no usable place in the search document. OÖ Landes-Kultur has neither place field nor a locality in the description or the EDM record, only a link to ZOBODAT, so its 184,713 specimens cannot be placed from Kulturpool data. Albertina has neither `spatial` nor description, so its places stand in titles alone ("Wien, Krieau, Trabrennanlage, …"). MAK states only its own building as `currentLocation` (see below). Wien Museum places 40 % of its records by district.

### Places in the EDM records

The EDM record adds entities with identifiers for some providers (`data/analysis/edm_profile_S3.md`).

| Provider | Property | Entities | Identifier | Coordinates |
|---|---|---|---|---|
| Wienbibliothek im Rathaus | `spatial` | 7,112 of 161,877 values, 465 distinct | GND | none |
| Volkskundemuseum Wien | `spatial` | 4,187 values, 1,017 distinct | GND, some GeoNames | none |
| Österreichische Galerie Belvedere | `spatial` | 146 values, 13 distinct | GeoNames, some GND | none |
| Sigmund Freud Museum | `coverage` | 4,306 places among 9,960 entities | GeoNames (the rest are TimeSpans) | none |
| Internationale Gustav Mahler Gesellschaft | `spatial` | 1,551 values, 161 distinct | ARCHE, sameAs GeoNames and ACDH | lat/long on every entity |
| Franziskanerkloster Graz, Austrian Centre for Digital Humanities | `spatial` | a few dozen | ARCHE, sameAs GND, Wikidata, GeoNames, Pleiades | lat/long |
| Wien Museum | `spatial` | 42,175 values, 23 distinct | `placeholder#place-<n>`, not resolvable | none |
| Graz Museum | `spatial` | 315 values, 1 distinct | `urn:GrazMuseum5:place`, no authority | none |
| MAK | `currentLocation` | 82,077 values, 1 distinct | GeoNames of the museum building | lat/long |

Coordinates delivered by an institution exist for the ARCHE-hosted collections only, and MAK's coordinates locate the museum, which is the current holding place of every object and says nothing about where it was made or what it shows. All other placements need reconciliation against GeoNames, GND or Wikidata. GND identifiers appear as `http://d-nb.info/gnd/` and `https://d-nb.info/gnd/` and must be normalised before joining.

## Entities and authorities in the EDM records

Agents and subjects carry identifiers for a minority of providers (`data/analysis/edm_profile_S3.md`, overview).

- GND identifiers as entity ids: Wienbibliothek (creator, subject, contributor, publisher, spatial), Österreichische Nationalbibliothek (creator, contributor, subject), Volkskundemuseum (subject, contributor), Belvedere (creator, contributor), Albertina (creator, with `sameAs` to Wikipedia and the Österreichisches Biographisches Lexikon).
- Local identifiers with GND links: Graz Museum (`urn:GrazMuseum5:{agent,place,concept}`, `exactMatch` to GND on about half the distinct concepts), Salzburg Museum (person pages with some GND links), Mahler and Franziskanerkloster (ARCHE ids with GND, VIAF and Wikidata).
- Vocabularies: Iconclass subjects (Wien Museum, Jüdisches Museum), Getty AAT types and subjects (Albertina, Salzburg Museum), ULAN creators (Museum der Moderne Salzburg), VIAF creators (Jüdisches Museum).
- Identifiers without authority: Wien Museum (`placeholder#p<n>` for persons), Keltenmuseum (person pages), and bare labels as ids for Albertina's anonymous and school attributions ("Anonym", "Französisch").

The Wienbibliothek letters link writer and recipient by GND, the writer as `creator` and the recipient as `subject` in the sampled records, which gives a correspondence network with authority identifiers. Whether this holds across all letters is not yet counted.

## First slice: Graz Museum

All OPEN records of the Graz Museum are harvested with `python scripts/harvest.py "Graz Museum" graz-museum` into `data/graz-museum/`, one file per record holding the search document, the EDM object record from `/object/` and the retrieval time, plus `manifest.json`. Harvested on 2026-11-30: 315 records, all CC0, each with its object record.

- Content. Photographs of the Graz townscape by Leopold Bude, a few with a studio or publisher as manufacturer. The descriptions date most photographs to the late 1880s and 1890s and often add what happened to the place later, including demolitions in the 1900s.
- Object record. Creator, place and every subject are entities with their own identifier (`urn:GrazMuseum5:agent:…`, `…:place:…`, `…:concept:…`). 102 of the 195 distinct subjects have an `exactMatch` to the GND (`data/analysis/edm_profile_graz-museum.md`). The one place entity is "Graz", without authority link.
- Subjects. About ninety distinct subjects name streets, squares, buildings or addresses in Graz, the rest are districts, building types and depicted content. A large share recur in five or more records, which gives the vault hubs with real density.
- Descriptions. Every description opens with the same sentence about Bude documenting the changing townscape, and the record-specific content follows after it. Statements must be cited from the specific part, and a search that quotes the opening sentence proves nothing about the record.
- Dates. `created` gives wide ranges such as 1883–1930, which `dateMin`/`dateMax` reproduce, while the description usually names month and year of the shot. The two disagree in precision, and a Trust check has to say which one an answer rests on.

## Record density per provider

Share of 100 sampled OPEN records per provider (page 3 of the unordered result) with a filled field, and the median description length in characters. Produced with `scripts/explore_density.py`. A sample of one result page, which the census in the field tables above supersedes for fill rates. The median description length is not in the census.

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

The large providers mostly deliver title, creator and a type, with little or no description text. OÖ Landes-Kultur's descriptions are a formula ("A PreservedSpecimen of <taxon>"). For a Trust check, which compares generated statements with their sources, a record needs text a statement can rest on, so collections with descriptions and subjects in most records are the stronger candidates.

## Candidate profiles, 2026-11-30

Produced with `scripts/explore_candidates.py`, which samples up to four pages of 100 OPEN records spread across each provider's result list. Graz Museum is covered completely. Centuries are derived from `dateMin` and approximate.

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

Shared subjects in the samples are few and generic (horse, fountain, street), with one exception. Graz Museum and the Wiener Filmarchiv share two dozen townscape subjects (bastion, bridge, monument, inner city, courtyard). Cross-collection links will mostly have to come from places, persons and dates in the descriptions and from shared GND identifiers, less from the subject strings.

## Reproducing the figures

```
python scripts/harvest_open.py                      # data/open/, about 3,100 requests
python scripts/sample.py                            # data/samples/ from data/raw/records_export_full.tar.gz
python analysis/profile_fields.py                   # data/analysis/field_profile.{json,md}
python analysis/profile_edm.py --export data/samples/S3/<file>.jsonl.gz ... --name S3
python analysis/profile_edm.py --slice data/graz-museum
python analysis/probe_api.py                        # data/analysis/api_probe.json
python -m pytest tests/data
```

Data: Kulturpool and the holding institutions named in each record. Metadata under CC0.
