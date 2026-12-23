---
title: Data
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-12-22
generated-with: Claude Code (Opus 5.5), backend operator; revised with Claude Fable 5.2
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Data template
  version: 0.3
  url: https://dhcraft.org/Promptotyping/templates/data.md
knowledge-sources:
  institutions:
    Kulturpool: https://www.kulturpool.at
related: [api, case-catalogue, pipeline, reconciliation, relations, benchmark, data-model, plan]
---

# Data

What the Kulturpool holding delivers, field by field, and what its place and date fields mean. Endpoints, field names, types, syntax and the size of the export are in [api.md](api.md), and this document links there instead of repeating them. How all institutions use the fields, over every record, is in the [field use analysis](field-use-analysis.md). The findings feed the contract in [data-model.md](data-model.md), the stages of [pipeline.md](pipeline.md), the place cascade of [reconciliation.md](reconciliation.md), the relation set of [relations.md](relations.md), the case groups of [case-catalogue.md](case-catalogue.md) and the prompts of [benchmark.md](benchmark.md).

For the 8 December archive, see [selection and provider labels](#date-selection-in-the-december-export) and [graph coverage](#place-evidence-in-the-december-graph). Local paths such as `data/samples/stats.json` reflect the last build. Check the archive digest before comparing runs.

Unless a later export is named, counts are a snapshot of the export of 26 November 2026 and the harvest of 30 November 2026. The scripts named under Reproducing the figures produce them. Their local outputs have since been overwritten by the December export, and this document keeps the counts a decision rests on. The figures in [figures/](figures/) cover every record, as the material does ([plan.md](plan.md#material)), that is the 2,662,345 records of 177 [providers](#provider-and-collection) in `data/samples_all/` (analysis name A3). Numbers in the text count the 770,175 records [OPEN by aggregation rights](#open-by-aggregation-rights) unless a passage says otherwise, because the text predates the widening of the material. The undated figure covers these records only, because Kulturpool's `dateMin` exists for the harvested records alone, and the harvest holds the records OPEN by aggregation rights. Where the other figures need a date and `dateMin` is missing, they take the years in the date fields. The figures sort records into five licence classes that follow the image rule of [plan.md](plan.md#material), [image class OPEN](#image-class-open) (Public Domain, CC0), CC BY (with BY-SA) and CC BY-NC (with BY-NC-SA), ND / NoC-NC (CC BY-ND, CC BY-NC-ND and rightsstatements NoC-NC, shown unchanged or non-commercially), and not shown (InC, InC-EDU, NKC, other and missing rights). The SVGs are rendered by `analysis/figures.py` with the colours of [plan.md](plan.md#display-and-design) (Colours); each answers the question in its title, and its explanation and source stand in its description and in `figures/index.json`.

## Terms

### OPEN by aggregation rights

A record is OPEN by aggregation rights when the `edmRights` of its aggregation is the Public Domain Mark or CC0, as `scripts/sample.py` counts it. The sample stages and the harvest select by this criterion, so the 770,175 records of S3 are the records OPEN by aggregation rights in the November export. The December export has 770,282 of them in 36 collections, with Stift Klosterneuburg as the new one. The OPEN filter of the Kulturpool search is a different reading, which the section Rights compares.

### Image class OPEN

Image class OPEN is the first of the five licence classes of the figures. It is read from the rights of the image, in the order in which the pipeline reads `objectRightsUri`, from `isShownBy`, else from the `object` thumbnail, else from the aggregation's `edmRights`. In the figures the most restrictive part of a concatenated statement decides (`eda.licence_class`). `pipeline/normalise.py` does not split concatenations yet, so it reads a CC0 statement chained with CC BY as CC0 (see Rights). The two terms part where the image carries other rights than the aggregation. The OÖ Landes-Kultur specimens are OPEN by aggregation rights and fall into the image class CC BY-NC, because their `isShownBy` images are CC BY-NC (see Rights).

### Provider and collection

A provider is the label in the aggregation's `dataProvider`. One label can cover several institutions, as the [December audit](../analysis/date-evidence-2026-12-12.md) notes. The graph makes each provider a node `kp:collection/<slug>` ([data-model.md](data-model.md#record)), and the figure titles call these nodes collections, so a collection in a figure title is one provider. The text says provider. An institution's own collections named in `isPartOf` ("Graphische Sammlung") are a different unit and are named as such where they occur.

The S2 sample includes all 35 providers with OPEN records in the November export. Ten contribute their entire OPEN holding and the other 25 contribute 300 records each. Across the 7,892 sampled objects, 5,014 have a date and 3,090 have a primary placement. These groups overlap at 2,333 objects. Twelve providers have no object with both a date and a placement. Of those twelve, eight have placed objects without dates. Four providers have no placed object in S2.

The November geographic export, originally written to `data/site/full-open/site-audit.json`, counts 631,954 dated records and 188,371 placed records. It counts 177,365 with both, 454,589 with a date alone, 11,006 with a place alone and 127,215 with neither before interface filters. Three providers have no primary placement in this build: Museum für Dorfkultur Großengersdorf, Museum Horn and Universität für angewandte Kunst Wien. The [build recipe](pipeline.md#build-a-local-full-open-site) identifies the graph inputs. The [collection workspace coverage](#place-coverage-in-the-full-open-workspace) uses the later export and counts records eligible under the stated display settings.

## Sources

The holding reaches the project in two forms, and the pipeline needs both.

| | Export form | Search form |
|---|---|---|
| Where | `data/raw/records_export_full.tar.gz`, samples in `data/samples/` and `data/samples_all/` (`scripts/sample.py`) | `data/open/<provider>.jsonl.gz` (`scripts/harvest_open.py`) |
| Unit | one EDM aggregation per line, `{"kp_id", "src_id", "institution_id", "pipeline_id", "content"}` | one flat search document per line |
| Has | the record as the institution delivered it, entities with ids, `prefLabel`, links (`exactMatch`, `sameAs`), coordinates where delivered, image rights on `isShownBy` | Kulturpool's derived `dateMin`/`dateMax`, `edmRightsReusePolicy`, `previewImage`, provider keys |
| Lacks | `dateMin`/`dateMax`, `edmRightsReusePolicy`, `previewImage` | entity ids, links, coordinates, all but the first rights statement |

The export holds one JSON Lines file per institution pipeline, with the compact JSON-LD keys of the object endpoint ([api.md](api.md#export-nightly-dataset)); `dataProvider` is a string for most providers and a language map for some. Per provider, the number of records OPEN by aggregation rights equals the count of the legacy search's OPEN filter, which the harvest uses (`data/samples/stats.json` against `data/open/manifest.json`). The two forms join on the Kulturpool UUID (`kp_id`, `id`, and `https://id.kulturpool.at/<uuid>/aggregation` in EDM). The sample stages S0 to S3 are defined in [plan.md](plan.md#sample-stages).

### Sample stage sizes

Sizes in the export of 26 November 2026 (`data/samples/stats.json`).

| Stage | Records |
|---|---:|
| S0 | 315 |
| S1 | 924 |
| S2 | 7,892 |
| S3 | 770,175 |

## Rights

The Kulturpool API reference states that metadata are published under CC0 (read on 2026-11-30), so the metadata of every record may be processed and published. The rights statements apply to the digital object and its images, and the image rule is decided in [plan.md](plan.md#material). How a record carries several rights statements and how the search filter treats them is in [api.md](api.md#facet-counts-on-2026-11-30).

Where the image rights sit differs by provider (`analysis/profile_edm.py`, `data/analysis/edm_profile_S3.md`). The image in `isShownBy` carries the aggregation's rights for Albertina, Wien Museum, Volkskundemuseum Wien, WIFAR, Graz Museum and the ARCHE-hosted providers. For OÖ Landes-Kultur the aggregation is CC0 while every `isShownBy` image is CC BY-NC, and a handful of Mahler Gesellschaft records have InC images. Most smaller providers state no rights on `isShownBy`. Because the legacy search lists only the first rights name, a CC0 OÖ record looks unconditionally open there.

Rights URIs must be compared after normalisation, because the Akademie sends `…/zero/1.0/deed.de` and concatenations of it (734 records with a repeated CC0 URI). In 21 Akademie records the concatenation chains CC0 with CC BY. They count as CC BY, because the most restrictive part decides (`scripts/sample.py`, `eda.licence_class`, `data/samples/stats.json`). The pipeline does not apply this yet: `rights_name`, `preview_allowed` and the attribution line in `pipeline/normalise.py` read a concatenation as a whole, so these 21 records would get CC0 as image rights. S1 and S2 hold only CC0 chained with CC0, where the result is the same. Whether a preview image is reachable is not yet checked.

The OPEN filter of the v2 search finds 17 records more than are OPEN by aggregation rights (770,192 from 36 providers on 2026-11-30, [api.md](api.md#facet-counts-on-2026-11-30)). They are 10 records of the Internationale Gustav Mahler Gesellschaft and all 7 of the Österreichische UNESCO-Kommission, checked by query on 2026-11-30. They carry several rights statements whose first is not open, for example CC BY, InC and CC0 in that order, and the v2 filter matches a record when any statement is open. The counts in this document follow the aggregation's statement and leave these 17 out. Under all-records material they belong to it by their other statements.

## Holding overview

770,175 records OPEN by aggregation rights from 35 providers, every provider complete against the `found` count of the legacy search, no duplicate ids, images and texts only (`data/samples/stats.json`).

| Provider | Records OPEN by aggregation rights | Kind of record |
|---|---|---|
| OÖ Landes-Kultur GmbH | 184,713 | herbarium and zoological specimens from ZOBODAT, title is the taxon |
| Wienbibliothek im Rathaus | 166,012 | letters (118,097 titled "Brief an …") and printed books, catalogue records without description |
| Albertina | 137,747 | prints and drawings, title, artist and date |
| Wien Museum | 105,923 | prints, photographs and objects with Iconclass subjects |
| MAK - Museum für angewandte Kunst, Wien | 82,077 | applied arts and design, period as text |

Thirty smaller providers follow, from the Österreichische Nationalbibliothek, the Volkskundemuseum Wien and the Kunstsammlungen der Akademie der bildenden Künste down to local museums with a handful of records.

Completeness differs more between providers than between fields (`analysis/eda.py`, `data/analysis/eda_S3.md`). Over the records OPEN by aggregation rights, 27 % have a usable place, 83 % a date in some field, 69 % a derived `dateMin`, 80 % a creator, 43 % a subject and 34 % a description. Treating placeholders and MAK's `coverage` periods as no place (`place_date_quadrants` in `eda_S3.json`), 26 % carry place and date, 57 % only a date, 1 % only a place and 16 % neither. The most frequent field combinations are place, date, creator and subject together, date and creator only, and date, creator and description.

![How full are the records of each collection?](figures/02-completeness.svg)

All records, export of 26 November 2026.

![How many records of each collection carry a place, a date, both or neither?](figures/01-place-and-date.svg)

All records, export of 26 November 2026.

Among the records OPEN by aggregation rights, authority vocabularies differ by provider. GND covers nearly all records of Wienbibliothek, the Nationalbibliothek, the Volkskundemuseum, Belvedere and the Graz Museum (through the `exactMatch` of its subject concepts) and most of Albertina and the Akademie. Iconclass covers nearly all of Wien Museum and the Jüdisches Museum. Getty AAT covers Salzburg Museum and Keltenmuseum fully, MAK mostly and Albertina partly, ULAN the Museum der Moderne Salzburg. GeoNames appears for MAK (its building), Mahler Gesellschaft, the Freud Museum and part of Belvedere, Wikidata and VIAF only in the ARCHE-hosted providers and the Jüdisches Museum. OÖ Landes-Kultur, READ-COOP, WIFAR and most local museums carry no URI at all.

![Which authority vocabularies does each collection link to?](figures/03-vocabularies.svg)

All records, export of 26 November 2026.

### Object types in the OPEN workspace

Of the 770,175 records in the S3 workspace, 272,675 have no entry in the [object-type mapping](../site/workspace_types.json) for their supplied types. Three collections account for 205,220 of those records. The counts below come from the catalogue and its detail shards in build `9cee96f037c57d56483b4233`. Each source literal counts once per object. One object can supply several languages.

| Collection | Objects with undetermined type | What the source supplies |
|---|---:|---|
| Albertina | 70,434 | 65,489 carry the literal `Klebebandseite`. Establish whether the research comparison concerns the album page or the work mounted on it. [Example record](https://kulturpool.at/objekte/ffb41a94-1835-4a51-8edf-339372ad09a3) |
| Wien Museum | 70,095 | 44,318 have no `dc:type` literal. Of the records with literals, 5,635 carry `Periodika/Zeitschriften/Zeitungen`. [Example record](https://kulturpool.at/objekte/4225b105-4312-478f-8a90-a49a79db5924) |
| MAK | 64,691 | 9,004 carry `Ornamentstich` and 9,004 carry `ornamental engraving`. Count distinct IDs when assessing a bilingual rule. [Example record](https://kulturpool.at/objekte/0c7c6a47-726a-48ba-a13a-658e7b3b5004) |

The raw field `aggregatedCHO.hasType` contains additional type evidence for 8,882 objects in the audited residual. Stage 1 retains the original item path, concept identifier and labels with their supplied language tags in `hasType`. The Keltenmuseum Hallein pilot matches the exact supplied Getty AAT identifier for architectural drawings and writes `drawing` proposals for review. Each proposal includes the UUID, source file and line, verbatim identifier, producer and run fingerprint. The graph and workspace can consume this field after integration into their shared contract. [S3 audit](../analysis/s3-type-findings.md) and [proposal replay](../analysis/s3_type_proposals.py).

## Fields read against their EDM meaning

Kulturpool's guide to EDM (wissen.kulturpool.at, book "Europeana Data Model (EDM)", read 2026-11-30) defines the place and time fields. At least one of `dc:subject`, `dcterms:spatial`, `dcterms:temporal` and `dc:type` is mandatory, the fields below are otherwise recommended, and ISO 8601 is recommended for dates. The column Observed use is this profile's reading of the values.

| Property | Kulturpool definition | Observed use |
|---|---|---|
| `dcterms:spatial` | the place or area the object depicts or thematises | depicted place for Graz Museum, READ-COOP and part of Wien Museum. Place of writing or printing for Wienbibliothek, exhibition venue for Belvedere and Künstlerhaus-Archiv, concert city for Mahler Gesellschaft, depicted place or place of manufacture by explicit prefix for the Akademie, home village for local museums |
| `dcterms:temporal` | the period the object depicts or thematises | depicted period for the Volkskundemuseum ("Grönlandreise … 1906") and Wienbibliothek ("Geschichte 1848"), survey years for READ-COOP, concert years for Mahler Gesellschaft, periods and years for WIFAR. At the Salzburg Museum and the Keltenmuseum `temporal` repeats `date` value for value |
| `edm:currentLocation` | current location, institution or storage | MAK (GeoNames of its building, every record), shelf and accession marks for Wienbibliothek and the Volkskundemuseum, holding locations for Salzburg Museum, Keltenmuseum and Belvedere |
| `dc:coverage` | contextual, temporal or spatial description, discouraged in favour of the specific fields | period as year range for MAK, places and `TimeSpan` entities for the Freud Museum |
| `dcterms:created` | date or period of creation | creation date for most providers, with role prefixes at the Akademie |
| `dcterms:issued` | date of publication | publication year for Wienbibliothek and Belvedere, a further date for Wien Museum ("um 1900") and some Volkskundemuseum records |
| `dc:date` | another date significant for the object | variable use in Wien Museum reproductions (see [December cases](#date-roles-in-the-december-graph)), creation date for Salzburg Museum, Keltenmuseum, Künstlerhaus-Archiv and the Freud Museum, collecting date of OÖ specimens |

By this definition the Wienbibliothek, Belvedere, Künstlerhaus and Mahler Gesellschaft use of `spatial` departs from Kulturpool's guide, so a place statement keeps its field and provider. Which roles the graph assigns is decided in [plan.md](plan.md#places-and-time) (Place roles). How Kulturpool derives its search field `date` and `dateMin`/`dateMax` from these fields is in [api.md](api.md#date-convention); since the derivation falls back to `temporal`, a derived span can mix creation time and depicted time.

## Search document fields

S2 contains up to 300 records per provider from the nightly export’s OPEN-by-aggregation-rights subset. Collection counts reflect the cap and the rights filter. See the [sample stages](plan.md#sample-stages).

The S2 source supplies EDM categories for all 7,892 objects. There are 6,401 `IMAGE` and 1,491 `TEXT`, with the same counts in the graph. The source supplies a `dcType` key for 7,466 objects. Of those, 7,105 yield a usable value and 361 yield none. The other 426 omit the key, leaving 787 records with an empty graph array. The graph contains 839 distinct literal strings across its source type arrays, including delivered labels from different languages and concept identifiers. The [record contract](data-model.md#record) defines the flattening and exact string deduplication behind this count. A record with an empty source type array can still have an EDM category.

The [Albertina portfolio](https://kulturpool.at/objekte/854a3efd-93e6-4122-9707-dae17470dec5) supplies German, Spanish, Dutch and English labels alongside the Getty Art & Architecture Thesaurus identifier `http://vocab.getty.edu/aat/300179434`. Each of those strings can be matched exactly. Counts for individual strings can overlap when an object supplies several. The collection workspace enables cross-collection type comparisons for the terms covered by its [versioned mapping](../site/workspace_types.json).

Fill rates per field and provider are in `data/analysis/field_profile.md` (`analysis/profile_fields.py`). By fill, the fields of the harvested search documents (records OPEN by aggregation rights) fall into four groups.

- Every record: identifiers, title, provider and pipeline keys, `edmType`, the first rights statement, `isShownAt`, `isShownBy`, `previewImage` and the legacy object URL.
- Most records: `dcType`, `creator` (about four in five), `isPartOf`, the derived `dateMin`/`dateMax` (about seven in ten) and `language`.
- About half to a third: thumbnail (`object`), IIIF manifest, `subject`, `created`, `medium`, `description`, `spatial` (placeholders included), `date` and the rights holder in `dcRights`.
- Few records: `intermediateProvider` (JACQ for all OÖ specimens), `contributor`, `coverage` (MAK periods, Freud Museum places), `temporal`, `issued`, `publisher` and `disclaimer`.

Descriptions are longest at the Mahler Gesellschaft (formulaic concert programmes), the Graz Museum, the Volkskundemuseum and the Salzburg Museum, while the large providers have none or a formula ("A PreservedSpecimen of <taxon>"). Every Graz Museum description opens with the same sentence about the photographer of the series documenting the changing townscape, so a statement is cited from the record-specific part that follows. These two findings come from a first profile of a few hundred records per provider on 2026-11-30, before the census.

## Time

### Formats of the date strings

`analysis/eda.py` classifies every value of `created`, `date`, `issued`, `temporal` and date-like `coverage` by ordered patterns and proposes an EDTF rendering per class; counts, examples and the EDTF per class are in `data/analysis/eda_S3.md` (date string classes). Single years, year ranges ("1701-1800" at MAK) and ISO days (OÖ collecting dates) dominate. Approximate years ("um 1900"), placeholders, free text with a year ("zwischen 1650 und 1664"), German days, open bounds ("vor 1883"), cataloguer-bracketed ranges and years ("[1770-1801]", "[1786]", marked as supplied), parts of centuries ("2. Hälfte 18. Jahrhundert"), approximate ranges, centuries, ISO months, years with a note ("1796 (Erstausgabe 1526)"), period names ("Hallstattzeit") and empty strings follow in that order. Smaller classes cover German months, month names, century ranges, uncertain years ("1553?"), abbreviated ranges ("1858-63"), decades, BCE ("ca 800 v. Chr."), day ranges ("16.-27.1.1928") and a residue of typos and two-digit years. The pattern list is a profiling instrument for `pipeline/timespan.py`, the original string stays with every normalised span, and how far the pipeline's rules read the values is measured in [case-catalogue.md](case-catalogue.md).

![In which formats do the institutions write their dates?](figures/09-date-formats.svg)

All records, export of 26 November 2026.

### Roles inside date strings

Four providers write the role of a date into the date string, as a prefix or a note in parentheses (`analysis/time_place_detail.py`, `data/analysis/detail_S3.md`, item 2, with counts per term).

- Kunstsammlungen der Akademie, in German and English: Entwurf/draft, Aufnahme/photograph, Original, Drucklegung/printing, Kopie/copy ("Entwurf: 1817 - 1818"), a few values with two roles on two lines.
- Volkskundemuseum Wien: Aufnahmedatum, datiert, Herstellungszeit, Vorlage, Druckplatte and combinations ("vor 1908 (Aufnahmedatum)").
- Albertina: Skizzenbuch, Erstausgabe, Ausgabe, Auflage, Abzug ("Skizzenbuch: 1818 - 1820").
- Internationale Gustav Mahler Gesellschaft: a few dozen event notes ("08.07.1960, 07.07.1960 (Voraufführung)").

The terms name creation, design, photograph or reproduction, the original a reproduction shows (Vorlage), printing or edition, a container span (Skizzenbuch, the span of the sketchbook rather than the sheet) and events. This profile proposed a closed list of time roles from them; the list the graph uses is the `kp:timeRole` of [data-model.md](data-model.md#record), which replaces the proposal, and `pipeline/timespan.py` keeps a role prefix in `kp:original` (`rule:date-role-prefix`). The intended placement for reproductions uses the print date ([plan.md](plan.md#places-and-time), Reproductions).

### What `dateMin` and `dateMax` mean

`dateMin` and `dateMax` are derived by Kulturpool from the institution's date text; their convention and decoding are in [api.md](api.md#date-convention). Most dated records follow the year convention, and the rest are day-precise (mostly OÖ collecting dates) or sub-year ranges (`data/analysis/field_profile.md`).

Interval widths differ by provider (`data/analysis/eda_S3.md`). Single years dominate Wienbibliothek, Wien Museum, READ-COOP and Mahler Gesellschaft. Days dominate OÖ Landes-Kultur, the Freud Museum, Künstlerhaus-Archiv and Belvedere. Spans of decades to a century are frequent for the Nationalbibliothek, the Volkskundemuseum, WIFAR, the Franziskanerkloster and the Graz Museum, whose photographs carry ranges such as 1883–1930. A cube that draws a span as its start year alone misplaces these providers. How the display draws a span is decided in [plan.md](plan.md#places-and-time) (Time axis).

![How precise are the dates?](figures/06-interval-width.svg)

All records, export of 26 November 2026.

### How far the derived span can be trusted

In 523,233 of the 526,572 dated records that also have a year in `created`, `date`, `temporal` or `issued`, the year of `dateMin` equals the earliest year in that text (`analysis/profile_fields.py`, `field_profile.json`). The derivation is mostly faithful, and it loses information in four observed ways.

- Hedges are dropped. "um 1900", "nach 1860" and "1887 (?)" become plain years.
- Parsing fails on some forms. "16.-27.1.1928" yields year 0 (Albertina), an issue run "1.1807,1 - 3.1809,118" year 118 (Wienbibliothek). 243 records have a `dateMin` before year 1000, a span over 500 years or an inverted span, including the few genuine BCE dates (`dates.suspect` in `field_profile.json`), most of them in the Salzburg Museum, the Albertina and WIFAR.
- BCE values are off by a day and a year against the CE convention ([api.md](api.md#date-convention)).
- With no creation date, Kulturpool falls back to `temporal`, which names a depicted period.

Century expressions become their first year, which produces the Albertina peak in the 1400s decade. The Nationalbibliothek's "[1770-1801]" in its Lavater holdings produces the peak at 1770. The pipeline therefore parses the date fields itself and treats `dateMin`/`dateMax` as a derived reading (journal, [Details derived from the principles](journal.md#2026-11-30-details-derived-from-the-principles)).

In the full OPEN comparison of `3d8a330607a84fb572449d00` and `22fa4ac4305126b9c6c6ec56`, 47 Albertina records lost a spurious primary date after the parser rejected short comma suffixes as interval endpoints. For object `d44d0c81-fb29-4d6b-81b9-dca1d916dfd1`, the exported original `created` value is “1912, 2” and the primary time is empty with date gap `unreadable`. Its unresolved-role place proposal remains eligible on the map when that layer is enabled. The time cube requires a usable interval, so this record drops out of that layer's cube count. The comparison and case readback are in `data/qa-open-date-20261201/comparison.json` and `data/qa-open-date-20261201/reference-cases.json`.

The [December comparison](../analysis/decades-2026-12-12.md) selects equal primary endpoint years in S3. The provider exclusions measure how the composition of that selection affects place shares. They do not explain historical change or measure reader understanding. Use the linked comparison for the distinction between raw field combinations and the chapter 4 spatial profile. The two November figures below use interval starts across the earlier holding. Their counts answer a different question.

![In which decade does the derived time span of each record begin?](figures/04-decades.svg)

All records, export of 26 November 2026.

![Which periods does each collection cover?](figures/05-provider-decade.svg)

All records, export of 26 November 2026.

### Conflicts between date fields

19,005 records carry years in two or more of `created`, `date`, `temporal` and `issued`, and in 759 of them the years do not overlap (`data/analysis/detail_S3.md`, item 1). Different years are not by themselves a contradiction, because the fields can refer to different events. The November comparison found none at Salzburg Museum, Keltenmuseum, READ-COOP or Mahler Gesellschaft. The [December date audit](../analysis/date-evidence-2026-12-12.md) distinguishes exact repetition from a year paired with a longer interval starting in that year.

| Provider | Records with different years | Example |
|---|---|---|
| Wien Museum | 567 of 646 | "Contrafactur, wie der Türck Wien belagert, Anno 1529": `created` 1869, `date` 1529 |
| Wienbibliothek im Rathaus | 109 of 2,817 | `temporal` "Geschichte 1817", `issued` 1819 |
| WIFAR | 54 of 3,181 | "Capistran-Kanzel am Wiener Stephansdom": `created` 1912, `temporal` "ca 1430" |
| Volkskundemuseum Wien | 29 of 471 | `temporal` "Geschichte 1500-1600", `issued` 1893 |

The intervals can refer to distinct events. In Wien Museum object 510351, `created` dates the print and `date` matches the depicted siege. The [December cases](#date-roles-in-the-december-graph) show why this reading cannot be applied across the collection. At Wienbibliothek, the Volkskundemuseum and WIFAR `temporal` is the time the work is about and `created` or `issued` the time it was made. Kulturpool's `dateMin` lies outside the years of all date fields in only a few hundred records, so the bounds often agree numerically. That comparison cannot establish semantic roles. Each date field becomes its own time span with its role, and the primary span is chosen as [data-model.md](data-model.md#record) fixes.

### Place evidence in the December graph

The [December place audit](../analysis/place-evidence-2026-12-12.md) joins primary intervals to place roles and compares workspace identifiers with the corresponding raw fields. The Marseille record illustrates a provider rule. The Basel pair shows why a disputed link at a shared node cannot be attributed to each contributing institution. The [selection replay](../analysis/place-replay-2026-12-12.md) separates the shared selection route, URI spelling, candidate order and record-level evidence. The [value-level experiment](../analysis/value-selection-2026-12-12.md) compares selection at the individual catalogue value with selection at the shared node and reports abstentions by field. The [provider comparison](../analysis/place-coverage-2026-12-12.md) separates exact spatial wording from geography and statement losses from records losing their last selection.

### Date selection in the December export

The [December date audit](../analysis/date-evidence-2026-12-12.md) separates the effect of provider weights from differences within providers. It compares field labels, years and graph roles and traces the Kulm record into Explore.

Run `python -m analysis.date_selection` in the repository root with the 8 December 2026 archive (SHA-256 `22dd20b1ed81c4b3c6376ce710f48d7bcedd6e0efd75e64b9cdbdd55e2932f4c`) and its matching `data/samples/stats.json`. The script checks both denominators for every provider. The selection applies `scripts.sample.is_open` to aggregation rights. It is a subset of the full export. No search documents enter this comparison.

| Record measure | Full export | Selected |
|---|---:|---:|
| Records | 2,662,452 | 770,282 |
| At least one labelled date field | 2,021,450 | 576,412 |
| At least two labelled date fields | 224,546 (8.43%) | 22,915 (2.97%) |
| Four-digit year detected | 2,151,786 (80.82%) | 621,082 (80.63%) |
| Year detected without a label in the four fields | 266,704 | 81,760 |

A field counts once if `eda.values_of` returns a nonblank label in `created`, `date`, `issued` or `temporal`. Even a placeholder can occupy a field. The independent year test uses `eda.text_years`, which also reads date-like `coverage`. This explains how the year count can exceed the label count. A year match alone establishes neither the role of the date nor eligibility for the time axis. The [field use analysis](field-use-analysis.md) reports higher shares for place and date, because it also accepts dates without a four-digit year and reads the places and dates in the labels of makers.

The similar year shares hide a difference in field structure. Three provider labels account for 62.2% of all records with multiple labelled fields. The selection excludes eSel.at and Vorarlberger Landesbibliothek and retains none of the Austrian National Library's records with multiple labelled fields. Multiple fields may repeat a date. Conversely, one field can express several roles, as the Academy examples below show.

### Date roles in the December graph

Run `python -m analysis.academy_dates` on the matching S3 sample and graph. The script joins the Kunstsammlungen der Akademie der bildenden Künste Wien by Kulturpool ID. It counts each German prefix once per record, avoiding duplicate translations. Of 7,617 records, 7,612 have a role prefix in `created`. The recorded roles are Entwurf (5,329), Aufnahme (1,984), Original (151), Drucklegung (106) and Kopie (48). Six records have two roles.

All 7,259 records with an interval use the graph role `creation`. Of the others, 338 are marked undated by the institution, five lack a date and 15 are classified as unreadable. The last group includes all six records with two roles. In `bff0a72d-f79e-498e-b020-d946de030371` the source distinguishes “Aufnahme: 1881 - 1919” and “Original: um 1650”. The graph supplies no interval. This case separates loss of a distinction in a query from absence of a source date. The result describes this build and this collection.

Two Wien Museum reproductions show why field order alone cannot identify the original. In object 517782 the year of the watercolour in the title matches `created` (1896), while `date` reads “um 1900”. In object 972676 the title dates the plan to 1898/99, matching `date` (1898–1899), while `created` reads “um 2000”. The graph assigns both fields to `creation` and chooses `created` in both cases. These purposively chosen examples test a generalisation. The date of the reproduced item still needs catalogue review.

### Who fixes the meaning of a date or a place

A date on the time axis combines a year with an event. The year comes from the catalogue in every case. The event comes from the property where the catalogue uses `created` or `issued`, from the wording where the date string names it ("Drucklegung: 1599"), and from the pipeline where the property leaves it open (`dc:date`, `coverage`). Catalogue here means the record as the Kulturpool export delivers it. The export does not show whether an institution or the mapping to EDM chose the property.

| Primary dates in S3, 8 December 2026 | Records | Share of dated records |
|---|---:|---:|
| Event named by the property | 309,304 | 48.9% |
| Event named in the wording | 8,338 | 1.3% |
| Event assigned by the pipeline | 314,350 | 49.7% |
| All dated records | 631,992 | 100% |

The split runs between providers. For every provider except the Albertina, the Wienbibliothek and the Wien Museum, all primary dates fall into a single class. The pipeline assigns the event for all dated records of OÖ Landes-Kultur (collecting) and MAK (creation, from `coverage`) and for 101,716 of 105,825 at the Wien Museum (creation, from `date`). An assignment by the pipeline can be correct. The count says where the evidence for it has to be sought. It reads the date property and the date string only. At MAK the label of a maker can name the event as well, which the [next section](#what-the-dates-refer-to) counts.

A rule interpreted the year itself in 143,281 of the dated records, for example a hedge, a century or a bracketed date. The other 488,711 write out a year, a range of years or a calendar date.

Of 338,851 place statements, 91,777 name the current location. Among the remaining 247,074 the wording fixes the role in 2,772, a provider rule assigns publication in 130,616, and the role stays open in 113,686. The [value-level comparison](../analysis/value-selection-2026-12-12.md) adds that 37,556 of these 247,074 statements carry one usable identifier at their own value.

Run `python -X utf8 -m analysis.who_says_what --check` on the S3 graph. The check looks up each counted date string in the raw field it names. All 631,992 were found. The classification of properties follows [their EDM meaning](#fields-read-against-their-edm-meaning) and is a decision of this analysis.

### What the dates refer to

The full list of forms, with field, provider, rule and example, is in [date-forms.csv](figures/date-forms.csv). It holds 704,135 values in 1,819 forms. A form replaces digits by 9 and names by A. Three tests use evidence inside the same record.

- **Working life of the maker.** Of 35,918 year ranges in `created` at the Albertina, 32,866 belong to records that give life dates of a maker. In 19,335 of these the range ends in the maker's death year. With makers of other records assigned at random the number is 186. The start most often lies exactly 20 years after birth (6,958). The range therefore appears to state when the maker could have worked, although the property reads as a creation date. Most of these records are album pages (Klebebandseite).
- **Role at the maker.** At MAK the year range in `coverage` recurs in the label of a maker together with a role in 38,193 records, for example "Joseph Ulrich Danhauser (Entwurf: Wien, 1814-1829)". The pipeline does not read this role. In 854 of these records every such role concerns the work a photograph or copy shows, and the range dates that work. Counting these records as named in the catalogue lowers the share assigned by the pipeline from 49.7% to 43.7% of the dated records.
- **Approximate years.** Of 51,704 years after "um" or "ca.", 70% end in 0 or 5, against 22% of plain years. Where the title names a single year, a plain year equals it in 87% of 16,918 cases and an approximate year lies within five years of it in 47% of 1,084. The title year can name an event, a person or an original, so the distance is no error rate.

At READ-COOP `date` repeats the first year of the range in `temporal` in all 6,157 records (1855 for 1855-1861, 1822 for 1822-1828). At WIFAR ranges such as 1756/1791 under "Mozartdenkmal" match the life of the person shown. This was read from titles and general knowledge, without an authority record.

A range can state a duration (an inventory book kept from 1902 to 1907) or an uncertainty (a sheet made at some point between two years). The form is the same in both cases, and no field tells them apart.

Run `python -X utf8 -m analysis.date_readings --csv knowledge/figures/date-forms.csv` on the S3 sample. `python -X utf8 -m analysis.date_patterns` counts the same dates by form, provider, century, length and object type as JSON for figures. Each record counts once, and the run stops when the parts do not add up to the sample.

### Dates in descriptions

`analysis/time_place_detail.py` looks for a day, a month or a season with a year in the description (item 3). Lying inside the span of the date fields does not make such a date a refinement of the creation date. In an agentic review (an agent, not a person) of 30 hits, 8 dated the creation and 22 another event, and none was misparsed.

In this sample of 30 a description date mostly named a different event, and the share holds for the sample only. The provider patterns that follow come from the examples of item 3 and are not counted over all descriptions. Volkskundemuseum descriptions of memorial pictures give death dates, Mahler Gesellschaft descriptions date the performed works, Belvedere descriptions the auction or opening, Jüdisches Museum descriptions the donation or purchase, WIFAR descriptions the depicted event. The Graz Museum uses one fixed sentence for the creation ("Die Aufnahme entstand im …"), and a dozen of its descriptions contradict the `created` range, for example "Oktober 1875" against 1888–1907. Dated documents of museumOrth and the Richard Simoncic-Museum state their date of issue in the description ("Datiert 1. November 1822"). Only such provider sentences that name the creation can refine a span, each with its own rule per provider, and this is a later step (journal, [Details derived from the principles](journal.md#2026-11-30-details-derived-from-the-principles)).

### Records without a date

235,115 records OPEN by aggregation rights (31 %) have no `dateMin` (`analysis/undated.py`, `data/analysis/undated_S3.md`). Their date fields put each into one of four groups.

| Group | Records | Main providers | Example |
|---|---|---|---|
| a field holds a date Kulturpool did not derive | 103,288 | MAK, Albertina, Nationalbibliothek, Wienbibliothek | `coverage` "1701-1800" (MAK), `created` "16. - 17. Jahrhundert" (Albertina), the impossible "31.04.1938" (Künstlerhaus-Archiv) |
| only a placeholder | 19,279 | Wienbibliothek, Salzburg Museum, Keltenmuseum | "[ohne Jahresangabe]", "undatiert", an empty string |
| only a period name | 2,180 | Salzburg Museum | "Hallstattzeit" |
| no date field | 110,368 | OÖ Landes-Kultur, Albertina, Nationalbibliothek, Museum der Moderne Salzburg | |

The first group needs only a parser that reads the fields Kulturpool's derivation skips. The other three, 131,827 records (17 %), carry no date in any field; the date presence count of `eda_S3.json` is slightly lower, because it counts period names and notes such as "(Aufnahmedatum, unbekannt)" as dates. The group boundaries are a pattern heuristic with known errors of a few hundred records: Künstlerhaus-Archiv `date` values such as "22003" are spreadsheet serial day numbers (22003 is 28 March 1960), and misspelled centuries, abbreviated years and Roman numerals fall into the placeholder or period group. An agentic review (an agent, not a person) with its own classifier reproduced every group within 0.1 %.

The 131,827 records all carry a title and an identifier, nearly all an object type, most a creator, an institution's collection name in `isPartOf` and a description, few subjects or a `spatial` value. The routes to a date differ by provider.

| Route | Records | Where | Caveat |
|---|---|---|---|
| creator with an authority id, whose life dates a lookup could add | 36,995 | Albertina, Wienbibliothek, Museum der Moderne Salzburg (ULAN), Nationalbibliothek | a lifetime spans decades |
| creator life dates delivered in the record | 18,535 | Albertina (`biographicalInformation` such as "Laibach 1745 - 1800 Wien") | the same |
| year or century in the title | 2,922 | Wienbibliothek | the year may name the depicted event |
| year or century in the description | 1,716 | Universität Wien (medals), local museums, Jüdisches Museum | in the sample of 30 under Dates in descriptions, most description dates named another event |
| dated siblings in a narrow series | 65 | Museum Kaumberg, museumOrth | `isPartOf` names broad collections ("Graphische Sammlung"), so series inheritance hardly applies |
| year in the inventory number | 5,096 | Albertina, Richard Simoncic-Museum, Keltenmuseum, Salzburg Museum | in the sample of 40 below, it dated acquisition or registration or was a running number, never the creation |

Without inventory numbers, 42,962 of the 131,827 records (33 %) have at least one route, most of them through the creator. In an agentic review (an agent, not a person) of a sample of 40 records with a route, every creator route gave only a coarse span, every inventory year named something other than the creation, and the few title and description years dated the record. These observations hold for the 40 records and give no share per route over the holding. Some Wienbibliothek creator ids lie under the GND namespace but are local ids ("M09H-10083") that a lookup cannot resolve. OÖ Landes-Kultur's undated specimens have no route: their titles name only the taxon, and the year in "Phalium glaucum (Linnaeus, 1758)" dates the first description of the species.

How these findings enter the graph is set in the journal, [Details derived from the principles](journal.md#2026-11-30-details-derived-from-the-principles): the pipeline parses the date fields itself with origin `rule`, which places the first group and reads spreadsheet serial days by a rule of its own; "undated by the institution" stays apart from "no date given"; creator life spans appear as wide rule spans, off by default; inventory years stay out. The gaps are the `kp:dateGap` values of [data-model.md](data-model.md#record).

![What do undated records carry, and which routes to a date exist?](figures/12-undated.svg)

## Place

### S2 placements after enrichment

The expanded S2 graph has 3,090 placed records out of 7,892. A comparison by Kulturpool ID with the preceding five-record pilot graph found 31 additional placements. The qualified institutional labels account for 24 and the DeepSeek extension for seven, with disjoint record sets. All 31 already had an institution-supplied date. Primary dates were identical across the two graphs. These totals describe the graph before the site's origin, role, collection and other filters. The [qualified label evidence](reconciliation.md#qualified-source-labels-in-s2) and [frozen DeepSeek extension](../pipeline/frozen/deepseek-s2-extension/README.md) document the selection and its provenance.

### Place coverage in the full OPEN workspace

The figures of this section come from the full OPEN build `22fa4ac4305126b9c6c6ec56` of the 26 November 2026 export, which is no longer kept locally. The first local build of the December export had no coordinates for these places. Build `33da7d99374a9805d9390283` takes them from the published S2 site ([pipeline](pipeline.md#build-a-local-full-open-site)). It draws 90,406 Wienbibliothek objects on the map and 87,612 in the geographic cube with proposals switched off, so its counts are not directly comparable with the table. The table counts distinct catalogue IDs with all place roles and proposals enabled and no year filter. The map requires eligible coordinates. The geographic cube additionally requires an eligible catalogue date. Each distinct place ID produces one group on the map. A record can belong to several groups. [Selection rules](../site/workspace/selection.js) and [geographic grouping](../site/workspace/geography-model.js).

| Collection | Catalogue objects | Objects on the map | Distinct mapped places | Objects in the geographic cube |
|---|---:|---:|---:|---:|
| Internationale Gustav Mahler Gesellschaft | 1,752 | 1,500 | 91 | 1,496 |
| Wienbibliothek im Rathaus | 166,012 | 93,795 | 184 | 90,211 |

The Mahler collection profile counts 1,387 objects with a resolved place field. The map draws these records and 113 additional objects with proposed places. All 1,500 have an unspecified place role. The earlier view showing 113 objects drew only the proposals. At Leipzig, 92 objects have an asserted place statement and identity, and ten have a proposed statement and identity. For example, the gazetteer rule found “Leipzig” in the description of record `65d31bcf-8760-4d4c-850d-ed1f484a0df8`. Neither the mention nor the coordinates establish that a performance took place there.

### Vienna publication places, 1840–1855

The [Vienna presentation link](../site/workspace/presentation-examples.js) selects the Wienbibliothek geographic cube, its publication-place layer and catalogue dates intersecting 1840–1855, with proposed evidence switched off. In build `22fa4ac4305126b9c6c6ec56` it plots 3,027 distinct catalogue objects at 57 place IDs. The exact-year Wien group for 1848 contains 2,266 objects. The concentration describes this catalogue selection. The separate “Revolution” full-text search has its own scope and count. [Geographic grouping](../site/workspace/geography-model.js), [browser verification](testing.md#presentation-link-regression), [publication-place source field](#place-roles-per-provider).

### How Explore counts proposals

Each matching catalogue ID counts once. In the same build of November, 179,793 objects have a rule-based place proposal. One of these also has an LLM proposal on the same value. No workspace record has a proposed dating from either method. That count includes additional exported time spans as well as the primary dating. Rule normalization of an asserted institutional date leaves its review status intact. These counts describe the evidence available in Explore, including its archived Rome claim. [Export and indexing](pipeline.md#package-the-public-workspace-for-two-hosts), [matching rules](../site/workspace/proposal-filter.js).

For Albertina record `4231bb7f-6bcc-4e66-8985-bb038b396067`, DeepSeek extracted “Rom” from the first three characters of the Marcellus-Theater title and proposed the depicted-place role. The rule `gnd-unqualified-name` linked that value to GND 4050471-2, which supplies the coordinates. Both proposals retain their own producer and remain unreviewed. Explore adds this frozen S2 claim to the matching full OPEN record. [Archived claim and source span](../site/workspace/rome-evidence.json), [frozen model run](../pipeline/frozen/deepseek-s2-extension/README.md) and [browser checks](testing.md#proposal-filter-checks).

### Labels and granularity

`analysis/eda.py` reads every value of `spatial` and `coverage` and classifies their 14,505 distinct labels, placeholders and MAK's `coverage` dates included, by ordered patterns into granularity classes (`data/analysis/eda_S3.md`, with counts per class). A comma-separated label takes its finest component, so "Wien, Künstlerhaus" counts as a building, and street names without a generic suffix ("Schottenring") fall into the settlement class. By number of values the classes are settlement ("Wien", "Gemeinde Reith"), date in a place field (MAK `coverage` "1701-1800"), district ("1. Bezirk: Innere Stadt, Wien"), placeholder ("o.O.", "unbekannt", "[S.l.]"), country, building ("Kunstsalon Pisko"), region ("Galizien"), address ("Wien 1., Wipplingerstraße 34") and street. Settlements carry most place values, and the Vienna districts of the Wien Museum are the only finer level with volume. The class is an upper bound: in an agentic review (an agent, not a person) of 60 distinct labels, 10 were classed wrongly, almost all of them regions or buildings without a listed name or German suffix ("Sudetenland", "Maria am Gestade"), and one French phrase from a letter ("Ce lundi"); the date classes were wrong for 2 of 60 sampled strings. Labels in square brackets were supplied by the cataloguer, mostly at Wienbibliothek and the Volkskundemuseum. Only a small share of `spatial` values carries an authority URI, and the Freud Museum `coverage` places carry GeoNames ids.

![At which granularity do the collections name places?](figures/07-place-granularity.svg)

All records, export of 26 November 2026.

![Which place labels do the collections use most often?](figures/10-top-places.svg)

All records, export of 26 November 2026.

### Cleaning place labels

The cleaning starts from a smaller base than the granularity classes, the 10,448 distinct labels of `spatial` and `coverage` that remain once placeholders and date-like `coverage` values are left out. Stripping role prefixes, cataloguer brackets and question marks and folding case reduces them to 9,654, by under a tenth (`data/analysis/detail_S3.md`, item 4). The patterns are role prefixes ("Herstellungsort: Frankfurt am Main", "depicted site: Alexandria"), cataloguer brackets ("[Göttingen]", "Praha [u.a.]"), question marks ("[Halle?]") and comma hierarchies. The comma hierarchies take the shapes district, city ("1. Bezirk: Innere Stadt, Wien", Wien Museum, by far the largest), place, region, country ("Gemeinde Sulz, Vorarlberg, Österreich", READ-COOP), city then building or venue ("Wien, Künstlerhaus"), place then qualifier ("Rochester, NY") and a remainder ("Schloss Ambras, Innsbruck").

Historical names occur for 44 of the 49 listed former German or Italian names of places now in other states, led by Brünn, Breslau, Karlsbad, Czernowitz, Görz and Lemberg; the list is short, so the counts are a lower bound. Language variants are rare as labels ("Wien" against a few hundred "Vienna" and "Vienne", "Prag" against "Praha" and "Prague"). Most language variance sits in the entities, whose `prefLabel` carries several languages for all Wien Museum and Mahler Gesellschaft place entities, and in the Akademie's bilingual role prefixes.

`pipeline/places.py` strips the role prefix into the place role and keeps brackets and question marks as flags; hierarchies, historical names and language variants go to the cascade of [reconciliation.md](reconciliation.md), and the hierarchies that need a choice among candidates are the P4 cases of [case-catalogue.md](case-catalogue.md#case-groups-per-prompt).

### Place roles per provider

What a label means differs per provider, and only the Akademie states it ("Dargestellter Ort" and "Herstellungsort", each also in English as "depicted site" and "place of manufacture"). The column Observed role is this profile's reading. Which role the graph assigns is decided in [plan.md](plan.md#places-and-time) (Place roles) and implemented in `pipeline/roles.py`.

All 1,577 `kp:depictedPlace` statements in the S3 graph of November come from the Kunstsammlungen der Akademie der bildenden Künste Wien. Of these, 907 carry a proposed reconciliation link and 670 carry no link. The graph therefore gives no example of matching explicit depicted-place roles across two providers. The acceptance cases use [documented overlaps](testing.md#collection-workspace) in this dataset.

| Provider | `spatial` content | Observed role |
|---|---|---|
| Wienbibliothek im Rathaus | city of writing (letters) or printing (books), "o.O." in 33,448 records; nearly every letter has a `spatial` value | not stated, publication place in effect |
| Franziskanerkloster Graz | printing places of early prints and choir books (Venedig, München, Ljubljana) | not stated, publication place in effect |
| Wien Museum | district strings in two fifths of the records | not stated |
| Volkskundemuseum Wien | places and regions, "unbekannt" in 5,064 records | not stated |
| Kunstsammlungen der Akademie | prefixed labels | stated in the label |
| Internationale Gustav Mahler Gesellschaft | city names in concert records | possible event place in the source profile. The workspace exports the role as unknown. See [Mahler map coverage](#place-coverage-in-the-full-open-workspace). |
| Österreichische Galerie Belvedere, Künstlerhaus-Archiv | exhibition venues | exhibition place |
| READ-COOP SCE | cadastral municipalities | mapped area of the cadastral sheet |
| Graz Museum | "Graz" in every record, the specific places in `subject` | depicted |
| Sigmund Freud Museum | places in `coverage` | not stated |
| Richard Simoncic-Museum, Otto Berger Heimatmuseum, Ofenkachelmanufaktur Erndt and other local museums | the museum's own village in most records | not stated, likely find or holding place |

Three of the five largest providers (OÖ Landes-Kultur, Albertina, MAK) deliver no usable place in the profiled place fields, and a fourth, Wien Museum, only in part. OÖ Landes-Kultur has neither place field nor a locality in description or EDM, only a ZOBODAT link, so its specimens cannot be placed from Kulturpool data. In these fields MAK states only its building. It writes places into the labels of its makers, as in “Entwurf: Wien, 1931”, which the pipeline does not read and the [field use analysis](field-use-analysis.md#findings) counts. Wien Museum places two fifths of its records by district.

### Albertina place evidence in S3

Across all 137,747 Albertina OPEN records, the raw `aggregatedCHO` has no populated `spatial`, `currentLocation`, `coverage` or `description`. Titles name places in relation to works. Creator biographies also contain place names, such as Augsburg and London in Holbein's life dates. Those passages describe the person. In S3 build `3d8a330607a84fb572449d00`, the workspace contains 8,948 rule proposals from titles across 8,815 Albertina objects. Every proposal has role `unknown`. Zero Albertina objects qualify for the explicit-role map, even with proposals enabled. [Source sample and record IDs](../analysis/albertina-place-sample.md) and [map eligibility](../site/workspace/selection.js).

The first proposed refactor would record a gazetteer match and the evidence for its role separately, so a reviewer can assign a role to one title span while preserving the original match and its provenance. A regression test should use the sampled view “Wien, von der Spinnerin am Kreuz aus gesehen”. Before review the depicted-place selection should be empty. With a reviewed depicted role for “Wien” and its resolved identity, it should return Vienna alone. The viewpoint “Spinnerin am Kreuz”, the Rosenfeld correspondents' address and Holbein's biographical places should each remain outside that selection. The holding institution's coordinates supply no evidence for these roles.

### Places named in title or subject

The profiling work package DATA-03, which examined date-field conflicts, date roles, dates and places in text and label cleaning for the normalisation decisions ([handover](../mission-control/lanes-history.md#data-03)), sized the places in titles and subjects. `analysis/time_place_detail.py` (item 5) looked up word sequences of titles and subjects of the 561,838 records OPEN by aggregation rights without a usable place field in a gazetteer of 3,704 cleaned labels that occur at least three times in the holding's place fields. This analysis gazetteer sized the question and is distinct from the pipeline's `rule:gazetteer-text`, which matches against the reconciled places of the sample with context filters and whose precision is measured in [pipeline.md](pipeline.md#enrichment-in-detail). The analysis found a place in the title of 43,795 records, in the subject only of 4,300 and in both of 3,979 (per provider in `detail_S3.md`, item 5).

Most title hits fall to Albertina ("Beschrifteter Grundriss vom Marsfeld in Paris"), MAK ("… auf der Weltausstellung in Paris 1867"), Wien Museum and the Salzburg Museum ("Stempel, Städtische Leihhaus-Direktion Salzburg"), a few hundred each to the Jüdisches Museum and OÖ Landes-Kultur ("Ditrichum crispatissimum (Müll.Hal.) Paris", a false hit).

The matches include homonyms. "Paris", "Hall" and "Frauenfeld" are author names in the OÖ taxa, "Leiden" stands in "Leiden Christi", "Horn", "Hagen" and "Fulda" are surnames, "Quelle", "Sommer" and "Essen" common nouns. An agentic review (an agent, not a person) of 100 matched records, stratified by provider, found a place of the record in 66, a real place in another sense in 15 (a title such as "Erzherzog von Österreich", a saint's epithet, the flight to Egypt) and a homonym in 19. Weighted by provider, this sample estimates that 69 % of the analysis matches name a place of the record, highest for the Salzburg Museum (8 of 8) and MAK (18 of 23), zero for OÖ Landes-Kultur (0 of 8). Names outside the holding's vocabulary are not found at all. These findings shaped the pipeline rule (homonym and context filters, OÖ specimens left out) and the order in which the LLM step sees only records the rule leaves without a place. The [S2 pilot decision](journal.md#2026-11-30-details-derived-from-the-principles) initially hid places inferred from text. In the full OPEN workspace, new geographic selections show them in the applicable place layer. See [place coverage](#place-coverage-in-the-full-open-workspace).

![Where could each record's place come from?](figures/08-place-sources.svg)

All records, export of 26 November 2026.

### Places in the EDM records

The EDM record adds entities with identifiers for some providers (`data/analysis/edm_profile_S3.md`).

- GND on `spatial` entities: Wienbibliothek (a small share of values), Volkskundemuseum (some GeoNames), Nationalbibliothek, Belvedere (mostly GeoNames).
- GeoNames on the Freud Museum `coverage` places, beside a few local ids and TimeSpans.
- ARCHE ids with `sameAs` to GeoNames, GND, Wikidata or Pleiades and coordinates on every entity: Mahler Gesellschaft, Franziskanerkloster Graz, Austrian Centre for Digital Humanities.
- Ids without authority: Wien Museum (`placeholder#place-<n>`), Graz Museum (`urn:GrazMuseum5:place`).
- MAK `currentLocation`: GeoNames and coordinates of the museum building.

Apart from MAK's building, coordinates delivered by an institution exist for the ARCHE-hosted providers only. MAK's coordinates locate the museum, the current holding place of every object, and say nothing about where an object was made or what it shows. All other placements need reconciliation ([reconciliation.md](reconciliation.md)). Institution coordinates without an authority link stay as `kp:institutionGeo` and do not position a record ([data-model.md](data-model.md#entities)). GND identifiers appear as `http://d-nb.info/gnd/` and `https://d-nb.info/gnd/` and must be normalised before joining. Some institution authority URIs name a different place than the label; the cases and their handling are in [reconciliation.md](reconciliation.md#open-cases-by-reason).

## Entities and linking fields

Agents and subjects carry identifiers for a minority of providers (`data/analysis/edm_profile_S3.md`, overview).

- GND identifiers as entity ids: Wienbibliothek (creator, subject, contributor, publisher, spatial), Nationalbibliothek (creator, contributor, subject, spatial), Volkskundemuseum (subject, contributor), Belvedere (creator, contributor), MAK (contributor, in about a third of its records), Albertina (creator, with `sameAs` to Wikipedia and the Österreichisches Biographisches Lexikon).
- Local identifiers with GND links: Graz Museum (`urn:GrazMuseum5:{agent,place,concept}`, `exactMatch` to GND on about half of its concepts), Salzburg Museum (person pages with some GND links), Mahler Gesellschaft and Franziskanerkloster (ARCHE ids with GND, VIAF and Wikidata).
- Vocabularies: Iconclass subjects (Wien Museum, Jüdisches Museum), Getty AAT types and subjects (Albertina, Salzburg Museum, Keltenmuseum, MAK), ULAN creators (Museum der Moderne Salzburg), VIAF creators (Jüdisches Museum).
- Identifiers without authority: Wien Museum (`placeholder#p<n>` for persons), Keltenmuseum (person pages), bare labels as ids for Albertina's anonymous and school attributions ("Anonym", "Französisch").

Linking potential, counted over entity ids after GND normalisation (`data/analysis/eda_S3.md`, linking fields; `links` in `eda_S3.json`). [relations.md](relations.md) builds on these counts and links here.

| Property | Records with id | Distinct ids | Ids in 2+ records | Ids shared across providers |
|---|---|---|---|---|
| creator | 408,405 | 34,437 | 20,300 | 1,457 |
| subject | 280,637 | 14,337 | 8,966 | 705 |
| contributor | 72,443 | 8,778 | 3,342 | 300 |
| spatial | 54,289 | 1,638 | 757 | 81 |
| publisher | 2,089 | 374 | 177 | 11 |
| isReferencedBy | 1,757 | 3,437 | 109 | 0 |
| isRelatedTo | 1,755 | 1,757 | 1 | 0 |

Creators shared across providers are mostly artists held by Albertina, Akademie, Nationalbibliothek and Belvedere. The largest subject hubs are Iconclass concepts shared by Wien Museum and the Jüdisches Museum and GND subjects shared by the Volkskundemuseum, Wienbibliothek and the Nationalbibliothek. Subject strings shared across providers are few and generic. Explicit record-to-record properties are nearly absent, so relations between records come from shared identifiers, places and dates.

The S3 workspace export of November profiles person evidence for 236,323 objects, including 141,708 with an authority identifier. It contains 349 person identifiers occurring in at least two providers. Person connections use creator, contributor and subject entries in the nightly export. The projection requires evidence that an agent is a person and uses GND or Wikidata identifiers supplied by the source. It keeps the original field as the role. Wienbibliothek therefore contributes no person: it delivers every creator and contributor as an untyped `Agent` with a GND identifier and a name only, persons ("Suttner, Bertha von") and corporate bodies ("Artaria und Compagnie", "Wien Magistrat") in the same form, and no life dates. The Provenance view counts these objects as unreadable with the reason `untyped-name`. The authority cache does not change this, because stage 4 looks up places only. Admitting them would need the GND entity type of each identifier, a person lookup the pipeline does not make, and is a contract decision. The network counts above concern a wider set of identifier-bearing entities and link fields. [Person projection rules](../site/workspace_people.py) and [authority-backed acceptance example](testing.md#collection-workspace).

![How many entity identifiers recur, and how many link collections?](figures/11-linking-identifiers.svg)

All records, export of 26 November 2026.

Of the 118,097 Wienbibliothek letters, 101,475 have a GND subject and 112,608 a GND creator (`wienbibliothek_letters` in `eda_S3.json`). In 94,952 the recipient's surname from the title equals the surname of a GND subject, and in 90,815 of these the writer is a GND creator as well. These 90,815 records meet the matching criteria for a candidate correspondence network (76.9 % of the letters). A surname match can identify several people. The profile does not count how many candidates also have an eligible letter date. An agentic review (an agent, not a person) repeated the recipient matching with more spelling normalisation and found 84.6 % matches. No script reproduces that figure, so it is an estimate suggesting that the share lies above the 77 % the script measures. The relation built on it is `kp:correspondence` in [relations.md](relations.md#relation-set).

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

## Provenance shares in the workspace

The workspace publishes counts ([site design](../site/DESIGN.md#provenance-view)) that divide each collection's objects by where the value that places them in the workspace came from, for date, place, person and object type. Every object counts once per column, at its strongest value in a fixed precedence. The state definitions and the decisions of 9 December 2026 stand in the site design; `site/workspace_ledger.py` implements them and `analysis/ledger_recount.py` recounts them independently from the graph.

- Supplied, normalised by a rule (decision 1, a setting). A date counts as Supplied when the institution's value is a plain year, year range or ISO date that a rule only reads (`PLAIN_DATE_RULES` in `site/workspace_ledger.py`: `rule:date-year`, `rule:date-range`, `rule:date-iso-day`, `rule:date-iso-month`, without qualifiers). Every other date a rule reads, such as "um 1750" or "Entwurf: 16. Jahrhundert", counts as Supplied, normalised by a rule. Moving the boundary changes only this set.
- Object type has no Supplied state. Every mapped type passes through the workspace type mapping (`site/workspace_types.json`) and counts as normalised.
- Open bounds ("vor 1899") and depicted-only dates count as Supplied, unreadable or unresolved, with the reason in the aggregate.

These shares differ from the data profile above for several reasons. The profile counts the search documents of the records OPEN by aggregation rights and reports 27 % with a usable place, 83 % with a date in some field and 69 % with Kulturpool's derived `dateMin` ([Holding overview](#holding-overview)). These counts cover objects of the built graph instead. The question Processing of Institutions shows them, as the removed view Provenance did until 23 December 2026. The count reads only the primary time span (`kp:timeSpan`), not any date field. It leaves the current location out of the place column. It separates a source's placeholder ("o. J.", "unbekannt") from a missing field. And it does not count Kulturpool's `dateMin` as a producer, an open extension.

The first count over the holding comes from the export of 8 December 2026, built offline on 9 December 2026 without an authority cache and without any LLM stage. Its figures stand in the published aggregate `workspace/ledger-<hash>.json` of that build and in the [journal entry](journal.md#2026-12-09-count-the-provenance-view-over-the-open-holding). Date, person and object type are counted as the definitions intend. The offline graph has no authority coordinates. The place column has no supplied, normalised or rule placements. The workspace includes one archived model proposal for Rome. The remaining records fall under unreadable or unresolved, explicit absence or missing field. Interpreting geographic coverage requires a separate build with the matching authority cache.

## Case catalogue

The inventory of every date and place value by pattern signature, with the case groups for the LLM benchmark, is [case-catalogue.md](case-catalogue.md).

## Open points

- The counts in the text refer to the records OPEN by aggregation rights and have not been recounted on all records, while the figures cover every record. The [field use analysis](field-use-analysis.md) counts what, who, where and when over all records of the 8 December export. The undated profile needs `dateMin` and therefore covers the records OPEN by aggregation rights only.
- Where the InC statements matched by the v2 search's OPEN filter sit is an open question of [api.md](api.md#open-questions).

## Reproducing the figures

For the 8 December chapter 4 profile run the following from the CRASH root in PowerShell with a fresh output path. The [renderer](../analysis/profile_figure.py) checks the source digest, population sizes and exact agreement with both reference SVGs before writing. Differences use unrounded proportions. Keep both versions internal.

```powershell
python -m analysis.date_selection | Set-Content -Encoding utf8 "$env:TEMP/crash-profile.json"
python -m analysis.profile_figure "$env:TEMP/crash-profile.json" ../kulturpool-cube-paper/40_output/figures "$env:TEMP/crash-profile-svg"
```

For the 8 December export use the [decade comparisons](../analysis/decades-2026-12-12.md#reproduction-and-review) for the share with a structured place among records whose primary span begins and ends in the same year between 1800 and 2019. Use [place coverage](../analysis/place-coverage-2026-12-12.md#reproduce) for statement-level identifier selection and records losing their last selection. The two analyses use different populations. Write each build to a fresh directory.

The commands below describe the November workflow. Reproducing the historical SVGs requires the 26 November export and the 30 November harvest. The December S3 files cannot recreate that baseline. The figure generator writes into the project, so preserve existing outputs before running it.

The pipeline's own run order, including sampling, is in [pipeline.md](pipeline.md#running).

```
python scripts/harvest_open.py                     # data/open/, search form; API harvest, needs the orchestrator's go
python analysis/profile_fields.py                  # data/analysis/field_profile.{json,md}
python analysis/eda.py --stage S3                  # data/analysis/eda_S3.{json,md}, records OPEN by aggregation rights
python analysis/eda.py --samples data/samples_all --stage S3 --name A3 --no-plots   # eda_A3, every record
python analysis/time_place_detail.py --stage S3    # data/analysis/detail_S3.{json,md}
python analysis/time_place_detail.py --samples data/samples_all --stage S3 --name A3  # detail_A3
python analysis/profile_edm.py --export data/samples/S3/<file>.jsonl.gz ... --name S3
python analysis/profile_edm.py --slice data/graz-museum
python analysis/undated.py --stage S3              # data/analysis/undated_S3.{json,md}
python analysis/case_catalogue.py --samples data/samples_all --stage S3 --name A3 --csv knowledge/figures/case-catalogue.csv   # data/analysis/case_catalogue_A3.*, every record
python analysis/figures.py --stage A3 --slides <folder>  # knowledge/figures/*.svg, collections/<slug>/*.svg, index.json; English slide JPGs named after the corresponding SVGs (Pillow, headless Edge)
python analysis/probe_api.py                       # data/analysis/api_probe.json; live API probe, needs the orchestrator's go
python -m pytest tests/data
```

Data: Kulturpool and the holding institutions named in each record. Metadata under CC0.
