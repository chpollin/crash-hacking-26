# Data

What the Kulturpool holding delivers, field by field, and what its place and date fields mean. The behaviour of the API is in [api.md](api.md). Figures are a snapshot of 2026-11-30, computed over all 770,175 OPEN records. Each table names the script that produces it. Plots are written to `data/analysis/plots/S3/` and `data/overview/`, which are not versioned and are rebuilt by the scripts.

## Decision inputs

The human operator fixes place roles, time semantics and relation types from this profile ([plan.md](plan.md)). The short answers, each worked out in the sections below:

- Places. 27 % of the OPEN records carry a usable place label, 2 % a place with an authority URI. Most labels name settlements, followed by Vienna districts. Countries, regions, buildings, streets and addresses are rare. About 15 % of the place values, dates in `coverage` set aside, are placeholders such as "o.O." and "unbekannt".
- Place roles. Kulturpool defines `dcterms:spatial` as the depicted or thematised place. Only the Akademie der bildenden Künste states roles explicitly. Wienbibliothek uses `spatial` for the place of writing or printing, Belvedere and Künstlerhaus-Archiv for exhibition venues, Mahler for concert cities, MAK `currentLocation` for its own building.
- Time formats. Single years, year ranges and ISO days dominate, followed by "um" years, cataloguer-bracketed years and century expressions. 83 % of the records carry a date in some field, 69 % a derived `dateMin`. 81,771 of the 82,077 MAK records are dated only in `coverage`, the other 306 not at all.
- What dates refer to. Mostly creation (`created`, `date`). OÖ Landes-Kultur dates are specimen collecting dates, Wienbibliothek `issued` dates are publication years, `temporal` names the depicted period. The Akademie prefixes dates with their role ("Entwurf", "Aufnahme", "Drucklegung").
- Linking fields. GND-identified creators link records within and across providers. Wienbibliothek letters link writer and recipient by GND. Iconclass and GND subjects form dense hubs. Explicit record-to-record relations are almost absent.

## Sources

The holding reaches the project in two forms, and the pipeline needs both.

| | Export form | Search form |
|---|---|---|
| Where | `data/raw/records_export_full.tar.gz`, samples in `data/samples/` (`scripts/sample.py`) | `data/open/<provider>.jsonl.gz` (`scripts/harvest_open.py`) |
| Unit | one EDM aggregation per line, `{"kp_id", "src_id", "institution_id", "pipeline_id", "content"}` | one flat search document per line |
| Has | the record as the institution delivered it, entities with ids, `prefLabel`, links (`exactMatch`, `sameAs`), coordinates where delivered, image rights on `isShownBy` | Kulturpool's derived `dateMin`/`dateMax`, `edmRightsReusePolicy`, `previewImage`, provider keys |
| Lacks | `dateMin`/`dateMax`, `edmRightsReusePolicy`, `previewImage` | entity ids, links, coordinates, all but the first rights statement |

The export of 26 November 2026 (675,797,751 bytes, SHA-256 in `data/raw/records_export_full.sha256`) holds 87 JSON Lines files, one per institution pipeline. Its keys are the compact JSON-LD keys of the object endpoint, and `dataProvider` is a string for most providers and a language map for some. `scripts/sample.py` counts a record as OPEN when the aggregation's `edmRights` is the Public Domain Mark or CC0, also where the Akademie sends a malformed, repeated CC0 URI (734 of its records). Per provider this equals the API's OPEN count, 770,175 in total (`data/samples/stats.json` against `data/open/manifest.json`). The two forms join on the Kulturpool UUID (`kp_id`, `id`, and `https://id.kulturpool.at/<uuid>/aggregation` in EDM). Bulk EDM can also be fetched from `/v2/search` with `include_fields=sourceRecord` ([api.md](api.md)).

Samples for development follow [plan.md](plan.md): S0 Graz Museum (315), S1 up to 30 per provider (924), S2 up to 300 per provider (7,892), S3 all (770,175), deterministic by SHA-256 of the record id.

## Rights

The Kulturpool API reference states that metadata are published as open data under CC0 (read on 2026-11-30). The metadata of every record may therefore be processed and published. The rights statements apply to the digital object and its images.

A record can carry several rights statements, and `edmRightsReusePolicy:=OPEN` matches a record where at least one allows free reuse ([api.md](api.md), facet counts). The image named in `isShownBy` carries the aggregation's rights for Albertina, Wien Museum, Volkskundemuseum Wien, WIFAR, Graz Museum and the ARCHE-hosted collections. For OÖ Landes-Kultur the aggregation is CC0 while all 184,713 `isShownBy` images are CC BY-NC, and seven Mahler records have InC images. Most smaller providers state no rights on `isShownBy` (`analysis/profile_edm.py`, overview in `data/analysis/edm_profile_S3.md`). The legacy search document lists only the first rights name, so a CC0 OÖ record looks unconditionally open there.

A preview image is therefore shown when the rights of the image itself (`isShownBy.edmRights`, or the aggregation's `edmRights` where `isShownBy` states none) are Public Domain or CC0, or CC BY or CC BY-SA with the attribution from the record. Rights URIs must be compared after normalisation, because the Akademie sends `…/zero/1.0/deed.de` and concatenations of it. Records with other image rights appear without an image and link to the institution. Whether a preview image is reachable is not yet checked.

## Holding overview

770,175 OPEN records from 35 providers, every provider complete against the API's `found` count, no duplicate ids. The records are images and texts only.

| Provider | OPEN records | Kind of record |
|---|---|---|
| OÖ Landes-Kultur GmbH | 184,713 | herbarium and zoological specimens from ZOBODAT, title is the taxon |
| Wienbibliothek im Rathaus | 166,012 | letters (118,097 titled "Brief an …") and printed books, catalogue records without description |
| Albertina | 137,747 | prints and drawings, title, artist and date |
| Wien Museum | 105,923 | prints, photographs and objects with Iconclass subjects |
| MAK - Museum für angewandte Kunst, Wien | 82,077 | applied arts and design, period as text |

Thirty smaller providers follow, from the Österreichische Nationalbibliothek, the Volkskundemuseum Wien and the Kunstsammlungen der Akademie der bildenden Künste down to local museums with a handful of records.

Completeness differs more between providers than between fields (`analysis/eda.py`, `data/analysis/eda_S3.md`, plot `completeness_vocabularies.png`). Over all records, 27 % have a usable place, 83 % a date in some field, 69 % a derived `dateMin`, 80 % a creator, 43 % a subject and 34 % a description.

| Place and date | Records | Share |
|---|---|---|
| both | 202,597 | 26 % |
| only a date | 438,206 | 57 % |
| only a place | 5,740 | 1 % |
| neither | 123,632 | 16 % |

These counts (`place_date_quadrants` in `eda_S3.json`) treat placeholders and MAK's `coverage` periods as no place and read all values of each field. The overview plots of `scripts/overview.py` in `data/overview/` read only the first place and date value and count placeholders as places, which gives 222,958 records with both. The most frequent field combinations are place, date, creator and subject together (149,355 records), date and creator only (124,922) and date, creator and description (115,810), plot `field_combinations.png`.

Records with an entity URI per vocabulary (same table and plot). GND dominates for Wienbibliothek (95 %), Österreichische Nationalbibliothek (100 %), Volkskundemuseum (99 %), Albertina (89 %), Akademie (86 %), Belvedere and Graz Museum (100 %, Graz through the `exactMatch` of its subject concepts). Iconclass covers Wien Museum (95 %) and the Jüdisches Museum (94 %). Getty AAT covers Salzburg Museum, Keltenmuseum, MAK (74 %) and Albertina (42 %), ULAN the Museum der Moderne Salzburg (99 %). GeoNames appears for MAK (its building), Mahler (89 %), the Freud Museum (67 %) and Belvedere (25 %). Wikidata and VIAF appear only in the ARCHE-hosted collections and the Jüdisches Museum. OÖ Landes-Kultur, READ-COOP, WIFAR and most local museums carry no URI at all.

## Fields read against their EDM meaning

Kulturpool's guide to EDM (wissen.kulturpool.at, book "Europeana Data Model (EDM)", read 2026-11-30) defines the place and time fields. At least one of `dc:subject`, `dcterms:spatial`, `dcterms:temporal` and `dc:type` is mandatory, the fields below are otherwise recommended, and ISO 8601 is recommended for dates.

| Property | Kulturpool definition | Observed use |
|---|---|---|
| `dcterms:spatial` | the place or area the object depicts or thematises | depicted place for Graz Museum, READ-COOP and part of Wien Museum. Place of writing or printing for Wienbibliothek, exhibition venue for Belvedere and Künstlerhaus-Archiv, concert city for Mahler, depicted place or place of manufacture by explicit prefix for the Akademie, home village for local museums |
| `dcterms:temporal` | the period the object depicts or thematises | depicted period for the Volkskundemuseum ("Grönlandreise … 1906", "Samtene Revolution") and Wienbibliothek ("Geschichte 1848"), survey years for READ-COOP, concert years for Mahler, periods and years for WIFAR. At the Salzburg Museum and the Keltenmuseum `temporal` repeats `date` value for value, so "Hallstattzeit" stands in both |
| `edm:currentLocation` | current location, institution or storage | MAK (GeoNames of its building, every record), shelf and accession marks for Wienbibliothek and the Volkskundemuseum ("43ACC_OMFV ; 10317 N:33"), holding locations for Salzburg Museum, Keltenmuseum and Belvedere |
| `dc:coverage` | contextual, temporal or spatial description, discouraged in favour of the specific fields | period as year range for MAK, places and `TimeSpan` entities for the Freud Museum |
| `dcterms:created` | date or period of creation | creation date for most providers, with role prefixes at the Akademie |
| `dcterms:issued` | date of publication | publication year for Wienbibliothek and Belvedere, a further date for Wien Museum (2,018 values, such as "um 1900") and the Volkskundemuseum (167) |
| `dc:date` | another date significant for the object | creation date for Wien Museum, Salzburg Museum, Keltenmuseum, Künstlerhaus-Archiv and the Freud Museum, collecting date of OÖ specimens |

By this definition, the Wienbibliothek, Belvedere, Künstlerhaus and Mahler use of `spatial` departs from Kulturpool's guide. A place statement from these fields therefore keeps the field and the provider, and the role is assigned per provider from this table.

The API reference (`/reference/api/suche/`, read 2026-11-30) adds that the search field `date` holds the creation statement, else the publication statement, else a general date, and that `dateMin`/`dateMax` derive from the same statement with `temporal` as fallback. Parsing rules are not published. Derived spans can therefore mix creation time and depicted time.

## Search document fields

Fill rate is the share of all OPEN search documents with a non-empty value, from `analysis/profile_fields.py` (`data/analysis/field_profile.md`). Empty list fields are present as `[]`. `dateMin`, `dateMax` and `iiifManifest` are missing from records without a value.

| Field | Filled % | Content |
|---|---|---|
| `id`, `kp_id` | 100 | Kulturpool UUID, identical |
| `title`, `titleSort` | 100 | title as list, sort form |
| `dataProvider`, `institution_id`, `db`, `pipeline_id`, `collection` | 100 | provider name, Kulturpool's institution and pipeline keys, pipeline version timestamp |
| `edmType` | 100 | IMAGE or TEXT |
| `edmRights`, `edmRightsName`, `edmRightsReusePolicy` | 100 | first rights statement only, see Rights |
| `isShownAt`, `isShownBy`, `previewImage`, `fullViewMetadata` | 100 | institution page, image, Kulturpool preview, legacy object URL |
| `identifier` | 100 | inventory number or URL |
| `dcType` | 94 | object type in the provider's vocabulary |
| `creator` | 80 | creator names as strings |
| `isPartOf` | 71 | collection or database name |
| `dateMin`, `dateMax` | 69 | derived time span as integers, see Time |
| `language` | 67 | language codes |
| `object` | 54 | thumbnail URL |
| `iiifManifest` | 45 | IIIF manifest URL |
| `subject` | 43 | subjects as strings |
| `created` | 42 | creation date as written by the institution |
| `medium` | 37 | material and technique |
| `description` | 34 | free text |
| `spatial` | 31 | place labels, including placeholders |
| `date` | 31 | date as written by the institution |
| `dcRights` | 28 | rights holder statement |
| `intermediateProvider` | 25 | aggregator between institution and Kulturpool (JACQ for OÖ) |
| `contributor` | 17 | further persons |
| `coverage` | 11 | period or place labels |
| `temporal` | 3 | period labels |
| `disclaimer`, `issued`, `publisher` | 2 to 3 | |
| `alternative`, `isReferencedBy`, `triggerWarning` | under 1 | |

The search document has no coordinates and no entity identifiers.

## Time

### Formats of the date strings

`analysis/eda.py` classifies every value of `created`, `date`, `issued`, `temporal` and date-like `coverage` by ordered patterns and proposes an EDTF rendering per class (`data/analysis/eda_S3.md`, section on date string classes, with examples per field). The pattern list is a profiling instrument for `pipeline/timespan.py`, and the original string stays with every normalised span. Counts are values summed over the five fields.

| Class | Values | Example | Proposed EDTF |
|---|---|---|---|
| year | 262,246 | 1855 | 1855 |
| year range | 143,569 | 1701-1800 (MAK), 1883 - 1930 | 1701/1800 |
| ISO day | 107,042 | 2002-04-19 (OÖ collecting dates) | 2002-04-19 |
| approximate year | 57,947 | um 1900, [s.a. ca. 1848] | 1900~ |
| placeholder | 18,321 | [ohne Jahresangabe], undatiert, ohne Datum | none |
| free text with year | 16,857 | zwischen 1650 und 1664, vermutlich 1889 | rule per phrase |
| German day | 13,496 | 26.06.1956 | 1956-06-26 |
| after or before | 13,007 | vor 1883, nach 1904 | ../1883, 1904/.. |
| cataloguer-bracketed range | 12,089 | [1770-1801] (Nationalbibliothek) | 1770/1801, marked as supplied |
| part of a century | 10,993 | 2. Hälfte 18. Jahrhundert, letztes Drittel des 15. Jahrhunderts | 1750/1799 |
| approximate range | 10,301 | um 1860-1870 | 1860~/1870~ |
| century | 8,334 | 19. Jh., 20. Jahrhundert | 18XX |
| ISO month | 5,518 | 1926-04 | 1926-04 |
| cataloguer-bracketed year | 5,185 | [1786] | 1786, marked as supplied |
| year with note | 5,160 | 1796 (Erstausgabe 1526) | 1796, note kept |
| period name | 5,038 | Hallstattzeit, Samtene Revolution | period lookup |
| empty string | 3,420 | (Salzburg Museum, Keltenmuseum) | none |

Smaller classes cover German months ("04.1937"), month names ("26. Juni 1898"), century ranges ("16. - 17. Jahrhundert"), uncertain years ("1553?"), abbreviated ranges ("1858-63"), decades ("1790er Jahre"), BCE ("ca 800 v. Chr.", "100 v. Chr. - 200 n. Chr."), day ranges ("16.-27.1.1928") and 156 values the patterns do not cover, mostly typos ("16. Jahrundert") and two-digit years ("16.12.37"). Role prefixes stand before 7,606 Akademie dates, each written in both languages ("Entwurf"/"draft", "Aufnahme"/"photograph", "Original", "Drucklegung"/"printing", "Kopie"/"copy"), and before 1,247 Albertina sketchbook dates ("Skizzenbuch: 14.3.1877 - 14.7.1877").

### What `dateMin` and `dateMax` mean

`dateMin` and `dateMax` are Unix epoch seconds in UTC, derived by Kulturpool from the institution's date text. `dateMin` is 1 January 00:00 of the first year. `dateMax` is 31 December 00:00 of the last year, the start of the last day of the end year, in 406,480 of the 535,060 dated records. The others are day-precise, with `dateMin` equal to `dateMax` in 118,012 records, or sub-year ranges. The year of either bound is the UTC year of the decoded value. Python's `datetime` cannot decode values before year 1 and fails for negative values on Windows, so the scripts decode with integer arithmetic (`civil_from_epoch` in `analysis/profile_fields.py`, tested in `tests/data/`). An independent recount confirmed the convention for every record of 19 providers whose first date value is a plain year or year range.

Interval widths differ by provider (`data/analysis/eda_S3.md`, plot `interval_width.png`). Single years dominate Wienbibliothek, Wien Museum, READ-COOP and Mahler. Days dominate OÖ Landes-Kultur, the Freud Museum, Künstlerhaus-Archiv and Belvedere. Spans of decades to a century are frequent for the Nationalbibliothek, the Volkskundemuseum, WIFAR, the Franziskanerkloster and the Graz Museum, whose photographs carry ranges such as 1883–1930. A cube that draws a span as its start year misplaces these collections, so the z-axis needs an uncertainty display for spans above a decade.

### How far the derived span can be trusted

In 523,233 of the 526,572 dated records that also have a year in `created`, `date`, `temporal` or `issued`, the year of `dateMin` equals the earliest year in that text (`analysis/profile_fields.py`). The derivation is mostly faithful, and it loses information in four observed ways.

- Hedges are dropped. "um 1900", "nach 1860" and "1887 (?)" become plain years.
- Parsing fails on some forms. "16.-27.1.1928" yields year 0 (Albertina), "18. - 19. Jh. (?)" also year 0, an issue run "1.1807,1 - 3.1809,118" year 118 (Wienbibliothek). 243 records have a `dateMin` before year 1000, a span over 500 years or an inverted span, which includes the few genuine BCE dates (`dates.suspect` in `field_profile.json`), most of them in the Salzburg Museum, the Albertina and WIFAR.
- BCE values are off by a day and a year against the CE convention ([api.md](api.md)).
- With no creation date, Kulturpool falls back to `temporal`, which names a depicted period.

Century expressions become their first year, which produces the Albertina peak in the 1400s decade (121 records against 5 in the 1410s). The Nationalbibliothek's "[1770-1801]" (12,061 values in its Lavater collection) produces the peak at 1770 (plots `decades.png`, `provider_decade.png`). A time statement built from these fields keeps the source string and the field, and treats `dateMin`/`dateMax` as a derived reading.

### Records without a date

235,115 records (31 %) have no `dateMin`, and 129,372 (17 %) no date in any field (`eda_S3.json`, undated bin in `decades.png`). The largest groups without `dateMin` are MAK (all 82,077, dated only in `coverage`), OÖ Landes-Kultur (39 %), the Nationalbibliothek (40 %) and Albertina (21 %). Museum der Moderne Salzburg, Universität Wien, Musealverein Waidhofen/Ybbs, Otto Berger Heimatmuseum, Museum für Dorfkultur Großengersdorf and Museum Horn deliver no date at all.

## Place

### Labels and granularity

`analysis/eda.py` reads every value of `spatial` and `coverage`, not only the first, and classifies the 14,505 distinct labels by ordered patterns into granularity classes (`data/analysis/eda_S3.md`, plot `place_granularity.png`). The classes are a heuristic to size the cleaning and reconciliation work in `pipeline/places.py`. A comma-separated label takes its finest component, so "Wien, Künstlerhaus" counts as a building, and street names without a generic suffix ("Schottenring") fall into the settlement class.

| Class | Distinct labels | Values | Labels with authority URI | Examples |
|---|---|---|---|---|
| settlement | 9,201 | 173,198 | 1,436 | Wien, Berlin, Graz, Rabensburg, Gemeinde Reith, Tirol, Österreich |
| date in a place field | 4,040 | 81,771 | 0 | 1701-1800 (MAK `coverage`) |
| district | 128 | 42,569 | 42 | 1. Bezirk: Innere Stadt, Wien, Gemeindebezirk Hietzing |
| placeholder | 17 | 40,221 | 0 | o.O., unbekannt, [S.l.], [Ohne Ort], [?] |
| country | 66 | 5,700 | 28 | Deutschland, Herstellungsort: Brasilien |
| building | 922 | 4,545 | 396 | Künstlerhaus, Kunstsalon Pisko, Schloss Hetzendorf bei Wien |
| region | 69 | 3,440 | 27 | Galizien, Tirol, Dargestellter Ort: Toskana |
| address | 14 | 549 | 1 | Wien 1., Wipplingerstraße 34, Haus Weihburggasse 22 |
| street | 48 | 196 | 17 | Wien 1., Heldenplatz |

Settlements carry most place values, and the Vienna districts of the Wien Museum are the only finer level with volume. The class is an upper bound. In an independent sample of 60 distinct labels, 10 were classed wrongly, almost all of them regions or buildings without a listed name or German suffix that fell into the settlement class ("Sudetenland", "Maria am Gestade"), and one French phrase from a letter ("Ce lundi"). The date classes were wrong for 2 of 60 sampled strings. Labels in square brackets were supplied by the cataloguer (4,396 at Wienbibliothek, 1,364 at the Volkskundemuseum). Of 266,022 `spatial` values, 13,267 carry an authority URI, and 4,306 Freud Museum `coverage` places carry GeoNames ids.

### Place roles per provider

What a label means differs per provider, and only the Akademie states it (1,577 "Dargestellter Ort" and 1,195 "Herstellungsort", each also written in English as "depicted site" and "place of manufacture").

| Provider | `spatial` content | Role |
|---|---|---|
| Wienbibliothek im Rathaus | city of writing or printing, "o.O." in 33,448 records | creation place. 119,690 of the 120,045 letters have a `spatial` value |
| Wien Museum | district strings in 40 % of the records | not stated |
| Volkskundemuseum Wien | places and regions, "unbekannt" in 5,064 records | not stated |
| Kunstsammlungen der Akademie | prefixed labels | stated in the label |
| Internationale Gustav Mahler Gesellschaft | concert cities | event place |
| Österreichische Galerie Belvedere | exhibition venues | exhibition place |
| Künstlerhaus-Archiv | exhibition venues | exhibition place |
| READ-COOP SCE | cadastral municipalities | mapped area of the cadastral sheet |
| Graz Museum | "Graz" in every record, the specific places in `subject` | depicted |
| Sigmund Freud Museum | places in `coverage` | not stated |
| Richard Simoncic-Museum, Otto Berger Heimatmuseum, Ofenkachelmanufaktur Erndt and other local museums | the museum's own village in most records | not stated, likely find or holding place |

Four of the five largest providers deliver no usable place. OÖ Landes-Kultur has neither place field nor a locality in description or EDM, only a ZOBODAT link, so its 184,713 specimens cannot be placed from Kulturpool data. Albertina has neither `spatial` nor description, so its places stand in titles alone ("Wien, Krieau, Trabrennanlage, …"). MAK states only its building. Wien Museum places 40 % of its records by district.

### Places in the EDM records

The EDM record adds entities with identifiers for some providers (`data/analysis/edm_profile_S3.md`).

| Provider | Property | Entity values | Distinct | Identifier | Coordinates |
|---|---|---|---|---|---|
| Wienbibliothek im Rathaus | `spatial` | 7,112 of 169,899 values | 465 | GND | none |
| Volkskundemuseum Wien | `spatial` | 4,187 | 1,017 | GND, some GeoNames | none |
| Österreichische Nationalbibliothek | `spatial` | 194 | 26 | GND | none |
| Österreichische Galerie Belvedere | `spatial` | 146 | 13 | GeoNames, some GND | none |
| Sigmund Freud Museum | `coverage` | 4,396 places among 9,960 entities | | 4,306 GeoNames, 90 local ids, the rest TimeSpans | none |
| Internationale Gustav Mahler Gesellschaft | `spatial` | 1,551 | 161 | ARCHE, sameAs GeoNames and ACDH | lat/long on every entity |
| Franziskanerkloster Graz, Austrian Centre for Digital Humanities | `spatial` | 77 | 16 | ARCHE, sameAs GND, Wikidata, GeoNames, Pleiades | lat/long |
| Wien Museum | `spatial` | 42,175 | 23 | `placeholder#place-<n>`, not resolvable | none |
| Graz Museum | `spatial` | 315 | 1 | `urn:GrazMuseum5:place`, no authority | none |
| MAK | `currentLocation` | 82,077 | 1 | GeoNames of the museum building | lat/long |

Coordinates delivered by an institution exist for the ARCHE-hosted collections only. MAK's coordinates locate the museum, the current holding place of every object, and say nothing about where an object was made or what it shows. All other placements need reconciliation against GeoNames, GND or Wikidata. GND identifiers appear as `http://d-nb.info/gnd/` and `https://d-nb.info/gnd/` and must be normalised before joining.

## Entities and linking fields

Agents and subjects carry identifiers for a minority of providers (`data/analysis/edm_profile_S3.md`, overview).

- GND identifiers as entity ids: Wienbibliothek (creator, subject, contributor, publisher, spatial), Österreichische Nationalbibliothek (creator, contributor, subject, spatial), Volkskundemuseum (subject, contributor), Belvedere (creator, contributor), MAK (contributor, 36,564 values in 29,203 records), Albertina (creator, with `sameAs` to Wikipedia and the Österreichisches Biographisches Lexikon).
- Local identifiers with GND links: Graz Museum (`urn:GrazMuseum5:{agent,place,concept}`, `exactMatch` to GND on 102 of 195 distinct concepts), Salzburg Museum (person pages with some GND links), Mahler and Franziskanerkloster (ARCHE ids with GND, VIAF and Wikidata).
- Vocabularies: Iconclass subjects (Wien Museum, Jüdisches Museum), Getty AAT types and subjects (Albertina, Salzburg Museum, Keltenmuseum, MAK), ULAN creators (Museum der Moderne Salzburg), VIAF creators (Jüdisches Museum).
- Identifiers without authority: Wien Museum (`placeholder#p<n>` for persons), Keltenmuseum (person pages), bare labels as ids for Albertina's anonymous and school attributions ("Anonym", "Französisch").

Linking potential, counted over entity ids after GND normalisation (`data/analysis/eda_S3.md`, linking fields):

| Property | Records with id | Distinct ids | Ids in 2+ records | Ids shared across providers |
|---|---|---|---|---|
| creator | 408,405 | 34,437 | 20,300 | 1,457 |
| subject | 280,637 | 14,337 | 8,966 | 705 |
| contributor | 72,443 | 8,778 | 3,342 | 300 |
| spatial | 54,289 | 1,638 | 757 | 81 |
| publisher | 2,089 | 374 | 177 | 11 |
| isReferencedBy | 1,757 | 3,437 | 109 | 0 |
| isRelatedTo | 1,755 | 1,757 | 1 | 0 |

Creators shared across providers are mostly artists held by Albertina, Akademie, Nationalbibliothek and Belvedere. The largest subject hubs are Iconclass concepts shared by Wien Museum and the Jüdisches Museum and GND subjects shared by the Volkskundemuseum, Wienbibliothek and the Nationalbibliothek. Explicit record-to-record properties are nearly absent, so relations between records come from shared entities, places and dates.

Of the 118,097 Wienbibliothek letters, 101,475 have a GND subject and 112,608 a GND creator. In 94,952 the recipient's surname from the title equals the surname of a GND subject, and in 90,815 of these the writer is a GND creator as well. The letters thus form a correspondence network with authority identifiers for at least 77 % of them. An independent matching with more spelling normalisation found 84.6 % recipient matches, so the true share is somewhat higher.

## Known artefacts and placeholders

These values are statements of absence or artefacts and must not become places, dates or entities (counts from `eda_S3.json` and `field_profile.json`).

| Value | Field | Provider | Values |
|---|---|---|---|
| o.O. (ohne Ort) | `spatial` | Wienbibliothek | 33,448 |
| unbekannt | `spatial` | Volkskundemuseum | 5,064 |
| [S.l.], [s.l.], [Ohne Ort], [S l.], o O. | `spatial` | Wienbibliothek | 1,704 |
| [?] | `spatial` | Volkskundemuseum | 2 |
| [ohne Jahresangabe] | `created`, `issued` | Wienbibliothek | 16,146 |
| undatiert, ohne Datum | `date`, `temporal`, `created` | Keltenmuseum and others | 1,491 |
| "photograph: unbekannt", "Entwurf: unbekannt" | `created` | Akademie | 676 |
| empty string | `date`, `temporal` | Salzburg Museum, Keltenmuseum | 3,420 |
| year range in `coverage` | `coverage` | MAK | 81,771, a date, not a place |
| `dateMin` in year 0 or 118 | search document | Albertina, Salzburg Museum, Wienbibliothek | within the 243 suspect records |
| `placeholder#…` ids | EDM `spatial`, `creator` | Wien Museum | not resolvable |
| bare labels as entity ids | EDM `creator` | Albertina | "Anonym", "Französisch" |
| repeated CC0 URIs | `edmRights` | Akademie | 734 records |

Cataloguer brackets ("[Wien]", "[1786]") mark values the cataloguer supplied. They are usable, and the statement records that the record did not state them directly.

## First slice: Graz Museum

All OPEN records of the Graz Museum are harvested with `python scripts/harvest.py "Graz Museum" graz-museum` into `data/graz-museum/` (315 records, all CC0, each with its object record) and form sample S0.

- Content. Photographs of the Graz townscape by Leopold Bude, a few with a studio or publisher as manufacturer. The descriptions date most photographs to the late 1880s and 1890s and often add what happened to the place later, including demolitions in the 1900s.
- Object record. Creator, place and every subject are entities with their own identifier. 102 of the 195 distinct subjects have an `exactMatch` to the GND (`data/analysis/edm_profile_graz-museum.md`). The one place entity is "Graz", without authority link.
- Subjects. About ninety distinct subjects name streets, squares, buildings or addresses in Graz, the rest are districts, building types and depicted content. A large share recur in five or more records.
- Descriptions. Every description opens with the same sentence about Bude documenting the changing townscape, and the record-specific content follows. Statements must be cited from the specific part.
- Dates. `created` gives wide ranges such as 1883–1930, which `dateMin`/`dateMax` reproduce, while the description usually names month and year of the shot. A Trust check has to say which one an answer rests on.

## Earlier sample-based tables

Before the full harvest, `scripts/explore_density.py` and `scripts/explore_candidates.py` profiled 100 to 400 records per provider on the morning of 2026-11-30. The census above supersedes their fill rates. One finding is not covered by the census. The median description is longest for the Mahler Gesellschaft (several hundred characters of formulaic concert programmes), followed by the Graz Museum, the Volkskundemuseum and the Salzburg Museum, while the large providers have none or a formula ("A PreservedSpecimen of <taxon>"). Shared subject strings across collections are few and generic, with two dozen townscape subjects shared by the Graz Museum and WIFAR.

## Reproducing the figures

```
python scripts/harvest_open.py                     # data/open/, search form
python scripts/sample.py                           # data/samples/, export form
python analysis/profile_fields.py                  # data/analysis/field_profile.{json,md}
python analysis/eda.py --stage S3                  # data/analysis/eda_S3.{json,md}, plots/S3/
python analysis/profile_edm.py --export data/samples/S3/<file>.jsonl.gz ... --name S3
python analysis/profile_edm.py --slice data/graz-museum
python analysis/probe_api.py                       # data/analysis/api_probe.json
python -m pytest tests/data
```

Data: Kulturpool and the holding institutions named in each record. Metadata under CC0.
