# Redesign test cases from the OPEN Kulturpool workspace

The five UUIDs below were checked against the raw OPEN shards in `data/samples/S3/` and the referenced workspace detail shards in build `3d8a330607a84fb572449d00`. Counts are distinct objects on a single-ID selection without a date range. The expected image states follow the exported metadata and preview rules. Remote image delivery and rendered layouts were outside this data check.

| Case and collection | UUID | Source and expected Explore evidence |
|---|---|---|
| Andachtsbild depicting Charlemagne, Volkskundemuseum Wien | `127023c9-4579-4255-85e8-5b27357eebce` | `dcType` has “Andachtsbild, kleines” and “Radierung, koloriert”. `created` is “2. Hälfte 18. Jh.”, normalized to 1751–1800. `spatial` supplies Augsburg with no explicit role in the export. Show the image and Public Domain Mark. The separate metadata licence is CC0. |
| Mahler, Vienna, and the Twentieth Century [Typoskript], Internationale Gustav Mahler Gesellschaft | `d1e03c0b-2a77-43f6-b255-dcf2e36a90e2` | `created` is “1989/1989” and `dcType` contains an empty string. The source supplies a WebResource, but the workspace exports `image: null` and object rights InC 1.0. Show the no-preview message, object rights and source link. `spatial` supplies Melbourne with an asserted identity and an unknown role. |
| Kopf einer Frau, Albertina | `ffb41a94-1835-4a51-8edf-339372ad09a3` | `dcType` supplies “Klebebandseite”, `edmType` supplies IMAGE and `created` supplies 1772. Show Unclassified and retain the delivered catalogue term. The workspace holds a Public Domain Mark image and an empty place list. |
| Urtheil über die Staatsverbrecher, Wienbibliothek im Rathaus | `0334af44-d3ed-4e4c-90c3-720d0a46abda` | `spatial` supplies “Wien” and an Österreich entity with GND 4043271-3. `issued` is 1797. Show the book and its publication date. Map and Cube can use the asserted Österreich claim under Publication place. Its coordinates have country-level precision. |
| Die Gloriette im Schlosspark von Schönbrunn bei Wien, Albertina | `ffc73f94-a7e9-44c3-b65d-47535826b10d` | `title` supplies “Wien” at offsets 48–52. The record supplies no `spatial` value. `created` is 1850 and `dcType` is “Fotografie”. Show the source evidence, GND 4066009-6 and the proposed identity and unknown role as separate facts. [Albertina place sample](albertina-place-sample.md) gives further role examples. |

## Expected coverage by view

The triples are Explore / Map / Cube. Proposals in explicit roles are off for every column. The final column enables the separate geography option for proposals with an unknown role while retaining the default depicted role.

| Case | Default depicted role | All explicit roles | Depicted role with unknown-role option |
|---|---:|---:|---:|
| Andachtsbild | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Mahler typescript | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Kopf einer Frau | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Urtheil über die Staatsverbrecher | 1 / 0 / 0 | 1 / 1 / 1 | 1 / 0 / 0 |
| Gloriette | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 1 / 1 |
| **Five-object test set** | **5 / 0 / 0** | **5 / 1 / 1** | **5 / 1 / 1** |
| **Full build** | **770,175 / 0 / 0** | **770,175 / 87,816 / 87,028** | **770,175 / 31,406 / 27,389** |

In the last column the Gloriette marker represents an unknown-role proposal. The single object shown in the middle column is the publication-place case. The same counts describe different objects. The Mahler claim illustrates why the option admits proposed statements with unknown role and leaves asserted statements with unknown role outside the geography views.

For the legacy frontend, reuse the UUIDs and the source and rights expectations and check counts against its own exporter and filters. The table gives workspace counts. For the workspace frontend, check detail cards and the exact-ID selection before switching to Map and Cube. The coverage was evaluated using the production `geographyCoverage` and `geographyGroups` functions. Each referenced detail shard has the catalogue build identifier.

Raw sample line numbers in the table's order are 18135 in `vkmw-sam__2026-06-15T07-16-01Z.jsonl.gz`, 137 in `oeaw-arche__2025-10-08T07-59-34.633000Z.jsonl.gz`, 126 in `albertina__2026-07-13T14-03-47Z.jsonl.gz`, 125 in `wien-bibliothek__2025-05-16T11-55-31Z.jsonl.gz` and 107 in the same Albertina file.

Metadata from Kulturpool (CC0) and the holding institutions.
