/**
 * The time band, full width at the foot (design variant B): a mirrored histogram on the shared
 * time scale of timescale.js. Records on the map stand above the baseline (ink, LLM
 * placements hollow in the LLM colour), records without place below it (light fill with an
 * outline); after a gap the undated pair, drawn with the same area per record as the decade
 * bars. Each half has its own scale, named by its largest value at the left edge, because the
 * map holds a few hundred records and the rest several hundred thousand.
 *
 * Two handles set the range (veil outside it); arrows move a handle by a year, PageUp and
 * PageDown by ten. The two number inputs are the text equivalent. The bars follow every filter
 * but the band's own range.
 */
import { h, num } from "./dom.js";
import { OI } from "./state.js";
import { EARLY, NB, bucketYears, layout } from "./timescale.js";

const color = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#000";
const FONT = '500 11px "Inter", system-ui, sans-serif';
const FONT_HALF = '600 11px "Inter", system-ui, sans-serif';

/**
 * @param {{domain: [number, number], onChange: (from: number|null, to: number|null) => void}} options
 */
export function createBand({ domain, onChange }) {
  const [lo, hi] = domain;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const handle = (label) => h("button", { type: "button", class: "band-handle", role: "slider", "aria-label": label, "aria-valuemin": lo, "aria-valuemax": hi });
  const hFrom = handle("Zeitraum von");
  const hTo = handle("Zeitraum bis");
  const plot = h("div", { class: "band-plot" }, canvas, hFrom, hTo);
  const input = (id) => h("input", { type: "number", id, min: lo, max: hi, step: 1, inputmode: "numeric" });
  const inFrom = input("von");
  const inTo = input("bis");
  const inputs = h("div", { class: "band-inputs" }, h("label", {}, "von", inFrom), h("label", {}, "bis", inTo));
  const element = h("section", { class: "band", "aria-label": "Zeitband" }, inputs, plot);

  let from = null;
  let to = null;
  let data = null;
  let teil = null;
  let open = null;
  let L = null;

  const clamp = (v) => Math.min(hi, Math.max(lo, Math.round(v)));
  const norm = () => {
    if (from !== null && from <= lo) from = null;
    if (to !== null && to >= hi) to = null;
  };

  function draw() {
    const w = plot.clientWidth;
    const hh = plot.clientHeight;
    if (!w || !hh || !data) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(hh * dpr);
    canvas.style.width = `${w}px`;
    canvas.style.height = `${hh}px`;
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, hh);
    const c = {
      ink: color("--ink"),
      muted: color("--muted"),
      faint: color("--faint"),
      hairline: color("--hairline"),
      llm: color("--llm"),
      auth: color("--auth"),
      rule: color("--rule"),
      fill: color("--noplace-fill"),
      line: color("--noplace-line"),
      accent: color("--accent"),
      veil: color("--veil"),
      ground: color("--ground"),
    };
    const phone = w < 520;
    const left = phone ? 44 : 60;
    const right = phone ? 8 : 16;
    const top = 6;
    const bottom = 20;
    const base = top + (hh - top - bottom) / 2;
    const half = (hh - top - bottom) / 2 - 2;
    const sum = (a) => a.reduce((x, y) => x + y, 0);
    const maxTop = Math.max(1, ...data.placed.map(sum));
    const maxBot = Math.max(1, ...data.unplaced);
    const ratio = Math.max(data.placedUndated / maxTop, data.unplacedUndated / maxBot);
    const uUnits = Math.min(6, Math.max(1, Math.ceil(ratio)));
    const gap = phone ? 10 : 18;
    const unitGuess = (w - left - right - gap - 4) / (36 + uUnits);
    const xu = w - right - uUnits * unitGuess;
    L = layout(left, xu - gap);
    const unit = L.unit;
    const wu = w - right - xu;
    const kTop = half / maxTop;
    const kBot = half / maxBot;
    const fade = (part) => (teil && teil !== part ? 0.25 : 1);

    // Bars, bucket by bucket.
    for (let i = 0; i < NB; i++) {
      const bx = L.bx(i);
      const bw = L.bw(i);
      const pad = bw > 4 ? 0.5 : 0;
      const v = data.placed[i];
      const at = (key) => (OI[key] >= 0 ? (v[OI[key]] ?? 0) : 0);
      const agent = at("agent");
      const conf = at("institution") + at("authority");
      ctx.globalAlpha = fade("karte");
      if (conf > 0) {
        // Institution in ink at the base, authority in blue above it.
        const hc = Math.max(1, conf * kTop);
        const hi = hc * (at("institution") / conf);
        ctx.fillStyle = c.ink;
        if (hi > 0) ctx.fillRect(bx + pad, base - hi, bw - 2 * pad, hi);
        ctx.fillStyle = c.auth;
        if (hc - hi > 0) ctx.fillRect(bx + pad, base - hc, bw - 2 * pad, hc - hi);
      }
      if (agent > 0) {
        const hc = conf * kTop;
        const ha = Math.max(2, agent * kTop);
        ctx.strokeStyle = c.llm;
        ctx.lineWidth = 1.2;
        ctx.setLineDash([2, 1.5]);
        ctx.strokeRect(bx + pad + 0.6, base - hc - ha + 0.6, Math.max(0.5, bw - 2 * pad - 1.2), ha - 1.2);
        ctx.setLineDash([]);
      }
      // Rule placements on top, unchecked like the LLM's: a label a rule linked as a solid
      // outline, a place a rule found in text as a dotted one, both in the rule colour.
      let below = (conf + agent) * kTop + (agent > 0 ? 2 : 0);
      for (const [n, dash] of [
        [at("ruleLink"), []],
        [at("ruleText"), [1, 1.5]],
      ]) {
        if (n <= 0) continue;
        const hr = Math.max(2, n * kTop);
        ctx.strokeStyle = c.rule;
        ctx.lineWidth = 1.2;
        ctx.setLineDash(dash);
        ctx.strokeRect(bx + pad + 0.6, base - below - hr + 0.6, Math.max(0.5, bw - 2 * pad - 1.2), hr - 1.2);
        ctx.setLineDash([]);
        below += hr + 1;
      }
      const n = data.unplaced[i];
      ctx.globalAlpha = fade("datum");
      if (n > 0) {
        const hn = Math.max(1, n * kBot);
        ctx.fillStyle = c.fill;
        ctx.fillRect(bx + pad, base + 1, bw - 2 * pad, hn);
        if (bw > 3) {
          ctx.strokeStyle = c.line;
          ctx.lineWidth = 1;
          ctx.strokeRect(bx + pad + 0.5, base + 1.5, Math.max(0, bw - 2 * pad - 1), Math.max(0, hn - 1));
        }
      }
    }
    // Undated pair: the same area per record as the decade bars.
    ctx.globalAlpha = fade("ort");
    const hup = (data.placedUndated * kTop * unit) / wu;
    if (hup > 0) {
      ctx.fillStyle = c.ink;
      ctx.fillRect(xu, base - Math.max(1, hup), wu, Math.max(1, hup));
    }
    ctx.globalAlpha = fade("weder");
    const hun = Math.min(half, (data.unplacedUndated * kBot * unit) / wu);
    if (hun > 0) {
      ctx.fillStyle = c.fill;
      ctx.fillRect(xu, base + 1, wu, hun);
      ctx.strokeStyle = c.line;
      ctx.lineWidth = 1;
      ctx.strokeRect(xu + 0.5, base + 1.5, wu - 1, Math.max(0, hun - 1));
    }
    ctx.globalAlpha = 1;
    // Baselines.
    ctx.strokeStyle = c.ink;
    ctx.lineWidth = 1;
    for (const [a, b] of [
      [left, L.x1],
      [xu, xu + wu],
    ]) {
      ctx.beginPath();
      ctx.moveTo(a, base + 0.5);
      ctx.lineTo(b, base + 0.5);
      ctx.stroke();
    }
    // The change of scale at 1800.
    const xb = L.bx(41);
    ctx.strokeStyle = c.ground;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(xb - 1, base - 4);
    ctx.lineTo(xb - 1, base + 4);
    ctx.stroke();
    ctx.strokeStyle = c.muted;
    ctx.lineWidth = 1;
    for (const dx of [-3, 1]) {
      ctx.beginPath();
      ctx.moveTo(xb + dx - 2, base + 4);
      ctx.lineTo(xb + dx + 2, base - 4);
      ctx.stroke();
    }

    // Opened mark: its bucket outlined.
    if (open !== null) {
      for (let i = 0; i < NB; i++) {
        const [y0, y1] = bucketYears(i);
        if ((y0 ?? -Infinity) <= open && open <= y1) {
          ctx.strokeStyle = c.accent;
          ctx.lineWidth = 2;
          ctx.strokeRect(L.bx(i) - 1, top, L.bw(i) + 2, hh - top - bottom);
        }
      }
    }

    // Veil outside the range; the undated pair drops out once a range is set.
    const xa = L.xOf(from, "from");
    const xz = L.xOf(to, "to");
    ctx.fillStyle = c.veil;
    if (xa > left) ctx.fillRect(left, 0, xa - left, hh - bottom);
    if (xz < L.x1) ctx.fillRect(xz, 0, L.x1 - xz, hh - bottom);
    if (from !== null || to !== null) ctx.fillRect(xu - 2, 0, wu + 4, hh - bottom);
    ctx.strokeStyle = c.ink;
    ctx.lineWidth = 1.5;
    for (const x of [xa, xz]) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, hh - bottom);
      ctx.stroke();
    }

    // Labels: the half names, each half's largest value, years where they do not collide.
    ctx.font = FONT_HALF;
    ctx.textBaseline = "middle";
    ctx.fillStyle = c.ink;
    ctx.textAlign = "left";
    ctx.fillText("Auf der Karte", left + 4, top + 7);
    ctx.fillStyle = c.muted;
    ctx.fillText("Ohne Ort", left + 4, hh - bottom - 8);
    ctx.font = FONT;
    ctx.textAlign = "right";
    ctx.fillStyle = c.faint;
    ctx.fillText(num(maxTop), left - 6, base - half);
    ctx.fillText(num(maxBot), left - 6, base + half);
    ctx.strokeStyle = c.hairline;
    for (const y of [base - half, base + half]) {
      ctx.beginPath();
      ctx.moveTo(left - 3, y + 0.5);
      ctx.lineTo(left, y + 0.5);
      ctx.stroke();
    }
    ctx.textAlign = "center";
    const ly = hh - 8;
    const taken = [];
    const yearLabel = (text, x) => {
      const tw = ctx.measureText(text).width;
      const b = [x - tw / 2 - 3, x + tw / 2 + 3];
      if (b[0] < 0 || b[1] > w || taken.some(([a, z]) => a < b[1] && b[0] < z)) return;
      taken.push(b);
      ctx.fillStyle = c.faint;
      ctx.fillText(text, x, ly);
    };
    yearLabel("o. J.", xu + wu / 2);
    yearLabel("früher", L.bx(0) + L.bw(0) / 2);
    for (const y of [1800, 1900, 2000, 1850, 1950, EARLY, 1600]) yearLabel(String(y), L.xOf(y, "from"));
    ctx.textBaseline = "alphabetic";
    place();
  }

  function place() {
    if (!L) return;
    hFrom.style.left = `${L.xOf(from, "from")}px`;
    hTo.style.left = `${L.xOf(to, "to")}px`;
    hFrom.setAttribute("aria-valuenow", String(from ?? lo));
    hTo.setAttribute("aria-valuenow", String(to ?? hi));
    hFrom.setAttribute("aria-valuetext", from === null ? "von Anfang an" : `von ${from}`);
    hTo.setAttribute("aria-valuetext", to === null ? "bis heute" : `bis ${to}`);
    if (document.activeElement !== inFrom) inFrom.value = from === null ? "" : String(from);
    if (document.activeElement !== inTo) inTo.value = to === null ? "" : String(to);
    inFrom.placeholder = String(lo);
    inTo.placeholder = String(hi);
  }

  const commit = () => onChange(from, to);
  function set(which, v, now = true) {
    if (which === "from") {
      from = v === null ? null : clamp(v);
      if (from !== null && to !== null && from > to) from = to;
    } else {
      to = v === null ? null : clamp(v);
      if (to !== null && from !== null && to < from) to = from;
    }
    norm();
    draw();
    if (now) commit();
  }

  for (const [el, which] of [
    [hFrom, "from"],
    [hTo, "to"],
  ]) {
    el.addEventListener("keydown", (e) => {
      const cur = which === "from" ? (from ?? EARLY - 1) : (to ?? hi);
      const d = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageUp: 10, PageDown: -10 }[e.key];
      if (d !== undefined) set(which, cur + d);
      else if (e.key === "Home") set(which, which === "from" ? null : lo);
      else if (e.key === "End") set(which, which === "to" ? null : hi);
      else return;
      e.preventDefault();
    });
    el.addEventListener("pointerdown", (e) => {
      el.setPointerCapture(e.pointerId);
      el.focus();
      const move = (ev) => {
        if (!L) return;
        const r = plot.getBoundingClientRect();
        set(which, L.yearAt(ev.clientX - r.left, which), false);
      };
      const up = () => {
        el.removeEventListener("pointermove", move);
        el.removeEventListener("pointerup", up);
        el.removeEventListener("pointercancel", up);
        commit();
      };
      el.addEventListener("pointermove", move);
      el.addEventListener("pointerup", up);
      el.addEventListener("pointercancel", up);
    });
  }
  for (const [el, which] of [
    [inFrom, "from"],
    [inTo, "to"],
  ]) {
    el.addEventListener("change", () => {
      const v = Number(el.value);
      set(which, el.value === "" || !Number.isFinite(v) ? null : v);
    });
  }
  new ResizeObserver(draw).observe(plot);

  return {
    element,
    /** New bars and range from the page state. */
    update(next, state, openYear) {
      data = next;
      from = state.from;
      to = state.to;
      teil = state.teil;
      open = openYear;
      draw();
    },
  };
}
