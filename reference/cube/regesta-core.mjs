// Copied from regesta-assertive-edition, commit 0e9e2cfcb537f5112528308fb073bd6b021545a9:
//   js/map.js        mapProjection (verbatim)
//   js/itinerary.js  constants, the setup at the top of createCube, raw, extent, fitHeight,
//                    projector (same math; the closure state of createCube became parameters)
// MIT License, Copyright (c) 2026 Christopher Pollin. The full licence text is in
// LICENSE-regesta.txt beside this file; it applies to these copied portions.
//
// Behaviour is kept identical, including mapX and mapZ each calling unitXZ, so a point costs
// two projections, and the Math.min(...array) bounds. Only projectorParams is new: it exposes
// the numbers projector closes over, so the typed-array path can run the same camera.

export const DEG = Math.PI / 180;

export const CAMERAS = Object.freeze({
  wuerfel: { yaw: -28 * DEG, pitch: 20 * DEG },
  karte: { yaw: 0, pitch: 90 * DEG },
});
export const HEIGHT_MIN = 1.1;
export const HEIGHT_MAX = 4;
export const MARGIN = { left: 42, right: 14, top: 14, bottom: 34 };

/**
 * @param {Array<{p: string}>} points  regesta with a place of issue
 * @param {Record<string, {lo: number, la: number}>} places  places of issue by id
 */
export function mapProjection(points, places) {
  const median = (values) => [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)];
  const midLat = median(points.map((p) => places[p.p].la));
  const midLon = median(points.map((p) => places[p.p].lo));
  const k = Math.cos(midLat * DEG);
  const dist = points.map((p) => Math.hypot((places[p.p].lo - midLon) * k, places[p.p].la - midLat)).sort((a, b) => a - b);
  const core = dist[Math.floor(dist.length * 0.95)] || 1;
  /** Map units of a coordinate: the core within radius 1, north as +z. */
  const mapXZ = (lon, lat) => {
    const dx = (lon - midLon) * k;
    const dz = lat - midLat;
    const d = Math.hypot(dx, dz) / core;
    const r = d <= 1 ? d : 1 + 0.45 * Math.tanh((d - 1) / 1.2);
    const f = d ? r / d / core : 0;
    return [dx * f, dz * f];
  };
  /** Whether a coordinate lies in the undistorted core, where a base map may be drawn. */
  const inCore = (lon, lat) => Math.hypot((lon - midLon) * k, lat - midLat) <= core;
  return { midLat, midLon, k, core, mapXZ, inCore };
}

const spreadMin = (a) => Math.min(...a);
const spreadMax = (a) => Math.max(...a);

/**
 * The setup at the top of createCube. The spread bounds throw a RangeError above a few
 * hundred thousand values (bench-node.mjs measures where), so callers with larger N pass
 * loop-based min/max; with the defaults the behaviour is the original one.
 */
export function cubeSetup(points, places, { min = spreadMin, max = spreadMax } = {}) {
  const proj = mapProjection(points, places);
  const unitXZ = proj.mapXZ;
  const mapX = (lon, lat) => unitXZ(lon, lat)[0] * 1.25;
  const mapZ = (lon, lat) => unitXZ(lon, lat)[1] * 1.25;
  const first = Math.floor(min(points.map((p) => p.y)));
  const last = Math.floor(max(points.map((p) => p.y)));
  const xs = points.map((p) => mapX(places[p.p].lo, places[p.p].la));
  const zs = points.map((p) => mapZ(places[p.p].lo, places[p.p].la));
  const pad = 0.05;
  const box = { x0: min(xs) - pad, x1: max(xs) + pad, z0: min(zs) - pad, z1: max(zs) + pad };
  const corners = [
    [box.x0, box.z0],
    [box.x1, box.z0],
    [box.x1, box.z1],
    [box.x0, box.z1],
  ];
  const cube = { proj, unitXZ, mapX, mapZ, first, last, box, corners, height: 3.2 };
  cube.toY = (year) => ((year - first) / (last + 1 - first) - 0.5) * cube.height;
  return cube;
}

/** Projected corners of the content box for a camera, unscaled. */
export function raw(yaw, pitch) {
  const [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)];
  return (x, y, zz) => {
    const xr = x * cy + zz * sy;
    const zr = -x * sy + zz * cy;
    return { x: xr, y: -(y * cp + zr * sp), depth: zr * cp - y * sp };
  };
}

export function extent(project, h_, corners) {
  const pts = [];
  for (const [x, zz] of corners) for (const y of [-h_ / 2, h_ / 2]) pts.push(project(x, y, zz));
  const xs_ = pts.map((c) => c.x);
  const ys_ = pts.map((c) => c.y);
  return { x0: Math.min(...xs_), x1: Math.max(...xs_), y0: Math.min(...ys_), y1: Math.max(...ys_) };
}

/** The time height that gives the oblique view the proportions of the drawing area. */
export function fitHeight(scene, corners) {
  const aw = scene.width - MARGIN.left - MARGIN.right;
  const ah = scene.height - MARGIN.top - MARGIN.bottom;
  const cam = CAMERAS.wuerfel;
  const project = raw(cam.yaw, cam.pitch);
  const flat = extent(project, 0, corners);
  const wide = flat.x1 - flat.x0;
  const floorDepth = flat.y1 - flat.y0;
  const want = (wide * ah) / aw - floorDepth;
  return Math.min(HEIGHT_MAX, Math.max(HEIGHT_MIN, want / Math.cos(cam.pitch)));
}

export function projector(scene, view, corners, height) {
  const { width, height: H } = scene;
  const { yaw, pitch, zoom: z } = view;
  const project = raw(yaw, pitch);
  const e = extent(project, height, corners);
  const aw = width - MARGIN.left - MARGIN.right;
  const ah = H - MARGIN.top - MARGIN.bottom;
  const base = Math.min(aw / (e.x1 - e.x0), ah / (e.y1 - e.y0)) * z;
  const midX = MARGIN.left + aw / 2 - base * ((e.x0 + e.x1) / 2);
  const midY = MARGIN.top + ah / 2 - base * ((e.y0 + e.y1) / 2);
  return (x, y, zz) => {
    const p = project(x, y, zz);
    return { x: midX + base * p.x, y: midY + base * p.y, depth: p.depth };
  };
}

/** Benchmark addition: the scalars projector closes over, for flat loops and shaders. */
export function projectorParams(scene, view, corners, height) {
  const { width, height: H } = scene;
  const { yaw, pitch, zoom: z } = view;
  const e = extent(raw(yaw, pitch), height, corners);
  const aw = width - MARGIN.left - MARGIN.right;
  const ah = H - MARGIN.top - MARGIN.bottom;
  const base = Math.min(aw / (e.x1 - e.x0), ah / (e.y1 - e.y0)) * z;
  return {
    cy: Math.cos(yaw),
    sy: Math.sin(yaw),
    cp: Math.cos(pitch),
    sp: Math.sin(pitch),
    base,
    midX: MARGIN.left + aw / 2 - base * ((e.x0 + e.x1) / 2),
    midY: MARGIN.top + ah / 2 - base * ((e.y0 + e.y1) / 2),
  };
}
