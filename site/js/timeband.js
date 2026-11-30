/**
 * The time band of the filter bar: shown records per year (or per bin width over a long span),
 * stacked by placement origin, with a range of two handles that writes von and bis. The bars
 * follow every filter but the band's own range, so the reader sees what lies outside it. Two
 * number inputs beside the band are its keyboard and text equivalent.
 */
import { h } from "./dom.js";
import { ORIGINS } from "./state.js";

const color = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#000";

/**
 * Draw bars into a canvas sized to its box. A bucket is a number (one colour) or an array of
 * three origin counts (stacked).
 * @param {HTMLCanvasElement} canvas
 * @param {Array<number|number[]>} buckets
 * @param {{first: number, step: number, from?: number|null, to?: number|null, single?: string}} o
 */
export function drawBars(canvas, buckets, o) {
  const w = canvas.clientWidth;
  const hh = canvas.clientHeight;
  if (!w || !hh) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(hh * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, hh);
  const totals = buckets.map((b) => (Array.isArray(b) ? b.reduce((x, y) => x + y, 0) : b));
  const max = Math.max(1, ...totals);
  const bw = w / buckets.length;
  const fills = o.single ? [color(o.single)] : ORIGINS.map((x) => color(x.token));
  ctx.fillStyle = color("--hairline");
  ctx.fillRect(0, hh - 1, w, 1);
  buckets.forEach((b, i) => {
    const y0 = o.first + i * o.step;
    const y1 = y0 + o.step - 1;
    const out = (o.from != null && y1 < o.from) || (o.to != null && y0 > o.to);
    ctx.globalAlpha = out ? 0.3 : 1;
    const parts = Array.isArray(b) ? b : [b];
    let top = hh - 1;
    parts.forEach((v, k) => {
      if (!v) return;
      // At least one pixel, so a bucket with few records stays visible.
      const bh = Math.max(1, ((hh - 2) * v) / max);
      ctx.fillStyle = fills[k] ?? fills[0];
      ctx.fillRect(i * bw + (bw > 3 ? 0.5 : 0), top - bh, Math.max(1, bw - (bw > 3 ? 1 : 0)), bh);
      top -= bh;
    });
  });
  ctx.globalAlpha = 1;
}

/**
 * @param {{first: number, last: number, onChange: (from: number|null, to: number|null) => void}} options
 */
export function createTimeBand({ first, last, onChange }) {
  const span = last + 1 - first;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const range = h("div", { class: "band-range" });
  const handle = (label) => h("button", { type: "button", class: "band-handle", role: "slider", "aria-label": label, "aria-valuemin": first, "aria-valuemax": last });
  const hFrom = handle("Zeitraum von");
  const hTo = handle("Zeitraum bis");
  const band = h("div", { class: "band" }, canvas, range, hFrom, hTo);
  const inFrom = h("input", { type: "number", min: first, max: last, step: 1, inputmode: "numeric", id: "von" });
  const inTo = h("input", { type: "number", min: first, max: last, step: 1, inputmode: "numeric", id: "bis" });
  const element = h(
    "div",
    {},
    band,
    h("div", { class: "band-ends" }, h("span", { text: String(first) }), h("span", { text: String(last) })),
    h("div", { class: "range-inputs" }, h("label", {}, "von", inFrom), h("label", {}, "bis", inTo)),
  );

  let from = first;
  let to = last;
  let last_ = { hist: [], step: 1 };

  const clamp = (v) => Math.min(last, Math.max(first, Math.round(v)));
  function place() {
    const l = ((from - first) / span) * 100;
    const r = ((to + 1 - first) / span) * 100;
    hFrom.style.left = `${l}%`;
    hTo.style.left = `${r}%`;
    range.style.left = `${l}%`;
    range.style.width = `${r - l}%`;
    hFrom.setAttribute("aria-valuenow", from);
    hTo.setAttribute("aria-valuenow", to);
    hFrom.setAttribute("aria-valuetext", `von ${from}`);
    hTo.setAttribute("aria-valuetext", `bis ${to}`);
    if (document.activeElement !== inFrom) inFrom.value = String(from);
    if (document.activeElement !== inTo) inTo.value = String(to);
  }
  function redraw() {
    drawBars(canvas, last_.hist, { first, step: last_.step, from, to });
  }
  const commit = () => onChange(from === first ? null : from, to === last ? null : to);
  function set(which, v, now = true) {
    if (which === "from") from = Math.min(clamp(v), to);
    else to = Math.max(clamp(v), from);
    place();
    redraw();
    if (now) commit();
  }

  for (const [el, which] of [
    [hFrom, "from"],
    [hTo, "to"],
  ]) {
    el.addEventListener("keydown", (e) => {
      const cur = which === "from" ? from : to;
      const d = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageUp: 10, PageDown: -10 }[e.key];
      if (d !== undefined) set(which, cur + d);
      else if (e.key === "Home") set(which, first);
      else if (e.key === "End") set(which, last);
      else return;
      e.preventDefault();
    });
    el.addEventListener("pointerdown", (e) => {
      el.setPointerCapture(e.pointerId);
      el.focus();
      const move = (ev) => {
        const r = band.getBoundingClientRect();
        const yr = first + ((ev.clientX - r.left) / r.width) * span;
        set(which, which === "from" ? yr : yr - 1, false);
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
      if (el.value === "" || !Number.isFinite(v)) set(which, which === "from" ? first : last);
      else set(which, v);
    });
  }
  new ResizeObserver(redraw).observe(band);

  return {
    element,
    /** New bars and range from the page state. */
    update(hist, step, f, t) {
      last_ = { hist, step };
      from = f ?? first;
      to = t ?? last;
      place();
      redraw();
    },
  };
}
