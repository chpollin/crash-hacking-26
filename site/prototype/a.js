/**
 * Variant A "Würfel mit Zeitwand": the oblique cube of the current app; its left back wall
 * carries the records without place as bars per decade on the cube's own time axis, a shelf
 * under the floor holds the undated records, and the detail panel opens on the right.
 */
import {
  loadData, createProjection, GRAZ, graticule, LABELS, CAM_OBLIQUE, T_EARLY, T_BREAK, raw, fitProjector, sizedCanvas, css,
  bars, canvasBars, quad, radius, tOfYear, tOfDecade, toneOf, featuredGroup, titleLines, digits, ready, wantsDetail,
} from "./proto.js";

const $ = (id) => document.getElementById(id);
const H = 1.55;
const SHELF_GAP = 0.07;

const data = await loadData();
const { places, groups, time, basemap, placeN } = data;
const proj = createProjection(GRAZ);
let selected = wantsDetail() ? featuredGroup(groups) : null;
let marks = [];

function glyph(k, size = 14) {
  const c = size / 2;
  const fill = ["var(--m-inst)", "var(--m-auth)", "var(--m-llm)"][k];
  const ring = k === 2 ? `<circle cx="${c}" cy="${c}" r="${c - 0.8}" fill="none" stroke="var(--m-llm)" stroke-width="1.2"/>` : "";
  return `<svg class="glyph" width="${size}" height="${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${k === 2 ? c - 3 : c - 1.5}" fill="${fill}"/>${ring}</svg>`;
}

function header() {
  $("title").innerHTML = bars(LABELS.title, "title", "ink");
  $("views").innerHTML = LABELS.views.map((v, i) => `<span class="${i ? "" : "on"}">${bars(v, "small", i ? "muted" : "inverse")}</span>`).join("");
  $("tools").innerHTML =
    `<span class="btn"><svg width="12" height="12"><path d="M6 1v10M1 6h10" stroke="currentColor" stroke-width="1.6"/></svg></span>` +
    `<span class="btn"><svg width="12" height="12"><path d="M1 6h10" stroke="currentColor" stroke-width="1.6"/></svg></span>` +
    `<span class="btn"><svg width="12" height="12"><path d="M2 6a4 4 0 1 0 1.2-2.8M2 1.5v2.5h2.5" fill="none" stroke="currentColor" stroke-width="1.4"/></svg></span>`;
  $("foot-bars").innerHTML = bars(LABELS.footer, "micro", "muted");
}

function rail() {
  const o = data.meta.origins;
  const counts = [o.institution, o.authority, o.agent];
  const roles = data.meta.roles;
  const provRows = time.provs.slice(0, 8);
  const maxP = provRows[0].records;
  const placeRows = Object.entries(placeN).sort((a, b) => b[1] - a[1]);
  const maxPl = placeRows[0][1];
  $("rail").innerHTML = `
    <div class="count">${bars(digits(data.records.length), "display", "ink")}${bars("von " + digits(time.totals.all) + " Datensätzen", "small", "muted")}</div>
    <div class="group">${bars(LABELS.sections[0], "micro", "faint")}
      ${LABELS.origins.map((l, k) => `<div class="chip${counts[k] ? "" : " off"}">${glyph(k)}${bars(l, "small", "ink")}${bars(digits(counts[k]), "small", "muted")}</div>`).join("")}
    </div>
    <div class="group">${bars(LABELS.sections[1], "micro", "faint")}
      <div class="pills">${LABELS.roles.map((l, k) => `<span class="pill${roles[k] ? " on" : ""}">${bars(l, "micro", roles[k] ? "ink" : "muted")}${bars(digits(roles[k]), "micro", "muted")}</span>`).join("")}</div>
    </div>
    <div class="group">${bars(LABELS.sections[2], "micro", "faint")}
      <div class="range"><span class="track"></span><span class="sel" style="left:${pct(1875)}%;right:${100 - pct(2017)}%"></span><span class="h" style="left:${pct(1875)}%"></span><span class="h" style="left:${pct(2017)}%"></span></div>
      <div class="split">${bars("1875", "micro", "muted")}${bars("2017", "micro", "muted")}</div>
    </div>
    <div class="group">${bars(LABELS.sections[3], "micro", "faint")}
      ${provRows.map((p, i) => `<div class="row"><span class="sw" style="background:var(--m-prov${toneOf(i)})"></span>${bars(p.name, "small", "ink")}${bars(digits(p.records), "micro", "muted")}<span class="meter"><i style="width:${(100 * p.records) / maxP}%"></i></span></div>`).join("")}
    </div>
    <div class="group">${bars(LABELS.sections[4], "micro", "faint")}
      ${placeRows.map(([id, n]) => `<div class="row"><span class="sw" style="background:var(--m-inst);border-radius:50%"></span>${bars(places[id].name, "small", "ink")}${bars(digits(n), "micro", "muted")}<span class="meter"><i style="width:${(100 * n) / maxPl}%"></i></span></div>`).join("")}
    </div>`;
}
const pct = (y) => ((y - 1400) / (2030 - 1400)) * 100;

function panel() {
  const el = $("panel");
  $("main").classList.toggle("open", !!selected);
  el.hidden = !selected;
  if (!selected) return;
  const g = selected;
  const mix = g.o.map((n, k) => (n ? `<span style="flex:${n};background:var(--m-${["inst", "auth", "llm"][k]})"></span>` : "")).join("");
  el.innerHTML = `
    <div class="ph">
      <span class="btn x"><svg width="10" height="10"><path d="M1 1l8 8M9 1l-8 8" stroke="currentColor" stroke-width="1.5"/></svg></span>
      ${bars(places[g.place].name, "head", "ink")}
      ${bars(`${g.year} · ${g.n} Datensätze`, "small", "muted")}
      <div class="mix">${mix}</div>
    </div>
    ${g.records
      .map((r, i) => {
        const k = r.placement.origin === "institution" ? 0 : r.placement.origin === "authority" ? 1 : 2;
        return `<div class="rec${i === 0 ? " on" : ""}"><span class="thumb${r.preview ? "" : " none"}"></span><div>
          ${titleLines(r.title, 15).map((t) => bars(t, "body", "ink")).join("")}
          <div class="meta">${glyph(k, 12)}${bars(`${r.begin}–${r.end}`, "small", "muted")}${bars(r.placement.verbatim ?? "", "small", "faint")}</div></div></div>`;
      })
      .join("")}`;
}

function drawCube(ctx, w, h) {
  const c = {
    ink: css("--t-ink"), muted: css("--t-muted"), faint: css("--t-faint"), axis: css("--m-axis"),
    hair: css("--f-hairline"), floor: css("--f-floor"), rim: css("--f-rim"), wall: css("--f-wall"), grid: css("--f-grid"),
    accent: css("--m-accent"), place: css("--m-place"), page: css("--g-page"),
    origin: [css("--m-inst"), css("--m-auth"), css("--m-llm")],
    prov: [0, 1, 2, 3, 4, 5, 6].map((i) => css(`--m-prov${i}`)),
  };
  const [[fx0, fz0], , [fx1, fz1]] = proj.floor;
  const Y = (t) => -H / 2 + t * H;
  const yShelf = Y(0) - SHELF_GAP;
  const hd = (Y(1) - Y(T_BREAK)) / 23;
  const W = fx1 - fx0;
  const D = fz1 - fz0;
  const lenPer = (W * 0.96) / time.maxNone;
  const und = time.undated;
  const dxNone = (und.none * lenPer * hd) / D;
  const dxPlace = (und.place * lenPer * hd) / D;
  const sx1 = fx0 - 0.07;
  const sx0 = sx1 - dxNone - dxPlace - 0.05;
  const project = raw(CAM_OBLIQUE.yaw, CAM_OBLIQUE.pitch);
  const pts = [];
  for (const [x, z] of proj.floor) pts.push([x, Y(0), z], [x, Y(1), z]);
  pts.push([sx0, yShelf, fz0], [sx0, yShelf, fz1]);
  const phone = w < 520;
  const box = { x: phone ? 40 : 64, y: phone ? 54 : 58, w: w - (phone ? 84 : 92), h: h - (phone ? 70 : 84) };
  const P = fitProjector(project, pts, box);

  // Shelf with the undated records: a lower step along the west edge, under the time axis.
  // Its area equals the wall bars' area per record (bar length per record times decade height).
  ctx.setLineDash([2, 3]);
  ctx.strokeStyle = c.hair;
  ctx.lineWidth = 1;
  for (const z of [fz0, fz1]) poly(ctx, [P(sx1, yShelf, z), P(fx0, Y(0), z)]);
  ctx.setLineDash([]);
  quad(ctx, [P(sx0, yShelf, fz0), P(sx1, yShelf, fz0), P(sx1, yShelf, fz1), P(sx0, yShelf, fz1)]);
  ctx.fillStyle = c.rim; ctx.fill(); ctx.strokeStyle = c.hair; ctx.stroke();
  // providers one after another along the edge, each strip as deep as the block
  const tones = new Map();
  und.by.forEach((v, i) => v[1] && tones.set(toneOf(i), (tones.get(toneOf(i)) ?? 0) + v[1]));
  let zz = fz1;
  const bx1 = sx1 - 0.025;
  for (const [tone, n] of [...tones.entries()].sort((a, b) => a[0] - b[0])) {
    const zl = (D * n) / und.none;
    quad(ctx, [P(bx1 - dxNone, yShelf, zz), P(bx1, yShelf, zz), P(bx1, yShelf, zz - zl), P(bx1 - dxNone, yShelf, zz - zl)]);
    ctx.fillStyle = c.prov[tone]; ctx.fill();
    ctx.strokeStyle = c.page; ctx.lineWidth = 0.8; ctx.stroke();
    zz -= zl;
  }
  quad(ctx, [P(bx1 - dxNone - dxPlace, yShelf, fz1), P(bx1 - dxNone, yShelf, fz1), P(bx1 - dxNone, yShelf, fz0), P(bx1 - dxNone - dxPlace, yShelf, fz0)]);
  ctx.fillStyle = c.place; ctx.fill();

  // Floor: rim, window core, grid, rivers.
  const floorPts = proj.floor.map(([x, z]) => P(x, Y(0), z));
  quad(ctx, floorPts); ctx.fillStyle = c.rim; ctx.fill(); ctx.strokeStyle = c.hair; ctx.lineWidth = 1; ctx.stroke();
  const core = proj.core.map(([x, z]) => P(x, Y(0), z));
  quad(ctx, core); ctx.fillStyle = c.floor; ctx.fill();
  ctx.strokeStyle = c.grid; ctx.lineWidth = 0.8;
  for (const [a, b] of graticule(GRAZ, 0.002)) line3(ctx, P, proj.toXZ(...a), proj.toXZ(...b), Y(0));
  rivers(ctx, P, Y(0), c);
  quad(ctx, core); ctx.strokeStyle = c.hair; ctx.stroke();

  // Back walls: north wall (left back) carries the bars, east wall only its frame.
  const wall = [P(fx0, Y(0), fz1), P(fx1, Y(0), fz1), P(fx1, Y(1), fz1), P(fx0, Y(1), fz1)];
  quad(ctx, wall); ctx.fillStyle = c.wall; ctx.fill(); ctx.strokeStyle = c.hair; ctx.stroke();
  quad(ctx, [P(fx1, Y(0), fz1), P(fx1, Y(0), fz0), P(fx1, Y(1), fz0), P(fx1, Y(1), fz1)]); ctx.stroke();
  ctx.strokeStyle = c.grid;
  for (let y = 1500; y <= 2000; y += y < 1800 ? 100 : 50) {
    const t = tOfYear(y);
    poly(ctx, [P(fx0, Y(t), fz1), P(fx1, Y(t), fz1), P(fx1, Y(t), fz0)]);
  }
  for (const d of time.decades) {
    if (!d.none) continue;
    const [t0, t1] = tOfDecade(d);
    const pad = (t1 - t0) * 0.14;
    const ya = Y(t0 + pad);
    const yb = Y(t1 - pad);
    let xx = fx0;
    const byTone = new Map();
    d.by.forEach((v, i) => v[1] && byTone.set(toneOf(i), (byTone.get(toneOf(i)) ?? 0) + v[1]));
    for (const [tone, n] of [...byTone.entries()].sort((a, b) => a[0] - b[0])) {
      const len = n * lenPer;
      quad(ctx, [P(xx, ya, fz1), P(xx + len, ya, fz1), P(xx + len, yb, fz1), P(xx, yb, fz1)]);
      ctx.fillStyle = c.prov[tone]; ctx.fill();
      xx += len;
    }
  }

  // Vertical edges; the back-left edge is the time axis.
  ctx.strokeStyle = c.hair; ctx.lineWidth = 1;
  for (const [x, z] of [[fx0, fz0], [fx1, fz0]]) poly(ctx, [P(x, Y(0), z), P(x, Y(1), z)]);
  quad(ctx, proj.floor.map(([x, z]) => P(x, Y(1), z))); ctx.stroke();
  const axisA = P(fx0, Y(0), fz1);
  const axisB = P(fx0, Y(1), fz1);
  ctx.strokeStyle = c.axis; ctx.lineWidth = 1.2;
  poly(ctx, [axisA, axisB]);
  const fs = phone ? 10 : 11;
  for (const y of [1400, 1600, 1800, 1850, 1900, 1950, 2000]) {
    const p = P(fx0, Y(tOfYear(y)), fz1);
    ctx.strokeStyle = c.axis; poly(ctx, [{ x: p.x - 4, y: p.y }, p]);
    canvasBars(ctx, String(y), p.x - 8, p.y, fs, c.muted, "right");
  }
  const pe = P(fx0, Y((T_EARLY[0] + T_EARLY[1]) / 2), fz1);
  canvasBars(ctx, "früher", pe.x - 8, pe.y, fs, c.faint, "right");
  // break mark at the change of scale
  const pb = P(fx0, Y(T_BREAK - 0.012), fz1);
  ctx.strokeStyle = c.page; ctx.lineWidth = 4; poly(ctx, [{ x: pb.x, y: pb.y - 3 }, { x: pb.x, y: pb.y + 3 }]);
  ctx.strokeStyle = c.axis; ctx.lineWidth = 1;
  for (const dy of [-3, 3]) poly(ctx, [{ x: pb.x - 4, y: pb.y + dy + 2 }, { x: pb.x + 4, y: pb.y + dy - 2 }]);
  // undated shelf label
  const ps = P((sx0 + sx1) / 2, yShelf, fz0);
  canvasBars(ctx, LABELS.undated, ps.x, ps.y + fs * 1.2, fs, c.muted, "center");

  // Places: anchor on the floor, a stem up to the latest mark, the largest five named.
  const latest = {};
  for (const g of groups) latest[g.place] = Math.max(latest[g.place] ?? 0, g.year);
  const boxes = [];
  const named = Object.entries(placeN).sort((a, b) => b[1] - a[1]).slice(0, 5).map((e) => e[0]);
  for (const [id, p] of Object.entries(places)) {
    const [px, pz] = proj.toXZ(p.lon, p.lat);
    const a = P(px, Y(0), pz);
    const b = P(px, Y(tOfYear(latest[id])), pz);
    ctx.strokeStyle = c.hair; ctx.lineWidth = 1; poly(ctx, [a, b]);
    ctx.fillStyle = c.axis; ctx.beginPath(); ctx.arc(a.x, a.y, 2, 0, 7); ctx.fill();
  }
  for (const id of named) {
    const p = places[id];
    const [px, pz] = proj.toXZ(p.lon, p.lat);
    const a = P(px, Y(0), pz);
    const label = p.name.replace(/ \(Graz\)$/, "");
    const wEst = label.length * 0.52 * fs;
    const lx = a.x + 6 + wEst > w - 4 ? a.x - 6 - wEst : a.x + 6;
    const bx = { x0: lx, x1: lx + wEst, y0: a.y - 2, y1: a.y + fs };
    if (boxes.some((o) => !(bx.x1 < o.x0 || bx.x0 > o.x1 || bx.y1 < o.y0 || bx.y0 > o.y1))) continue;
    boxes.push(bx);
    canvasBars(ctx, label, lx, a.y + fs * 0.45, fs, c.muted);
  }

  // Marks: one pie per place and year, area by count, far first.
  const maxN = Math.max(...groups.map((g) => g.n));
  const rMax = phone ? 11 : 17;
  marks = groups
    .map((g) => {
      const p = places[g.place];
      const [px, pz] = proj.toXZ(p.lon, p.lat);
      const s = P(px, Y(tOfYear(g.year)), pz);
      return { g, x: s.x, y: s.y, depth: s.depth, r: radius(g.n, maxN, rMax, 2.6), px, pz };
    })
    .sort((a, b) => b.depth - a.depth);
  for (const m of marks) pie(ctx, m, c);

  if (selected) {
    const m = marks.find((k) => k.g === selected);
    const t = tOfYear(selected.year);
    ctx.strokeStyle = c.accent; ctx.lineWidth = 1.5;
    poly(ctx, [P(fx0, Y(t), fz1), P(fx1, Y(t), fz1)]);
    const f = P(m.px, Y(0), m.pz);
    ctx.setLineDash([3, 3]); poly(ctx, [m, f]); ctx.setLineDash([]);
    ctx.fillStyle = c.accent; ctx.beginPath(); ctx.arc(f.x, f.y, 3, 0, 7); ctx.fill();
    ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(m.x, m.y, m.r + 4.5, 0, 7); ctx.stroke();
  }
}

function pie(ctx, m, c) {
  const { x, y, r, g } = m;
  let a = -Math.PI / 2;
  for (let k = 0; k < 3; k++) {
    if (!g.o[k]) continue;
    const a1 = a + (2 * Math.PI * g.o[k]) / g.n;
    ctx.beginPath();
    if (g.o[k] === g.n) ctx.arc(x, y, r, 0, 2 * Math.PI);
    else { ctx.moveTo(x, y); ctx.arc(x, y, r, a, a1); ctx.closePath(); }
    ctx.fillStyle = c.origin[k]; ctx.fill();
    if (g.o[k] !== g.n) { ctx.strokeStyle = c.page; ctx.lineWidth = 0.9; ctx.stroke(); }
    if (k === 2) {
      ctx.beginPath(); ctx.arc(x, y, r + 2.2, a, a1);
      ctx.strokeStyle = c.origin[2]; ctx.lineWidth = 1.1; ctx.stroke();
    }
    a = a1;
  }
  ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI);
  ctx.strokeStyle = c.page; ctx.lineWidth = 0.8; ctx.stroke();
}

function rivers(ctx, P, y, c) {
  if (!basemap) return;
  ctx.strokeStyle = c.grid; ctx.lineWidth = 2;
  for (const line of basemap.rivers ?? []) {
    if (!line.some(([lon, lat]) => proj.inside(lon, lat))) continue;
    ctx.beginPath();
    line.forEach(([lon, lat], i) => {
      const [x, z] = proj.toXZ(lon, lat);
      const p = P(x, y, z);
      i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y);
    });
    ctx.stroke();
  }
}

function line3(ctx, P, [x0, z0], [x1, z1], y) {
  poly(ctx, [P(x0, y, z0), P(x1, y, z1)]);
}
function poly(ctx, pts) {
  ctx.beginPath();
  pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
  ctx.stroke();
}

header();
rail();
panel();
const canvas = $("cube");
const redraw = sizedCanvas(canvas, drawCube);
canvas.addEventListener("click", (e) => {
  const r = canvas.getBoundingClientRect();
  const [x, y] = [e.clientX - r.left, e.clientY - r.top];
  let best = null;
  for (const m of marks) {
    const d = Math.hypot(m.x - x, m.y - y);
    if (d <= m.r + 6 && (!best || d < best.d)) best = { d, m };
  }
  selected = best ? best.m.g : null;
  panel();
  redraw();
});
redraw();
ready();
