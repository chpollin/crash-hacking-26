# FRONTEND-PLAN-01 Phase 2 (Europe and scale): build plan

Snapshot of FRONTEND-01 at CLOSE-01 (2026-11-30): a build plan written by a fresh-context planner and not built. The design facts in force stand in [site/DESIGN.md](../../site/DESIGN.md); the lane's state in [frontend.md](frontend.md). Figures are those of `data/graph/S2` at backend 8a5f526.

Fresh-context planner, 2026-11-30, saved by frontend (condensed, all rules and numbers kept). Start after the Phase 1 commit; check the post-Phase-1 diff of every file named here.

## Correction (coordinator, 2026-11-30): size for 2,662,345 records

The decided material (plan.md › Material) is every record, staged in data/samples_all (scripts/sample.py --all); the 770,175 of S3 are the old OPEN stage and only a lower bound. Rescaled by ×3.5 (frontend's estimate, until a graph over all records exists):

- Start payload ≈ 8.5 MB raw, ≈ 2.1 MB gzip: over the 2 MB gzip budget. Mitigation, to be decided in WP-A: places.json at start only for places that are l0 units or have nIn above a threshold, the rest per tile; delta-encode sorted columns of facts and l0; measure before choosing.
- bucketChars = clamp(ceil(log16(2,662,345/200)), 2, 4) = 4: 65,536 record files of ~40 KB raw, records total ≈ 1.6 GB raw.
- Tiles ≈ 200–500, search shards ≈ 250 MB, lists ≈ 100 MB.
- Site size ≈ 2 GB raw, above GitHub Pages' 1 GB: hosting of the full export is an open question for the human operator (record details on a separate static host, or a reduced public export). The synthetic graph in WP-A and the bench run at 2.7M records as the target size.

## Size budget (coordinator, 2026-11-30): full holding well under 1 GB served

Binding for WP-A; supersedes open decision 3 for buckets, lists and search.

- Target ≤ 600 MB served for 2.66M records, measured and stated in the Phase 2 report (exporter report line: served bytes per file class and total).
- Buckets, lists and search shards are written as `.json.gz` and read with `DecompressionStream("gzip")` behind a capability check (fallback: plain `.json` build flag for local use). The served size is the gzip size.
- Full detail only for placed records (~39 %): title, years and original string, place, origin slot, status, provider index, preview, rights index (rights URIs and licence names as a lookup table in the manifest), attribution, and the placement chain (source field, verbatim, span, run, producer, link origin) the drawer's disclosure needs. Derivable or fetchable fields are dropped: kp URL (from id), provider name (manifest), retrieved date (manifest), institution URL only where it is not derivable.
- Unplaced records: no bucket entry; they live only in `lists/` rows (id, title60, y, provider, dateGap) and link out to Kulturpool for the full record.
- Estimate (to verify by measurement): placed ~1.0M × ~550 B raw ≈ 550 MB → gzip ≈ 140 MB; lists ~1.6M × ~110 B ≈ 180 MB → ≈ 45 MB; search ≈ 250 MB → ≈ 70 MB; start files ≈ 2 MB; total served ≈ 260 MB. bucketChars then follows the placed count (≈ 3–4).
- Subsets: the exporter takes any graph (S2, one provider via `--provider <slug>`, a graph over all records) and writes the same layout; tests run on the stub and S2.

## 0. Facts

- S2 graph: 7,892 records, 3,055 placed, 5,014 with time span, 1,140 places (578 with coordinates, 84 outside the Europe window: USA, Japan, Australia, India, Gran Canaria, Greenland), 35 providers. Granularity with coordinates: 248 settlement, 221 region, 46 country.
- Record sizes: graph line ~1,789 B; exported detail ~670 B (title ~48 B). Ids are UUIDs.
- S3 (data/spacetime/S3, stage output, no graph yet): 770,175 records, 633,221 with time span, 19,479 places (10,419 GND, 700 GeoNames). Placed at S2 share (39 %) ≈ 300k; place×decade bins ≈ 30–60k.
- Storage decision (plan.md Storage; data-model.md Storage): `data/graph/<sample>/records/<slug>-<n>.jsonl.gz`, ≤ 50k records per shard, `manifest.json` with count and SHA-256 per shard, `index.jsonl.gz`. Not delivered yet (STORE-01).
- basemap.json 217 KB: coast 180 lines, rivers 157, borders 121. cube.js draws only coast and rivers; no border token.
- projection.js has squash/RIM; HOME_WINDOW [5,45,20,55.5]; MAX_WIDTH 70 (Europe is 85° wide).
- Perf (REFACTOR-01): compute 6.7 ms at 601 bins, 235 ms at 30k, 1.3 s at 120k, per pan frame.

## 1. Data layout under site/data/ (build output; add site/data/ to .gitignore)

| File | Loaded | Content | S3 raw / gzip |
|---|---|---|---|
| manifest.json | start | version, generated, graph source and SHA, meta (records, composition, origin/role order, providers[] {slug,name,records,placed}, years placed and all), layout {bucketChars, tileMax, searchChars}, files with bytes and SHA-256, tiles[] {id,bbox,n,bytes}, lists index | 60 KB / 15 KB |
| facts.json | start | columnar y (−999999 undated), p, o (−1 unplaced), r (−1), n, ok; exact total, composition, facets, band, matrix | 700 KB / 120 KB |
| l0.json | start | rows u (level-0 unit = first country or region in chain), d (decade), p, o, r, n, ok; proposals (place, d, n) | 1.0 MB / 250 KB |
| places.json | start | columnar key, name, gran, lat, lon, within, sameAs, sameAsStatus, geoFrom, t (tile), nOwn, nIn | 750 KB / 220 KB |
| tiles/<quadkey>.json | level ≥ 1 or place filter finer than region | rows (place, y, p, o, r, n, ok, idOff, idLen) + ids[] + props[] | 60–150 tiles ≤ 5,000 records, ~250 KB / 70 KB |
| records/<prefix>.json | ensure(ids) | {uuid: detail}; detail minus derivable kp and providerName | 4,096 files ~115 KB; ~470 MB total |
| lists/<slug>/<decade\|oj>-<k>.json | Collection cell, listing of records without a place | rows (id, y, place|−1, o, r), chunks ≤ 5,000, sorted (y, title) | ~30 MB |
| search/<key>.json | header search from 3 chars | {token: [n, [[id, title60, p, y] ×≤ 8]]} | ~10k files ~7 KB, ~70 MB |
| place-only.json | teil=ort | cells (place, p, o, r, n) | 400 KB |

Start payload S3 ≈ 2.5 MB raw, 0.6 MB gzip.

Rules:
- Bucket: bucketChars = clamp(ceil(log16(N/200)), 2, 4) (S2 2, S3 3), prefix of lowercase UUID; new refusal for non-UUID identifiers.
- Tiles: quadtree over [−180,−90,180,90] of placed coordinates, split while > tileMax 5,000 and depth < 16, empty leaves omitted, a single place above tileMax stays one tile and is flagged.
- Search fold (Python and JS identical): NFKD, drop combining marks, casefold (ß → ss); tokens [\p{L}\p{N}]{3,} minus a short DE/EN stop list; shard key first 3 folded chars, non [a-z0-9] as x-<utf8hex>; postings ≤ 8 per token (has preview desc, y asc, id) with total n; vectors in tests/site/fixtures/fold-vectors.json.
- Exactness: facts year-exact → total, facets, band, matrix exact. l0 marks decade-resolution, share of years under a cutting time filter, flagged approx. Tile rows year-exact. Country/region place filter from l0; finer place filter loads the tiles of the place's inside-set.

## 2. API contract (model.js; views never see bins)

```js
const model = await createModel({ base: "data/", transport: "worker" | "inline" });
model.meta; model.providers; model.place(key); model.placeKeys()
model.compute(state)    // sync: latest View or previous with stale:true; triggers worker
model.marks(state, win) // sync, same; win = cube.visibleWindow()
model.onChange(fn)      // one refresh per landed result
model.ensure(ids); model.record(id)
model.recordsOf(sel, state, {year, offset, limit}) // sel {unit,level}|{place}|{provider,decade|null}|{token}
model.search(q, state)  // {providers:[{slug,n}], places:[{key,n}], objects:{n, hits}}
model.placeTotals(); model.overview(); model.yearDomain()
```

- View: {seq, stale, total, composition {…, approx}, facets {origin {n[], approx[]}, role, provider, specimen}, band {placed[NB][O], unplaced[NB], placedUndated, unplacedUndated, approx}, matrix, hidden}.
- Marks: {seq, stale, level, recordLevel, units[{key, place, somewhere, country, coarse, n, o[], ok, y, y0, y1, approx}], cells, records[{key, id, place, own, unitKey, y, o, ok, spans}], rings[{key, place, unitKey, n, ok, recIds}], loading}. coarse = L0 count minus loaded tile rows of that unit0 (exact edge markers). No bins, no binVecs.
- Worker (shared/worker.js, module worker): ops init, compute, marks, records, search; replies carry seq, older dropped. Worker fetches facts, l0, tiles, lists, search; main thread fetches record buckets. aggregate.js pure, imported by golden and bench.
- state.js: HOME_WINDOW = [−25, 34, 60, 72]; URL bin= dropped, old bin=<place>-<y0> maps to offen=<unit>&jahr.

## 3. Work packages (disjoint files)

WP-A Exporter, layout, Python tests: site/build_site_data.py, new site/export_layout.py, tests/site/test_build_site_data.py, new tests/site/test_export_layout.py, new tests/site/export_view.py (reads the new layout back so old assertions stay), new tests/site/fixtures/make_store_fixture.py, new tests/site/fixtures/fold-vectors.json, new tests/site/bench/make_synthetic_graph.py, .gitignore.
1. STORE mode when <graph>/manifest.json exists: shards in order through a hashing reader into gzip; count and SHA-256 checked per shard, mismatch → Refused; entities, relations, runs from the manifest. Else legacy inputs, also *.jsonl.gz.
2. One pass: entity pass only first; each record validated once; running year min/max (placed and all); shared-image counter keyed by blake2b(preview, 8).
3. Writers: facts, l0, places columnar; buckets spooled per prefix, sorted; tiles; lists; search; place-only; manifest last; stale files removed; deterministic under SOURCE_DATE_EPOCH.
4. All refusals kept; new: non-UUID identifier.
5. Report: start payload raw and gzip, file counts, largest tile, wall time.
6. Tests: STORE = legacy byte for byte; SHA/count mismatch refused; every record in one bucket; facts = composition, l0 = placed facts, tile rows = l0 per unit0; deterministic; stub start payload under budget; fold vectors.
7. Synthetic graph: seeded, --records N, STORE layout, Zipf places (s=1.1) and 80 providers, 30 countries / 300 regions / N/40 settlements / districts, ~40 % unplaced, ~18 % undated, S2 origin and role shares, ~85 places outside Europe.

WP-B Model, worker, callers, golden, bench: site/shared/model.js, new aggregate.js, worker.js, datastore.js, fold.js; site/geo/units.js, zoom.js, index.js, listview.js; site/shared/state.js, app.js, panel.js, start.js, filterbar.js, Phase 1 search and Collection modules; band.js, matrix.js only where they read bin fields; tests/site/golden.mjs, test_golden.py, new bench.mjs, bench/synth.mjs.
1. Baseline first: golden and bench --mode legacy on the Phase-1 commit (S2, synthetic 30k/120k bins), outputs to scratchpad.
2. aggregate.js: typed columns; per row a pass bit per dimension; facet d counts rows passing all other dimensions (exact); Phase 0 rules unchanged; marks per level via unitMapper; zoom.js: country-granularity place always in:<key> (somewhere, country); L0 remainder; record level when the visible window holds ≤ RECORD_MAX.
3. model.js facade with sync cache + onChange, ensure, recordsOf, search; inline transport for Node and fallback.
4. Close the seam: geo/index.js unit keys and recordsOf, home label "Back to Europe"; panel.js recordsOf/record; app.js no bins validation, schedules on onChange, band without binSpan; start.js overview; filterbar/search placeTotals and search. grep `binVecs|binSpan|binIds|\.bins\b|openBin|recordsOf\(id` empty outside aggregate.js and model.js.
5. Golden on the new layout via inline transport with explicit windows; test_golden recounts from facts and tiles; cold = baseline warm in all 13 states, approx false for composition and facets.

WP-C Europe map drawing: site/geo/cube.js, projection.js, geo.css, site/shared/tokens.css (new --map-border), make_basemap.py only if simplification must change (no download needed).
1. Projection: drop squash, RIM, floor/core split; linear equirectangular with cos(centre lat); fromXZ always returns a coordinate; MAX_WIDTH 90; export visibleWindow().
2. Plate: window rectangle plus a 22 px rim band for edge markers; projected paths cached per (window, camera, size); coast --map-line 1 px, borders --map-border 0.8 px solid (never dashed: dashes mean LLM), rivers --map-river, hidden above 40° width; "Base map available for Europe only" outside the basemap; inset Europe with window rectangle.
3. Edge markers: marks outside the visible window summed by direction (ray from centre to rectangle, 3 slots per side + 4 corners, merged under 44 px); arrow and count; click/Enter opens a small dialog ("Northwest of the map window: 12 places, 340 records") listing units with "Zoom here" and "Expand the map window" (union ≤ 90°); in the roving focus and live region.
4. Coarse rings: country:true as solid grey ring "somewhere in …", r = clamp(sqrtScale(n), R_MIN, R_RING_MAX 22 px), count inside; with a disc at the same place r = min(R_RING_MAX + 4, max(r, rDisc + 4)); tooltip exact count and "Ort nur als Land angegeben"; coarse units drawn faint while tiles load.
5. Highlights follow openUnit, openYear, openRec; aria "Press Home to return to Europe".

Contract B↔C: Marks shape above; setData {units, cells, records, rings, level, recordLevel, openUnit, openYear, openRec, from, to, link}; cube API visibleWindow().

Sequence: after the Phase 1 commit, A, B 1–3 (synthetic data) and C in parallel; B 4 once A writes the stub layout; integration (S2 export, golden, synthetic 120k frame check, WALK, diff review, one commit). DESIGN.md written once at integration.

## 4. Acceptance

1. pytest tests/site green incl. new layout and STORE tests.
2. Golden on S2: cold = Phase-1 warm in all 13 states; approx false except marks under decade-cutting filters; marks per unit equal baseline.
3. Payload: start files ≤ 2 MB gzip, ≤ 4 MB raw; largest tile ≤ 400 KB raw (except flagged); bucket ≤ 200 KB raw.
4. Bench (Node 22) at synthetic 120k bins: compute median ≤ 20 ms, p95 ≤ 40 ms; marks ≤ 30 ms; tile parse ≤ 30 ms; legacy baseline beside.
5. Frame time (Browser pane, rAF and long-task probe, synthetic 120k): pan median ≤ 16 ms, p95 ≤ 33 ms at Europe and Graz windows; no long task > 50 ms on filter change; pan triggers no compute.
6. Walk: coast, borders, rivers visible; New York, Tokyo, Sydney as edge markers with correct counts; a record placed only at Österreich is a capped ring; unplaced records listable; keyboard reaches edge markers; no 404.

## 5. Benchmark

`node tests/site/bench.mjs --mode legacy|core [--records 30000,120000] [--bins 30000,120000] [--data site/data] [--reps 20] [--seed 1]`. synth.mjs (mulberry32) tunes places to hit --bins. Legacy builds the bins.json shape and times compute for the 13 golden states plus geoMarks at 4 windows (Europe, Austria, Graz, Graz district), --model selects the module. Core builds facts, l0, places, tiles and times aggregate.compute, aggregate.marks and one tile JSON.parse. Output JSON {mode, records, bins, rows, compute {median, p95, max}, marks, parseTile, heapUsedMB}.

## 6. Open decisions (recommendation first)

1. Payload budget gzip ≤ 2 MB, raw ≤ 4 MB at S3 (yes; delta-encode sorted columns if raw exceeds).
2. l0 at decade resolution (recommended) vs year.
3. Plain JSON relying on host compression (recommended) vs .json.gz with DecompressionStream.
4. Edge-marker click: dialog list with zoom per place (recommended) vs zoom-to-fit.
5. Rings for country level only (recommended).
6. Search objects group counts over all records, labelled "Across all records" (recommended).
7. Non-UUID ids refused (recommended) vs sha1 buckets.
8. No clamp to Europe, note outside the basemap (recommended).
9. STORE-01 manifest schema (shards[].path, records, sha256, entity file names): confirm with backend before WP-A step 1.
10. Collection table sort at scale: precomputed (y, title) per chunk, other sorts within a loaded chunk (recommended).

## 7. Risks

STORE-01 late (legacy input plus gzip fixture); synthetic skew misses Wien/Wienbibliothek (163k mostly unplaced) and oversized single-place tiles; site size at S3 ~600 MB, ~20k files vs GitHub Pages 1 GB; l0 approx vs exact sidebar under cutting time filters (tooltip must say so); worker reply races (seq, stale, one refresh per onChange); golden churn (freeze baseline first); Phase 0/1 files still moving; module workers need http (inline fallback); non-ASCII shard keys (x-hex); keyboard and screen reader for the edge-marker dialog; exporter memory at 770k (< 1 GB est.).
