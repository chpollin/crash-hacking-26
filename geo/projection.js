/**
 * The floor of the cube: a fixed geographic window, by default Europe (operator's
 * decision), drawn equirectangular around its centre with the longitude scaled by the cosine
 * of the centre latitude. Inside the window the map is undistorted; places outside it are
 * compressed into a rim around it (after the core and compression of regesta js/map.js, with
 * the window as the core instead of the 95 % data core), so a far place stays visible at the
 * edge in its direction without shrinking the window. Each axis is compressed on its own, so
 * the floor stays a rectangle.
 */

const DEG = Math.PI / 180;
/** Width of the rim, as a share of the window's half-width. */
export const RIM = 0.14;
/** Smallest window width in degrees (a building block in a city), largest (a continent). */
const MIN_WIDTH = 0.004;
const MAX_WIDTH = 120;

/** Assign an outside place to one compass sector; each record contributes exactly once. */
export function outsideDirection([west, south, east, north], lon, lat) {
  const horizontal = lon < west ? "W" : lon > east ? "E" : "";
  const vertical = lat < south ? "S" : lat > north ? "N" : "";
  return vertical + horizontal;
}

/** @param {number[]} win  [lon0, lat0, lon1, lat1] */
export function createProjection(win) {
  const [lon0, lat0, lon1, lat1] = win;
  const cLon = (lon0 + lon1) / 2;
  const cLat = (lat0 + lat1) / 2;
  const k = Math.cos(cLat * DEG);
  const hx = ((lon1 - lon0) / 2) * k;
  const hz = (lat1 - lat0) / 2;
  const S = Math.max(hx, hz);
  const squash = (t) => {
    const a = Math.abs(t);
    return a <= 1 ? t : Math.sign(t) * (1 + RIM * Math.tanh((a - 1) / 2));
  };
  /** Map units of a coordinate, x east, z north; the window spans at most ±1. */
  const toXZ = (lon, lat) => [(squash(((lon - cLon) * k) / hx) * hx) / S, (squash((lat - cLat) / hz) * hz) / S];
  const linearXZ = (lon, lat) => [((lon - cLon) * k) / S, (lat - cLat) / S];
  /** Coordinate of map units inside the window; null in the rim or beyond the floor. */
  const fromXZ = (x, z) => {
    const u = (x * S) / hx;
    const v = (z * S) / hz;
    if (Math.abs(u) > 1 || Math.abs(v) > 1) return null;
    return [cLon + (u * hx) / k, cLat + v * hz];
  };
  const inside = (lon, lat) => lon >= lon0 && lon <= lon1 && lat >= lat0 && lat <= lat1;
  const rect = (f) => [
    [(-f * hx) / S, (-f * hz) / S],
    [(f * hx) / S, (-f * hz) / S],
    [(f * hx) / S, (f * hz) / S],
    [(-f * hx) / S, (f * hz) / S],
  ];
  return { win, toXZ, linearXZ, fromXZ, inside, floor: rect(1 + RIM), core: rect(1), width: lon1 - lon0 };
}

/** Expand the smaller map dimension to the viewport, staying inside geographic bounds. */
export function fitMapWindow(win, aspect) {
  const [west, south, east, north] = win;
  const cosine = Math.cos((south + north) * DEG / 2);
  const dx = east - west;
  const dy = north - south;
  if (dx * cosine < dy * aspect) {
    const pad = Math.min((dy * aspect / cosine - dx) / 2, west + 180, 180 - east);
    return [west - pad, south, east + pad, north];
  }
  const pad = Math.min((dx * cosine / aspect - dy) / 2, south + 90, 90 - north);
  return [west, south - pad, east, north + pad];
}

/** The window scaled by factor f around an anchor coordinate, within the width bounds. */
export function zoomWindow(win, f, anchor) {
  const [lon0, lat0, lon1, lat1] = win;
  const w = lon1 - lon0;
  const g = Math.min(MAX_WIDTH / w, Math.max(MIN_WIDTH / w, f));
  const [aLon, aLat] = anchor ?? [(lon0 + lon1) / 2, (lat0 + lat1) / 2];
  const next = [aLon + (lon0 - aLon) * g, aLat + (lat0 - aLat) * g, aLon + (lon1 - aLon) * g, aLat + (lat1 - aLat) * g];
  return clampWindow(next);
}

function clampWindow([lon0, lat0, lon1, lat1]) {
  const shift = (a, b, lo, hi) => (a < lo ? [lo, Math.min(hi, b + lo - a)] : b > hi ? [Math.max(lo, a - (b - hi)), hi] : [a, b]);
  [lon0, lon1] = shift(lon0, lon1, -180, 180);
  [lat0, lat1] = shift(lat0, lat1, -85, 85);
  return [lon0, lat0, lon1, lat1];
}

/** Window widths in degrees that show a place of a granularity with its neighbourhood. */
const WIDTH_BY_GRANULARITY = { country: 14, region: 4, settlement: 0.35, district: 0.06, street: 0.02, building: 0.008, address: 0.008 };

/** A square window (in map units) centred on a place, sized by its granularity. */
export function windowAround(place) {
  const w = WIDTH_BY_GRANULARITY[place.granularity] ?? 0.35;
  const k = Math.cos(place.lat * DEG);
  const hLat = (w * k) / 2;
  return clampWindow([place.lon - w / 2, place.lat - hLat, place.lon + w / 2, place.lat + hLat]);
}
