/** The large plot of one view and the small plots of the houses. */
import { fitCanvas, token } from "../shared/dom.js";
import {
  DAY, FIRST, OPEN, RANGE, UM, VIEWS, YEAR,
  decades, drawBars, drawRanges, keyOf, layout, lengthOf, line, sumOf,
} from "./marks.js";

const ROWS = [[DAY, YEAR, RANGE], [UM], [OPEN]];
// The largest circle of a small plot holds this share of the objects of its house.
const PANEL_SHARE = 0.29;
const PANEL_RADIUS = 21;
// Small bar plots share one scale. Few decades exceed it; they are cut and carry their share.
const PANEL_DECADE = 0.25;
const PANEL = { left: 0, right: 0, top: 26, field: 96 };
const PANEL_HEIGHT = PANEL.top + PANEL.field + 20;

const niceStep = (n) => {
  const power = 10 ** Math.floor(Math.log10(n));
  return Math.max(1, [5, 2, 1].map((k) => k * power).find((v) => v <= n));
};

function text(ctx, value, x, y, { align = "left", ink = "--muted", weight = 500, size = 12 } = {}) {
  ctx.font = `${weight} ${size}px ${token("--font-ui")}`;
  ctx.fillStyle = token(ink);
  ctx.textAlign = align;
  ctx.textBaseline = "middle";
  ctx.fillText(value, x, y);
}

/** Years along the axis; those close to the chosen date give way to it. */
function axis(ctx, at, y, step, feet) {
  line(ctx, at, at.base);
  for (let year = FIRST; year <= 2000; year += step) {
    const x = at.x(year);
    if (feet && x > feet[0] - 50 && x < feet[1] + 50) continue;
    text(ctx, year, Math.max(x, 15), y, { align: "center" });
  }
}

/** Radii of the circles. Rare ranges stay small: the largest circle holds at least 0.8 percent. */
export function radii(house, ranges, largest) {
  const top = Math.max(ranges[0]?.[3] ?? 0, house.records * 0.008);
  return new Map(ranges.map((r) => [keyOf(r), Math.max(0.8, Math.sqrt(r[3] / top) * largest)]));
}

export function drawCircles(canvas, { house, view, pick, radius, narrow, t, num }) {
  const { ranges, bars } = house.plot.views[view];
  const width = canvas.parentElement.clientWidth;
  const at = layout(width, { left: narrow ? 4 : 64, right: 10, top: narrow ? 46 : 56, field: narrow ? 240 : 340 });
  const rows = view === "all" ? ROWS.map((members) => rowOf(bars, members)) : [];
  const sum = sumOf(rows.map((row) => row.most)) || 1;
  for (const row of rows) row.height = row.most ? Math.max(3, (row.most / sum) * 110) : 0;
  const rowsTop = at.base + 28;
  const { ctx } = fitCanvas(canvas, { w: width, ht: rowsTop + sumOf(rows.map((row) => row.height + 18)) });

  for (const length of [50, 100]) {
    line(ctx, at, at.y(length));
    text(ctx, t.years(length), narrow ? 4 : 0, at.y(length) - (narrow ? 8 : 0));
  }
  drawRanges(ctx, at, ranges, radius, view === "all" ? 0.15 : 0.42);
  const feet = pick && [at.x(pick[1]), at.x(pick[2])];
  axis(ctx, at, at.base + 14, narrow ? 200 : 100, feet);
  if (pick) legs(ctx, at, pick, radius(pick), feet);

  let y = rowsTop;
  const strips = [];
  rows.forEach((row, i) => {
    if (!row.most) return;
    line(ctx, at, y - 1);
    drawBars(ctx, at, bars, { base: y, height: row.height, limit: row.most, members: row.members, direction: -1 });
    text(ctx, t.rows[i], narrow ? 4 : 0, y + 9);
    const caption = `${row.year}: ${num(row.most)}`;
    const half = ctx.measureText(caption).width / 2;
    text(ctx, caption, Math.min(at.x(row.year), at.left + at.inner - half), y + row.height + 9, { align: "center", ink: "--ink" });
    strips.push({ members: row.members, top: y, bottom: y + row.height + 12 });
    y += row.height + 18;
  });
  return { at, strips };
}

function rowOf(bars, members) {
  let [year, most] = [null, 0];
  for (const [key, parts] of bars) {
    const n = sumOf(members.map((form) => parts[form]));
    if (n > most) [year, most] = [key, n];
  }
  return { members, year, most };
}

/** Two lines from the chosen range to its first and last year. */
function legs(ctx, at, pick, r, feet) {
  const x = at.x((pick[1] + pick[2]) / 2);
  const y = at.y(lengthOf(pick));
  ctx.strokeStyle = token("--accent");
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(feet[0], at.base);
  ctx.lineTo(x, y);
  ctx.lineTo(feet[1], at.base);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.stroke();
  const close = feet[1] - feet[0] < 24;
  const style = { ink: "--accent-text", weight: 650, size: 13 };
  text(ctx, pick[1], feet[0] + (close ? -2 : 8), at.base + 14, { ...style, align: "right" });
  text(ctx, pick[2], feet[1] + (close ? 2 : -8), at.base + 14, style);
}

export function drawYears(canvas, { house, view, pick, narrow, t, num }) {
  const { bars, years } = house.plot.views[view];
  const width = canvas.parentElement.clientWidth;
  const at = layout(width, { left: narrow ? 4 : 64, right: 10, top: narrow ? 46 : 56, field: narrow ? 240 : 340 });
  const { ctx } = fitCanvas(canvas, { w: width, ht: at.base + 28 });
  const most = Math.max(years[0]?.[1] ?? 0, 1);
  const step = niceStep(most / 1.6);
  const ticks = [1, 2, 3].map((k) => k * step).filter((n) => n <= most * 1.02);
  for (const n of ticks) {
    const y = at.base - (n / most) * at.field;
    line(ctx, at, y);
    text(ctx, num(n), narrow ? 4 : 0, y - (narrow ? 8 : 0));
  }
  const fade = view === "um" ? (year) => (year % 10 === 0 ? 1 : 0.4) : undefined;
  drawBars(ctx, at, bars, { base: at.base, height: at.field, limit: most, members: VIEWS[view], fade });
  const x = pick && at.x(pick);
  axis(ctx, at, at.base + 14, narrow ? 200 : 100, pick && [x + 6, x - 6]);
  if (pick) {
    const h = Math.max(2, (sumOf(bars.get(pick)) / most) * at.field);
    ctx.fillStyle = token("--accent");
    ctx.fillRect(x - 1.5, at.base - h, 3, h);
    text(ctx, pick, Math.min(x, width - 18), at.base + 14, { align: "center", ink: "--accent-text", weight: 650, size: 13 });
  }
  return { at, strips: [{ members: VIEWS[view], top: at.base - at.field - 30, bottom: at.base + 28 }], heightOf: (n) => (n / most) * at.field };
}

/** The largest share a decade has in any of these houses, at most the common limit. */
export function decadeScale(houses, view) {
  const shares = houses.flatMap((house) =>
    [...decades(house.plot.views[view].bars).values()].map((parts) => sumOf(parts) / house.records),
  );
  return Math.min(PANEL_DECADE, Math.max(0.01, ...shares));
}

export function drawPanel(canvas, { house, view, scale, percent, t, labelled }) {
  const { ranges, bars } = house.plot.views[view];
  const { ctx, w } = fitCanvas(canvas, { w: canvas.parentElement.clientWidth, ht: PANEL_HEIGHT });
  const at = layout(w, PANEL);
  const small = { ink: "--faint", size: 11 };
  if (view === "range") {
    line(ctx, at, at.y(100));
    if (labelled) text(ctx, t.years(100), 0, at.y(100) - 8, small);
    drawRanges(ctx, at, ranges, (r) => Math.max(0.6, Math.sqrt(r[3] / house.records / PANEL_SHARE) * PANEL_RADIUS), 0.42);
  } else {
    const sums = decades(bars);
    drawBars(ctx, at, sums, { base: at.base, height: at.field, limit: house.records * scale, members: VIEWS[view], step: 10 });
    const cut = [...sums].filter(([, parts]) => sumOf(parts) / house.records > scale).sort((a, b) => a[0] - b[0]);
    cut.forEach(([decade, parts], i) => {
      const last = cut.length > 1 && i === cut.length - 1;
      text(ctx, percent(sumOf(parts) / house.records), last ? at.x(decade + 10) + 3 : at.x(decade) - 3, at.base - at.field + 6, {
        align: last ? "left" : "right", ink: "--ink", size: 11,
      });
    });
  }
  line(ctx, at, at.base);
  for (const year of [1500, 1700, 1900]) text(ctx, year, at.x(year), at.base + 11, { ...small, align: "center" });
}
