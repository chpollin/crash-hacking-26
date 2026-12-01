---
title: Kulturpool API
project:
  name: crash-hacking-26 (Space Time (Kulturpool) Cube)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-11-30
generated-with: Claude Code (Opus 5.5), backend operator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Architecture template
  version: 0.4
  url: https://dhcraft.org/Promptotyping/templates/architecture.md
related: [data, pipeline, plan]
---

# Kulturpool API

How the public Kulturpool API at `https://api.kulturpool.at` and its nightly export behave, for the developers of the harvest and knowledge pipeline. State of 2026-11-30; the field-level content of the records is in [data.md](data.md). The nightly export is the project's source, and the API serves checks only, sequentially with pauses and never in parallel ([plan.md](plan.md#decisions), Source and API load); a new harvest over the API needs the orchestrator's go.

## Sources and evidence marks

- **Docs.** The official reference, a Docusaurus site at `https://api.kulturpool.at/reference/` (version label 2.0.7), and the OpenAPI schema at `https://api.kulturpool.at/openapi.json` (info.version 2.0.7). Pages read on 2026-11-30: `/reference/` (Einstieg), `/reference/grundlagen/`, `/reference/api/suche/`, `/reference/api/aehnliche/`, `/reference/api/object/`, `/reference/api/foederiert/`, `/reference/api/oai-pmh/`, `/reference/api/institutionen/`, `/reference/datensets/`, `/reference/sparql/`. The bare `https://api.kulturpool.at/` redirects (301) to `/reference`.
- **Probe.** `analysis/probe_api.py`, output `data/analysis/api_probe.json`. Main run 2026-11-30 09:26:25 to 09:30:14 UTC (44 requests); targeted reruns of single steps (`probe_paging_cap`, `probe_paging_cap_edge`, `probe_cors`) are listed under `reruns` in the file. Every figure below marked *observed* is in that file, under the key given in brackets.
- **Inference.** Marked *inferred*; it follows from observations but was not tested directly.
- **EDM sample.** `analysis/sample_edm.py` (bulk EDM through `sourceRecord`) and `analysis/profile_edm.py`, output under `data/analysis/edm_sample/` and `data/analysis/edm_profile_*.json`.

## The most important facts for the pipeline

1. **`/search` and `/object` are deprecated and shut down on 1 April 2027.** *Docs* (`/reference/grundlagen/#legacy`): the unprefixed endpoints answer unchanged until 31 March 2027. *Observed* (`search_legacy`, `object.legacy_ok`): responses carry `Deprecation: true`, `Sunset: Thu, 01 Apr 2027 00:00:00 GMT` and `X-Kulturpool-API-Version: 1`. `scripts/harvest_open.py` and `scripts/harvest.py` use these legacy endpoints; this is fine for the hackathon but not for anything that must run after March 2027.
2. **Deep paging stops silently after 1,000,000 hits.** *Observed* (`paging_cap`, `paging_cap_edge`): with `q=*` over the whole holding (`found` 2,662,345), page 4000 at `per_page=250` returns 250 hits and page 4001 returns 0, with status 200 and `found` unchanged. The same edge appears with `per_page=1` at the corresponding offsets, so the limit is on the offset, not the page number. Not documented. Any slice with more than one million hits must be partitioned (by provider, `edmType`, date range); every OPEN provider is far below the limit (largest 184,713).
3. **`dateMin`/`dateMax` are Unix epoch seconds (UTC).** For CE dates, `dateMin` is 1 January 00:00 UTC of the first year and `dateMax` is **31 December 00:00 UTC of the last year**, the start of the last day, neither the end of that year nor the start of the next. Details and BCE caveats under Date convention.
4. **Unordered paging was stable in the test.** Two identical requests for page 400 of the OPEN set with `use_cache=false` returned the same 100 ids in the same order (`search_v2.unordered_stability`). One test, not a guarantee; harvests should still deduplicate by `uuid` and compare the count with `found`.
5. **Bulk EDM comes with the search hits.** `include_fields=uuid,sourceRecord` on `/v2/search` returns the full EDM record of every hit as a JSON string, 250 records per request instead of one `/object/` request per record (*observed*, `analysis/sample_edm.py`). For 30 Graz Museum records the parsed `sourceRecord` equals the object record harvested through the legacy `/object/` endpoint, apart from the two empty arrays `triggerWarning` and `disclaimer`. The docs name the nightly export and OAI-PMH as the routes for large pulls; OAI-PMH covers only the institutions intended for Europeana, and Graz Museum, Wien Museum, MAK and OÖ Landes-Kultur have no set (see OAI-PMH).
6. **The OPEN flag does not license the preview image.** A record can carry several rights statements, and the image (`isShownBy`) can carry other rights than the aggregation; the observed cases are in [data.md](data.md#rights). The image rule therefore reads the rights of `isShownBy`, else the aggregation, and never `edmRightsReusePolicy` (decided in [plan.md](plan.md#material)).

## Endpoints

*Docs* (`/reference/grundlagen/`, `openapi.json`). No authentication on any endpoint.

| Endpoint | Backend (docs) | Response shape | Status |
|---|---|---|---|
| `GET /v2/search` | Typesense | Typesense response: `found`, `out_of`, `page`, `search_time_ms`, `search_cutoff`, `hits`, `facet_counts`, `request_params` | current |
| `GET /v2/search/federated` | Typesense | `{"results": [...]}`, one search response per collection (`chos`, `editorial`, `knowledge`) | current |
| `GET /v2/similar` | Typesense (vectors) | search response; objects similar by metadata (multilingual-e5) or image (CLIP) | current |
| `POST /v2/similar/image`, `GET /v2/similar/image?vector=` | Typesense + CLIP | search response plus `vector` | current; POST rate-limited (docs: 10/min per client address) |
| `GET /v2/object?id={uuid}` | Typesense | `{"metadata": {...}}`, EDM JSON-LD | current |
| `GET /institutions`, `GET /institutions/{id}` | Directus CMS | `{"data": [...]}` / `{"data": {...}}` | unversioned |
| `GET /content`, `GET /content/{id}` | Directus CMS | `{"data": ...}` | unversioned |
| `GET /assets/{asset_id}` | Directus CMS | 302 redirect to transformed image | unversioned |
| `GET /oai` | separate OAI-PMH server behind the reverse proxy | OAI-PMH XML | not part of the FastAPI app |
| `GET /health` | – | `{"status": "healthy", "image_search": true}` (*observed*, `health`) | – |
| `GET /search`, `GET /object` | as v2 | old field structure | deprecated, sunset 2027-04-01 |

Further documented services outside the API host: the nightly export at `https://s3.kpool.at/nightly/records_export_full.tar.gz` (`/reference/datensets/`), and a SPARQL endpoint at `https://sparql.kulturpool.at/query` with a YASGUI interface at `https://sparql.kulturpool.at/` (`/reference/sparql/`, marked as a short description with full documentation to follow; not probed). A staging environment exists at `https://staging-api.kulturpool.at` and is documented as test-only (not probed).

Interactive references: Swagger UI `https://api.kulturpool.at/docs`, ReDoc `https://api.kulturpool.at/redoc`.

## Search (`/v2/search`)

### Parameters

*Docs* (`/reference/api/suche/`, `openapi.json`), with *observed* behaviour where tested.

| Parameter | Default | Docs | Observed |
|---|---|---|---|
| `q` | required | search term, `*` returns everything | missing `q` gives 422 with FastAPI validation detail (`filter_syntax.missing_q`) |
| `collection` | `chos` | `chos` (objects), `editorial`, `knowledge`; unknown value gives 422 | not tested |
| `query_by` | per collection | comma-separated fields; for `chos`: title, description, creator, subject, dataProvider, alternative, contributor, publisher, medium, spatial, temporal, dcType, isPartOf, identifier, coverage, provenance | `q=FOT-00083&query_by=identifier` found the record (`date_convention.fot_00083_v2`) |
| `filter_by` | – | Typesense filter expression; empty value means no filter | see Filter syntax |
| `sort_by` | relevance | `field:asc` or `field:desc`; sortable: `titleKey`, `dateMin`, `dateMax`, `dataProvider`, `updatedAt`, `imageColorScore`, `_rand()` | `dateMin:asc` and `titleKey:asc` work; unknown field gives 404 (`search_v2.sort`) |
| `page` | 1 | minimum 1 | silent cap after 1,000,000 hits, see Paging |
| `per_page` | 20 | 1 to 250 | 0 and 251 rejected with 422 by the proxy, detail names the bound (`search_v2.per_page_limits`) |
| `facet_by` | per collection | comma-separated facets; empty value switches facets off | unknown facet gives 404 (`filter_syntax.unknown_facet`) |
| `max_facet_values` | 50 | values per facet; the page says max 1000 | 1000 accepted (`search_v2.open_facets`); above 1000 not tested |
| `highlight_full_fields` | title,description,creator,subject | fields with full highlighting | not tested |
| `use_cache` | true | Typesense internal cache; set `false` together with `_rand()` | used in the stability test |
| other Typesense parameters | – | passed through unchanged, e.g. `include_fields`, `exclude_fields`, `prefix`, `num_typos`, `infix`, `group_by` | `include_fields=uuid` accepted throughout; a one-hit response with `include_fields=uuid&facet_by=` is 283 bytes (`cors`), so the field restriction applies (*inferred* from size) |

Default facets for `chos` (*docs*): dataProvider, creator, edmType, dcType, subject, medium, isPartOf, edmRightsName, edmRightsReusePolicy, dateMin, intermediateProvider, pipelineId, mediaTypes, imageOrientation, hasIiifManifest, hasInstitutionalIiifManifest. Because these are computed on every request unless `facet_by=` is sent empty, a harvest should send `facet_by=` (*inferred*; an empty deep page with default facets was 36,280 bytes, `search_v2.paging.deep_page_10000`).

Excluded by default (*docs*): `sourceRecord` (the EDM record as a JSON string) and the two embedding vectors, together about 8.6 KB per hit. `include_fields=uuid,sourceRecord` returns the full EDM record with the hit, which saves the per-record object request (*observed*, see the facts list).

### Response fields

*Observed* top-level keys (`search_v2.holding_facets.summary.top_level_keys`): `facet_counts`, `found`, `hits`, `out_of`, `page`, `request_params`, `search_cutoff`, `search_time_ms`.

- `found` is the number of matching documents; `out_of` is the size of the collection. For `q=*` without filter, `found` was 2,662,345 and `out_of` 3,276,671. *Inferred*: `out_of` counts documents that are not delivered, plausibly those only in the preview environment (the v2 document carries `envs`, e.g. `["preview", "prod"]`). Use `found`, never `out_of`, as the holding size.
- `search_time_ms` ranged from about 40 ms for small filtered queries to about 1,100 to 1,500 ms for pages near the one-million offset.
- `search_cutoff` was `false` in every observed response.

Search document fields in v2 (*observed*, `search_v2.holding_facets.first_hit_keys` and `date_convention.fot_00083_v2.document`): `uuid` (equal to `id`), `title` (a string, not a list), `dataProvider`, `pipelineId`, `creator`, `description`, `subject`, `spatial`, `temporal`, `date`, `dateMin`, `dateMax`, `dcType`, `isPartOf`, `identifier`, `edmType`, `edmRights`, `edmRightsName`, `edmRightsReusePolicy` (the last four are lists), `dcRights`, `isShownAt`, `isShownBy`, `previewImage`, `iiifManifest`, `hasIiifManifest`, `hasInstitutionalIiifManifest`, media and colour fields, `titleKey`, `updatedAt`, `url`, `docType`, `docLanguage`, `contentHash`, `envs`, `srcId`, `mediaChangedAt`. Fields with empty values are omitted, not sent as empty lists (*observed*: the v2 FOT-00083 document has no `medium` key, while the legacy document had `"medium": []`).

Legacy search document (*observed* in all 770,175 OPEN documents harvested on 2026-11-30 through `/search`, `analysis/profile_fields.py`): text and vocabulary fields are lists of strings (`title`, `creator`, `subject`, `description`, `spatial`, `coverage`, `temporal`, `created`, `date`, `issued`, `medium`, `dcType`, `identifier`, `isPartOf`, `language`, `contributor`, `publisher`, `dcRights`, `alternative`, `isReferencedBy`, `disclaimer`, `triggerWarning`, `intermediateProvider`); `id` and `kp_id` are the same UUID; `edmRights`, `edmRightsName`, `edmRightsReusePolicy` and `edmType` are single strings holding the first statement only; `isShownAt`, `isShownBy`, `previewImage`, `object`, `fullViewMetadata` and `iiifManifest` are URLs; `dateMin` and `dateMax` are integers. Empty list fields are present as `[]`, while `dateMin`, `dateMax` and `iiifManifest` are missing from documents without a value. The search document carries no coordinates and no entity identifiers. What the fields mean and how full they are is in [data.md](data.md).

Legacy-to-v2 field mapping (*docs*, `/reference/grundlagen/#legacy`): `title[0]` becomes `title`; `kp_id` becomes `uuid`; `titleSort` becomes `titleKey`; `edmRights`, `edmRightsName`, `edmType`, `edmRightsReusePolicy` become lists; `publisher`, `contributor`, `issued` are no longer facets; `fullViewMetadata` is replaced by `/v2/object?id={uuid}`. The legacy document also has `created`, `db`, `collection`, `institution_id`, `pipeline_id`, `fullViewMetadata`, `kp_id`, `titleSort` (*observed*, `search_legacy.first_hit_keys`); in v2 the `created` value appears in `date` (*observed* for FOT-00083: `["1883 - 1930"]`).

Filterable and facetable fields (*docs*): facetable are dataProvider, creator, intermediateProvider, pipelineId, edmType, dcType, subject, medium, isPartOf, dateMin/dateMax, edmRightsName, edmRightsReusePolicy, mediaCount, imageCount, mediaTypes, imageOrientation, hasIiifManifest, hasInstitutionalIiifManifest, imageColor, imageColorIsGrayscale. Searchable but not facetable: contributor, publisher, provenance. Not filterable: edmRights, dcRights, iiifManifest. Not facetable: identifier, date, spatial, coverage, temporal. *Inferred*: `spatial` is therefore searchable via `query_by` but cannot be filtered on.

### Filter syntax

Tested expressions (`search_v2.filter_syntax`, `search_v2.sort`, all with `q=*`):

| Expression | Result |
|---|---|
| ``dataProvider:=`Graz Museum` `` | 664 found |
| `dataProvider:="Graz Museum"` | 664 found, same as backticks |
| `dataProvider:=[Albertina,Belvedere]` | 137,747 found |
| `dataProvider:=Albertina \|\| dataProvider:=Belvedere` | 137,747 found, same as the list form |
| ``dataProvider:=`Graz Museum` && dateMin:[-2840140800..-2524608000]`` (1880-01-01 to 1890-01-01) | 178 found |
| `edmRightsReusePolicy:=OPEN && dateMin:>=-99999999999` | 535,040 found (OPEN records with a `dateMin`) |
| `dataProvider:=(Graz` | 400, `{"detail": "Could not parse the filter query: unbalanced parentheses."}` |
| `nosuchfield:=x` | 400, `{"detail": "Could not find a filter field named `nosuchfield` in the schema."}` |

- `:=` is exact match; on list fields it matches any element (*docs*).
- `[a,b]` and `||` are equivalent OR forms; `&&` is AND (*observed*).
- Values with spaces work with backticks or double quotes (*observed*). The docs add that the proxy rewrites double-quoted values containing parentheses to backticks.
- `:[a..b]` is an inclusive range, `:>=`, `:>`, `:<`, `:!=` are comparisons (*docs*; range and `>=` *observed*).
- `field:*text*` is documented as "contains"; not tested.
- A negated condition also matches records that lack the field (*docs*), e.g. `imageCount:!=0`.
- The docs example `dataProvider:=[Albertina,Belvedere]` matches no Belvedere records, because Belvedere's `dataProvider` value is `Österreichische Galerie Belvedere` (*observed*: the count equals the Albertina count in the OPEN facet, 137,747, and the provider list in `search_v2.open_facets` names Belvedere that way). Exact provider strings must be taken from the `dataProvider` facet.
- Filter values in provider names are exact strings; the repository uses the facet values directly, which is correct.

### Errors

*Observed*: errors are JSON objects with `detail`. Typesense rejections pass through as a string `detail` (400 for filters, 404 for unknown facet or sort fields); FastAPI parameter validation returns 422 with a list of `{type, loc, msg, input, ctx}`. *Docs*: 502 when the search engine is unreachable.

### Paging and limits

- `per_page` is 1 to 250; values outside are rejected with 422, not clamped (*observed*).
- Past the end of a result list the API returns 200 with `hits: []` and the unchanged `found` (*observed*: Graz Museum OPEN, `found` 315, page 2 at 250 returns 65 hits, page 3 returns 0; `search_v2.paging`).
- Hard offset cap at 1,000,000 hits, silent (*observed*, see the facts list). Bisection steps are in `paging_cap.steps`, the edge test in `paging_cap_edge`.
- Unordered paging (`q=*`, no `sort_by`) returned an identical order in a repeated request with `use_cache=false` (*observed*, one test). The docs say that without `sort_by` the search engine's relevance order applies; for `q=*` all text-match scores are equal, so the tie order is engine-internal (*inferred*). A stable explicit order for harvesting would need a unique sortable field; none is documented (`titleKey`, `dateMin`, `updatedAt` are not unique), so deduplication by `uuid` remains necessary.
- Rate limits: *docs* say only `POST /v2/similar/image` is limited; other endpoints are not limited, and 429 carries `Retry-After`. *Observed*: no rate-limit headers (`X-RateLimit-*`, `Retry-After`) on any search response. The docs nevertheless ask for the export or OAI-PMH instead of paginated search for large volumes.
- Caching: *docs* say search has no proxy cache (Typesense caches internally); `/v2/object`, `/institutions`, `/content` are cached in Redis for 3 hours.

### CORS

*Docs*: all endpoints send `Access-Control-Allow-Origin: *`. *Observed* (`cors`): without an `Origin` header no CORS header is sent; with `Origin: https://example.org` the response carries `Access-Control-Allow-Origin: https://example.org`, i.e. the origin is reflected rather than `*`. Either way browser calls work.

### Facet counts on 2026-11-30

*Observed*, `search_v2.holding_facets` (whole holding, `found` 2,662,345) and `search_v2.open_facets` (filter `edmRightsReusePolicy:=OPEN`, `found` 770,192). Because the rights fields are lists, a record can count in more than one value; the sums can exceed `found`.

| edmRightsReusePolicy | Records |
|---|---|
| RESTRICTED | 2,012,993 |
| OPEN | 770,192 |
| CLOSED | 64,783 |

| edmRightsName | Whole holding | Within OPEN |
|---|---|---|
| NoC-NC | 654,883 | – |
| Public Domain | 439,963 | 439,963 |
| CC BY-NC | 389,653 | 184,713 |
| CC BY-NC-ND | 377,653 | – |
| CC0 | 330,229 | 330,229 |
| CC BY | 327,604 | 17 |
| CC BY-NC-SA | 187,127 | – |
| CC BY-SA | 51,379 | 4 |
| InC | 47,417 | 874 |
| CC BY-ND | 27,206 | – |
| InC-EDU | 17,360 | – |
| Andere | 6 | – |
| NKC | 1 | – |

| edmType | Whole holding | Within OPEN |
|---|---|---|
| IMAGE | 1,483,891 | 590,219 |
| TEXT | 1,169,336 | 179,973 |
| 3D | 4,848 | – |
| VIDEO | 4,184 | – |
| SOUND | 86 | – |

- 36 data providers hold OPEN records in v2 (`search_v2.open_facets.open_provider_count`, `max_facet_values=1000`). The legacy search, which the harvest uses, finds 35 providers and 17 records fewer, because its `edmRightsReusePolicy` holds only the first rights statement. The 17 are 10 records of the Internationale Gustav Mahler Gesellschaft and all 7 of the Österreichische UNESCO-Kommission, whose first statement is not open (for example CC BY, InC and CC0 in that order; checked by query on 2026-11-30). The five largest: OÖ Landes-Kultur GmbH 184,713; Wienbibliothek im Rathaus 166,012; Albertina 137,747; Wien Museum 105,923; MAK 82,077. Graz Museum: 315.
- **OPEN is not the same as "Public Domain or CC0".** Within OPEN, 184,713 records also carry CC BY-NC, exactly the OÖ Landes-Kultur count, and 874 carry InC (*observed*). *Docs*: a record can carry several rights statements, and `edmRightsReusePolicy:=OPEN` matches a record where at least one statement allows free reuse. For OÖ Landes-Kultur the EDM sample shows where the second statement sits: the aggregation is CC0, the image in `isShownBy` is CC BY-NC (*observed*, 30 of 30 sampled records). Where the 874 InC statements sit is not yet checked. OPEN therefore does not coincide with Public Domain and CC0, and the image rule of [plan.md](plan.md#material) reads the rights statement of the image itself.

## Date convention

*Docs* (`/reference/api/suche/`, Zeit und Raum): `dateMin`/`dateMax` are int64 Unix timestamps (UTC), facetable and sortable; `date` holds the most precise dating in the original wording (creation, else publication, else general date), and `dateMin`/`dateMax` are derived from the same statement, falling back to `temporal`. The docs filter example `dateMin:>=-2208988800` ("after 1900") is 1900-01-01T00:00:00Z.

*Observed* (`date_convention`; decoded with proleptic Gregorian arithmetic and astronomical year numbering in `probe_api.py`):

| Record | `date` | `dateMin` | decoded | `dateMax` | decoded |
|---|---|---|---|---|---|
| Graz Museum FOT-00083 | 1883 - 1930 | -2745446400 | 1883-01-01T00:00:00Z | -1230854400 | 1930-12-31T00:00:00Z |
| Wien Museum | 1863 | -3376598400 | 1863-01-01 | -3345148800 | 1863-12-31 |
| Wien Museum | nach 1860 | -3471292800 | 1860-01-01 | -3439756800 | 1860-12-31 |
| Albertina | um 1648 | -10161331200 | 1648-01-01 | -10129795200 | 1648-12-31 |
| Salzburg Museum | 19. Jh. (?) | -5364662400 | 1800-01-01 | -2209075200 | 1899-12-31 |
| Salzburg Museum | 18. - 19. Jh. (?) | -62165750400 | 0000-01-19 | -2209075200 | 1899-12-31 |
| WIFAR | ca 800 v. Chr. | -87412780800 | -0800-01-02 | -87381244800 | -0799-01-01 |

All values are whole days (seconds divisible by 86,400).

Reading for CE dates (*observed* in all 16 CE samples across four providers; the `dateMax` rule also holds for the three anomalous Salzburg rows; confirmed over the full OPEN harvest by `analysis/profile_fields.py`, where most dated records end on 31 December 00:00 and the rest are day-precise or sub-year, and by an agentic recount by a fresh-context subagent for every record of 19 providers whose first date value is a plain year or year range):

- `dateMin` is 1 January 00:00:00 UTC of the first year.
- `dateMax` is 31 December 00:00:00 UTC of the last year: the **start of the last day** of the end year. It is not 23:59:59 of that year and not 1 January of the following year.
- The year of a bound is therefore the UTC year of the decoded timestamp, for both bounds. A test "falls within year Y" is `dateMin <= Dec 31 Y 00:00` and `dateMax >= Jan 1 Y 00:00`. A filter written as `dateMax:<` 1 January of Y+1 works; `dateMax:<=` 31 December 23:59:59 also works; `dateMax:<` 31 December 00:00 would wrongly exclude records ending in Y.
- Qualifiers in `date` ("um", "nach", "(?)") are dropped: "nach 1860" becomes the year 1860 only, "um 1648" the year 1648. A century ("19. Jh.") becomes 1800-01-01 to 1899-12-31. The precision and the hedge have to be read from `date`, not from the integers.

Anomalies (*observed*, interpretation *inferred*):

- "18. - 19. Jh. (?)" yields `dateMin` 0000-01-19, not 1700-01-01. This looks like a parse failure of the range; such values should not be trusted. A plausibility filter (for example, ignoring `dateMin` before year 1 when `date` names no BCE period) is advisable.
- BCE dates do not follow the CE pattern: "ca 800 v. Chr." gives `dateMin` -0800-01-02 and `dateMax` -0799-01-01 in astronomical numbering, where 800 BC is astronomical year -799. The bounds are therefore off by a day and up to a year relative to the CE rule. *Inferred*: the indexer uses a different calendar or year numbering for BCE; derive only an approximate year there.
- `dateMin:asc` on OPEN records puts these BCE records first (WIFAR, -800 and -200; `search_v2.sort.dateMin_asc`).
- Python's `datetime.fromtimestamp` fails for negative values on Windows and `datetime` cannot represent years before 1; pipelines should decode with integer arithmetic (as `utc()` in `analysis/probe_api.py` and `civil_from_epoch` in `analysis/profile_fields.py`, tested in `tests/data/`, do) or with `datetime(1970,1,1) + timedelta(seconds=...)` restricted to CE values.

## Object endpoint (`/v2/object`)

*Docs* (`/reference/api/object/`): one required parameter `id`, the Kulturpool UUID (`uuid` in the search hit). The response is `{"metadata": {...}}`, the record as JSON-LD in EDM, passed through unchanged as the institution delivered it; 404 for an unknown id, 422 for a missing id, 502 when the index is unreachable. Server-side cache 3 hours.

*Observed* (`object`):

- `GET /v2/object?id=f48ea48a-…` returns 200 with top-level key `metadata` only. `metadata` keys: `@context`, `id`, `type`, `provider`, `dataProvider`, `edmRights`, `isShownAt`, `isShownBy`, `hasView`, `object`, `aggregatedCHO`. `aggregatedCHO` keys for FOT-00083: `id`, `type`, `title`, `created`, `creator`, `dcType`, `description`, `edmType`, `identifier`, `isPartOf`, `language`, `spatial`, `subject`.
- Contextual entities are embedded inline in `aggregatedCHO`, e.g. `creator` as `{"id": "urn:GrazMuseum5:agent:…", "type": "Agent", "prefLabel": [{"@language": "de", "@value": "Bude, Leopold (Fotograf)"}]}` and `spatial` as a `Place` with its own URN (checked by a single additional request on 2026-11-30, not part of the probe file).
- Identifiers: the aggregation is `https://id.kulturpool.at/{uuid}/aggregation`, the CHO `https://id.kulturpool.at/{uuid}/cho` (*docs*, and observed in the harvested record).
- Missing `id`: 422, `{"detail": "Der Parameter 'id' fehlt."}`. Unknown id: 404, `{"detail": "Kein Objekt mit der Kulturpool-ID 00000000-0000-0000-0000-000000000000."}`.
- Content negotiation: `Accept: application/ld+json` returns the identical body with `Content-Type: application/json` (`object.v2_ld_json.identical_to_default` true). No other serialisation is offered; the docs suggest converting with a JSON-LD library.
- Responses carry a weak ETag (`W/…`).

Legacy `/object/` (*observed*): accepts either `id` or all of `institution`, `version`, `identifier` (the `fullViewMetadata` URL). Missing `version`: 422, `{"detail": "Either 'id' or all of 'institution', 'version', and 'identifier' must be provided."}`. Wrong `version`: 404 with a nested `{"detail": {"detail": "Doc graz-museum-core 2020-01-01T00:00:00+00:00 FOT-00083 not found"}}`. The `version` in the legacy URL is the pipeline's collection timestamp, so stored `fullViewMetadata` URLs break when the institution's data are re-ingested (*inferred*). The legacy metadata differ from v2 only by two empty arrays, `aggregatedCHO.triggerWarning` and `aggregatedCHO.disclaimer` (single comparison of FOT-00083 against the harvested record on 2026-11-30).

### JSON-LD context

*Observed* (`object.context`): `https://api.kulturpool.at/ns/v1/edm.json`, 10,602 bytes, Last-Modified 2026-08-05, JSON-LD 1.1. Prefixes: `edm`, `ore`, `dc`, `dcterms`, `skos`, `foaf`, `rdaGr2`, `wgs84_pos`, `owl`, `rdf`, `rdfs`, `xsd`, `cc`, `odrl`, `svcs`, `doap`, `vcard`, `as`, `schema`. Principal mappings:

- Classes: `Aggregation` to `ore:Aggregation`, `ProvidedCHO` to `edm:ProvidedCHO`, `WebResource` to `edm:WebResource`, `Agent` to `edm:Agent`, `Place` to `edm:Place`, `TimeSpan` to `edm:TimeSpan`, `Concept` to `skos:Concept`, `Organization` to `foaf:Organization`, `License` to `cc:License`, `Service` to `svcs:Service`.
- Aggregation: `aggregatedCHO`, `dataProvider`, `provider`, `intermediateProvider`, `isShownAt`, `isShownBy`, `hasView`, `object`, `ugc` to `edm:*`; `edmRights` to `edm:rights`; `dcRights` to `dc:rights`.
- CHO: Dublin Core elements (`title`, `creator`, `contributor`, `date`, `description`, `format`, `identifier`, `language`, `publisher`, `relation`, `source`, `subject`; `dcType` to `dc:type`), DC terms (`alternative`, `created`, `issued`, `extent`, `medium`, `provenance`, `spatial`, `temporal`, `isPartOf`, `hasPart`, `references` and others), EDM relations (`currentLocation`, `hasMet`, `hasType`, `isRelatedTo`, `isSimilarTo`, `isNextInSequence`, `realizes`, `incorporates`; `edmType` to `edm:type`), `sameAs` to `owl:sameAs`.
- Contextual classes: SKOS labels and matching (`prefLabel`, `altLabel`, `hiddenLabel`, `note`, `broader`, `narrower`, `exactMatch`, `closeMatch`, `broadMatch`, `narrowMatch`, `relatedMatch`, `inScheme`, `notation`), WGS84 (`lat`, `long`, `lat_long`, `hasGeo`), RDA agent properties (`dateOfBirth`, `dateOfDeath`, `placeOfBirth`, `placeOfDeath`, `professionOrOccupation`, `biographicalInformation`, `gender`), `begin`/`end` for time spans.

The full list of terms and mappings is in `object.context.summary` of the probe file.

## Institutions (`/institutions`)

*Docs* (`/reference/api/institutionen/`): the full list in one response without paging, sorted by `id` under a collation that ignores hyphens, cached 3 hours; single institution at `/institutions/{id}` with string ids. Each entry has `id`, `legal_name`, `location` (GeoJSON MultiPoint, longitude first), `parent_institution`, `child_institutions`, `cultural_sector`, `cultural_subsector`, `translations` (per language: place, title, web_links, slugs, summary, HTML content), `provider_names`, media references and timestamps.

*Observed* (`institutions`): 182 entries, 540,490 bytes; 121 have a `location`. Graz Museum: id `graz-museum`, location [15.4365, 47.0726], `provider_names` `[{"name": "Graz Museum", "canonical": true}]`.

*Inferred*: `provider_names` is the join key from the search field `dataProvider` to the institution entry; the search document's `institution_id` (legacy) or the prefix of `pipelineId` (v2, e.g. `graz-museum-core`) are alternative keys. The institution coordinates locate the holding institution, not the object, and must not be used as object places.

## OAI-PMH (`/oai`)

*Docs* (`/reference/api/oai-pmh/`): base URL `https://api.kulturpool.at/oai`, served by a separate server behind the reverse proxy; six standard verbs; metadata prefix `edm`; a request with `resumptionToken` may carry only `verb`, otherwise `badArgument`. The docs describe it as providing most of the digitised objects ("einen Großteil der Digitalisate").

*Observed* (`oai_pmh`):

- Identify: repositoryName `kulturpool`, protocolVersion 2.0, earliestDatestamp 2024-01-01, deletedRecord `persistent`, granularity `YYYY-MM-DD`. Content-Type `text/xml; charset=utf-8`.
- ListMetadataFormats: only `edm`.
- ListSets: 38 sets on one page, no resumption token. One root set `kulturpool-europeana` ("contains all sets that are intended to be harvested by europeana") and 37 sets `kulturpool-europeana:{pipeline}`, e.g. `albertina`, `belvedere`, `wien-bibliothek`, `salzburg-museum-gmbh`, `jewish-museum`, `wifar-core`, `oenb-lavater`. No set exists for Graz Museum, Wien Museum, MAK, OÖ Landes-Kultur or Volkskundemuseum Wien.
- ListIdentifiers (`metadataPrefix=edm`, no set): 1,000 headers per page, identifiers of the form `https://id.kulturpool.at/{uuid}` with a day-granular datestamp and a setSpec. The resumption token has no `completeListSize` or `cursor` attribute. The token is base64-encoded JSON (decoded by hand from the stored token text; the current script also records the decoded form on its next run): `{"metadata_prefix": "edm", "_from": "", "until": "", "offset": 1000, "_set": ""}`. The second page returned another 1,000 headers and a token with offset 2000.
- *Inferred*: paging is offset-based and stateless, so tokens should not expire, but an offset over a changing set can skip or repeat records between pages. Total list size is not reported. The OAI identifier is `https://id.kulturpool.at/{uuid}` without the `/cho` or `/aggregation` suffix, so OAI records join to search hits and `/v2/object`.
- *Inferred*: OAI-PMH is not a complete bulk route for this project, because several of the largest OPEN providers and the Graz Museum slice have no set.

## Export (nightly dataset)

*Observed* in the export downloaded on 2026-11-30 (dated 26 November 2026, 87 JSON Lines files): each line is `{"kp_id", "src_id", "institution_id", "pipeline_id", "content"}` with the EDM aggregation in compact keys in `content`. The export carries no `edmRightsReusePolicy`, `dateMin`, `dateMax` or `previewImage`; these exist only in the search form. What each form has and lacks, and how they join, is in [data.md](data.md), Sources.

*Docs* (`/reference/datensets/`): a daily regenerated full export at the stable URL `https://s3.kpool.at/nightly/records_export_full.tar.gz`, "currently about 650 MB"; range requests supported; `Last-Modified` indicates a new export. The archive holds one `.jsonl` file per data-delivering institution; each line is one EDM JSON-LD record with the structure of the object endpoint's `metadata`. The example in the docs uses prefixed keys (`dc:title`, `edm:dataProvider`) and `{lang, value}` objects, which differs from the compact keys of `/v2/object`; the docs warn that the structure varies.

*Observed* (`export`):

- HEAD: 200, Content-Length 675,797,751 bytes, Last-Modified Thu, 26 Nov 2026 00:03:20 GMT, ETag `"a76cd4310c05c5b1ea9f711b3c436080-81"`, Content-Type `binary/octet-stream`, Accept-Ranges `bytes`.
- The ETag has the S3 multipart form (`-81` = 81 parts), so it is not an MD5 of the file and cannot serve as a checksum (*inferred* from the S3 convention). No checksum file is documented.
- Last-Modified was four days old on 2026-11-30 although the docs say nightly (*observed*); the export may lag.
- Listing `https://s3.kpool.at/nightly/` returns 403 `AccessDenied` (S3 XML error). Whether per-institution files or checksums exist beside the archive could not be determined.

## Open questions

Questions about the service that bear on the pipeline:

1. Is the export regenerated every night? Last-Modified on 2026-11-30 was 2026-11-26.
2. Do per-institution exports or checksums exist on `s3.kpool.at`? The directory listing is denied.
3. Is the BCE and "18. - 19. Jh." date handling a known indexer bug? What calendar is used for BCE? It matters only where the pipeline reads `dateMin`/`dateMax` instead of its own parse of the date fields.

Questions that no longer decide anything for the project, because the export is the source and the API serves checks only ([plan.md](plan.md#decisions), Source), or because the image rule reads the image's own rights ([plan.md](plan.md#material)). They stay as facts about the service:

4. Is the one-million offset cap intentional (a Typesense or proxy setting) and stable? Not documented; only observed.
5. Is unordered paging stable over time and across index updates? One repeated request agreed; behaviour during a re-ingest of a provider is unknown.
6. What does `out_of` count beyond `found` (614,326 more documents)? Preview-only documents are a guess.
7. Where do the 874 InC statements within OPEN sit? (The OÖ CC BY-NC statement sits on `isShownBy`, see Facet counts.)
8. Does `sourceRecord` equal the object record beyond the 30 Graz Museum records compared?
9. `max_facet_values` above 1000: rejected or clamped? Not tested.
10. OAI-PMH completeness: which providers are excluded and why, and whether `from`/`until` harvesting works incrementally. Not tested beyond two ListIdentifiers pages.
11. SPARQL endpoint: graph coverage and update cadence. Not probed.

## Acknowledgement

Data: Kulturpool and the holding institutions named in each record. Metadata are published under CC0 (Kulturpool API reference, read 2026-11-30).
