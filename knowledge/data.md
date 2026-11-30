# Data

## Source

Kulturpool search API, `https://api.kulturpool.at/search/`, Typesense syntax. `filter_by=edmRightsReusePolicy:=OPEN` selects the records this project may use. `per_page` accepts 1 to 250. Each hit carries `id`, `title`, `creator`, `description`, `subject`, `medium`, `dcType` (all arrays), `dataProvider`, `edmType`, `edmRightsName`, `dateMin`/`dateMax`, `isShownAt`, `isShownBy` and `previewImage`.

## Rights

In Kulturpool, OPEN coincides with Public Domain and CC0. CC BY and CC BY-SA records are classed RESTRICTED by the API; they would require attribution in every note and are left out. NC, ND and in-copyright records are excluded.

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

The large providers mostly deliver title, creator and a type, with little or no description text. For a Trust check, which compares generated statements with their sources, a record needs text a statement can rest on. Collections with descriptions and subjects in most records are therefore the stronger candidates: Volkskundemuseum Wien, Salzburg Museum, Graz Museum, Jüdisches Museum Wien, the Gustav Mahler Gesellschaft and the Österreichische Nationalbibliothek. This is an inference from one sample page per provider and needs a second sample before a focus is fixed.
