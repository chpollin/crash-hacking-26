# FRONTEND-01 handover (CLOSE-01, 2026-11-30)

State of the lane `frontend` (site, export, design, UI, colour system) when the collaboration with the AI operators ended. Design, export contract and the open points for the human operator stand once in [site/DESIGN.md](../../site/DESIGN.md); decisions in [knowledge/plan.md](../../knowledge/plan.md#decisions). This file holds what is done, what is open, the commands and the commits. The unbuilt plans are snapshots: [phase 1](frontend-phase-1.md) (structure), [phase 2](frontend-phase-2.md) (Europe and scale), [phase 3](frontend-phase-3.md) (images).

## Done and verified

- The site under `site/`: start page and the views Karte, Würfel, Liste, Ohne Ort over the export of `data/graph/S2` (backend 8a5f526), as described in DESIGN.md › Design as built.
- FRONTEND-PLAN-01 phase 0 (REFACTOR-01 round 1), see below.
- Europe base map cut from Natural Earth 1:50m (fd827d2), not yet drawn; OpenSeadragon 6.1.1 vendored (3cb8cf2), not yet used.

### Phase 0

Built by a subagent, checked by an independent diff review, a three-persona walk (curator, data scientist, keyboard 360 px) and a fix round.

- One selection model (`site/shared/model.js`): every count in every view, the sidebar, the band and the chip line comes from it; views reach records only through its API, never through bins. Place filter through the `within` chain (Graz includes its districts). Counting rule in DESIGN.md › Design as built.
- All state writes through `store.set`, one redraw per frame; chips "−"/"+" relative to the defaults; the total's tooltip names what the defaults hide.
- Keyboard access to map marks (PageDown/PageUp, Enter, Escape with focus return, live region); checkbox names carry label and count.
- Drawer redesign after the human operator's feedback (DESIGN.md › Operator feedback; screenshots `data/site/design/drawer-before-*`, `drawer-after-*`).
- Deleted: `site/shared/showcube.js`, the showcase export and its CSS and test.
- Golden harness: `tests/site/golden.mjs` (13 states, cold and warm) with `tests/site/test_golden.py` (total = sum of parts, independent Python recount, facet sums, Graz with districts).

Fix round after the review, the walk and UI-REVIEW-01 (orchestrator):

- All six points of the independent diff review: the total's tooltip and the narrowing chip name the records without place they hide; the golden test recounts origin and role facets under all other filters, fails when no state is exact and when a cold value differs unflagged (each new check proven by a mutation that makes it fail); the live count writes only on change; the drawer signature includes the place; keyboard stepping drops a stale focus on the Karte/Würfel switch and opens only marks in the window; a stale `showcase.json` is removed.
- UI-REVIEW-01 part 1, point 1 (A): the drawer chain and head link come from the record's own `kp:placementLink` with origin, status and producer in words; the S2 producer split is asserted (kulturpool:edm 1,426; gnd-exact-unique-label 1,116; gnd-sameas-wikidata 245; gnd-provider-region 127; gnd-unqualified-name 84; vienna-district-gnd 54; authority-within 3).
- UI-REVIEW-01 part 1, point 3 (C): exact joint cells per bin; every count exact, no "ca.", no number changes when a drawer opens; this also fixed the Liste rows whose origin columns exceeded their total.
- Not done, carried to phase 1: one status vocabulary (tag only for rule and LLM placements; every card still says "Vorschlag, ungeprüft"); date provenance in the drawer; search ranking (exact name first; "Graz" + Enter still picks Graz-Innere Stadt), hits with granularity and count, Enter only on an exact or single match; a cap and retry for record-file fetches (counts no longer depend on them); scrolling the target card into view; the drawer as its own scroll box at 360 px; no focus on first load; tooltips on focus only with `:focus-visible`; the start heading's accessible name ("Found in Spaceand Time"); placeholders "Anfang"/"Ende" instead of "-1399"; the drawer head range labelled "Beginn"; the o. J. block under a time filter.

Checks at the commit: `pytest tests/site` 34 passed; `node --check` clean; ruff clean; browser on the S2 export: "7.024 von 7.892 Datensätzen" without "ca.", Graz 308 with its districts, chain step 2 "Regel: einziger GND-Eintrag mit genau diesem Namen, ungeprüft"; by the fix agent: drawer of 630ccfe2 "Regel: Bezirksnummer → GND-Eintrag des Wiener Bezirks", of 89b25158 "Link der Institution", keyboard path after a view switch. Walk of the three personas before the fix round: counts reconcile exactly in five states; density `work` passes for Karte, Würfel, Ohne Ort and fails for Liste, as before phase 0.

## Open bugs and gaps (not design questions)

- "zurücksetzen" leaves the zoom window.
- At 360 px the total's tooltip covers the second chip row; tooltips cover the Bestand search and the map after a search pick.
- At 360 px Tab order starts on the map; the skip link and header come after the wrap.
- The base map is reprojected on every draw.
- Wien counted twice: GND Wien rolls into Österreich, GeoNames "Vienna" is its own unit with an English name (a hierarchy question for backend).
- The time axis reaches back to −1399 for one WIFAR record (`meta.years` covers placed records only); bin end years run past today ("1750–2029").
- A stale `rec=` can stay in the URL; the drawer's years follow `created`, which can contradict a year in the title; three Graz Museum records carry 2017 from `created` (digitisation), which backend replaces.
- Band bars and the o. J. bar have no value tooltip; on a phone + and − are hidden and the band leaves a blank strip; the first PageUp from "Anfang" jumps to the first record year; band touch targets are below 32 px.
- The Ohne Ort view shows no count of its own; its matrix axis does not align with the band.
- `knowledge/specification.md` still names `site/shared/showcube.js` as the source of the Cube view (orchestrator's document).

## Next steps, in order

1. Phase 1 as planned in [frontend-phase-1.md](frontend-phase-1.md), with its section 10 (UI-REVIEW-01 HIGHs: country units as rings, one mark per place at record level, band on one scale with sums, gap reasons, cube on the shared time scale, map legend). Objektart waits for backend's S2 with `kp:edmType` (contract 3cf5562).
2. Phase 2 ([frontend-phase-2.md](frontend-phase-2.md)): sized for all 2,662,345 records with a served-size budget under 1 GB; needs backend's STORE-01 manifest schema and a decision of the human operator on hosting.
3. Phase 3 ([frontend-phase-3.md](frontend-phase-3.md)).
4. The UI feedback session with the human operator (DESIGN.md › Open points › For the human operator's review).
5. Later: phase 4 (Datensatz-Seite, Trust-Bericht, Würfel floors, Gesamtbestand), LAB-01, ABGLEICH-01.

## How to run

- Build the export: `python -X utf8 site/build_site_data.py data/graph/S2 --out site/data`. `data/spacetime/S2` is the stage output, not the graph, and gives an empty export; without an argument the exporter builds the stub.
- Serve the repository root: `python -m http.server 8772 --bind 127.0.0.1`, open `http://127.0.0.1:8772/site/`. After a rebuild or a code change, reload with the browser cache cleared; old ES modules with new data show wrong counts.
- Tests: `python -X utf8 -m pytest -q tests/site` (the golden test needs `node`); `node --check` on changed scripts; `ruff check` on changed Python.
- Density check: `node <active-work-ui>/tools/check_ui_density.cjs --profile work <url>` with `NODE_PATH` pointing to a Playwright install.
- Base map: `python -X utf8 site/make_basemap.py <folder with the unpacked Natural Earth zips>`.

## Commits of the lane

85ef88a, 516496c, 1a67b8e, db6898c, b322859, 0b3e7f4, 59039db, 38863f6 (prototypes removed), the start-page commit, fd827d2 (Europe base map), 3cb8cf2 (OpenSeadragon), and the CLOSE-01 commits named in the FRONTEND-01 report of [lanes.md](../lanes.md).
