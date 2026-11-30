/**
 * The start page: title, one line and the entries Map / Cube / Explore as tiles with small
 * sketches drawn from the export. No demo cube of a single collection (decision No demo,
 * plan.md).
 */
import { fitCanvas, h, icon, num, token } from "./dom.js";
import { HOME_WINDOW, viewQuery } from "./state.js";
import { EARLY, NB, bucketOf, layout } from "./timescale.js";

const previews = {
  karte: "Find objects by place",
  wuerfel: "See dated objects by place",
  explore: "Compare collections by decade",
};

/**
 * @param {any} model  shared model
 * @param {{id: string, label: string}[]} entries  the views to enter
 * @param {any} state  default selection
 */
export function renderStart(model, entries, state) {
  const root = document.getElementById("start");
  root.hidden = false;
  document.body.classList.add("is-start");
  const institutions = Object.keys(model.meta.providers ?? {}).length;
  document.getElementById("start-lede").textContent = `Explore ${num(model.meta.records)} cultural heritage objects from ${num(institutions)} institutions in Kulturpool and see how places in their records were identified.`;
  const collections = model.explore(model.compute({ ...state, view: "explore" }));
  renderEntries(entries, model, collections);
}

function renderEntries(entries, model, collections) {
  const nav = document.getElementById("start-entry");
  const tiles = entries.map((v) => {
    const sketch = h("canvas", { class: "tile-sketch", "aria-hidden": "true" });
    const a = h("a", { class: `tile tile-${v.id}`, href: viewQuery(v.id) },
      h("span", { class: "tile-name" }, icon(v.id), h("span", { text: v.label })),
      sketch,
      h("span", { class: "tile-description", text: previews[v.id] }),
    );
    return { a, sketch, id: v.id };
  });
  nav.replaceChildren(...tiles.map((t) => t.a));
  let basemap = null;
  const paint = () => {
    for (const t of tiles) {
      if (t.id === "karte") sketchMap(t.sketch, model, basemap);
      else if (t.id === "wuerfel") sketchCube(t.sketch, model);
      else if (t.id === "explore") sketchCollections(t.sketch, collections);
    }
  };
  paint();
  new ResizeObserver(paint).observe(nav);
  fetch("assets/basemap.json").then(response => response.ok ? response.json() : null).then(data => {
    basemap = data;
    paint();
  }).catch(() => {});
}

/** Cube: an oblique box over Europe, one dot per visible place and decade. */
function sketchCube(canvas, model) {
  const { ctx, w, ht } = fitCanvas(canvas);
  const [lon0, lat0, lon1, lat1] = HOME_WINDOW;
  const decades = model.placeDecades().filter(b => model.last < EARLY || b.y0 >= EARLY);
  const years = decades.map((b) => b.y0);
  const y0 = years.length ? Math.min(...years) : 0;
  const y1 = years.length ? Math.max(...years) : y0 + 1;
  const s = Math.min(w * 0.5, ht * 0.48);
  const cx = w / 2;
  const base = ht * 0.86;
  // Oblique projection: x to the right and up, z to the left and up, time straight up.
  const P = (u, v, t) => [cx + (u - v) * s * 0.9, base - (u + v) * s * 0.35 - t * s * 1.1];
  ctx.strokeStyle = token("--muted");
  ctx.lineWidth = 1;
  const corners = [[0, 0], [1, 0], [1, 1], [0, 1]];
  for (const t of [0, 1]) {
    ctx.beginPath();
    corners.forEach(([u, v], i) => {
      const [x, y] = P(u, v, t);
      if (i) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
    });
    ctx.closePath();
    ctx.stroke();
  }
  for (const [u, v] of corners) {
    const [xa, ya] = P(u, v, 0);
    const [xb, yb] = P(u, v, 1);
    ctx.beginPath();
    ctx.moveTo(xa, ya);
    ctx.lineTo(xb, yb);
    ctx.stroke();
  }
  ctx.fillStyle = token("--ink");
  ctx.globalAlpha = 0.6;
  for (const b of decades) {
    const p = model.places[b.place];
    if (!p || p.lon < lon0 || p.lon > lon1 || p.lat < lat0 || p.lat > lat1) continue;
    const [x, y] = P((p.lon - lon0) / (lon1 - lon0), (p.lat - lat0) / (lat1 - lat0), (b.y0 - y0) / Math.max(1, y1 - y0));
    ctx.fillRect(x - 1, y - 1, 2, 2);
  }
  ctx.globalAlpha = 1;
}

/** Each row is one collection. Darker cells contain more dated records. */
function sketchCollections(canvas, collections) {
  const { ctx, w, ht } = fitCanvas(canvas);
  const rows = collections.filter(c => c.children.some(period => Number.isFinite(period.key))).slice(0, 6).map(c => {
    const counts = Array(NB).fill(0);
    for (const period of c.children) if (Number.isFinite(period.key)) counts[bucketOf(period.key)] += period.n;
    return counts;
  });
  const max = Math.max(1, ...rows.flat());
  const scale = layout(2, w - 2);
  const rowHeight = (ht - 4) / Math.max(1, rows.length);
  ctx.fillStyle = token("--ink");
  rows.forEach((counts, row) => counts.forEach((n, index) => {
    if (!n) return;
    ctx.globalAlpha = 0.2 + 0.8 * Math.sqrt(n / max);
    ctx.fillRect(scale.bx(index), 2 + row * rowHeight, scale.bw(index) * 0.85, rowHeight * 0.8);
  }));
  ctx.globalAlpha = 1;
}

/** Map: one dot per place in the European window, area by count. */
function sketchMap(canvas, model, basemap) {
  const { ctx, w, ht } = fitCanvas(canvas);
  const [lon0, lat0, lon1, lat1] = HOME_WINDOW;
  const lonRatio = Math.cos((lat0 + lat1) * Math.PI / 360);
  const scale = Math.max(0, Math.min((w - 12) / ((lon1 - lon0) * lonRatio), (ht - 12) / (lat1 - lat0)));
  const xOf = lon => w / 2 + (lon - (lon0 + lon1) / 2) * scale * lonRatio;
  const yOf = lat => ht / 2 - (lat - (lat0 + lat1) / 2) * scale;
  ctx.strokeStyle = token("--noplace-line");
  for (const line of [...(basemap?.coast ?? []), ...(basemap?.borders ?? [])]) {
    ctx.beginPath();
    line.forEach(([lon, lat], i) => {
      if (i === 0) ctx.moveTo(xOf(lon), yOf(lat));
      else ctx.lineTo(xOf(lon), yOf(lat));
    });
    ctx.stroke();
  }
  const per = model.placeTotals();
  const max = Math.max(1, ...per.values());
  ctx.fillStyle = token("--ink");
  ctx.globalAlpha = 0.78;
  for (const [k, n] of per) {
    const p = model.places[k];
    if (!p || p.lon < lon0 || p.lon > lon1 || p.lat < lat0 || p.lat > lat1) continue;
    ctx.beginPath();
    ctx.arc(xOf(p.lon), yOf(p.lat), 1 + 7 * Math.sqrt(n / max), 0, 2 * Math.PI);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
}
