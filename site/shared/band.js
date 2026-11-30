/** The two dated distributions share the horizontal scale used by the collection matrix. */
import { fitCanvas, h, num, token, updateTip } from "./dom.js";
import { ORIGINS } from "./state.js";
import { BREAK, EARLY, NB, axisLabels, bucketOf, layout } from "./timescale.js";

export function createBand({ domain, getRange, onChange, onPart }) {
  const [lo, hi] = domain;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const handle = (side, name) =>
    h("button", { type: "button", class: `time-handle time-handle-${side}`, role: "slider", "aria-label": name });
  const hFrom = handle("from", "Start year");
  const hTo = handle("to", "End year");
  const plot = h("div", { class: "time-plot" }, canvas, hFrom, hTo);
  function part(code, title) {
    const count = h("span", { class: "time-count" });
    const button = h("button", { type: "button", class: "time-part", onclick: () => onPart(code) },
      h("span", { text: title }), count);
    return {
      button,
      update(n, pressed) {
        const value = num(n);
        if (count.textContent !== value) count.textContent = value;
        button.disabled = !n && !pressed;
        button.setAttribute("aria-pressed", String(pressed));
      },
    };
  }
  const dateOnly = part("datum", "Without place");
  const placeOnly = part("ort", "Undated, with place");
  const neither = part("weder", "Undated, without place");
  const element = h("div", {
    class: "time-chart",
    role: "group",
    "aria-label": "Dated record distribution by year",
    "aria-description": "Records on the map are above the line. Records without place are below. Each half uses its own count scale.",
  }, h("span", { class: "time-label", text: "On the map" }), plot, dateOnly.button);
  const navigation = h("div", { class: "time-parts", role: "group", "aria-label": "Explore undated records" },
    placeOnly.button, neither.button);

  let from = null;
  let to = null;
  let data = null;
  let activePart = null;
  let openYear = null;
  let scale = null;
  let baseline = 0;

  const clamp = (v) => Math.min(hi, Math.max(lo, Math.round(v)));
  const readRange = () => ({ from, to } = getRange());
  const bound = (v, edge) => String(v ?? edge);

  function draw() {
    const width = plot.clientWidth;
    const height = plot.clientHeight;
    if (!width || !height || !data) return;
    const { ctx } = fitCanvas(canvas, { w: width, ht: height });
    // The handles extend outwards. Reserve space for each target and its focus ring.
    const left = 26;
    const right = width - 26;
    scale = right - left > 4 ? layout(left, right) : null;
    if (!scale) return;
    const center = (height - 18) / 2;
    baseline = center;
    const half = center - 2;
    const placed = data.placed.map((origins) => origins.reduce((total, n) => total + n, 0));
    const topMax = Math.max(1, ...placed);
    const bottomMax = Math.max(1, ...data.unplaced);
    const tone = (code) => activePart && activePart !== code ? 0.34 : 1;
    const ink = token("--ink");
    const muted = token("--muted");
    const accent = token("--accent");
    const fill = token("--noplace-line");
    const originPaint = {
      institution: { color: ink },
      authority: { color: token("--auth") },
      agent: { color: token("--llm"), dash: [2, 1.5] },
      ruleLink: { color: token("--rule"), dash: [] },
      ruleText: { color: token("--rule"), dash: [1, 1.5] },
    };

    for (let i = 0; i < NB; i++) {
      const x = scale.bx(i);
      const dx = scale.bw(i);
      const bar = dx - Math.min(0.75, dx / 4);
      ctx.globalAlpha = tone("karte");
      if (placed[i] > 0) {
        let y = center;
        const barHeight = Math.max(1, half * placed[i] / topMax);
        data.placed[i].forEach((n, k) => {
          if (!n) return;
          const dy = barHeight * n / placed[i];
          y -= dy;
          const paint = originPaint[ORIGINS[k]?.key] ?? originPaint.institution;
          if (paint.dash && bar >= 3 && dy >= 3) {
            ctx.strokeStyle = paint.color;
            ctx.lineWidth = 1;
            ctx.setLineDash(paint.dash);
            ctx.strokeRect(x + 0.5, y + 0.5, bar - 1, dy - 1);
            ctx.setLineDash([]);
          } else {
            ctx.fillStyle = paint.color;
            ctx.fillRect(x, y, bar, dy);
          }
        });
      }
      ctx.globalAlpha = tone("datum");
      ctx.fillStyle = fill;
      if (data.unplaced[i] > 0) {
        const dy = Math.max(1, half * data.unplaced[i] / bottomMax);
        ctx.fillRect(x, center + 1, bar, dy);
      }
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = muted;
    ctx.fillRect(left, center, right - left, 1);

    const start = scale.xOf(from, "from");
    const end = scale.xOf(to, "to");
    ctx.fillStyle = token("--veil");
    if (from !== null) ctx.fillRect(left, 0, start - left, center * 2);
    if (to !== null) ctx.fillRect(end, 0, right - end, center * 2);

    if (openYear !== null) {
      const bucket = bucketOf(openYear);
      ctx.strokeStyle = accent;
      ctx.lineWidth = 1.5;
      ctx.strokeRect(scale.bx(bucket), 1, scale.bw(bucket), center * 2 - 1);
    }
    for (const [el, x, value, min, max] of [
      [hFrom, start, from, lo, to ?? hi],
      [hTo, end, to, from ?? lo, hi],
    ]) {
      const earlier = el === hFrom;
      el.style.left = `${x}px`;
      el.style.top = `${center}px`;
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
      ctx.fillRect(x - 0.5, 0, 1, center * 2 + 1);
    }

    ctx.font = '500 11px "Inter", system-ui, sans-serif';
    ctx.textAlign = "center";
    ctx.fillStyle = muted;
    const labelY = height - 3;
    const labels = axisLabels(ctx, width, 3);
    labels.put(`Before ${EARLY}`, Math.max(35, scale.bx(0) + scale.bw(0) / 2), labelY);
    for (const y of [BREAK, 2000, 1900, 1500]) labels.put(String(y), scale.xOf(y, "from"), labelY);
    // Name the change in horizontal scale with a break at 1800.
    const split = scale.xOf(BREAK, "from");
    ctx.strokeStyle = token("--ground");
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(split, center - 3);
    ctx.lineTo(split, center + 4);
    ctx.stroke();
    ctx.strokeStyle = muted;
    ctx.lineWidth = 1;
    for (const dx of [-2, 1]) {
      ctx.beginPath();
      ctx.moveTo(split + dx - 1, center + 3);
      ctx.lineTo(split + dx + 1, center - 2);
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
  function overLowerHalf(e) {
    if (!scale || dateOnly.button.disabled) return false;
    const r = plot.getBoundingClientRect();
    const x = e.clientX - r.left;
    const y = e.clientY - r.top;
    return x >= scale.x0 && x <= scale.x1 && y > baseline && y <= baseline * 2;
  }
  canvas.addEventListener("click", (e) => {
    if (overLowerHalf(e)) onPart("datum");
  });
  canvas.addEventListener("pointermove", (e) => {
    canvas.style.cursor = overLowerHalf(e) ? "pointer" : "";
  });
  new ResizeObserver(draw).observe(plot);
  document.fonts?.ready.then(draw);

  return {
    element,
    navigation,
    update(next, state, year, composition) {
      data = next;
      from = state.from;
      to = state.to;
      activePart = state.teil;
      openYear = year;
      dateOnly.update(composition.dateOnly, activePart === "datum");
      placeOnly.update(composition.placeOnly, activePart === "ort");
      neither.update(composition.neither, activePart === "weder");
      draw();
    },
  };
}
