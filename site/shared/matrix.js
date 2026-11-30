/**
 * Provider × time matrix of the chosen part (design variant B), by default the records without
 * place: one row per provider by count, the rest in a final row, one column per slot of the
 * shared time scale (früher, the centuries 1400–1799, the decades from 1800), the undated
 * column set apart. Single-hue sequential cells on a log scale; a zero cell stays empty. A
 * click or Enter on a cell sets provider and time filter; the matrix itself ignores those two
 * filters and marks them instead, so it keeps showing where the rest lies.
 */
import { h, num, years } from "./dom.js";
import { NCOL, UNDATED_COL, colYears, layout } from "./timescale.js";

const ROW_H = 18;
const AXIS_H = 18;
const color = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#000";
const rgb = (s) => (/^#[0-9a-f]{6}$/i.test(s) ? [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16)) : [128, 128, 128]);
const PLACES_SHOWN = 5;

const TITLES = {
  null: "Ohne Ort nach Bestand und Zeit",
  karte: "Auf der Karte nach Bestand und Zeit",
  datum: "Nur Datum nach Bestand und Zeit",
  ort: "Nur Ort nach Bestand und Ort",
  weder: "Weder Ort noch Datum nach Bestand",
};

/**
 * @param {{onCell: (slugs: string[], col: number) => void}} options
 */
export function createMatrix({ onCell }) {
  const title = h("h2", { id: "matrix-title" });
  const keyLo = h("span", { class: "num", text: "1" });
  const keyHi = h("span", { class: "num" });
  const ramp = h("span", { class: "ramp", "aria-hidden": "true" }, [0, 0.25, 0.5, 0.75, 1].map((t) => h("i", { style: `--t:${t}` })));
  const key = h("span", { class: "matrix-key", title: "Datensätze je Zelle, logarithmisch" }, keyLo, ramp, keyHi);
  const rowsEl = h("ul", { class: "matrix-rows" });
  const canvas = h("canvas", { tabindex: "0", role: "grid", "aria-labelledby": "matrix-title", "aria-describedby": "matrix-live" });
  const tip = h("div", { class: "tip", hidden: true });
  const live = h("p", { class: "visually-hidden", id: "matrix-live", "aria-live": "polite" });
  const plot = h("div", { class: "matrix-plot" }, canvas, tip);
  const empty = h("p", { class: "more", text: "Keine Datensätze für diese Auswahl.", hidden: true });
  const body = h("div", { class: "matrix-body" }, rowsEl, plot);
  // "Nur Ort": the places of the placed but undated records, largest first (PRINCIPLES-01).
  const placeList = h("ol", { class: "place-list", "aria-label": "Orte der Datensätze ohne Datum", hidden: true });
  const element = h("section", { class: "matrix", "aria-labelledby": "matrix-title" }, h("div", { class: "matrix-head" }, title, key), body, placeList, empty, live);

  let data = { rows: [], max: 0 };
  let state = null;
  let lines = [];
  let L = null;
  let undX = 0;
  let undW = 0;
  let cursor = null;

  /** Rows that fit the height: the largest providers, then one row for the rest. */
  function fitRows() {
    const room = Math.max(3, Math.floor((body.clientHeight - AXIS_H) / ROW_H) || 18);
    const rows = data.rows;
    if (rows.length <= room) return rows.map((r) => ({ label: r.name, slugs: [r.slug], cells: r.cells }));
    const head = rows.slice(0, room - 1).map((r) => ({ label: r.name, slugs: [r.slug], cells: r.cells }));
    const rest = rows.slice(room - 1);
    const cells = new Array(NCOL).fill(0);
    for (const r of rest) r.cells.forEach((v, i) => (cells[i] += v));
    head.push({ label: `weitere ${rest.length} Bestände`, slugs: rest.map((r) => r.slug), cells, rest: true });
    return head;
  }

  function colAt(x) {
    if (!L) return null;
    if (x >= undX && x <= undX + undW) return UNDATED_COL;
    for (let c = 0; c < UNDATED_COL; c++) if (x >= L.cx(c) && x < L.cx(c) + L.cw(c)) return c;
    return null;
  }
  const cellText = (r, c) => {
    const line = lines[r];
    const y = colYears(c);
    const when = y === null ? "ohne Jahr" : y[0] === null ? "vor 1400" : years(y[0], y[1]);
    const n = line.cells[c];
    return `${line.label}, ${when}: ${num(n)} ${Math.round(n) === 1 ? "Datensatz" : "Datensätze"}`;
  };

  function draw() {
    const w = plot.clientWidth;
    const hh = plot.clientHeight;
    if (!w || !hh) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(hh * dpr);
    canvas.style.width = `${w}px`;
    canvas.style.height = `${hh}px`;
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, hh);
    const gap = 6;
    const unit = (w - gap - 4) / (36 + 1.5);
    L = layout(0, 36 * unit + 4, 3);
    undX = L.x1 + gap;
    undW = w - undX;
    const lo = rgb(color("--heat-min"));
    const hi = rgb(color("--heat-max"));
    const lmax = Math.log10(1 + data.max || 1);
    const fill = (v) => {
      const t = Math.min(1, Math.log10(1 + v) / lmax);
      return `rgb(${lo.map((a, i) => Math.round(a + (hi[i] - a) * t)).join(",")})`;
    };
    const xOfCol = (c) => (c === UNDATED_COL ? [undX, undW] : [L.cx(c), L.cw(c)]);
    lines.forEach((line, r) => {
      const y = r * ROW_H;
      for (let c = 0; c < NCOL; c++) {
        const v = line.cells[c];
        if (!v) continue;
        const [x, cw] = xOfCol(c);
        ctx.fillStyle = fill(v);
        ctx.fillRect(x + 0.5, y + 1, Math.max(1, cw - 1), ROW_H - 2);
      }
    });
    const gridH = lines.length * ROW_H;
    // The chosen time range: veil the columns outside it; the undated column once a range is set.
    if (state && (state.from !== null || state.to !== null)) {
      ctx.fillStyle = color("--veil");
      for (let c = 0; c < NCOL; c++) {
        const yy = colYears(c);
        const out = yy === null || (state.from !== null && yy[1] < state.from) || (state.to !== null && yy[0] !== null && yy[0] > state.to);
        if (!out) continue;
        const [x, cw] = xOfCol(c);
        ctx.fillRect(x, 0, cw, gridH);
      }
    }
    // The chosen providers: an accent frame around their rows.
    if (state?.providers) {
      ctx.strokeStyle = color("--accent");
      ctx.lineWidth = 1.5;
      lines.forEach((line, r) => {
        if (line.slugs.every((s) => state.providers.has(s))) ctx.strokeRect(0.75, r * ROW_H + 0.75, w - 1.5, ROW_H - 1.5);
      });
    }
    if (cursor && document.activeElement === canvas && lines[cursor[0]]) {
      const [x, cw] = xOfCol(cursor[1]);
      ctx.strokeStyle = color("--focus");
      ctx.lineWidth = 2;
      ctx.strokeRect(x, cursor[0] * ROW_H, cw, ROW_H);
    }
    // Column labels where they fit.
    ctx.font = '500 11px "Inter", system-ui, sans-serif';
    ctx.fillStyle = color("--faint");
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    const ly = gridH + AXIS_H / 2 + 1;
    const taken = [];
    const put = (text, x) => {
      const tw = ctx.measureText(text).width;
      const b = [x - tw / 2 - 2, x + tw / 2 + 2];
      if (b[0] < 0 || b[1] > w || taken.some(([a, z]) => a < b[1] && b[0] < z)) return;
      taken.push(b);
      ctx.fillText(text, x, ly);
    };
    put("o. J.", undX + undW / 2);
    put("1800", L.cx(5));
    put("1900", L.cx(15));
    put("2000", L.cx(25));
    put("1400", L.cx(1));
    put("1850", L.cx(10));
    put("1950", L.cx(20));
  }

  function render() {
    lines = fitRows();
    empty.hidden = lines.length > 0;
    body.hidden = lines.length === 0;
    rowsEl.replaceChildren(...lines.map((l) => h("li", { title: l.label, class: l.rest ? "rest" : null, text: l.label })));
    if (cursor && !lines[cursor[0]]) cursor = null;
    // A cell announced before the data changed may no longer hold that count.
    live.textContent = cursor && document.activeElement === canvas ? cellText(cursor[0], cursor[1]) : "";
    draw();
  }

  function pick(e) {
    const r = canvas.getBoundingClientRect();
    const row = Math.floor((e.clientY - r.top) / ROW_H);
    const col = colAt(e.clientX - r.left);
    if (row < 0 || row >= lines.length || col === null) return null;
    return [row, col];
  }
  canvas.addEventListener("pointermove", (e) => {
    const p = pick(e);
    if (!p || !lines[p[0]].cells[p[1]]) {
      tip.hidden = true;
      return;
    }
    tip.textContent = cellText(p[0], p[1]);
    tip.hidden = false;
    const r = canvas.getBoundingClientRect();
    const x = e.clientX - r.left;
    tip.style.left = `${Math.max(4, Math.min(x - tip.offsetWidth / 2, plot.clientWidth - tip.offsetWidth - 4))}px`;
    tip.style.top = `${Math.max(0, (p[0] + 1) * ROW_H + 4)}px`;
  });
  canvas.addEventListener("pointerleave", () => {
    tip.hidden = true;
    if (document.activeElement !== canvas) live.textContent = "";
  });
  canvas.addEventListener("click", (e) => {
    const p = pick(e);
    if (p) cursor = p;
    if (p && lines[p[0]].cells[p[1]]) onCell(lines[p[0]].slugs, p[1]);
  });
  canvas.addEventListener("focus", () => {
    if (!cursor && lines.length) cursor = [0, lines[0].cells.findIndex((v) => v > 0)];
    if (cursor && cursor[1] < 0) cursor[1] = 0;
    if (cursor) live.textContent = cellText(cursor[0], cursor[1]);
    draw();
  });
  canvas.addEventListener("blur", () => {
    live.textContent = "";
    draw();
  });
  canvas.addEventListener("keydown", (e) => {
    if (!cursor) return;
    const d = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key];
    if (d) {
      cursor = [Math.min(lines.length - 1, Math.max(0, cursor[0] + d[0])), Math.min(NCOL - 1, Math.max(0, cursor[1] + d[1]))];
      live.textContent = cellText(cursor[0], cursor[1]);
      draw();
      e.preventDefault();
    } else if (e.key === "Enter" || e.key === " ") {
      if (lines[cursor[0]].cells[cursor[1]]) onCell(lines[cursor[0]].slugs, cursor[1]);
      e.preventDefault();
    }
  });
  new ResizeObserver(render).observe(body);

  return {
    element,
    update(next, st) {
      data = next;
      state = st;
      title.textContent = TITLES[st.teil] ?? TITLES.null;
      const shown = (next.places ?? []).slice(0, PLACES_SHOWN);
      const rest = (next.places ?? []).length - shown.length;
      placeList.hidden = !shown.length;
      placeList.replaceChildren(
        ...shown.map((p) => h("li", {}, h("span", { text: p.name }), h("span", { class: "num", text: num(p.n) }))),
        ...(rest > 0 ? [h("li", { class: "more", text: `und ${num(rest)} weitere Orte` })] : []),
      );
      keyHi.textContent = num(next.max);
      key.hidden = !next.max;
      render();
    },
  };
}
