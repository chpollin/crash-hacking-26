# FRONTEND-01, WALK-01 round 1 (2026-11-30), triage

Site state: commit 8f9d0ef, site/data from real S2. Walkers: curator (tab-8), keyboard 360 px (tab-9), data scientist (pending), REFACTOR-01 audit (pending).

## Bugs (fix in UI-02/REFACTOR-01)

- HIGH Place filter `ort=` matches only the place itself, not places within it (Graz misses Innere Stadt, Jakomini, Lend; 85 vs ~270 for 1880–1910). Fix: filter by the within chain (place or any ancestor = chosen).
- HIGH Header total "N von M" does not follow the place filter (Ort: Graz shows 4.730 while facets sum to 93; with 1880–1910 524 vs 85). The unplaced parts (dateOnly, neither) are added although a place filter excludes them. Fix: with a place filter only placed records count (placeOnly in that place + placeDate).
- HIGH Bestand facet counts ignore the place filter (Albertina 281 under Ort: Graz); after a place change some show no number. Fix: one selection model computes all facet counts under all other filters.
- HIGH Map markers (places, records) are not reachable or openable by keyboard; only pan/zoom. Fix: roving focus over visible marks (Tab into map, arrows/PageUp-Down step marks by size, Enter opens), live region names the mark.
- MEDIUM Opening the "Ortsrolle" group adds a role chip ("entstanden, aufbewahrt, ohne Rolle"); chip names "aufbewahrt" which has no checkbox (role current has 0 records). Opening a group must not change state; chip should list only shown roles.
- MEDIUM Focus drops to body after: entering the map view, choosing a search suggestion, "zurücksetzen". Move focus to the map, the chosen chip or the filter line.
- MEDIUM Search suggestions: Up/Down do not move between them (only Tab).
- MEDIUM Place search sets a filter instead of opening the place; decide: Enter = zoom to place and open its drawer; filter by a separate action (or keep filter but also open).
- MEDIUM Record title in the drawer toggles highlight instead of opening anything; give it a clear action (select and centre) or make it plain text.
- MEDIUM List view: "Ort" column holds record titles at record level; column header must follow (Ort / Datensatz). Table clipped at 360 px in a non-focusable scroll box (make it focusable with a label, or reflow columns).
- MEDIUM Drawer header stays stale ("irgendwo in Graz") after switching the place filter.
- MEDIUM List "Jahre" shows begin only; drawer header range vs card ranges inconsistent; time filter matches by overlap without saying so.
- MEDIUM Every filter checkbox has the accessible name "on"; view buttons without names in the a11y tree; repeated link names "Kulturpool"/"Institution" without record context (add aria-label with title).
- MEDIUM Tooltips cover the tab row (title link, "Auswahl öffnen") and the drawer header ("Schließen (Esc)").
- LOW Bestand counts clipped by the inner scrollbar; map dots outside the grey map square (rim; UI-02 edge markers); start page gap above footer; dialog lacks the repository and arXiv links of the start footer; zoom window not reset by "zurücksetzen"; one 404 = site/data/graz-floor.geojson (remove the probe now that the demo is gone).
- FALSE ALARM "Stub-Daten" badge: hidden (display none, meta.stub false); read_page lists hidden nodes.

## Unclear (explain, glossary tooltips)

Normdatei, Link durch Regel, Ort aus Text, LLM-Vorschlag, ungeprüft, Herkunft des Orts (place vs object), Bestand, Ortsrolle, Naturkunde, o. J., "irgendwo in Graz", the breadcrumb, "Auf der Karte", "mit Ort / ohne Ort", "Würfel" (cube of what), the "i" icon. "Normdatei 0" in Graz although the place is a GND entry (records rest on rule links to it).

## Missing (in UI-02 already)

Object type filter (Foto …), "nur mit Bild", Datierungsgenauigkeit; why/how sure a place is (the drawer says what, not why: add the chain and "Institution nennt X, not used because …").

## Needs a decision (feedback session)

- Defaults hide data (Ort aus Text, LLM off): show "N ausgeblendet" in the total tooltip (decided), anything more?
- "dargestellt" should be on by default for photographs? (role defaults)
- Place search: filter or open?

## REFACTOR-01 audit (fresh context, 2026-11-30), core

- Dead: ~1,250 lines (showcube.js except fitCanvas/FLOOR_*, its CSS app.css 862-1063 and 1117-1135, exporter showcase output and its test, floor HEAD probe app.js:86-94 = the 404). Decision needed: DESIGN keeps showcube for the Würfel view.
- Perf: model.compute 6.7 ms at 601 bins, 235 ms at 30k, 1.3 s at 120k, run per pan frame; vector() ~7x per bin per refresh. cube.js declutter cache never hits (cache keyed on a fresh array, cube.js:250/438) -> O(k^2*60) per draw; 14 getComputedStyle per draw; basemap reprojected per draw; packRecords O(n^2); band/matrix reallocate canvas per draw; drawer rebuilt on every refresh while open (app.js:212).
- State: writes bypass store.set (filterbar, app.js, geo/index.js); store.subscribe has no subscriber.
- API leaks bins (resolveOpen binIds, open({bin}), recordsOf); TILES-01 needs record ids per unit and tiles with r/prov marginals if role and provider facets stay.
- A11y from code: no keyboard open of a cube mark; band handles 12x26 px (<24); matrix role=grid without cells; breadcrumb aria-live re-announces per frame; skip link says "Zur Karte" in every view.
- Steps proposed: (1) golden harness (node, model.compute + geoMarks snapshots for ~10 states, screenshots); (2) delete dead code; (3) invisible perf fixes; (4) shared primitives with >=2 callers (token, fitCanvas, countOf, filterOf, plural, 1-D label placer); (5) close the model seam (no model.bins/binById/recordsOf outside model.js, model.placeTotals, ensure(ids)); (6) all writes via store.set; (7) exporter gzip shards + manifest, running min/max, single validation. Then UI-02 time/rim changes (local: cube.js toY/frameStep, projection.js squash/RIM) and TILES-01 inside model.js/units.js.

## Data scientist walk (tab-7), added

- Confirmed consistent: list totals, facet sums, band o. J., matrix (4,937 = 2,801 + 2,136) reconcile with bins.json in 8 states.
- HIGH (same root as curator H3): place, origin and time filters keep counting records without place in the total (Rabensburg: 4,824 of which 4,637 unplaced; only Link durch Regel: 6,126 vs list 742; 1850–1899: 1,207 vs 545). Rule: a filter on a placed-only dimension (place, origin, role) restricts the total to placed records; time keeps dated unplaced.
- HIGH defaults hide 796 records with no chip and no hint (225 rule-text, 156 Erscheinungsort, 115 place-only, 300 OÖ); "zurücksetzen" returns to the reduced state. Decided fix: total tooltip lists what is hidden; chips "−"/"+" relative to the default.
- MEDIUM chips reversed: showing more creates "Filter entfernen" chips; role chip names "aufbewahrt" (no checkbox, 0 records).
- MEDIUM approximate "~" facet counts change after bin loading (1855: Normdatei ~50 -> 9). The selection model must give exact counts or say "ca." only where a tile has no detail.
- MEDIUM teil=ort carries into Liste (chip and dim band stay; list and total ignore it).
- MEDIUM Wien counted twice: GND Wien rolls into Österreich at Land level; GeoNames "Vienna" (region) is its own unit; place-only list says "Wien", map "Vienna" (backend German names; also a hierarchy question for backend: Vienna region without within?).
- MEDIUM unplaced records not listable, no reason shown (TILES-01 per-record files + kp:dateGap).
- MEDIUM trust point: 505 of 547 places (2,081 records) have sameAsStatus "proposal", also under "Normdatei"; the page never shows it. Decision needed: how to show a proposed authority link (feedback session; ties to origin semantics).
- LOW time axis starts at −1399 for one WIFAR record (meta.years [901, 2023] covers placed only); bin end years past today ("1750–2029"); document scrolls to 1,825 px on band/matrix click; drawer overlaps list header; Enter in place search does not pick; a11y label loses the "0".

## FRONTEND-PLAN-01 (approved by the human operator: "alles, was wir jetzt im Frontend verbessern können, sollen wir auch tun"), replaces the piecemeal order

Each phase: tests/site green, WALK rerun on changed parts, one commit, report with before/after screenshots.
- PHASE 0 correctness: walk HIGHs; one selection model and one count function for every view, sidebar, band, chip line; map places selectable; fix 404. (build round 1 running)
- PHASE 1 structure: one header search with grouped autocomplete (Bestände, Orte, Objekte; counts under selection; choice = chip; ARIA combobox) replacing place search, Bestand list, title search; sidebar = short facets (Herkunft, Objektart, nur mit Bild, Datierungsgenauigkeit, Ortsrolle, Naturkunde); time only in the band (range chip, double-click handle for exact input, "› N früher", one y-scale, hidden origins not drawn, "ohne Ort" half split by dateGap); one filter line (chips, total, origin legend); breadcrumb in the map corner; map/cube fill the space; sidebar to icon rail. Merge Liste + Ohne Ort into ONE view "Bestand": matrix Bestand × Jahrzehnt (all records, cell split mit/ohne Ort, click filters) above a record table (thumbnail, title, collection, original date -> span, place + status auf der Karte / nur Name / kein Ort, origin mark, licence), sortable, groupable.
- PHASE 2 Europe and scale: Natural Earth Europe map (after consent), edge markers, coarse rings, ring cap; tiles for the whole holding (start < ~2 MB, zoom tiles, record details by id bucket, search index), heavy work in a Web Worker.
- PHASE 3 images: IIIF thumbnails sized to need, kp:preview fallback, OpenSeadragon (after consent), manifest link.
- PHASE 4 new views: Datensatz-Seite (own URL; provenance chain, IIIF zoom, relations, original values, JSON-LD download); Trust-Bericht (shares by origin and status, LLM judge estimates labelled, gaps); Würfel with switchable floor (Europa, Bestände as tiles, Objektart × Herkunft; story card and trust switch from showcube.js); Gesamtbestand (WebGL point cloud, columns, funnel record -> place label -> reconciled -> on map). Then LAB-01, ABGLEICH-01 (filter "Ortsstatus: nicht abgeglichen" in Bestand). Later: Ortsseite, Vergleich, Netz.
- CROSS-CUTTING: selection in URL for all views; data version visible (export date, graph version); download of the selection as CSV and JSON-LD with sources and licences; origin legend in every view; glossary tooltips; loading/empty/error states; accessibility (keyboard band/cube/matrix, Bestand table as text alternative, reduced motion, contrast); mobile drawer. UI stays German until decided.
- HOW: per phase a fresh-context planner, disjoint build subagents, WALK subagents (curator, data scientist, keyboard 360 px), fresh-context reviewer of the phase diff. Shared files: check the diff before committing.
- Status axis (orchestrator): hue = kp:placementOrigin; status is separate: drawer chain names status per link ("Vorschlag, ungeprüft"), legend tooltip "Herkunft der Koordinate; bestätigt ist noch nichts", Trust-Bericht reports status shares. placementOrigin authority with a rule link = backend defect, send two ids.

## ROUND-END (human operator via orchestrator)

1. Finish phases 0–3 (each: walk rerun, fresh diff review, one commit, short report to orchestrator). Nothing from phase 4.
2. Curation + refactor round with subagents: fresh review of site/DESIGN.md (one fact one place, answered out, open points current, decisions linked to plan.md) and of site/ code (dead code, duplication, tokens, module boundaries, a11y), behaviour-preserving, tests green, final WALK, one commit.
3. Handover: FRONTEND-01 section in lanes.md (done and verified, open points for feedback session, next steps phase 4 Datensatz-Seite, Trust-Bericht, Würfel-Böden, Gesamtbestand; LAB-01, ABGLEICH-01; how to run). Commit (check shared diff), reply "ready for compact" with the commits.

Done outside phases: fd827d2 Europe basemap (site/make_basemap.py, Natural Earth 1:50m, PD; add source/version/licence to DESIGN.md and info dialog), 3cb8cf2 OpenSeadragon 6.1.1 vendored (site/vendor/openseadragon, BSD-3).
