/**
 * The start page's space-time cube: the placed and dated records of one provider
 * (data/showcase.json) over a floor of their city, years rising. Canvas 2D with an orthographic
 * orbit camera; a few hundred marks need no WebGL (knowledge/cube-reference.md).
 *
 * - Position: each record stands at its place; the records of one place are spread in a small
 *   sunflower disc in id order so they do not overplot (positions inside a district carry no
 *   meaning). Records placed only at the city (settlement or coarser) stand on a faint ring
 *   around it, "irgendwo in <Stadt>", never inside a district (as the main view does).
 * - Height: the begin year; the span to the end year is a vertical line.
 * - Marks: the origin glyphs of site/DESIGN.md, colours read from shared/tokens.css.
 * - Trust switch: "Belegtes" (institution, authority) alone, or with the proposals (rule links,
 *   places from text, LLM), which grow in.
 * - Scrubber: one decade lights up, the rest dims.
 * - Story: the camera flies to one record and a card unfolds its chain: source field with the
 *   quoted value → authority record → coordinate → institution, licence, Kulturpool.
 * - Semantic zoom: past a zoom threshold the marks nearest the centre turn into their preview
 *   thumbnails (loaded lazily, at most MAX_THUMBS, the dot again when an image fails).
 */
import { glyph, h, icon, num, safeUrl, years } from "./dom.js";
import { fieldWord, rightsWord } from "./panel.js";

const GOLDEN = Math.PI * (3 - Math.sqrt(5));
const KM_LAT = 110.57;
const GRAN = { country: "Staat", region: "Region", settlement: "Stadt", district: "Stadtteil", street: "Straße", building: "Gebäude", address: "Adresse" };
// Places this coarse or coarser hold records that are "somewhere in" them: they go on the ring.
const COARSE = new Set(["country", "region", "settlement"]);
const ORIGIN = {
  institution: { label: "Institution", glyph: "inst", code: "i", belegt: true },
  authority: { label: "Normdatei", glyph: "auth", code: "a", belegt: true },
  "rule-link": { label: "Link durch Regel, ungeprüft", glyph: "ruleLink", code: "t" },
  "rule-text": { label: "Ort aus Text, ungeprüft", glyph: "rule", code: "x" },
  "llm-agent": { label: "LLM-Vorschlag, ungeprüft", glyph: "llm", code: "l" },
};
// Origins the main view shows without a herkunft= parameter (state.js, originDefault).
const MAIN_DEFAULT = ["a", "t"];
const ZOOM_MIN = 0.7;
const ZOOM_MAX = 9;
const THUMB_ZOOM = 2.8;
const MAX_THUMBS = 60;
const SPIN = 0.07; // rad per second of the idle rotation

const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
/**
 * Colour mode, prepared for the human operator and kept out of the interface: the undocumented
 * URL flag ?farbe=herkunft|objektart|jahrzehnt. Origin always stays readable as the mark's shape
 * (disc with ring, solid ring, dotted ring, dashed ring). Jahrzehnt uses the ink ramp of
 * tokens.css (time carries no hue, site/DESIGN.md). Objektart needs a type field the export does
 * not carry yet (edmType / dcType exist only in the harvest), so it draws every mark in ink until
 * the export has it; its hues are open with the human operator.
 */
const COLOUR_MODE = ["herkunft", "objektart", "jahrzehnt"].includes(new URLSearchParams(location.search).get("farbe")) ? new URLSearchParams(location.search).get("farbe") : "herkunft";
/** Attribution of the vendored floor map, shown only when site/data/graz-floor.geojson exists. */
export const FLOOR_FILE = "data/graz-floor.geojson";
// Provisional: the licence and wording are to be confirmed on the dataset page before vendoring.
export const FLOOR_ATTRIBUTION = "Bezirksgrenzen: Stadt Graz, data.graz.gv.at, CC BY 4.0";

/** Round ticks between two years, with both ends; an end too close to a round tick replaces it. */
function yearTicks(y0, y1) {
  const span = y1 - y0;
  const step = [5, 10, 20, 25, 50, 100].find((s) => span / s <= 6) ?? 200;
  const ticks = [y0];
  for (let y = Math.ceil((y0 + 1) / step) * step; y < y1; y += step) if (y - y0 >= step / 2 && y1 - y >= step / 2) ticks.push(y);
  ticks.push(y1);
  return ticks;
}

const hex = (c) => {
  const m = /^#?([0-9a-f]{6})$/i.exec(c.trim());
  return m ? [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16)) : [0, 0, 0];
};
const mix = (a, b, t) => {
  const [x, y] = [hex(a), hex(b)];
  return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * t)).join(" ")})`;
};
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const token = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/** A record's origin entry; an unknown key counts as a proposal, never as Belegtes. */
export const originOf = (r) => ORIGIN[r.originKey] ?? { label: r.originKey, glyph: "llm", code: null };
export const isBelegt = (r) => !!originOf(r).belegt;

/** Short floor label of a district: its name without the city prefix ("Graz-Lend" → "Lend"). */
function shortName(p, city) {
  const n = String(p.name ?? "");
  return city && n.startsWith(city) ? n.slice(city.length).replace(/^[-\s]+/, "") || n : n;
}

/**
 * World layout in kilometres around the city (x east, z north, y time), shared by the big cube
 * and the tile sketch.
 */
export function layoutShowcase(show) {
  const places = show.places;
  const keys = Object.keys(places);
  const city = keys.find((k) => places[k].granularity === "settlement") ?? null;
  const lat0 = city ? places[city].lat : keys.reduce((a, k) => a + places[k].lat, 0) / keys.length;
  const lon0 = city ? places[city].lon : keys.reduce((a, k) => a + places[k].lon, 0) / keys.length;
  const kx = 111.32 * Math.cos((lat0 * Math.PI) / 180);
  const at = (p) => [(p.lon - lon0) * kx, (p.lat - lat0) * KM_LAT];
  const groups = new Map();
  for (const r of [...show.records].sort((a, b) => (a.id < b.id ? -1 : 1))) {
    if (!places[r.place]) continue;
    if (!groups.has(r.place)) groups.set(r.place, []);
    groups.get(r.place).push(r);
  }
  const fine = keys.filter((k) => !COARSE.has(places[k].granularity));
  const reach = Math.max(0.8, ...fine.map((k) => Math.hypot(...at(places[k]))));
  const ringR = reach + 0.35;
  const half = ringR + 0.25;
  // The time axis is taller than the floor is wide, so the columns read as columns.
  const top = half * 1.25;
  // The height shows the dense core of the years (decision of the human operator, 2026-11-30):
  // from the first begin to the 97th percentile of the ends. Records beginning later stand on
  // the top plane and are named there ("› 3 später, bis 2017"), so nothing vanishes silently.
  const ys = show.records.map((r) => r.y);
  const ye = show.records.map((r) => Math.max(r.y, r.end ?? r.y)).sort((a, b) => a - b);
  const y0 = Math.min(...ys);
  const yMax = Math.max(y0 + 1, ye[ye.length - 1]);
  const y1 = Math.max(y0 + 1, ye[Math.min(ye.length - 1, Math.floor(ye.length * 0.97))]);
  const later = show.records.filter((r) => r.y > y1);
  const yOf = (y) => -top + ((Math.min(y, y1) - y0) / (y1 - y0)) * 2 * top;
  const points = [];
  const discs = {};
  for (const [k, recs] of groups) {
    const p = places[k];
    const [cx, cz] = at(p);
    const n = recs.length;
    const ring = COARSE.has(p.granularity);
    const disc = Math.min(1, 0.075 * Math.sqrt(n));
    discs[k] = ring ? 0 : disc;
    recs.forEach((r, i) => {
      let x;
      let z;
      if (ring) {
        const a = (i / n) * 2 * Math.PI + 0.3;
        x = cx + ringR * Math.cos(a);
        z = cz + ringR * Math.sin(a);
      } else {
        const rr = disc * Math.sqrt((i + 0.5) / n);
        x = cx + rr * Math.cos(i * GOLDEN);
        z = cz + rr * Math.sin(i * GOLDEN);
      }
      points.push({ r, x, z, yb: yOf(r.y), ye: yOf(Math.max(r.y, r.end ?? r.y)), ring });
    });
  }
  // Draw and step order: by year, then id.
  points.sort((a, b) => a.r.y - b.r.y || (a.r.id < b.r.id ? -1 : 1));
  const cityName = city ? places[city].name : null;
  const labels = keys
    .filter((k) => places[k].granularity === "district")
    .map((k) => {
      const [x, z] = at(places[k]);
      return { x, z, r: discs[k] ?? 0, text: shortName(places[k], cityName) };
    });
  return { points, half, top, ringR, cityName, cityAt: city ? at(places[city]) : [0, 0], labels, y0, y1, yMax, later: later.length, yOf, at: (lon, lat) => at({ lon, lat }) };
}

/** Orthographic orbit projection: world point minus target, rotated by yaw and pitch. */
function projector(cam, s, ox, oy) {
  const cy = Math.cos(cam.yaw);
  const sy = Math.sin(cam.yaw);
  const cp = Math.cos(cam.pitch);
  const sp = Math.sin(cam.pitch);
  const [tx, ty, tz] = cam.target;
  return (x, y, z) => {
    const X = x - tx;
    const Y = y - ty;
    const Z = z - tz;
    const x1 = X * cy - Z * sy;
    const z1 = X * sy + Z * cy;
    return [ox + s * x1, oy - s * (Y * cp + z1 * sp), -Y * sp + z1 * cp];
  };
}

/** A small static sketch of the cube for the Würfel entry tile. */
export function sketchCube(canvas, show) {
  const L = layoutShowcase(show);
  const { ctx, w, ht } = fitCanvas(canvas);
  const cam = { yaw: -0.55, pitch: 0.5, target: [0, 0, 0] };
  const s = Math.min(w / (2.9 * L.half), ht / (2 * L.top * 0.88 + 2.83 * L.half * 0.48));
  const P = projector(cam, s, w / 2, ht / 2);
  edges(ctx, P, L.half, L.top, token("--map-line"), 0.8);
  ctx.fillStyle = token("--auth");
  for (const p of L.points) {
    if (!isBelegt(p.r)) continue;
    const [x, y] = P(p.x, p.yb, p.z);
    ctx.fillRect(x - 0.6, y - 0.6, 1.2, 1.2);
  }
}

export function fitCanvas(canvas) {
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const w = canvas.clientWidth || 1;
  const ht = canvas.clientHeight || 1;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(ht * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(ht * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, ht);
  return { ctx, w, ht };
}

function edges(ctx, P, H, T, colour, width) {
  const c = [
    [-H, -H],
    [H, -H],
    [H, H],
    [-H, H],
  ];
  ctx.strokeStyle = colour;
  ctx.lineWidth = width;
  ctx.beginPath();
  for (const yy of [-T, T]) {
    c.forEach(([x, z], i) => {
      const [sx, sy] = P(x, yy, z);
      if (i) ctx.lineTo(sx, sy);
      else ctx.moveTo(sx, sy);
    });
    ctx.closePath();
  }
  for (const [x, z] of c) {
    const a = P(x, -T, z);
    const b = P(x, T, z);
    ctx.moveTo(a[0], a[1]);
    ctx.lineTo(b[0], b[1]);
  }
  ctx.stroke();
}

/** Address of the main view with this record opened in its bin, in a window around the city. */
export function recordHref(r, binYears, city) {
  const y0 = Math.floor(r.y / binYears) * binYears;
  const bin = y0 >= 0 ? `${r.place}-${y0}` : `${r.place}-m${-y0}`;
  const code = originOf(r).code;
  const q = [`ansicht=karte`, `bin=${encodeURIComponent(bin)}`, `rec=${encodeURIComponent(r.id)}`];
  if (code && !MAIN_DEFAULT.includes(code) && code !== "i") q.push(`herkunft=${[...MAIN_DEFAULT, code].join(",")}`);
  if (city) q.push(`fenster=${[city.lon - 0.12, city.lat - 0.08, city.lon + 0.12, city.lat + 0.08].map((v) => Math.round(v * 1000) / 1000).join(",")}`);
  return `?${q.join("&")}`;
}

/**
 * Mount the cube into `root` (the figure element of the start page).
 * @param {HTMLElement} root
 * @param {any} show  data/showcase.json
 * @param {{binYears: number, cardHost?: HTMLElement}} opts  cardHost holds the story card
 */
export function mountShowcase(root, show, { binYears, cardHost = root }) {
  const L = layoutShowcase(show);
  const places = show.places;
  const cityKey = Object.keys(places).find((k) => places[k].granularity === "settlement");
  const city = cityKey ? places[cityKey] : null;
  const total = L.points.length;
  const nBelegt = L.points.filter((p) => isBelegt(p.r)).length;
  const nProp = total - nBelegt;
  // The kinds of proposal this provider has, named with their counts.
  const propKinds = [...new Set(L.points.filter((p) => !isBelegt(p.r)).map((p) => p.r.originKey))]
    .map((k) => `${originOf({ originKey: k }).label.replace(/, ungeprüft$/, "")} ${num(L.points.filter((p) => p.r.originKey === k).length)}`)
    .join(", ");
  const firstY = Math.min(...show.records.map((r) => r.y));
  const lastY = Math.max(...show.records.map((r) => r.y));
  const nPlaces = new Set(show.records.map((r) => r.place)).size;

  // Text alternative, computed from the data.
  const alt =
    `Raum-Zeit-Würfel: ${num(total)} Datensätze des ${show.name}, ${firstY}–${lastY}, an ${nPlaces} Orten` +
    (L.cityName ? ` in ${L.cityName}` : "") +
    `. Grundfläche ${L.cityName ?? "der Stadt"} mit Stadtteilen, nach oben die Jahre. ` +
    `${num(nBelegt)} mit belegtem Ort (Normdatei), ${num(nProp)} mit einem Vorschlag` +
    (nProp ? " (Link durch Regel, nur „irgendwo in " + (L.cityName ?? "der Stadt") + "“, auf dem Ring)" : "") +
    ". Positionen innerhalb eines Stadtteils sind zur Lesbarkeit gestreut.";
  const help = "Pfeiltasten drehen, Plus und Minus zoomen, Pos1 setzt zurück. Bild ab und Bild auf gehen von Punkt zu Punkt, Eingabe öffnet ihn in der Karte, Escape schließt die Karte des Punkts.";

  const canvas = h("canvas", { class: "cube-canvas", tabindex: "0", role: "application", "aria-roledescription": "Raum-Zeit-Würfel", "aria-label": alt, "aria-describedby": "cube-help" });
  const helpEl = h("p", { class: "visually-hidden", id: "cube-help", text: help });
  const live = h("p", { class: "visually-hidden", "aria-live": "polite" });
  const tip = h("div", { class: "cube-tip", hidden: true });

  // Trust switch.
  let withProposals = false;
  const sw = h("button", { type: "button", role: "switch", class: "trust", "aria-checked": "false", "data-tip": `Belegt: ${num(nBelegt)} Orte aus der Normdatei. Vorschläge, ungeprüft: ${propKinds}.` }, h("span", { class: "trust-track", "aria-hidden": "true" }), h("span", { text: `mit Vorschlägen (+${num(nProp)})` }));
  if (!nProp) sw.disabled = true;

  // Scrubber: the leftmost step means all years.
  const d0 = Math.floor(firstY / 10) * 10;
  const d1 = Math.floor(lastY / 10) * 10;
  const ALL = d0 - 10;
  const range = h("input", { type: "range", class: "scrub-input", min: ALL, max: d1, step: 10, value: ALL, "aria-label": "Jahrzehnt hervorheben", "aria-valuetext": "alle Jahre" });
  const yearOut = h("span", { class: "scrub-year", "aria-hidden": "true" });
  const hist = h("canvas", { class: "scrub-hist", "aria-hidden": "true" });
  const scrub = h("div", { class: "scrub" }, hist, range, yearOut);

  const card = h("aside", { class: "story", "aria-label": "Vom Punkt zur Quelle", hidden: true });
  // Legend on the switch's line: each origin with its count here; origins hidden by the switch
  // are dimmed, not removed.
  const legendOrder = ["authority", "rule-link", "rule-text", "llm-agent"];
  const legendItems = legendOrder.map((k) => {
    const n = L.points.filter((p) => p.r.originKey === k).length;
    return h("li", { class: "legend-item", "data-key": k }, glyph(ORIGIN[k].glyph, 12), h("span", { text: ` ${ORIGIN[k].label.replace(/, ungeprüft$/, "")} ${num(n)}` }));
  });
  const legend = h("ul", { class: "cube-legend", "aria-label": `Herkunft der Orte im ${show.name}` }, legendItems);
  const syncLegend = () => legendItems.forEach((li) => li.classList.toggle("is-off", !withProposals && !ORIGIN[li.dataset.key]?.belegt));
  const topRow = h("div", { class: "cube-top" }, legend, sw);
  const stage = h("div", { class: "cube-stage" }, canvas, tip);
  root.replaceChildren(topRow, stage, scrub, helpEl, live);
  syncLegend();
  cardHost.replaceChildren(card);

  // Home view: the whole cube, every year label inside the stage.
  const HOME = Object.freeze({ yaw: -0.55, pitch: 0.42, zoom: 1, target: [0, 0, 0] });
  const cam = { yaw: HOME.yaw, pitch: HOME.pitch, zoom: HOME.zoom, target: [...HOME.target] };
  let spinning = !reduced.matches;
  let flight = null;
  let switchAt = -1e9;
  let decade = null;
  let selected = null;
  let hovered = null;
  let drawn = [];
  let dirty = true;
  let raf = 0;
  let last = 0;
  let col = {};
  const thumbs = new Map();
  const readColours = () => {
    col = { floor: token("--floor"), grid: token("--hairline"), line: token("--map-line"), faint: token("--faint"), muted: token("--muted"), ring: token("--noplace-line"), ink: token("--ink"), heatMin: token("--heat-min"), heatMax: token("--heat-max"), river: token("--map-river"), ground: token("--ground"), accent: token("--accent"), auth: token("--auth"), rule: token("--rule"), llm: token("--llm") };
  };
  readColours();
  const originColour = (r) => ({ institution: col.ink, authority: col.auth, "rule-link": col.rule, "rule-text": col.rule, "llm-agent": col.llm })[r.originKey] ?? col.llm;
  const colourOf = (r) => {
    if (COLOUR_MODE === "jahrzehnt") return mix(col.heatMin, col.heatMax, 0.25 + 0.75 * ((Math.floor(r.y / 10) * 10 - L.y0) / Math.max(1, L.y1 - L.y0)));
    if (COLOUR_MODE === "objektart") return col.ink;
    return originColour(r);
  };

  // The first interaction stops the rotation for good and cancels the pending story.
  let touched = false;
  function stopSpin() {
    spinning = false;
    touched = true;
  }
  // Fit for any yaw: the floor diagonal across, the time axis plus the floor's depth upward at
  // the current pitch, plus room for the labels.
  const scale = (w, ht) => cam.zoom * Math.min((w - Math.min(90, w * 0.15)) / (2.83 * L.half), (ht - 40) / (2 * L.top * Math.cos(cam.pitch) + 2.83 * L.half * Math.sin(cam.pitch)));

  // Growth of the proposals, 0..1 per point, from the moment the switch moved.
  function growth(p, now) {
    if (isBelegt(p.r)) return 1;
    if (reduced.matches) return withProposals ? 1 : 0;
    const i = drawnIndex.get(p) ?? 0;
    const t = clamp((now - switchAt - (withProposals ? i * 5 : 0)) / 450, 0, 1);
    return withProposals ? ease(t) : 1 - ease(t);
  }
  const drawnIndex = new Map(L.points.filter((p) => !isBelegt(p.r)).map((p, i) => [p, i]));
  const lit = (p) => decade === null || (p.r.y >= decade && p.r.y < decade + 10);
  const visible = (p) => isBelegt(p.r) || withProposals;

  function thumbOf(r) {
    if (!r.preview) return null;
    let t = thumbs.get(r.id);
    if (!t) {
      const url = safeUrl(r.preview);
      if (!url) return null;
      t = { img: new Image(), ok: false, failed: false };
      t.img.decoding = "async";
      t.img.referrerPolicy = "no-referrer";
      t.img.onload = () => {
        t.ok = true;
        dirty = true;
        kick();
      };
      t.img.onerror = () => {
        t.failed = true;
      };
      t.img.src = url;
      thumbs.set(r.id, t);
    }
    return t.ok && !t.failed ? t.img : null;
  }

  function draw(now) {
    const { ctx, w, ht } = fitCanvas(canvas);
    const s = scale(w, ht);
    const P = projector(cam, s, w / 2, ht / 2);
    const H = L.half;
    const T = L.top;
    // Floor.
    const corners = [
      [-H, -H],
      [H, -H],
      [H, H],
      [-H, H],
    ].map(([x, z]) => P(x, -T, z));
    ctx.fillStyle = col.floor;
    ctx.beginPath();
    corners.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = col.grid;
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let g = -Math.floor(H / 0.5) * 0.5; g <= H + 1e-6; g += 0.5) {
      let a = P(g, -T, -H);
      let b = P(g, -T, H);
      ctx.moveTo(a[0], a[1]);
      ctx.lineTo(b[0], b[1]);
      a = P(-H, -T, g);
      b = P(H, -T, g);
      ctx.moveTo(a[0], a[1]);
      ctx.lineTo(b[0], b[1]);
    }
    ctx.stroke();
    if (floorMap) {
      // Clipped to the floor: the city's districts reach far beyond the records' part of it.
      ctx.save();
      ctx.beginPath();
      corners.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      ctx.closePath();
      ctx.clip();
      drawFloorMap(ctx, P, T);
      ctx.restore();
    }
    edges(ctx, P, H, T, col.line, 1);
    // "Somewhere in the city": the ring around its centre.
    if (nProp || L.points.some((p) => p.ring)) {
      ctx.strokeStyle = col.ring;
      ctx.globalAlpha = 0.55;
      ctx.setLineDash([]);
      ctx.beginPath();
      for (let i = 0; i <= 96; i++) {
        const a = (i / 96) * 2 * Math.PI;
        const [x, y] = P(L.cityAt[0] + L.ringR * Math.cos(a), -T, L.cityAt[1] + L.ringR * Math.sin(a));
        if (i) ctx.lineTo(x, y);
        else ctx.moveTo(x, y);
      }
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
    ctx.font = "500 11px Inter, system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    const [nx, ny] = P(0, -T, H + 0.25);
    ctx.fillStyle = col.faint;
    ctx.fillText("N", nx, ny);
    // Year ticks: the axis runs from the first begin to the last end; the ends are labelled, the
    // steps between are round. Each tick is a line across the two back walls, so a mark's height
    // reads against the wall behind it, not only against the labelled edge.
    const C4 = [
      [-H, -H],
      [H, -H],
      [H, H],
      [-H, H],
    ];
    const edge = C4.reduce((a, c) => (P(c[0], 0, c[1])[0] < P(a[0], 0, a[1])[0] ? c : a));
    const walls = C4.map((c, i) => [c, C4[(i + 1) % 4]])
      .sort((u, v) => P((v[0][0] + v[1][0]) / 2, 0, (v[0][1] + v[1][1]) / 2)[2] - P((u[0][0] + u[1][0]) / 2, 0, (u[0][1] + u[1][1]) / 2)[2])
      .slice(0, 2);
    const ticks = yearTicks(L.y0, L.y1);
    ctx.strokeStyle = col.grid;
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (const y of ticks) {
      const yy = L.yOf(y);
      for (const [a, b] of walls) {
        const pa = P(a[0], yy, a[1]);
        const pb = P(b[0], yy, b[1]);
        ctx.moveTo(pa[0], pa[1]);
        ctx.lineTo(pb[0], pb[1]);
      }
    }
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillStyle = col.faint;
    for (const y of ticks) {
      const [x, yy] = P(edge[0], L.yOf(y), edge[1]);
      ctx.fillText(String(y), x - 6, yy);
      ctx.fillRect(x - 3, yy, 3, 1);
    }
    if (L.later > 0) {
      const [x, yy] = P(edge[0], L.yOf(L.y1), edge[1]);
      ctx.fillText(`› ${L.later} später, bis ${L.yMax}`, x - 6, yy - 14);
    }
    // The lit decade as a plane.
    if (decade !== null) {
      const yy = L.yOf(decade + 5);
      const q = [
        [-H, -H],
        [H, -H],
        [H, H],
        [-H, H],
      ].map(([x, z]) => P(x, yy, z));
      ctx.fillStyle = col.accent;
      ctx.globalAlpha = 0.07;
      ctx.beginPath();
      q.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
      ctx.closePath();
      ctx.fill();
      ctx.globalAlpha = 0.6;
      ctx.strokeStyle = col.accent;
      ctx.stroke();
      ctx.globalAlpha = 1;
      ctx.fillStyle = col.accent;
      ctx.textAlign = "left";
      ctx.fillText(`${decade}er`, q[1][0] + 6, q[1][1]);
    }

    // Marks, far to near.
    const pts = [];
    let zMin = Infinity;
    let zMax = -Infinity;
    for (const p of L.points) {
      const g = growth(p, now);
      if (g <= 0.001) continue;
      const a = P(p.x, p.yb, p.z);
      zMin = Math.min(zMin, a[2]);
      zMax = Math.max(zMax, a[2]);
      pts.push({ p, g, a });
    }
    pts.sort((u, v) => v.a[2] - u.a[2]);
    const zs = zMax - zMin || 1;
    const zoomed = cam.zoom >= THUMB_ZOOM;
    let thumbSet = new Set();
    if (zoomed) {
      const cx = w / 2;
      const cy = ht / 2;
      thumbSet = new Set(
        pts
          .filter((o) => o.p.r.preview && lit(o.p) && o.a[0] > -20 && o.a[0] < w + 20 && o.a[1] > -20 && o.a[1] < ht + 20)
          .sort((u, v) => Math.hypot(u.a[0] - cx, u.a[1] - cy) - Math.hypot(v.a[0] - cx, v.a[1] - cy))
          .slice(0, MAX_THUMBS)
          .map((o) => o.p),
      );
    }
    // Footprints and spans first, then marks.
    for (const { p, g, a } of pts) {
      const t = (a[2] - zMin) / zs;
      const on = lit(p);
      const alpha = (on ? 1 - 0.45 * t : 0.1) * g;
      const f = P(p.x, -T, p.z);
      ctx.globalAlpha = alpha * 0.35;
      ctx.fillStyle = col.line;
      ctx.fillRect(f[0] - 0.8, f[1] - 0.8, 1.6, 1.6);
      if (p.ye > p.yb) {
        const b = P(p.x, p.ye, p.z);
        ctx.globalAlpha = alpha * (on && decade !== null ? 0.55 : 0.28);
        ctx.strokeStyle = colourOf(p.r);
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(a[0], a[1]);
        ctx.lineTo(b[0], b[1]);
        ctx.stroke();
      }
    }
    drawn = [];
    const zf = Math.min(2.2, cam.zoom ** 0.4);
    for (const { p, g, a } of pts) {
      const t = (a[2] - zMin) / zs;
      const on = lit(p);
      const alpha = (on ? 1 - 0.5 * t : 0.12) * Math.min(1, g * 1.5);
      const rad = (2.9 - 0.9 * t) * zf * (0.4 + 0.6 * g);
      const c = colourOf(p.r);
      const kind = originOf(p.r).glyph;
      ctx.globalAlpha = alpha;
      const img = thumbSet.has(p) ? thumbOf(p.r) : null;
      let hit = rad + 3;
      if (img) {
        const side = clamp(22 * (cam.zoom / THUMB_ZOOM) ** 0.6, 22, 64) * (1.1 - 0.3 * t);
        const iw = img.naturalWidth || 1;
        const ih = img.naturalHeight || 1;
        const k = side / Math.max(iw, ih);
        const dw = iw * k;
        const dh = ih * k;
        // Whole image, never cropped (plan.md › Material); the frame carries the origin colour.
        ctx.fillStyle = c;
        ctx.fillRect(a[0] - dw / 2 - 2, a[1] - dh / 2 - 2, dw + 4, dh + 4);
        ctx.drawImage(img, a[0] - dw / 2, a[1] - dh / 2, dw, dh);
        hit = Math.max(dw, dh) / 2 + 2;
      } else if (kind === "auth" || kind === "inst" || kind === "llmOk") {
        ctx.fillStyle = c;
        ctx.beginPath();
        ctx.arc(a[0], a[1], rad, 0, 2 * Math.PI);
        ctx.fill();
        if (kind === "auth") {
          ctx.strokeStyle = c;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.arc(a[0], a[1], rad + 1.8, 0, 2 * Math.PI);
          ctx.stroke();
        }
      } else {
        ctx.fillStyle = col.ground;
        ctx.beginPath();
        ctx.arc(a[0], a[1], rad + 0.6, 0, 2 * Math.PI);
        ctx.fill();
        ctx.strokeStyle = c;
        ctx.lineWidth = 1.6;
        ctx.setLineDash(kind === "rule" ? [0.1, 2.6] : kind === "llm" ? [2.4, 1.8] : []);
        ctx.lineCap = "round";
        ctx.stroke();
        ctx.setLineDash([]);
      }
      if (visible(p) && g > 0.5 && (on || decade === null)) drawn.push({ p, x: a[0], y: a[1], z: a[2], hit });
    }
    ctx.globalAlpha = 1;
    // Floor labels last, with a halo, below the front edge of their disc so no mark hides them.
    ctx.font = "500 11px Inter, system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";
    ctx.lineWidth = 3;
    ctx.strokeStyle = col.ground;
    ctx.fillStyle = col.muted;
    const halo = (text, x, y) => {
      ctx.strokeText(text, x, y);
      ctx.fillText(text, x, y);
    };
    // Greedy: a label that would overlap one already placed moves down a line.
    const placed = [];
    for (const l of [...L.labels].map((l) => ({ l, at: P(l.x, -T, l.z) })).sort((a, b) => a.at[1] - b.at[1])) {
      const half = ctx.measureText(l.l.text).width / 2 + 3;
      const x = l.at[0];
      let y = l.at[1] + s * l.l.r * Math.sin(cam.pitch) + 10;
      while (placed.some((q) => Math.abs(q.x - x) < q.half + half && Math.abs(q.y - y) < 13)) y += 13;
      placed.push({ x, y, half });
      halo(l.l.text, x, y);
    }
    if (L.cityName && L.points.some((p) => p.ring)) {
      const [x, y] = P(L.cityAt[0], -T, L.cityAt[1] - L.ringR);
      halo(`irgendwo in ${L.cityName}`, x, y + 12);
    }
    // Selection: accent halo, the drop to the floor and the coordinate cross.
    for (const [p, strong] of [
      [selected, true],
      [hovered !== selected ? hovered : null, false],
    ]) {
      if (!p) continue;
      const a = P(p.x, p.yb, p.z);
      ctx.strokeStyle = col.accent;
      ctx.lineWidth = strong ? 2 : 1.5;
      ctx.beginPath();
      ctx.arc(a[0], a[1], 8 * zf, 0, 2 * Math.PI);
      ctx.stroke();
      if (strong) {
        const f = P(p.x, -T, p.z);
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo(a[0], a[1] + 8 * zf);
        ctx.lineTo(f[0], f[1]);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.beginPath();
        ctx.moveTo(f[0] - 5, f[1]);
        ctx.lineTo(f[0] + 5, f[1]);
        ctx.moveTo(f[0], f[1] - 3);
        ctx.lineTo(f[0], f[1] + 3);
        ctx.stroke();
      }
    }
    if (hovered) placeTip(P(hovered.x, hovered.yb, hovered.z), w);
  }

  // The floor map: district boundaries as outlines, a river wider in the river colour, streets
  // as hairlines, all projected with the same lon/lat to floor mapping as the marks.
  let floorMap = null;
  fetch(FLOOR_FILE)
    .then((r) => (r.ok ? r.json() : null))
    .then((g) => {
      if (!g || !Array.isArray(g.features)) return;
      floorMap = g.features
        .map((f) => {
          const t = f.geometry?.type;
          const c = f.geometry?.coordinates;
          const kind = String(f.properties?.kind ?? (t?.includes("Polygon") ? "district" : "street"));
          const lines = t === "Polygon" || t === "MultiLineString" ? c : t === "MultiPolygon" ? c.flat() : t === "LineString" ? [c] : [];
          return { kind, lines: lines.map((l) => l.map(([lon, lat]) => L.at(lon, lat))) };
        })
        .filter((f) => f.lines.length);
      for (const el of document.querySelectorAll(".js-floor-credit")) {
        el.textContent = FLOOR_ATTRIBUTION;
        el.hidden = false;
      }
      redraw();
    })
    .catch(() => {});
  function drawFloorMap(ctx, P, T) {
    for (const f of floorMap) {
      ctx.strokeStyle = f.kind === "river" ? col.river : f.kind === "street" ? col.grid : col.line;
      ctx.lineWidth = f.kind === "river" ? 4 : 1;
      ctx.beginPath();
      for (const l of f.lines) {
        l.forEach(([x, z], i) => {
          const [sx, sy] = P(x, -T, z);
          if (i) ctx.lineTo(sx, sy);
          else ctx.moveTo(sx, sy);
        });
      }
      ctx.stroke();
    }
  }

  function frame(now) {
    raf = 0;
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 0;
    last = now;
    let busy = false;
    if (flight) {
      const t = clamp((now - flight.t0) / flight.ms, 0, 1);
      const e = ease(t);
      cam.yaw = flight.from.yaw + (flight.to.yaw - flight.from.yaw) * e;
      cam.pitch = flight.from.pitch + (flight.to.pitch - flight.from.pitch) * e;
      cam.zoom = Math.exp(Math.log(flight.from.zoom) + (Math.log(flight.to.zoom) - Math.log(flight.from.zoom)) * e);
      cam.target = flight.from.target.map((v, i) => v + (flight.to.target[i] - v) * e);
      if (t >= 1) {
        const done = flight.done;
        flight = null;
        done?.();
      }
      busy = true;
    } else if (spinning) {
      cam.yaw += SPIN * dt;
      busy = true;
    }
    if (now - switchAt < 450 + total * 5) busy = true;
    if (busy || dirty) {
      dirty = false;
      draw(now);
    }
    if (busy) kick();
    else last = 0;
  }
  function kick() {
    if (!raf) raf = requestAnimationFrame(frame);
  }
  const redraw = () => {
    dirty = true;
    kick();
  };

  function fly(to, ms, done) {
    if (reduced.matches || ms <= 0) {
      Object.assign(cam, { ...to, target: [...to.target] });
      redraw();
      done?.();
      return;
    }
    flight = { from: { yaw: cam.yaw, pitch: cam.pitch, zoom: cam.zoom, target: [...cam.target] }, to, t0: performance.now(), ms, done };
    kick();
  }

  // Hit test: the nearest drawn mark under the pointer, the nearer one on a tie.
  function pick(x, y) {
    let best = null;
    let bd = Infinity;
    for (const d of drawn) {
      const dist = Math.hypot(d.x - x, d.y - y);
      if (dist <= Math.max(7, d.hit) && dist - d.z * 0.001 < bd) {
        bd = dist - d.z * 0.001;
        best = d.p;
      }
    }
    return best;
  }

  function placeTip(a, w) {
    if (tip.hidden) return;
    const tw = tip.offsetWidth;
    const left = a[0] + 14 + tw > w ? a[0] - 14 - tw : a[0] + 14;
    tip.style.left = `${Math.max(4, left)}px`;
    tip.style.top = `${Math.max(4, a[1] - tip.offsetHeight / 2)}px`;
  }
  function showTip(p) {
    if (hovered === p) return;
    hovered = p;
    if (!p) {
      tip.hidden = true;
      redraw();
      return;
    }
    const r = p.r;
    const src = safeUrl(r.preview);
    tip.replaceChildren(src ? h("img", { src, alt: "", referrerpolicy: "no-referrer", onerror: (e) => e.target.remove() }) : null, h("span", { class: "tip-title", text: r.title || "ohne Titel" }), h("span", { class: "tip-meta" }, glyph(originOf(r).glyph, 11), ` ${years(r.begin, r.end)} · ${places[r.place]?.name ?? ""} · ${originOf(r).label}`));
    tip.hidden = false;
    redraw();
  }

  /** The card: the record's chain from point to source, unfolding step by step on a story. */
  function openCard(p, unfold) {
    selected = p;
    const r = p.r;
    const pl = places[r.place] ?? {};
    const o = originOf(r);
    const href = recordHref(r, binYears, city);
    const src = safeUrl(r.preview);
    const link = (u, text, tipText) => (safeUrl(u) ? h("a", { href: safeUrl(u), text, "data-tip": tipText }) : h("span", { text }));
    const same = safeUrl(pl.sameAs);
    const sameText = same ? same.replace(/^https?:\/\/(www\.)?/, "").replace(/^wikidata\.org\/entity\//, "Wikidata ").replace(/^d-nb\.info\/gnd\//, "GND ").replace(/^sws\.geonames\.org\//, "GeoNames ") : "ohne Normdatei";
    const coord = Number.isFinite(pl.lat) ? `${pl.lat.toFixed(4).replace(".", ",")}° N, ${pl.lon.toFixed(4).replace(".", ",")}° E` : "ohne Koordinate";
    const quote = r.verbatim ? h("mark", { text: `„${r.verbatim}“` }) : null;
    const steps = [
      h("li", { "data-tip": r.span ? `Zeichen ${r.span.join?.("–") ?? r.span} im Feld` : "Wert des Felds, wie die Institution ihn liefert" }, `${fieldWord(r.sourceField) ?? "Feld"} `, quote),
      h("li", { "data-tip": "Normdatei-Eintrag des Orts und seine Koordinate" }, same ? h("a", { href: same, text: sameText }) : sameText, [" ·", GRAN[pl.granularity], pl.name, "·", coord].filter(Boolean).join(" ")),
      h("li", { class: "story-src" }, link(r.url, show.name, "Datensatz bei der Institution"), link(r.rightsUri, rightsWord(r.rights) ?? "Rechte", "Rechte des Objekts"), link(r.kp, "Kulturpool", "Datensatz in Kulturpool")),
    ];
    card.replaceChildren(
      h("button", { type: "button", class: "story-close", "aria-label": "Schließen", "data-tip": "Schließen (Escape)", onclick: () => closeCard(true) }, icon("close", 14)),
      src ? h("img", { class: "story-thumb", src, alt: "", referrerpolicy: "no-referrer", onerror: (e) => e.target.remove() }) : null,
      h("p", { class: "story-title" }, h("a", { href, text: r.title || "ohne Titel", "data-tip": "In der Karte öffnen" })),
      h("p", { class: "story-meta" }, glyph(o.glyph, 12), ` ${years(r.begin, r.end)} · ${o.label}`),
      h("ol", { class: "story-steps" }, steps),
    );
    card.hidden = false;
    const items = [...card.querySelectorAll(".story-steps li")];
    if (unfold && !reduced.matches) {
      items.forEach((li, i) => {
        li.classList.add("is-pending");
        setTimeout(() => li.classList.remove("is-pending"), 380 + i * 420);
      });
    }
    live.textContent = `${r.title || "ohne Titel"}, ${years(r.begin, r.end)}, ${pl.name ?? ""}, ${o.label}`;
    redraw();
  }
  function closeCard(focus) {
    if (!selected) return false;
    selected = null;
    card.hidden = true;
    redraw();
    if (focus) canvas.focus();
    return true;
  }

  /** Fly to a record and open its card. */
  function story(p, { unfold = true, ms = 1400 } = {}) {
    if (!visible(p)) {
      withProposals = true;
      syncSwitch();
    }
    // The cube turns the point's side to the front and stays whole, so the full time axis
    // stays in view.
    let yaw = Math.atan2(-p.x, -p.z) + 0.5;
    if (Math.hypot(p.x, p.z) < 0.3) yaw = cam.yaw + 0.35;
    yaw += Math.round((cam.yaw - yaw) / (2 * Math.PI)) * 2 * Math.PI;
    const to = { yaw, pitch: HOME.pitch, zoom: 1, target: [0, 0, 0] };
    if (unfold) closeCard(false);
    fly(to, ms, () => openCard(p, unfold));
  }

  function syncSwitch() {
    sw.setAttribute("aria-checked", String(withProposals));
    syncLegend();
    switchAt = performance.now();
    redraw();
  }
  sw.addEventListener("click", () => {
    stopSpin();
    withProposals = !withProposals;
    if (!withProposals && selected && !isBelegt(selected.r)) closeCard(false);
    syncSwitch();
  });

  range.addEventListener("input", () => {
    const v = Number(range.value);
    decade = v <= ALL ? null : v;
    const text = decade === null ? "alle Jahre" : `${decade}–${decade + 9}`;
    yearOut.textContent = decade === null ? "" : text;
    range.setAttribute("aria-valuetext", text);
    drawHist();
    redraw();
  });
  // Records per decade behind the slider, the lit one in the accent.
  function drawHist() {
    const { ctx, w, ht } = fitCanvas(hist);
    const counts = new Map();
    for (const p of L.points) if (visible(p)) counts.set(Math.floor(p.r.y / 10) * 10, (counts.get(Math.floor(p.r.y / 10) * 10) ?? 0) + 1);
    const max = Math.max(1, ...counts.values());
    const steps = (d1 - ALL) / 10;
    // The slider thumb travels the inner width; bars sit under its stops.
    const pad = 8;
    const bw = (w - 2 * pad) / steps;
    for (const [d, n] of counts) {
      const i = (d - ALL) / 10;
      const x = pad + i * bw - bw * 0.35;
      const bh = Math.max(1, (n / max) * (ht - 2));
      ctx.fillStyle = d === decade ? col.accent : col.line;
      ctx.globalAlpha = d === decade ? 0.9 : 0.45;
      ctx.fillRect(x, ht - bh, bw * 0.7, bh);
    }
    ctx.globalAlpha = 1;
  }

  // Pointer: drag rotates, a click without movement opens a mark's story, wheel zooms to the pointer.
  let drag = null;
  canvas.addEventListener("pointerdown", (e) => {
    stopSpin();
    flight = null;
    drag = { x: e.clientX, y: e.clientY, moved: false, id: e.pointerId };
  });
  canvas.addEventListener("pointermove", (e) => {
    const rect = canvas.getBoundingClientRect();
    if (drag && drag.id === e.pointerId) {
      const dx = e.clientX - drag.x;
      const dy = e.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) > 4) {
        drag.moved = true;
        canvas.setPointerCapture?.(e.pointerId);
        showTip(null);
      }
      if (drag.moved) {
        cam.yaw += dx * 0.008;
        if (e.pointerType === "mouse" || e.pointerType === "pen") cam.pitch = clamp(cam.pitch + dy * 0.006, 0.05, 1.4);
        drag.x = e.clientX;
        drag.y = e.clientY;
        redraw();
      }
      return;
    }
    if (e.pointerType === "touch") return;
    const p = pick(e.clientX - rect.left, e.clientY - rect.top);
    canvas.style.cursor = p ? "pointer" : "grab";
    showTip(p);
  });
  const endDrag = (e) => {
    if (!drag || drag.id !== e.pointerId) return;
    const wasClick = !drag.moved && e.type === "pointerup";
    drag = null;
    if (wasClick) {
      const rect = canvas.getBoundingClientRect();
      const p = pick(e.clientX - rect.left, e.clientY - rect.top);
      if (p) {
        showTip(null);
        story(p, { unfold: true, ms: 900 });
      }
    }
  };
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);
  canvas.addEventListener("pointerleave", () => !drag && showTip(null));
  canvas.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      stopSpin();
      flight = null;
      const rect = canvas.getBoundingClientRect();
      zoomAt(Math.exp(-e.deltaY * 0.0015), e.clientX - rect.left - rect.width / 2, e.clientY - rect.top - rect.height / 2);
    },
    { passive: false },
  );
  // Zoom by k around a screen offset from the centre: the world point there stays put.
  function zoomAt(k, dx, dy) {
    const rect = canvas.getBoundingClientRect();
    const s0 = scale(rect.width, rect.height);
    cam.zoom = clamp(cam.zoom * k, ZOOM_MIN, ZOOM_MAX);
    const s1 = scale(rect.width, rect.height);
    const f = 1 / s0 - 1 / s1;
    const cy = Math.cos(cam.yaw);
    const sy = Math.sin(cam.yaw);
    const cp = Math.cos(cam.pitch);
    const sp = Math.sin(cam.pitch);
    const R = [cy, 0, -sy];
    const U = [sy * sp, cp, cy * sp];
    cam.target = cam.target.map((v, i) => v + R[i] * dx * f - U[i] * dy * f);
    redraw();
  }

  // Keyboard: arrows rotate, +/- zoom, Home resets, PageDown/PageUp step through the marks in
  // time order, Enter opens the selected one in the main view, Escape closes the card.
  canvas.addEventListener("keydown", (e) => {
    const k = e.key;
    let handled = true;
    stopSpin();
    if (k === "ArrowLeft") cam.yaw -= 0.12;
    else if (k === "ArrowRight") cam.yaw += 0.12;
    else if (k === "ArrowUp") cam.pitch = clamp(cam.pitch + 0.08, 0.05, 1.4);
    else if (k === "ArrowDown") cam.pitch = clamp(cam.pitch - 0.08, 0.05, 1.4);
    else if (k === "+" || k === "=") zoomAt(1.25, 0, 0);
    else if (k === "-" || k === "_") zoomAt(0.8, 0, 0);
    else if (k === "Home") {
      closeCard(false);
      fly(HOME, 600);
    } else if (k === "PageDown" || k === "PageUp") {
      const list = L.points.filter((p) => visible(p) && lit(p));
      if (list.length) {
        const i = selected ? list.indexOf(selected) : -1;
        const next = k === "PageDown" ? list[(i + 1) % list.length] : list[(i - 1 + list.length) % list.length];
        story(next, { unfold: false, ms: 350 });
      }
    } else if (k === "Enter" && selected) location.href = recordHref(selected.r, binYears, city);
    else if (k === "Escape") handled = closeCard(false);
    else handled = false;
    if (handled) {
      e.preventDefault();
      flight = flight && (k === "PageDown" || k === "PageUp" || k === "Home") ? flight : null;
      redraw();
    }
  });
  card.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      closeCard(true);
    }
  });

  new ResizeObserver(() => {
    redraw();
    drawHist();
  }).observe(stage);
  reduced.addEventListener?.("change", () => {
    if (reduced.matches) stopSpin();
  });

  // The story point: the earliest record with a preview and an authority placement, else the
  // earliest record; chosen from the data, never by hand.
  const storyPoint = L.points.find((p) => p.r.preview && p.r.originKey === "authority") ?? L.points[0];
  drawHist();
  kick();
  if (storyPoint) setTimeout(() => !touched && story(storyPoint), reduced.matches ? 0 : 2600);

  return { total, belegt: nBelegt, proposals: nProp };
}
