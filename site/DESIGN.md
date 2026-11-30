# Site design: space-time cube

Design document of the cube under `site/`, owned by the frontend operator (lane `FRONTEND-01`; formerly `cube`, lanes `CUBE-01`, `CUBE-02`). It holds the design as built, the colour semantics, the export contract of `site/data/` (only here; `knowledge/data-model.md` points to it), the checks, the open points and the human operator's feedback. The decisions themselves live in the decision register [knowledge/plan.md, Decisions](../knowledge/plan.md#decisions); this document keeps only their consequences for the site.

## Agent briefing

No-build regime: ES modules, plain CSS with cascade layers, prebuilt JSON, vendored fonts (Inter, OFL), no runtime CDN, no API call at runtime. Skill `web-style` and the vault yardstick "UI-Praxis für agentisch erzeugte Frontends" apply. Colour values live only in `site/shared/tokens.css`. Regime trigger: none of the Vite thresholds holds (one page, no npm module graph). Camera, projection and fit are ported from `chpollin/regesta-assertive-edition` (`js/itinerary.js`, `js/map.js`, code MIT).

Run: `python -X utf8 site/build_site_data.py --graph data/graph/<sample>` (or no argument for the stub), then serve the repository root (`python -m http.server 8772 --bind 127.0.0.1`) and open `/site/`. After a rebuild or a code change, reload with the browser cache cleared: the local server lets the browser keep old ES modules, and old modules with new data show wrong counts or no view switch.

## Decisions and their consequences for the site

Source: [knowledge/plan.md, Decisions](../knowledge/plan.md#decisions), and the acceptance of CUBE-02 ("B mit C-Elementen") in `mission-control/lanes.md`.

| Decision | Consequence in the site |
|---|---|
| The map opens on Central Europe | The initial window covers 5–20° E, 45–55.5° N. The flat map counts records outside the window by direction. The cube keeps a compressed rim. Zooming updates the shared `window` parameter. |
| Records without place get their own view | the lower half of the time band, its Undated block (with place / without place) and the provider × decade matrix; never placed at an institution's seat |
| Design B with C's elements | map with time band and matrix (C's composition bar removed by FEEDBACK-03); filled mark = stated or confirmed, hollow ring = unchecked (see Colour semantics) |
| Origin by hue (Colours) | the scheme under Colour semantics, read from `site/shared/tokens.css` |
| Finest place positions a record, also an LLM's | the pipeline names the positioning statement in `kp:placedBy` (stage 7); the exporter only reads it and never chooses; `kp:currentPlace` never places (refused); LLM placements drawn as hollow dashed rings; the drawer shows origin, field, verbatim, span, run and producer, and "Institution names" when the institution names a coarser place |
| Begin year, span as vertical line | `y` = begin year; spans drawn in the Space-time cube view |
| OÖ Landes-Kultur specimens filtered out by default | chip "Show natural history specimens" unpressed; URL `specimens=1` shows them |
| Publication places as their own layer | role `kp:publicationPlace`, fifth entry of `r` (`meta.roleOrder`); chip "Publication place" unpressed by default |
| Relation set ([relations.md › Relation set](../knowledge/relations.md#relation-set)) | relations are not shown in the site yet: no relation control and no relations in the drawer (FR-03 and US-08 open for the site) |
| Origin `rule`, split by `kp:placementRuleKind` (PRINCIPLES-01) | two slots and chips: "Rule-based link" (a rule linked the institution's place label to the authority; solid aqua ring; on by default) and "Place from text" (a rule found the place in free text; dotted aqua ring; off by default); the placement line names the rule |
| Placement origin: the coordinate counts in the chain | no placement is `institution`; no chip Institution (its slot stays in `o`, always 0); the drawer names what the institution delivered as `statementOrigin` and `linkOrigin` |
| LLM proposals off by default (PRINCIPLES-01) | chip "LLM suggestion" unpressed |
| Every point licensed and linked to its source (Material) | drawer line: Kulturpool (id in link and title), Institution, provider, "Metadata CC0", "Rights: <name>" linked to the rights URI; attribution under every CC image; images shown whole, a no-derivatives image never cropped or overlaid; the exporter refuses a record without source or rights |

## Structure (A2, commit 516496c; UI-01)

- `site/shared/`: design tokens and base CSS, time scale, URL state (view, time range, opened mark and record, origin, role and specimen filters, providers, composition part, map window), selection and counting over the export, the shell (`app.js`), the start page (`start.js`), the "Filters" sidebar with chips and place search (`filterbar.js`), time band, matrix, drawer, DOM helpers with inline SVG icons and one tooltip mechanism (`data-tip`, opened by hover, keyboard focus and tap), and the view registry `views.js`. A view registers itself with `registerView({id, label, mount(container, ctx), unmount(), update(state, v), resolveOpen?, zoomToPlace?, focusTarget?})`; `ctx` gives the model, the state store (`state` and `set`, the only write, which redraws once per frame), `open(...)` for the drawer, `show(id)` to switch views and `refresh()`. The API is documented at the top of `views.js`. `model.js` is the one selection model: every count in every view, the sidebar, the band and the chip line comes from it (`compute`, `filterOf`), and views reach records only through `ensure`, `records`, `findRecord`, `binSpan`, `placeTotals` and `placeDecades`, never through bins.
- `site/geo/`: projection, the canvas figure shared by Map and Space-time cube, the List table, the inset, semantic zoom (`zoom.js`, `units.js`), map controls and the empty-map note.
- `site/assets/basemap.json`: Europe base map (window lon −25 to 60, lat 34 to 72), cut by `site/make_basemap.py` from Natural Earth 1:50m coastline (4.1.0), rivers and lake centerlines (5.0.0) and admin 0 land boundaries (5.1.0), public domain, credited in the info dialog. `site/vendor/openseadragon/`: OpenSeadragon 6.1.1 (BSD-3, `LICENSE.txt`, `SOURCE.txt`) for IIIF deep zoom.
- `site/without-place/`: the view "Without place" (provider × decade matrix of the records without place and the "Place only" place list), registered through `views.js` like any further view.
- `site/main.js` imports the views and starts the shell; further views (`site/categorial/`, `site/relational/`, the LLM Lab) register the same way without touching `site/geo/`.

## Design as built (CUBE-01 and UI-01)

- Start page (the bare address `/site/`): title "Found in Space / and Time" with "(by a team of AI agents)", one line, and the entries Map / Space-time cube / List as tiles with small sketches drawn from `bins.json`. No demo cube of a single collection (decision No demo, plan.md). Below the first screen: Kulturpool (metadata CC0), all holding institutions, the DHinfra.at acknowledgement, the paper citation and a link to `knowledge/`. Any address with `view=` opens the main view directly.
- Main view in three layers: header; map with one line above it (active chips left, "N of M records" right); time band below. The right side is only the record drawer, shown when a mark is open.
- Header: title "Found in Space and Time" (links to the start page; also the `<title>` of every view), the stub tag while `meta.stub` is true, the view switch Map | Space-time cube | List | Without place as icon and short label (List is the text equivalent: a table of the shown marks), place search (a field on wide screens, behind a magnifier on a phone), and the info button with the credits dialog (Kulturpool, institutions, DHinfra.at). No subtitle, no footer.
- Sidebar "Filters" on the left, collapsible to an icon rail (state in localStorage), a drawer on a phone: Place source (open; mark icon, word, live count, the definition as tooltip; Authority record and Rule-based link on, LLM suggestion and Place from text off; no Institution option), Collection (searchable checkbox list with counts), Time (from–to inputs synced both ways with the band), Place role and Natural history (collapsed). Options with no hits are grey and named as such for screen readers. Active filters stand as removable chips above the map, relative to the defaults: "−" for a default-on option switched off, "+" for a default-off option switched on; removing a chip restores that option's default; "Reset" from two chips on. Counting rule: a filter that narrows a placed-only dimension (a place chosen, including the places within it; a default-on origin or role switched off) restricts the total to placed records; time keeps the dated records without place. The total "N of M" carries a tooltip naming what the defaults hide.
- No composition bar (FEEDBACK-03): the band's halves separate records on the map from records without place, and its "Undated" block holds the undated ones, named "with place" and "without place" with their counts and clickable into the Without place view (`part=place-only`, `part=neither`); the band's lower half and its label "Without place" open it with `part=date-only`.
- Map: one floor surface, Central Europe inset when zoomed in; +, − and home as icon buttons in the top right corner (home only on a phone); the zoom level as a breadcrumb ("Country › City …"). An empty map with hits shows the count of records without place and offers to show them by collection and time and switches to Without place.
- The flat Map clips basemap geometry to the current window. It omits geographic marks whose display unit lies outside that window and reports their filtered record counts by compass direction. Each excluded placement contributes to one direction, including diagonal sectors. Proposal rings contribute no records to those counts. The Space-time cube uses a compressed rim to show places outside its floor window.
- The flat Map draws a single mark per display unit across the selected years. Selecting a mark opens the drawer, outlines the mark and shows its place name and record count. A caption below the map carries that text when it cannot fit beside the mark. The drawer’s “Zoom to this place” control centres and zooms to the selected place.
- Time band: mirrored histogram on one piecewise scale (before 1400 one slot, 1400–1800 compressed, 1800 on linear), records on the map above, without place below, each half with its own maximum; brushing with two handles whose years show as tooltips; "Undated" a slim bar with its count.
- Drawer for an opened mark: head with the place name linked to its authority record, a granularity tag and icon buttons (zoom to, close); below it are the record count, years, places and provider. Cards: thumbnail left (neutral block without preview), title clamped to three lines, years (the original string only where it says more), the record’s place and origin, with the applicable status such as "Proposed link" or "Human-verified", a closed disclosure "How was this place determined?" with the chain field and value → the record's own link with its producer in words ("Institution link" for `kulturpool:edm`; for rules e.g. "Rule: unique GND entry with this exact name", "Rule: district number matched to the Vienna district's GND entry", "via Wikidata, which links to this entry", "from the authority file's place hierarchy"; an unknown producer by its id) and its status → coordinate and source, then "Institution names" and any LLM proposal; a quiet link row Kulturpool, Institution and a licence pill ("Object rights, metadata CC0"). Selecting a card highlights the record and centres its place. Map marks are reachable by keyboard. Page Down and Page Up step through them by size, a live region names each, Enter opens the mark, and Escape returns focus to the scene. A cube cell opens only the bins for its display unit and decade. The selection URL stores the first year of the decade in `decade`. If some record files fail, the drawer keeps the loaded cards and labels their count as loaded. A separate message distinguishes partial and complete failures and offers Retry. An empty result is shown when every requested file loaded and no records matched.
- Without place view: the provider × decade matrix of the chosen part (single-hue log scale, undated column apart; read-only, filtering is the sidebar's) and, for "Place only", the places of the placed but undated records, largest first.

## Colour semantics (cube, figures, slides)

Decided by the human operator ([plan.md › Decisions, Colours](../knowledge/plan.md#decisions), 2026-11-30); supersedes the grey scheme of FIGURES-02. One system for the cube, the knowledge figures (`analysis/figures.py`) and slides; every consumer reads the colours from `site/shared/tokens.css` by token name and adds none of its own. A renamed token is announced to backend, whose figures read it.

| Meaning | Token (light) | Token (dark ground) | Area (bars, figures) | Point mark (cube) |
|---|---|---|---|---|
| Institution | `--inst` = `--ink` #1d232b | `--dark-inst` #e6e9ed | fill | filled disc |
| Authority record (authority) | `--auth` #2a78d6 | `--dark-auth` #4d8fe0 | fill | filled disc with ring |
| Rule | `--rule` #1baf7a | `--dark-rule` #3fd39b | 45° hatching | solid ring (Rule-based link), dotted ring (Place from text) |
| LLM | `--llm` #eb6834 | `--dark-llm` #f2804f | fill; proposal as dashed outline | hollow dashed ring, filled once confirmed |
| without place | `--noplace-fill` with `--noplace-line` outline | `--dark-noplace-line` | fill with outline | outlined block |

The legend groups the encodings for institution, authority, rule, LLM and records without place. The knowledge figures label those categories Institution, Authority, Rule, LLM and No place.
- A mark holding several origins is a disc of sectors clockwise from the top (institution, authority, confirmed LLM), with the authority ring and the unchecked rings around it; the band stacks institution below authority.
- Licence classes are steps of one green: `--lic-open` #1e6b3c (OPEN), `--lic-by` #3e9a5f (CC BY with BY-SA), `--lic-nc` #8fca9f (CC BY-NC with BY-NC-SA, below 3:1, so always outlined).
- Quantities and ordered classes (counts, granularity, date precision) use the ink ramp `--heat-min` to `--heat-max`: darker means more, finer or more precise. Time and collections carry no hue.
- `--accent` marks the selection only and never encodes data. Text is `--ink` or `--muted`, never below 11 px at slide size.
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
| Country and region | > 6° | country or region of the chain | density: a translucent filled disc per unit, area = count, origin share as in every mark |
| City | 1.2° – 6° | settlement | Map: one disc per city; Space-time cube: a column of decade discs over the city |
| District | 0.12° – 1.2° | district (Vienna districts, Graz districts) | one mark per district |
| Street and building | < 0.12° | street, building, address | one mark per street or building |
| Record | any level once the window shows at most 300 records | Map groups records by display unit. The cube draws individual loaded records inside the window. | The Map retains one mark per display unit. The cube uses a small mark per loaded record and can show a preview thumbnail where rights allow. Bins with unavailable files stay aggregated. |

Rules:

- Display unit of a record at a level: walk its place and then `within` from fine to coarse, and take the first place that is as coarse as the level or coarser. Where the record's own place is already coarser than the level (only "Wien" at the District level), the record stays at its own place as a hollow ring meaning "somewhere in Wien", never moved to a district or street. Where the chain ends finer than the level (a street without `within`), the coarsest known place of the chain is used.
- Origin and proposal encoding stay the same at every level; the ring for "somewhere in" is solid and grey, distinct from the dashed LLM ring and the dotted rule ring.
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
- `proposals` holds LLM statements finer than the placing statement, drawn as hollow rings at their place.
- `bins/<id>.json`: `{"bin", "records": [{"id", "title", "provider", "providerName", "url", "kp", "preview", "rights", "rightsUri", "metadataRights", "noDerivatives", "sharedImage", "attribution", "retrieved", "begin", "end", "timeOrigin", "timeField", "timeOriginal", "y", "placement": {"place", "predicate", "origin", "originKey", "statementOrigin", "linkOrigin", "link": {"uri", "origin", "status", "producer"}, "coordinateBridge", "status", "sourceField", "verbatim", "span", "run", "producer", "humanVerified"}, "proposal": {…} | null, "also": [{"place", "name", "origin", "status", "sourceField", "verbatim"}]}]}`. `kp` is `https://kulturpool.at/objekte/<uuid>`; `preview` is the graph's `kp:preview` unchanged: the image rule ([plan.md › Material](../knowledge/plan.md#material)) has one gate, `pipeline/normalise.py`, and the exporter adds none. `rightsUri` and `metadataRights` are the graph's `kp:objectRightsUri` and `kp:metadataRights`; `noDerivatives` is true for a Creative Commons licence with ND; `sharedImage` is the number of records in the graph with the same preview URL when more than one, else null. The exporter refuses a record without `schema:url`, `schema:provider`, `kp:objectRightsUri` or `kp:metadataRights`, and a CC-licensed image without `kp:attribution`.
- Placement: the record is drawn at the place of its `kp:placedBy` statement; a record without it is unplaced; a `kp:placedBy` that is a `kp:currentPlace`, not a place statement, or without coordinates is refused. `placement.origin` is the graph's `kp:placementOrigin`, which stage 7 computes as the weakest along statement, place link and coordinate (data-model.md); the exporter never recomputes it and refuses a placed record without it or with one stronger than its own statement. `statementOrigin` is the origin of the placing statement. The exporter validates that `kp:placementLink` resolves among the place’s `schema:sameAs` entries, comparing GeoNames URIs without a trailing slash. When the statement carries `kp:reconciliationLink`, its URI must match `kp:placementLink` and its origin, status and producer supply `placement.link`. Older records use the matching entity link. `linkOrigin` repeats the resulting link origin. `placement.coordinateBridge` carries the optional rule identifier from the record-local link, or null. The drawer uses the record-local link for the card’s provenance disclosure and shows the coordinate source separately. `originKey` is the record's `o` slot: its origin, or for origin `rule` the graph's `kp:placementRuleKind` as `rule-link` or `rule-text`; the exporter reads the kind and refuses a rule placement without it, dated or not. `timeOriginal` is the date string as the source writes it.

Test inputs: `tests/site/fixtures/graph-stub.jsonl` (Graz Museum, coordinates via GND → Wikidata, frozen in `wikidata-coords.json`; its LLM statements are a string-match stand-in, run `kp:run/stub-string-match`); `data/site/stub-graph/` = that stub plus all other OPEN search documents without place statements (`tests/site/fixtures/make_open_stub.py`). Real input: `data/graph/<sample>` from backend. The exporter refuses a graph that does not meet the record contract (`kp:placementRuleKind`, `kp:objectRightsUri`, `kp:metadataRights`); backend's graphs carry them since fix round 2 (fa2205f), and `site/data` is built from the real S2. `tests/site` runs the exporter on `tests/fixtures/pipeline/graph-sample.jsonl`; the test skips itself only when that sample does not meet the record contract.

## Checks

- First slice (2026-11-30, independent walk-through): all 315 stub records match the harvest in link, title, rights, preview and retrieval date; all 68 LLM verbatims stand at their spans; coordinates equal the frozen Wikidata answer. Fixed from it: a finer LLM proposal hid the institution's place ("Institution names" since 778d26f); a label-rule link to Wikidata looked like an authority link (`sameAsStatus`).
- Design B (2026-11-30): density check within the work profile at 1280 and 360 px for the entry view and an opened mark; on S1 a double count of placed-but-undated records was found and fixed (2ba00ac). Screenshots `data/site/design/app-b-*.png` (stub) and `app-b-s1-*.png` (S1).
- CUBE-02 variants (A cube with time wall, B map and time band, C confirmed or proposed): prototypes removed after the decision, kept in git at commit 46db0a6 (`site/prototype/`), screenshots `data/site/design/{a,b,c}-*.png`, contrast table `data/site/design/contrast.md`, independent web-style review recommended B with C's composition bar and proposal ring.
- Licence and origin round (2026-11-30, independent check on the S2 test harness): export recount exact per origin slot and composition part, default chips, "On the map" = placed − publication places − places from text, drawer source and licence links, "Place only" list. Fixed from it in 0b3e7f4: "Place only" ignored the origin and role filters; undated placements were not validated. Density check within the work profile at 1280 and 360 px for the entry view, `view=without-place&part=place-only` and an opened mark.

## Open points

The plans for phases 1 to 3 are snapshots in [mission-control/handover/](../mission-control/handover/frontend.md); the lane's state, open bugs and commands are in [handover/frontend.md](../mission-control/handover/frontend.md).

### For the human operator's review (feedback session)

- Place search: a chosen place becomes the chip "Place: Graz" and the map zooms to it; the drawer opens only from a mark. Recommended in the phase 1 plan (D1) and accepted by the orchestrator, not built; the alternative is to zoom and open the drawer without filtering.
- Place status in four words: "On the map" (placed, dated), "Place without year" (placed, undated), "Name only" (place statement without coordinate or placing statement), "Without place". Recommended (D3) and accepted by the orchestrator, not built; the approved three words would call the placed undated records "On the map", although no view draws them there.
- Widening a filter keeps the records without place: switching on an option that is off by default ("Place from text", an off role) leaves them in the total, while narrowing a default-on option or choosing a place drops them (Phase 0 counting rule, a deviation from the literal "differs from default" rule).
- How to show a proposed authority link: most places reach their authority entry through a rule link with status proposal, also under "Authority file"; the page names status per link in the drawer chain but nowhere else.
- Whether "dargestellt" should be on by default for photographs.
- The map legend in the map corner (origin symbols and a size reference, also at 360 px), proposed by UI-REVIEW-01; it reverses the decision of UI-01 that the origin legend lives only in the sidebar.
- Terms a first-time reader did not understand, to be explained by glossary tooltips: Authority record, Rule-based link, Place from text, LLM suggestion, unverified, Place source (place versus object), Collection, Place role, Natural history, Undated, "somewhere in …", the breadcrumb, "with place / without place", "Space-time cube" (a cube of what), the "i" icon, the faint grey dots (bins outside the filters) and the meaning of ring size.

### Design gaps

- Relations are not built (FR-03, US-08): no relation control, none in the drawer.
- Objektart has no field yet: contract 3cf5562 adds `kp:edmType` and `kp:dcType`; the facet stays hidden until backend's rebuilt S2 carries them.
- Records without place are exported as counts only and cannot be listed one by one; the phase 1 plan adds a record index and detail files for every record.
- A country unit is drawn as a disc at its centroid (UI-REVIEW-01).
- The band uses a separate maximum per half and caps the Undated blocks at half height; its labels are maxima that read as sums; the cube's time axis is linear while the band is compressed (phase 1).
- The list view exceeds the text-element and control limits of the density check; the view Collection of phase 1 replaces it. The start page exceeds the text-element limit of the page profile at 360 px and passes the work profile.
- No-derivatives and shared images are covered by unit tests only; S2 has neither.
- The Natural Earth base map covers Europe. The size of the full export on a static host remains open for phase 2.
- Space-time cube floors (phase 4) reuse the story card and trust switch of the deleted showcase cube (in git up to f6d29d0, `site/shared/showcube.js`). Lessons from its independent check (2026-11-30): the scrubber's domain follows the axis core, not the first and last year; year labels need the wall nearest the camera or a hover readout, since depth shifts the reading by 5–10 years; spans crossing the axis top name their overflow; the authority step names the record's own authority (GND) before derived links; the legend does not overlay the canvas; the tab order follows the visual order.
- Later in content order: phase 4 (Record page, Trust report, Space-time cube floors, Gesamtbestand), LAB-01, ABGLEICH-01, WebGL for single points at full scale, the categorial and relational views on the plug-in API.

## Operator feedback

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
