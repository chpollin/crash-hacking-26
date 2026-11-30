---
title: Cube reference
project:
  name: crash-hacking-26 (Found in Space and Time)
  repository: https://github.com/chpollin/crash-hacking-26
status: draft
language: en
created: 2026-11-30
updated: 2026-11-30
generated-with: Claude Code (Opus 5.5), regesta operator, condensed by the research coordinator
method:
  name: Promptotyping
  url: https://dhcraft.org/Promptotyping/
template:
  name: Architecture template
  version: 0.4
  url: https://dhcraft.org/Promptotyping/templates/architecture.md
related: [architecture, data-model, specification, plan]
---

# Cube reference: the regesta-assertive-edition space-time cube

The human operator's space-time cube in `chpollin/regesta-assertive-edition` is the reference for this project's cube. This document records what this project adopts, adapts or replaces from it, and where the regesta approach stops scaling, measured on synthetic data. Claims about the regesta code refer to commit `0e9e2cfcb537f5112528308fb073bd6b021545a9` (2026-11-21); the code is MIT licensed (`reference/cube/LICENSE-regesta.txt`). The measurements are reproducible with the scripts in [`reference/cube/`](../reference/cube/README.md). The detailed walk-through of the regesta modules (projection, camera, rendering loop, picking, filters, design system, accessibility, build), on which the decisions below rest, was condensed out of this document; it stands in git history at commit `3274c31`. General knowledge about SVG, Canvas 2D and WebGL at scale and about measuring frame intervals fairly lives in the human operator's vault atom "Grafikrendering großer Datenmengen im Browser".

The regesta cube draws 1,837 placed regesta at 270 places and was accepted by the human operator on 2026-11-18 (regesta `knowledge/ui-feedback.md`). Its design choices therefore have the human operator's approval at about 1,800 points; the question here is which of them survive a scale two to three orders of magnitude larger.

## What the regesta cube is

- Native ES modules and plain CSS without framework, build step or runtime dependency; Python scripts build prebuilt JSON beside it; local fonts.
- `js/itinerary.js` (`createCube`) is the cube: hand-written SVG with one `<circle>` per point, an orthographic camera with three snapping views (cube, map and time, labelled “Würfel”, “Karte” and “Zeit” in the reference application), picking, tooltip and the relations of an opened regest. It receives data and all application behaviour as options, which made the port without the rest of the regesta application possible.
- `js/map.js` (`mapProjection`) fits the floor to the median of the data with a tanh-compressed rim, so outliers stay visible at the edge.
- `js/filters.js`, `js/selection.js` and `js/url.js` hold the facets in the query string with `replaceState` and evaluate them per row (`passes`).
- The client holds every regest and, on first need, every text in memory. This project's cube instead reads build-time bins with records fetched on demand (`site/DESIGN.md`, Export contract), which bounds what the client draws by occupied place-time cells instead of records. This difference decides most rows of the table below.

## Measured limits

The scripts generate a synthetic holding with a fixed seed (Zipf-like place popularity in Central Europe, a small share of places outside the window, years skewed towards the present) and time the regesta code paths (`regesta-core.mjs`, a copy of `mapProjection` and the camera code) against cheaper alternatives. The synthetic data are no Kulturpool data. The sizes are 223,000 points, somewhat above the placed and dated share of the OPEN records ([data.md](data.md)), and 770,000 points, the size of the OPEN holding. The full material of every Kulturpool record (about 2.66 million records, [data.md](data.md)) has not been measured.

Conditions common to all runs of 2026-11-30: one laptop (Intel Core Ultra 9 185H, Intel Arc integrated graphics through Direct3D 11), Node 22.14, Chromium of the desktop app and Chrome 158; uniform 3-pixel points with the camera as one uniform, without colour by origin, size by count, text layer or picking. Results are in `reference/cube/results/`.

| Run | Condition | What it can show | Result file |
|---|---|---|---|
| Node CPU paths | median of nine runs | CPU cost per frame or per pointer event | `node-2026-11-30.json` |
| Hidden browser pane | `requestAnimationFrame` throttled, no frame intervals | JavaScript time per frame only | `browser-2026-11-30.json` |
| Visible window, battery | power state capped every renderer at 30 fps | "at least 30 fps", nothing above | `browser-2026-11-30-visible.json` |
| Visible window, mains | display refresh of 8.3 ms (about 120 Hz) bounds the interval; from 100,000 points on Chrome judged the window hidden and the cells are invalid | uncapped intervals up to 50,000 points | `browser-2026-11-30-mains.json` |
| WebGL at full scale, mains | 240 frames per size; Chrome's occlusion detection switched off (`--disable-features=CalculateNativeWinOcclusion --disable-backgrounding-occluded-windows --disable-renderer-backgrounding`), so the page renders whether or not Chrome judges the window covered | uncapped WebGL intervals at 223,000 and 770,000 points | `browser-2026-11-30-webgl-fullscale.json` |

Frame interval while the camera turns, median of 60 frames in ms, with JavaScript time per frame in brackets. Mains power where valid; battery values (capped at 33.3 ms) where the mains cell is invalid.

| Points | SVG, regesta | Canvas `fillRect` | Canvas `arc` | WebGL `POINTS` |
|---|---|---|---|---|
| 2,000 | 16.5 (9.4) | 8.3 (0.6) | 16.8 (3.1) | 8.3 (0.1) |
| 10,000 | 49.7 (31.8) | 8.4 (2.2) | 16.7 (3.2) | 8.3 (0.0) |
| 50,000 | 319.1 (210.3) | 50.1 (13.8) | 125.1 (19.7) | 8.3 (0.0) |
| 223,000, battery | not run | 183.0 (184.0) | 720.8 (75.8) | 33.3, capped (0.1) |
| 770,000, battery | not run | 641.7 (648.7) | not run | 33.3, capped (0.2) |
| 223,000, WebGL run | not run | not run | not run | 8.3, p95 8.6 (below 0.1) |
| 770,000, WebGL run | not run | not run | not run | 8.3, p95 8.6 (0.1) |

CPU paths in Node at 223,000 and 770,000 points, median in ms.

| Path | 223,000 | 770,000 |
|---|---|---|
| Floor projection per frame, regesta (`mapX`, `mapZ` → `unitXZ`, twice per point) | 181 | 698 |
| Same with floor coordinates precomputed in typed arrays | 2.33 | 7.79 |
| `nearest`, regesta, per pointer event | 6.94 | 24.1 |
| Screen grid, build per frame / query | 7.21 / 0.019 | 23.3 / 0.085 |
| Same-place lookup, linear `relate` / place index | 4.63 / 0.0001 | 34.3 / 0.0002 |
| `mapProjection` setup (median sort) | 914 | 3,400 |

The typed projection agrees with the regesta projection to within 0.0001 px, and grid, typed scan and place index return the same results as the regesta functions in every sampled query.

Readings, each within the conditions above:

- SVG with one element per record ends at a few thousand records (about 60 fps at 2,000 points, about 20 fps at 10,000).
- Canvas 2D stays within the frame budget up to roughly 10,000 to 20,000 marks, which covers build-time bins, and reaches about 5 fps at 223,000 points.
- WebGL drew every point at the full display rate of this laptop, about 120 fps, for 223,000 and for 770,000 points on mains power, with the 95th percentile at 8.6 ms and at most 0.1 ms of JavaScript per frame; on battery it held the 30 fps cap at both sizes. Two earlier runs per size gave the same values.
- Picking with a linear scan costs several to over 20 ms per pointer event at these sizes; a screen grid rebuilt once per drawn frame, or a GPU id buffer, makes it independent of the number of points.
- Precomputed per-place floor coordinates cut the CPU work of a frame by about two orders of magnitude; a fixed floor window removes the median sort at load.
- `Math.min(...array)` and `Math.max(...array)` throw `RangeError` on Node 22.14 from roughly 125,000 to 130,000 elements, so `createCube` and `createFilters` fail outright at the placed share of this holding.
- Not established: the cost of real marks (colour, size, text), picking at full scale, any other machine, and the full material.

The decision taken from these readings is recorded in [architecture.md](architecture.md#scale).

## Adopt, adapt, replace

| Element (regesta source) | Decision | Reason and target |
|---|---|---|
| Orthographic camera `raw`, `projector`, `fitHeight`, `CAMERAS`, eased `snapTo` with reduced motion (`js/itinerary.js`) | Adopt | Cheap, approved by the human operator, ported in `site/geo/cube.js` |
| Floor projection `mapProjection` (`js/map.js`) | Adapt | A floor fitted to the data median moves with the data. A fixed window with a per-axis tanh rim keeps it stable and rectangular (`site/geo/projection.js`, `site/DESIGN.md`). Floor coordinates once per place, never per frame |
| One SVG circle per point, `update` rewriting every element (`build`, `update`) | Replace | Measured limits. Canvas 2D for aggregates, WebGL only for single points at full scale |
| Base map and frames rebuilt as DOM on every update | Replace | Draw once into a cached layer per camera state, or on canvas without allocation |
| Double floor projection per point (`mapX`, `mapZ` → `unitXZ`) | Replace | Per-place floor x and z in typed arrays at load; per frame only the camera transform |
| Linear `nearest` with `isOn` per point per pointer event | Replace | A screen grid rebuilt once per drawn frame, pointer handling coalesced to one per animation frame; on WebGL an id buffer as alternative |
| Pointer without dwell and grace | Replace | The 90 ms dwell and 220 ms grace that regesta `design.md` prescribes but its cube lacks (`DWELL_MS`, `GRACE_MS` in the port) |
| Depth computed but unused | Adapt | Sort marks back to front and fade by depth in the oblique view, as regesta `design.md` intends |
| `relate` linear same-place scan and array-neighbour steps | Adapt | A place-to-records index built once; relations come from the graph as `kp:Relation` with type and origin ([data-model.md](data-model.md#relation)). Keep the cap on drawn relations (`PEOPLE_DRAWN`) and form plus colour per kind |
| `Math.min(...array)` and `Math.max(...array)` spreads | Replace | Loops, or the year range from `bins.json` `meta.years` |
| Facets in the query string with `replaceState` and `carryFilters` | Adopt | Shareable views, the back button leaves the view. Facets become time, origin, role and collection |
| `selection.passes` per row | Adapt | At bin level a facet sums precomputed counts and needs no record; for point mode, facet codes in small typed arrays and one pass writing a visibility mask |
| Filtered points kept as faint circles | Adapt | Faint context only at bin level, where it costs one mark per bin |
| Tooltip card beside the pointed point, never over the opened one (`showTip`) | Adopt | The operator asked for it (2026-11-14). Content: title, provider, years, placement origin and its verbatim |
| Provenance as named producer with "no person verified" (`reviewState`, `verdictPlate`) | Adopt | Matches `kp:origin`, `kp:status` and `kp:humanVerified`; per mark the origin counts of the bin, per record the statement that places it |
| Two layers by producer, larger and coloured (`.it-dot.is-evidenced`) | Adapt | Four origins instead of two layers, with a second channel besides hue; the colours are decided in [plan.md](plan.md), Colours |
| Tokens in one file, cascade layers, documented contrasts (`css/tokens.css`) | Adopt | Structure of `site/shared/tokens.css`, contrast checked by `tests/site/test_palette.py` |
| Label boxes with greedy collision (`labels`) | Adopt | Few labels, negligible cost |
| Decade small multiples (`js/decades.js`) | Adapt | Cheap at bin level; panels per decade or century over the much longer time range |
| Empire about 1190 (`build_realm.py`) | Drop | Specific to the regesta domain |
| No-build ES modules, local fonts, publication gate (`publish_site.py`) | Adopt | Same house rules |

## Options for scale

- **Build-time bins.** One mark per place and time bin, split by origin, records fetched per bin. The contract in force; its limit is the number of occupied place-time cells.
- **Level of detail.** Coarser place keys and wider time bins for a large window, finer ones after zooming, following `kp:granularity` and `kp:within` ([data-model.md](data-model.md#entities)); built per level, so the client chooses a file instead of aggregating.
- **Typed arrays.** Floor coordinates, years, origin and facet codes as `Float32Array` and `Uint8Array`, which keep the CPU paths allocation free and feed WebGL directly.
- **WebGL instancing.** Positions uploaded once, the camera as a uniform; the only measured path that keeps every record as an individual point fluid. It needs a picking strategy and a separate text layer.
- **Spatial index.** A screen grid for picking and a place index for relations and the records of a bin.

## Improvements the human operator's feedback names

Regesta `knowledge/ui-feedback.md` records the human operator's remarks with dates. Paraphrased, those that apply to this cube, each with what follows here:

| Date and point (paraphrase) | What follows for this project |
|---|---|
| 2026-11-11, the view flickers when pointing | Dwell and grace, no panel rebuild on pointing |
| 2026-11-11, too much text, work with icons | Legends behind an info mark, signs for origin and role |
| 2026-11-11, switch data layers on and off, cube as the central view | Origin and role as switchable layers, the figure fills the start screen |
| 2026-11-11, how do I know these points are correct | Origin of place and date per mark and per record; implausible placements flagged |
| 2026-11-11, filters left, overview first, details on demand | Overview as bins, filter and zoom, the records of a bin as detail |
| 2026-11-11, time as a filter, one sidebar, more room for the figure | Time band with two handles, histogram with an undated bin |
| 2026-11-12, colour and places could mean more in the decade maps | Colour by origin, lightness for new against returning places |
| 2026-11-14, tooltip in context, stronger marking of the selection and its dependencies | Tooltip with title and placement, opened mark with ring and relations, the rest dimmed |
| 2026-11-14, the figure fills the screen without scrolling | The main view fits the screen |
| 2026-11-18, relations too thick, meaning by colour and form, small arrows | Relation types each with colour and form, a cap on drawn relations |
| 2026-11-18, design round on padding, names, hierarchy, pale floor, tool row | Same checks on the rendered state of this cube |
| 2026-11-18, regesta without an exact day leave the route | Wide time spans drawn as vertical extents, separated from exact dates |

## Sources

- `chpollin/regesta-assertive-edition` at `0e9e2cfcb537f5112528308fb073bd6b021545a9`: read in full `js/itinerary.js`, `js/map.js`, `js/filters.js`, `js/selection.js`, `js/url.js`, `css/tokens.css`; in part the other modules and `knowledge/design.md`, `knowledge/architecture.md`, `knowledge/ui-feedback.md`.
- Measurements and scripts in [`reference/cube/`](../reference/cube/README.md).
