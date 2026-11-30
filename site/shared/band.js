/**
 * The time band, full width at the foot (design variant B): a mirrored histogram on the shared
 * time scale of timescale.js. Records on the map stand above the baseline (ink, LLM
 * placements hollow in the LLM colour), records without place below it (light fill with an
 * outline); after a gap the undated block "o. J.", placed undated above (Nur Ort), neither place
 * nor date below, each with its count where the band is wide enough (capped at the half's
 * height). Each half has its own scale, named by its largest value at the left edge, because the
 * map holds a few hundred records and the rest several hundred thousand.
 *
 * The parts without a map place are entries into the Ohne Ort view (UI-02, replacing the
 * composition bar): a click on the lower half or its label "Ohne Ort" chooses the dated records
 * without place (teil=datum), the two halves of the undated block choose teil=ort and
 * teil=weder. Label and halves are buttons, so the keyboard reaches them.
 *
 * Two handles set the range (veil outside it); arrows move a handle by a year, PageUp and
 * PageDown by ten; a handle's year is its tooltip. The text equivalent is the Zeit facet of the
 * sidebar (filterbar.js). The bars follow every filter but the band's own range.
 */
import { h, num, updateTip } from "./dom.js";
import { OI } from "./state.js";
import { EARLY, NB, bucketYears, layout } from "./timescale.js";

const color = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#000";
const FONT = '500 11px "Inter", system-ui, sans-serif';
const FONT_HALF = '600 11px "Inter", system-ui, sans-serif';

/**
 * @param {{domain: [number, number], onChange: (from: number|null, to: number|null) => void, onPart: (code: string) => void}} options
 */
export function createBand({ domain, onChange, onPart }) {
  const [lo, hi] = domain;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const handle = (label) => h("button", { type: "button", class: "band-handle", role: "slider", "aria-label": label, "aria-valuemin": lo, "aria-valuemax": hi });
  const hFrom = handle("Zeitraum von");
  const hTo = handle("Zeitraum bis");
  const part = (code, cls) => h("button", { type: "button", class: cls, onclick: () => onPart(code) });
  const lowerBtn = part("datum", "band-half");
  lowerBtn.textContent = "Ohne Ort";
  const undUp = part("ort", "band-und");
  const undDown = part("weder", "band-und");
  const plot = h("div", { class: "band-plot" }, canvas, hFrom, hTo, lowerBtn, undUp, undDown);
  const element = h("section", { class: "band", "aria-label": "Zeitband" }, plot);

  let from = null;
  let to = null;
  let data = null;
  let teil = null;
  let open = null;
  let L = null;
  let geo = null;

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
      heat: color("--heat-min"),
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
    const gap = phone ? 10 : 16;
    const wu = phone ? 10 : 12;
    // The undated block: its bar at the right edge, the two counts left of it where room allows.
    ctx.font = FONT;
    const nUp = num(data.placedUndated);
    const nDown = num(data.unplacedUndated);
    // The two parts are named, not only counted (independent check of the start-page round).
    const lUp = `mit Ort ${nUp}`;
    const lDown = `ohne Ort ${nDown}`;
    const showN = true;
    const ru = showN ? Math.max(ctx.measureText(lUp).width, ctx.measureText(lDown).width) + 6 + wu : Math.max(wu, ctx.measureText("o. J.").width);
    const xu = w - right - wu;
    const xr = w - right - ru;
    L = layout(left, xr - gap);
    // Geometry of the lower half and the undated block, for clicks and the part buttons.
    geo = { left, x1: L.x1, base, top, bottom: hh - bottom };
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
    // Undated pair: one slim bar on each half's scale, capped at the half; the count names it.
    ctx.globalAlpha = fade("ort");
    const hup = Math.min(half, data.placedUndated * kTop);
    if (hup > 0) {
      // Placed but undated (Nur Ort): the grey of its composition part, outlined, not the
      // institution's ink.
      ctx.fillStyle = c.heat;
      ctx.fillRect(xu, base - Math.max(1, hup), wu, Math.max(1, hup));
      ctx.strokeStyle = c.line;
      ctx.lineWidth = 1;
      ctx.strokeRect(xu + 0.5, base - Math.max(1, hup) + 0.5, wu - 1, Math.max(0, hup - 1));
    }
    ctx.globalAlpha = fade("weder");
    const hun = Math.min(half, data.unplacedUndated * kBot);
    if (hun > 0) {
      ctx.fillStyle = c.fill;
      ctx.fillRect(xu, base + 1, wu, hun);
      ctx.strokeStyle = c.line;
      ctx.lineWidth = 1;
      ctx.strokeRect(xu + 0.5, base + 1.5, wu - 1, Math.max(0, hun - 1));
    }
    ctx.globalAlpha = 1;
    if (showN) {
      ctx.font = FONT;
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      ctx.fillStyle = c.muted;
      if (data.placedUndated) ctx.fillText(lUp, xu - 5, base - Math.max(7, Math.min(half, Math.max(1, hup)) / 2));
      if (data.unplacedUndated) ctx.fillText(lDown, xu - 5, base + Math.max(7, Math.min(half, Math.max(1, hun)) / 2));
    }
    const tipUp = `Ohne Jahr, mit Ort: ${nUp} · in der Ansicht Ohne Ort zeigen`;
    const tipDown = `Ohne Jahr und ohne Ort: ${nDown} · in der Ansicht Ohne Ort zeigen`;
    for (const [btn, y0, y1, n, tip] of [
      [undUp, top, base, data.placedUndated, tipUp],
      [undDown, base, hh - bottom, data.unplacedUndated, tipDown],
    ]) {
      btn.hidden = !n || from !== null || to !== null;
      Object.assign(btn.style, { left: `${xr}px`, top: `${y0}px`, width: `${w - right - xr}px`, height: `${y1 - y0}px` });
      btn.setAttribute("aria-label", tip.replace(" · ", ", "));
      btn.dataset.tip = tip;
      btn.setAttribute("aria-pressed", String(teil === (btn === undUp ? "ort" : "weder")));
    }
    lowerBtn.style.left = `${left + 2}px`;
    lowerBtn.style.top = `${hh - bottom - 16}px`;
    lowerBtn.setAttribute("aria-pressed", String(teil === "datum"));
    lowerBtn.dataset.tip = "Datiert, ohne Ort: in der Ansicht Ohne Ort zeigen";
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
    if (from !== null || to !== null) ctx.fillRect(xr - 2, 0, w - right - xr + 4, hh - bottom);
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
    ctx.textAlign = "right";
    const und = "o. J.";
    ctx.fillStyle = c.faint;
    ctx.fillText(und, w - right + 2, ly);
    taken.push([Math.min(xr, w - right - ctx.measureText(und).width) - 4, w]);
    ctx.textAlign = "center";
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
    hFrom.dataset.tip = from === null ? `von Anfang an (${lo})` : `von ${from}`;
    hTo.dataset.tip = to === null ? `bis heute (${hi})` : `bis ${to}`;
    updateTip(hFrom);
    updateTip(hTo);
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
  // A click on the lower half (dated, without place) opens those records in the Ohne Ort view.
  const inLower = (e) => {
    if (!geo) return false;
    const r = plot.getBoundingClientRect();
    const x = e.clientX - r.left;
    const y = e.clientY - r.top;
    return x >= geo.left && x <= geo.x1 && y > geo.base && y <= geo.bottom;
  };
  canvas.addEventListener("click", (e) => inLower(e) && onPart("datum"));
  canvas.addEventListener("pointermove", (e) => (canvas.style.cursor = inLower(e) ? "pointer" : ""));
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
