/**
 * Shared data and drawing helpers of the three text-free design variants.
 *
 * Data are real: the Graz Museum stub (site/data/bins.json and its record files, coordinates
 * from Wikidata) for the marks, and the counts of all OPEN records per provider and decade
 * (data/site/prototype/open-agg.json) for the time views. Nothing is invented; the map shows
 * the stub while the time views show the national holding, as the design brief accepts.
 *
 * Text is never rendered: every label becomes rounded bars whose width follows the length of
 * the real or planned label string, so density can be judged without reading.
 */
export { createProjection } from "../js/projection.js";

// Floor window on the Graz old town: the six old-town places lie within 450 m and only separate
// in a window this tight; Graz-Lend and Graz-Jakomini fall into the compressed rim.
export const GRAZ = [15.432, 47.066, 15.448, 47.078];
/** Graticule segments inside a window, every step degrees. */
export function graticule([lon0, lat0, lon1, lat1], step) {
  const out = [];
  for (let lon = Math.ceil(lon0 / step) * step; lon < lon1; lon += step) out.push([[lon, lat0], [lon, lat1]]);
  for (let lat = Math.ceil(lat0 / step) * step; lat < lat1; lat += step) out.push([[lon0, lat], [lon1, lat]]);
  return out;
}
export const EUROPE = [5, 45, 20, 55.5];
export const ORIGINS = ["institution", "authority", "agent"];
const DEG = Math.PI / 180;

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

const originIndex = (o) => (o === "institution" ? 0 : o === "authority" ? 1 : 2);

export async function loadData() {
  const [bins, agg, basemap] = await Promise.all([
    getJSON("../data/bins.json"),
    getJSON("../../data/site/prototype/open-agg.json"),
    getJSON("../assets/basemap.json").catch(() => null),
  ]);
  const files = await Promise.all(bins.bins.map((b) => getJSON(`../data/bins/${b.id}.json`)));
  const records = files.flatMap((f) => f.records);
  const byKey = new Map();
  for (const r of records) {
    const key = `${r.placement.place}|${r.y}`;
    let g = byKey.get(key);
    if (!g) {
      g = { id: key, place: r.placement.place, year: r.y, n: 0, o: [0, 0, 0], records: [] };
      byKey.set(key, g);
    }
    g.n++;
    g.o[originIndex(r.placement.origin)]++;
    g.records.push(r);
  }
  const groups = [...byKey.values()];
  const placeN = {};
  for (const g of groups) placeN[g.place] = (placeN[g.place] ?? 0) + g.n;
  return { places: bins.places, meta: bins.meta, groups, records, placeN, time: foldTime(agg), basemap };
}

/** The group shown in the detail state: the largest one that mixes origins, else the largest. */
export function featuredGroup(groups) {
  const mixed = groups.filter((g) => g.o.filter(Boolean).length > 1).sort((a, b) => b.n - a.n);
  return mixed[0] ?? [...groups].sort((a, b) => b.n - a.n)[0];
}

/** Providers by size; decades 1400–2020 plus one "earlier" bin; undated apart. */
export const PROVIDER_TONES = 6;
export function foldTime(agg) {
  const provs = Object.entries(agg.providers)
    .map(([name, v]) => ({ name, ...v }))
    .sort((a, b) => b.records - a.records);
  const decades = [{ key: "earlier", y0: null }];
  for (let y = 1400; y <= 2020; y += 10) decades.push({ key: y, y0: y });
  for (const d of decades) {
    d.by = provs.map(() => [0, 0]);
    d.place = 0;
    d.none = 0;
  }
  const undated = { by: provs.map(() => [0, 0]), place: 0, none: 0 };
  provs.forEach((p, i) => {
    for (const [k, [a, b]] of Object.entries(p.decades)) {
      const y = Number(k);
      const d = decades[y < 1400 ? 0 : (y - 1400) / 10 + 1];
      d.by[i][0] += a;
      d.by[i][1] += b;
      d.place += a;
      d.none += b;
    }
    undated.by[i][0] += p.undated[0];
    undated.by[i][1] += p.undated[1];
    undated.place += p.undated[0];
    undated.none += p.undated[1];
  });
  const datedPlace = decades.reduce((s, d) => s + d.place, 0);
  const datedNone = decades.reduce((s, d) => s + d.none, 0);
  const all = provs.reduce((s, p) => s + p.records, 0);
  const maxNone = Math.max(...decades.map((d) => d.none));
  const maxPlace = Math.max(...decades.map((d) => d.place));
  return { provs, decades, undated, totals: { datedPlace, datedNone, undPlace: undated.place, undNone: undated.none, all }, maxNone, maxPlace };
}

/** Provider tone index: the six largest providers get their own grey, the rest share one. */
export const toneOf = (i) => Math.min(i, PROVIDER_TONES);

/**
 * Vertical time scale shared by cube and time views: 0 is the floor, 1 the top. Before 1400
 * one slot; 1400–1800 compressed into 15 %; 1800–2030 linear in the rest, where nearly all
 * records lie. A break mark at 1800 shows the change of scale.
 */
export const T_EARLY = [0, 0.028];
export const T_BREAK = 0.2;
export function tOfYear(y) {
  if (y < 1400) return (T_EARLY[0] + T_EARLY[1]) / 2;
  if (y < 1800) return 0.04 + ((y - 1400) / 400) * (T_BREAK - 0.04);
  return T_BREAK + ((y - 1800) / 230) * (1 - T_BREAK);
}
export function tOfDecade(d) {
  if (d.key === "earlier") return T_EARLY;
  return [tOfYear(d.y0), tOfYear(d.y0 + 10)];
}

/** Orthographic camera of the regesta cube, ported from site/js/cube.js. */
export function raw(yaw, pitch) {
  const [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)];
  return (x, y, z) => {
    const xr = x * cy + z * sy;
    const zr = -x * sy + z * cy;
    return { x: xr, y: -(y * cp + zr * sp), depth: zr * cp - y * sp };
  };
}
export const CAM_OBLIQUE = { yaw: -28 * DEG, pitch: 22 * DEG };

/** A screen projector fitted so that the given world points fill the box. */
export function fitProjector(project, points, box) {
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const [x, y, z] of points) {
    const p = project(x, y, z);
    x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
  }
  const s = Math.min(box.w / (x1 - x0), box.h / (y1 - y0));
  const mx = box.x + box.w / 2 - (s * (x0 + x1)) / 2;
  const my = box.y + box.h / 2 - (s * (y0 + y1)) / 2;
  const P = (x, y, z) => {
    const p = project(x, y, z);
    return { x: mx + s * p.x, y: my + s * p.y, depth: p.depth };
  };
  return Object.assign(P, { s });
}

/** Reads a custom property of the page. */
export const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/** A canvas that follows its box size at device resolution; draw(ctx, w, h) on every resize. */
export function sizedCanvas(canvas, draw) {
  const ctx = canvas.getContext("2d");
  const run = () => {
    const r = canvas.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(r.width * dpr);
    canvas.height = Math.round(r.height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, r.width, r.height);
    draw(ctx, r.width, r.height);
  };
  new ResizeObserver(run).observe(canvas);
  return run;
}

/** Width of a word in em, from its characters (average advance of a humanist sans). */
function wordEm(word) {
  let w = 0;
  for (const ch of word) w += /[0-9]/.test(ch) ? 0.56 : /[A-ZÄÖÜ]/.test(ch) ? 0.64 : /[iljtf.,:;'’-]/.test(ch) ? 0.3 : 0.52;
  return Math.max(0.6, w);
}

/** HTML of a label as text bars. size: display|title|head|body|small|micro; tone: ink|muted|accent|inverse. */
export function bars(label, size = "body", tone = "ink", extra = "") {
  const words = String(label).split(/\s+/).filter(Boolean);
  const spans = words.map((w) => `<span class="tb" style="--w:${wordEm(w).toFixed(2)}"></span>`).join("");
  return `<div class="ln fs-${size} c-${tone} ${extra}" aria-hidden="true">${spans}</div>`;
}

/** Text bars on a canvas; returns the drawn width. align: left|right|center; y is the line's middle. */
export function canvasBars(ctx, label, x, y, fs, color, align = "left") {
  const words = String(label).split(/\s+/).filter(Boolean);
  const ws = words.map((w) => wordEm(w) * fs);
  const gap = fs * 0.3;
  const total = ws.reduce((s, w) => s + w, 0) + gap * (ws.length - 1);
  let cx = align === "right" ? x - total : align === "center" ? x - total / 2 : x;
  const h = fs * 0.7;
  ctx.fillStyle = color;
  for (const w of ws) {
    roundRect(ctx, cx, y - h / 2, w, h, h / 2);
    ctx.fill();
    cx += w + gap;
  }
  return total;
}

export function roundRect(ctx, x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

export function quad(ctx, pts) {
  ctx.beginPath();
  pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
  ctx.closePath();
}

/** A diagonal hatch pattern: lines of colour on a ground. */
export function hatch(ctx, line, ground, step = 4, width = 1.6) {
  const c = document.createElement("canvas");
  const dpr = window.devicePixelRatio || 1;
  c.width = c.height = step * 4 * dpr;
  const g = c.getContext("2d");
  g.scale(dpr, dpr);
  const n = step * 4;
  g.fillStyle = ground;
  g.fillRect(0, 0, n, n);
  g.strokeStyle = line;
  g.lineWidth = width;
  for (let k = -n; k <= 2 * n; k += step) {
    g.beginPath();
    g.moveTo(k, n);
    g.lineTo(k + n, 0);
    g.stroke();
  }
  const p = ctx.createPattern(c, "repeat");
  p.setTransform(new DOMMatrix().scale(1 / dpr));
  return p;
}

/** Disc radius with area by count. */
export const radius = (n, maxN, rMax, rMin = 3) => Math.max(rMin, rMax * Math.sqrt(n / maxN));

/** Pushes discs apart around their anchors (map view, where years of one place coincide). */
export function relax(discs, iterations = 160) {
  for (const d of discs) {
    const a = (d.order ?? 0) * 2.399963;
    const r = Math.sqrt(d.order ?? 0) * 4;
    d.x = d.ax + Math.cos(a) * r;
    d.y = d.ay + Math.sin(a) * r;
  }
  for (let it = 0; it < iterations; it++) {
    for (const d of discs) {
      d.x += (d.ax - d.x) * 0.04;
      d.y += (d.ay - d.y) * 0.04;
    }
    for (let i = 0; i < discs.length; i++)
      for (let j = i + 1; j < discs.length; j++) {
        const a = discs[i];
        const b = discs[j];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const dist = Math.hypot(dx, dy) || 0.01;
        const min = a.r + b.r + 1.5;
        if (dist < min) {
          const push = (min - dist) / 2;
          const ux = dx / dist;
          const uy = dy / dist;
          a.x -= ux * push; a.y -= uy * push;
          b.x += ux * push; b.y += uy * push;
        }
      }
  }
  return discs;
}

/** Reading the record's title length into bar lines of at most maxEm per line. */
export function titleLines(title, maxEm) {
  const words = String(title).split(/\s+/).filter(Boolean);
  const lines = [[]];
  let w = 0;
  for (const word of words) {
    const ww = wordEm(word) + 0.3;
    if (w + ww > maxEm && lines.at(-1).length) {
      if (lines.length === 2) break;
      lines.push([]);
      w = 0;
    }
    lines.at(-1).push(word);
    w += ww;
  }
  return lines.map((l) => l.join(" "));
}

/** Formats nothing visible; used only to compute label lengths of counts. */
export const digits = (n) => n.toLocaleString("de-AT");

/** Labels the interface would carry, as strings for bar lengths only (never rendered). */
export const LABELS = {
  title: "Kulturpool im Raum-Zeit-Würfel",
  origins: ["Institution", "Normdatei", "LLM-Vorschlag"],
  roles: ["dargestellt", "entstanden", "aufbewahrt", "offen"],
  views: ["Würfel", "Karte", "Zeit"],
  sections: ["Herkunft des Ortes", "Ortsrolle", "Zeitraum", "Bestände", "Orte"],
  parts: ["Ort und Datum", "nur Datum", "nur Ort", "weder noch"],
  noPlace: "ohne Ort",
  undated: "undatiert",
  footer: "Metadaten Kulturpool CC0 und die besitzenden Institutionen · DHinfra.at",
};

export function ready() {
  document.fonts.ready.then(() => requestAnimationFrame(() => requestAnimationFrame(() => (window.__ready = true))));
}

export const wantsDetail = () => new URLSearchParams(location.search).has("detail");
