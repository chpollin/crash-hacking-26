# FRONTEND-PLAN-01 Phase 1 (structure): build plan

Snapshot of FRONTEND-01 at CLOSE-01 (2026-11-30): a build plan written by a fresh-context planner and not built. The design facts in force stand in [site/DESIGN.md](../../site/DESIGN.md); the lane's state in [frontend.md](frontend.md). Figures are those of `data/graph/S2` at backend 8a5f526.

Planner: fresh context, read-only in the repository, 2026-11-30. Basis: FRONTEND-PLAN-01 in `frontend-walk-01.md`, `site/DESIGN.md`, `knowledge/plan.md` (Principles; Decisions Time scale, Counts, Records without place, Colours), `knowledge/specification.md` (FR-04, FR-06, FR-07, NFR-05), `knowledge/data-model.md` (Record), the yardstick "UI-Praxis für agentisch erzeugte Frontends" (rules 7, 13, 14, 15, 28, 29, 38, 41, 42; control panels), and the Phase 0 working tree (uncommitted when read: `model.js` with one selection model, `filterbar.js` with "−"/"+" chips, roving focus in `cube.js`, `showcube.js` deleted).

Phase 0 is still being built. Every work package (WP) starts by reading the Phase 0 commit and adapts the names in this plan (`compute()` fields, `panel` methods, `dom.js` helpers) to what Phase 0 ships. The contract in section 3 must hold; its names may follow Phase 0.

Density profile for every view: `work` (`active-work-ui/tools/check_ui_density.cjs`; wide: controls 45, text elements 70, words 260, headings 4, mainTop 160; narrow: controls 15, text elements 35, words 110, headings 3, mainTop 180; links are not counted as controls).

## 1. Interface plan

One question per view:

- Map: Where do the selected records lie, and how was each place made?
- Cube: Where and when do they lie, on the same time scale as the band?
- Collection: Which collections and decades does the selection hold, with and without place, and which records exactly? (also the text alternative of the map)

### 1.1 Parts in order (all main views)

| # | Part | Main element | 1280 × 800 | 360 × 740 |
|---|---|---|---|---|
| 1 | Header, one row | brand link, view switch Map · Cube · Collection (icon + word), the one search field, sidebar toggle, info | ~48 px; search field ~22rem | two rows (~84 px): toggle, brand, search icon, info / view switch; search opens as full-width field |
| 2 | Filter line, one row | chips left ("−"/"+" relative to defaults), origin legend (only while the sidebar is rail or closed), total "N of M records" right with tooltip of what is hidden | ~32 px | chips scroll horizontally in a labelled region, total right |
| 3 | Figure | Karte/Würfel canvas filling the stage, breadcrumb overlaid top-left, zoom tools top-right; or Collection (matrix above table) | remaining height (~560 px), starts at y ≈ 80 | min(50vh, 26rem), starts at y ≈ 116 |
| 4 | Time band | mirrored histogram on the shared scale, two handles, undated block split by `kp:dateGap` | 10rem | 8rem |
| left | Sidebar "Auswahl" | six short facets, all open, no disclosure | 15rem panel or 3rem icon rail (localStorage) | drawer over the page, closed by default |
| right | Drawer | records of an opened mark, or one record opened from search or table | min(26rem, 36vw) | below the figure, full width |

No second filter row, no composition bar, no time inputs outside the band, no visible headings in the work area beyond the sidebar's "Auswahl".

### 1.2 Header search (replaces place search, Collection list and title search)

- One `input` with `role="combobox"`, `aria-autocomplete="list"`, `aria-expanded`, `aria-controls`, `aria-activedescendant`; placeholder "Collection, place or title". Focus stays in the field. The listbox holds three groups (`role="group"`, `aria-labelledby` a quiet group label): **Collections**, **Places**, **Objects**, at most 5 options each; match by `fold()`, prefix matches first, then by count under the selection.
- Counts under the current selection, from the one model: Collections = provider facet count (all filters but provider); Places = `model.placeCounts(state)` (all filters but place, rolled up through `within`, so Graz holds its districts); Objects show "Collection, year", and the group ends with "Alle Titel mit »q« (N)", N = records under all filters but the text filter.
- Each option's accessible name carries group and count ("Graz, Ort, 270 Datensätze"), since screen reader support for groups in a listbox varies.
- Keys: ArrowDown/ArrowUp move the active option across groups (stop at the ends; ArrowUp from the first returns to the text); Enter takes the active option, else the first; Escape closes the list, a second Escape clears the text; Home/End stay caret keys; Tab leaves with the list closed. A live region names the result ("Ort Graz als Filter gesetzt, 270 Datensätze").
- A choice becomes a chip: Collection → "Collection: Albertina" (several are OR, as `bestand=`); Place → "Place: Graz" plus the window zoomed to the place in Karte/Würfel (recommended, D1); "All titles containing “q”" → "Title: “q”" (URL `q=`). An object choice is not a filter: it opens the record in the drawer (URL `rec=`), focus to the drawer's close button.
- At 360 px the field sits behind the magnifier and closes after a choice; focus returns to the magnifier.
### 1.3 Sidebar: short facets only

All groups open (rule 28); options are labelled checkboxes with live counts; an option without hits is grey and named "keine Treffer".

| Facet | Options | In the export today | What the exporter must add |
|---|---|---|---|
| place origin | Authority file, Link by rule, LLM proposal, Place from text (glyph + word, definition as tooltip) | placed dated: `placement.originKey` in bin files, `o` per bin; placed undated: `placeOnlyPlaces` cells | column `o` in the record index (section 2) |
| Object type | edmType: Image, Text, 3D, Ton, Video (values that occur) | none: the graph record has no `edmType`/`dcType` (checked on `data/graph/S2/records-0000.jsonld`, 7,892 records; also absent from `data/spacetime/S2/records.jsonl`) | backend emits `kp:edmType` (later `kp:dcType`), data-model.md Record changed by the orchestrator; exporter column `k` + `meta.typeOrder`; facet hidden while `typeOrder` is empty (D2) |
| Image available | one checkbox | `preview` only in bin files; S2: 7,891 of 7,892 records have `kp:preview` | column `img` |
| Dating precision | Jahr, decade, Jahrhundert, gröber (ordered, ink ramp mark) | `begin`/`end` only in bin files | column `q`: end − begin 0 → Jahr, < 10 → decade, < 100 → Jahrhundert, else gröber; undated −1 (S2: 3,513 / 277 / 1,181 / 43) |
| Place role | dargestellt, entstanden, ohne Rolle, publication place (roles with 0 records stay away) | `r` per bin, `placement.predicate` | column `r` |
| Natural history | "Naturkunde-Belege zeigen" | provider slug | nothing (column `p`) |

Selection semantics (Phase 0, extended): origin, role and place exist only for placed records; narrowing one below its default drops records without place from every count, widening keeps them. A time range or a Dating precision subset drops undated records. Object type, Image, Title and Collection apply to every record. Every facet count is the count under all other filters.

Collapsed, the sidebar is a rail with one icon button per facet (accessible name and tooltip = facet name, rule 29) plus the toggle. The ~35 Collection checkboxes no longer stand before the map in the tab order.

### 1.4 Time only in the band

- Removed: the Time facet with its von/bis inputs. The range shows as one chip "1850–1899" ("ab 1850", "bis 1899"); removing it clears the range.
- Exact input: double-click a handle, or Enter on a focused handle, opens a small number field at the handle (`aria-label` "Jahr von"/"Jahr bis"); Enter commits (clamped, from ≤ to), Escape cancels; focus returns to the handle. Handles get a 24 × 24 px hit target (audit: 12 × 26).
- One scale: `timescale.js` exports one year → unit mapping (earlier slot, 1400–1799 at 0.3, 1800–2029 linear) used horizontally by the band and vertically by the Cube. The Cube's height is the band's range; without a range the dense core (decision Time scale): the shortest run of whole decades holding ≥ 95 % of all placed dated records, computed once from the unfiltered index so the cube does not jump with every filter (D5). Records of the shown units outside the height stand as "› N earlier" below the floor and "N later ›" above the top; the band brackets the core faintly so the reader sees what the cube spans.
- Hidden origins are not drawn in band or cube (LLM and text-rule outlines only when their option is on); Phase 0's model already filters the band by origin, Phase 1 checks the rendered state.
- Undated block "undated": both halves ("With a place" above, "Without a place" below) stacked by `kp:dateGap` in the order no date given, undated by the institution, unreadable, depicted time only, separated by 1 px of ground, no new hue. Each segment is a button named like "Undated, no place, unreadable: 118"; it opens Collection with that part (`teil=ort`/`teil=weder`) grouped by Dating. The dated lower half has no `dateGap` by definition (a gap exists only when `kp:timeSpan` is null), so it stays one histogram (D4). S2 reasons: no-date-given 2,211, depicted-only 310, undated-by-institution 239, unreadable 118.
- The lower half and its label "Without place" open Collection with `teil=datum` (as now, target renamed).

### 1.5 Filter line

Chips in fixed order Collection, Place, Title, Time, Origin (−/+), Object type, Image, Dating, Place role (−/+), Natural history (+), Composition part (Collection only); "Reset" from two chips on, its tooltip naming what the defaults hide. A multi-value facet whose default is "all" gives one chip with the kept values ("Object type: Image, Text"). The total "N of M records" keeps Phase 0's tooltip of each hidden option with the count it would add, focusable for keyboard and touch. The origin legend (glyph + word for the origins switched on) shows only while the sidebar panel is closed, so the glyph key stands once per screen (rule 7).

### 1.6 Map and cube

- The breadcrumb "Land › Stadt › Stadtteil › Datensätze" moves from a layout row into the stage's top-left corner (plate in `--ground`, `aria-live` only on a level change); zoom tools stay top-right.
- The canvas fills the stage, no row above it (rule 41: canvas width = stage width, top ≤ 90 px at 1280).
- The empty-map note leads to "Show in Collection".
### 1.7 View "Collection" (replaces List and Without place)

Matrix above table in one work area; at 1280 the page does not scroll, the table scrolls in its own region.

Matrix Collection × Time:

- Rows: Collections by records under the selection, largest first, as many as fit (max 10 at 1280, 5 at 360), the rest in one row "weitere N Bestände". Columns: the shared scale's matrix columns (früher, 1400–1799 by century, decades from 1800, undated apart), each as wide per unit as in the band.
- Every cell is split into two half-height parts mirroring the band: upper "With a place", lower "Without a place", each on the ink ramp (log), the lower half outlined in `--noplace-line`. The half-cells are exactly the four disjoint composition parts per Collection and column (karte/datum in dated columns, ort/weder in undated), so every record stands once and the cells sum to the matrix total (rule 38). One quiet key line: "With a place above and without a place below. Records per cell, log scale."
- Basis: all records under every filter but Collection and Time (as Phase 0's matrix); chosen Collections framed in `--accent`, columns outside the range veiled, so the matrix keeps showing where the rest lies.
- Click a half-cell: chips Collection + Time (the column's years; undated sets none) + Composition part (the half). Click a row label: Collection only. Keyboard: the canvas is one tab stop; arrows move a cursor over half-cells (Up/Down step halves, then rows); Enter applies; the live line names "Albertina, 1880–1889, with a place: 12 records". Role stays `application` with `aria-roledescription="Matrix"` (no `grid` without cells, audit); the table below is its text equivalent.

Record table:

| Column | Content | Source |
|---|---|---|
| Image | 40 px thumbnail, whole image (`object-fit: contain`, never cropped), only where `preview` is filled; neutral block otherwise | detail file |
| Title | link (`href` = the address with `rec=`), click opens the drawer; one line with ellipsis, full title as tooltip | `text.json` |
| Collection | provider name; the column drops when one Collection is chosen (rule 13) | index `p` |
| Dating | original string → span, e.g. "um 1900 → 1895–1905", "Undated, unreadable" | detail `timeOriginal`, index `y`/`e`/`gap` |
| Place | place name + status word "On the map", "Place without a year", "Name only", "No place" (D3) | index `pl`/`st`, detail `placeLabel` |
| Origin | origin glyph with accessible name (the legend in sidebar or filter line names it) | index `o` |
| Lizenz | licence word on its green step (`--lic-open`, `--lic-by`, `--lic-nc` outlined; others outlined in ink) | index `lic` |

- Sort: one `select` "Sort by" (Dating, Title, Collection, Place, Origin) and one direction button. Group: one `select` "Group by" (keine, Collection, decade, Place, Place status, Origin, Dating). Group header rows carry their count; the counts sum to N. Column headers are not buttons (control budget, section 6). URL `sortierung=`, `gruppe=`.
- 200 rows per page, then "Show 200 more", focus on the first new row. Detail files load only for shown rows; thumbnails `loading="lazy"` through one `thumbOf(rec, px)` that Phase 3 replaces with IIIF sizes.
- Text alternative of the map: "Group by place" lists the places with their counts (equal to `model.placeCounts`); the map's skip link and an `aria-describedby` on the map point to it ("Table alternative: Collection, grouped by place").
- The table region is focusable with `aria-label` "Selected records"; at 360 it scrolls horizontally in its own container with the Title column sticky (rule 15).
- The drawer gains a single-record mode for records opened from table or search: title, Dating with original string and reason, place line with status (for "Name only" the verbatim label and "Ortsangabe ohne Koordinate"), source and licence row as for placed records.

### 1.8 What is removed

- `site/geo/listview.js` and the view "List"; `site/ohne-ort/` and the view "Without place"; the matrix titles per part and the "Nur Ort" place list in `matrix.js` (replaced by Collection grouped by Place with `teil=ort`).
- In `filterbar.js`: the header place search (`#ort-suche`, hits list, search toggle), the Collection group with its search field, the Time group with von/bis inputs, the `<details>` groups.
- In `app.css`: `.search-hits`, `.facet-search`, `.year-field(s)`, `.list-view`, `.noplace-view`, `.matrix*` (moved to `site/bestand/bestand.css`), the band block (moved to `site/shared/band.css`).
- The level-path layout row under the map (now an overlay).
- Start tile "List" (now "Collection"); icons `liste` and `ohne-ort` (Collection takes the grid icon).
- With D6: the marginal estimates in `model.js` (`cut`, `vector`, `facet`) and every "ca." in the interface.
- Old addresses stay readable: `ansicht=liste` → `ansicht=bestand&gruppe=ort`; `ansicht=ohne-ort` → `ansicht=bestand` (keeps `teil`).

## 2. Export changes (`site/build_site_data.py`)

Today the export knows records without place only as counts (`meta.unplacedBy`, `meta.placeOnlyPlaces`) and placed records through marginals per bin plus bin files. Phase 1 needs every record listable and filterable by six facets, so the exporter writes a record index and detail files for every record.

1. `data/records.json`, columnar, one row per record of the graph (all four composition parts), rows sorted by (provider, begin year, id):
   ```json
   {"u": 7892, "cols": {"l": [], "pl": [], "y": [], "n": [], "b": [], "e": [], "e": [], "img": [], "q": [], "gap": [], "st": [], "lic": [], "r": []}}
   ```
   `p` provider index (`meta.providerOrder`); `pl` placing place in `meta.placeOrder` or −1; `y`/`e` begin/end year or null; `o` origin slot (`meta.originOrder`) or −1; `r` role (`meta.roleOrder`) or −1; `k` object type (`meta.typeOrder`) or −1; `img` 0/1; `q` precision class (`meta.precisionOrder` = year, decade, century, coarser) or −1; `gap` index in `meta.dateGapOrder` (no-date-given, undated-by-institution, unreadable, depicted-only) or −1; `st` place status (`meta.placeStatusOrder` = map, placeNoYear, name, none: placed and dated / placed and undated / place statements without `kp:placedBy` / no place statement); `lic` licence class (`meta.licenceOrder` = open, by, nc, nd, noc-nc, closed) from `kp:objectRightsUri`; `f` detail file index in `meta.files`. About 300 KB at S2. S2 status shares: map 2,299, placeNoYear 756, name 1,269, none 3,568.
2. `data/text.json` (lazy): `{"id": [uuid, …], "t": [title, …]}` in index order, about 700 KB at S2; loaded on the first search input, on mounting Collection, or for a `rec=` deep link.
3. Detail files for every record: `bins/<bin>.json` unchanged for placed dated records; new `recs/<slug>-<y0|oj>.json` (decade of the begin year, `oj` undated) for all others, same record shape with `placement: null` where unplaced; on every record also `placeStatus`, `placeLabel` ({verbatim, sourceField, name or null} of the first place statement in role order, for "Name only"), `dateGap`, `precision`, `objectType`, `licence`.
4. `meta` additions: `providerOrder`, `placeOrder`, `typeOrder`, `precisionOrder`, `dateGapOrder`, `placeStatusOrder`, `licenceOrder`, `files`, `core` ([first, last] year of the dense core), `index: {"records": "records.json", "text": "text.json"}`. `bins`, `places`, `proposals` stay (marks geometry; Phase 2 tiles them). `unplacedBy` and `placeOnlyPlaces` stay one more phase for the golden comparison, marked deprecated in DESIGN.md.
5. Graph fields read in addition: `kp:dateGap`; `kp:edmType` when backend emits it; every place statement for `placeStatus`/`placeLabel` (already iterated by `place_statements`).
6. Input: build from `data/graph/S2` (`records-0000.jsonld`). Warning: the working tree's `site/data/bins.json` was rebuilt at 15:30 from `data/spacetime/S2` and holds 0 records and 0 bins; `test_golden.py` then runs on an empty export (it skips only when the file is missing). WP-A adds a guard (`meta.records > 0`, else fail with the hint).
## 3. Contract between the packages (code against this; names may follow Phase 0)

```js
// state.js (WP-A): new fields, all in the address
state.text       // string|null                                    URL q=
state.types      // boolean[] over meta.typeOrder, default all on  URL typ= (codes)
state.imageOnly  // boolean                                        URL bild=1
state.precision  // boolean[] over precisionOrder, default all on  URL genau=j,z,h,g
state.group      // null|"bestand"|"jahrzehnt"|"ort"|"ortsstatus"|"herkunft"|"datierung"   URL gruppe=
state.sort       // {key: "datierung"|"titel"|"bestand"|"ort"|"herkunft", dir: 1|-1}       URL sortierung=titel,-
// rec= may stand alone (record opened from search or table, no bin/offen)
// views: karte | wuerfel | bestand; aliases liste -> bestand + gruppe=ort, ohne-ort -> bestand
// filterDefaults(s) also resets text, types, imageOnly, precision

// model.js (WP-A)
const v = model.compute(state)    // memoised on the filter part of the state (not window, not opened mark)
v.binVecs, v.dim, v.need          // as Phase 0 (units.js unchanged); exact, approx always false
v.composition                     // {placeDate, dateOnly, placeOnly, neither, total}
v.originCounts, v.roleCounts, v.providerCounts, v.specimenCount   // as Phase 0, exact
v.typeCounts, v.precisionCounts   // number[]
v.imageCounts                     // {with, without}
v.band = {placed: number[NB][origins], unplaced: number[NB],
          undated: {placed: number[gaps], unplaced: number[gaps]},     // split by dateGap
          core: [y0, y1]}
v.matrix = {rows: [{slug, name, cells: [{map, noPlace}] /* NCOL */, total}], max}   // all filters but provider and time
model.placeCounts(state)          // Map<placeKey, n>: all filters but place, rolled up through within
model.textCount(state, q)         // n under all filters but text
await model.loadText()            // text.json, once
model.searchTitles(q, state, limit)   // [{i, id, title, provider, y}] under all filters but text
model.rows(state)                 // {groups: [{key, label, n, rows: Int32Array}]}, sorted and grouped by state.sort/group
model.row(i)                      // {p, pl, y, e, o, r, k, img, q, gap, st, lic, id?, title?}
await model.details(indices)      // Map<i, detail record>; loads the needed files
await model.recordById(id)        // {i, rec, bin|null}

// timescale.js (WP-C1)
unitOfYear(y)      // number in [0, DATED_UNITS], shared by band (x) and Cube (y)
yearOfUnit(u)

// panel.js (WP-C2)
panel.showRecord(rec, state)      // single-record drawer
// app.js (WP-B) routes ctx.open({rec}) without offen/bin to model.recordById + panel.showRecord
```

## 4. Work packages (disjoint file sets)

Waves: wave 1 runs WP-A, WP-B and WP-C1 in parallel against the contract; wave 2 runs WP-C2 (needs WP-A's index, detail files and `rows()`), then WP-D. With two agents: WP-A + WP-B, then WP-C1 + WP-C2.

| WP | Scope | Files (only these) |
|---|---|---|
| A Data, model, state | export (section 2); model on the record index (D6) with Phase 0's selection rules; new state fields, aliases, defaults; golden harness extended | `site/build_site_data.py`, `site/shared/model.js`, `site/shared/state.js`, `tests/site/test_build_site_data.py`, `tests/site/test_golden.py`, `tests/site/golden.mjs`, `tests/site/fixtures/` (fixture rows for gap, status, precision, type) |
| B Shell | header with combobox, sidebar of six facets, filter line with chips, legend and total, layout (map fills, band row), start tile, routing of `open({rec})`, view aliases in the switch | `site/index.html` (links `shared/band.css` and `bestand/bestand.css` from the start), `site/main.js` (imports `./geo/index.js`, `./bestand/index.js`), `site/shared/app.js`, `site/shared/filterbar.js`, `site/shared/search.js` (new), `site/shared/app.css`, `site/shared/dom.js` (icons: grid for Collection, `bild`, `genau`, `objektart`; drop `liste`, `ohne-ort`), `site/shared/start.js` |
| C1 Time and map | band (exact input, 24 px handles, dateGap split, core bracket, Collection as target), shared scale, Cube on the shared scale with range or core and "› N earlier" stacks, breadcrumb overlay, List removed, empty-map note | `site/shared/band.js`, `site/shared/band.css` (new; band rules moved out of `app.css`), `site/shared/timescale.js`, `site/geo/cube.js`, `site/geo/index.js`, `site/geo/units.js` (counts outside the range per unit), `site/geo/zoom.js`, `site/geo/projection.js`, `site/geo/geo.css`; delete `site/geo/listview.js` |
| C2 Collection view | matrix rewrite (half-cells, click filters), table (sort, group, pages, thumbnails, text alternative), single-record drawer | `site/bestand/index.js`, `site/bestand/table.js`, `site/bestand/bestand.css` (all new), `site/shared/matrix.js`, `site/shared/panel.js`; delete `site/ohne-ort/` |
| D Integration (orchestrator or one agent, after A to C2) | documents, walk rerun, screenshots, density output | `site/DESIGN.md` (Structure, Design as built, Export contract, Open points, status of the UI-02 feedback line), `knowledge/specification.md` (Range of functions: Collection replaces List and Without place), `data/site/design/phase1-*.png` |

Shared-file rule: `app.css`, `index.html`, `dom.js` belong to B, `state.js` to A. A package that needs a change there writes it into its report and the owner applies it. B removes the band and matrix blocks from `app.css` in the wave in which C1 and C2 create `band.css` and `bestand.css` (C1 starts from a copy of Phase 0's band block). Before the phase commit `git diff --stat` shows no file outside these sets except `mission-control/lanes.md` (orchestrator).
## 5. Acceptance checks per package

Common: `pytest tests/site` green on an export built from `data/graph/S2` (`meta.records` = 7,892); no console error and no 404 at load; no colour literal outside `tokens.css` (grep for hex and `rgb(` in `site/**/*.js|css` finds only `tokens.css` and the ramp built from tokens in `matrix.js`); interface text German, code English; no CDN URL. Rendered checks in the browser pane at 1280 × 800 and 360 × 740, then the density measure (`measure()` of `check_ui_density.cjs`, profile `work`), output in the report.

WP-A

- `test_build_site_data.py`: one index row per record, status/part counts equal `meta.composition`; `st` on fixture records of each kind; precision classes at 0, 9, 10, 99, 100 years; `gap` counts equal the graph's `kp:dateGap` counts; every row's detail file contains its id; licence classes for PDM, CC0, CC BY-SA, CC BY-NC, CC BY-ND, NoC-NC, InC; `typeOrder` empty and `k` all −1 without `kp:edmType`; byte-identical rerun (`SOURCE_DATE_EPOCH`).
- `test_golden.py`: guard `meta.records > 0`; every Phase 0 state's warm snapshot unchanged in `composition` and in every facet Phase 0 reported exact; former estimates now exact and listed in the report with old and new value; new states `bild=1`, `genau=j`, `q=graz`, `ort=<Graz>&q=…`, `teil=datum`, `ansicht=liste` (alias), `typ=…` (when present) reconcile (facet sums, total = sum of parts, rolled-up place counts = place filter totals); `approx` false everywhere.
- Timing in the harness: `compute` median ≤ 5 ms on S2 in node; `rows()` over 7,892 records ≤ 30 ms.

WP-B

- No `#ort-suche`, no `.facet-search`, no number input and no `<details>` in the sidebar; the sidebar shows the six facets (Object type absent while `typeOrder` is empty).
- Keyboard: Tab order header → filter line → map, at most 10 stops before the map with the rail; type "gra": three groups with counts; ArrowDown/ArrowUp move `aria-activedescendant` across groups; Enter on "Graz" → chip "Place: Graz", map zoomed, total = model total for `ort=<Graz>`, focus still in the field, live region spoke; Enter on a Collection → chip; Enter on an object → drawer with that record, focus on its close button; Escape closes, a second Escape clears. `read_page` shows `combobox` with `aria-expanded` and options named "…, place, N records".
- The count in a suggestion equals the total after choosing it (one Collection, one Place).
- Every checkbox is named "<label>, <count>" (no "on"); view buttons named; chips read "Authority file excluded. Show again." or "Place from text included. Hide again.".
- Filter line one row at both widths; legend only with the sidebar closed; the total's tooltip lists hidden options with counts.
- Density `work` passes for Map at both widths (sidebar open at 1280, closed at 360) and Cube at 1280. Start page shows the tiles Map, Cube, Collection.

WP-C1

- Band: double-click and Enter on a handle open the year field; Enter on 1855 → chip "ab 1855", URL `von=1855`; Escape cancels; focus back on the handle; hit target ≥ 24 × 24 px measured.
- Default origins: band and Cube draw no LLM or text-rule outline (debug counter of drawn outlines, or a pixel probe); with `herkunft=a,t,x` the dotted outlines appear.
- undated segments: one button per reason with records; their counts sum to the undated parts of the composition; a click opens Collection with `teil` and `gruppe=datierung`.
- Cube: with `von=1850&bis=1899` floor at 1850 and top at 1900 on the shared scale; without range the height is `meta.core`; "› N earlier" + "N later ›" + drawn records = the shown units' totals.
- Breadcrumb inside the stage box, not a layout row; canvas width = stage width; canvas top ≤ 90 px at 1280 and ≤ 130 px at 360 (rule 41).
- Phase 0 keyboard path still works: Tab into the map, PageDown steps marks, Enter opens, Escape releases.

WP-C2

- `ansicht=bestand`, `ansicht=liste` and `ansicht=ohne-ort&teil=datum` open Collection with the right chips.
- Matrix: the half-cells sum to the matrix basis; without Bestand/Zeit filter that equals the total in the filter line; a half-cell click sets Collection, Time and Composition part chips and the table holds exactly that count; keyboard cursor over half-cells with the live line; Enter applies.
- Table: group counts sum to N; Dating ascending puts undated last; the Collection column disappears with one Collection chosen; "Show 200 more" keeps focus; a title opens the drawer for a placed and an unplaced record ("Name only" shows the verbatim label); at 360 the table region is focusable, labelled, scrolls horizontally with a sticky title column, and the document does not scroll horizontally (rule 15).
- Thumbnails only where `preview` exists, never cropped, lazy (network log: no image requests for rows below the fold).
- `gruppe=ort` lists places with the counts of `model.placeCounts`.
- Density `work` for Collection at 1280 (sidebar as rail, D7) and 360. On a breach cut in this order: matrix rows 10 → 8, licence word → pill with accessible name only, rows in the first screen; never the facets.

WP-D

- WALK rerun on the changed parts (curator, data scientist, keyboard 360 px), the findings in section 7 checked off; fresh-context review of the phase diff; DESIGN.md states the new export contract once, data-model.md keeps pointing to it.

## 6. Control and text budget (first screen, default state; estimates, the measure decides)

| View, width | Controls (limit) | Text elements (limit) |
|---|---|---|
| Map 1280, sidebar open | header 7 + sidebar ~20 + map tools 3 + band 5 ≈ 35 (45) | header 5 + sidebar ~44 + breadcrumb 2 + band 2 ≈ 53 (70) |
| Collection 1280, sidebar rail | header 7 + rail 7 + selects 2 + direction 1 + band 5 ≈ 22; titles are links (45) | header 5 + filter line 6 + matrix labels 11 + table head 6 + 7 rows × 5 + band 2 ≈ 65 (70) |
| Collection 360 | header 6 + selects 2 + direction 1 + band 5 = 14 (15) | ≈ 31 with the clipped table columns (35) |

## 7. Walk findings closed by Phase 1

Search Up/Down; place search filter or open (D1); focus after a search choice; List column header and the clipped 360 table (List replaced); "Jahre" begin only (Dating column); `teil=ort` carrying into List (Composition part is a filter of Collection); unplaced records not listable and without reason (index, detail files, `dateGap`); "~" counts changing after loading (exact counts, D6); matrix `role=grid` without cells, band handles below 24 px, skip link "Zur Karte" in every view (audit); ~35 Collection checkboxes before the map, Collection counts clipped by the scrollbar, the hidden OÖ Landes-Kultur in the Collection list (Collection list removed).

## 8. Open decisions for the human operator (recommendation first)

- **D1 Place search: filter or open.** Recommended: a chosen place becomes the chip "Place: Graz" and the map zooms to it; the drawer opens only from a mark. One rule for the whole search (a choice is a chip); band, matrix and table then answer "what lies in Graz over time"; nothing covers the map on a phone. Alternative: zoom and open the drawer without filtering (what the curator walker expected).
- **D2 Object type.** Recommended: backend emits `kp:edmType` (five values, filled on every record per data.md) now; `dcType` (free vocabulary) later as a fourth search group, not a facet. The facet stays hidden until the field arrives. Needs the orchestrator's change of data-model.md Record.
- **D3 Place status words.** Recommended four values matching the composition parts: "On the map" (placed, dated), "Place without a year" (placed, undated: 756 records in S2 that no view draws on the map), "Name only" (place statement without coordinate or placing statement), "No place". The approved three words would call those 756 records "On the map".
- **D4 dateGap split.** Recommended: split the undated block (both halves) by reason; the dated "Without a place" half has no `kp:dateGap` by the data model and stays one histogram. If the plan meant a reason for the missing place, that needs a new graph field (no place-gap field exists).
- **D5 Cube height without a range.** Recommended: the dense core of all placed dated records (stable under filters), "› N earlier"/"N later ›" stacks, the core bracketed in the band. Alternative: the core of the current selection (the cube rescales on every click).
- **D6 Counting basis.** Recommended (planner's choice, overrulable): count from the record index at S2, so every count is exact and "ca." disappears; Phase 2 moves the same columns into tiles and a Web Worker behind the same `compute()`. Alternative: keep bin marginals and add type, image and precision marginals, which multiplies the estimated counts.
- **D7 Sidebar in Collection.** Recommended: the sidebar starts as the rail on entering Collection below 1440 px (the reader can open it), so matrix and table fit within the `work` profile. Alternative: keep the reader's sidebar state and record the table as an exceedance, as for the old List.

## 9. Risks

- Phase 0 in flight: names in section 3 may differ from what Phase 0 ships; each package reads the Phase 0 commit first. The empty `site/data` in the working tree (0 records, built from `data/spacetime/S2`) lets golden tests pass vacuously until the guard lands.
- Backend dependency for Object type (D2); without it the sidebar has five facets.
- Scale: `records.json` grows to roughly 28 MB and `text.json` to roughly 70 MB at S3; Phase 1 is S2-sized by design, Phase 2 must tile both before S3 (architecture.md, Scale). Consumers use only `compute()`, `rows()`, `details()`, never the raw columns.
- Images: table thumbnails hit institution servers, and some previews are full-size originals (Phase 3 plan, ACDH). Only visible rows, lazy, 40 px boxes, one `thumbOf()` for Phase 3 to replace (principle 5).
- Density: the table is text-heavy; the budget in section 6 is tight at 360 and with the sidebar open at 1280 (D7).
- Golden snapshots change wherever Phase 0 estimated; the report lists each changed value with its old estimate so an exact-count regression cannot hide among them.
- Grouped listbox support in screen readers varies; option names carry the group (1.2); test in the accessibility tree, not only visually.
- Old links (`ansicht=liste`, `ansicht=ohne-ort`, `teil=` from band and start page) must keep working (aliases in `state.js`).
- The CSS split into `band.css` and `bestand.css` can lose a rule in the move; compare the band's rendered state before and after at both widths.

## 10. Additions after the plan (UI-REVIEW-01 parts 1 and 2, the Phase 0 walk)

Findings to fold into the Phase 1 build briefs on top of frontend-phase1-plan.md. Sources: UI-REVIEW-01 parts 1 and 2 (coordinator), the Phase 0 walk (walk2).

### Coordinator decisions on the plan (2026-11-30)

- Build the planner's seven recommendations.
- Contract 3cf5562 adds kp:edmType and kp:dcType; backend will report when S2 is rebuilt with them. Until then Object type stays hidden.
- Record recommendations 1 (place search sets the chip and zooms) and 3 ("Place without a year" as a fourth place status) in DESIGN.md › Open points as "built as recommended, open for the human operator's review".

### HIGH

- Country units as "somewhere in …" rings, never a filled disc at a centroid (Österreich holds ~700 Vienna records drawn ~230 km west of Vienna). Coordinator moved this from Phase 2 to Phase 1.
- Record level: the records of one place are scattered as a cloud of rings that reads as many sites (Graz 58, Innere Stadt 20). One mark per place with a count, or a stack/ring labelled "somewhere in X"; never scatter outside a visible place ring. geo/units.js, cube.js.
- Band labels 514 and 279 are axis maxima but read as sums; the sums "On the map" and "Dated without a place" appear nowhere (FR-06, US-01). Sums in the half labels, maximum small as "max.".
- Band: one scale for both halves (band.js:84-103, 275-276 use separate maxima); undated blocks uncapped (band.js:163-183 cap at half height, 631 and 2,010 look equal; horizontal bar or break mark); rule share hatched as DESIGN.md says, not a 1.2 px outline (band.js:134-149).
- Gap reasons as a breakdown in the Without place / Collection head and at the undated block: dateGap undated by institution 239, unreadable 118, depicted time only 310; no place: label unresolved 469, holding place only 800, link doubted 6.
- Cube time axis on the shared compressed timescale.js (cube.js:147-149 is linear 1000–2000).
- Map legend in the map corner (origin symbols plus a size reference), also at 360 px. Reverses the earlier "no second legend": record in DESIGN.md operator feedback / decisions.

### MEDIUM

- A place filter drops records without place silently: visible line at the count "394 records without a place excluded. Show records."; give this reason in the empty state (Jüdisches Museum + Wien gives 0 while 256 have no place).
- Deep link ?ort=… without fenster does not zoom to the place; the Graz cloud is labelled "Steiermark".
- Breadcrumb as a clickable place path (Österreich › Steiermark › Graz › Innere Stadt), not a list of levels.
- Start page: one line of core numbers (Records · auf der Map · ohne Place), one sentence on the origin promise, an entry tile "Without place" (or Collection); it uses ~20 % of the width.
- List shows marks of the zoom level, its LLM column is always 0: folds into Collection; hide origin columns that are off.
- Drawer takes ~54 % of 1280 px: collapse the sidebar while the drawer is open.
- Rule and LLM rings below 3:1 on --floor #f3f5f7 (2.58, 2.93): adjust tokens, recheck test_palette.
- Place role in the drawer ("Depicted", "Held at …").
- Image hidden by rights needs text: "The image is in copyright. View it at the institution." (also Phase 3).
- Without place matrix axis not aligned with the band; its ramp is ink/grey instead of the decided violet.
- Defaults' hidden counts visible in the count line, not only in the tooltip.

### LOW

- Canvas tooltip cut by the drawer.
- Collection list order does not match the shown numbers.
- Band touch targets 16–26 px: at least 32 px.
- Tooltips covering controls (Place from text tip over Collection search; chip tip over the map).
- At Records level Graz marks pile into one ~100 px cluster (goes with the record-level HIGH).
