/**
 * Counting and geometry of recorded dates. A range is a circle above its middle, as high as it
 * is long (triangular model, Qiang et al. 2012, doi:10.1179/1743277412Y.0000000008). A single
 * year is a bar on the time axis.
 */
import { token } from "../shared/dom.js";

export const FIRST = 1400;
export const LAST = 2026;
export const LONGEST = 110;
/** Over all houses thousands of rarer ranges add up to noise. Each house shows all of its own. */
export const FREQUENT = 100;
export const [DAY, YEAR, RANGE, UM, OPEN, NONE] = [0, 1, 2, 3, 4, 5];
/** Each view shows one way of writing a date; "all" joins them. */
export const VIEWS = { year: [DAY, YEAR], range: [RANGE], um: [UM], open: [OPEN], all: [DAY, YEAR, RANGE, UM, OPEN] };
const TOKENS = ["--date-day", "--date-year", "--date-range", "--date-approximate", "--date-open", "--date-none"];

export const color = (form) => token(TOKENS[form]);
/** Both years count: 1701–1800 is 100 years long. */
export const lengthOf = ([, begin, end]) => end - begin + 1;
export const keyOf = ([form, begin, end]) => `${form}|${begin}|${end}`;
export const sumOf = (counts) => counts.reduce((a, b) => a + b, 0);
const isCentury = ([, begin, end]) => begin % 100 === 1 && end === begin + 99;
export const centuryOf = (range) => (isCentury(range) ? (range[1] + 99) / 100 : null);

/** Split the dates of a house by view into circles, bars per year and totals. */
export function arrange(house) {
  const forms = [0, 0, 0, 0, 0, 0];
  for (const [form, , , n] of house.dates) forms[form] += n;
  const views = {};
  for (const [name, members] of Object.entries(VIEWS)) {
    const dates = house.dates.filter(([form]) => members.includes(form));
    const inside = dates.filter((d) => d[1] >= FIRST && d[2] <= LAST && lengthOf(d) <= LONGEST);
    const least = house.id === "all" && name === "range" ? FREQUENT : 1;
    const ranges = name === "range" || name === "all" ? inside.filter((d) => d[1] !== d[2] && d[3] >= least) : [];
    const bars = new Map();
    if (name !== "range") {
      for (const [form, begin, end, n] of inside) {
        if (begin !== end) continue;
        if (!bars.has(begin)) bars.set(begin, [0, 0, 0, 0, 0]);
        bars.get(begin)[form] += n;
      }
    }
    const total = sumOf(dates.map((d) => d[3]));
    const drawn = sumOf(ranges.map((d) => d[3])) + sumOf([...bars.values()].map(sumOf));
    const years = [...bars].map(([year, parts]) => [year, sumOf(parts)]).sort((a, b) => b[1] - a[1]);
    views[name] = { ranges, bars, years, total, left: total - drawn };
  }
  return { forms, views };
}

/** Share of the single years of these forms that end in 0, and how many objects that rests on. */
export function roundYears(house, members) {
  const single = house.dates.filter(([form, begin, end]) => members.includes(form) && begin === end);
  const total = sumOf(single.map((d) => d[3]));
  return { total, share: sumOf(single.filter((d) => d[1] % 10 === 0).map((d) => d[3])) / total };
}

/** Share of the ranges that are whole centuries, such as 1701–1800. */
export function centuryShare(house) {
  const ranges = house.dates.filter(([form]) => form === RANGE);
  return sumOf(ranges.filter(isCentury).map((d) => d[3])) / sumOf(ranges.map((d) => d[3]));
}

/** Pixel positions for a plot whose time axis lies `field` pixels below `top`. */
export function layout(width, { left, right, top, field }) {
  const inner = width - left - right;
  const base = top + field;
  return {
    left,
    inner,
    base,
    field,
    x: (year) => left + ((year - FIRST) / (LAST - FIRST)) * inner,
    y: (length) => base - (length / LONGEST) * field,
    year: (x) => Math.round(FIRST + ((x - left) / inner) * (LAST - FIRST)),
  };
}

export function line(ctx, at, y, strength = 1) {
  ctx.globalAlpha = strength;
  ctx.fillStyle = token("--hairline");
  ctx.fillRect(at.left, Math.round(y), at.inner, 1);
  ctx.globalAlpha = 1;
}

/** Large circles first, so that small ones stay visible. Rare ranges are a pale texture. */
export function drawRanges(ctx, at, ranges, radius, faint) {
  for (const range of ranges) {
    const r = radius(range);
    if (r <= 0) continue;
    ctx.fillStyle = color(range[0]);
    ctx.globalAlpha = r > 2.5 ? 0.5 : faint;
    ctx.beginPath();
    ctx.arc(at.x((range[1] + range[2]) / 2), at.y(lengthOf(range)), r, 0, Math.PI * 2);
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

/** Sum the bars over each decade, for plots too small for single years. */
export function decades(bars) {
  const result = new Map();
  for (const [year, parts] of bars) {
    const decade = Math.floor(year / 10) * 10;
    const sum = result.get(decade) ?? [0, 0, 0, 0, 0];
    result.set(decade, sum.map((n, form) => n + parts[form]));
  }
  return result;
}

/**
 * Bars from the line `base`, upwards or (direction -1) hanging. A bar beyond `limit` is cut.
 * `members` selects the forms, `fade` returns the opacity of a year.
 */
export function drawBars(ctx, at, bars, { base, height, limit, members, step = 1, direction = 1, fade = () => 1 }) {
  const width = Math.max(1, (at.inner * step) / (LAST - FIRST) - (step > 1 ? 1 : 0.1));
  for (const [year, parts] of bars) {
    let used = 0;
    ctx.globalAlpha = fade(year);
    for (const form of members) {
      if (!parts[form]) continue;
      const h = Math.min(Math.max(0.6, (parts[form] / limit) * height), height - used);
      ctx.fillStyle = color(form);
      ctx.fillRect(step > 1 ? at.x(year) : at.x(year) - width / 2, direction > 0 ? base - used - h : base + used, width, h);
      used += h;
    }
  }
  ctx.globalAlpha = 1;
}
