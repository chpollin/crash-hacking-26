/**
 * The start page: title, one line and the entries Map / Cube / Explore as tiles with small
 * sketches drawn from the export. No demo cube of a single collection (decision No demo,
 * plan.md).
 */
import { fitCanvas, h, icon, token } from "./dom.js";
import { HOME_WINDOW, viewQuery } from "./state.js";
import { EARLY } from "./timescale.js";

/**
 * @param {any} model  shared model
 * @param {{id: string, label: string}[]} entries  the views to enter
 */
export function renderStart(model, entries) {
  const root = document.getElementById("start");
  root.hidden = false;
  document.body.classList.add("is-start");
  document.getElementById("start-lede").textContent = "Explore Kulturpool objects by place and year, and see how each place was identified.";
  renderEntries(entries, model);
}

function renderEntries(entries, model) {
  const nav = document.getElementById("start-entry");
  const tiles = entries.map((v) => {
    const sketch = h("canvas", { class: "tile-sketch", "aria-hidden": "true" });
    const a = h("a", { class: "tile", href: viewQuery(v.id) }, sketch, h("span", { class: "tile-name" }, icon(v.id), h("span", { text: v.label })));
    return { a, sketch, id: v.id };
  });
  nav.replaceChildren(...tiles.map((t) => t.a));
  const paint = () => {
    for (const t of tiles) {
      if (t.id === "karte") sketchMap(t.sketch, model);
      else if (t.id === "wuerfel") sketchCube(t.sketch, model);
      else if (t.id === "explore") sketchCollections(t.sketch, model);
    }
  };
  paint();
  new ResizeObserver(paint).observe(nav);
}

/** Cube: an oblique box over Europe, one dot per visible place and decade. */
function sketchCube(canvas, model) {
  const { ctx, w, ht } = fitCanvas(canvas);
  const [lon0, lat0, lon1, lat1] = HOME_WINDOW;
  const decades = model.placeDecades().filter(b => model.last < EARLY || b.y0 >= EARLY);
  const years = decades.map((b) => b.y0);
  const y0 = Math.min(...years);
  const y1 = Math.max(...years) || y0 + 1;
  const s = Math.min(w, ht) * 0.42;
  const cx = w / 2;
  const base = ht * 0.86;
  // Oblique projection: x to the right and up, z to the left and up, time straight up.
  const P = (u, v, t) => [cx + (u - v) * s * 0.9, base - (u + v) * s * 0.35 - t * s * 1.1];
  ctx.strokeStyle = token("--hairline");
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
  ctx.fillStyle = token("--auth");
  ctx.globalAlpha = 0.6;
  for (const b of decades) {
    const p = model.places[b.place];
    if (!p || p.lon < lon0 || p.lon > lon1 || p.lat < lat0 || p.lat > lat1) continue;
    const [x, y] = P((p.lon - lon0) / (lon1 - lon0), (p.lat - lat0) / (lat1 - lat0), (b.y0 - y0) / Math.max(1, y1 - y0));
    ctx.fillRect(x - 1, y - 1, 2, 2);
  }
  ctx.globalAlpha = 1;
}

/** The largest collection groups by catalogue record count. */
function sketchCollections(canvas, model) {
  const { ctx, w, ht } = fitCanvas(canvas);
  const rows = Object.values(model.meta.providers ?? {}).map(p => p.records ?? 0).sort((a, b) => b - a).slice(0, 6);
  const gap = ht / 6;
  ctx.fillStyle = token("--muted");
  rows.forEach((count, i) => ctx.fillRect(4, gap * (i + 0.25), (w - 8) * count / (rows[0] || 1), gap * 0.5));
}

/** Map: one dot per place in the European window, area by count. */
function sketchMap(canvas, model) {
  const { ctx, w, ht } = fitCanvas(canvas);
  const [lon0, lat0, lon1, lat1] = HOME_WINDOW;
  const per = model.placeTotals();
  const max = Math.max(1, ...per.values());
  ctx.fillStyle = token("--muted");
  ctx.globalAlpha = 0.5;
  for (const [k, n] of per) {
    const p = model.places[k];
    if (!p || p.lon < lon0 || p.lon > lon1 || p.lat < lat0 || p.lat > lat1) continue;
    const x = ((p.lon - lon0) / (lon1 - lon0)) * w;
    const y = (1 - (p.lat - lat0) / (lat1 - lat0)) * ht;
    ctx.beginPath();
    ctx.arc(x, y, 0.8 + 5 * Math.sqrt(n / max), 0, 2 * Math.PI);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
}
