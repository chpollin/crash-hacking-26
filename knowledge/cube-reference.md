# Cube reference: the regesta-assertive-edition space-time cube

The human operator's space-time cube in `chpollin/regesta-assertive-edition` is the reference for this project's cube. This document records how that cube is built, where it stops scaling, and what this project adopts, adapts or replaces for a holding of about 770,000 records, of which about a quarter carry both a place and a date ([data.md](data.md), Holding overview, gives the count and its definition). Every claim about the regesta code names file and function at commit `0e9e2cfcb537f5112528308fb073bd6b021545a9` (2026-11-21). The code is MIT licensed. The measurements are reproducible with the scripts in [`reference/cube/`](../reference/cube/README.md).

The regesta cube draws the whole delivery of the Barbarossa regesta, 3,582 regesta of which 1,837 have a place of issue at 270 places (regesta `knowledge/fable-5-2-review-2026-11-18.md`). It was accepted by the operator on 2026-11-18 (regesta `knowledge/ui-feedback.md`, acceptance of the site). Its design choices therefore have the operator's approval at about 1,800 points, and the question for this project is which of them survive a scale two orders of magnitude larger.

## Stack and module structure

The interface is native ES modules and plain CSS without framework, build step or runtime dependency, with local fonts (regesta `knowledge/architecture.md`, Stack). Python scripts build prebuilt JSON beside it. The cube and the modules it depends on:

| Module | Role in the cube |
|---|---|
| `js/atlas.js` (`renderAtlas`, `cubeOf`) | Host of the cube. Builds `points` as the rows of the selection with a place, passes `isOn`, `personMark`, `blocked`, `onOpen`, `onHome` and mounts the four representations Würfel, Karte, Zeit and Jahrzehnte |
| `js/itinerary.js` (`createCube`) | The cube itself, about 650 lines, SVG drawing, camera, picking, tooltip, relations of an opened regest |
| `js/map.js` (`mapProjection`) | Floor projection shared with the decade maps |
| `js/decades.js` (`createDecades`) | Small multiples, one map per decade, a dot per place sized by its count |
| `js/filters.js` (`createFilters`) | Facet state, read from and written to the query string |
| `js/selection.js` (`createSelection`, `passes`) | The one rule for which rows pass the facets, shared by Atlas, list and person views |
| `js/url.js` (`param`, `writeAddress`, `carryFilters`) | The address as view state, history replaced instead of pushed |
| `js/regest-card.js` (`renderRegestCard`, `reviewState`, `verdictPlate`) | Detail card and the provenance of the statements |
| `js/svg.js` (`s`, `yearOf`), `js/dom.js` (`h`) | Element factories and the one year rule |
| `js/i18n.js`, `js/i18n/{de,en}.json` | Interface strings in two languages |
| `css/tokens.css`, `css/space.css` | Design tokens and the cube's mark styles |

`createCube` receives its data and all behaviour that depends on the rest of the application as options, so the cube itself knows nothing about filters beyond `filters.inYear`, `filters.timeActive`, `filters.any` and `filters.persons`. This separation is what made the port into `site/js/cube.js` possible without the rest of the regesta application.

## Data contract

The cube reads `data/holdings.json`, written by regesta `build_holdings.py` without any LLM. Each regest is `{u, i, s, k, ln, d, p, l, pi, rc}` with uid, identifier, ISO start date, dating class, membership in the route (`ln`, dated to a day or to a span of at most seven days), dating prose, place id, place string, persistent identifier and recipients. Places are `{l, la, lo, n}`, persons `{l, f, r}` with the uids that name them, and `years` is a list of `[year, count]`. Regest texts sit in a second file, `holdings-texts.json`, loaded on first need (regesta `js/app.js`, `texts`).

`createSelection` turns the regesta into rows `{u, i, y, year, p, place, dating, kind, line, run, stmt}` and sorts them by fractional year (`js/selection.js`). The cube receives the rows with a place. Their array order is the time order, and `relate` relies on it, since the stations before and after a regest are its array neighbours with `line` set (`js/itinerary.js`, `relate`, `near`).

This project's cube reads build-time bins instead (`site/data/bins.json` and `site/data/bins/<id>.json`, contract in `site/DESIGN.md`, section Export contract, to which the Site export section of [data-model.md](data-model.md) defers). The difference matters for every scale decision below. The regesta client holds every point and every text in memory, while the bin contract lets the client hold one mark per place and time bin and fetch records on demand.

## Projection and camera

`mapProjection` in `js/map.js` centres an equirectangular projection on the median longitude and latitude of the points and scales longitude by the cosine of the median latitude. The 95th percentile of the distances from the centre defines a core of radius 1, which stays undistorted. Beyond it a distance `d` is compressed to `1 + 0.45 · tanh((d − 1) / 1.2)`, so outliers such as the crusade itineraries stay visible at the rim in their direction. `inCore` tells the caller where a base map may be drawn without false shapes. The floor depends on the data, so a filter that changed the points would move the map. The regesta cube avoids that by computing the projection once over all points with a place.

`createCube` scales the floor by 1.25 (`mapX`, `mapZ`), fits a content box around the projected places with a padding of 0.05, and maps a year linearly onto a time height between `HEIGHT_MIN` 1.1 and `HEIGHT_MAX` 4 (`toY`). `fitHeight` chooses the time height so that the oblique view fills the width of the drawing area.

The camera is orthographic. `raw(yaw, pitch)` rotates by yaw about the vertical axis and tilts by pitch, returning screen x, screen y and a depth value. `projector` fits the eight corners of the content box into the drawing area minus `MARGIN` and multiplies by the zoom factor. `CAMERAS` defines three snapping positions, Würfel at yaw −28° and pitch 20°, Karte at pitch 90° and Zeit at pitch 0. `snapTo` eases between them in 450 ms and jumps directly under `prefers-reduced-motion`. `rotate` clamps pitch to −10° to 90°, `zoom` clamps to 0.5 to 4 around the centre of the drawing.

## Rendering

The cube is hand-written SVG. `build` creates one `<circle>` per point once, with classes for the evidenced layer and for vague dating. `update` then runs on every change of view, filter or selection, including every drag step and every frame of a snap animation. It

- rebuilds decade frames, floor, base map polylines and the realm polygon as new elements with `replaceChildren`,
- recomputes `screen = points.map(...)`, where each point calls `mapX` and `mapZ`, each of which runs the whole `unitXZ` projection, so the floor projection runs twice per point per frame,
- sets `cx`, `cy` and `opacity` and toggles classes on every circle, faint points included, and moves marked points to the end of their group so they paint on top,
- redraws the route polyline, the person traces, flagged jumps, labels and the pointer layer, and with flagged jumps switched on builds a uid-to-index `Map` over all points on every call.

`raw` and `projector` compute a depth value that no caller reads. Points paint in time order, and nothing encodes nearness to the camera, although regesta `knowledge/design.md` (Colour, typography paragraph) states that in the oblique view weight and opacity follow nearness to the camera. The documentation and the code disagree here.

Labels are placed greedily against a list of boxes whose width is estimated as 6.6 px per character (`labels`, `place`). At rest the five places with most regesta stand named (`NAMED_PLACES`). While a regest is open the floor names its place and the places of its related points instead, and a colliding name drops out.

## Interaction

Every `pointermove` without a drag calls `point(nearest(e))` directly. `nearest` scans all points with `forEach`, calls `options.isOn(p)` per point, which runs `selection.passes`, and keeps the closest within 8 px (`dist = 64` on squared distances). A point under the opened card's overlay is out of reach (`blocked`). Each such call also runs `pointer`, which calls `projector` again, rebuilds the whole pointer layer with `replaceChildren` and measures a label with `getBBox` when a related point is pointed at, and `passes` itself calls `syncPersons` and allocates an array per row while a kind facet is active (`js/selection.js`, `passes`). The handler is not throttled to animation frames and has no dwell or grace timer, since `js/itinerary.js` contains no `setTimeout`. Regesta `knowledge/design.md` (States) prescribes a pointed state after a 90 ms dwell ending after a 220 ms grace, and `knowledge/ui-feedback.md` (2026-11-11, flicker) records that rule as done on screen for the network view. The cube does not follow it.

A drag of 4 px or more rotates by 0.008 rad per pixel of yaw and 0.006 rad per pixel of pitch and switches the camera to the state „frei“. A click without a drag opens the nearest point through `onOpen`. Left and right arrows turn the yaw by 10°, up and down arrows the pitch by 7.5°, plus and minus zoom by 1.15, and Home returns to the default representation through `onHome` (`keydown` handler).

`showTip` places a card beside the pointed point with identifier, year, place, the regest text and its statements, on the side with more room and never while a regest is open. `relate(i)` collects the regesta of the same place with a linear scan over all points, the stations before and after from the array neighbours, and the regesta sharing a register person named in at most `RELATED_MAX` 60 regesta. `pointer` draws the steps as accent lines with an arrowhead in time direction, the same place as berry rings and shared persons as dashed blue hairlines for the `PEOPLE_DRAWN` 12 nearest in time, all of them on request. Unrelated points recede to opacity 0.035.

## Selection and filters

`createFilters` holds the facets Zeitraum (`von`, `bis`), Ort (`ort`), Person (`person`, at most two), Art (`art`), Schicht (`schicht`) and the text search `q`, reads them from the query string, clamps and sorts the year range, and rewrites older parameter names once (`js/filters.js`). `set` writes the address with `history.replaceState` (`js/url.js`, `writeAddress`), so the back button leaves the view instead of stepping through filter states, and `carryFilters` carries the facets into links of the navigation. `createSelection.passes` evaluates every facet for one row, and each view can skip facets it cannot evaluate (`FACETS`, `skip`). The Atlas skips only the text search (`js/atlas.js`, `SKIP`).

Filtered points stay in the drawing as faint circles (opacity 0.07 while a facet is active, 0.12 at rest), so the context remains visible. At this project's scale that choice keeps the cost of every hidden point.

## Provenance display

The regesta cube separates two layers by producer. The deterministic layer comes from the delivery and the register. The second layer holds statements extracted by LLM agents, drawn as larger ochre points (`.it-dot.is-evidenced` in `css/space.css`). In the card, `reviewState` shows the word „ungeprüft“ once as a button whose tooltip names producer, model and run date, the agents' reading where it exists, and that no person has verified the statements. The tooltip opens on hover and focus through CSS (`css/shell.css`) and on tap through a toggled `aria-expanded`, and the button points to it with `aria-describedby` (`js/regest-card.js`, `reviewState`). `verdictPlate` labels each agent verdict as „LLM: …“ with a title naming it as the readers' verdict. The design rule is that the producer is always named and colour never carries the distinction alone, since the evidenced points are larger as well.

This maps directly onto `kp:origin`, `kp:status` and `kp:humanVerified` of [data-model.md](data-model.md). The regesta cube shows provenance per regest. This project needs it per mark, as the count by placement origin that `bins.json` already carries in `o`.

## Design system

`css/tokens.css` is the only file with raw colour values and declares cascade layers `reset, base, tokens, layout, components, pages, utilities`. The palette is light only on a white ground with warm yellow-grey greys, one accent `#0097a7` for selection and pointing (text in the accent hue uses `#005c64`), ochre `#9c7a2e` for the LLM layer, and `--rel-place` `#a3367a` and `--rel-person` `#4058c8` for relations. The comments record contrast for every pair (text at least 7:1, graphics at least 3:1) and a check under simulated colour-vision deficiencies. The operator rejected dark grounds, tinted grounds and red (regesta `knowledge/design.md`, Design system and Colour), and the design notes themselves name the berry as a candidate conflict with the rule against red. Type is Instrument Sans for interface and graphics, Junicode for source text, Space Mono for code, all served locally.

## Accessibility

The SVG is `aria-hidden`. The scene host is a focusable group whose label explains the keys and points to the result list as the text equivalent (`cube.aria` in `js/i18n/de.json`). Keyboard users rotate and zoom in the cube and reach single regesta through the list, whose rows point at their point via `onPoint` (`js/atlas.js`). The card's provenance tooltip is reachable by focus and tap. Regesta `knowledge/architecture.md` (Accessibility) records that no executable browser check has covered the shell since 2026-11-14 and that no WCAG audit exists.

## Build and deploy

Python scripts build `data/holdings.json`, `holdings-texts.json`, `js/basemap.json` (Natural Earth coast and rivers, `build_basemap.py`) and `js/realm.json` (a rough own digitisation of the Empire about 1190, `build_realm.py`). `build_site.py` assembles the gitignored `site/`, and `publish_site.py` commits it to `gh-pages` after a gate that refuses knowledge, run, review and pipeline paths (regesta `knowledge/architecture.md`, Security, Build and deployment). The repository is private and the site is public. The pattern of a publication gate that checks names, suffixes and links fits this project's rule that data processed on the cluster stays there.

## Measured limits

The scripts in [`reference/cube/`](../reference/cube/README.md) generate a synthetic holding of growing size with a fixed seed (Zipf-like place popularity in Central Europe, about 3 % of places outside the window, years skewed towards the present) and time the regesta code paths against cheaper alternatives. `regesta-core.mjs` is a copy of `mapProjection` and of the camera code of `createCube` with the double projection and the spread bounds kept. The synthetic data are no Kulturpool data. They have the scale of this project, 223,000 points, somewhat above the placed and dated share counted in [data.md](data.md), and 770,000 for the whole holding. The runs of 2026-11-30 used one laptop (Intel Core Ultra 9 185H, Node 22.14, the desktop app's Chromium 156). Results are in `reference/cube/results/`.

Rendering, JavaScript time per frame while the camera turns, median of 60 frames in ms. The SVG path is the regesta `update` with a forced layout read, so style recalculation is included and paint is not. The budget of one frame at 60 Hz is 16.7 ms.

| Points | SVG, regesta | Canvas `fillRect` | Canvas `arc` | WebGL `POINTS` |
|---|---|---|---|---|
| 1,000 | 14.3 | 0.4 | 0.8 | below 0.1 |
| 2,000 | 25.5 | 0.7 | 1.4 | below 0.1 |
| 10,000 | 121.8 | 3.6 | 6.7 | below 0.1 |
| 20,000 | 245.6 | 7.2 | 14.8 | below 0.1 |
| 50,000 | 655.8 | 27.8 | 36.1 | below 0.1 |
| 100,000 | 1,279.6 | 81.7 | 71.0 | below 0.1 |
| 223,000 | not run | 460.0 | 157.4 | below 0.1 |
| 770,000 | not run | 1,622.8 | not run | below 0.1 |

CPU paths in Node, median of nine runs in ms, per frame or per pointer event.

| Points | Floor projection per frame, regesta | Same, typed arrays | `nearest`, regesta | Linear scan, typed | Grid build per frame | Grid query | Same place, linear `relate` | Same place, index | `mapProjection` setup |
|---|---|---|---|---|---|---|---|---|---|
| 10,000 | 1.42 | 0.046 | 0.099 | 0.060 | 0.16 | 0.0004 | 0.057 | 0.0001 | 9.6 |
| 100,000 | 81.0 | 1.02 | 4.63 | 1.41 | 2.66 | 0.005 | 1.26 | 0.0002 | 374 |
| 223,000 | 181 | 2.33 | 6.94 | 3.20 | 7.21 | 0.019 | 4.63 | 0.0001 | 914 |
| 770,000 | 698 | 7.79 | 24.1 | 10.6 | 23.3 | 0.085 | 34.3 | 0.0002 | 3,400 |

In the browser, `nearest` took 9.0 ms per pointer event at 223,000 points and 29.1 ms at 770,000, the typed linear scan 3.4 and 11.6 ms. The typed projection agrees with the regesta projection to within 0.0001 px, the grid and the typed scan return the same point as the regesta `nearest` in every sampled query, and the place index returns the same records as `relate`. `Math.min(...array)` and `Math.max(...array)` over a plain array throw `RangeError` on Node 22.14 once the array holds between about 125,000 and 130,000 elements, the exact limit depending on the stack in use. `createCube` and `createFilters` therefore fail outright at the placed share of this holding.

These results support the following readings.

- The regesta SVG cube ends its fluid range at a few thousand points. In the hidden pane one turning frame cost about 25 ms of JavaScript at 2,000 points and about 120 ms at 10,000. The visible run of the addendum below gives lower JavaScript times (8.6 ms and 38.8 ms) and frame intervals of 16.3 ms at 2,000 points (60 fps) and 66.7 ms at 10,000 (15 fps). A plan that draws one SVG element per record therefore ends at a few thousand records.
- Canvas 2D stays within the frame budget up to about 20,000 marks, which covers build-time bins at any plausible bin count, and it falls far behind from 50,000 marks on. Between 100,000 and 223,000 the `fillRect` path grows faster than the number of points. A deferred raster that lands inside the timed section is a plausible cause, not established.
- WebGL submits a frame in less than the browser's timer resolution at every size, because a turn changes one uniform. The GPU cost of the frame was not measured (see below), so the claim that 770,000 points turn fluidly needs a run with real frame intervals. The setup time of the WebGL path varied between 36 and 940 ms without a clear trend.
- The CPU work of the regesta `update` falls by about two orders of magnitude with floor coordinates precomputed per place in typed arrays. At 223,000 points the projection takes 2.3 ms instead of 181 ms.
- Picking with a linear scan costs several milliseconds per pointer event at the placed share, on top of the frame. A screen grid rebuilt once per drawn frame costs 7 ms at 223,000 points and answers a query in microseconds, which makes picking independent of the number of points.
- The data-median floor costs nearly a second of sorting at 223,000 points, once per load. A fixed window removes that cost as well.

The browser frame intervals are missing. The in-app browser pane was hidden during the run, `requestAnimationFrame` fired about once per second, and the suite fell back to a message channel, so only JavaScript time per frame was measured. The only frame interval recorded is the SVG cell at 1,000 points, with a median of 24.9 ms. The viewport was 1024 × 768 at a device pixel ratio of 2, smaller than the 1280 × 800 drawing area. Node timings varied between runs on this machine (`mapProjection` at 100,000 took 189 ms in a quick run and 374 ms in the full run). The figures compare paths on one machine. The addendum below adds frame intervals from a visible window.

## Addendum 2026-11-30: frame intervals in a visible window

`bench.html?suite=1` ran again in a visible, focused Chrome 158 window with a separate profile (1387 × 882 at a device pixel ratio of 2, Intel Arc integrated graphics through Direct3D 11). The result is `reference/cube/results/browser-2026-11-30-visible.json`. The laptop ran on battery at 5 % charge during the run. From the 5,000-point cells on, every renderer that was faster than 33 ms per frame reported exactly 33.3 ms, and a later single cell at 2,000 points showed the same value with Chrome's battery saver feature switched off. The frame rate was therefore capped at 30 fps by the power state, so an interval of 33.3 ms means at least 30 fps and nothing more precise. The first cells at 1,000 points ran before the window was ready and have no intervals. Before the cap, the display refreshed every 8.3 ms.

Frame interval while the camera turns, median and 95th percentile of 60 frames in ms, with the JavaScript time per frame in brackets.

| Points | SVG, regesta | Canvas `fillRect` | Canvas `arc` | WebGL `POINTS` |
|---|---|---|---|---|
| 2,000 | 16.3 / 17.1 (8.6) | 8.3 / 8.4 (0.4) | 8.3 / 8.4 (0.7) | 8.3 / 8.5 (0.0) |
| 10,000 | 66.7 / 67.0 (38.8) | capped (2.1) | capped (3.6) | capped (0.1) |
| 20,000 | 133.3 / 133.7 (80.8) | capped (3.2) | 58.3 / 66.7 (6.9) | capped (0.1) |
| 50,000 | 308.3 / 350.3 (199.2) | 49.9 / 50.3 (13.1) | 141.8 / 150.3 (18.1) | capped (0.1) |
| 100,000 | 633.1 / 716.7 (396.2) | 83.1 / 100.0 (24.7) | 300.3 / 508.4 (34.8) | capped (0.1) |
| 223,000 | not run | 183.0 / 266.8 (184.0) | 720.8 / 757.9 (75.8) | 33.3 / 33.6 (0.1) |
| 770,000 | not run | 641.7 / 783.6 (648.7) | not run | 33.3 / 33.5 (0.2) |

"Capped" means 33.3 ms median and at most 33.7 ms at the 95th percentile. The WebGL setup, data upload included, took 567 ms at 223,000 points and 197 ms at 770,000. The regesta `nearest` took 3.9 ms per pointer event at 223,000 points and 16.5 ms at 770,000, the typed linear scan 1.9 and 6.4 ms.

The cube can show every record as an individual point at full scale with WebGL. On this laptop, on battery and with an integrated GPU, a turning camera kept the 30 fps cap at 223,000 points, more than the placed and dated records, and at 770,000 points, the whole holding, with the 95th percentile within 0.3 ms of the cap and less than 0.2 ms of JavaScript per frame. The run cannot say how far above 30 fps WebGL would go, because the power state capped every renderer. Canvas 2D and SVG cannot show individual points at this scale. Canvas reaches about 5 fps at 223,000 points and SVG about 15 fps already at 10,000. Three things stay open for point mode. The first is a rerun on mains power for the uncapped rate. The second is picking, which a linear scan cannot do at full scale within a frame, so it needs the screen grid or an id buffer. The third is the cost of real marks with colour by origin and size instead of uniform 3-pixel points, which this benchmark does not draw.

## Addendum 2026-11-30, later: mains power, partial

The suite ran a third time in a visible Chrome window with the laptop on mains power, so the 30 fps cap of the run above no longer applied and the display's refresh of 8.3 ms (about 120 Hz) bounds the interval. The result is `reference/cube/results/browser-2026-11-30-mains.json`. From the 100,000-point cells on, Chrome reported the window as hidden, `requestAnimationFrame` stopped, and those cells, among them WebGL at 223,000 and 770,000 points, have no valid frame interval. The screen was not locked. Another window covering the bench window is the likely cause, not established. Restoring the window through the DevTools protocol did not make it visible again.

Valid frame intervals, median and 95th percentile of 60 frames in ms, with the JavaScript time per frame in brackets.

| Points | SVG, regesta | Canvas `fillRect` | Canvas `arc` | WebGL `POINTS` |
|---|---|---|---|---|
| 2,000 | 16.5 / 24.9 (9.4) | 8.3 / 8.5 (0.6) | 16.8 / 25.2 (3.1) | 8.3 / 8.5 (0.1) |
| 5,000 | 41.4 / 124.9 (24.8) | 8.3 / 8.4 (1.2) | 16.6 / 17.0 (2.4) | 8.3 / 8.5 (0.1) |
| 10,000 | 49.7 / 75.0 (31.8) | 8.4 / 16.8 (2.2) | 16.7 / 33.3 (3.2) | 8.3 / 8.4 (0.0) |
| 20,000 | 158.4 / 291.6 (107.0) | 25.2 / 41.4 (4.9) | 74.6 / 133.4 (10.7) | 8.3 / 8.6 (0.2) |
| 50,000 | 319.1 / 616.9 (210.3) | 50.1 / 83.2 (13.8) | 125.1 / 199.9 (19.7) | 8.3 / 8.4 (0.0) |

WebGL holds the full display rate of about 120 fps up to 50,000 points with no measurable JavaScript cost. The cells at 223,000 and 770,000 points followed in the addendum below.

## Addendum 2026-11-30, evening: WebGL at full scale on mains power

The two missing WebGL cells ran on mains power with 240 frames each, in a visible Chrome window that the human operator had brought to the front. Chrome's occlusion detection still reported that window as hidden, so Chrome was relaunched with `--disable-features=CalculateNativeWinOcclusion --disable-backgrounding-occluded-windows --disable-renderer-backgrounding`. With these switches Chrome renders the page whether or not it judges the window covered, and the measured interval shows whether GPU and compositor keep pace with the display. The result is `reference/cube/results/browser-2026-11-30-webgl-fullscale.json`.

| Points | Frame interval, median / p95 (ms) | JavaScript per frame (ms) | Setup with upload (ms) | Frames |
|---|---|---|---|---|
| 223,000 | 8.3 / 8.6 | below 0.1 | 21 | 241 |
| 770,000 | 8.3 / 8.6 | 0.1 | 37 | 241 |

Two earlier runs per size in the same window gave the same median and 95th percentile. The cube can therefore show every record of the holding as an individual point with WebGL at the full display rate of this laptop, about 120 fps on an Intel Arc integrated GPU, both for the placed and dated share and for all 770,000 records. The measurement covers uniform 3-pixel points with the camera as a uniform. It does not cover marks coloured by origin or sized by count, a text layer, or picking. At full scale picking needs the screen grid or a GPU id buffer, since the regesta `nearest` costs 3 to 16 ms per pointer event in the mains-power run at 223,000 and 770,000 points.

## Adopt, adapt, replace

| Element (regesta source) | Decision | Reason and target |
|---|---|---|
| Orthographic camera `raw`, `projector`, `fitHeight`, `CAMERAS`, eased `snapTo` with reduced motion (`js/itinerary.js`) | Adopt | Cheap, approved by the operator, already ported in `site/js/cube.js` |
| Floor projection `mapProjection` (`js/map.js`) | Adapt | A floor fitted to the data median moves with the data. A fixed window with a tanh rim keeps the floor stable, as the port does after the operator's decision in `site/DESIGN.md`, with a per-axis rim of width 0.14 instead of the radial 0.45 so the floor stays a rectangle. Compute floor coordinates once per place, never per frame |
| One SVG circle per point, `update` rewriting every element (`build`, `update`) | Replace | See Measured limits. Canvas 2D for bins and modest point counts, WebGL instancing for individual points at full scale |
| Base map and frames rebuilt as DOM on every update (`update`) | Replace | Draw once into a cached layer per camera state, or redraw on canvas without allocation |
| Double floor projection per point (`mapX`, `mapZ` → `unitXZ`) | Replace | Precompute per-place floor x and z into typed arrays at load. Per frame only the camera transform runs, on the CPU for bins and on the GPU for points |
| Linear `nearest` with `isOn` per point per pointer event | Replace | A uniform screen-space grid rebuilt once per drawn frame, queried per event, with pointer handling coalesced to one per animation frame. On WebGL, an id buffer for picking is the alternative |
| Pointer without dwell and grace | Replace | Implement the 90 ms dwell and 220 ms grace that regesta `design.md` already prescribes (the port has `DWELL_MS` and `GRACE_MS`) |
| Depth computed but unused | Adapt | Sort marks back to front, which the port already does, and fade by depth in the oblique view, as regesta `design.md` intends |
| `relate` linear same-place scan and array-neighbour steps | Adapt | A place-to-records index built once. In this project relations come from `network` as `kp:Relation` with a type and an origin. Keep the cap on drawn relations (`PEOPLE_DRAWN`) and form plus colour per kind |
| `Math.min(...array)` and `Math.max(...array)` spreads (`createCube`, `extent`, `createFilters`) | Replace | Loops, or the year range from `bins.json` `meta.years` |
| Facets in the query string with `replaceState` and `carryFilters` (`js/filters.js`, `js/url.js`) | Adopt | Shareable views, back button leaves the view. Facets become time, origin, role and provider |
| `selection.passes` per row (`js/selection.js`) | Adapt | At bin level a facet sums precomputed counts (`o`, `r`, `prov` in each bin) and needs no record. For point mode, facet values as small integer typed arrays and one pass that writes a visibility mask |
| Filtered points kept as faint circles | Adapt | Keep the faint context only at bin level, where it costs one mark per bin |
| Tooltip card beside the pointed point, never over the opened one (`showTip`) | Adopt | The operator asked for it (2026-11-14). Content becomes title, provider, years, placement origin and its verbatim |
| Provenance as named producer with „no person verified“ (`reviewState`, `verdictPlate`) | Adopt | Matches `kp:origin`, `kp:status` and `kp:humanVerified`. Per mark the origin counts of the bin, per record the statement that places it |
| Two layers by producer, larger and coloured (`.it-dot.is-evidenced`) | Adapt | Four origins (`institution`, `authority`, `rule`, `llm-agent`, [data-model.md](data-model.md)) instead of two layers. The encoding needs four categorical colours that stay apart under colour-vision deficiencies plus a second channel such as size or form, which is CUBE-02's design decision |
| Tokens in one file, cascade layers, documented contrasts (`css/tokens.css`) | Adopt | Already the structure of `site/css/` |
| Label boxes with greedy collision (`labels`) | Adopt | Small number of labels, cost negligible |
| Decade small multiples (`js/decades.js`) | Adapt | Cheap at bin level. Panels per decade or century over six centuries of records |
| Empire about 1190 (`build_realm.py`) | Drop | Specific to the regesta domain |
| No-build ES modules, local fonts, publication gate (`publish_site.py`) | Adopt | Same house rules apply here |

## Options for scale

Each option is named with where it pays off. The measured numbers above decide between them.

- Build-time bins. One mark per place and time bin, sized by count and split by origin, with records fetched per bin. This is the contract already in force, and it bounds what the client draws by the number of occupied place-year cells instead of the number of records. Its limit is the number of distinct places after reconciliation times the number of time bins actually occupied.
- Level of detail. Coarser place keys (settlement instead of street) and wider time bins when the floor window is large, finer ones after zooming. The granularity ladder of `kp:granularity` gives the levels for free. The bins can be built per level at build time, so the client chooses a file instead of aggregating.
- Canvas 2D. Enough for bins and for points up to the counts the measurement shows as fluid. It keeps the drawing code close to the regesta and the current port.
- WebGL instancing. Positions on the floor and in time uploaded once, the camera as a uniform, so a rotation changes one matrix. This is the only measured path that keeps all placed and dated records as individual points fluid. It needs a picking strategy and a text layer drawn separately.
- Typed arrays. Floor coordinates, years, origin and facet codes as `Float32Array` and `Uint8Array`, loaded from a binary file or decoded once. They make the CPU paths allocation free and feed WebGL directly.
- Spatial index. A screen-space grid for picking, rebuilt once per drawn frame, and a place index for relations and for the records of a bin.

## Improvements the operator's feedback names

Regesta `knowledge/ui-feedback.md` records the operator's remarks with dates. Paraphrased, the points that apply to this cube are these, each with what follows here.

| Date and point (paraphrase) | What follows for this project |
|---|---|
| 2026-11-11, the view flickers when pointing | Dwell and grace in the cube, no panel rebuild on pointing. Missing in regesta `itinerary.js` |
| 2026-11-11, too much text, work with icons | Legends behind an info mark, signs for origin and role, numbers in the marks |
| 2026-11-11, filter and switch data layers on and off, cube as the central view of the start page | Origin and role as switchable layers, the cube fills the start screen |
| 2026-11-11, how do I know these points are correct | Origin of place and date per mark and per record, and a check that flags implausible placements (outside the window, very wide time spans, placement by an LLM only) |
| 2026-11-11, filters left, details on demand, overview first | Overview as bins, filter and zoom, the records of a bin as detail |
| 2026-11-11, time as a filter instead of a second chart, one sidebar, more room for the figure | Time band with two handles in the filter bar, histogram with an undated bin, figure takes the rest |
| 2026-11-12, could colour and the places mean more in the decade maps | Colour by origin, lightness for new against returning places, as regesta built for its decade maps |
| 2026-11-14, read the item in a tooltip in context, mark the selection and its dependencies more strongly, more room, narrower sidebar | Tooltip with record title and placement, opened mark with ring and relations, the rest dimmed |
| 2026-11-14, the figure fills the screen without scrolling | Start page is the cube |
| 2026-11-18, relations too thick, give them meaning by colour and form, small arrows | Relation types from `network` each with colour and form, a cap on drawn relations |
| 2026-11-18, design round on padding, the opened place's name, hierarchy, pale floor, tool row, truncated names | Same checks on the rendered state of this cube |
| 2026-11-18, regesta without an exact day leave the route | Records with wide time spans drawn as vertical extents or rings, separated from exactly dated ones |

## Relation to the current port

`site/js/cube.js` already ports camera, fit, snapping views, frames, floor names, nearest picking with a drop line and dwell and grace from the regesta cube, draws on canvas, sorts its marks back to front by depth (`draw`), and replaces the data-median floor with a fixed window that zooms and compresses each axis on its own (`site/js/projection.js`). Its `nearest` still scans all marks linearly per pointer event, which is cheap at bin counts and becomes the first limit if point mode grows.

## Sources

- `chpollin/regesta-assertive-edition` at `0e9e2cfcb537f5112528308fb073bd6b021545a9`, files named above, read in full for `js/itinerary.js`, `js/map.js`, `js/filters.js`, `js/selection.js`, `js/url.js`, `css/tokens.css`, in part for the others and for `knowledge/design.md`, `knowledge/architecture.md` and `knowledge/ui-feedback.md`.
- Measurements and scripts in [`reference/cube/`](../reference/cube/README.md).
