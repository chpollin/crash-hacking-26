/**
 * The shared time scale of band and matrix (design round CUBE-02, proto.js): one slot
 * "earlier" for everything before 1400, the decades 1400–1799 compressed to 0.3 of a decade's
 * width, the decades 1800–2029 linear, where nearly all records lie. Undated records stand
 * apart, after a gap, in their own slot.
 *
 * Buckets: 0 = earlier, 1..40 = decades 1400..1790, 41..63 = decades 1800..2020.
 * Matrix columns: 0 = earlier, 1..4 = centuries 1400..1700, 5..27 = decades 1800..2020,
 * 28 = undated. A column spans the same width in units as its buckets in the band.
 */
export const EARLY = 1400;
export const BREAK = 1800;
export const END = 2030;
export const NB = 64;
export const NCOL = 29;
export const UNDATED_COL = 28;
const EARLY_UNIT = 0.3;

export function bucketOf(y) {
  if (y < EARLY) return 0;
  if (y >= END) return NB - 1;
  return 1 + Math.floor((y - EARLY) / 10);
}
/** First and last year of a bucket; the earlier slot has no first year. */
export function bucketYears(i) {
  if (i === 0) return [null, EARLY - 1];
  const y0 = EARLY + (i - 1) * 10;
  return [y0, y0 + 9];
}
const bucketUnits = (i) => (i === 0 ? 1 : i <= 40 ? EARLY_UNIT : 1);

export function colOfBucket(b) {
  if (b === 0) return 0;
  if (b <= 40) return 1 + Math.floor((b - 1) / 10);
  return 5 + (b - 41);
}
/** Years of a matrix column: [from, to], from null for earlier; null for undated. */
export function colYears(c) {
  if (c === UNDATED_COL) return null;
  if (c === 0) return [null, EARLY - 1];
  if (c <= 4) return [EARLY + (c - 1) * 100, EARLY + c * 100 - 1];
  const y0 = BREAK + (c - 5) * 10;
  return [y0, y0 + 9];
}
const colUnits = (c) => (c === 0 ? 1 : c <= 4 ? 10 * EARLY_UNIT : 1);
export const DATED_UNITS = 1 + 40 * EARLY_UNIT + 23;

/**
 * Labels along one axis: a label is drawn centred at x unless it leaves [0, w] or overlaps one
 * already placed (with `pad` px of air); `block` reserves a span.
 * @param {CanvasRenderingContext2D} ctx
 */
export function axisLabels(ctx, w, pad) {
  const taken = [];
  return {
    put(text, x, y) {
      const tw = ctx.measureText(text).width;
      const b = [x - tw / 2 - pad, x + tw / 2 + pad];
      if (b[0] < 0 || b[1] > w || taken.some(([a, z]) => a < b[1] && b[0] < z)) return;
      taken.push(b);
      ctx.fillText(text, x, y);
    },
    block: (a, z) => taken.push([a, z]),
  };
}

/**
 * Horizontal layout of the dated part over [x0, x1], with a small gap after the earlier slot.
 * @returns {{bx: (i:number)=>number, bw: (i:number)=>number, cx: (c:number)=>number, cw: (c:number)=>number,
 *   xOf: (y:number|null, side:"from"|"to")=>number, yearAt: (x:number, side:"from"|"to")=>number|null, x0:number, x1:number}}
 */
export function layout(x0, x1, gap = 4) {
  const unit = (x1 - x0 - gap) / DATED_UNITS;
  const starts = [];
  let x = x0;
  for (let i = 0; i < NB; i++) {
    starts.push(x);
    x += bucketUnits(i) * unit;
    if (i === 0) x += gap;
  }
  const bx = (i) => starts[i];
  const bw = (i) => bucketUnits(i) * unit;
  const cstart = (c) => (c === 0 ? 0 : c <= 4 ? 1 + (c - 1) * 10 : 41 + (c - 5));
  const cx = (c) => starts[cstart(c)];
  const cw = (c) => colUnits(c) * unit;
  const early = starts[1];
  const brk = starts[41];
  /** x of a year boundary: the start of year y ("from") or the end of year y ("to"). */
  function xOf(y, side) {
    if (y === null) return side === "from" ? x0 : x1;
    const v = side === "to" ? y + 1 : y;
    if (v < EARLY) return x0 + unit / 2;
    if (v < BREAK) return early + ((v - EARLY) / 10) * EARLY_UNIT * unit;
    return Math.min(x1, brk + ((v - BREAK) / 10) * unit);
  }
  /** Year at x; null means open (before 1400 for "from", after the end for "to"). */
  function yearAt(px, side) {
    if (px < early - gap / 2) return side === "from" ? null : EARLY - 1;
    if (px >= x1) return side === "to" ? null : END - 1;
    let v;
    if (px < brk) v = EARLY + (Math.max(0, px - early) / (EARLY_UNIT * unit)) * 10;
    else v = BREAK + ((px - brk) / unit) * 10;
    v = Math.round(v);
    return side === "to" ? v - 1 : v;
  }
  return { bx, bw, cx, cw, xOf, yearAt, x0, x1, unit };
}
