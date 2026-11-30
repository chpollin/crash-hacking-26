/**
 * The space-time cube on a canvas: places on the floor (js/projection.js), time rising, one
 * disc per mark with its area by record count and a pie of the placement origins.
 *
 * Camera, fit and views are ported from regesta js/itinerary.js (code MIT): an orthographic
 * camera raw(yaw, pitch), the time height fitted so the oblique view fills the drawing area,
 * three snapping views Würfel (oblique), Karte (top) and Zeit (side) with an eased turn that
 * reduced motion skips, drag to rotate, decade frames with their years at the leftmost corner,
 * the busiest places named on the floor with collision boxes, nearest-mark picking and a drop
 * line from a pointed mark to the floor. Zoom changes the floor window, not the camera
 * (operator's decision): wheel and +/− zoom around the pointed position or the centre.
 *
 * Canvas instead of SVG, so tens of thousands of marks stay fluid. Colours are read from the
 * custom properties of css/tokens.css at draw time.
 */
import { h, num, years } from "./dom.js";
import { createProjection, zoomWindow } from "./projection.js";
import { ORIGINS } from "./state.js";

const DEG = Math.PI / 180;
export const CAMERAS = Object.freeze({
  wuerfel: { yaw: -28 * DEG, pitch: 22 * DEG },
  karte: { yaw: 0, pitch: 90 * DEG },
  zeit: { yaw: 0, pitch: 0 },
});
const HEIGHT_MIN = 1.1;
const HEIGHT_MAX = 3.6;
const MARGIN = { left: 46, right: 18, top: 18, bottom: 30 };
const NAMED_PLACES = 5;
/** Largest disc radius in px for bins and for single place-years. */
const R_BIN = 18;
const R_POINT = 11;
const R_MIN = 2.5;
const PICK_PX = 12;
const DWELL_MS = 90;
const GRACE_MS = 220;
const ZOOM_STEP = 0.7;
const FONT = '500 12px "Instrument Sans", system-ui, sans-serif';
const FONT_SMALL = '500 11px "Instrument Sans", system-ui, sans-serif';

/**
 * @param {{model: any, onOpen: (g: any, opener: Element) => void, onWindow: (w: number[]) => void,
 *   onView: (v: string|null) => void, onHome: () => void}} options
 */
export function createCube(options) {
  const { model } = options;
  const { places, first, last } = model;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const tip = h("div", { class: "tip", role: "tooltip", id: "cube-tip", hidden: true });
  const host = h(
    "div",
    {
      class: "scene",
      tabindex: "0",
      role: "group",
      "aria-label":
        "Raum-Zeit-Würfel. Pfeiltasten drehen, Plus und Minus zoomen das Kartenfenster, Pos1 setzt Ansicht und Fenster zurück. Die Liste „Orte“ im Filterbereich nennt dieselben Marken als Text.",
    },
    canvas,
  );
  const element = h("div", { class: "scene-wrap" }, host, tip);
  const ctx = canvas.getContext("2d");

  const view = { yaw: CAMERAS.wuerfel.yaw, pitch: CAMERAS.wuerfel.pitch };
  let snap = "wuerfel";
  let width = 0;
  let heightPx = 0;
  let timeH = 2.4;
  let proj = createProjection([5, 45, 20, 55.5]);
  let data = { groups: [], dim: [], mode: "bins", openBin: null, openYear: null, from: null, to: null };
  let screen = [];
  let pointed = null;
  let basemap = null;

  fetch("assets/basemap.json")
    .then((r) => (r.ok ? r.json() : null))
    .then((d) => {
      basemap = d;
      draw();
    })
    .catch(() => {});

  const toY = (year) => ((year - first) / (last + 1 - first) - 0.5) * timeH;

  function raw(yaw, pitch) {
    const [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)];
    return (x, y, z) => {
      const xr = x * cy + z * sy;
      const zr = -x * sy + z * cy;
      return { x: xr, y: -(y * cp + zr * sp), depth: zr * cp - y * sp };
    };
  }
  function extent(project, hh) {
    let x0 = Infinity;
    let x1 = -Infinity;
    let y0 = Infinity;
    let y1 = -Infinity;
    for (const [x, z] of proj.floor)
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
  /** Screen projection for the current camera, with its parameters for the inverse. */
  function projector() {
    const project = raw(view.yaw, view.pitch);
    const e = extent(project, timeH);
    const aw = width - MARGIN.left - MARGIN.right;
    const ah = heightPx - MARGIN.top - MARGIN.bottom;
    const base = Math.min(aw / (e.x1 - e.x0), ah / (e.y1 - e.y0));
    const midX = MARGIN.left + aw / 2 - base * ((e.x0 + e.x1) / 2);
    const midY = MARGIN.top + ah / 2 - base * ((e.y0 + e.y1) / 2);
    const P = (x, y, z) => {
      const p = project(x, y, z);
      return { x: midX + base * p.x, y: midY + base * p.y, depth: p.depth };
    };
    return Object.assign(P, { base, midX, midY });
  }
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

  const color = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#000";

  function radius(n, maxN, rMax) {
    return Math.max(R_MIN, Math.min(rMax, Math.sqrt(n / maxN) * rMax));
  }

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
    const span = last + 1 - first;
    for (const s of [10, 20, 25, 50, 100, 200, 500]) if (span / s <= 16) return s;
    return 1000;
  }

  function draw() {
    if (!width) return;
    const c = {
      text: color("--text"),
      muted: color("--muted"),
      hairline: color("--hairline"),
      edge: color("--edge"),
      accent: color("--accent"),
      accentText: color("--accent-text"),
      stage: color("--stage"),
      floor: color("--floor"),
      rim: color("--floor-rim"),
      coast: color("--map-coast"),
      river: color("--map-river"),
      origin: ORIGINS.map((o) => color(o.token)),
    };
    const P = projector();
    const yF = toY(first);
    ctx.clearRect(0, 0, width, heightPx);

    // Floor: the compressed rim, the undistorted window on it.
    poly(P, proj.floor, yF);
    ctx.fillStyle = c.rim;
    ctx.fill();
    poly(P, proj.core, yF);
    ctx.fillStyle = c.floor;
    ctx.fill();
    ctx.strokeStyle = c.hairline;
    ctx.lineWidth = 1;
    ctx.stroke();

    // Base map: lines with a vertex inside the window, cut to the floor.
    if (basemap) {
      ctx.save();
      poly(P, proj.floor, yF);
      ctx.clip();
      const line = (coords, stroke, w) => {
        // A segment is drawn when one of its ends lies in the window; the far end then runs
        // into the compressed rim in its direction.
        const at = ([lon, lat]) => {
          const [x, z] = proj.toXZ(lon, lat);
          return P(x, yF, z);
        };
        ctx.beginPath();
        let pen = false;
        for (let i = 1; i < coords.length; i++) {
          const a = coords[i - 1];
          const b = coords[i];
          if (!proj.inside(a[0], a[1]) && !proj.inside(b[0], b[1])) {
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
      for (const co of basemap.coast ?? []) line(co, c.coast, 1);
      for (const r of basemap.rivers ?? []) line(r, c.river, 0.9);
      ctx.restore();
    }

    // Frames of the time axis, the top lid, and the chosen range as dashed frames.
    const step = frameStep();
    ctx.strokeStyle = c.hairline;
    ctx.lineWidth = 1;
    for (let y = Math.ceil(first / step) * step; y <= last + 1; y += step) {
      if (y === first) continue;
      poly(P, proj.floor, toY(y));
      ctx.stroke();
    }
    poly(P, proj.floor, toY(last + 1));
    ctx.stroke();
    // Vertical edges of the box.
    for (const [x, z] of proj.floor) {
      const a = P(x, yF, z);
      const b = P(x, toY(last + 1), z);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
    if (data.from !== null || data.to !== null) {
      ctx.save();
      ctx.setLineDash([4, 3]);
      ctx.strokeStyle = c.edge;
      if (data.from !== null) {
        poly(P, proj.floor, toY(data.from));
        ctx.stroke();
      }
      if (data.to !== null) {
        poly(P, proj.floor, toY(data.to + 1));
        ctx.stroke();
      }
      ctx.restore();
    }

    const boxes = [];
    const label = (text, x, y, font, fill) => {
      ctx.font = font;
      const w = ctx.measureText(text).width;
      const b = { x0: x - 1, x1: x + w + 1, y0: y - 11, y1: y + 3 };
      if (b.x0 < 0 || b.x1 > width || b.y0 < 0 || b.y1 > heightPx) return false;
      if (boxes.some((o) => o.x0 < b.x1 && b.x0 < o.x1 && o.y0 < b.y1 && b.y0 < o.y1)) return false;
      boxes.push(b);
      ctx.fillStyle = c.stage;
      ctx.globalAlpha = 0.8;
      ctx.fillRect(b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0);
      ctx.globalAlpha = 1;
      ctx.fillStyle = fill;
      ctx.fillText(text, x, y);
      return true;
    };

    // Year labels at the leftmost corner of each frame, while time has height on screen.
    if (view.pitch < 70 * DEG) {
      for (let y = Math.ceil(first / step) * step; y <= last + 1; y += step) {
        const corner = proj.floor.map(([x, z]) => P(x, toY(y), z)).sort((a, b) => a.x - b.x)[0];
        ctx.font = FONT_SMALL;
        label(String(y), corner.x - ctx.measureText(String(y)).width - 6, corner.y + 4, FONT_SMALL, c.muted);
      }
    }

    // Marks: positions, then drawn far to near.
    const groups = data.groups;
    const rMax = data.mode === "points" ? R_POINT : R_BIN;
    const maxN = data.mode === "points" ? Math.max(1, ...groups.map((g) => g.n)) : model.maxBinN;
    screen = groups.map((g) => {
      const p = places[g.place];
      const [x, z] = proj.toXZ(p.lon, p.lat);
      const q = P(x, toY(g.y), z);
      return { x: q.x, y: q.y, depth: q.depth, r: radius(g.n, maxN, rMax), g, fx: x, fz: z };
    });

    // Bins outside the filters stay as faint context.
    ctx.fillStyle = c.edge;
    ctx.globalAlpha = 0.14;
    for (const b of data.dim) {
      const p = places[b.place];
      if (!p) continue;
      const [x, z] = proj.toXZ(p.lon, p.lat);
      const q = P(x, toY((b.y0 + b.y1 + 1) / 2), z);
      ctx.beginPath();
      ctx.arc(q.x, q.y, R_MIN, 0, 2 * Math.PI);
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    const order = screen.map((_, i) => i).sort((a, b) => screen[b].depth - screen[a].depth);
    for (const i of order) {
      const s = screen[i];
      if (s.g.spans.length) {
        ctx.globalAlpha = 0.55;
        ctx.lineWidth = 1;
        for (const [b0, b1, k] of s.g.spans) {
          const a = P(s.fx, toY(b0), s.fz);
          const b = P(s.fx, toY(Math.min(b1, last) + 0.999), s.fz);
          ctx.strokeStyle = k >= 0 ? c.origin[k] : c.edge;
          ctx.beginPath();
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(b.x, b.y);
          ctx.stroke();
        }
        ctx.globalAlpha = 1;
      }
    }
    for (const i of order) pie(screen[i], c);

    // Opened marks: accent ring.
    for (const s of screen) {
      if (!isOpen(s.g)) continue;
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r + 3.5, 0, 2 * Math.PI);
      ctx.strokeStyle = c.accent;
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    // The five places with most shown records, named on the floor.
    const byPlace = new Map();
    for (const g of groups) byPlace.set(g.place, (byPlace.get(g.place) ?? 0) + g.n);
    const ranked = [...byPlace.entries()].sort((a, b) => b[1] - a[1]).slice(0, NAMED_PLACES);
    const pointedPlace = pointed !== null && screen[pointed] ? screen[pointed].g.place : null;
    for (const [id] of ranked) {
      if (id === pointedPlace) continue;
      floorName(id, P, yF, c, label, false);
    }

    // Pointed: drop line to the floor, ring, and its place on the floor.
    if (pointed !== null && screen[pointed]) {
      const s = screen[pointed];
      const f = P(s.fx, yF, s.fz);
      ctx.beginPath();
      ctx.moveTo(s.x, s.y);
      ctx.lineTo(f.x, f.y);
      ctx.strokeStyle = c.accentText;
      ctx.lineWidth = 1;
      ctx.setLineDash([2, 2]);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r + 2.5, 0, 2 * Math.PI);
      ctx.strokeStyle = c.accentText;
      ctx.lineWidth = 1.5;
      ctx.stroke();
      floorName(s.g.place, P, yF, c, label, true);
    }
  }

  function floorName(id, P, yF, c, label, strong) {
    const p = places[id];
    if (!p) return;
    const [x, z] = proj.toXZ(p.lon, p.lat);
    const q = P(x, yF, z);
    ctx.beginPath();
    ctx.arc(q.x, q.y, strong ? 3 : 2.5, 0, 2 * Math.PI);
    ctx.fillStyle = strong ? c.accentText : c.muted;
    ctx.fill();
    label(p.name, q.x + 6, q.y - 5, strong ? '600 12px "Instrument Sans", system-ui, sans-serif' : FONT, strong ? c.accentText : c.text);
  }

  function pie(s, c) {
    const { x, y, r, g } = s;
    const total = g.o.reduce((a, b) => a + b, 0) || 1;
    let a0 = -Math.PI / 2;
    const parts = g.o.map((v, k) => [v, k]).filter(([v]) => v > 0);
    for (const [v, k] of parts) {
      const a1 = a0 + (v / total) * 2 * Math.PI;
      ctx.beginPath();
      if (parts.length > 1) ctx.moveTo(x, y);
      ctx.arc(x, y, r, a0, a1);
      ctx.closePath();
      ctx.fillStyle = c.origin[k];
      ctx.fill();
      if (parts.length > 1) {
        ctx.strokeStyle = c.stage;
        ctx.lineWidth = 0.75;
        ctx.stroke();
      }
      a0 = a1;
    }
    ctx.beginPath();
    ctx.arc(x, y, r, 0, 2 * Math.PI);
    ctx.strokeStyle = c.stage;
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  const isOpen = (g) => data.openBin !== null && g.bin === data.openBin && (data.openYear === null || g.year === data.openYear);

  function nearest(event) {
    const r = canvas.getBoundingClientRect();
    const x = event.clientX - r.left;
    const y = event.clientY - r.top;
    let best = null;
    let dist = Infinity;
    screen.forEach((s, i) => {
      const d = Math.hypot(s.x - x, s.y - y);
      const reach = Math.max(PICK_PX, s.r + 2);
      if (d <= reach && d < dist) {
        dist = d;
        best = i;
      }
    });
    return best;
  }

  function showTip(i) {
    if (i === null || !screen[i]) {
      tip.hidden = true;
      host.removeAttribute("aria-describedby");
      return;
    }
    const { g, x, y, r } = screen[i];
    const p = places[g.place];
    const words = g.o
      .map((v, k) => [v, k])
      .filter(([v]) => v > 0)
      .map(([v, k]) => `${ORIGINS[k].label} ${num(v)}`)
      .join(", ");
    tip.replaceChildren(
      h("div", {}, h("strong", { text: p?.name ?? g.place }), ` · ${g.year !== null ? g.year : years(g.y0, g.y1)}`),
      h("div", { text: `${g.approx ? "ungefähr " : ""}${num(g.n)} · ${words}` }),
    );
    tip.hidden = false;
    const w = tip.offsetWidth;
    const left = x + r + 10 + w < width ? x + r + 10 : Math.max(4, x - r - 10 - w);
    tip.style.left = `${left}px`;
    tip.style.top = `${Math.max(4, Math.min(y - 18, heightPx - tip.offsetHeight - 4))}px`;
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
    snap = key;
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
    if (snap !== null) {
      snap = null;
      options.onView(null);
    }
    view.yaw += dYaw;
    view.pitch = Math.min(90 * DEG, Math.max(-5 * DEG, view.pitch + dPitch));
    draw();
  }
  /** Zoom the floor window around a screen point, or its centre. */
  function zoomBy(f, sx = null, sy = null) {
    const anchor = sx === null ? null : floorAt(sx, sy);
    options.onWindow(zoomWindow(proj.win, f, anchor));
  }

  host.addEventListener("keydown", (event) => {
    const step = 10 * DEG;
    const act = {
      ArrowLeft: () => rotate(step, 0),
      ArrowRight: () => rotate(-step, 0),
      ArrowUp: () => rotate(0, step * 0.75),
      ArrowDown: () => rotate(0, -step * 0.75),
      "+": () => zoomBy(ZOOM_STEP),
      "=": () => zoomBy(ZOOM_STEP),
      "-": () => zoomBy(1 / ZOOM_STEP),
      Home: () => options.onHome(),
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
  let drag = null;
  host.addEventListener("pointerdown", (e) => {
    if (e.button === 0) drag = { x: e.clientX, y: e.clientY, moved: false, id: e.pointerId };
  });
  host.addEventListener("pointermove", (e) => {
    if (drag && drag.id === e.pointerId) {
      const dx = e.clientX - drag.x;
      const dy = e.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 4) return;
      if (!drag.moved) host.setPointerCapture(e.pointerId);
      drag.moved = true;
      drag.x = e.clientX;
      drag.y = e.clientY;
      rotate(-dx * 0.008, dy * 0.006);
      return;
    }
    aim(nearest(e));
  });
  host.addEventListener("pointerleave", () => aim(null));
  host.addEventListener("pointerup", (e) => {
    if (drag && !drag.moved) {
      const i = nearest(e);
      if (i !== null) options.onOpen(screen[i].g, host);
    }
    drag = null;
  });

  function resize() {
    const r = element.getBoundingClientRect();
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
    fitHeight();
    draw();
  }
  new ResizeObserver(resize).observe(element);
  document.fonts?.ready.then(draw);

  return {
    element,
    host,
    snapTo,
    zoomBy,
    snap: () => snap,
    /** New marks and state; keeps the camera. */
    setData(next) {
      data = next;
      pointed = null;
      tip.hidden = true;
      draw();
    },
    setWindow(win) {
      proj = createProjection(win);
      if (width) fitHeight();
      draw();
    },
  };
}
