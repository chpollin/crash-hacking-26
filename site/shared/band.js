/** Dated record counts on the horizontal scale shared with the collection matrix. */
import { fitCanvas, h, num, token, updateTip } from "./dom.js";
import { BREAK, EARLY, NB, axisLabels, bucketOf, layout } from "./timescale.js";

export function createBand({ domain, getRange, onChange, onPart }) {
  const [lo, hi] = domain;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const handle = (side, name) =>
    h("button", { type: "button", class: `time-handle time-handle-${side}`, role: "slider", "aria-label": name });
  const hFrom = handle("from", "Start year");
  const hTo = handle("to", "End year");
  const plot = h("div", { class: "time-plot" }, canvas, hFrom, hTo);
  const element = h("div", {
    class: "time-chart",
    role: "group",
    "aria-label": "Dated records by decade",
    "aria-description": "Bar height shows the number of records in each decade. Dates before 1400 share one bar. The decades from 1400 to 1799 are compressed horizontally.",
  }, plot);
  const count = h("span", { class: "time-count" });
  const navigation = h("button", {
    type: "button", class: "time-part", disabled: true, onclick: () => onPart("undatiert"),
  }, h("span", { text: "Undated" }), count);

  let from = null;
  let to = null;
  let counts = null;
  let approx = false;
  let openYear = null;
  let scale = null;

  const clamp = (v) => Math.min(hi, Math.max(lo, Math.round(v)));
  const readRange = () => ({ from, to } = getRange());
  const bound = (v, edge) => String(v ?? edge);

  function draw() {
    const width = plot.clientWidth;
    const height = plot.clientHeight;
    if (!width || !height || !counts) return;
    const { ctx } = fitCanvas(canvas, { w: width, ht: height });
    // The handles extend outwards. Reserve space for each target and its focus ring.
    const left = 26;
    const right = width - 26;
    scale = right - left > 4 ? layout(left, right) : null;
    if (!scale) return;
    const baseline = height - 20;
    const top = 16;
    const available = baseline - top;
    const peak = Math.max(...counts);
    const ink = token("--ink");
    const muted = token("--muted");
    const accent = token("--accent");

    if (peak > 0) {
      ctx.fillStyle = token("--hairline");
      ctx.fillRect(left, top, right - left, 1);
      ctx.fillStyle = muted;
      for (let i = 0; i < NB; i++) {
        const bucketWidth = scale.bw(i);
        const bar = bucketWidth - Math.min(0.75, bucketWidth / 4);
        const barHeight = available * counts[i] / peak;
        ctx.fillRect(scale.bx(i), baseline - barHeight, bar, barHeight);
      }
    }
    ctx.fillStyle = ink;
    ctx.fillRect(left, baseline, right - left, 1);

    const start = scale.xOf(from, "from");
    const end = scale.xOf(to, "to");
    ctx.fillStyle = token("--veil");
    if (from !== null) ctx.fillRect(left, top, start - left, available);
    if (to !== null) ctx.fillRect(end, top, right - end, available);

    if (openYear !== null) {
      const bucket = bucketOf(openYear);
      ctx.strokeStyle = accent;
      ctx.lineWidth = 1.5;
      ctx.strokeRect(scale.bx(bucket), top, scale.bw(bucket), available);
    }
    for (const [el, x, value, min, max] of [
      [hFrom, start, from, lo, to ?? hi],
      [hTo, end, to, from ?? lo, hi],
    ]) {
      const earlier = el === hFrom;
      el.style.left = `${x}px`;
      el.style.top = `${baseline - 6}px`;
      el.setAttribute("aria-valuemin", String(min));
      el.setAttribute("aria-valuemax", String(max));
      el.setAttribute("aria-valuenow", bound(value, earlier ? lo : hi));
      const label = value === null
        ? (earlier ? `From the earliest year (${lo})` : `Through the latest year (${hi})`)
        : `${earlier ? "From" : "Through"} ${value}`;
      el.setAttribute("aria-valuetext", label);
      el.dataset.tip = label;
      updateTip(el);
      ctx.fillStyle = value === null ? muted : accent;
      ctx.fillRect(x - 0.5, top, 1, available + 1);
    }

    ctx.font = '500 11px "Inter", system-ui, sans-serif';
    ctx.textAlign = "left";
    ctx.fillStyle = muted;
    const scaleLabel = peak > 0 ? `Tallest bar: ${approx ? "about " : ""}${num(peak)} records` : "No dated records";
    ctx.fillText(scaleLabel, left, 11);
    ctx.textAlign = "center";
    const labelY = height - 3;
    const labels = axisLabels(ctx, width, 3);
    labels.put(`Before ${EARLY}`, Math.max(35, scale.bx(0) + scale.bw(0) / 2), labelY);
    for (const y of [BREAK, 2000, 1900, 1500]) labels.put(String(y), scale.xOf(y, "from"), labelY);
    // Name the change in horizontal scale with a break at 1800.
    const split = scale.xOf(BREAK, "from");
    ctx.strokeStyle = token("--ground");
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(split, baseline - 3);
    ctx.lineTo(split, baseline + 4);
    ctx.stroke();
    ctx.strokeStyle = muted;
    ctx.lineWidth = 1;
    for (const dx of [-2, 1]) {
      ctx.beginPath();
      ctx.moveTo(split + dx - 1, baseline + 3);
      ctx.lineTo(split + dx + 1, baseline - 2);
      ctx.stroke();
    }
  }

  const commit = () => onChange(from, to);
  function set(which, year) {
    const v = year === null ? null : clamp(year);
    if (which === "from") {
      from = v === null || v <= lo ? null : Math.min(v, to ?? hi);
    } else {
      to = v === null || v >= hi ? null : Math.max(v, from ?? lo);
    }
    draw();
  }

  for (const [el, which] of [[hFrom, "from"], [hTo, "to"]]) {
    el.addEventListener("keydown", (e) => {
      readRange();
      const cur = which === "from" ? from ?? lo : to ?? hi;
      const delta = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageUp: 10, PageDown: -10 }[e.key];
      if (delta !== undefined) set(which, cur + delta);
      else if (e.key === "Home") set(which, lo);
      else if (e.key === "End") set(which, hi);
      else return;
      e.preventDefault();
      commit();
    });
    el.addEventListener("pointerdown", (e) => {
      if (!scale || e.button !== 0 || !e.isPrimary) return;
      readRange();
      el.setPointerCapture(e.pointerId);
      el.focus({ preventScroll: true });
      const previous = which === "from" ? from : to;
      const grip = scale.xOf(previous, which);
      const offset = e.clientX - plot.getBoundingClientRect().left - grip;
      let moved = false;
      const move = (ev) => {
        if (!scale || ev.pointerId !== e.pointerId || (!moved && Math.abs(ev.clientX - e.clientX) < 2)) return;
        moved = true;
        const x = ev.clientX - plot.getBoundingClientRect().left - offset;
        set(which, scale.yearAt(x, which));
      };
      const finish = (ev) => {
        if (ev.pointerId !== e.pointerId) return;
        el.removeEventListener("pointermove", move);
        el.removeEventListener("pointerup", finish);
        el.removeEventListener("lostpointercapture", finish);
        if (ev.type === "pointerup" && moved) commit();
        else if (moved) set(which, previous);
      };
      el.addEventListener("pointermove", move);
      el.addEventListener("pointerup", finish);
      el.addEventListener("lostpointercapture", finish);
    });
  }
  new ResizeObserver(draw).observe(plot);
  document.fonts?.ready.then(draw);

  return {
    element,
    navigation,
    update(next, state, year, composition) {
      counts = next.placed.map((origins, i) => origins.reduce((n, count) => n + count, next.unplaced[i]));
      approx = next.approx;
      from = state.from;
      to = state.to;
      openYear = year;
      const undated = composition.placeOnly + composition.neither;
      const active = state.teil === "undatiert";
      const label = num(undated);
      if (count.textContent !== label) count.textContent = label;
      navigation.disabled = !undated && !active;
      navigation.setAttribute("aria-pressed", String(active));
      draw();
    },
  };
}
