/**
 * The one figure of the page on a canvas, in two camera positions of the same object: Map
 * (top down, the default) and Cube (oblique, time rising). Places lie on the floor
 * (projection.js), one disc per mark with its area by record count.
 *
 * Encoding (decision CUBE-02, after variant C): filled ink disc = placed by the institution;
 * filled disc with an outer ring = placed through an authority file; hollow dashed ring in the
 * LLM colour = placed or proposed by an LLM and not yet confirmed; filled LLM disc = an LLM
 * placement a person confirmed. A finer proposal that does not position its record is drawn
 * as a hollow dashed ring at its own place, and joined by a hairline to the record's mark when
 * that record is selected.
 *
 * Camera and fit are ported from regesta js/itinerary.js (code MIT): orthographic camera
 * raw(yaw, pitch), the time height fitted so the oblique view fills the drawing area, an eased
 * turn between the views that reduced motion skips. In Map the marks of one place (its
 * years) would coincide; they are pushed apart around their place and tied to it by a
 * hairline, blending in as the camera reaches the top view. Zoom changes the floor window, not
 * the camera: wheel, pinch and +/− zoom around the pointer or the centre; in Map a drag or the
 * arrow keys move the window, in Cube they turn the cube. By keyboard, PageDown and PageUp
 * step through the marks in the window, largest first; the stepped mark gets a focus ring, a
 * live region names it, Enter opens it like a click and Escape lets it go.
 *
 * Canvas instead of SVG, so thousands of marks stay fluid. Colours are the custom properties of
 * shared/tokens.css (dom.js token).
 */
import { h, nRecords, num, safeUrl, token, years } from "../shared/dom.js";
import { HOME_WINDOW, OI, ORIGINS, countOf } from "../shared/state.js";
import { createProjection, outsideDirection, zoomWindow } from "./projection.js";

const DEG = Math.PI / 180;
export const CAMERAS = Object.freeze({
  karte: { yaw: 0, pitch: 90 * DEG },
  wuerfel: { yaw: -28 * DEG, pitch: 22 * DEG },
});
const HEIGHT_MIN = 1.1;
const HEIGHT_MAX = 3.6;
const MARGIN = { left: 46, right: 18, top: 18, bottom: 26 };
const LABEL_BLOCK_R = 6;
const NAMED_PLACES = 5;
/** Largest disc radius in px for bins and for single place-years. */
const R_BIN = 18;
const R_MIN = 3;
const PICK_PX = 10;
const DWELL_MS = 90;
const GRACE_MS = 220;
const ZOOM_STEP = 0.7;
const RELAX_MAX = 600;
/** Country and region: larger, translucent density discs. */
const R_DENSITY = 30;
/** Record level: the packed records of one unit stay within this radius; thumbnails from this step on. */
const PACK_MAX = 46;
const THUMB_STEP = 18;
/** Largest nudge of a place mark away from its true position in the top view, in px. */
const NUDGE_MAX = 12;
const FONT = '500 12px "Inter", system-ui, sans-serif';
const FONT_STRONG = '600 12px "Inter", system-ui, sans-serif';
const FONT_SMALL = '500 11px "Inter", system-ui, sans-serif';

// Inclusive lower and exclusive upper tile edges at zoom 10, north to south.
const LOCAL_ATLASES = {
  burghausen: [546, 354, 551, 357],
  melk: [554, 354, 557, 357],
  wien: [558, 354, 560, 356],
  berlin: [549, 335, 551, 337],
  hamburg: [539, 330, 541, 332],
};

function tilePoint(x, y, tilesAcross) {
  return [x / tilesAcross * 360 - 180,
    Math.atan(Math.sinh(Math.PI * (1 - 2 * y / tilesAcross))) / DEG];
}

function atlasBounds(x0, y0, x1, y1, tilesAcross = 1024) {
  const [west, north] = tilePoint(x0, y0, tilesAcross);
  const [east, south] = tilePoint(x1, y1, tilesAcross);
  return [west, south, east, north];
}

function atlasLabels({ zoom, extent, labels }) {
  const n = 2 ** zoom;
  return labels.map(([x, y, u, v, name, rank]) => ({
    xy: tilePoint(x + u / extent, y + v / extent, n), name, rank,
  }));
}

// Store paths in geographic coordinates. The cube's linear core is an affine
// transform of longitude and latitude, so the same paths serve both cameras.
function prepareAtlas(data) {
  const { zoom, extent, tiles } = data;
  const n = 2 ** zoom;
  const geographic = (x, y, u, v) => tilePoint(x + u / extent, y + v / extent, n);
  const sheets = tiles.map(({ x, y, ...layers }) => {
    const paths = {};
    for (const [name, shapes] of Object.entries(layers)) {
      const area = !["stream", "road"].includes(name);
      const path = new Path2D();
      for (const shape of shapes) {
        for (const ring of area ? shape : [shape]) {
          ring.forEach(([u, v], i) => {
            const [lon, lat] = geographic(x, y, u, v);
            if (i === 0) path.moveTo(lon, lat);
            else path.lineTo(lon, lat);
          });
          if (area) path.closePath();
        }
      }
      paths[name] = path;
    }
    return { bounds: atlasBounds(x, y, x + 1, y + 1, n), paths };
  });
  return { sheets, names: atlasLabels(data) };
}

/**
 * @param {{model: any, onOpen: (g: any, opener: Element) => void, onWindow: (w: number[]) => void,
 *   onHome: () => void, onOutsideChange?: (summary: string) => void}} options
 */
export function createCube(options) {
  const { model } = options;
  const { places, first, last } = model;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const tip = h("div", { class: "tip", role: "tooltip", id: "cube-tip", hidden: true });
  const host = h("div", { class: "scene", tabindex: "0", role: "group" }, canvas);
  const live = h("p", { class: "visually-hidden", "aria-live": "polite" });
  let outsideSummary = "";
  const selectedCaption = h("p", { class: "map-caption selected-nameplate", hidden: true });
  const credit = h("small", { class: "map-caption map-credit", hidden: true },
    h("a", { href: "https://openfreemap.org/", text: "OpenFreeMap" }),
    h("a", { href: "https://openmaptiles.org/", text: "© OpenMapTiles" }),
    h("a", { href: "https://www.openstreetmap.org/copyright", text: "© OpenStreetMap", "aria-label": "© OpenStreetMap contributors" }),
  );
  const element = h("div", { class: "scene-wrap" }, host, selectedCaption, credit, tip, live);
  /** Key of the mark stepped to by keyboard; kept across redraws while it exists. */
  let focusKey = null;
  const ctx = canvas.getContext("2d");

  const view = { ...CAMERAS.karte };
  let snap = "karte";
  let width = 0;
  let heightPx = 0;
  let timeH = 2.4;
  let proj = createProjection([...HOME_WINDOW]);
  const europe = createProjection([...HOME_WINDOW]);
  let data = { units: [], cells: [], records: [], rings: [], dim: [], level: 0, recordLevel: false, openBin: null, openYear: null, openUnit: null, from: null, to: null, link: null };
  /** Preview images of the record level, by URL: {img, ok}; loaded lazily, kept for the session. */
  const thumbs = new Map();
  let thumbRedraw = 0;
  function thumb(url) {
    let t = thumbs.get(url);
    if (!t) {
      const img = new Image();
      t = { img, ok: null };
      img.decoding = "async";
      img.onload = () => {
        t.ok = true;
        cancelAnimationFrame(thumbRedraw);
        thumbRedraw = requestAnimationFrame(draw);
      };
      // A failed image falls back to the mark.
      img.onerror = () => (t.ok = false);
      img.src = url;
      thumbs.set(url, t);
    }
    return t.ok ? t.img : null;
  }
  /** Transition between levels: start positions by item key and the start time. */
  let lastSig = null;
  let lastBinPos = new Map();
  let anim = null;
  const ANIM_MS = 300;
  let screen = [];
  let pointed = null;
  let basemap = null;
  const atlases = Object.entries(LOCAL_ATLASES).map(([area, edges]) => ({
    area, bounds: atlasBounds(...edges), data: null, load: "idle",
  }));
  let regionalPlaces = null;
  let relaxed = null;
  let want = [...HOME_WINDOW];

  /**
   * In the top view the window widens along one axis to the drawing area's aspect, so the map
   * fills the area; the window in the address stays the requested one, the least that is shown.
   */
  function fitWindow() {
    let win = want;
    if (snap === "karte" && width && heightPx) {
      const [lon0, lat0, lon1, lat1] = want;
      const k = Math.cos((((lat0 + lat1) / 2) * Math.PI) / 180);
      const wx = (lon1 - lon0) * k;
      const wy = lat1 - lat0;
      const aspect = Math.max(1, width - 4) / Math.max(1, heightPx - 4);
      if (wx / wy < aspect) {
        const half = ((wy * aspect) / k - (lon1 - lon0)) / 2;
        win = [lon0 - half, lat0, lon1 + half, lat1];
      } else {
        const half = (wx / aspect - wy) / 2;
        win = [lon0, lat0 - half, lon1, lat1 + half];
      }
    }
    proj = createProjection(win);
    if (width) fitHeight();
  }

  fetch("assets/basemap.json")
    .then((r) => (r.ok ? r.json() : null))
    .then((d) => {
      basemap = d;
      draw();
    })
    .catch(() => {});

  const span = Math.max(1, last + 1 - first);
  const clampYear = (y) => Math.min(last + 1, Math.max(first, y));
  const toY = (year) => ((clampYear(year) - first) / span - 0.5) * timeH;

  function label() {
    host.setAttribute(
      "aria-label",
      snap === "wuerfel" || snap === null
        ? "Space-time cube. Use Page Down and Page Up to move between markers and Enter to open records. Use the arrow keys to rotate, plus and minus to zoom, and Home to reset the view. Use List to browse records as text."
        : "Map. Use Page Down and Page Up to move between places and Enter to open their records. Use the arrow keys to pan, plus and minus to zoom, and Home to return to Central Europe.",
    );
  }

  function raw(yaw, pitch) {
    const [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)];
    return (x, y, z) => {
      const xr = x * cy + z * sy;
      const zr = -x * sy + z * cy;
      return { x: xr, y: -(y * cp + zr * sp), depth: zr * cp - y * sp };
    };
  }
  function extent(project, hh, corners = proj.floor) {
    let x0 = Infinity;
    let x1 = -Infinity;
    let y0 = Infinity;
    let y1 = -Infinity;
    for (const [x, z] of corners)
      for (const y of [-hh / 2, hh / 2]) {
        const p = project(x, y, z);
        x0 = Math.min(x0, p.x);
        x1 = Math.max(x1, p.x);
        y0 = Math.min(y0, p.y);
        y1 = Math.max(y1, p.y);
      }
    return { x0, x1, y0, y1 };
  }
  function fitHeight() {
    const aw = width - MARGIN.left - MARGIN.right;
    const ah = heightPx - MARGIN.top - MARGIN.bottom;
    const cam = CAMERAS.wuerfel;
    const flat = extent(raw(cam.yaw, cam.pitch), 0);
    const want = ((flat.x1 - flat.x0) * ah) / aw - (flat.y1 - flat.y0);
    timeH = Math.min(HEIGHT_MAX, Math.max(HEIGHT_MIN, want / Math.cos(cam.pitch)));
  }
  /** Screen projection for a camera, with its parameters for the inverse. */
  function projectorFor(yaw, pitch) {
    const project = raw(yaw, pitch);
    const e = extent(project, timeH, snap === "karte" ? proj.core : proj.floor);
    const top = pitch > 80 * DEG;
    const m = top ? { left: 2, right: 2, top: 2, bottom: 2 } : MARGIN;
    const aw = width - m.left - m.right;
    const ah = heightPx - m.top - m.bottom;
    const base = Math.min(aw / (e.x1 - e.x0 || 1), ah / (e.y1 - e.y0 || 1));
    const midX = m.left + aw / 2 - base * ((e.x0 + e.x1) / 2);
    const midY = m.top + ah / 2 - base * ((e.y0 + e.y1) / 2);
    const P = (x, y, z) => {
      const p = project(x, y, z);
      return { x: midX + base * p.x, y: midY + base * p.y, depth: p.depth };
    };
    return Object.assign(P, { base, midX, midY });
  }
  const projector = () => projectorFor(view.yaw, view.pitch);
  /** Floor coordinate under a screen point, or null when the camera looks along the floor. */
  function floorAt(sx, sy) {
    const P = projector();
    const sp = Math.sin(view.pitch);
    if (Math.abs(sp) < 0.25) return null;
    const [cy, syaw, cp] = [Math.cos(view.yaw), Math.sin(view.yaw), Math.cos(view.pitch)];
    const a = (sx - P.midX) / P.base;
    const c = (-(sy - P.midY) / P.base - toY(first) * cp) / sp;
    const x = a * cy - c * syaw;
    const z = a * syaw + c * cy;
    return proj.fromXZ(x, z);
  }
  /** How far the camera is in the top view: 0 in Cube, 1 in Map. */
  const topness = () => Math.min(1, Math.max(0, (view.pitch - 62 * DEG) / (26 * DEG)));

  const radius = (n, maxN, rMax) => Math.max(R_MIN, Math.min(rMax, Math.sqrt(n / maxN) * rMax));

  function poly(P, pts, y) {
    ctx.beginPath();
    pts.forEach(([x, z], i) => {
      const q = P(x, y, z);
      if (i) ctx.lineTo(q.x, q.y);
      else ctx.moveTo(q.x, q.y);
    });
    ctx.closePath();
  }
  function frameStep() {
    for (const s of [10, 20, 25, 50, 100, 200, 500]) if (span / s <= 16) return s;
    return 1000;
  }
  function line(pts) {
    ctx.beginPath();
    pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
    ctx.stroke();
  }

  /**
   * Offsets for the top view, where every place has one mark at its true position: marks of
   * different places that overlap are nudged apart by at most NUDGE_MAX px, and a nudged mark
   * keeps a hairline to its true position (walk-through on S1: a fan of year discs carried Wien's
   * marks from Hallein to Budapest, so marks read as other places). A ring and a mark of the
   * same place share their position. Computed once per data (setData), camera snap, window and
   * size; the items are rebuilt on every draw, so they cannot be the key.
   */
  function declutter(items, rMax, maxN) {
    const key = `${width}x${heightPx}|${proj.win.join(",")}|${snap}`;
    if (relaxed && relaxed.data === data && relaxed.key === key) return relaxed.off;
    const P = projectorFor(CAMERAS.karte.yaw, CAMERAS.karte.pitch);
    const yF = toY(first);
    const discs = new Map();
    for (const g of items) {
      const d = discs.get(g.place);
      const r = radius(g.n, maxN, rMax);
      if (d) {
        d.r = Math.max(d.r, r);
        d.keys.push(g.key);
        continue;
      }
      const p = places[g.place];
      const [x, z] = proj.toXZ(p.lon, p.lat);
      const a = P(x, yF, z);
      discs.set(g.place, { keys: [g.key], ax: a.x, ay: a.y, x: a.x, y: a.y, r });
    }
    const list = [...discs.values()];
    if (list.length <= RELAX_MAX) {
      for (let it = 0; it < 60; it++) {
        let moved = false;
        for (let i = 0; i < list.length; i++)
          for (let j = i + 1; j < list.length; j++) {
            const a = list[i];
            const b = list[j];
            const dx = b.x - a.x;
            const dy = b.y - a.y;
            const dist = Math.hypot(dx, dy);
            const min = a.r + b.r + 1;
            if (dist >= min) continue;
            // Coinciding places part along a fixed direction, so the result does not flicker.
            const ux = dist > 0.01 ? dx / dist : 1;
            const uy = dist > 0.01 ? dy / dist : 0;
            const push = (min - dist) / 2;
            a.x -= ux * push;
            a.y -= uy * push;
            b.x += ux * push;
            b.y += uy * push;
            moved = true;
          }
        for (const d of list) {
          const ox = d.x - d.ax;
          const oy = d.y - d.ay;
          const len = Math.hypot(ox, oy);
          if (len > NUDGE_MAX) {
            d.x = d.ax + (ox / len) * NUDGE_MAX;
            d.y = d.ay + (oy / len) * NUDGE_MAX;
          }
        }
        if (!moved) break;
      }
    }
    const off = new Map();
    for (const d of list) for (const k of d.keys) off.set(k, [d.x - d.ax, d.y - d.ay]);
    relaxed = { data, key, off };
    return off;
  }

  let palette = null;
  function colors() {
    palette ??= {
      ink: token("--ink"),
      muted: token("--muted"),
      faint: token("--faint"),
      hairline: token("--hairline"),
      accent: token("--accent"),
      accentText: token("--accent-text"),
      ground: token("--ground"),
      floor: token("--floor"),
      line: token("--map-line"),
      river: token("--map-river"),
      wood: token("--map-wood"),
      built: token("--map-settlement"),
      water: token("--map-water"),
      stream: token("--map-stream"),
      road: token("--map-road"),
      waterLabel: token("--map-water-label"),
      llm: token("--llm"),
      auth: token("--auth"),
      rule: token("--rule"),
      grey: token("--noplace-line"),
    };
    return palette;
  }

  function draw() {
    if (!width) return;
    const c = colors();
    const P = projector();
    const t = topness();
    const yF = toY(first);
    ctx.clearRect(0, 0, width, heightPx);

    // Floor: one surface, the undistorted window; the compressed rim around it stays ground.
    poly(P, proj.core, yF);
    ctx.fillStyle = c.floor;
    ctx.fill();

    if (basemap) {
      ctx.save();
      const flat = snap === "karte";
      poly(P, flat ? proj.core : proj.floor, yF);
      ctx.clip();
      const at = ([lon, lat]) => {
        const [x, z] = flat ? proj.linearXZ(lon, lat) : proj.toXZ(lon, lat);
        return P(x, yF, z);
      };
      const path = (coords, stroke, w) => {
        // A segment is drawn when one of its ends lies in the window; the far end then runs
        // into the compressed rim in its direction.
        ctx.beginPath();
        let pen = false;
        for (let i = 1; i < coords.length; i++) {
          const a = coords[i - 1];
          const b = coords[i];
          if (!flat && !proj.inside(a[0], a[1]) && !proj.inside(b[0], b[1])) {
            pen = false;
            continue;
          }
          if (!pen) {
            const qa = at(a);
            ctx.moveTo(qa.x, qa.y);
            pen = true;
          }
          const qb = at(b);
          ctx.lineTo(qb.x, qb.y);
        }
        ctx.strokeStyle = stroke;
        ctx.lineWidth = w;
        ctx.stroke();
      };
      if (flat) for (const border of basemap.borders ?? []) path(border, c.line, 0.7);
      for (const r of basemap.rivers ?? []) path(r, c.river, proj.width < 1 ? 2 : 1.2);
      for (const co of basemap.coast ?? []) path(co, c.line, 1);
      ctx.restore();
    }

    const [west, south, east, north] = proj.win;
    const overlaps = ([w, s, e, n]) => w < east && e > west && s < north && n > south;
    const readyAtlases = [];
    for (const atlas of atlases) {
      if (proj.width >= 2.4 || !overlaps(atlas.bounds)) {
        if (atlas.load === "failed") atlas.load = "idle";
        continue;
      }
      if (atlas.load === "ready") readyAtlases.push(atlas.data);
      if (atlas.load !== "idle") continue;
      atlas.load = "loading";
      fetch(`assets/${atlas.area}.json`)
        .then(response => {
          if (!response.ok) throw new Error("Local map data unavailable");
          return response.json();
        })
        .then(data => {
          atlas.data = prepareAtlas(data);
          atlas.data.names.forEach(place => {
            if (place.rank >= 0 && place.name.toLowerCase() === atlas.area) place.primary = true;
          });
          atlas.load = "ready";
          draw();
        })
        .catch(() => { atlas.load = "failed"; });
    }
    const sheets = readyAtlases.flatMap(atlas => atlas.sheets.filter(sheet => overlaps(sheet.bounds)));
    // Regional search can show settlements before entering the detailed sheets.
    const regionalView = t > 0.9 && !sheets.length && want[2] - want[0] < 6
      && atlases.some(atlas => overlaps(atlas.bounds));
    if (regionalView && regionalPlaces === null) {
      regionalPlaces = [];
      fetch("assets/regional-places.json")
        .then(response => {
          if (!response.ok) throw new Error("Regional map labels unavailable");
          return response.json();
        })
        .then(data => {
          regionalPlaces = atlasLabels(data);
          draw();
        })
        .catch(() => {});
    }
    const regionalNames = regionalView ? (regionalPlaces ?? []).filter(p => proj.inside(...p.xy)) : [];
    credit.hidden = !sheets.length && !regionalNames.length;
    const geoPoint = (lon, lat) => {
      const [x, z] = proj.linearXZ(lon, lat);
      return P(x, yF, z);
    };
    if (sheets.length) {
      ctx.save();
      poly(P, proj.core, yF);
      ctx.clip();
      const origin = geoPoint(0, 0), eastUnit = geoPoint(1, 0), northUnit = geoPoint(0, 1);
      const a = eastUnit.x - origin.x, b = eastUnit.y - origin.y;
      const d = northUnit.y - origin.y, e = northUnit.x - origin.x;
      ctx.transform(a, b, e, d, origin.x, origin.y);
      for (const sheet of sheets) {
        const [w, s, e, n] = sheet.bounds;
        ctx.fillStyle = c.floor;
        ctx.fillRect(w, s, e - w, n - s);
      }
      const pixelsPerDegree = Math.max(1, Math.hypot(a, b));
      for (const [name, weight] of [["wood", 0], ["built", 0], ["water", 0], ["stream", 1.3], ["road", 0.9]]) {
        ctx.fillStyle = ctx.strokeStyle = c[name];
        ctx.lineWidth = weight / pixelsPerDegree;
        for (const sheet of sheets) {
          if (weight) ctx.stroke(sheet.paths[name]);
          else ctx.fill(sheet.paths[name]);
        }
      }
      ctx.restore();
    }

    // The box of the time axis, only while time has height on screen.
    if (t < 1) {
      ctx.globalAlpha = 0.55 * (1 - t);
      const step = frameStep();
      ctx.strokeStyle = c.hairline;
      ctx.lineWidth = 1;
      for (let y = Math.ceil(first / step) * step; y < last + 1; y += step) {
        if (y === first) continue;
        poly(P, proj.floor, toY(y));
        ctx.stroke();
      }
      ctx.globalAlpha = 1 - t;
      poly(P, proj.floor, toY(last + 1));
      ctx.stroke();
      for (const [x, z] of proj.floor) line([P(x, yF, z), P(x, toY(last + 1), z)]);
      if (data.from !== null || data.to !== null) {
        ctx.setLineDash([4, 3]);
        ctx.strokeStyle = c.muted;
        if (data.from !== null && data.from > first) {
          poly(P, proj.floor, toY(data.from));
          ctx.stroke();
        }
        if (data.to !== null && data.to < last) {
          poly(P, proj.floor, toY(data.to + 1));
          ctx.stroke();
        }
        ctx.setLineDash([]);
      }
      ctx.globalAlpha = 1;
    }

    const boxes = [];
    const text = (s, x, y, font, fill, selected = false) => {
      ctx.font = font;
      const w = ctx.measureText(s).width;
      const pad = selected ? 5 : 2;
      const b = { x0: x - pad, x1: x + w + pad, y0: y - (selected ? 13 : 11), y1: y + (selected ? 5 : 4) };
      if (b.x0 < 0 || b.x1 > width || b.y0 < 0 || b.y1 > heightPx) return false;
      if (boxes.some((o) => o.x0 < b.x1 && b.x0 < o.x1 && o.y0 < b.y1 && b.y0 < o.y1)) return false;
      boxes.push(b);
      ctx.fillStyle = selected ? c.ink : c.ground;
      ctx.globalAlpha = selected ? 1 : 0.85;
      ctx.fillRect(b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0);
      ctx.globalAlpha = 1;
      ctx.fillStyle = fill;
      ctx.fillText(s, x, y);
      return true;
    };

    if (t < 0.5) {
      const step = frameStep();
      for (let y = Math.ceil(first / step) * step; y <= last + 1; y += step) {
        const corner = proj.floor.map(([x, z]) => P(x, toY(y), z)).sort((a, b) => a.x - b.x)[0];
        ctx.font = FONT_SMALL;
        text(String(y), corner.x - ctx.measureText(String(y)).width - 6, corner.y + 4, FONT_SMALL, c.faint);
      }
    }

    // Marks and rings: positions, then drawn far to near.
    // Map: one mark per place over all shown years; Cube: one per place and year (or bin).
    // Map: one mark per display unit; Cube: per unit and decade; at the record level
    // single records packed at their unit.
    const topMarks = snap === "karte";
    const aggregates = [];
    const directions = new Map();
    for (const g of [...(topMarks ? data.mapUnits ?? data.units : data.cells), ...data.rings]) {
      const p = places[g.place];
      if (!p) continue;
      const direction = topMarks && outsideDirection(proj.win, p.lon, p.lat);
      if (direction) {
        if (!g.ring) directions.set(direction, (directions.get(direction) ?? 0) + g.n);
      } else aggregates.push(g);
    }
    const summary = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
      .filter((direction) => directions.has(direction))
      .map((direction) => `${direction} ${num(directions.get(direction))}`)
      .join(", ");
    if (outsideSummary !== summary) {
      outsideSummary = summary;
      options.onOutsideChange?.(summary);
    }
    const records = topMarks ? [] : data.records;
    const items = [...records, ...aggregates];
    const rMax = data.level === 0 && !data.recordLevel ? R_DENSITY : R_BIN;
    // At the record level a remaining aggregate (outside the window) is sized against the
    // largest packed unit too, so one record far away does not get the largest disc.
    const perUnit = new Map();
    for (const g of records) perUnit.set(g.unitKey, (perUnit.get(g.unitKey) ?? 0) + g.n);
    const maxN = Math.max(1, ...aggregates.map((g) => g.n), ...perUnit.values());
    const off = t > 0 ? declutter(aggregates, rMax, maxN) : null;
    const pack = packRecords(records.filter(g => g.kind === "record"));
    screen = items
      .filter((g) => places[g.place])
      .map((g) => {
        const p = places[g.place];
        const [x, z] = proj.toXZ(p.lon, p.lat);
        const q = P(x, toY(g.y), z);
        const pk = pack.get(g.key);
        const o = pk ? [pk.dx, pk.dy] : (off?.get(g.key) ?? [0, 0]);
        const r = pk ? pk.r : radius(g.n, maxN, rMax);
        return { x: q.x + o[0] * t, y: q.y + o[1] * t, depth: q.depth, r, g, fx: x, fz: z, ox: o[0] * t, oy: o[1] * t, thumb: pk?.thumb ?? false };
      });
    animate();

    // Bins outside the filters stay as faint context.
    ctx.fillStyle = c.line;
    ctx.globalAlpha = 0.25;
    for (const b of data.dim) {
      const p = places[b.place];
      if (!p || (topMarks && !proj.inside(p.lon, p.lat))) continue;
      const [x, z] = proj.toXZ(p.lon, p.lat);
      const q = P(x, toY((b.y0 + b.y1 + 1) / 2), z);
      ctx.beginPath();
      ctx.arc(q.x, q.y, 2, 0, 2 * Math.PI);
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    // Top view: a hairline from each pushed disc to its place, and the place as a dot.
    if (t > 0) {
      ctx.globalAlpha = t;
      ctx.strokeStyle = c.hairline;
      ctx.lineWidth = 1;
      const anchors = new Map();
      for (const s of screen) {
        const a = { x: s.x - s.ox, y: s.y - s.oy };
        anchors.set(s.g.place, a);
        if (Math.hypot(s.ox, s.oy) > 1) line([a, s]);
      }
      // Grey, not ink: under a translucent disc an ink dot would read as an institution mark.
      ctx.fillStyle = c.grey;
      for (const a of anchors.values()) {
        ctx.beginPath();
        ctx.arc(a.x, a.y, 1.8, 0, 2 * Math.PI);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    }

    const order = screen.map((_, i) => i).sort((a, b) => screen[b].depth - screen[a].depth);
    // Spans rise as thin lines from the begin year, while time has height on screen.
    if (t < 1) {
      ctx.globalAlpha = 0.5 * (1 - t);
      ctx.lineWidth = 1;
      for (const i of order) {
        const s = screen[i];
        for (const [b0, b1, k] of s.g.spans ?? []) {
          ctx.strokeStyle = k === OI.agent ? c.llm : k === OI.authority ? c.auth : k === OI.ruleLink || k === OI.ruleText ? c.rule : c.ink;
          line([P(s.fx, toY(b0), s.fz), P(s.fx, toY(Math.min(b1, last) + 0.999), s.fz)]);
        }
      }
      ctx.globalAlpha = 1;
    }
    const density = data.level === 0 && !data.recordLevel;
    for (const i of order) {
      const s = screen[i];
      if (s.g.ring) ring(s, c);
      else if (s.g.kind === "record") recordMark(s, c);
      else {
        // Country and region: translucent density discs, so neighbours stay visible below.
        if (density) ctx.globalAlpha = 0.6;
        mark(s, c);
        ctx.globalAlpha = 1;
      }
    }

    // The mark stepped to by keyboard: a focus ring, while the figure has focus.
    const stepped = focusKey && document.activeElement === host ? screen.find((s) => s.g.key === focusKey) : null;
    if (stepped) {
      ctx.beginPath();
      ctx.arc(stepped.x, stepped.y, stepped.r + 6, 0, 2 * Math.PI);
      ctx.strokeStyle = c.ink;
      ctx.lineWidth = 2.5;
      ctx.stroke();
    }

    // The selected record's proposal: a hairline from its mark to the ring at the proposal place.
    if (data.link) {
      const from = screen.find((s) => s.g.key === data.link.fromKey);
      const to = screen.find((s) => s.g.key === data.link.toKey);
      if (from && to) {
        ctx.strokeStyle = c.llm;
        ctx.lineWidth = 1;
        line([from, to]);
      }
    }

    // The places with most shown records, named beside their cluster.
    const byPlace = new Map();
    for (const s of screen) {
      if (s.g.ring) continue;
      const e = byPlace.get(s.g.place) ?? { n: 0, x0: Infinity, x1: -Infinity, top: Infinity, bottom: -Infinity, ys: [] };
      e.n += s.g.n;
      e.x0 = Math.min(e.x0, s.x - s.r);
      e.x1 = Math.max(e.x1, s.x + s.r);
      e.top = Math.min(e.top, s.y - s.r);
      e.bottom = Math.max(e.bottom, s.y + s.r);
      e.ys.push(s.y);
      if (s.g.kind === "year" && (!e.sharedYear || s.g.n > e.sharedYear.g.n)) e.sharedYear = s;
      byPlace.set(s.g.place, e);
    }
    // Marks a name must not cover: the larger ones. A name on its light backing may cover the
    // smallest marks, else a big mark among many small ones stays unnamed (check on S2).
    for (const s of screen) if (s.r >= LABEL_BLOCK_R) boxes.push({ x0: s.x - s.r, x1: s.x + s.r, y0: s.y - s.r, y1: s.y + s.r });
    const pointedPlace = pointed !== null && screen[pointed] ? screen[pointed].g.place : null;
    const selection = screen.filter(s => isOpen(s.g));
    const selected = selection[0];
    if (!topMarks) {
      ctx.strokeStyle = c.ink;
      ctx.lineWidth = 1.5;
      for (const s of selection) {
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r + 3, 0, 2 * Math.PI);
        ctx.stroke();
      }
    }
    let caption = "";
    if (selected && (selected.g.kind !== "year" || data.openYear === null)) {
      const g = selected.g;
      const period = data.openDecade != null ? years(data.openDecade, data.openDecade + model.binYears - 1) : data.openYear;
      const count = selection.reduce((sum, s) => sum + s.g.n, 0);
      const openedPlace = data.openUnit?.replace(/^in:/, "");
      const name = `${places[openedPlace]?.name ?? places[g.place].name}${!topMarks && period != null ? `, ${period}` : ""} (${nRecords(count, selection.some(s => s.g.approx))})`;
      // Anchor the nameplate to the selected mark(s) in screen space, including
      // their time height. A floor label would point to the wrong cube cell.
      const bounds = { x0: Infinity, x1: -Infinity, top: Infinity, bottom: -Infinity, ys: [] };
      for (const s of selection) {
        bounds.x0 = Math.min(bounds.x0, s.x - s.r);
        bounds.x1 = Math.max(bounds.x1, s.x + s.r);
        bounds.top = Math.min(bounds.top, s.y - s.r);
        bounds.bottom = Math.max(bounds.bottom, s.y + s.r);
        bounds.ys.push(s.y);
      }
      const plate = (label, x, y) => text(label, x, y, FONT_STRONG, c.ground, true);
      const spansPlaces = selection.some(s => s.g.place !== g.place);
      if (spansPlaces || !placeName(g.place, bounds, P, yF, 1, c, plate, true, name)) caption = name;
    }
    if (selectedCaption.textContent !== caption) selectedCaption.textContent = caption;
    selectedCaption.hidden = !caption;
    const ranked = [...byPlace.entries()]
      .filter(([id]) => topMarks || proj.inside(places[id].lon, places[id].lat))
      .sort((a, b) => b[1].n - a[1].n)
      .slice(0, NAMED_PLACES);
    for (const [id, e] of ranked) {
      if (id === pointedPlace || id === selected?.g.place) continue;
      if (e.sharedYear) {
        const { x, y, r, g } = e.sharedYear;
        const bounds = { x0: x - r, x1: x + r, top: y - r, bottom: y + r, ys: [y] };
        const name = `${places[id].name}, ${g.dateLabel} (${nRecords(g.n)})`;
        if (placeName(id, bounds, P, yF, 1, c, text, true, name)) continue;
      }
      placeName(id, e, P, yF, t, c, text, false, topMarks ? `${places[id].name} (${nRecords(e.n)})` : places[id].name);
    }

    if (pointed !== null && screen[pointed]) {
      const s = screen[pointed];
      if (t < 1) {
        const f = P(s.fx, yF, s.fz);
        ctx.strokeStyle = c.accentText;
        ctx.lineWidth = 1;
        ctx.setLineDash([2, 2]);
        line([s, f]);
        ctx.setLineDash([]);
      }
      const e = byPlace.get(s.g.place) ?? { x0: s.x - s.r, x1: s.x + s.r, top: s.y - s.r, bottom: s.y + s.r, ys: [s.y] };
      if (s.g.place !== selected?.g.place) {
        const name = places[s.g.place].name;
        placeName(s.g.place, e, P, yF, t, c, text, true, topMarks && !s.g.ring ? `${name} (${nRecords(s.g.n, s.g.approx)})` : name);
      }
    }

    if (t === 1 && proj.width < (HOME_WINDOW[2] - HOME_WINDOW[0]) * 0.5 && (!sheets.length || width >= 600)) inset(c, boxes);
    if (snap === "karte") {
      const lat = (north + south) / 2;
      const pxPerKm = Math.abs(geoPoint(west + 1, lat).x - geoPoint(west, lat).x) / (111.32 * Math.cos(lat * DEG));
      const target = Math.min(86, width * 0.22) / pxPerKm;
      const base = 10 ** Math.floor(Math.log10(target));
      const km = [5, 2, 1].find(step => step * base <= target) * base;
      const x1 = width - 18, x0 = x1 - km * pxPerKm, y = heightPx - 19;
      ctx.fillStyle = c.ground;
      ctx.fillRect(x0 - 3, y - 16, x1 - x0 + 6, 20);
      ctx.strokeStyle = c.muted;
      ctx.lineWidth = 1;
      line([{ x: x0, y: y - 4 }, { x: x0, y }, { x: x1, y }, { x: x1, y: y - 4 }]);
      ctx.fillStyle = c.muted;
      ctx.font = FONT_SMALL;
      ctx.fillText(km >= 1 ? `${km} km` : `${Math.round(km * 1000)} m`, x0, y - 5);
      boxes.push({ x0: x0 - 4, x1: width, y0: y - 18, y1: heightPx });
    }
    if (t > 0.9 && (sheets.length || regionalNames.length)) {
      const used = new Set([...byPlace.keys()].map(id => places[id]?.name));
      const candidates = sheets.length
        ? readyAtlases.flatMap(atlas => atlas.names.filter(p => proj.inside(...p.xy)))
        : regionalNames;
      const distance = p => ((p.xy[0] - (west + east) / 2) / (east - west)) ** 2
        + ((p.xy[1] - (south + north) / 2) / (north - south)) ** 2;
      const primary = p => Number(p.primary === true);
      candidates.sort(regionalView
        ? (a, b) => distance(a) - distance(b) + 0.02 * (a.rank - b.rank)
        : (a, b) => primary(b) - primary(a) || a.rank - b.rank
          || Number(b.name === "Salzach") - Number(a.name === "Salzach") || distance(a) - distance(b));
      const anchors = [];
      for (const p of candidates) {
        if (used.has(p.name)) continue;
        const at = geoPoint(...p.xy);
        if (anchors.some(q => Math.abs(at.x - q.x) < 95 && Math.abs(at.y - q.y) < 38)) continue;
        const fill = sheets.length && p.rank < 0 ? c.waterLabel : c.muted;
        if (text(p.name, at.x + 3, at.y - 2, FONT_SMALL, fill)) {
          if (regionalView) {
            ctx.beginPath();
            ctx.arc(at.x, at.y, 1.75, 0, 2 * Math.PI);
            ctx.fillStyle = c.muted;
            ctx.fill();
          }
          anchors.push(at);
          used.add(p.name);
          if (regionalView && anchors.length === 7) break;
        }
      }
    }
  }

  function placeName(id, e, P, yF, t, c, text, strong, name = places[id]?.name) {
    const p = places[id];
    if (!p) return;
    if (t === 1) {
      const font = strong ? FONT_STRONG : FONT;
      const fill = strong ? c.accentText : c.ink;
      const y = e.ys.reduce((a, b) => a + b, 0) / e.ys.length;
      ctx.font = font;
      const w = ctx.measureText(name).width;
      const cx = (e.x0 + e.x1) / 2 - w / 2;
      // Right of the cluster first, then left, above and below it, so a large mark crowded by
      // a neighbour on one side still gets its name (coordinator's check on S2).
      const spots = [
        [e.x1 + 6, y + 4],
        [e.x1 + 6, y - 12],
        [e.x1 + 6, y + 20],
        [e.x0 - 6 - w, y + 4],
        [cx, e.top - 5],
        [cx, e.bottom + 13],
      ];
      for (const [x, yy] of spots) if (text(name, x, yy, font, fill)) return true;
      return false;
    }
    // The rim keeps distant records in view but their compressed positions are not map anchors.
    if (!proj.inside(p.lon, p.lat)) return false;
    const [x, z] = proj.linearXZ(p.lon, p.lat);
    const q = P(x, yF, z);
    ctx.beginPath();
    ctx.arc(q.x, q.y, strong ? 3 : 2.5, 0, 2 * Math.PI);
    ctx.fillStyle = strong ? c.accentText : c.muted;
    ctx.fill();
    text(name, q.x + 6, q.y - 5, strong ? FONT_STRONG : FONT, strong ? c.accentText : c.ink);
  }

  /**
   * Positions of single records around their place in the top view: a sunflower whose radius
   * stays within PACK_MAX px, so the records never spread far from their place. Records get a
   * preview thumbnail once there is room for one.
   */
  function packRecords(records) {
    const out = new Map();
    const byPlace = new Map();
    for (const g of records) {
      const list = byPlace.get(g.place);
      if (list) list.push(g);
      else byPlace.set(g.place, [g]);
    }
    for (const list of byPlace.values()) {
      list.sort((a, b) => a.y - b.y);
      const step = Math.min(THUMB_STEP + 2, PACK_MAX / (0.6 * Math.sqrt(list.length) + 0.4));
      const withThumb = step >= THUMB_STEP;
      list.forEach((g, i) => {
        const rr = i === 0 ? 0 : step * 0.62 * Math.sqrt(i + 0.5);
        const ang = i * 2.399963;
        out.set(g.key, { dx: Math.cos(ang) * rr, dy: Math.sin(ang) * rr, r: Math.max(2.5, step / 2 - 0.5), thumb: withThumb });
      });
    }
    return out;
  }

  /**
   * Level transition: when the level (or the record level) changes, every mark starts at the
   * mean old position of its bins, so children move out of their parent and merge back into it
   * (about ANIM_MS, eased). Reduced motion skips it.
   */
  function animate() {
    const sig = `${data.level}|${data.recordLevel}|${snap}`;
    const now = performance.now();
    if (sig !== lastSig && lastSig !== null && lastBinPos.size && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const from = new Map();
      for (const s of screen) {
        let sx = 0;
        let sy = 0;
        let k = 0;
        for (const id of s.g.bins ?? []) {
          const p = lastBinPos.get(id);
          if (p) {
            sx += p.x;
            sy += p.y;
            k += 1;
          }
        }
        if (k) from.set(s.g.key, { x: sx / k, y: sy / k });
      }
      anim = { t0: now, from };
    }
    lastSig = sig;
    if (anim) {
      const p = Math.min(1, (now - anim.t0) / ANIM_MS);
      const e = p < 0.5 ? 2 * p * p : 1 - (-2 * p + 2) ** 2 / 2;
      for (const s of screen) {
        const f = anim.from.get(s.g.key);
        if (!f) continue;
        s.x = f.x + (s.x - f.x) * e;
        s.y = f.y + (s.y - f.y) * e;
      }
      if (p < 1) requestAnimationFrame(draw);
      else anim = null;
    }
    if (!anim) {
      const acc = new Map();
      for (const s of screen)
        for (const id of s.g.bins ?? []) {
          const a = acc.get(id) ?? { x: 0, y: 0, k: 0 };
          a.x += s.x;
          a.y += s.y;
          a.k += 1;
          acc.set(id, a);
        }
      lastBinPos = new Map([...acc].map(([id, a]) => [id, { x: a.x / a.k, y: a.y / a.k }]));
    }
  }

  /** A single record: its preview where there is room and the image loads, else its mark. */
  function recordMark(s, c) {
    const src = s.thumb ? safeUrl(s.g.rec?.preview) : null;
    const img = src ? thumb(src) : null;
    if (!img) {
      mark(s, c);
      return;
    }
    const size = s.r * 2;
    const k = s.g.o.findIndex((v) => v > 0);
    const ar = img.naturalWidth / (img.naturalHeight || 1);
    // Frame box: the square for a cropped preview; for a no-derivatives licence the whole image
    // fitted inside the square, never cropped, with the frame drawn just outside it.
    let fx = s.x - s.r;
    let fy = s.y - s.r;
    let fw = size;
    let fh = size;
    if (s.g.rec?.noDerivatives) {
      fw = ar >= 1 ? size : size * ar;
      fh = ar >= 1 ? size / ar : size;
      ctx.drawImage(img, s.x - fw / 2, s.y - fh / 2, fw, fh);
      fx = s.x - fw / 2 - 1.5;
      fy = s.y - fh / 2 - 1.5;
      fw += 3;
      fh += 3;
    } else {
      ctx.save();
      ctx.beginPath();
      ctx.rect(fx, fy, fw, fh);
      ctx.clip();
      const w = ar >= 1 ? size * ar : size;
      const hh = ar >= 1 ? size : size / ar;
      ctx.drawImage(img, s.x - w / 2, s.y - hh / 2, w, hh);
      ctx.restore();
    }
    // The frame keeps the origin encoding: ink for the institution, double blue for an authority,
    // dashed in the LLM colour, dotted in the rule colour.
    const proposal = k === OI.agent && !s.g.ok;
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = k === OI.agent ? c.llm : k === OI.authority ? c.auth : k === OI.ruleLink || k === OI.ruleText ? c.rule : c.ink;
    ctx.setLineDash(proposal ? [3, 2] : k === OI.ruleText ? [0.1, 2.6] : []);
    ctx.lineCap = k === OI.ruleText ? "round" : "butt";
    ctx.strokeRect(fx, fy, fw, fh);
    if (k === OI.authority) ctx.strokeRect(fx - 2, fy - 2, fw + 4, fh + 4);
    ctx.setLineDash([]);
    ctx.lineCap = "butt";
  }

  /** Count of a mark by origin key. */
  const by = (g, key) => countOf(g.o, key);

  /**
   * The disc of a mark: filled for stated or confirmed placements, as sectors in the origin hues
   * (institution ink, authority blue with a ring around the disc, confirmed LLM orange), and
   * outer hollow rings for what is unverified: dashed in the LLM colour for LLM suggestions, dotted
   * in the rule colour for places a text rule found.
   */
  function mark(s, c) {
    const { x, y, r, g } = s;
    const n = g.n || 1;
    const prop = Math.max(0, by(g, "agent") - (g.ok ?? 0));
    // Unchecked placements as hollow rings from the outside in: LLM suggestion (dashed), place a
    // rule found in text (dotted), label a rule linked to the authority (solid aqua).
    const rings = [
      [prop, c.llm, [3, 2], 1.6],
      [by(g, "ruleText"), c.rule, [0.1, 2.6], 1.8],
      [by(g, "ruleLink"), c.rule, [], 1.4],
    ].filter(([v]) => v > 0);
    const hollow = rings.reduce((acc, [v]) => acc + v, 0);
    const conf = Math.max(0, n - hollow);
    if (hollow > 0) {
      ctx.beginPath();
      ctx.arc(x, y, r, 0, 2 * Math.PI);
      ctx.fillStyle = c.ground;
      ctx.fill();
    }
    rings.forEach(([, stroke, dash, lw], i) => {
      ctx.beginPath();
      ctx.arc(x, y, Math.max(2, r - 2.6 * i), 0, 2 * Math.PI);
      ctx.setLineDash(dash);
      ctx.lineCap = dash[0] < 1 ? "round" : "butt";
      ctx.strokeStyle = stroke;
      ctx.lineWidth = lw;
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.lineCap = "butt";
    });
    if (conf > 0.01) {
      const inset = 2.6 * rings.length;
      const rc = hollow > 0 ? Math.max(1.8, r * Math.sqrt(conf / n) - inset) : r;
      const auth = by(g, "authority") > 0;
      const rf = auth ? Math.max(1.5, rc - 2.6) : rc;
      // Sectors clockwise from the top: institution, authority, confirmed LLM.
      const parts = [
        [by(g, "institution"), c.ink],
        [by(g, "authority"), c.auth],
        [g.ok ?? 0, c.llm],
      ].filter(([v]) => v > 0);
      const sum = parts.reduce((acc, [v]) => acc + v, 0);
      if (parts.length > 1) {
        let a0 = -Math.PI / 2;
        for (const [v, fill] of parts) {
          const a1 = a0 + (2 * Math.PI * v) / sum;
          ctx.beginPath();
          ctx.moveTo(x, y);
          ctx.arc(x, y, rf, a0, a1);
          ctx.closePath();
          ctx.fillStyle = fill;
          ctx.fill();
          a0 = a1;
        }
        ctx.beginPath();
        ctx.arc(x, y, rf, 0, 2 * Math.PI);
      } else {
        ctx.beginPath();
        ctx.arc(x, y, rf, 0, 2 * Math.PI);
        ctx.fillStyle = parts[0]?.[1] ?? c.ink;
        ctx.fill();
      }
      if (hollow === 0 && !auth) {
        ctx.strokeStyle = c.ground;
        ctx.lineWidth = 1;
        ctx.stroke();
      }
      if (auth) {
        ctx.beginPath();
        ctx.arc(x, y, rc, 0, 2 * Math.PI);
        ctx.strokeStyle = c.auth;
        ctx.lineWidth = 1.2;
        ctx.stroke();
      }
    }
  }

  /** A finer proposal at its own place: hollow dashed, no fill, so what lies below stays visible. */
  function ring(s, c) {
    ctx.beginPath();
    ctx.arc(s.x, s.y, s.r, 0, 2 * Math.PI);
    if (s.g.ok >= s.g.n) {
      ctx.fillStyle = c.llm;
      ctx.fill();
      return;
    }
    ctx.setLineDash([3, 2]);
    ctx.strokeStyle = c.llm;
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.setLineDash([]);
  }

  /** Central Europe in a corner of the floor while the window is zoomed in, marking the window. */
  function inset(c, boxes) {
    const iw = Math.min(130, width * 0.28);
    const [[ex0, ez0], , [ex1, ez1]] = europe.core;
    const ih = (iw * (ez1 - ez0)) / (ex1 - ex0);
    // In the lower left corner of the floor, inside it.
    const P = projector();
    const corner = P(proj.core[0][0], toY(first), proj.core[0][1]);
    const x0 = Math.max(4, corner.x + 10);
    const y0 = Math.min(heightPx - 4, corner.y - 10) - ih;
    if (screen.some(({ x, y, r }) => {
      const reach = Math.max(PICK_PX, r + 6);
      return x + reach >= x0 && x - reach <= x0 + iw && y + reach >= y0 && y - reach <= y0 + ih;
    })) return;
    if (boxes.some((b) => b.x1 >= x0 && b.x0 <= x0 + iw && b.y1 >= y0 && b.y0 <= y0 + ih)) return;
    boxes.push({ x0, y0, x1: x0 + iw, y1: y0 + ih });
    const E = (lon, lat) => {
      const [x, z] = europe.toXZ(lon, lat);
      return { x: x0 + ((x - ex0) / (ex1 - ex0)) * iw, y: y0 + ((ez1 - z) / (ez1 - ez0)) * ih };
    };
    ctx.save();
    ctx.beginPath();
    ctx.rect(x0, y0, iw, ih);
    ctx.clip();
    ctx.fillStyle = c.ground;
    ctx.globalAlpha = 0.8;
    ctx.fill();
    ctx.globalAlpha = 1;
    if (basemap) {
      ctx.lineWidth = 0.8;
      ctx.strokeStyle = c.line;
      for (const l of basemap.coast ?? []) if (l.some(([lo, la]) => europe.inside(lo, la))) line(l.map(([lo, la]) => E(lo, la)));
      ctx.strokeStyle = c.river;
      for (const l of basemap.rivers ?? []) if (l.some(([lo, la]) => europe.inside(lo, la))) line(l.map(([lo, la]) => E(lo, la)));
    }
    const [lon0, lat0, lon1, lat1] = proj.win;
    const a = E(lon0, lat1);
    const b = E(lon1, lat0);
    const cx = (a.x + b.x) / 2;
    const cy = (a.y + b.y) / 2;
    const w = Math.max(8, b.x - a.x);
    const hh = Math.max(8, b.y - a.y);
    ctx.strokeStyle = c.ink;
    ctx.lineWidth = 1.5;
    ctx.strokeRect(cx - w / 2, cy - hh / 2, w, hh);
    ctx.restore();
  }

  const isOpen = (g) => {
    if (g.ring) return false;
    if (data.openDecade != null && g.kind === "cell" && g.y0 !== data.openDecade) return false;
    if (data.openUnit) {
      if (g.kind === "record" || g.kind === "year") {
        return data.openBins?.has(g.bin) && (!data.openRec || g.rec?.id === data.openRec || g.recordIds?.has(data.openRec));
      }
      return g.unitKey === data.openUnit || (g.bins?.length && g.bins.every(id => data.openBins?.has(id)));
    }
    if (data.openBin === null) return false;
    return (g.bins ?? []).includes(data.openBin) && (data.openYear === null || g.year === null || g.year === data.openYear);
  };

  function nearest(event) {
    const r = canvas.getBoundingClientRect();
    const x = event.clientX - r.left;
    const y = event.clientY - r.top;
    let best = null;
    let dist = Infinity;
    screen.forEach((s, i) => {
      const d = Math.hypot(s.x - x, s.y - y);
      // A ring is hollow: it is picked near its line, a disc anywhere inside.
      const reach = Math.max(PICK_PX, s.r + 2);
      if (d <= reach && d - (s.g.ring ? 0.5 : 0) < dist) {
        dist = d;
        best = i;
      }
    });
    return best;
  }

  function tipText(g) {
    const p = places[g.place];
    const when = g.kind === "year" ? g.dateLabel : g.year !== null ? String(g.year) : years(g.y0, g.y1);
    if (g.kind === "record") {
      const own = places[g.own]?.name ?? g.own;
      const r = g.rec ?? {};
      const precision = g.somewhere ? ". A more precise location is unavailable." : "";
      return [r.title || "Untitled", `${own}, ${years(r.begin ?? g.year, r.end)}${precision}`];
    }
    if (g.somewhere && g.kind !== "year") {
      return [`somewhere in ${p?.name ?? g.place}, ${when}`, `${nRecords(g.n, g.approx)} without a more specific place`];
    }
    if (g.ring) {
      const verified = g.ok >= g.n;
      return [`${p?.name ?? g.place}, ${when}`, `${num(g.n)} ${g.n === 1 ? "LLM suggestion" : "LLM suggestions"}, ${verified ? "verified" : "unverified"}. ${g.n === 1 ? "The record is shown" : "The records are shown"} at the institution’s location.`];
    }
    const prop = Math.max(0, by(g, "agent") - (g.ok ?? 0));
    const originLabel = (k) => ORIGINS[OI[k]]?.label;
    const parts = [
      [by(g, "institution"), originLabel("institution")],
      [by(g, "authority"), originLabel("authority")],
      [by(g, "ruleLink"), `${originLabel("ruleLink")}, unverified`],
      [by(g, "ruleText"), `${originLabel("ruleText")}, unverified`],
      [g.ok ?? 0, `${originLabel("agent")}, verified`],
      [prop, `${originLabel("agent")}, unverified`],
    ].filter(([v]) => v > 0);
    const sources = parts.length === 1 ? parts[0][1] : parts.map(([v, w]) => `${w} ${num(v)}`).join("; ");
    return [`${p?.name ?? g.place}, ${when}`, `${nRecords(g.n, g.approx)}${sources ? `: ${sources}` : ""}`];
  }

  function showTip(i) {
    if (i === null || !screen[i]) {
      tip.hidden = true;
      host.removeAttribute("aria-describedby");
      return;
    }
    const { g } = screen[i];
    const [a, b] = tipText(g);
    tip.replaceChildren(h("div", { class: "tip-head", text: a }), h("div", { text: b }));
    tip.hidden = false;
    host.setAttribute("aria-describedby", "cube-tip");
    positionTip(screen[i]);
  }

  function positionTip({ x, y, r }) {
    const w = tip.offsetWidth;
    const h = tip.offsetHeight;
    // Keep the place label and focus ring together. The label can sit just above or below the disc.
    const gap = r + 28;
    const below = y + gap;
    const above = y - gap - h;
    const top = below + h <= heightPx - 4 || above < 4 ? below : above;
    const left = Math.max(4, Math.min(width - w - 4, x - w / 2));
    tip.style.left = `${left}px`;
    tip.style.top = `${Math.max(4, Math.min(top, heightPx - h - 4))}px`;
  }

  let dwell = 0;
  function aim(i) {
    clearTimeout(dwell);
    if (i === pointed) return;
    dwell = setTimeout(
      () => {
        pointed = i;
        showTip(i);
        draw();
      },
      i === null ? GRACE_MS : DWELL_MS,
    );
  }

  // Camera.
  let animation = {};
  function snapTo(key) {
    const target = CAMERAS[key];
    if (!target) return;
    // Mark keys differ between Map and Cube (u vs u@y0): a stepped mark does not survive.
    dropFocus();
    snap = key;
    label();
    fitWindow();
    let dYaw = (target.yaw - view.yaw) % (2 * Math.PI);
    if (dYaw > Math.PI) dYaw -= 2 * Math.PI;
    if (dYaw < -Math.PI) dYaw += 2 * Math.PI;
    const from = { ...view };
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !width) {
      view.yaw = from.yaw + dYaw;
      view.pitch = target.pitch;
      draw();
      return;
    }
    const t0 = performance.now();
    const token = (animation = {});
    const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);
    const step = (now) => {
      if (animation !== token) return;
      const t = Math.min(1, (now - t0) / 450);
      const e = ease(t);
      view.yaw = from.yaw + dYaw * e;
      view.pitch = from.pitch + (target.pitch - from.pitch) * e;
      draw();
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  function rotate(dYaw, dPitch) {
    animation = {};
    if (snap === "karte") {
      snap = null;
      fitWindow();
    }
    snap = null;
    view.yaw += dYaw;
    view.pitch = Math.min(88 * DEG, Math.max(-5 * DEG, view.pitch + dPitch));
    draw();
  }
  const inKarte = () => snap === "karte";
  /** Move the window by a screen distance (top view). */
  function pan(dx, dy) {
    const P = projector();
    const [[x0, z0], [x1]] = proj.core;
    const pxW = Math.abs(P(x1, 0, z0).x - P(x0, 0, z0).x) || 1;
    const [lon0, lat0, lon1, lat1] = proj.win;
    const k = Math.cos((((lat0 + lat1) / 2) * Math.PI) / 180);
    const dLon = (-dx / pxW) * (lon1 - lon0);
    const dLat = (dy / pxW) * (lon1 - lon0) * k;
    const next = [want[0] + dLon, want[1] + dLat, want[2] + dLon, want[3] + dLat];
    if (next[0] < -180 || next[2] > 180 || next[1] < -85 || next[3] > 85) return;
    options.onWindow(next);
  }
  /** Zoom the floor window around a screen point, or its centre. */
  function zoomBy(f, sx = null, sy = null) {
    const anchor = sx === null ? null : floorAt(sx, sy);
    options.onWindow(zoomWindow(want, f, anchor));
  }

  const inView = (s) => s.x >= 0 && s.x <= width && s.y >= 0 && s.y <= heightPx;
  /** Let the stepped mark go: no focus key, no pointed mark, no tip. */
  function dropFocus() {
    focusKey = null;
    pointed = null;
    live.textContent = "";
    showTip(null);
  }
  /** Step through the marks inside the drawing area, largest first; d = 1 or -1. */
  function stepMark(d) {
    const vis = screen
      .map((s, i) => i)
      .filter((i) => inView(screen[i]))
      .sort((a, b) => screen[b].g.n - screen[a].g.n || (screen[a].g.key < screen[b].g.key ? -1 : 1));
    if (!vis.length) {
      live.textContent = "No markers in this view.";
      return;
    }
    let at = vis.findIndex((i) => screen[i].g.key === focusKey);
    at = at < 0 ? (d > 0 ? 0 : vis.length - 1) : (at + d + vis.length) % vis.length;
    const i = vis[at];
    focusKey = screen[i].g.key;
    const [a, b] = tipText(screen[i].g);
    live.textContent = `Marker ${at + 1} of ${vis.length}. ${a}. ${b}`;
    pointed = i;
    showTip(i);
    draw();
  }
  host.addEventListener("focus", draw);
  host.addEventListener("blur", () => {
    clearTimeout(dwell);
    dropFocus();
    draw();
  });
  host.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && focusKey) {
      // Lets the mark go; the page's own Escape (closing the drawer) still runs.
      dropFocus();
      draw();
      return;
    }
    const step = 10 * DEG;
    const move = 40;
    const openFocused = () => {
      const s = screen.find((x) => x.g.key === focusKey);
      if (s && inView(s)) options.onOpen(s.g, host);
    };
    const act = {
      ArrowLeft: () => (inKarte() ? pan(move, 0) : rotate(step, 0)),
      ArrowRight: () => (inKarte() ? pan(-move, 0) : rotate(-step, 0)),
      ArrowUp: () => (inKarte() ? pan(0, move) : rotate(0, step * 0.75)),
      ArrowDown: () => (inKarte() ? pan(0, -move) : rotate(0, -step * 0.75)),
      "+": () => zoomBy(ZOOM_STEP),
      "=": () => zoomBy(ZOOM_STEP),
      "-": () => zoomBy(1 / ZOOM_STEP),
      Home: () => options.onHome(),
      PageDown: () => stepMark(1),
      PageUp: () => stepMark(-1),
      Enter: openFocused,
      " ": openFocused,
    }[event.key];
    if (act) {
      event.preventDefault();
      act();
    }
  });
  host.addEventListener(
    "wheel",
    (event) => {
      event.preventDefault();
      const r = canvas.getBoundingClientRect();
      // Proportional to the wheel delta, so a trackpad's many small events zoom smoothly.
      const dy = event.deltaY * (event.deltaMode === 1 ? 33 : 1);
      const f = Math.min(2, Math.max(0.5, ZOOM_STEP ** (-dy / 100)));
      zoomBy(f, event.clientX - r.left, event.clientY - r.top);
    },
    { passive: false },
  );
  const pointers = new Map();
  let drag = null;
  let pinch = null;
  host.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      pinch = { d: Math.hypot(a.x - b.x, a.y - b.y) };
      drag = null;
      return;
    }
    drag = { x: e.clientX, y: e.clientY, moved: false, id: e.pointerId };
  });
  host.addEventListener("pointermove", (e) => {
    if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      if (d > 0 && pinch.d > 0) {
        const r = canvas.getBoundingClientRect();
        zoomBy(pinch.d / d, (a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top);
      }
      pinch.d = d;
      return;
    }
    if (drag && drag.id === e.pointerId) {
      const dx = e.clientX - drag.x;
      const dy = e.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 4) return;
      if (!drag.moved) host.setPointerCapture(e.pointerId);
      drag.moved = true;
      drag.x = e.clientX;
      drag.y = e.clientY;
      if (inKarte()) pan(dx, dy);
      else rotate(-dx * 0.008, dy * 0.006);
      return;
    }
    if (e.pointerType === "mouse") aim(nearest(e));
  });
  host.addEventListener("pointerleave", () => aim(null));
  const end = (e) => {
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinch = null;
  };
  host.addEventListener("pointercancel", (e) => {
    end(e);
    drag = null;
  });
  host.addEventListener("pointerup", (e) => {
    const wasPinch = !!pinch;
    end(e);
    if (drag && drag.id === e.pointerId && !drag.moved && !wasPinch) {
      const i = nearest(e);
      if (i !== null) options.onOpen(screen[i].g, host);
    }
    drag = null;
  });

  function resize() {
    const r = host.getBoundingClientRect();
    const w = Math.floor(r.width);
    const hh = Math.floor(r.height);
    if (!w || !hh || (w === width && hh === heightPx)) return;
    width = w;
    heightPx = hh;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(hh * dpr);
    canvas.style.width = `${w}px`;
    canvas.style.height = `${hh}px`;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    fitWindow();
    draw();
    if (!tip.hidden && pointed !== null && screen[pointed]) positionTip(screen[pointed]);
  }
  new ResizeObserver(resize).observe(host);
  document.fonts?.ready.then(draw);
  label();

  return {
    element,
    host,
    snapTo,
    zoomBy,
    /** New marks and state; keeps the camera. */
    setData(next) {
      data = { ...next };
      pointed = null;
      draw();
      // The stepped mark keeps its tip while it is still drawn; otherwise it is let go.
      const i = focusKey ? screen.findIndex((s) => s.g.key === focusKey) : -1;
      if (i < 0) {
        dropFocus();
        return;
      }
      pointed = i;
      showTip(i);
      draw();
    },
    setWindow(win) {
      want = win;
      fitWindow();
      draw();
    },
  };
}
