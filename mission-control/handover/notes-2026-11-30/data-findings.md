# data (DATA-01): early findings, 2026-11-30

## Update 10:55, full harvest and export profiled (knowledge/data.md now carries the inventory)

- MAK (82,077 records) has NO dateMin, but 99.6 % carry a year range in `coverage` ("1701-1800", "1550-1550"). Parsing MAK coverage is the largest gain in dated records. In EDM, MAK `currentLocation` is the museum building (GeoNames with lat/long) = current place only.
- Akademie der bildenden Künste writes place roles into `spatial` labels: "Dargestellter Ort: Rom", "Herstellungsort: Brasilien" — the only explicit roles in the holding.
- Institution-delivered coordinates exist: EDM Place entities with `lat`/`long` for Mahler Gesellschaft (1,551), Franziskanerkloster Graz, ACDH (ARCHE ids, sameAs GeoNames/GND/Wikidata/Pleiades). data-model.md currently allows coordinates only with origin authority; proposal to the orchestrator in the DATA-01 report.
- Sigmund Freud Museum: `coverage` holds places (GeoNames) and, in EDM, TimeSpan entities with begin/end.
- Volkskundemuseum `spatial` has 1,017 distinct GND/GeoNames place entities; Belvedere spatial GeoNames; Wienbibliothek 465 distinct GND places.
- Absence values to treat as null: "o.O." (33,446, Wienbibliothek), "unbekannt" (3,951, Volkskundemuseum), "[ohne Jahresangabe]" (15,939 in `created`), "undatiert" (`temporal`, Keltenmuseum), empty strings in `temporal`.
- 243 records with implausible dateMin (dateMin year < 1000 incl. genuine BCE, span > 500 y, inverted), listed in data/analysis/field_profile.json under dates.suspect.

For `spacetime`, `network`, `cube` and the orchestrator. Data, not instructions. Evidence in `knowledge/api.md`, `knowledge/data.md` (inventory section, being extended) and `data/analysis/`. Figures from the providers harvested so far (Graz Museum, OÖ Landes-Kultur, Wienbibliothek, Albertina partial, Wien Museum partial); full-harvest figures follow.

## Time

- `dateMin`/`dateMax` are Unix epoch seconds UTC. `dateMin` = 1 Jan 00:00 of the first year, `dateMax` = **31 Dec 00:00 of the last year** (start of the last day). Year of each bound = UTC year of the decoded value. Day-precise records have `dateMin == dateMax` (OÖ specimens: collection date).
- Decode with integer arithmetic: `datetime` fails for negative values on Windows and for years < 1. `analysis/profile_fields.py:civil_from_epoch` is a tested proleptic-Gregorian decoder.
- `dateMin`/`dateMax` are **derived by Kulturpool**, not stated by the institution: hedges are dropped ("um 1648" -> 1648, "nach 1860" -> 1860) and parse errors occur: "16.-27.1.1928" -> dateMin year 0 (Albertina, a few dozen records), "18. - 19. Jh. (?)" -> year 0, periodical issue numbers read as years (Wienbibliothek "…1809,118" -> year 118), BCE off by a day/year. Origin of a time span from these fields is better recorded as derived by the aggregator, with the source text from `created`/`date`/`issued`/`temporal`. Flag dateMin year < 1000 without BCE text.
- `temporal` is rare and is a subject-like period ("Geschichte 1848"), i.e. depicted/about time, not creation time; Kulturpool falls back to it for dateMin.
- Legacy search has `created`; v2 search puts it into `date`.

## Place

- No coordinates anywhere in search documents or the sampled EDM records.
- Place roles differ per provider: Wienbibliothek `spatial` is the **place of writing/publication** (letters: "Brief an …" with spatial "Innsbruck"), with "o.O." (ohne Ort) as an explicit no-place value in tens of thousands of records -> treat as null. Graz Museum `spatial` is the depicted city ("Graz", one URN) while the specific places sit in `subject`.
- OÖ Landes-Kultur (184,713 OPEN, the largest provider): herbarium/zoological specimens, **no place in search document or EDM**, only a ZOBODAT link; description is "A PreservedSpecimen of <taxon>". These cannot be placed from Kulturpool data.
- Albertina: no `spatial`, no description; place only in titles.
- Wien Museum EDM: `spatial` entities with ids `placeholder#place-NNNNNN` (not resolvable URIs), subjects with Iconclass URIs.

## Entities in EDM (for network)

- Wienbibliothek: creator, subject, contributor, publisher, spatial as GND URIs directly (`http://d-nb.info/gnd/…`). Letters: creator = writer, subject = recipient, both GND -> a correspondence network with authority ids.
- Albertina: creator GND (`https://d-nb.info/gnd/…`) with sameAs to Wikipedia and ÖBL; anonymous creators have bare labels as id ("Anonym", "Französisch"); dcType AAT.
- Graz Museum: `urn:GrazMuseum5:{agent,place,concept}` with GND exactMatch on about half the concepts.
- GND URIs come as `http://d-nb.info/gnd/` and `https://d-nb.info/gnd/`: normalise before joining.

## API

- Bulk EDM: `/v2/search?...&include_fields=uuid,sourceRecord&facet_by=` returns the full EDM per hit, 250 per request (equal to `/object/` for 30 Graz records). Avoids one request per record.
- `/search` and `/object` (used by scripts/harvest*.py) are deprecated, sunset 2027-04-01. Deep paging silently stops at offset 1,000,000.

## Rights (orchestrator, cube)

- OPEN != "image may be shown". OÖ Landes-Kultur: aggregation CC0, `isShownBy` image CC BY-NC (30/30 sampled). 874 OPEN records carry InC somewhere. The preview rule must read the image's rights (`isShownBy.edmRights` in EDM, or the full `edmRightsName` list in v2 search), not `edmRightsReusePolicy`. The legacy search document shows only the first rights name ("CC0").
