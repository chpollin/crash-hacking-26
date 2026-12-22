/**
 * Geometry and drawing of recorded dates. A range is a circle above its middle, as high as it
 * is long (triangular model, Qiang et al. 2012, doi:10.1179/1743277412Y.0000000008). A year is
 * a bar below the time axis, exact, approximate and open dates in one row each on one scale.
 */
import { token } from "../shared/dom.js";

export const FIRST = 1400;
export const LAST = 2026;
export const LONGEST = 110;
export const NONE = 5;
export const ROW_OF = [0, 0, 0, 1, 2];
const TOKENS = ["--date-day", "--date-year", "--date-range", "--date-approximate", "--date-open", "--date-none"];

export const color = (form) => token(TOKENS[form]);
/** Both years count: 1701–1800 is 100 years long. */
export const lengthOf = ([, begin, end]) => end - begin + 1;
export const keyOf = ([form, begin, end]) => `${form}|${begin}|${end}`;

/** Split the dates of a house into drawn ranges, year rows, undrawn dates and form totals. */
export function arrange(house) {
  const ranges = [];
  const rows = [new Map(), new Map(), new Map()];
  const forms = [0, 0, 0, 0, 0, 0];
  const outside = [0, 0, 0, 0, 0, 0];
  for (const date of house.dates) {
    const [form, begin, end, n] = date;
    forms[form] += n;
    if (form === NONE) continue;
    if (begin < FIRST || end > LAST || lengthOf(date) > LONGEST) outside[form] += n;
    else if (begin !== end) ranges.push(date);
    else {
      const row = rows[ROW_OF[form]];
      if (!row.has(begin)) row.set(begin, { total: 0, parts: [0, 0, 0, 0, 0] });
      const bar = row.get(begin);
      bar.total += n;
      bar.parts[form] += n;
    }
  }
  return { ranges, rows, forms, outside };
}

/** Pixel positions for a plot of the given size. `gap` holds the year labels. */
export function layout(width, { left, right, top, field, gap }) {
  const inner = width - left - right;
  const base = top + field;
  return {
    left,
    inner,
    top,
    base,
    rowsTop: base + gap,
    x: (year) => left + ((year - FIRST) / (LAST - FIRST)) * inner,
    y: (length) => base - (length / LONGEST) * field,
    year: (x) => Math.round(FIRST + ((x - left) / inner) * (LAST - FIRST)),
  };
}

export function drawGrid(ctx, at, lengths) {
  ctx.strokeStyle = token("--hairline");
  ctx.lineWidth = 1;
  for (const length of [0, ...lengths]) {
    const y = Math.round(at.y(length)) + 0.5;
    ctx.beginPath();
    ctx.moveTo(at.left, y);
    ctx.lineTo(at.left + at.inner, y);
    ctx.stroke();
  }
}

/** Large circles first, so that small ones stay visible on top. */
export function drawRanges(ctx, at, ranges, radius, form) {
  for (const range of ranges) {
    if (form !== null && range[0] !== form) continue;
    const r = radius(range);
    if (r <= 0) continue;
    const x = at.x((range[1] + range[2]) / 2);
    const y = at.y(lengthOf(range));
    ctx.fillStyle = color(range[0]);
    ctx.globalAlpha = r > 2 ? 0.5 : 0.42;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
    if (r > 3) {
      ctx.globalAlpha = 1;
      ctx.strokeStyle = token("--ground");
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
}

/** Sum a row over the years of each decade, for plots too small for single years. */
export function decades(row) {
  const result = new Map();
  for (const [year, bar] of row) {
    const decade = Math.floor(year / 10) * 10;
    if (!result.has(decade)) result.set(decade, { total: 0, parts: [0, 0, 0, 0, 0] });
    const sum = result.get(decade);
    sum.total += bar.total;
    bar.parts.forEach((n, form) => (sum.parts[form] += n));
  }
  return result;
}

/** Bars of `step` years hanging from `top`; a bar beyond `limit` is cut there. */
export function drawRow(ctx, at, row, top, height, limit, form, step = 1) {
  const width = Math.max(1, (at.inner * step) / (LAST - FIRST) - (step > 1 ? 1 : 0.1));
  for (const [year, bar] of row) {
    let y = top;
    bar.parts.forEach((n, part) => {
      if (!n || (form !== null && part !== form)) return;
      const h = Math.min(Math.max(0.6, (n / limit) * height), top + height - y);
      ctx.fillStyle = color(part);
      ctx.fillRect(step > 1 ? at.x(year) : at.x(year) - width / 2, y, width, h);
      y += h;
    });
  }
}
