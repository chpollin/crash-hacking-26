# Data

What the Kulturpool holding delivers, field by field, and what its place and date fields mean. Endpoints, field names, types and syntax are in [api.md](api.md), and this document links there instead of repeating them. Figures are a snapshot of the export of 26 November 2026 and the harvest of 30 November 2026, computed over all OPEN records. The script outputs listed under Reproducing the figures are the source of truth for every count. This document keeps the counts that a decision rests on and states the others qualitatively. The figures in [figures/](figures/) are SVG, versioned, and rendered from those outputs by `analysis/figures.py` with the colours of [plan.md](plan.md), Colours (origin hues from the site tokens, licence greens, one violet ramp for quantities and ordered classes). Each answers one question, which is its title. Explanation and source stand in the SVG's description and in `figures/index.json`. Since the material covers every record ([plan.md](plan.md), Material), the figures cover the 2,662,345 records of 177 collections in `data/samples_all/` (`scripts/sample.py data/samples_all --all`, analysis name A3), with a fourth licence class for ND licences and rights statements. The counts in the text refer to the 770,175 OPEN records unless a passage says otherwise. The undated figure covers the OPEN records only, because Kulturpool's `dateMin` exists for the harvested OPEN records alone. Where the other figures need a date and `dateMin` is missing, they take the years in the date fields.

## Decision inputs

The human operator fixed time semantics and the use of rule proposals from this profile in the principles of [plan.md](plan.md) (time axis = creation, own parse of the date fields with origin rule, creator life spans as wide rule spans off by default, gazetteer places from titles as rule proposals off by default, undated split into stated and unknown). Reproductions and the place role table are still open there. The short answers, each worked out in the sections below:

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

The export of 26 November 2026 (675,797,751 bytes, SHA-256 in `data/raw/records_export_full.sha256`) holds 87 JSON Lines files, one per institution pipeline. Its keys are the compact JSON-LD keys of the object endpoint, and `dataProvider` is a string for most providers and a language map for some. `scripts/sample.py` counts a record as OPEN when the aggregation's `edmRights` is the Public Domain Mark or CC0, also where the Akademie sends a malformed, repeated CC0 URI (see Known artefacts). Per provider this equals the OPEN count of the legacy search, which the harvest uses (`data/samples/stats.json` against `data/open/manifest.json`). The v2 search counts 17 records more, see the next section. The two forms join on the Kulturpool UUID (`kp_id`, `id`, and `https://id.kulturpool.at/<uuid>/aggregation` in EDM). Bulk EDM can also be fetched from `/v2/search` with `include_fields=sourceRecord` ([api.md](api.md)).

Samples S0 to S3 for development are defined in [plan.md](plan.md), their sizes are in `data/samples/stats.json`.

## Rights

The Kulturpool API reference states that metadata are published as open data under CC0 (read on 2026-11-30). The metadata of every record may therefore be processed and published. The rights statements apply to the digital object and its images.

A record can carry several rights statements, and `edmRightsReusePolicy:=OPEN` matches a record where at least one allows free reuse ([api.md](api.md), facet counts). The image named in `isShownBy` carries the aggregation's rights for Albertina, Wien Museum, Volkskundemuseum Wien, WIFAR, Graz Museum and the ARCHE-hosted collections. For OÖ Landes-Kultur the aggregation is CC0 while every `isShownBy` image is CC BY-NC, and a handful of Mahler records have InC images. Most smaller providers state no rights on `isShownBy` (`analysis/profile_edm.py`, overview in `data/analysis/edm_profile_S3.md`). The legacy search document lists only the first rights name, so a CC0 OÖ record looks unconditionally open there.

The image rule is open with the human operator ([plan.md](plan.md), Open). This profile recommends showing a preview image when the rights of the image itself (`isShownBy.edmRights`, or the aggregation's `edmRights` where `isShownBy` states none) are Public Domain or CC0, or CC BY or CC BY-SA with the attribution from the record, and showing records with other image rights without an image and with a link to the institution. Rights URIs must be compared after normalisation, because the Akademie sends `…/zero/1.0/deed.de` and concatenations of it. In 21 Akademie records the concatenation chains CC0 with CC BY. They count as CC BY, because the most restrictive part decides (`scripts/sample.py`, `eda.licence_class`). Reading only the first part had counted them as OPEN. Whether a preview image is reachable is not yet checked.

## Holding overview

770,175 OPEN records from 35 providers, every provider complete against the `found` count of the legacy search, no duplicate ids. The records are images and texts only.

The v2 search reports 770,192 OPEN records from 36 providers (2026-11-30, [api.md](api.md), facet counts). The 17 records more are 10 of the Internationale Gustav Mahler Gesellschaft and all 7 of the Österreichische UNESCO-Kommission, checked by query on 2026-11-30. They carry several rights statements whose first is not open, for example CC BY, InC and CC0 in that order. The v2 search counts a record as OPEN when any statement is open. The legacy search, whose `edmRightsReusePolicy` holds only the first statement, and `scripts/sample.py`, which reads the aggregation's `edmRights`, do not. The OPEN counts in this document follow the aggregation's statement and leave these 17 records out. Since the material covers every record ([plan.md](plan.md), Material), they belong to it under their other statements.

| Provider | OPEN records | Kind of record |
|---|---|---|
| OÖ Landes-Kultur GmbH | 184,713 | herbarium and zoological specimens from ZOBODAT, title is the taxon |
| Wienbibliothek im Rathaus | 166,012 | letters (118,097 titled "Brief an …") and printed books, catalogue records without description |
| Albertina | 137,747 | prints and drawings, title, artist and date |
| Wien Museum | 105,923 | prints, photographs and objects with Iconclass subjects |
| MAK - Museum für angewandte Kunst, Wien | 82,077 | applied arts and design, period as text |

Thirty smaller providers follow, from the Österreichische Nationalbibliothek, the Volkskundemuseum Wien and the Kunstsammlungen der Akademie der bildenden Künste down to local museums with a handful of records.

Completeness differs more between providers than between fields (`analysis/eda.py`, `data/analysis/eda_S3.md`). Over all records, 27 % have a usable place, 83 % a date in some field, 69 % a derived `dateMin`, 80 % a creator, 43 % a subject and 34 % a description.

![How full are the records of each collection?](figures/02-completeness.svg)

| Place and date | Records | Share |
|---|---|---|
| both | 202,597 | 26 % |
| only a date | 438,206 | 57 % |
| only a place | 5,740 | 1 % |
| neither | 123,632 | 16 % |

![How many records of each collection carry a place, a date, both or neither?](figures/01-place-and-date.svg)

These counts (`place_date_quadrants` in `eda_S3.json`) treat placeholders and MAK's `coverage` periods as no place and read all values of each field. The most frequent field combinations are place, date, creator and subject together (149,355 records), date and creator only (124,922) and date, creator and description (115,810).

Shares of records with an entity URI per vocabulary are in the same table and plot. GND covers nearly all records of Wienbibliothek, the Österreichische Nationalbibliothek, the Volkskundemuseum, Belvedere and the Graz Museum (through the `exactMatch` of its subject concepts) and most of Albertina and the Akademie. Iconclass covers nearly all of Wien Museum and the Jüdisches Museum. Getty AAT covers Salzburg Museum and Keltenmuseum fully, MAK mostly and Albertina partly, ULAN the Museum der Moderne Salzburg. GeoNames appears for MAK (its building), Mahler, the Freud Museum and part of Belvedere. Wikidata and VIAF appear only in the ARCHE-hosted collections and the Jüdisches Museum. OÖ Landes-Kultur, READ-COOP, WIFAR and most local museums carry no URI at all.

![Which authority vocabularies does each collection link to?](figures/03-vocabularies.svg)

## Fields read against their EDM meaning

Kulturpool's guide to EDM (wissen.kulturpool.at, book "Europeana Data Model (EDM)", read 2026-11-30) defines the place and time fields. At least one of `dc:subject`, `dcterms:spatial`, `dcterms:temporal` and `dc:type` is mandatory, the fields below are otherwise recommended, and ISO 8601 is recommended for dates.

| Property | Kulturpool definition | Observed use |
|---|---|---|
| `dcterms:spatial` | the place or area the object depicts or thematises | depicted place for Graz Museum, READ-COOP and part of Wien Museum. Place of writing or printing for Wienbibliothek, exhibition venue for Belvedere and Künstlerhaus-Archiv, concert city for Mahler, depicted place or place of manufacture by explicit prefix for the Akademie, home village for local museums |
| `dcterms:temporal` | the period the object depicts or thematises | depicted period for the Volkskundemuseum ("Grönlandreise … 1906", "Samtene Revolution") and Wienbibliothek ("Geschichte 1848"), survey years for READ-COOP, concert years for Mahler, periods and years for WIFAR. At the Salzburg Museum and the Keltenmuseum `temporal` repeats `date` value for value, so "Hallstattzeit" stands in both |
| `edm:currentLocation` | current location, institution or storage | MAK (GeoNames of its building, every record), shelf and accession marks for Wienbibliothek and the Volkskundemuseum ("43ACC_OMFV ; 10317 N:33"), holding locations for Salzburg Museum, Keltenmuseum and Belvedere |
| `dc:coverage` | contextual, temporal or spatial description, discouraged in favour of the specific fields | period as year range for MAK, places and `TimeSpan` entities for the Freud Museum |
| `dcterms:created` | date or period of creation | creation date for most providers, with role prefixes at the Akademie |
| `dcterms:issued` | date of publication | publication year for Wienbibliothek and Belvedere, a further date for Wien Museum ("um 1900") and some Volkskundemuseum records |
| `dc:date` | another date significant for the object | creation date for Wien Museum (where `created` is also filled, the depicted or original state, see Conflicts between date fields), Salzburg Museum, Keltenmuseum, Künstlerhaus-Archiv and the Freud Museum, collecting date of OÖ specimens |

By this definition, the Wienbibliothek, Belvedere, Künstlerhaus and Mahler use of `spatial` departs from Kulturpool's guide. A place statement from these fields therefore keeps the field and the provider, and the role is assigned per provider from this table.

The API reference (`/reference/api/suche/`, read 2026-11-30) adds that the search field `date` holds the creation statement, else the publication statement, else a general date, and that `dateMin`/`dateMax` derive from the same statement with `temporal` as fallback. Parsing rules are not published. Derived spans can therefore mix creation time and depicted time.

## Search document fields

Field names, types, the legacy-to-v2 mapping and which fields are filterable are in [api.md](api.md), Response fields. Exact fill rates per field and per provider are in `data/analysis/field_profile.md` (`analysis/profile_fields.py`). By fill, the fields of the OPEN search documents fall into four groups.

- Every record: identifiers, title, provider and pipeline keys, `edmType`, the first rights statement, `isShownAt`, `isShownBy`, `previewImage` and the legacy object URL.
- Most records: `dcType`, `creator` (about four in five), `isPartOf`, the derived `dateMin`/`dateMax` (about seven in ten) and `language`.
- About half to a third: thumbnail (`object`), IIIF manifest, `subject`, `created`, `medium`, `description`, `spatial` (placeholders included), `date` and the rights holder in `dcRights`.
- Few records: `intermediateProvider` (JACQ for all OÖ specimens), `contributor`, `coverage` (MAK periods, Freud Museum places), `temporal`, `issued`, `publisher` and `disclaimer`.

The meaning of the place and date fields is read against Kulturpool's definitions in the previous section.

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

![In which formats do the institutions write their dates?](figures/09-date-formats.svg)

Smaller classes cover German months ("04.1937"), month names ("26. Juni 1898"), century ranges ("16. - 17. Jahrhundert"), uncertain years ("1553?"), abbreviated ranges ("1858-63"), decades ("1790er Jahre"), BCE ("ca 800 v. Chr.", "100 v. Chr. - 200 n. Chr."), day ranges ("16.-27.1.1928") and 156 values the patterns do not cover, mostly typos ("16. Jahrundert") and two-digit years ("16.12.37"). Role terms inside the date strings are counted in the next section.

### Roles inside date strings

Three providers write the role of a date into the date string itself, as a prefix or as a note in parentheses (`analysis/time_place_detail.py`, `data/analysis/detail_S3.md`, item 2). Values are counted per term. The Akademie writes every role in German and English, so each count appears twice in its values.

| Provider | Role terms (values) | Examples |
|---|---|---|
| Kunstsammlungen der Akademie | Entwurf/draft 5,329, Aufnahme/photograph 1,984, Original/original 302, Drucklegung/printing 106, Kopie/copy 48 | "Entwurf: 1817 - 1818", "Aufnahme: vor 1883", 12 values with two roles on two lines ("Entwurf: nach 1719" and "Drucklegung: 1853") |
| Volkskundemuseum Wien | Aufnahmedatum 7,486, datiert 1,242, Herstellungszeit 1,129, Vorlage 578, Druckplatte 109, combinations such as "Aufnahmedatum, datiert" 549 | "vor 1908 (Aufnahmedatum)", "um 1911 (Vorlage)", "1888 (datiert)" |
| Albertina | Skizzenbuch 2,433, Erstausgabe 152, Ausgabe or Ausgaben 89, Auflage or Neuauflage 70, Abzug 26 | "Skizzenbuch: 1818 - 1820", "1796 (Erstausgabe 1526)" |
| Internationale Gustav Mahler Gesellschaft | a few dozen event notes (Voraufführung, Konzert, Liederabend, Copyright, Eintragungen) | "08.07.1960, 07.07.1960 (Voraufführung)" |

The terms fall into a small set of time roles, which the time statements could carry as a closed list:

| Proposed role | Terms |
|---|---|
| creation | Herstellungszeit, Original, datiert, plain dates without a term |
| design | Entwurf, draft |
| photograph or reproduction | Aufnahme, Aufnahmedatum, photograph, Kopie, copy |
| original of a reproduction | Vorlage (the date of the work a photograph or print reproduces) |
| printing or edition | Drucklegung, printing, Druckplatte, Erstausgabe, Ausgabe, Auflage, Abzug |
| container | Skizzenbuch (the span of the sketchbook, not of the sheet) |
| event | Voraufführung, Konzert, Liederabend, Ausstellung |
| publication | `issued` |
| depicted | `temporal`, where it does not repeat `date` |
| collecting | OÖ Landes-Kultur `date` |

Recommendation: `pipeline/timespan.py` splits the role term from the date before parsing and stores it as the role of the time span, so that a cube or a filter can prefer creation dates and show a photograph date or a sketchbook span as what it is.

### What `dateMin` and `dateMax` mean

`dateMin` and `dateMax` are Unix epoch seconds derived by Kulturpool from the institution's date text. Their convention (1 January 00:00 of the first year, 31 December 00:00 of the last) and how to decode them are in [api.md](api.md), Date convention. Over the holding, most dated records follow the year convention, and the rest are day-precise (`dateMin` equal to `dateMax`, mostly OÖ collecting dates) or sub-year ranges (`data/analysis/field_profile.md`).

Interval widths differ by provider (`data/analysis/eda_S3.md`). Single years dominate Wienbibliothek, Wien Museum, READ-COOP and Mahler. Days dominate OÖ Landes-Kultur, the Freud Museum, Künstlerhaus-Archiv and Belvedere. Spans of decades to a century are frequent for the Nationalbibliothek, the Volkskundemuseum, WIFAR, the Franziskanerkloster and the Graz Museum, whose photographs carry ranges such as 1883–1930. A cube that draws a span as its start year misplaces these collections, so the z-axis needs an uncertainty display for spans above a decade.

![How precise are the dates?](figures/06-interval-width.svg)

### How far the derived span can be trusted

In 523,233 of the 526,572 dated records that also have a year in `created`, `date`, `temporal` or `issued`, the year of `dateMin` equals the earliest year in that text (`analysis/profile_fields.py`). The derivation is mostly faithful, and it loses information in four observed ways.

- Hedges are dropped. "um 1900", "nach 1860" and "1887 (?)" become plain years.
- Parsing fails on some forms. "16.-27.1.1928" yields year 0 (Albertina), "18. - 19. Jh. (?)" also year 0, an issue run "1.1807,1 - 3.1809,118" year 118 (Wienbibliothek). 243 records have a `dateMin` before year 1000, a span over 500 years or an inverted span, which includes the few genuine BCE dates (`dates.suspect` in `field_profile.json`), most of them in the Salzburg Museum, the Albertina and WIFAR.
- BCE values are off by a day and a year against the CE convention ([api.md](api.md)).
- With no creation date, Kulturpool falls back to `temporal`, which names a depicted period.

Century expressions become their first year, which produces the Albertina peak in the 1400s decade (121 records against 5 in the 1410s). The Nationalbibliothek's "[1770-1801]" (12,061 values in its Lavater collection) produces the peak at 1770. A time statement built from these fields keeps the source string and the field, and treats `dateMin`/`dateMax` as a derived reading.

![In which decade does the derived time span of each record begin?](figures/04-decades.svg)

![Which periods does each collection cover?](figures/05-provider-decade.svg)

### Conflicts between date fields

19,005 records carry years in two or more of `created`, `date`, `temporal` and `issued` (`data/analysis/detail_S3.md`, item 1). In 18,246 of them the years of the fields overlap, in 759 they do not: 515 with a gap of up to ten years, 185 of 11 to 50 years and 59 of more than 50 years. Salzburg Museum, Keltenmuseum, READ-COOP and Mahler never conflict, because their second field repeats the first.

| Provider | Records with 2+ date fields | Conflicting | Conflicting pair | Example |
|---|---|---|---|---|
| Wien Museum | 646 | 567 | `created`/`date` 324, `date`/`issued` 243 | "Contrafactur, wie der Türck Wien belagert, Anno 1529": `created` 1869, `date` 1529 |
| Wienbibliothek im Rathaus | 2,817 | 109 | `issued`/`temporal` 108 | "Rede, gehalten am Richtplatze …": `temporal` "Geschichte 1817", `issued` 1819 |
| WIFAR | 3,181 | 54 | `created`/`temporal` 53, `created`/`date` 50 | "Stephansdom - Riesentor": `created` 1880, `date` and `temporal` 1800. "Capistran-Kanzel am Wiener Stephansdom": `created` 1912, `temporal` "ca 1430" |
| Volkskundemuseum Wien | 471 | 29 | `created`/`temporal` 25, `issued`/`temporal` 4 | "Die Teufellitteratur des XVI. Jahrhunderts": `temporal` "Geschichte 1500-1600", `issued` 1893 |

The conflicts are two times of one object, and the examples suggest which. At the Wien Museum `created` is the date of the print or reproduction and `date` the date of the depicted or original state. At Wienbibliothek, the Volkskundemuseum and WIFAR `temporal` is the time the work is about and `created` or `issued` the time it was made. Kulturpool's `dateMin` lies outside the years of all date fields in only 447 of 526,536 compared records, so the aggregator follows the fields closely and inherits their roles.

Recommendation: keep each date field as its own time statement with the role from the table above. The time axis uses the creation statement and the others appear in the detail view (decided, [plan.md](plan.md), Principles). Where no creation statement exists, a documented order of the other fields applies.

### Dates in descriptions

`analysis/time_place_detail.py` looks for a day, a month or a season with a year in the description (item 3). 2,359 records have such a date inside the span of their date fields, 1,142 have one outside, and 403 have one while no date field is filled. Lying inside the span does not make a date a refinement of the creation date. In an agentic review of 30 hits by a fresh-context subagent, 8 dated the creation and 22 another event, none was misparsed.

| Provider | Records | Inside the field span | Outside | Example |
|---|---|---|---|---|
| Graz Museum | 315 | 270 | 12 | `created` "1888 - 1907", description "Die Aufnahme entstand im Dezember 1888 oder März 1889" |
| Volkskundemuseum Wien | 19,126 | 1,039 | 279 | `created` "1914 (datiert)", description "aus dem Sommer des Jahres 1914" |
| WIFAR | 3,770 | 240 | 46 | `created` 1835, description "Am siebten Dezember 1835 wurde die erste deutsche Eisenbahnstrecke eröffnet" |
| Österreichische Galerie Belvedere | 545 | 157 | 9 | `issued` 1909-11-20, description "unter Leitung Alfred Wawras im Künsterhause am 10. Dezember 1909" |
| Internationale Gustav Mahler Gesellschaft | 1,752 | 162 | 520 | `temporal` 07.12.1987, description names the composition "Sommer 1908–1909" |
| Jüdisches Museum Wien | 2,882 | 165 | 248 | `created` "um 1927", description "dem ersten Jüdischen Museum im Juni 1927 … geschenkt" |

A date in a description is mostly a different event. Volkskundemuseum descriptions of memorial pictures give death dates, Mahler descriptions date the performed works, Belvedere descriptions the auction or opening, Jüdisches Museum descriptions the donation or purchase, and WIFAR descriptions the depicted event. The Graz Museum uses one fixed sentence for the creation ("Die Aufnahme entstand im …"), and 12 of its descriptions contradict the `created` range, for example "Oktober 1875" against 1888–1907. Dated documents of museumOrth and the Richard Simoncic-Museum also state their date of issue in the description ("Datiert 1. November 1822").

Recommendation: refine a time span from the description only where a provider's sentence names the creation, as the Graz Museum's and the dated documents' do, with its own rule id per provider. Every other description date is an event of its own and enters as a proposal with its role, not as a correction of the date field.

### Records without a date

235,115 records (31 %) have no `dateMin` (`analysis/undated.py`, `data/analysis/undated_S3.md`). Their date fields put each of them into one of four groups.

| Group | Records | Main providers | Example |
|---|---|---|---|
| a field holds a date Kulturpool did not derive | 103,288 | MAK 81,771, Albertina 9,160, Nationalbibliothek 4,889, Wienbibliothek 4,235, Volkskundemuseum 1,193, Akademie 1,128 | `coverage` "1701-1800" (MAK), `created` "16. - 17. Jahrhundert" (Albertina), "01.01.1900 - 31.12.1900" (Musealverein Waidhofen/Ybbs), the impossible "31.04.1938" (Künstlerhaus-Archiv) |
| only a placeholder | 19,279 | Wienbibliothek 16,155, Salzburg Museum 1,685, Keltenmuseum 714, Akademie 339 | "[ohne Jahresangabe]", "undatiert", an empty string |
| only a period name | 2,180 | Salzburg Museum 2,137 | "Hallstattzeit" |
| no date field | 110,368 | OÖ Landes-Kultur 71,170, Albertina 19,939, Nationalbibliothek 4,005, Museum der Moderne Salzburg 3,397, Wienbibliothek 2,705, Richard Simoncic-Museum 2,601, museumOrth 2,381, Universität Wien 1,355 | |

The first group needs no new source, only a parser that reads the fields Kulturpool's derivation skips. The other three groups, 131,827 records (17 %), carry no date in any field. The date presence count in `data/analysis/eda_S3.json` gives 129,372, because it counts period names and notes such as "(Aufnahmedatum, unbekannt)" as dates.

The group boundaries are a pattern heuristic with known errors of a few hundred records. 120 Künstlerhaus-Archiv `date` values such as "22003" are spreadsheet serial day numbers (22003 is 28 March 1960), which the script counts as dates only because a four-digit year matches inside them, and a parser needs a rule to decode them. About 75 dates fall into the placeholder or period group, among them misspelled centuries ("16. Jahrundert"), centuries without a dot ("18 Jh."), abbreviated years ("[19]12", "16.12.37") and Roman numerals ("MDCCLXV"). An agentic review by a fresh-context subagent, with its own classifier, reproduced every group within 0.1 %.

What these 131,827 records carry: every one a title and an identifier, nearly every one an object type, 89 % a creator, 78 % a collection name (`isPartOf`), 67 % a description, 20 % subjects and 14 % a `spatial` value, placeholders included. The routes to a date differ by provider, and one record can have several.

| Route | Records | Where | Caveat |
|---|---|---|---|
| creator with an authority id, whose life dates a lookup could add | 36,995 | Albertina 17,097, Wienbibliothek 15,445, Museum der Moderne Salzburg 3,353 (ULAN), Nationalbibliothek 903 | a lifetime spans decades and is a coarse proposal at best |
| creator life dates delivered in the record | 18,535 | Albertina (`biographicalInformation` such as "Laibach 1745 - 1800 Wien") | same, without a lookup |
| year or century in the title | 2,922 | Wienbibliothek 2,563 | the year may name the depicted event |
| year or century in the description | 1,716 | Universität Wien 649 (medals), Richard Simoncic-Museum 335, museumOrth 271, Musealverein 135, Jüdisches Museum 110 | in the DATA-03 sample most description dates named another event |
| dated siblings in a narrow series | 65 | Museum Kaumberg, museumOrth | `isPartOf` names broad collections ("Graphische Sammlung"), so series inheritance hardly applies |
| year in the inventory number | 5,096 | Albertina 2,695, Richard Simoncic-Museum 800, Keltenmuseum 715, Salzburg Museum 649 | dates the acquisition or registration ("HI 2024 0935", "Foto2013/171/96") or is a running number ("CHA1416"), never the creation |

Without inventory numbers, 42,962 of the 131,827 records (33 %) have at least one route, most of them through the creator. In the agentic review's sample of 40 records with a route, every creator route gave only a coarse span (47 of 47 hits), every inventory year named something other than the creation (5 of 5), and the four title and description years dated the record. 128 Wienbibliothek creator ids lie under the GND namespace but are local ids ("M09H-10083") that a lookup cannot resolve. OÖ Landes-Kultur's 71,170 undated specimens have none: their titles name only the taxon, and the year in "Phalium glaucum (Linnaeus, 1758)" dates the first description of the species, which the script leaves out for specimens.

![What do undated records carry, and which routes to a date exist?](figures/12-undated.svg)

Decided ([plan.md](plan.md), Principles): `pipeline/timespan.py` parses the date fields itself with origin `rule`, which places the 103,288 records of the first group and needs a rule for spreadsheet serial days. "Undated by the institution" (placeholder) stays apart from "no date given" in the undated view. Creator life spans appear as wide rule spans, off by default, because a span inferred from a lifetime is a rule's claim whether the life dates come from the record or from an authority record. Inventory years stay out.

## Place

### Labels and granularity

`analysis/eda.py` reads every value of `spatial` and `coverage`, not only the first, and classifies the 14,505 distinct labels by ordered patterns into granularity classes (`data/analysis/eda_S3.md`). The classes are a heuristic to size the cleaning and reconciliation work in `pipeline/places.py`. A comma-separated label takes its finest component, so "Wien, Künstlerhaus" counts as a building, and street names without a generic suffix ("Schottenring") fall into the settlement class.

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

Settlements carry most place values, and the Vienna districts of the Wien Museum are the only finer level with volume. The class is an upper bound. In an agentic review of 60 distinct labels by a fresh-context subagent, 10 were classed wrongly, almost all of them regions or buildings without a listed name or German suffix that fell into the settlement class ("Sudetenland", "Maria am Gestade"), and one French phrase from a letter ("Ce lundi"). The date classes were wrong for 2 of 60 sampled strings. Labels in square brackets were supplied by the cataloguer (4,396 at Wienbibliothek, 1,364 at the Volkskundemuseum). Of 266,022 `spatial` values, 13,267 carry an authority URI, and 4,306 Freud Museum `coverage` places carry GeoNames ids.

![At which granularity do the collections name places?](figures/07-place-granularity.svg)

![Which place labels do the collections use most often?](figures/10-top-places.svg)

### Cleaning place labels

The 10,448 distinct usable place labels (placeholders and dates set aside) shrink to 9,654 when role prefixes, cataloguer brackets and question marks are stripped and case is folded (`data/analysis/detail_S3.md`, item 4).

| Pattern | Distinct labels | Values | Examples |
|---|---|---|---|
| role prefix | 849 | 5,544 | "Herstellungsort: Frankfurt am Main", "place of manufacture: Basel", "depicted site: Alexandria" |
| cataloguer brackets | 293 | 5,906 | "[Göttingen]", "[Frankfurt, Main]", "Praha [u.a.]" |
| question mark | 153 | 1,514 | "[Halle?]", "[Wien?]", "[Wien 1., Wipplingerstraße 34?]" |
| comma hierarchy | 2,482 | 55,547 | see the shapes below |

| Comma hierarchy shape | Values | Examples |
|---|---|---|
| district, city | 42,175 | "1. Bezirk: Innere Stadt, Wien" (Wien Museum) |
| place, region, country | 6,308 | "Gemeinde Sulz, Vorarlberg, Österreich" (READ-COOP) |
| city, then a building or venue | 4,319 | "Wien, Künstlerhaus", "Berlin, Landesausstellungspark" |
| place, then a qualifier | 2,433 | "Rochester, NY", "London, Canada", "Snape Maltings, Suffolk" |
| other combinations | about 300 | "Baden, Hotel zum grünen Baum", "Salzkammergut, Steirisches", "Schloss Ambras, Innsbruck" |

Historical names occur for 44 of the 49 listed former German or Italian names of places now in other states, with 3,937 values in total, led by Brünn (599), Breslau (513), Karlsbad (360), Czernowitz (256, and 60 more as "Czernowitza"), Görz (201) and Lemberg (192). The list is short, so these counts are a lower bound. Language variants of one place are rare as labels: "Wien" stands against 130 "Vienna" and 55 "Vienne", "Prag" (2,343) against "Praha" (268) and "Prague" (16), "Rom" (869) against "Rome" (186). Most language variance sits in the entities, whose `prefLabel` carries several languages for all 42,175 Wien Museum place entities and 765 Mahler place entities, and in the Akademie's bilingual role prefixes (2,670 records).

Recommendation: `pipeline/places.py` strips the role prefix into the place role, keeps cataloguer brackets and question marks as an "inferred by the cataloguer" flag, splits comma hierarchies into the finest part plus its parents for reconciliation, and resolves historical names and language variants through the authority's alternative names, keeping the label as written.

### Place roles per provider

What a label means differs per provider, and only the Akademie states it (1,577 "Dargestellter Ort" and 1,195 "Herstellungsort", each also written in English as "depicted site" and "place of manufacture").

| Provider | `spatial` content | Role |
|---|---|---|
| Wienbibliothek im Rathaus | city of writing (letters) or printing (books), "o.O." in 33,448 records | not stated. Decided role `kp:publicationPlace` with its own layer ([plan.md](plan.md), Decisions). 119,690 of the 120,045 letters have a `spatial` value |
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

### Places named in title or subject

561,838 records have no usable place field. `analysis/time_place_detail.py` looks up word sequences of their titles and subjects in a gazetteer of 3,704 cleaned labels that occur at least three times in the holding's own place fields (item 5). It finds a place in the title of 43,795 of them, in the subject only of 4,300 and in both of 3,979.

| Provider | Without place | In title | In subject only | In both | Example |
|---|---|---|---|---|---|
| Albertina | 137,747 | 18,261 | 0 | 0 | "Beschrifteter Grundriss vom Marsfeld in Paris" |
| MAK | 82,077 | 10,937 | 762 | 95 | "Fotografie des Interieurs eines Pavillions auf der Weltausstellung in Paris 1867" |
| Wien Museum | 63,748 | 7,275 | 3,089 | 2,404 | `Josef Kainz (1858-1910) als "Alceste" in "Der Misanthrope" von Molière (vermutlich Berlin, …` |
| Salzburg Museum | 6,724 | 2,559 | 0 | 0 | "Stempel, Städtische Leihhaus-Direktion Salzburg" |
| Volkskundemuseum Wien | 2,951 | 579 | 127 | 1,352 | "Die volkskundlichen Sammlungen von Prag" |
| Wienbibliothek im Rathaus | 38,584 | 1,325 | 85 | 108 | "Adolph Lehmann's allgemeiner Wohnungs-Anzeiger …", match Wien |
| Jüdisches Museum Wien | 2,863 | 678 | 40 | 14 | "Fotografie des jüdischen Friedhofs in Teplitz (Böhmen)" |
| OÖ Landes-Kultur | 184,713 | 532 | 0 | 0 | "Ditrichum crispatissimum (Müll.Hal.) Paris", a false hit |

The matches include homonyms. "Paris", "Hall" and "Frauenfeld" are botanical or zoological author names in the OÖ taxa, "Leiden" stands in "Leiden Christi", "Horn", "Hagen" and "Fulda" are surnames, "Quelle", "Sommer" and "Essen" common nouns. An agentic review of 100 matched records by a fresh-context subagent, stratified by provider, found a place of the record in 66, a real place in another sense in 15 (a title such as "Erzherzog von Österreich", a saint's epithet, an iconographic subject such as the flight to Egypt) and a homonym in 19. Weighted by provider, 69 % of the matches name a place of the record. Precision is highest for the Salzburg Museum (8 of 8) and MAK (18 of 23) and zero for OÖ Landes-Kultur (0 of 8). Names outside the holding's vocabulary are not found at all.

Recommendation: a gazetteer match of title and subject against the reconciled places of the holding gives proposals for 9 % of the unplaced records and correct ones for about 6 %, mostly Albertina, MAK, Wien Museum and Salzburg Museum. Decided ([plan.md](plan.md), Principles): such matches appear as rule proposals, off by default. They need a homonym stop list per provider and exclude OÖ Landes-Kultur, and the LLM step should see only records the match leaves without a place.

![Where could each record's place come from?](figures/08-place-sources.svg)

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

- GND identifiers as entity ids: Wienbibliothek (creator, subject, contributor, publisher, spatial), Österreichische Nationalbibliothek (creator, contributor, subject, spatial), Volkskundemuseum (subject, contributor), Belvedere (creator, contributor), MAK (contributor, in about a third of its records), Albertina (creator, with `sameAs` to Wikipedia and the Österreichisches Biographisches Lexikon).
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

![How many entity identifiers recur, and how many link collections?](figures/11-linking-identifiers.svg)

Of the 118,097 Wienbibliothek letters, 101,475 have a GND subject and 112,608 a GND creator. In 94,952 the recipient's surname from the title equals the surname of a GND subject, and in 90,815 of these the writer is a GND creator as well. The letters thus form a correspondence network with authority identifiers for at least 77 % of them. A second matching by a fresh-context subagent, with more spelling normalisation, found 84.6 % recipient matches, so the true share is somewhat higher.

## Open points

- The image rule and institution-delivered coordinates without an authority link are open with the human operator ([plan.md](plan.md)), as are reproductions (print date proposed) and the place role table per provider.
- The counts in the text refer to the OPEN records. The figures cover every record, and the text has not been recounted on that material. The undated profile (`analysis/undated.py`) needs `dateMin` and therefore covers the OPEN records only.
- Where the 874 InC statements within OPEN sit is unchecked ([api.md](api.md), Open questions).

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

## Notes from the first slice, 2026-11-30 morning

Before the full harvest, the Graz Museum was harvested with its object records (`scripts/harvest.py`, `data/graz-museum/`, now sample S0), and `scripts/explore_density.py` and `scripts/explore_candidates.py` profiled a few hundred records per provider. The census above supersedes their counts. Three findings remain. Every Graz Museum description opens with the same sentence about Leopold Bude documenting the changing townscape, so a statement must be cited from the record-specific part that follows. Descriptions are longest at the Mahler Gesellschaft (formulaic concert programmes), the Graz Museum, the Volkskundemuseum and the Salzburg Museum, while the large providers have none or a formula ("A PreservedSpecimen of <taxon>"). Subject strings shared across collections are few and generic, so links between collections come from shared identifiers, places and dates.

## Reproducing the figures

```
python scripts/harvest_open.py                     # data/open/, search form; API harvest, needs the orchestrator's go
python scripts/sample.py                           # data/samples/, export form
python analysis/profile_fields.py                  # data/analysis/field_profile.{json,md}
python analysis/eda.py --stage S3                  # data/analysis/eda_S3.{json,md}, OPEN records
python analysis/eda.py --samples data/samples_all --stage S3 --name A3 --no-plots   # eda_A3, every record
python analysis/time_place_detail.py --samples data/samples_all --stage S3 --name A3  # detail_A3
python analysis/profile_edm.py --export data/samples/S3/<file>.jsonl.gz ... --name S3
python analysis/profile_edm.py --slice data/graz-museum
python analysis/undated.py --stage S3              # data/analysis/undated_S3.{json,md}
python analysis/time_place_detail.py --stage S3      # data/analysis/detail_S3.{json,md}
python analysis/figures.py --stage A3 --slides <folder>  # knowledge/figures/*.svg, collections/<slug>/*.svg, index.json; German slide JPGs (Pillow, headless Edge)
python analysis/probe_api.py                       # data/analysis/api_probe.json; live API probe, needs the orchestrator's go
python -m pytest tests/data
```

Data: Kulturpool and the holding institutions named in each record. Metadata under CC0.
