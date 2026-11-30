// Deterministic synthetic points for the space-time cube benchmark. Not Kulturpool data: the
// shape (Zipf-like place popularity, a Central European core, a few far places, years skewed
// to the present) only imitates the clustering a real harvest shows.

export const SEED = 0x6b756c74;
export const ZIPF_EXPONENT = 1.1;
export const ON_SHARE = 0.7;
export const OUTSIDE_SHARE = 0.03;

export function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const placeCount = (n) => Math.max(1, Math.min(20000, Math.round(n / 8)));

/**
 * @param {number} n  number of points
 * @param {{seed?: number, objects?: boolean}} [opts]  objects: false skips the regesta-style
 *   object arrays, which the WebGL and canvas paths do not need.
 */
export function synth(n, opts = {}) {
  const seed = opts.seed ?? SEED;
  const withObjects = opts.objects ?? true;
  const rand = mulberry32(seed);
  const P = placeCount(n);

  const placeLon = new Float32Array(P);
  const placeLat = new Float32Array(P);
  for (let k = 0; k < P; k++) {
    if (rand() < OUTSIDE_SHARE) {
      placeLon[k] = -10 + 50 * rand();
      placeLat[k] = 35 + 30 * rand();
    } else {
      placeLon[k] = 5 + 15 * rand();
      placeLat[k] = 45 + 10.5 * rand();
    }
  }

  // Place k has rank k+1; positions are random, so rank and location are independent.
  const cum = new Float64Array(P);
  let total = 0;
  for (let k = 0; k < P; k++) {
    total += 1 / Math.pow(k + 1, ZIPF_EXPONENT);
    cum[k] = total;
  }

  const lon = new Float32Array(n);
  const lat = new Float32Array(n);
  const year = new Float32Array(n);
  const place = new Uint32Array(n);
  const on = new Uint8Array(n);
  const line = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const target = rand() * total;
    let lo = 0;
    let hi = P - 1;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (cum[mid] < target) lo = mid + 1;
      else hi = mid;
    }
    place[i] = lo;
    lon[i] = placeLon[lo];
    lat[i] = placeLat[lo];
    const u = rand();
    year[i] = 2025 - 625 * u * u;
    on[i] = rand() < ON_SHARE ? 1 : 0;
    line[i] = rand() < 0.8 ? 1 : 0;
  }

  const data = { n, P, seed, lon, lat, year, place, on, line, placeLon, placeLat };
  if (withObjects) {
    // The regesta shapes: points {p, y, line} with string place ids, places {id: {lo, la, n}}.
    const ids = Array.from({ length: P }, (_, k) => `p${k}`);
    const places = {};
    for (let k = 0; k < P; k++) places[ids[k]] = { lo: placeLon[k], la: placeLat[k], n: 0 };
    const points = new Array(n);
    for (let i = 0; i < n; i++) {
      const id = ids[place[i]];
      places[id].n++;
      points[i] = { p: id, y: year[i], line: line[i] === 1, on: on[i] === 1 };
    }
    data.points = points;
    data.places = places;
  }
  return data;
}

/** FNV-1a over the bytes of the typed arrays, as a determinism check. */
export function checksum(data) {
  let h = 0x811c9dc5;
  for (const arr of [data.lon, data.lat, data.year, data.place, data.on, data.line]) {
    const bytes = new Uint8Array(arr.buffer, arr.byteOffset, arr.byteLength);
    for (let i = 0; i < bytes.length; i++) h = Math.imul(h ^ bytes[i], 0x01000193);
  }
  return (h >>> 0).toString(16).padStart(8, "0");
}

const isMain = typeof process !== "undefined" && process.argv[1] && import.meta.url === new URL(`file:///${process.argv[1].replace(/\\/g, "/").replace(/^\//, "")}`).href;
if (isMain) {
  const n = Number(process.argv[2] ?? 100000);
  const d = synth(n, { objects: false });
  const outside = Array.from(d.placeLon).filter((lo, k) => lo < 5 || lo > 20 || d.placeLat[k] < 45 || d.placeLat[k] > 55.5).length;
  const onShare = d.on.reduce((a, b) => a + b, 0) / n;
  console.log(JSON.stringify({ n, places: d.P, seed: d.seed, checksum: checksum(d), placesOutsideCore: outside, onShare: +onShare.toFixed(4) }));
}
