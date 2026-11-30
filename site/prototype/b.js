/**
 * Variant B "Karte und Zeitband": map first. A top-down map of the Graz marks with a Central
 * Europe inset, a full-width mirrored time band (records with place above the baseline,
 * without place below, undated apart), and a provider × decade matrix of the records without
 * place. The detail opens as a drawer on the right.
 */
import {
  loadData, createProjection, GRAZ, EUROPE, LABELS, graticule, sizedCanvas, css, bars, canvasBars, roundRect, hatch,
  radius, relax, featuredGroup, titleLines, digits, ready, wantsDetail, quad,
} from "./proto.js";

const $ = (id) => document.getElementById(id);
const data = await loadData();
const { places, groups, time, basemap, placeN } = data;
let proj = createProjection(GRAZ);
const europe = createProjection(EUROPE);
let selected = wantsDetail() ? featuredGroup(groups) : null;
let discs = [];
const RANGE = [1870, 2020];

function colors() {
  return {
    ink: css("--t-ink"), muted: css("--t-muted"), faint: css("--t-faint"), axis: css("--m-axis"), page: css("--g-page"),
    panel: css("--g-panel"), hair: css("--f-hairline"), floor: css("--f-floor"), rim: css("--f-rim"), grid: css("--f-grid"),
    river: css("--f-river"), accent: css("--m-accent"), place: css("--m-place"), noplace: css("--f-noplace"),
    noplaceLine: css("--m-noplace-line"), llmGround: css("--f-llm-ground"),
    origin: [css("--m-inst"), css("--m-auth"), css("--m-llm")], heat0: css("--f-heat-min"), heat1: css("--m-heat-max"),
  };
}

let glyphN = 0;
function glyph(k, size = 14) {
  const c = size / 2;
  const id = `h${k}${size}-${glyphN++}`;
  if (k === 0) return `<svg class="glyph" width="${size}" height="${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${c - 1}" fill="var(--m-inst)"/></svg>`;
  if (k === 1) return `<svg class="glyph" width="${size}" height="${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${c - 1}" fill="var(--m-auth)"/><circle cx="${c}" cy="${c}" r="${size / 7}" fill="#fff"/></svg>`;
  return `<svg class="glyph" width="${size}" height="${size}" aria-hidden="true"><defs><pattern id="${id}" width="3.5" height="3.5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="3.5" height="3.5" fill="var(--f-llm-ground)"/><rect width="1.5" height="3.5" fill="var(--m-llm)"/></pattern></defs><circle cx="${c}" cy="${c}" r="${c - 1.2}" fill="url(#${id})" stroke="var(--m-llm)" stroke-width="1.2"/></svg>`;
}

function chrome() {
  $("title").innerHTML = bars(LABELS.title, "title", "ink");
  $("views").innerHTML = ["Karte", "Würfel"].map((v, i) => `<span class="${i ? "" : "on"}">${bars(v, "small", i ? "muted" : "ink")}</span>`).join("");
  const o = data.meta.origins;
  const counts = [o.institution, o.authority, o.agent];
  const roles = data.meta.roles;
  const search = `<svg width="13" height="13"><circle cx="5.5" cy="5.5" r="4.2" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M8.6 8.6l3.6 3.6" stroke="currentColor" stroke-width="1.5"/></svg>`;
  const caret = `<svg width="10" height="10"><path d="M2 3.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>`;
  const chips = () =>
    LABELS.origins.map((l, k) => `<span class="chip${counts[k] ? " on" : " off"}">${glyph(k)}${bars(l, "small", "ink")}${bars(digits(counts[k]), "small", "muted")}</span>`).join("") +
    `<span class="div"></span>` +
    LABELS.roles.map((l, k) => `<span class="chip${roles[k] ? "" : " off"}">${bars(l, "small", roles[k] ? "ink" : "muted")}</span>`).join("") +
    `<span class="div"></span><span class="field">${bars("Alle Bestände", "small", "muted")}<span class="spacer"></span>${caret}</span>` +
    `<span class="field">${search}${bars("Ort suchen", "small", "faint")}</span>`;
  $("chips").innerHTML = chips();
  // the same filters again at the foot of the stacked phone layout (CSS shows one of the two)
  const foot = document.createElement("nav");
  foot.className = "chips";
  foot.innerHTML = chips();
  $("main").append(foot);
  $("matrix-head").innerHTML =
    bars(`${LABELS.noPlace} nach Bestand und Jahrzehnt`, "head", "ink") +
    `<span class="ramp">${bars("1", "micro", "muted")}${[0, 0.25, 0.5, 0.75, 1].map((t) => `<i style="background:${mix(t)}"></i>`).join("")}${bars("70.000", "micro", "muted")}</span>`;
  $("foot-bars").innerHTML = bars(LABELS.footer, "micro", "muted");
}

/** Sequential single-hue ramp between the lightest and darkest heat colour. */
function mix(t) {
  const a = hex(css("--f-heat-min"));
  const b = hex(css("--m-heat-max"));
  return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * t)).join(",")})`;
}
const hex = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));

function drawer() {
  const el = $("drawer");
  el.hidden = !selected;
  if (!selected) return;
  const g = selected;
  const k3 = ["inst", "auth", "llm"];
  el.innerHTML = `
    <div class="dh"><span class="x"><svg width="10" height="10"><path d="M1 1l8 8M9 1l-8 8" stroke="currentColor" stroke-width="1.5"/></svg></span>
      ${bars(places[g.place].name, "title", "ink")}
      ${bars(`${g.year} · ${g.n} Datensätze · Graz Museum`, "small", "muted")}
      <div class="mix">${g.o.map((n, k) => (n ? `<span style="flex:${n};background:var(--m-${k3[k]})${k === 2 ? ";background:repeating-linear-gradient(45deg,var(--m-llm) 0 1.5px,var(--f-llm-ground) 1.5px 3.5px);box-shadow:inset 0 0 0 1px var(--m-llm)" : ""}"></span>` : "")).join("")}</div>
    </div>
    ${g.records
      .map((r, i) => {
        const k = r.placement.origin === "institution" ? 0 : r.placement.origin === "authority" ? 1 : 2;
        return `<div class="rec${i === 0 ? " on" : ""}"><span class="thumb${r.preview ? "" : " none"}"></span><div>
        ${titleLines(r.title, 18).map((t) => bars(t, "body", "ink")).join("")}
        <div class="meta">${glyph(k, 12)}${bars(`${r.begin}–${r.end}`, "small", "muted")}${bars(r.placement.verbatim ?? "", "small", "faint")}</div></div></div>`;
      })
      .join("")}`;
}

function drawMap(ctx, w, h) {
  const c = colors();
  const m = w < 520 ? 14 : 28;
  // The map fills its box: the window keeps the old-town latitude span and widens to the box's aspect.
  // Centred on the old town (between Hauptplatz and Domkirche) with 780 m of latitude, tighter
  // than the cube's window because the map has no time axis to separate the years of one place.
  const [cLon, lat0, lat1] = [15.4395, 47.0677, 47.0747];
  const k = Math.cos((((lat0 + lat1) / 2) * Math.PI) / 180);
  const hw = ((lat1 - lat0) / 2) * ((w - 2 * m) / (h - 2 * m)) / k;
  proj = createProjection([cLon - hw, lat0, cLon + hw, lat1]);
  const [[fx0, fz0], , [fx1, fz1]] = proj.floor;
  const s = Math.min((w - 2 * m) / (fx1 - fx0), (h - 2 * m) / (fz1 - fz0));
  const cx = w / 2;
  const cy = h / 2;
  const S = (x, z) => ({ x: cx + s * x, y: cy - s * z });
  const L = (lon, lat) => S(...proj.toXZ(lon, lat));
  quad(ctx, proj.floor.map(([x, z]) => S(x, z)));
  ctx.fillStyle = c.rim; ctx.fill(); ctx.strokeStyle = c.hair; ctx.lineWidth = 1; ctx.stroke();
  quad(ctx, proj.core.map(([x, z]) => S(x, z)));
  ctx.fillStyle = c.floor; ctx.fill();
  ctx.strokeStyle = c.grid; ctx.lineWidth = 1;
  for (const [a, b] of graticule(proj.win, 0.002)) line(ctx, [L(...a), L(...b)]);
  if (basemap) {
    ctx.strokeStyle = c.river; ctx.lineWidth = 3;
    for (const r of basemap.rivers ?? []) if (r.some(([lo, la]) => proj.inside(lo, la))) line(ctx, r.map(([lo, la]) => L(lo, la)));
  }
  quad(ctx, proj.core.map(([x, z]) => S(x, z)));
  ctx.strokeStyle = c.hair; ctx.stroke();

  // Discs: one per place and year, area by count, pushed apart around their place.
  const maxN = Math.max(...groups.map((g) => g.n));
  const rMax = w < 520 ? 10 : 15;
  const byPlace = {};
  for (const g of [...groups].sort((a, b) => a.year - b.year)) (byPlace[g.place] ??= []).push(g);
  discs = [];
  for (const [id, list] of Object.entries(byPlace)) {
    const a = L(places[id].lon, places[id].lat);
    list.forEach((g, i) => discs.push({ g, ax: a.x, ay: a.y, r: radius(g.n, maxN, rMax, 3), order: i }));
  }
  relax(discs);
  // tethers from each disc to its place
  ctx.strokeStyle = c.hair; ctx.lineWidth = 1;
  for (const d of discs) line(ctx, [{ x: d.ax, y: d.ay }, d]);
  const llm = hatch(ctx, c.origin[2], c.llmGround, 3.5, 1.5);
  for (const d of discs) pie(ctx, d, c, llm);
  for (const id of Object.keys(byPlace)) {
    const a = L(places[id].lon, places[id].lat);
    ctx.fillStyle = c.ink; ctx.beginPath(); ctx.arc(a.x, a.y, 2.2, 0, 7); ctx.fill();
  }
  // names of the five largest places, placed beside their cluster
  const fs = 12;
  const named = Object.entries(placeN).sort((a, b) => b[1] - a[1]).slice(0, 5).map((e) => e[0]);
  const taken = discs.map((d) => ({ x0: d.x - d.r, x1: d.x + d.r, y0: d.y - d.r, y1: d.y + d.r }));
  for (const id of named) {
    const mine = discs.filter((d) => d.g.place === id);
    const x1 = Math.max(...mine.map((d) => d.x + d.r));
    const yMid = mine.reduce((sum, d) => sum + d.y, 0) / mine.length;
    const label = places[id].name.replace(/ \(Graz\)$/, "");
    const wl = label.length * 0.52 * fs;
    for (const [lx, ly] of [[x1 + 6, yMid], [x1 + 6, yMid - 16], [x1 + 6, yMid + 16], [Math.min(...mine.map((d) => d.x - d.r)) - 6 - wl, yMid]]) {
      const b = { x0: lx - 2, x1: lx + wl + 2, y0: ly - 8, y1: ly + 8 };
      if (taken.some((o) => !(b.x1 < o.x0 || b.x0 > o.x1 || b.y1 < o.y0 || b.y0 > o.y1)) || b.x1 > w - 4 || b.x0 < 4) continue;
      taken.push(b);
      ctx.fillStyle = "rgba(255,255,255,0.85)";
      roundRect(ctx, b.x0 - 3, b.y0, b.x1 - b.x0 + 6, 16, 4); ctx.fill();
      canvasBars(ctx, label, lx, ly, fs, c.ink);
      break;
    }
  }
  if (selected) {
    const d = discs.find((k) => k.g === selected);
    ctx.strokeStyle = c.accent; ctx.lineWidth = 2.5;
    ctx.beginPath(); ctx.arc(d.x, d.y, d.r + 4, 0, 7); ctx.stroke();
  }

  // scale bar: 250 m
  const p0 = L(GRAZ[0], GRAZ[1]);
  const p1 = L(GRAZ[0] + 0.25 / (111.32 * Math.cos((47.07 * Math.PI) / 180)), GRAZ[1]);
  const len = p1.x - p0.x;
  const sx = w - m - len - 6;
  const sy = m + 22;
  ctx.strokeStyle = c.axis; ctx.lineWidth = 1.5;
  line(ctx, [{ x: sx, y: sy - 4 }, { x: sx, y: sy }, { x: sx + len, y: sy }, { x: sx + len, y: sy - 4 }]);
  canvasBars(ctx, "250 m", sx + len / 2, sy - 11, 11, c.muted, "center");

  inset(ctx, m + 10, h - m - 10, w < 520 ? 84 : 150, c);
}

/** Central Europe inset in the lower left, locating the floor window. */
function inset(ctx, x0, yBottom, iw, c) {
  const [[ex0, ez0], , [ex1, ez1]] = europe.core;
  const ih = (iw * (ez1 - ez0)) / (ex1 - ex0);
  const y0 = yBottom - ih;
  ctx.fillStyle = c.page; ctx.fillRect(x0, y0, iw, ih);
  ctx.save();
  ctx.beginPath(); ctx.rect(x0, y0, iw, ih); ctx.clip();
  const E = (lon, lat) => {
    const [x, z] = europe.toXZ(lon, lat);
    return { x: x0 + ((x - ex0) / (ex1 - ex0)) * iw, y: y0 + ((ez1 - z) / (ez1 - ez0)) * ih };
  };
  if (basemap) {
    ctx.strokeStyle = c.axis; ctx.lineWidth = 0.8;
    for (const l of basemap.coast) if (l.some(([lo, la]) => europe.inside(lo, la))) line(ctx, l.map(([lo, la]) => E(lo, la)));
    ctx.strokeStyle = c.river; ctx.lineWidth = 1;
    for (const l of basemap.rivers ?? []) if (l.some(([lo, la]) => europe.inside(lo, la))) line(ctx, l.map(([lo, la]) => E(lo, la)));
  }
  ctx.restore();
  ctx.strokeStyle = c.hair; ctx.lineWidth = 1; ctx.strokeRect(x0 + 0.5, y0 + 0.5, iw - 1, ih - 1);
  const g = E(15.44, 47.07);
  ctx.strokeStyle = c.ink; ctx.lineWidth = 1.5; ctx.strokeRect(g.x - 5, g.y - 5, 10, 10);
  ctx.fillStyle = c.ink; ctx.beginPath(); ctx.arc(g.x, g.y, 1.8, 0, 7); ctx.fill();
}

function pie(ctx, d, c, llm) {
  const { x, y, r, g } = d;
  let a = -Math.PI / 2;
  for (let k = 0; k < 3; k++) {
    if (!g.o[k]) continue;
    const a1 = a + (2 * Math.PI * g.o[k]) / g.n;
    ctx.beginPath();
    if (g.o[k] === g.n) ctx.arc(x, y, r, 0, 2 * Math.PI);
    else { ctx.moveTo(x, y); ctx.arc(x, y, r, a, a1); ctx.closePath(); }
    ctx.fillStyle = k === 2 ? llm : c.origin[k];
    ctx.fill();
    if (k === 2) { ctx.strokeStyle = c.origin[2]; ctx.lineWidth = 1.2; ctx.stroke(); }
    a = a1;
  }
  if (g.o[1]) { ctx.fillStyle = c.page; ctx.beginPath(); ctx.arc(x, y, Math.max(1.5, r * 0.22), 0, 7); ctx.fill(); }
  ctx.beginPath(); ctx.arc(x, y, r + 0.5, 0, 2 * Math.PI);
  ctx.strokeStyle = c.page; ctx.lineWidth = 1; ctx.stroke();
}

/** Mirrored time band: with place above, without place below; undated apart, equal-area encoded. */
function drawBand(ctx, w, h) {
  const c = colors();
  const phone = w < 520;
  const left = phone ? 40 : 56;
  const right = phone ? 10 : 20;
  const top = 18;
  const bottom = 26;
  const base = top + (h - top - bottom) / 2;
  const half = (h - top - bottom) / 2 - 2;
  const ds = time.decades;
  const nEarly = ds.filter((d) => d.key !== "earlier" && d.y0 < 1800).length;
  const nLate = ds.filter((d) => d.key !== "earlier" && d.y0 >= 1800).length;
  const gap = phone ? 10 : 18;
  // undated slot: wide enough that its blocks keep the decade bars' area per record within the band height
  const maxDec = Math.max(time.maxNone, time.maxPlace);
  const ratio = Math.max(time.undated.none, time.undated.place) / maxDec;
  // widths: early decades at 0.3 of a modern decade, the "earlier" slot one modern decade
  const units = 1 + nEarly * 0.3 + nLate + Math.ceil(ratio);
  const unit = (w - left - right - gap * 2) / units;
  const kH = half / maxDec;
  const xs = [];
  let x = left;
  for (const d of ds) {
    const wd = d.key === "earlier" ? unit : d.y0 < 1800 ? unit * 0.3 : unit;
    xs.push([x, wd]);
    x += wd;
    if (d.key === "earlier") x += gap / 2;
  }
  const xEnd = x;
  const xu = xEnd + gap;
  const wu = unit * Math.ceil(ratio);

  // grid and axis
  ctx.strokeStyle = c.grid; ctx.lineWidth = 1;
  for (const v of [10000, 20000, 30000]) {
    for (const sgn of [-1, 1]) line(ctx, [{ x: left, y: base - sgn * v * kH }, { x: xu + wu, y: base - sgn * v * kH }]);
  }
  const fs = phone ? 9 : 11;
  canvasBars(ctx, "20.000", left - 8, base - 20000 * kH, fs, c.muted, "right");
  canvasBars(ctx, "20.000", left - 8, base + 20000 * kH, fs, c.muted, "right");

  // stub records with known origin, by decade
  const stub = new Map();
  for (const g of groups) {
    const k = Math.floor(g.year / 10) * 10;
    const s = stub.get(k) ?? [0, 0, 0];
    g.o.forEach((n, i) => (s[i] += n));
    stub.set(k, s);
  }
  const llm = hatch(ctx, c.origin[2], c.llmGround, 3, 1.2);
  ds.forEach((d, i) => {
    const [bx, bw] = xs[i];
    const pad = bw > 4 ? 1 : 0.2;
    const known = d.key === "earlier" ? [0, 0, 0] : stub.get(d.y0) ?? [0, 0, 0];
    const kn = known.reduce((a, b) => a + b, 0);
    // above: with place; origin known only for the stub, the rest not yet determined
    let yy = base;
    for (let k = 0; k < 3; k++) {
      if (!known[k]) continue;
      const hh = Math.max(1.5, known[k] * kH);
      ctx.fillStyle = k === 2 ? llm : c.origin[k];
      ctx.fillRect(bx + pad, yy - hh, bw - 2 * pad, hh);
      yy -= hh;
    }
    const hp = Math.max(0, d.place - kn) * kH;
    if (hp > 0) { ctx.fillStyle = c.place; ctx.fillRect(bx + pad, yy - hp, bw - 2 * pad, hp); }
    const hn = d.none * kH;
    if (hn > 0) {
      ctx.fillStyle = c.noplace; ctx.fillRect(bx + pad, base + 1, bw - 2 * pad, hn);
      ctx.strokeStyle = c.noplaceLine; ctx.lineWidth = 1;
      ctx.strokeRect(bx + pad + 0.5, base + 1.5, Math.max(0, bw - 2 * pad - 1), Math.max(0, hn - 1));
    }
  });
  // undated pair
  const ku = (kH * unit) / wu;
  const hup = time.undated.place * ku;
  const hun = time.undated.none * ku;
  ctx.fillStyle = c.place; ctx.fillRect(xu, base - hup, wu, hup);
  ctx.fillStyle = c.noplace; ctx.fillRect(xu, base + 1, wu, hun);
  ctx.strokeStyle = c.noplaceLine; ctx.strokeRect(xu + 0.5, base + 1.5, wu - 1, hun - 1);
  ctx.strokeStyle = c.ink; ctx.lineWidth = 1.2;
  line(ctx, [{ x: left, y: base + 0.5 }, { x: xEnd, y: base + 0.5 }]);
  line(ctx, [{ x: xu, y: base + 0.5 }, { x: xu + wu, y: base + 0.5 }]);
  // break between compressed and linear decades
  const xb = xs[ds.findIndex((d) => d.y0 === 1800)][0];
  ctx.strokeStyle = c.page; ctx.lineWidth = 4; line(ctx, [{ x: xb - 1, y: base - 4 }, { x: xb - 1, y: base + 4 }]);
  ctx.strokeStyle = c.axis; ctx.lineWidth = 1;
  for (const dx of [-3, 1]) line(ctx, [{ x: xb + dx - 2, y: base + 4 }, { x: xb + dx + 2, y: base - 4 }]);
  // year labels
  const yl = h - 10;
  ds.forEach((d, i) => {
    if (d.key === "earlier") return canvasBars(ctx, "früher", xs[i][0] + xs[i][1] / 2, yl, fs, c.faint, "center");
    if ((!phone && (d.y0 === 1500 || d.y0 === 1700)) || (d.y0 >= 1800 && d.y0 % (phone ? 100 : 50) === 0)) {
      ctx.strokeStyle = c.axis; line(ctx, [{ x: xs[i][0], y: h - bottom + 4 }, { x: xs[i][0], y: h - bottom + 8 }]);
      canvasBars(ctx, String(d.y0), xs[i][0], yl, fs, c.muted, "center");
    }
  });
  canvasBars(ctx, LABELS.undated, xu + wu / 2, yl, fs, c.muted, "center");

  // filter range: veil outside, handles in ink
  const xr = (y) => {
    const i = ds.findIndex((d) => d.y0 === y);
    return i < 0 ? xEnd : xs[i][0];
  };
  const r0 = xr(RANGE[0]);
  const r1 = xr(RANGE[1] + 10);
  ctx.fillStyle = "rgba(255,255,255,0.72)";
  ctx.fillRect(left, top - 4, r0 - left, h - top - bottom + 8);
  ctx.fillRect(r1, top - 4, xEnd - r1, h - top - bottom + 8);
  ctx.strokeStyle = c.ink; ctx.lineWidth = 1.5;
  for (const xx of [r0, r1]) {
    line(ctx, [{ x: xx, y: top - 4 }, { x: xx, y: h - bottom + 4 }]);
    ctx.fillStyle = c.page; roundRect(ctx, xx - 4, base - 10, 8, 20, 3); ctx.fill(); ctx.stroke();
  }
  // half labels at the left edge
  canvasBars(ctx, "mit Ort", left + 4, top + 2, fs, c.ink);
  canvasBars(ctx, LABELS.noPlace, left + 4, h - bottom - 4, fs, c.muted);
  if (selected) {
    const i = ds.findIndex((d) => d.y0 === Math.floor(selected.year / 10) * 10);
    ctx.strokeStyle = c.accent; ctx.lineWidth = 2;
    ctx.strokeRect(xs[i][0] - 1, top - 6, xs[i][1] + 2, h - top - bottom + 12);
  }
}

/** Provider × decade heat cells of the records without place. */
function drawMatrix(ctx, w, h) {
  const c = colors();
  const rows = time.provs
    .map((p, i) => ({ p, i, none: time.decades.reduce((s, d) => s + d.by[i][1], 0) + time.undated.by[i][1] }))
    .filter((r) => r.none > 0)
    .sort((a, b) => b.none - a.none);
  const top = rows.slice(0, 17);
  const rest = rows.slice(17);
  const cols = [{ key: "früh", match: (d) => d.key === "earlier" || d.y0 < 1800 }];
  for (let y = 1800; y <= 2020; y += 10) cols.push({ key: y, match: (d) => d.y0 === y });
  const cellOf = (idxs, col) => time.decades.filter(col.match).reduce((s, d) => s + idxs.reduce((t, i) => t + d.by[i][1], 0), 0);
  const lines = top.map((r) => ({ label: r.p.name, idx: [r.i] }));
  if (rest.length) lines.push({ label: `${rest.length} weitere Bestände`, idx: rest.map((r) => r.i) });
  const labelW = w < 520 ? 104 : 118;
  const gap = 6;
  const cw = Math.floor((w - labelW - gap - 4) / (cols.length + 1));
  const rh = Math.min(20, Math.floor((h - 24) / lines.length));
  const vals = [];
  lines.forEach((l) => cols.forEach((col) => vals.push(cellOf(l.idx, col))));
  lines.forEach((l) => vals.push(l.idx.reduce((s, i) => s + time.undated.by[i][1], 0)));
  const maxV = Math.max(...vals);
  const t = (v) => Math.log10(1 + v) / Math.log10(1 + maxV);
  const a = hex(c.heat0);
  const b = hex(c.heat1);
  const col = (v) => `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * t(v))).join(",")})`;
  lines.forEach((l, r) => {
    const y = r * rh;
    ctx.save();
    ctx.beginPath(); ctx.rect(0, y, labelW - 8, rh); ctx.clip();
    canvasBars(ctx, l.label, 0, y + rh / 2, 11, r === lines.length - 1 && rest.length ? c.faint : c.ink);
    ctx.restore();
    cols.forEach((cc, j) => {
      const v = cellOf(l.idx, cc);
      if (!v) return;
      ctx.fillStyle = col(v);
      ctx.fillRect(labelW + j * cw, y + 1, cw - 1, rh - 2);
    });
    const u = l.idx.reduce((s, i) => s + time.undated.by[i][1], 0);
    if (u) { ctx.fillStyle = col(u); ctx.fillRect(labelW + cols.length * cw + gap, y + 1, cw - 1, rh - 2); }
  });
  const yl = lines.length * rh + 12;
  cols.forEach((cc, j) => {
    if (cc.key === "früh" || cc.key % 50 === 0) canvasBars(ctx, String(cc.key), labelW + j * cw + cw / 2, yl, 10, c.muted, "center");
  });
  canvasBars(ctx, "u.", labelW + cols.length * cw + gap + cw / 2, yl, 10, c.muted, "center");
  if (selected) {
    const j = cols.findIndex((cc) => cc.key === Math.floor(selected.year / 10) * 10);
    ctx.strokeStyle = c.accent; ctx.lineWidth = 1.5;
    ctx.strokeRect(labelW + j * cw - 1, 0, cw + 1, lines.length * rh);
  }
}

function line(ctx, pts) {
  ctx.beginPath();
  pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
  ctx.stroke();
}

chrome();
drawer();
const redrawMap = sizedCanvas($("map"), drawMap);
const redrawBand = sizedCanvas($("band"), drawBand);
const redrawMatrix = sizedCanvas($("matrix"), drawMatrix);
$("map").addEventListener("click", (e) => {
  const r = e.currentTarget.getBoundingClientRect();
  const [x, y] = [e.clientX - r.left, e.clientY - r.top];
  const hit = discs.find((d) => Math.hypot(d.x - x, d.y - y) <= d.r + 3);
  selected = hit ? hit.g : null;
  drawer();
  redrawMap(); redrawBand(); redrawMatrix();
});
redrawMap(); redrawBand(); redrawMatrix();
ready();
