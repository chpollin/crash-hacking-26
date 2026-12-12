# Space-time cube benchmark

A reproducible measurement of what the regesta cube renderer costs as the number of points grows from about 1,800 (regesta-assertive-edition) to synthetic workloads of 223,000 and 770,000 points. These sizes approximate the November workload. For measured catalogue coverage see the [dated analysis](../../knowledge/data.md#place-evidence-in-the-december-graph). It compares the regesta code path with typed-array, grid-index, Canvas 2D and WebGL alternatives.

## Files

| File | Role |
|---|---|
| `synth.mjs` | Deterministic synthetic data (mulberry32, fixed `SEED`); `node synth.mjs <n>` prints a checksum |
| `regesta-core.mjs` | Copy of `mapProjection` (js/map.js) and the cube setup, `raw`, `extent`, `fitHeight`, `projector` (js/itinerary.js) at commit `0e9e2cf`, MIT |
| `kernels.mjs` | The measured kernels, shared by both benchmarks |
| `bench-node.mjs` | Pure-JS timings |
| `bench.html`, `bench-browser.mjs` | Rendering timings in a browser |
| `results/` | JSON output of the runs; `browser-2026-11-30.json` from a hidden pane (no frame intervals), `browser-2026-11-30-visible.json` from a visible window on battery (frame rate capped at 30 fps) |

## What is measured

Node (`bench-node.mjs`), for N in 1e3 … 7.7e5, median of 9 runs after a warm-up (7 runs with `--quick`):

- `mapProjection` setup (three sorts, O(n log n)).
- One frame of projection: regesta style (point objects, `points.map`, `mapX` and `mapZ` each projecting the place, so twice per point) against a typed-array path (floor coordinates once per place, per frame only the camera into a preallocated `Float32Array`).
- Hit test per pointer event: regesta `nearest` (`forEach` with `isOn`), a typed linear scan, and a 16 px uniform screen grid (build per frame and query reported separately).
- The same-place part of `relate`: linear scan into a `Set` against a place → indices index built once.
- `Math.min(...array)` / `Math.max(...array)`: the smallest length that throws `RangeError`, and a loop-based min/max.

Browser (`bench.html`), in a fixed 1280 × 800 drawing area, rotating the camera by 0.5° per frame as a drag would:

- `svg`: one `<circle>` per point, per frame the regesta projection and `cx`, `cy`, `opacity`, `classList` on every circle, then a forced style and layout read. Up to N = 1e5; a frame over 5 s aborts the cell.
- `canvas`: `clearRect` and one 3 × 3 `fillRect` per point. `canvas-arc`: one path of `arc`s (up to 2.23e5).
- `webgl`: one static vertex buffer, the camera as uniforms, `gl.POINTS` of size 3.
- Per cell: setup ms, JS ms per frame (inside the callback) and the interval between `requestAnimationFrame` timestamps (median, p95). Paint, raster and GPU work fall outside the callback and show only in the rAF interval. Also the regesta and typed hit tests per pointer event, for comparison with Node.

## How to run

```
node reference/cube/synth.mjs 223000            # checksum, run twice to check determinism
node reference/cube/bench-node.mjs [--quick]    # writes results/node-<date>.json
python -m http.server 8137 --bind 127.0.0.1 --directory reference/cube
# then open http://127.0.0.1:8137/bench.html?suite=1
# or a single cell: bench.html?n=100000&r=svg|canvas|canvas-arc|webgl&frames=60
```

The suite writes its result into `window.__benchResult` and into the `<pre id="out">` element; save it as `results/browser-<date>.json`.

## The synthetic data

N points over P = min(20000, round(N/8)) places. Place popularity follows a Zipf-like law (exponent 1.1), so a few places hold many points, as places of issue and holding cities do. About 97 % of places lie in lon 5–20, lat 45–55.5; about 3 % lie in lon −10…40, lat 35…65, which exercises the tanh compression beyond the core. Years are 2025 − 625·u², skewed to the present; about 70 % of points are `on` for filter tests. The data imitate clustering only. They are not Kulturpool data, and real place and date distributions, overplotting and filter shares will differ.

## Caveats

- Numbers belong to one machine, one browser, one power state. Hybrid CPUs may schedule Node or the renderer on efficiency cores, which shows as run-to-run spread.
- A hidden or background tab throttles or stops `requestAnimationFrame`. The page records `document.visibilityState`, marks cells whose rAF interval looks throttled, and falls back to `MessageChannel` turns when rAF does not fire within 500 ms; rAF figures from such cells say nothing about display rate.
- The rAF interval is capped below by the display refresh (about 16.7 ms at 60 Hz), so values near it mean "keeps up", not a cost.
- WebGL JS time covers command submission only; GPU cost appears in the rAF interval. Canvas 2D may defer raster the same way until its command buffer fills.
- Browsers coarsen `performance.now()` (0.1 ms in Chromium without cross-origin isolation), so sub-0.1 ms browser figures read as 0 or 0.1.
- When the browser viewport is smaller than the drawing area, the browser may skip raster for the off-screen part.
