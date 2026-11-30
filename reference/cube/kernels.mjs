// The measured kernels, shared by bench-node.mjs and bench-browser.mjs so both environments
// time the same code. Regesta-style kernels mirror js/itinerary.js (update, nearest, relate);
// the typed-array and grid kernels are the candidate replacements.

export const HIT_RADIUS2 = 64;
export const GRID_CELL = 16;

/** update(): screen = points.map(pt(...)), where mapX and mapZ each project the place. */
export function projectRegesta(points, places, cube, P) {
  const { mapX, mapZ, toY } = cube;
  const pt = (lon, lat, year) => P(mapX(lon, lat), toY(year), mapZ(lon, lat));
  return points.map((p) => pt(places[p.p].lo, places[p.p].la, p.y));
}

/** Floor coordinates once per place and the time coordinate once per point. */
export function typedFloor(data, cube) {
  const fx = new Float32Array(data.P);
  const fz = new Float32Array(data.P);
  for (let k = 0; k < data.P; k++) {
    const [x, z] = cube.unitXZ(data.placeLon[k], data.placeLat[k]);
    fx[k] = x * 1.25;
    fz[k] = z * 1.25;
  }
  const py = new Float32Array(data.n);
  for (let i = 0; i < data.n; i++) py[i] = cube.toY(data.year[i]);
  return { fx, fz, py };
}

/** The camera only: the rotation of raw() and the scaling of projector(), into sx, sy. */
export function projectTyped(floor, place, n, q, sx, sy) {
  const { fx, fz, py } = floor;
  const { cy, sy: syaw, cp, sp, base, midX, midY } = q;
  for (let i = 0; i < n; i++) {
    const k = place[i];
    const x = fx[k];
    const z = fz[k];
    const zr = -x * syaw + z * cy;
    sx[i] = midX + base * (x * cy + z * syaw);
    sy[i] = midY - base * (py[i] * cp + zr * sp);
  }
}

/** nearest(): forEach over all points, isOn per point, strictly within 8 px. */
export function nearestRegesta(points, screen, x, y, isOn) {
  let best = null;
  let dist = HIT_RADIUS2;
  points.forEach((p, i) => {
    if (!isOn(p)) return;
    const d = (screen[i].x - x) ** 2 + (screen[i].y - y) ** 2;
    if (d < dist) {
      dist = d;
      best = i;
    }
  });
  return best;
}

export function nearestTyped(sx, sy, on, n, x, y) {
  let best = -1;
  let dist = HIT_RADIUS2;
  for (let i = 0; i < n; i++) {
    if (!on[i]) continue;
    const dx = sx[i] - x;
    const dy = sy[i] - y;
    const d = dx * dx + dy * dy;
    if (d < dist) {
      dist = d;
      best = i;
    }
  }
  return best;
}

/** A uniform screen grid in counting-sort layout; buffers are allocated once per N. */
export function createGrid(n, width, height, cell = GRID_CELL) {
  const cols = Math.ceil(width / cell);
  const rows = Math.ceil(height / cell);
  return { cell, cols, rows, start: new Int32Array(cols * rows + 1), items: new Uint32Array(n), cellOf: new Int32Array(n), n };
}

export function buildGrid(g, sx, sy, on) {
  const { cell, cols, rows, start, items, cellOf, n } = g;
  start.fill(0);
  // Points off the drawing area or switched off cannot be pointed at, so they stay out.
  for (let i = 0; i < n; i++) {
    const cx = Math.floor(sx[i] / cell);
    const cy = Math.floor(sy[i] / cell);
    if (!on[i] || cx < 0 || cy < 0 || cx >= cols || cy >= rows) {
      cellOf[i] = -1;
      continue;
    }
    const c = cy * cols + cx;
    cellOf[i] = c;
    start[c + 1]++;
  }
  for (let c = 0; c < cols * rows; c++) start[c + 1] += start[c];
  const fill = start.slice(0, cols * rows);
  for (let i = 0; i < n; i++) {
    const c = cellOf[i];
    if (c >= 0) items[fill[c]++] = i;
  }
}

/** The radius (8 px) is below the cell size, so the 3 x 3 neighbourhood suffices. */
export function nearestGrid(g, sx, sy, x, y) {
  const { cell, cols, rows, start, items } = g;
  const cx = Math.floor(x / cell);
  const cy = Math.floor(y / cell);
  let best = -1;
  let dist = HIT_RADIUS2;
  for (let gy = Math.max(0, cy - 1); gy <= Math.min(rows - 1, cy + 1); gy++) {
    for (let gx = Math.max(0, cx - 1); gx <= Math.min(cols - 1, cx + 1); gx++) {
      const c = gy * cols + gx;
      for (let s = start[c]; s < start[c + 1]; s++) {
        const i = items[s];
        const dx = sx[i] - x;
        const dy = sy[i] - y;
        const d = dx * dx + dy * dy;
        // Ties go to the lower index, as in the linear scans.
        if (d < dist || (d === dist && i < best)) {
          dist = d;
          best = i;
        }
      }
    }
  }
  return best;
}

/** relate(): the same-place part, a scan over all points into a Set. */
export function relateLinear(points, i) {
  const p = points[i];
  const place = new Set();
  points.forEach((x, j) => x.p === p.p && j !== i && place.add(j));
  return place;
}

/** place -> point indices in CSR layout, built once. */
export function buildPlaceIndex(place, n, P) {
  const start = new Uint32Array(P + 1);
  for (let i = 0; i < n; i++) start[place[i] + 1]++;
  for (let k = 0; k < P; k++) start[k + 1] += start[k];
  const fill = start.slice(0, P);
  const items = new Uint32Array(n);
  for (let i = 0; i < n; i++) items[fill[place[i]]++] = i;
  return { start, items };
}

export function relateIndexed(idx, place, i) {
  const k = place[i];
  return idx.items.subarray(idx.start[k], idx.start[k + 1]);
}

export function minMaxLoop(a) {
  let lo = Infinity;
  let hi = -Infinity;
  for (let i = 0; i < a.length; i++) {
    const v = a[i];
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  return [lo, hi];
}

/** Pointer positions: half on drawn points with jitter (hits), half anywhere (mostly misses). */
export function pointerPositions(rand, count, sx, sy, n, width, height) {
  const xs = new Float64Array(count);
  const ys = new Float64Array(count);
  for (let q = 0; q < count; q++) {
    if (q % 2 === 0) {
      const i = Math.floor(rand() * n);
      xs[q] = sx[i] + (rand() - 0.5) * 10;
      ys[q] = sy[i] + (rand() - 0.5) * 10;
    } else {
      xs[q] = rand() * width;
      ys[q] = rand() * height;
    }
  }
  return { xs, ys };
}

export function median(values) {
  const s = [...values].sort((a, b) => a - b);
  return s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
}

export function quantile(values, q) {
  const s = [...values].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor(q * s.length))];
}
