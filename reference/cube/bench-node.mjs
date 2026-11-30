// Pure-JS cost of the cube's per-frame and per-pointer work as N grows.
// Run: node reference/cube/bench-node.mjs [--quick]
import os from "node:os";
import { writeFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { synth, SEED, mulberry32, checksum } from "./synth.mjs";
import { CAMERAS, DEG, mapProjection, cubeSetup, fitHeight, projector, projectorParams } from "./regesta-core.mjs";
import {
  projectRegesta, typedFloor, projectTyped, nearestRegesta, nearestTyped, createGrid, buildGrid,
  nearestGrid, relateLinear, buildPlaceIndex, relateIndexed, minMaxLoop, pointerPositions, median,
} from "./kernels.mjs";

const QUICK = process.argv.includes("--quick");
const NS = QUICK ? [1e3, 1e4, 1e5] : [1e3, 2e3, 5e3, 1e4, 2e4, 5e4, 1e5, 2.23e5, 7.7e5];
const RUNS = QUICK ? 7 : 9;
const WARM = 2;
const QUERIES = 100;
const RELATE_QUERIES = 20;
const SCENE = { width: 1280, height: 800 };
const YAW_STEP = 0.5 * DEG;

/**
 * Median and mean of RUNS timed calls after at least WARM untimed ones; short kernels warm up
 * for 100 ms so the optimising compiler has run before timing starts. fn gets the run index.
 */
function time(fn, perCall = 1) {
  const w0 = performance.now();
  for (let w = 0; w < WARM || (w < 200 && performance.now() - w0 < 100); w++) fn(-1 - w);
  const runs = [];
  for (let r = 0; r < RUNS; r++) {
    const t0 = performance.now();
    fn(r);
    runs.push((performance.now() - t0) / perCall);
  }
  return { median: median(runs), mean: runs.reduce((a, b) => a + b, 0) / runs.length, min: Math.min(...runs), runs };
}

function throwsSpread(fn, n) {
  const a = new Array(n).fill(1);
  try {
    fn(...a);
    return false;
  } catch (e) {
    if (e instanceof RangeError) return true;
    throw e;
  }
}

/** Smallest n at which fn(...array) throws RangeError, or null if 2e6 still works. */
function spreadThreshold(fn, limit = 2e6) {
  if (!throwsSpread(fn, limit)) return null;
  let lo = 1;
  let hi = limit;
  while (hi - lo > 1) {
    const mid = Math.floor((lo + hi) / 2);
    if (throwsSpread(fn, mid)) hi = mid;
    else lo = mid;
  }
  return hi;
}

const threshold = { min: spreadThreshold(Math.min), max: spreadThreshold(Math.max) };
// Re-check, since the limit depends on the stack in use at the call site.
threshold.minRecheck = spreadThreshold(Math.min);
threshold.maxRecheck = spreadThreshold(Math.max);
const spreadLimit = Math.min(threshold.min ?? Infinity, threshold.max ?? Infinity);

const loopBounds = { min: (a) => minMaxLoop(a)[0], max: (a) => minMaxLoop(a)[1] };
const results = [];

for (const N of NS) {
  const n = Math.round(N);
  const data = synth(n);
  const { points, places } = data;
  // Above the spread limit the original setup would throw; the loop bounds give the same values.
  const cube = cubeSetup(points, places, n < spreadLimit ? {} : loopBounds);
  cube.height = fitHeight(SCENE, cube.corners);
  const view = { yaw: CAMERAS.wuerfel.yaw, pitch: CAMERAS.wuerfel.pitch, zoom: 1 };
  const row = { n, places: data.P, checksum: checksum(data), setupBounds: n < spreadLimit ? "spread" : "loop" };

  row.mapProjection = time(() => mapProjection(points, places));

  row.frameRegesta = time((r) => {
    const P = projector(SCENE, { ...view, yaw: view.yaw + r * YAW_STEP }, cube.corners, cube.height);
    return projectRegesta(points, places, cube, P);
  });

  const t0 = performance.now();
  const floor = typedFloor(data, cube);
  row.typedSetup = performance.now() - t0;
  const sx = new Float32Array(n);
  const sy = new Float32Array(n);
  row.frameTyped = time((r) => {
    const q = projectorParams(SCENE, { ...view, yaw: view.yaw + r * YAW_STEP }, cube.corners, cube.height);
    projectTyped(floor, data.place, n, q, sx, sy);
  });

  // One fixed view for the hit tests and the agreement check.
  const P = projector(SCENE, view, cube.corners, cube.height);
  const screen = projectRegesta(points, places, cube, P);
  projectTyped(floor, data.place, n, projectorParams(SCENE, view, cube.corners, cube.height), sx, sy);
  let maxDiff = 0;
  for (let i = 0; i < n; i++) maxDiff = Math.max(maxDiff, Math.abs(screen[i].x - sx[i]), Math.abs(screen[i].y - sy[i]));
  row.typedVsRegestaMaxPx = maxDiff;

  const pos = pointerPositions(mulberry32(SEED ^ n), QUERIES, sx, sy, n, SCENE.width, SCENE.height);
  const isOn = (p) => p.on;
  const hitsR = [];
  const hitsT = [];
  const hitsG = [];
  row.hitRegesta = time(() => {
    for (let q = 0; q < QUERIES; q++) hitsR[q] = nearestRegesta(points, screen, pos.xs[q], pos.ys[q], isOn);
  }, QUERIES);
  row.hitTyped = time(() => {
    for (let q = 0; q < QUERIES; q++) hitsT[q] = nearestTyped(sx, sy, data.on, n, pos.xs[q], pos.ys[q]);
  }, QUERIES);
  const grid = createGrid(n, SCENE.width, SCENE.height);
  row.gridBuild = time(() => buildGrid(grid, sx, sy, data.on));
  row.gridQuery = time(() => {
    for (let q = 0; q < QUERIES; q++) hitsG[q] = nearestGrid(grid, sx, sy, pos.xs[q], pos.ys[q]);
  }, QUERIES);
  row.hitAgreement = {
    queries: QUERIES,
    hits: hitsT.filter((h) => h >= 0).length,
    gridEqualsTyped: hitsG.every((h, q) => h === hitsT[q]),
    typedEqualsRegesta: hitsT.filter((h, q) => (h < 0 ? null : h) === hitsR[q]).length,
  };

  const rq = mulberry32(SEED + n);
  const relIdx = Array.from({ length: RELATE_QUERIES }, () => Math.floor(rq() * n));
  let relSizes = 0;
  row.relateLinear = time(() => {
    relSizes = 0;
    for (const i of relIdx) relSizes += relateLinear(points, i).size;
  }, RELATE_QUERIES);
  let idx;
  row.placeIndexBuild = time(() => (idx = buildPlaceIndex(data.place, n, data.P)));
  let idxSizes = 0;
  row.placeIndexQuery = time(() => {
    idxSizes = 0;
    for (const i of relIdx) idxSizes += relateIndexed(idx, data.place, i).length - 1;
  }, RELATE_QUERIES);
  row.relateAgreement = relSizes === idxSizes;
  row.relateMeanSize = relSizes / RELATE_QUERIES;

  const ys = points.map((p) => p.y);
  row.minMaxLoop = time(() => minMaxLoop(ys));
  row.minMaxSpread = n < spreadLimit ? time(() => [Math.min(...ys), Math.max(...ys)]) : "throws";

  results.push(row);
  process.stderr.write(`done N=${n}\n`);
}

const ms = (v) => (typeof v === "string" ? v : v.median < 0.01 ? `${(v.median * 1000).toFixed(2)}us` : `${v.median.toPrecision(3)}`);
const cols = [
  ["N", (r) => String(r.n)],
  ["places", (r) => String(r.places)],
  ["mapProj", (r) => ms(r.mapProjection)],
  ["frameReg", (r) => ms(r.frameRegesta)],
  ["frameTyp", (r) => ms(r.frameTyped)],
  ["hitReg/q", (r) => ms(r.hitRegesta)],
  ["hitTyp/q", (r) => ms(r.hitTyped)],
  ["gridBld", (r) => ms(r.gridBuild)],
  ["grid/q", (r) => ms(r.gridQuery)],
  ["relLin/q", (r) => ms(r.relateLinear)],
  ["idxBld", (r) => ms(r.placeIndexBuild)],
  ["idx/q", (r) => ms(r.placeIndexQuery)],
  ["mmLoop", (r) => ms(r.minMaxLoop)],
  ["mmSpread", (r) => ms(r.minMaxSpread)],
];
const table = [cols.map((c) => c[0]), ...results.map((r) => cols.map((c) => c[1](r)))];
const widths = cols.map((_, j) => Math.max(...table.map((row) => row[j].length)));
console.log(`Median ms over ${RUNS} runs after >= ${WARM} warm-up calls (100 ms budget) (us where marked); /q = per pointer query or relate call`);
for (const row of table) console.log(row.map((c, j) => c.padStart(widths[j])).join("  "));
console.log(`Math.min(...a) throws RangeError from n = ${threshold.min ?? "> 2e6"} (recheck ${threshold.minRecheck}); Math.max from n = ${threshold.max ?? "> 2e6"} (recheck ${threshold.maxRecheck})`);
for (const r of results) {
  console.log(`N=${r.n}: typed vs regesta max ${r.typedVsRegestaMaxPx.toExponential(2)} px; hits ${r.hitAgreement.hits}/${QUERIES}, grid==typed ${r.hitAgreement.gridEqualsTyped}, typed==regesta ${r.hitAgreement.typedEqualsRegesta}/${QUERIES}; relate agree ${r.relateAgreement} (mean same-place ${r.relateMeanSize.toFixed(0)}); typed setup ${r.typedSetup.toPrecision(3)} ms; setup bounds ${r.setupBounds}`);
}

const out = {
  kind: "node",
  date: new Date().toISOString(),
  quick: QUICK,
  node: process.version,
  v8: process.versions.v8,
  platform: `${process.platform} ${os.release()} ${process.arch}`,
  cpu: os.cpus()[0].model,
  cores: os.cpus().length,
  seed: SEED,
  runs: RUNS,
  warmup: WARM,
  queriesPerRun: QUERIES,
  relateQueriesPerRun: RELATE_QUERIES,
  scene: SCENE,
  yawStepDeg: 0.5,
  units: "ms; hit*, grid query, relate*, placeIndexQuery are per call",
  spreadThreshold: threshold,
  results,
};
const dir = join(dirname(fileURLToPath(import.meta.url)), "results");
mkdirSync(dir, { recursive: true });
const file = join(dir, `node-${out.date.slice(0, 10)}${QUICK ? "-quick" : ""}.json`);
writeFileSync(file, JSON.stringify(out, null, 1));
console.log(`wrote ${file}`);
