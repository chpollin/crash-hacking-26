# Site design

The collection workspace uses the shared site assets and a dedicated static export. Historical routes keep their earlier cube and export. [Project decisions](../knowledge/plan.md#decisions).

## Collection workspace

Collections is the home page and offers Retry if the catalogue cannot load. Search is a second entry point alongside Collections. Both feed Explorer, Map and Space-time cube. Collections keeps a draft of the provider and object-type selection until the reader opens it. A provider ID identifies a collection. Readers can select the complete collection, including records with undetermined types, or the union of selected types. Field profiles count each object once per field and report resolved values separately.

Connection previews use exact counts in the chosen subsets. Opening the union admits every selected collection. Comparing connections requires a key shared by every participating collection. The reader can open just the objects linked by the chosen common keys. A place connection requires a canonical place and an explicit shared role. A person connection uses a canonical authority URI and can require a role on both sides. A period connection compares date ranges of the selected role with an inclusive window. The default admits asserted and confirmed evidence. Proposals can be included explicitly. A place or person claim and its identity link each have their own status, and a disputed claim or link cannot qualify.

The workspace URL records the view and applied selection. A focus holds the object IDs of the current mark or group and can be restored in the same browser session. Map bars and cube marks open the same IDs in Explorer and add those IDs to the basket. The basket stores Kulturpool IDs in the browser independently of the applied selection. Legacy query parameters open the earlier views where required. Time-view aliases migrate to a cube route with their time parameters preserved.

Map bars group by canonical place and stack unique object counts by collection on a common linear scale. The cube plots finite intervals from the catalogue's primary dating and derives its time axis from the objects it can plot. Labeled year ticks and a pale outer frame show the time scale, leaving the space between them open. Both views use authority coordinates from the same evidence used for the focus. The Explorer list includes undated and unplaced records. Its filters operate before pagination, and object IDs resolve sorting ties. Individual details expose the original wording, source, rights and evidence.

### Selection and visual hierarchy

Collections keeps a draft selection. An institution checkbox selects all its objects. Checking a type selects its objects directly. A mixed institution checkbox marks a subset. Clearing the final type removes the collection. Filtering institutions preserves the draft. Opening the selection applies it to the workspace.

Map and Space-time cube share a different interaction. Activating a mark focuses a group of objects. Its panel offers explicit actions to inspect those objects in Explorer or save them to the basket. Opening details, applying a collection selection and saving objects each have a separate effect. Name the action at the point where it takes place.

On the home page, present all providers in one responsive grid. Each card shows the collection name, object count, represented object types and field coverage. One pictogram identifies each type, including Unclassified. The adjacent number gives its object count. Readers can compare the profiles directly and inspect source evidence in its collection context. The catalogue heading identifies the release scope. Sources and acknowledgements gives its date.

Each type row pairs its exact count with a strip of pictograms on a common catalogue scale. Counts describe the full collection. An object with several types contributes to each applicable row. Collections smaller than one unit show the type icon and exact count alone. Larger collections show repeated marks, with a partial mark for the remainder. Indigo shades and shapes identify types. The grey Unclassified row also gives the share of the collection that lacks a mapped type.

Field coverage shows the percentage of objects in the current subset with a recorded value. Activating the field reveals its numerator and denominator alongside the evidence. Type recorded counts objects with a source type value, including values that have no classification rule.

A record can have a supplied type value and still be unclassified when its wording matches no mapping.

Collections, Search, Map, Space-time cube and Explorer share the action and focus colours from `shared/tokens.css`. Neutral surfaces identify resting controls. A pale neutral surface signals hover. Teal identifies an active choice, paired with a check mark, mixed checkbox or stronger navigation label. Keep collection colours for contributions to data marks and their legends. Reserve horizontal rules for region boundaries and scales used to compare values.

### Object search

Search runs against the displayed release. Its static term index points to pages of source text. An exact identifier can lead to one object. Catalogue titles, supplied names, subjects and descriptions provide other routes to it. Results show the holding institution and the wording that matched. The Charlemagne alias group expands historical and multilingual names. This establishes a textual match. Establishing a person's role requires evidence from the object.

Search links preserve the query and refinements when opening Explorer, Map or Space-time cube. Geographic counts use the depicted-place role initially. The geographic views allow changing that role. Browser Back restores the search results. The [implementation plan](../knowledge/collections-search-plan.md) records the evaluation tasks.

### Workspace export

`site/build_workspace.py` projects the graph into `data/workspace.json` and immutable versioned shards. The [build recipe](../knowledge/pipeline.md#build-the-collection-workspace) provides the source joins. The collection workspace is an export of the existing graph contract.

| Export | Contents |
|---|---|
| Catalogue `workspace.json` | Schema and build version, data date, sample and coverage, test-data marker, field and type registry, pictogram unit, collection names and colours, profile summaries and shard paths. |
| Candidate shards | Profile summaries by combinations of exact type memberships and connection counts with representative evidence. Collections uses these summaries before opening an object index. |
| Object index shards | Every record ID, title and sort key, collection, memberships, presence and resolution flags, primary time, compact place and person claims, and a detail pointer. |
| Detail shards | Source and Kulturpool links, original fields, type mapping evidence, contextual time spans, raw claims, assertion and identity provenance, image rights and attribution. |
| ID directory | ID-to-index references grouped by prefix for basket lookups across collections. |

`site/workspace_types.json` records the mapping version and each rule's provider scope, source field and exact source value. Generic media labels such as `IMAGE` remain available in the original fields. An unmapped record remains in the collection and receives the undetermined type. Profile examples quote original values. The optional source joins retain unreadable dates and provide typed person evidence with source-supplied authority links. Ordinary names and place labels carry no cross-collection identity on their own. An institution's date assertion and the rule that normalizes its wording retain their own origins.

The build writes the catalogue after the shards. The browser checks the build version of each fetched shard and defers details until the reader opens a record. Incomplete loads produce retryable errors. The scope of the real-data acceptance cases and the observed checks are recorded in [Testing](../knowledge/testing.md#collection-workspace).

## Earlier site agent briefing

No-build regime: ES modules, plain CSS with cascade layers, prebuilt JSON, vendored fonts (Inter, OFL), no runtime CDN, no API call at runtime. Skill `web-style` and the vault yardstick "UI-Praxis für agentisch erzeugte Frontends" apply. Colour values live only in `site/shared/tokens.css`. Regime trigger: none of the Vite thresholds holds (one page, no npm module graph). Camera, projection and fit are ported from `chpollin/regesta-assertive-edition` (`js/itinerary.js`, `js/map.js`, code MIT).

Run: `python -X utf8 site/build_site_data.py --graph data/graph/<sample>` (or no argument for the stub), then serve the repository root (`python -m http.server 8772 --bind 127.0.0.1`) and open `/site/`. After a rebuild or a code change, reload with the browser cache cleared: the local server lets the browser keep old ES modules, and old modules with new data show wrong counts or no view switch.

## Decisions and their consequences for the site

Source: [knowledge/plan.md, Decisions](../knowledge/plan.md#decisions), and the acceptance of CUBE-02 ("B mit C-Elementen") in `mission-control/lanes.md`.

| Decision | Consequence in the site |
|---|---|
| European overview | Map and cube open between 25° W and 60° E, 34° N and 72° N. Home restores this extent. Shared URLs can open smaller windows. |
| Collection exploration | Browse all matching records by collection, decade and place. Undated objects and objects without a place have explicit groups and accessible record details. |
| Time and place | One histogram in Filters selects dates for all views. Geographic marks distinguish the sources of a placement. |
| Geographic marks | Map and Space-time cube use a compact ink disc. Its area increases with record count up to the display cap. Filters and record details identify placement sources. |
| Finest place positions a record | The pipeline chooses the placing statement in `kp:placedBy`. The drawer identifies its field, verbatim text, authority, producer and review status. A proposed finer location can have a separate diamond. |
| Begin year, span as vertical line | `y` = begin year; spans drawn in the Space-time cube view |
| OÖ Landes-Kultur specimens filtered out by default | chip "Show natural history specimens" unpressed; URL `specimens=1` shows them |
| Publication places as their own layer | role `kp:publicationPlace`, fifth entry of `r` (`meta.roleOrder`); chip "Publication place" unpressed by default |
| Relation set ([relations.md › Relation set](../knowledge/relations.md#relation-set)) | relations are not shown in the site yet: no relation control and no relations in the drawer (FR-03 and US-08 open for the site) |
| Rule placements | “Matched by name” covers a link from a supplied name. “Found in text” covers extraction from catalogue text and can be enabled separately. The record identifies the applied rule. |
| Placement origin: the coordinate counts in the chain | no placement is `institution`; no chip Institution (its slot stays in `o`, always 0); the drawer names what the institution delivered as `statementOrigin` and `linkOrigin` |
| Model suggestions | The reader can enable the Model suggestion filter to include unverified placements and read the evidence. |
| Every point licensed and linked to its source (Material) | drawer line: Kulturpool (id in link and title), Institution, provider, "Metadata CC0", "Rights: <name>" linked to the rights URI; attribution under every CC image; images shown whole, a no-derivatives image never cropped or overlaid; the exporter refuses a record without source or rights |

## Structure (A2, commit 516496c; UI-01)

- `site/shared/` contains the filter and count model, URL state, sidebar, time histogram, record drawer and view registry. Its model serves the same filtered counts to all three views.
- `site/geo/` contains the geographic projections, canvas renderer, semantic zoom, selection controls and local basemap layers for Map and Space-time cube.
- `site/assets/basemap.json`: Europe base map (window lon −25 to 60, lat 34 to 72), cut by `site/make_basemap.py` from Natural Earth 1:50m coastline (4.1.0), rivers and lake centerlines (5.0.0) and admin 0 land boundaries (5.1.0), public domain, credited in the info dialog. `site/vendor/openseadragon/`: OpenSeadragon 6.1.1 (BSD-3, `LICENSE.txt`, `SOURCE.txt`) for IIIF deep zoom.
- `site/explore/` groups records by collection, decade and place. It opens details from geographic bins or a collection-specific file for undated and unplaced objects. Model evidence uses the same catalogue IDs.
- `site/main.js` imports the views and starts the shell; further views (`site/categorial/`, `site/relational/`, the LLM Lab) register the same way without touching `site/geo/`.

## Design as built (CUBE-01 and UI-01)

- The start page links directly to Map, Space-time cube and Explore through previews drawn from the local export. Credits identify Kulturpool, the holding institutions and DHinfra.at.
- Map and Space-time cube fill the figure column. Selecting a mark opens the matching records below it on desktop and phone. Closing the results restores the figure height.
- The header links to the start page, Map, Space-time cube and Explore. Its search button opens a place combobox. Arrow keys move through matches, Enter chooses a place and Escape returns to the search button.
- Filters contains the result count, active filter chips, Place source, Time, Collection, Place role and Natural history. Opening the count reveals excluded records and offscreen directions. On phones the header opens Filters.
- Time shows a single histogram of dated objects. The Undated action opens matching collections in Explore. The cube starts at 1400 with an option to include earlier years. Explicit links to earlier years restore them.
- Enabling Model suggestion exposes the model evidence browser in Explore. Each record links the quoted catalogue passage to its model and review status. Contextual references and dates withheld from the timeline remain available here.
- The map shows a European overview and switches to local basemap sheets where available. When the current filters leave only objects without a place, the empty-map action leads to their collections in Explore.
- The flat Map clips basemap geometry to the current window. It omits geographic marks whose display unit lies outside that window and reports their filtered record counts by compass direction. Each excluded placement contributes to one direction, including diagonal sectors. Proposal rings contribute no records to those counts. The Space-time cube uses a compressed rim to show places outside its floor window.
- The flat Map groups records by display unit. A selected place has a dark label with its name and record count. The label moves to a caption when it cannot fit beside the mark. Keyboard focus remains visible while stepping between marks. The results panel can zoom to the selected place.
- Both range handles and the From and To fields edit the same inclusive year range. The histogram keeps the full distribution visible.
- The results panel lists the year and title of each matching record. Opening a title reveals the place evidence, source links and rights. The record’s link and the authority supplying the coordinates are identified separately. A shared URL can open the same record. Page Down and Page Up step between marks, Enter opens the selection and Escape returns to the figure. Cube selections retain the unit and decade. A failed detail request preserves available records and offers Retry. A fully loaded selection with zero matches has its own empty state.
- Explore opens with a matrix of collections and time periods. Cell intensity shows the number of matching objects on one scale. An Undated column includes objects with no usable date. Selecting a cell opens the underlying decades and records. The two-collection comparison uses aligned decade distributions and a separate breakdown of missing dates and places. Earlier List and Without place links preserve their filters and selection.
- Collection coverage in Explore lists every collection in the export, including collections with zero dated or placed records. Its counts cover the export before filters. The dated and placed counts overlap for records that have both. For sample exports, the table can also show the full OPEN record count by collection from the source snapshot. A verified full OPEN export marks its scope with `meta.coverageScope: "full-open"` and reports its record count once.

## Geographic marks and provenance colours

Place source filters geographic records by how the link was established. The drawer gives the record-local evidence. Neutral geographic marks use a common quantity scale across sources and views. Both geographic views load local sheets around Burghausen, Melk, Wien, Berlin and Hamburg as the window narrows. The sheets show actual waterways, woodland, built-up areas and main roads in quieter basemap colours. The flat Map can label nearby towns at wider zooms, including after a search for Bezirk Melk. These labels describe the map, independently of the authority places that position records. Outside the bundled sheets, the background uses Natural Earth. The local sheets and regional labels derive from OpenFreeMap vector tiles and are distributed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). When those data are shown, the map credits OpenFreeMap, OpenMapTiles and OpenStreetMap contributors. The [build script](assets/make_burghausen.py) records the source snapshot and tile ranges.

The source palette is retained for research figures, slides and provenance details. The map and cube follow the later geographic mark decision in [the decision register](../knowledge/plan.md#display-and-design).

| Meaning | Token (light) | Token (dark ground) | Area (bars, figures) | Source glyph in provenance graphics |
|---|---|---|---|---|
| Institution | `--inst` = `--ink` #1d232b | `--dark-inst` #e6e9ed | fill | filled disc |
| Authority record (authority) | `--auth` #2a78d6 | `--dark-auth` #4d8fe0 | fill | filled disc with ring |
| Rule | `--rule` #1baf7a | `--dark-rule` #3fd39b | 45° hatching | solid ring (Rule-based link), dotted ring (Place from text) |
| LLM | `--llm` #eb6834 | `--dark-llm` #f2804f | fill; proposal as dashed outline | hollow dashed ring, filled once confirmed |
| without place | `--noplace-fill` with `--noplace-line` outline | `--dark-noplace-line` | fill with outline | outlined block |

The source glyphs identify provenance in research figures and evidence displays.
- A geographic group keeps a single disc even when it includes several placement sources. A separate finer-place suggestion uses a small diamond. The selected mark carries a place label.
- Licence classes are steps of one green: `--lic-open` #1e6b3c (OPEN), `--lic-by` #3e9a5f (CC BY with BY-SA), `--lic-nc` #8fca9f (CC BY-NC with BY-NC-SA, below 3:1, so always outlined).
- Quantities and ordered classes use the ink ramp `--heat-min` to `--heat-max`. Darker marks indicate a larger count, finer granularity or higher date precision, depending on the chart. In the two-collection timeline, a blue square and a berry-coloured circle identify the named series on a common scale. The colours follow the two comparison slots. Selecting a different collection changes the name attached to that slot.
- The teal accent identifies interactive controls and keyboard focus. A dark nameplate identifies the selected geographic mark.
- The site stays light; the `--dark-*` tokens serve slides and figures on the dark ground `--dark-ground` #15191e.
- Meaning never rests on colour alone: the point marks differ in shape, `--rule` (2.8:1 on white) never stands without its dotted or hatched form or a label, and `--noplace-fill` always carries its outline.
- Check: `tests/site/test_palette.py` reads `tokens.css` and computes WCAG contrast and the smallest pairwise CIEDE2000 after Machado 2009 simulation at severity 1 over institution, authority, rule, LLM and no-place line; it fails below ΔE 13. Values at b322859:

  | Set | Contrast on its ground | min ΔE normal | protan | deutan | tritan |
  |---|---|---|---|---|---|
  | light, white | ink 15.8, auth 4.4, rule 2.8, llm 3.2, no-place line 3.7 | 15.9 | 14.7 | 16.7 | 13.8 |
  | dark, #15191e | inst 14.5, auth 5.3, rule 9.3, llm 6.7, no-place line 5.9 | 14.9 | 16.3 | 15.6 | 15.0 |
  | licence greens, white | 6.5, 3.5, 1.9 | 16.5 | 15.5 | 16.6 | 16.5 |

## Semantic zoom (ZOOM-01, approved by the human operator 2026-11-30)

As the floor window narrows, the unit of a mark changes. A record hangs at its finest place and is counted into every coarser unit through the chain `places[*].within` (from `kp:within`, nearest first). Thresholds are the window width in degrees of longitude; the Space-time cube view uses the same unit as the Map.

| Level | Window width | Unit | Mark |
|---|---|---|---|
| Country and region | > 6° | country or region of the chain | One count-scaled disc per displayed group. |
| City | 1.2° – 6° | settlement | Map: one disc per city; Space-time cube: a column of decade discs over the city |
| District | 0.12° – 1.2° | district (Vienna districts, Graz districts) | one mark per district |
| Street and building | < 0.12° | street, building, address | one mark per street or building |
| Record | any level once the window shows at most 300 records | Map groups records by display unit. The cube shows loaded records by exact place and start year inside the window. | Records sharing a place and start year use one counted mark. Otherwise a record has its own mark and can show a preview where rights allow. Bins with unavailable files stay aggregated. |

Rules:

- Walk the record's place and its `within` chain from fine to coarse. The first place at or above the current level is the display unit. A record located only in Wien stays at Wien when the user zooms to districts or streets. Where the chain ends finer than the level, use its coarsest known place.
- Origin and proposal marks keep their shapes at every level. The tooltip, keyboard announcement and results header explain when a more precise location is unavailable. A dark nameplate identifies the selection. Keyboard navigation outlines the marker being visited.
- At record zoom, the largest shared year at a named place can show its date and count beside the mark. The mark combines the source encodings of its records. Coincident date spans with the same source are drawn once. Click, tap or press Enter on the focused mark to open the filtered records for its exact place and start year. The selected cube mark gains an outline, and the results header gives the place, date and count. The mark and header give the common interval when records share it and identify the start year when their intervals differ. The URL uses the existing `bin` and `year` parameters. Overview cube cells still use `open` and `decade`.
- Transitions: when a unit splits on zooming in, its children move out from the parent's position to their own (about 300 ms), and merge back on zooming out; no animation under reduced motion.
- The level in use is named in the zoom control ("City", "District", …), so the reader knows what one mark counts.
- Scope: country, region, city, district and the streets that have coordinates. The Graz stub gets `kp:within` from Wikidata P131 (frozen); the pipeline graphs get it from backend.

Export change: every place carries `within` (list of enclosing place keys with coordinates, nearest first); places that only enclose others are exported too. No new bin files: the site maps each bin's place to its display unit per level.

## Export contract (`site/data/`)

Built by `site/build_site_data.py` from graph JSONL/JSON-LD (one file or a folder of shards; `summary.json` is skipped). Refused at the trust boundary: an `llm-agent` place statement without `kp:span` and `kp:run`, a place whose `schema:geo` origin is not `authority`, a drawable place without granularity.

`bins.json`

```json
{
  "meta": {"generated": "<ISO>", "source": "<input path>", "stub": false, "binYears": 10, "placementRule": "kp:placedBy",
           "records": <n>, "placed": <n>, "unplaced": <n>, "undated": <n>, "years": [<first>, <last>],
           "composition": {"placeDate": <n>, "dateOnly": <n>, "placeOnly": <n>, "neither": <n>},
           "origins": {"institution": 0, "authority": <n>, "llm-agent": <n>, "rule-link": <n>, "rule-text": <n>},
           "originOrder": ["institution", "authority", "llm-agent", "rule-link", "rule-text"],
           "placeOnlyPlaces": [{"place": "<placeKey>", "n": <n>, "cells": [["<slug>", <o index>, <r index>, <n>]]}],
           "roles": [<one count per roleOrder entry>], "roleOrder": ["depicted", "creation", "current", "unassigned", "publication"],
           "unplacedBy": {"<slug>": {"n": <n>, "years": {"<year>": <n>}, "placeOnly": <n>}},
           "providers": {"<slug>": {"name": "Graz Museum", "records": <n>, "placed": <n>}}, "providerOrder": ["<slug>", "…"],
           "linkProducers": {"<producer>": <n>},
           "acknowledgement": "<DHinfra.at sentence>", "attribution": "<Kulturpool line>"},
  "places": {"<placeKey>": {"name", "granularity", "lat", "lon", "sameAs", "sameAsStatus", "sameAsOrigin", "sameAsProducer", "geoFrom", "within": ["<enclosing placeKey>", "…"]}},
  "bins": [{"id": "<placeKey>-1880", "place": "<placeKey>", "y0": 1880, "y1": 1889, "n": 12,
            "o": [<one count per originOrder entry>], "r": [<one count per roleOrder entry>], "prov": {"<slug>": 12},
            "cells": [[<o index>, <r index>, <providerOrder index>, <year>, <verified 0|1>, <n>]]}],
  "proposals": [{"place": "<placeKey>", "y0": 1880, "n": 3}]
}
```

- `composition` parts are disjoint and sum to `records`. In `unplacedBy`, `n` = dated without place (`years`) + placed but undated (`placeOnly`) + neither. `placeOnlyPlaces` lists the placed but undated records by place, largest first, in cells of provider, origin slot and role, so the page filters them like the records on the map.
- `cells` are the exact joint counts of a bin by origin slot, role, provider, year and human verification; every count of the page comes from them, so no count is estimated and none changes when record files load. `o`, `r` and `prov` are their marginals. A place's `sameAs` is the link most of its records were placed by, with its origin and producer; `linkProducers` counts the placed records per producer of their own link.
- `proposals` holds proposed locations finer than the primary placement. The geography renderer draws a separate diamond at the proposed place.
- When a graph carries object types, detail records expose `edmType` and `dcTypes`. The Explore exporter publishes the exact per-record memberships in the content-addressed file named by `meta.objectTypes`. All three views use those memberships for typed counts and drill-downs.
- With `--detail-packs`, the base exporter also writes `data/detail-packs/`. The basename in `meta.detailPacks` identifies a content-addressed manifest. Each pack holds complete copies of at most 24 standalone bins and is at most 256 KiB. Large selections use only packs whose members are all requested. Any failed pack is retried through the individual bin files. See the [browser measurements](../knowledge/testing.md#s2-browser-measurements).
- `bins/<id>.json`: `{"bin", "records": [{"id", "title", "provider", "providerName", "url", "kp", "preview", "rights", "rightsUri", "metadataRights", "noDerivatives", "sharedImage", "attribution", "retrieved", "begin", "end", "timeOrigin", "timeField", "timeOriginal", "y", "placement": {"place", "predicate", "origin", "originKey", "statementOrigin", "linkOrigin", "link": {"uri", "origin", "status", "producer"}, "coordinateBridge", "status", "sourceField", "verbatim", "span", "run", "producer", "humanVerified"}, "proposal": {…} | null, "also": [{"place", "name", "origin", "status", "sourceField", "verbatim"}]}]}`. `kp` is `https://kulturpool.at/objekte/<uuid>`; `preview` is the graph's `kp:preview` unchanged: the image rule ([plan.md › Material](../knowledge/plan.md#material)) has one gate, `pipeline/normalise.py`, and the exporter adds none. `rightsUri` and `metadataRights` are the graph's `kp:objectRightsUri` and `kp:metadataRights`; `noDerivatives` is true for a Creative Commons licence with ND; `sharedImage` is the number of records in the graph with the same preview URL when more than one, else null. The exporter refuses a record without `schema:url`, `schema:provider`, `kp:objectRightsUri` or `kp:metadataRights`, and a CC-licensed image without `kp:attribution`.
- Placement: the record is drawn at the place of its `kp:placedBy` statement; a record without it is unplaced; a `kp:placedBy` that is a `kp:currentPlace`, not a place statement, or without coordinates is refused. `placement.origin` is the graph's `kp:placementOrigin`, which stage 7 computes as the weakest along statement, place link and coordinate (data-model.md); the exporter never recomputes it and refuses a placed record without it or with one stronger than its own statement. `statementOrigin` is the origin of the placing statement. The exporter validates that `kp:placementLink` resolves among the place’s `schema:sameAs` entries, comparing GeoNames URIs without a trailing slash. When the statement carries `kp:reconciliationLink`, its URI must match `kp:placementLink` and its origin, status and producer supply `placement.link`. Older records use the matching entity link. `linkOrigin` repeats the resulting link origin. `placement.coordinateBridge` carries the optional rule identifier from the record-local link, or null. The drawer uses the record-local link for the card’s provenance disclosure and shows the coordinate source separately. `originKey` is the record's `o` slot: its origin, or for origin `rule` the graph's `kp:placementRuleKind` as `rule-link` or `rule-text`; the exporter reads the kind and refuses a rule placement without it, dated or not. `timeOriginal` is the date string as the source writes it.

Test inputs: `tests/site/fixtures/graph-stub.jsonl` (Graz Museum, coordinates via GND → Wikidata, frozen in `wikidata-coords.json`; its LLM statements are a string-match stand-in, run `kp:run/stub-string-match`); `data/site/stub-graph/` = that stub plus all other OPEN search documents without place statements (`tests/site/fixtures/make_open_stub.py`). Real input: `data/graph/<sample>` from backend. The exporter refuses a graph that does not meet the record contract (`kp:placementRuleKind`, `kp:objectRightsUri`, `kp:metadataRights`); backend's graphs carry them since fix round 2 (fa2205f), and `site/data` is built from the real S2. `tests/site` runs the exporter on `tests/fixtures/pipeline/graph-sample.jsonl`; the test skips itself only when that sample does not meet the record contract.

## Checks

- First slice (2026-11-30, independent walk-through): all 315 stub records match the harvest in link, title, rights, preview and retrieval date; all 68 LLM verbatims stand at their spans; coordinates equal the frozen Wikidata answer. Fixed from it: a finer LLM proposal hid the institution's place ("Institution names" since 778d26f); a label-rule link to Wikidata looked like an authority link (`sameAsStatus`).
- Design B (2026-11-30): density check within the work profile at 1280 and 360 px for the entry view and an opened mark; on S1 a double count of placed-but-undated records was found and fixed (2ba00ac). Screenshots `data/site/design/app-b-*.png` (stub) and `app-b-s1-*.png` (S1).
- CUBE-02 variants (A cube with time wall, B map and time band, C confirmed or proposed): prototypes removed after the decision, kept in git at commit 46db0a6 (`site/prototype/`), screenshots `data/site/design/{a,b,c}-*.png`, contrast table `data/site/design/contrast.md`, independent web-style review recommended B with C's composition bar and proposal ring.
- Licence and origin round (2026-11-30, independent check on the S2 test harness): export recount exact per origin slot and composition part, default chips, "On the map" = placed − publication places − places from text, drawer source and licence links, "Place only" list. Fixed from it in 0b3e7f4: "Place only" ignored the origin and role filters; undated placements were not validated. Density check within the work profile at 1280 and 360 px for the entry view, `view=without-place&part=place-only` and an opened mark.

## Open points

The current [open decisions](../knowledge/plan.md#open) cover the four-view collection workspace. The questions below refer to the earlier Map, cube and Explore interface. Its [frontend handover](../mission-control/handover/frontend.md) preserves the evidence and commands from that phase.

### Earlier interface feedback

- Place search: a chosen place becomes the chip "Place: Graz" and the map zooms to it; the drawer opens only from a mark. Recommended in the phase 1 plan (D1) and accepted by the orchestrator, not built; the alternative is to zoom and open the drawer without filtering.
- Place status in four words: "On the map" (placed, dated), "Place without year" (placed, undated), "Name only" (place statement without coordinate or placing statement), "Without place". Recommended (D3) and accepted by the orchestrator, not built; the approved three words would call the placed undated records "On the map", although no view draws them there.
- Widening a filter keeps the records without place: switching on an option that is off by default ("Place from text", an off role) leaves them in the total, while narrowing a default-on option or choosing a place drops them (Phase 0 counting rule, a deviation from the literal "differs from default" rule).
- How to show a proposed authority link: most places reach their authority entry through a rule link with status proposal, also under "Authority file"; the page names status per link in the drawer chain but nowhere else.
- Whether "dargestellt" should be on by default for photographs.
- Terms a first-time reader did not understand, to be explained by glossary tooltips: Authority record, Rule-based link, Place from text, LLM suggestion, unverified, Place source (place versus object), Collection, Place role, Natural history, Undated, "somewhere in …", the breadcrumb, "with place / without place", "Space-time cube" (a cube of what), the "i" icon, the faint grey dots (bins outside the filters) and the meaning of ring size.

### Design gaps

- Relations are not built (FR-03, US-08): no relation control, none in the drawer.
- Object type uses institution-supplied EDM classes and original type terms. Its optional index loads on opening the facet or following a typed link. Users can choose a class, an exact source term or objects without a usable source term. Existing exports without the index keep their original filters.
- Explore indexes records without a date or place in per-collection files. Exports without this optional index can still show aggregate group counts.
- A country unit is drawn as a disc at its centroid (UI-REVIEW-01).
- The cube’s vertical time scale remains linear and the histogram compresses earlier dates.
- Screen-density measurements from retired List layouts are historical. Check the current Explore overview and comparison separately at desktop and phone widths.
- No-derivatives and shared images are covered by unit tests only; S2 has neither.
- The Natural Earth base map covers Europe. The size of the full export on a static host remains open for phase 2.
- Space-time cube floors (phase 4) reuse the story card and trust switch of the deleted showcase cube (in git up to f6d29d0, `site/shared/showcube.js`). Lessons from its independent check (2026-11-30): the scrubber's domain follows the axis core, not the first and last year; year labels need the wall nearest the camera or a hover readout, since depth shifts the reading by 5–10 years; spans crossing the axis top name their overflow; the authority step names the record's own authority (GND) before derived links; the legend does not overlay the canvas; the tab order follows the visual order.
- Later in content order: phase 4 (Record page, Trust report, Space-time cube floors, Gesamtbestand), LAB-01, ABGLEICH-01, WebGL for single points at full scale, the categorial and relational views on the plug-in API.

## Operator feedback

- 2026-11-30, “auch heir stären die gränen kreise”. Map and cube now draw groups on one count scale and expose provenance through Filters and record details. Checked on desktop and phone in `2856b49`.
- 2026-11-30, “das ist doch keine infovis.” The collection overview now compares periods across institutions. The paired view shows aligned decade distributions, with unknown dates and places counted separately. Each non-empty period opens its records.

- 2026-11-30, "hier ist zu viel text! deutlich weniger udn viel besse rlösen!" The four source filters also serve as the map key. Each row shows its mark, name and count. The only reading instruction explains marker size. A dark label identifies the selected place. The time distribution and result count are in Filters, and records open below the geographic view.

Feedback of the human operator on this interface; the decisions it led to are in the register (see above). Rule numbers refer to "Messbare Gestaltungsregeln" of the vault yardstick "UI-Praxis für agentisch erzeugte Frontends".

- 2026-11-30, paraphrase via coordinator: "ich will zuerst ein sehr gutes Design und UI haben. Ohne Text. Nur die Strukturen und Farben und Fonts." Rule: none. Status: fixed in 46db0a6 (three text-free variants).
- 2026-11-30, paraphrase via coordinator: "B mit C-Elementen". Rules 39 (representations as a switch of one object) and 42 (each dimension as a linked overview). Status: fixed in 85ef88a.
- 2026-11-30, paraphrase via coordinator: remove the subtitle "Offen lizenzierte Objekte nach Ort und Zeit." and the footer line from the main view; the credits move into an info panel opened from an info icon in the header. Rule: none. Status: fixed in 0b3e7f4 (info button and native dialog).
- 2026-11-30, coordinator's check on S2, approved as the first MVP on real data: the largest mark carried no name; "Vienna" is English; the former “Würfel” tab seemed not to render; "Auf der Karte 1.190" did not match the export. Rule: 7 (labels). Status: names fixed in 0b3e7f4; the cube tab and count were stale cached modules (reproduced only without a reload, both correct after it). The preference for German display names was part of backend’s fix round 2..
- 2026-11-30, paraphrase via coordinator, UI-01 ("Ja, umsetzen"): three layers (header, map with overlaid bar and origin legend, time band) and a start page. Rules: 29 (icons only in tool rows), 38 (composition as disjoint parts). Status: fixed in 59039db.
- 2026-11-30, paraphrase via coordinator, change to UI-01: one collapsible left sidebar "Auswahl" with all filters as facets and live counts instead of the funnel menu; active filters as chips above the map; "Ohne Ort nach Bestand und Zeit" as its own view; the right side only the record drawer; an empty map with hits offers the list. Rule: none. Status: fixed in 59039db; the origin legend lives only in the sidebar (no second legend on the map).
- 2026-11-30, paraphrase via coordinator, FEEDBACK-01 on the start page: "Startseite komplett anders. Die ganze Seite nutzen. Weniger Text. Und dann einen fancy Space-Time-Cube darstellen, der eine sinnvolle Teilsammlung sichtbar macht, rechts und groß und interaktiv. Und eben deutlich besser machen." Addendum: "deutlich innovativer" (hero cube of the Graz Museum, trust switch, story card, time scrubber, holding ribbon). Title of the project: "Found in Space and Time" "(by a team of AI agents)". Rule: none. Status: built, then superseded by FEEDBACK-06 (no demo); the cube code deleted in bc81448.
- 2026-11-30, paraphrase via coordinator, UI-02 ("lass uns das jetzt umsetzen"): one dimension in one place (time only in the band, no composition bar, one filter line, breadcrumb in the map corner, sidebar of categories with Objektart, nur mit Bild, Datierungsgenauigkeit, full-text title search, one band scale, map and cube fill the space). Rule: none. Status: open, with REFACTOR-01 and TILES-01; A2/A3 (no composition bar, total in the chip line, undated in the band) done early as FEEDBACK-03.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-02 on the start page: "Das ist gut." Remove the holding line and bar; entries directly under the text; cube to the bottom; scrubber aligned to the cube; switch on the title line; full time axis; label collision. Rule: 7 (labels). Status: built, then superseded by FEEDBACK-06.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-03 on the main view: "das auch entfernen" (count line and composition bar). Rule: 38 (composition as disjoint parts, now shown by the band). Status: fixed in the start-page commit; the undated parts are named "mit Ort" / "ohne Ort" in the band after the independent check.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-04 on the start cube: "hier eine Karte einbauen. Was heißt blau und was grün?" Legend with counts, axis fitted to the data, colour mode prepared behind the former `?farbe=` parameter. Rule: none. Status: built in the showcase cube, then superseded by FEEDBACK-06; the Graz floor map is no longer needed.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-05 on the cube view: "hier ist die Karte noch nicht passend. Es soll ganz Europa sein." Rule: none. Status: open, decided in plan.md (Europe map); base map cut in fd827d2, drawing in phase 2.
- 2026-11-30, paraphrase via coordinator, FEEDBACK-06: "Demo komplett entfernen." Rule: none. Status: fixed in the start-page commit (minimal start page); the cube code deleted in bc81448.
- 2026-11-30, the human operator in this session, on the time axis, the count line and the base map: "ja arbeite das alles ab". Band and cube on one compressed time scale, the cube's height the band's chosen range (default the dense core, the rest named); one total in the chip line with a tooltip of what the filters hide, part counts only at their place, chips as "−" / "+". Rule: none. Status: count line and chips fixed in bc81448; the time axis is open in phase 1.
- 2026-11-30, the human operator in this session, on the drawer opened from a mark in the cube: "wie kann man das optimieren? wenn man auf ein icon klickt im würfel. mach das deutlich besser im ui!" Head with unit, granularity and count line, cards with thumbnail, origin and status tag, the placement chain in a disclosure, a quiet link row with a licence pill. Rule: none. Status: fixed in bc81448 (screenshots `data/site/design/drawer-before-*` and `drawer-after-*`).
