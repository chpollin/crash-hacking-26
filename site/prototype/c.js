/**
 * Variant C "Belegt oder vorgeschlagen": trust first. A composition bar splits all OPEN
 * records into four disjoint parts and is the primary filter; the cube shows confirmed places
 * as solid and proposals as hollow dashed rings; a time column right of the cube shares its
 * vertical time axis and shows the records without place, the undated block at its foot.
 */
import {
  loadData, createProjection, GRAZ, LABELS, CAM_OBLIQUE, T_EARLY, T_BREAK, raw, fitProjector, sizedCanvas, css, graticule,
  bars, canvasBars, quad, radius, tOfYear, tOfDecade, toneOf, featuredGroup, titleLines, digits, ready, wantsDetail,
} from "./proto.js";

const $ = (id) => document.getElementById(id);
const H = 1.55;
const data = await loadData();
const { places, groups, time, placeN } = data;
const proj = createProjection(GRAZ);
let selected = wantsDetail() ? featuredGroup(groups) : null;
let marks = [];

function colors() {
  return {
    ink: css("--t-ink"), muted: css("--t-muted"), faint: css("--t-faint"), axis: css("--m-axis"), page: css("--g-page"),
    hair: css("--f-hairline"), floor: css("--f-floor"), rim: css("--f-rim"), grid: css("--f-grid"), accent: css("--m-accent"),
    llm: css("--m-llm"), part: [css("--m-part0"), css("--m-part1"), css("--m-part2")],
    prov: [0, 1, 2, 3, 4, 5, 6].map((i) => css(`--m-prov${i}`)),
  };
}

/** Origin by fill and outline: confirmed solid, authority with an outer ring, proposal hollow and dashed. */
function glyph(k, size = 14) {
  const c = size / 2;
  if (k === 0) return `<svg class="glyph" width="${size}" height="${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${c - 2}" fill="var(--m-inst)"/></svg>`;
  if (k === 1) return `<svg class="glyph" width="${size}" height="${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${c - 3.6}" fill="var(--m-auth)"/><circle cx="${c}" cy="${c}" r="${c - 0.8}" fill="none" stroke="var(--m-auth)" stroke-width="1.2"/></svg>`;
  return `<svg class="glyph" width="${size}" height="${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${c - 1.6}" fill="none" stroke="var(--m-llm)" stroke-width="1.6" stroke-dasharray="2.4 1.8"/></svg>`;
}

function chrome() {
  $("title").innerHTML = bars(LABELS.title, "title", "ink");
  $("views").innerHTML = LABELS.views.map((v, i) => `<span class="${i ? "" : "on"}">${bars(v, "small", i ? "muted" : "ink")}</span>`).join("");
  const o = data.meta.origins;
  const counts = [o.institution, o.authority, o.agent];
  const roles = data.meta.roles;
  $("filters").innerHTML =
    LABELS.origins.map((l, k) => `<span class="chip${counts[k] ? "" : " off"}">${glyph(k)}${bars(l, "small", "ink")}${bars(digits(counts[k]), "small", "muted")}</span>`).join("") +
    `<span class="div"></span>` +
    LABELS.roles.map((l, k) => `<span class="chip${roles[k] ? "" : " off"}">${bars(l, "small", roles[k] ? "ink" : "muted")}</span>`).join("") +
    `<span class="div"></span><span class="chip">${bars("Alle Bestände", "small", "muted")}</span>`;
  $("foot-bars").innerHTML = bars(LABELS.footer, "micro", "muted");
}

/** The four disjoint parts of all OPEN records, proportional widths; the first is active. */
function composition() {
  const t = time.totals;
  const parts = [t.datedPlace, t.datedNone, t.undPlace, t.undNone];
  const styles = [
    "background:var(--m-part0)",
    "background:var(--m-part1)",
    "background:var(--m-part2)",
    "background:repeating-linear-gradient(135deg,var(--m-part2) 0 1.5px,var(--f-part3) 1.5px 6px);box-shadow:inset 0 0 0 1.5px var(--m-part3-line)",
  ];
  $("comp").innerHTML =
    `<div class="bar">${parts.map((n, i) => `<span class="part${i === 0 ? " on" : ""}" style="flex:${n};${styles[i]}"></span>`).join("")}</div>` +
    `<div class="labels" id="comp-labels">${parts
      .map((n, i) => `<div class="lab"><div><span class="sw" style="${styles[i]}"></span>${bars(LABELS.parts[i], "small", i === 0 ? "ink" : "muted")}</div>${bars(`${digits(n)} · ${Math.round((100 * n) / t.all)} %`, "micro", "faint")}</div>`)
      .join("")}</div>`;
  placeLabels();
}
function placeLabels() {
  const t = time.totals;
  const parts = [t.datedPlace, t.datedNone, t.undPlace, t.undNone];
  const box = $("comp-labels");
  const W = box.clientWidth;
  if (getComputedStyle(box).position === "static") {
    for (const el of box.children) el.style.left = "";
    return;
  }
  let x = 0;
  let prevRight = -Infinity;
  [...box.children].forEach((el, i) => {
    const left = (W * x) / t.all;
    x += parts[i];
    const lw = el.offsetWidth;
    const pos = Math.min(Math.max(left, prevRight + 14), W - lw);
    el.style.left = `${pos}px`;
    prevRight = pos + lw;
  });
}

function sheet() {
  const el = $("sheet");
  el.hidden = !selected;
  if (!selected) return;
  const g = selected;
  const conf = g.records.filter((r) => r.placement.origin !== "llm-agent" && r.placement.origin !== "agent");
  const prop = g.records.filter((r) => !conf.includes(r));
  // proposals first: they are what a person still has to confirm
  const row = (r, i, k) => {
    const lines = titleLines(r.title, 17);
    // in a proposal the verbatim span the LLM cited is marked in the title
    const verb = (r.placement.verbatim ?? "").split(/\s+/)[0];
    const html = lines.map((t) => bars(t, "body", "ink")).join("");
    const marked = k === 2 && verb ? markSpan(html, lines, verb) : html;
    return `<div class="rec${i === 0 && k === 2 ? " on" : ""}"><span class="thumb${r.preview ? "" : " none"}"></span><div>${marked}
      <div class="meta">${glyph(k, 12)}${bars(`${r.begin}–${r.end}`, "small", "muted")}${bars(r.placement.sourceField ?? "", "small", "faint")}</div></div></div>`;
  };
  el.innerHTML = `
    <div class="sh"><span class="x"><svg width="10" height="10"><path d="M1 1l8 8M9 1l-8 8" stroke="currentColor" stroke-width="1.5"/></svg></span>
      ${bars(places[g.place].name, "title", "ink")}
      ${bars(`${g.year} · ${g.n} Datensätze`, "small", "muted")}
    </div>
    ${prop.length ? `<div class="sec">${glyph(2)}${bars("vorgeschlagen, zu prüfen", "small", "ink")}${bars(digits(prop.length), "small", "muted")}</div>${prop.map((r, i) => row(r, i, 2)).join("")}` : ""}
    <div class="sec">${glyph(0)}${bars("belegt", "small", "ink")}${bars(digits(conf.length), "small", "muted")}</div>
    ${conf.map((r, i) => row(r, i, r.placement.origin === "authority" ? 1 : 0)).join("")}`;
}
/** Outlines the bar of the title word that the placement's verbatim span begins with. */
function markSpan(html, lines, word) {
  const words = lines.join(" ").split(/\s+/);
  const hit = words.findIndex((w) => w.replace(/[^\p{L}]/gu, "") === word.replace(/[^\p{L}]/gu, ""));
  if (hit < 0) return html;
  let n = -1;
  return html.replace(/<span class="tb"/g, (m) => (++n === hit ? '<span class="tb span-hit"' : m));
}

/** Cube with the time column to its right on a wide canvas; on a phone only the cube. */
function drawCube(ctx, w, h) {
  const c = colors();
  const wide = w >= 640;
  const [[fx0, fz0], , [fx1, fz1]] = proj.floor;
  const Y = (t) => -H / 2 + t * H;
  const project = raw(CAM_OBLIQUE.yaw, CAM_OBLIQUE.pitch);
  const pts = [];
  for (const [x, z] of proj.floor) pts.push([x, Y(0), z], [x, Y(1), z]);
  const cubeW = wide ? w * 0.6 : w;
  const fs = wide ? 11 : 10;
  let box = { x: wide ? 24 : 12, y: wide ? 22 : 18, w: cubeW - (wide ? 40 : 60), h: h - (wide ? 40 : 30) };
  let P = fitProjector(project, pts, box);
  const colX = cubeW + 54;
  const colW = w - colX - 24;
  // the undated block hangs below the floor level of the column, so the cube shrinks until it fits
  if (wide)
    for (let i = 0; i < 4; i++) {
      const yF = P(fx1, Y(0), fz0).y;
      const hd = (P(fx1, Y(T_BREAK), fz0).y - P(fx1, Y(1), fz0).y) / 23;
      const need = yF + 14 + (time.undated.place + time.undated.none) * hd / time.maxNone + 20;
      const over = need - h;
      if (over <= 0) break;
      box = { ...box, h: box.h - over };
      P = fitProjector(project, pts, box);
    }
  if (wide) {
    // a height-limited cube moves right, so its axis edge stands next to the column it shares
    const P0 = P;
    const dx = box.x + box.w - Math.max(...pts.map(([x, y, z]) => P0(x, y, z).x));
    P = (x, y, z) => {
      const p = P0(x, y, z);
      return { x: p.x + dx, y: p.y, depth: p.depth };
    };
  }

  // floor
  quad(ctx, proj.floor.map(([x, z]) => P(x, Y(0), z)));
  ctx.fillStyle = c.rim; ctx.fill(); ctx.strokeStyle = c.hair; ctx.lineWidth = 1; ctx.stroke();
  const core = proj.core.map(([x, z]) => P(x, Y(0), z));
  quad(ctx, core); ctx.fillStyle = c.floor; ctx.fill();
  ctx.strokeStyle = c.grid; ctx.lineWidth = 0.8;
  for (const [a, b] of graticule(GRAZ, 0.002)) line(ctx, [P(proj.toXZ(...a)[0], Y(0), proj.toXZ(...a)[1]), P(proj.toXZ(...b)[0], Y(0), proj.toXZ(...b)[1])]);
  quad(ctx, core); ctx.strokeStyle = c.hair; ctx.stroke();
  // frame: back walls as hairlines, decade levels on the back walls
  ctx.strokeStyle = c.hair;
  for (const [x, z] of proj.floor) line(ctx, [P(x, Y(0), z), P(x, Y(1), z)]);
  quad(ctx, proj.floor.map(([x, z]) => P(x, Y(1), z))); ctx.stroke();
  ctx.strokeStyle = c.grid;
  for (const y of [1600, 1800, 1850, 1900, 1950, 2000]) {
    const t = tOfYear(y);
    line(ctx, [P(fx0, Y(t), fz1), P(fx1, Y(t), fz1), P(fx1, Y(t), fz0)]);
  }

  // the shared time axis is the cube's right edge
  const axisAt = (t) => P(fx1, Y(t), fz0);
  ctx.strokeStyle = c.axis; ctx.lineWidth = 1.2;
  line(ctx, [axisAt(0), axisAt(1)]);
  const ticks = [1400, 1600, 1800, 1850, 1900, 1950, 2000];
  for (const y of ticks) {
    const p = axisAt(tOfYear(y));
    ctx.strokeStyle = c.axis; ctx.lineWidth = 1;
    line(ctx, [p, { x: p.x + 4, y: p.y }]);
    if (wide) {
      ctx.strokeStyle = c.hair; ctx.setLineDash([1, 3]);
      line(ctx, [{ x: p.x + 6, y: p.y }, { x: colX - 4, y: p.y }]);
      ctx.setLineDash([]);
      canvasBars(ctx, String(y), colX - 8, p.y - 7, fs, c.muted, "right");
    } else canvasBars(ctx, String(y), p.x + 8, p.y, fs, c.muted);
  }
  const pe = axisAt((T_EARLY[0] + T_EARLY[1]) / 2);
  if (wide) canvasBars(ctx, "früher", colX - 8, pe.y - 7, fs, c.faint, "right");
  breakMark(ctx, axisAt(T_BREAK - 0.012), c);

  // stems and anchors
  const latest = {};
  for (const g of groups) latest[g.place] = Math.max(latest[g.place] ?? 0, g.year);
  for (const [id, p] of Object.entries(places)) {
    const [px, pz] = proj.toXZ(p.lon, p.lat);
    const a = P(px, Y(0), pz);
    ctx.strokeStyle = c.hair; ctx.lineWidth = 1;
    line(ctx, [a, P(px, Y(tOfYear(latest[id])), pz)]);
    ctx.fillStyle = c.axis; ctx.beginPath(); ctx.arc(a.x, a.y, 1.8, 0, 7); ctx.fill();
  }
  const named = Object.entries(placeN).sort((a, b) => b[1] - a[1]).slice(0, 5).map((e) => e[0]);
  const boxes = [];
  for (const id of named) {
    const p = places[id];
    const [px, pz] = proj.toXZ(p.lon, p.lat);
    const a = P(px, Y(0), pz);
    const label = p.name.replace(/ \(Graz\)$/, "");
    const lw = label.length * 0.52 * fs;
    const lx = a.x + 6 + lw > w - 4 ? a.x - 6 - lw : a.x + 6;
    const b = { x0: lx, x1: lx + lw, y0: a.y - 2, y1: a.y + fs + 2 };
    if (boxes.some((o) => !(b.x1 < o.x0 || b.x0 > o.x1 || b.y1 < o.y0 || b.y0 > o.y1))) continue;
    boxes.push(b);
    canvasBars(ctx, label, lx, a.y + fs * 0.5, fs, c.muted);
  }

  // marks, far first
  const maxN = Math.max(...groups.map((g) => g.n));
  const rMax = wide ? 16 : 11;
  marks = groups
    .map((g) => {
      const p = places[g.place];
      const [px, pz] = proj.toXZ(p.lon, p.lat);
      const s = P(px, Y(tOfYear(g.year)), pz);
      return { g, x: s.x, y: s.y, depth: s.depth, r: radius(g.n, maxN, rMax, 3), px, pz };
    })
    .sort((a, b) => b.depth - a.depth);
  for (const m of marks) mark(ctx, m, c);

  if (wide) drawColumn(ctx, colX, colW, (t) => axisAt(t).y, c, fs);

  if (selected) {
    const m = marks.find((k) => k.g === selected);
    const f = P(m.px, Y(0), m.pz);
    ctx.strokeStyle = c.accent; ctx.lineWidth = 1.5;
    ctx.setLineDash([3, 3]); line(ctx, [m, f]); ctx.setLineDash([]);
    ctx.fillStyle = c.accent; ctx.beginPath(); ctx.arc(f.x, f.y, 3, 0, 7); ctx.fill();
    ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(m.x, m.y, m.r + 5, 0, 7); ctx.stroke();
    const ya = axisAt(tOfYear(selected.year)).y;
    if (wide) { ctx.lineWidth = 1.5; line(ctx, [{ x: axisAt(0).x, y: ya }, { x: colX + colW, y: ya }]); }
  }
}

/** Records without place per decade as horizontal bars, providers stacked in greys; undated at the foot. */
function drawColumn(ctx, x0, colW, yOfT, c, fs) {
  const lenPer = colW / time.maxNone;
  const hd = (yOfT(T_BREAK) - yOfT(1)) / 23;
  ctx.strokeStyle = c.axis; ctx.lineWidth = 1;
  line(ctx, [{ x: x0, y: yOfT(1) }, { x: x0, y: yOfT(0) }]);
  for (const d of time.decades) {
    if (!d.none) continue;
    const [t0, t1] = tOfDecade(d);
    const ya = yOfT(t1);
    const yb = yOfT(t0);
    const pad = (yb - ya) * 0.16;
    let x = x0 + 1;
    const byTone = new Map();
    d.by.forEach((v, i) => v[1] && byTone.set(toneOf(i), (byTone.get(toneOf(i)) ?? 0) + v[1]));
    for (const [tone, n] of [...byTone.entries()].sort((a, b) => a[0] - b[0])) {
      const len = n * lenPer;
      ctx.fillStyle = c.prov[tone];
      ctx.fillRect(x, ya + pad, len, Math.max(0.6, yb - ya - 2 * pad));
      x += len;
    }
  }
  // undated: equal area per record to the decade bars, full column width, at the foot
  const und = time.undated;
  const yTop = yOfT(0) + 14;
  const hNone = (und.none * lenPer * hd) / colW;
  const hPlace = (und.place * lenPer * hd) / colW;
  let x = x0 + 1;
  const byTone = new Map();
  und.by.forEach((v, i) => v[1] && byTone.set(toneOf(i), (byTone.get(toneOf(i)) ?? 0) + v[1]));
  for (const [tone, n] of [...byTone.entries()].sort((a, b) => a[0] - b[0])) {
    const ww = ((colW - 1) * n) / und.none;
    ctx.fillStyle = c.prov[tone];
    ctx.fillRect(x, yTop, ww - 1, hNone);
    x += ww;
  }
  ctx.fillStyle = c.part[0];
  ctx.fillRect(x0 + 1, yTop + hNone + 2, colW - 1, Math.max(1.5, hPlace));
  canvasBars(ctx, LABELS.undated, x0 - 8, yTop + hNone / 2, fs, c.muted, "right");
  // header of the column
  canvasBars(ctx, LABELS.noPlace, x0, yOfT(1) - 12, fs + 1, c.ink);
}

function mark(ctx, m, c) {
  const { x, y, r, g } = m;
  const conf = g.o[0] + g.o[1];
  if (g.o[2]) {
    ctx.beginPath(); ctx.arc(x, y, r, 0, 7);
    ctx.fillStyle = c.page; ctx.fill();
    ctx.setLineDash([2.6, 2]); ctx.strokeStyle = c.llm; ctx.lineWidth = 1.6; ctx.stroke(); ctx.setLineDash([]);
  }
  if (conf) {
    const rc = g.o[2] ? Math.max(2, r * Math.sqrt(conf / g.n) - 1.5) : r;
    ctx.beginPath(); ctx.arc(x, y, g.o[1] ? rc - 2.4 : rc, 0, 7);
    ctx.fillStyle = c.ink; ctx.fill();
    if (!g.o[2]) { ctx.strokeStyle = c.page; ctx.lineWidth = 1; ctx.stroke(); }
    if (g.o[1]) { ctx.beginPath(); ctx.arc(x, y, rc, 0, 7); ctx.strokeStyle = c.ink; ctx.lineWidth = 1.2; ctx.stroke(); }
  }
}

function breakMark(ctx, p, c) {
  ctx.strokeStyle = c.page; ctx.lineWidth = 4; line(ctx, [{ x: p.x, y: p.y - 3 }, { x: p.x, y: p.y + 3 }]);
  ctx.strokeStyle = c.axis; ctx.lineWidth = 1;
  for (const dy of [-3, 3]) line(ctx, [{ x: p.x - 4, y: p.y + dy + 2 }, { x: p.x + 4, y: p.y + dy - 2 }]);
}

/** Phone: the time column on its own canvas with its own vertical axis. */
function drawColumnAlone(ctx, w, h) {
  const c = colors();
  const top = 34;
  const und = time.undated.place + time.undated.none;
  // reserve the foot for the undated block (its height follows from the decade height)
  let bottom = h - 20;
  for (let i = 0; i < 4; i++) {
    const hd = ((bottom - top) * (1 - T_BREAK)) / 23;
    const need = 14 + (und * hd) / time.maxNone + 24;
    bottom = h - need;
  }
  const yOfT = (t) => bottom - t * (bottom - top);
  const x0 = 48;
  for (const y of [1400, 1600, 1800, 1850, 1900, 1950, 2000]) canvasBars(ctx, String(y), x0 - 8, yOfT(tOfYear(y)), 10, c.muted, "right");
  breakMark(ctx, { x: x0, y: yOfT(T_BREAK - 0.012) }, c);
  drawColumn(ctx, x0, w - x0 - 16, yOfT, c, 10);
}

function line(ctx, pts) {
  ctx.beginPath();
  pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
  ctx.stroke();
}

chrome();
composition();
sheet();
const redraw = sizedCanvas($("cube"), drawCube);
sizedCanvas($("column"), drawColumnAlone);
new ResizeObserver(placeLabels).observe($("comp"));
$("cube").addEventListener("click", (e) => {
  const r = e.currentTarget.getBoundingClientRect();
  const [x, y] = [e.clientX - r.left, e.clientY - r.top];
  let best = null;
  for (const m of marks) {
    const d = Math.hypot(m.x - x, m.y - y);
    if (d <= m.r + 6 && (!best || d < best.d)) best = { d, m };
  }
  selected = best ? best.m.g : null;
  sheet();
  redraw();
});
redraw();
ready();
