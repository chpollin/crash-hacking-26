/**
 * Counting under the filters, from bins.json and the bin files of site/data/bins/.
 *
 * A bin carries its count `n`, the counts by placement origin `o` (institution, authority,
 * agent), by place role `r` (depicted, creation, current, unassigned) and by provider `prov`.
 * These are marginals: the cross of origin with role, or of origin with provider, is not in
 * the bin. So a bin's count is exact under one partial facet and an approximation (count times
 * the share of the selected values) when several partial facets or a partially covered time
 * range meet; the page then says „ungefähr“. Where the bin file is loaded, the count comes from
 * its records and is exact. If `prov` values are arrays of three origin counts, the provider
 * cross is exact as well.
 *
 * Point mode (design plan, small selections): when the shown records total at most POINT_MAX,
 * the shown bins' files are loaded and every record is drawn at its own year; records of one
 * place and year become one mark.
 */
import { originIndex, roleIndex, slugOf } from "./state.js";

export const POINT_MAX = 2000;

/** @param {any} data  bins.json */
export function createModel(data) {
  const { meta, places, bins } = data;
  const [first, last] = meta.years;
  const binYears = meta.binYears || 10;
  const binById = new Map(bins.map((b) => [b.id, b]));
  const hasRoles = bins.some((b) => Array.isArray(b.r));
  const providerSlugs = Object.keys(meta.providers ?? {});
  /** Bin id to its records once loaded; a pending fetch is a Promise. */
  const cache = new Map();
  const maxBinN = Math.max(1, ...bins.map((b) => b.n));

  function load(id) {
    if (cache.has(id)) return Promise.resolve(cache.get(id));
    const p = fetch(`data/bins/${encodeURIComponent(id)}.json`)
      .then((r) => {
        if (!r.ok) throw new Error(`${r.status}`);
        return r.json();
      })
      .then((d) => {
        const recs = Array.isArray(d.records) ? d.records : [];
        cache.set(id, recs);
        return recs;
      })
      .catch(() => {
        // A missing bin file leaves the bin drawn from its counts; it is not retried.
        cache.set(id, []);
        return [];
      });
    cache.set(id, p);
    return p;
  }
  const loaded = (id) => Array.isArray(cache.get(id));
  const recordsOf = (id) => (loaded(id) ? cache.get(id) : null);

  const sum = (a) => a.reduce((x, y) => x + y, 0);

  /**
   * The origin vector of a bin under the filters, leaving out one facet (`ignore`), from the
   * bin's marginal counts.
   * @returns {{o: number[], n: number, approx: boolean}}
   */
  function vector(b, f, ignore = null) {
    const zero = { o: [0, 0, 0], n: 0, approx: false };
    if (f.place && b.place !== f.place) return zero;
    let approx = false;
    if (ignore !== "time" && (f.from !== null || f.to !== null)) {
      const lo = f.from ?? -Infinity;
      const hi = f.to ?? Infinity;
      if (b.y1 < lo || b.y0 > hi) return zero;
      if (b.y0 < lo || b.y1 > hi) approx = true;
    }
    let o = b.o.slice(0, 3);
    if (ignore !== "provider" && f.providers) {
      const vals = [...f.providers].map((s) => b.prov?.[s] ?? 0);
      if (vals.some(Array.isArray)) {
        o = [0, 1, 2].map((k) => sum(vals.map((v) => (Array.isArray(v) ? v[k] ?? 0 : 0))));
      } else {
        const share = sum(vals) / (b.n || 1);
        if (share <= 0) return zero;
        if (share < 1) approx = true;
        o = o.map((x) => x * share);
      }
    }
    if (ignore !== "role" && hasRoles && !f.roles.every(Boolean)) {
      const r = b.r ?? [0, 0, 0, b.n];
      const total = sum(r) || 1;
      const share = sum(r.filter((_, i) => f.roles[i])) / total;
      if (share <= 0) return zero;
      if (share < 1) approx = true;
      o = o.map((x) => x * share);
    }
    if (ignore !== "origin") o = o.map((x, k) => (f.origins[k] ? x : 0));
    const n = sum(o);
    return n > 0 ? { o, n, approx } : zero;
  }

  /** Whether a record passes the filters, leaving out one facet. */
  function passes(rec, b, f, ignore = null) {
    if (f.place && b.place !== f.place) return false;
    const y = rec.y;
    if (ignore !== "time" && ((f.from !== null && y < f.from) || (f.to !== null && y > f.to))) return false;
    if (ignore !== "provider" && f.providers && !f.providers.has(slugOf(rec.provider))) return false;
    const pl = rec.placement ?? {};
    if (ignore !== "role" && !f.roles.every(Boolean) && !f.roles[roleIndex(pl.predicate)]) return false;
    if (ignore !== "origin" && !f.origins[originIndex(pl.origin)]) return false;
    return true;
  }

  /** Records of a bin under the filters, optionally of one year only. */
  function recordsUnder(b, f, year = null) {
    const recs = recordsOf(b.id) ?? [];
    return recs.filter((r) => passes(r, b, f) && (year === null || r.y === year));
  }

  /** Histogram buckets over the time axis: per year when records allow, else per bin width. */
  function bucketStep(perYear) {
    const span = last + 1 - first;
    let step = perYear && span <= 140 ? 1 : binYears;
    while (span / step > 140) step += binYears;
    return step;
  }

  /**
   * Everything the page shows for a filter state.
   * @param {any} f  state from js/state.js
   */
  function compute(f) {
    const S = [];
    const C = [];
    let totalS = 0;
    let totalC = 0;
    for (const b of bins) {
      const v = vector(b, f);
      if (v.n > 0) {
        S.push([b, v]);
        totalS += v.n;
      }
      const w = vector(b, f, "time");
      if (w.n > 0) {
        C.push(b);
        totalC += w.n;
      }
    }
    // Load what lets the page count and draw exactly: the bins of the whole time axis when they
    // are few (the time band then shows years), else the shown bins when they are few.
    const need = totalC <= POINT_MAX ? C.map((b) => b.id) : totalS <= POINT_MAX ? S.map(([b]) => b.id) : [];
    const points = totalS <= POINT_MAX && S.every(([b]) => loaded(b.id));
    const perYear = totalC <= POINT_MAX && C.every((b) => loaded(b.id));

    const groups = [];
    let shown = 0;
    let approx = false;
    if (points) {
      for (const [b] of S) {
        const byYear = new Map();
        for (const rec of recordsUnder(b, f)) {
          const y = Number.isFinite(rec.y) ? rec.y : b.y0;
          let g = byYear.get(y);
          if (!g) {
            g = { key: `${b.id}@${y}`, bin: b.id, place: b.place, y, y0: y, y1: y, year: y, o: [0, 0, 0], n: 0, approx: false, spans: [] };
            byYear.set(y, g);
          }
          const k = originIndex(rec.placement?.origin);
          if (k >= 0) g.o[k] += 1;
          g.n += 1;
          // A record whose span is longer than its drawn year rises as a thin line to its end.
          if (Number.isFinite(rec.begin) && Number.isFinite(rec.end) && rec.end > rec.begin) g.spans.push([rec.begin, rec.end, k]);
        }
        for (const g of byYear.values()) {
          groups.push(g);
          shown += g.n;
        }
      }
    } else {
      for (const [b, v] of S) {
        groups.push({ key: b.id, bin: b.id, place: b.place, y: (b.y0 + b.y1 + 1) / 2, y0: b.y0, y1: b.y1, year: null, o: v.o, n: v.n, approx: v.approx, spans: [] });
        shown += v.n;
        approx ||= v.approx;
      }
    }
    const shownIds = new Set(S.map(([b]) => b.id));
    const dim = bins.filter((b) => !shownIds.has(b.id));

    // Facet counts under the other filters; from records where loaded, else from the vectors.
    const originCounts = [0, 0, 0];
    const roleCounts = [0, 0, 0, 0];
    const providerCounts = Object.fromEntries(providerSlugs.map((s) => [s, 0]));
    let originApprox = false;
    let roleApprox = false;
    let providerApprox = false;
    for (const b of bins) {
      const recs = recordsOf(b.id);
      if (recs) {
        for (const rec of recs) {
          const pl = rec.placement ?? {};
          if (passes(rec, b, f, "origin")) {
            const k = originIndex(pl.origin);
            if (k >= 0) originCounts[k] += 1;
          }
          if (hasRoles && passes(rec, b, f, "role")) roleCounts[roleIndex(pl.predicate)] += 1;
          if (passes(rec, b, f, "provider")) {
            const s = slugOf(rec.provider);
            if (s in providerCounts) providerCounts[s] += 1;
          }
        }
        continue;
      }
      const vo = vector(b, f, "origin");
      vo.o.forEach((x, k) => (originCounts[k] += x));
      originApprox ||= vo.approx;
      if (hasRoles) {
        const vr = vector(b, f, "role");
        if (vr.n > 0) {
          const r = b.r ?? [0, 0, 0, b.n];
          const total = sum(r) || 1;
          r.forEach((x, i) => (roleCounts[i] += (x / total) * vr.n));
          roleApprox ||= vr.approx || (vr.n !== total && r.filter((x) => x > 0).length > 1);
        }
      }
      const vp = vector(b, f, "provider");
      if (vp.n > 0) {
        const entries = Object.entries(b.prov ?? {});
        for (const [s, v] of entries) {
          if (!(s in providerCounts)) continue;
          if (Array.isArray(v)) providerCounts[s] += sum(v.map((x, k) => (f.origins[k] ? x : 0))) * (vp.n / (sum(f.origins.map((on, k) => (on ? b.o[k] : 0))) || 1));
          else providerCounts[s] += (v / (b.n || 1)) * vp.n;
        }
        providerApprox ||= vp.approx || (vp.n !== b.n && entries.length > 1);
      }
    }

    // Time band: shown records per bucket by origin, under every filter but its own range.
    const step = bucketStep(perYear);
    const nb = Math.ceil((last + 1 - first) / step);
    const hist = Array.from({ length: nb }, () => [0, 0, 0]);
    const bucket = (y) => Math.min(nb - 1, Math.max(0, Math.floor((y - first) / step)));
    if (perYear) {
      for (const b of C) for (const rec of recordsOf(b.id)) {
        if (!passes(rec, b, f, "time")) continue;
        const k = originIndex(rec.placement?.origin);
        if (k >= 0 && Number.isFinite(rec.y)) hist[bucket(rec.y)][k] += 1;
      }
    } else {
      for (const b of C) {
        const v = vector(b, f, "time");
        v.o.forEach((x, k) => (hist[bucket(b.y0)][k] += x));
      }
    }

    // Records without a place: per provider and over time, under the provider and time filters.
    const ub = meta.unplacedBy;
    const unplacedHist = new Array(nb).fill(0);
    const unplacedBy = [];
    let unplaced = 0;
    let unplacedTimed = false;
    const provOn = (s) => !f.providers || f.providers.has(s);
    if (ub && typeof ub === "object") {
      unplacedTimed = true;
      for (const [s, v] of Object.entries(ub)) {
        if (!provOn(s)) continue;
        let n = 0;
        for (const [ys, c] of Object.entries(v.years ?? {})) {
          const y = Number(ys);
          if (!Number.isFinite(y)) continue;
          if (y >= first && y <= last) unplacedHist[bucket(y)] += c;
          if ((f.from === null || y >= f.from) && (f.to === null || y <= f.to)) n += c;
        }
        // Records without a year count only while no time range is set.
        const undated = (v.n ?? 0) - Object.values(v.years ?? {}).reduce((a, c) => a + c, 0);
        if (f.from === null && f.to === null) n += Math.max(0, undated);
        unplacedBy.push({ slug: s, name: meta.providers?.[s]?.name ?? s, n });
        unplaced += n;
      }
    } else if (meta.providers && f.providers) {
      for (const s of f.providers) unplaced += Math.max(0, (meta.providers[s]?.records ?? 0) - (meta.providers[s]?.placed ?? 0));
    } else {
      unplaced = meta.unplaced ?? 0;
    }

    return {
      mode: points ? "points" : "bins",
      groups,
      dim,
      shown,
      approx,
      need,
      originCounts,
      originApprox,
      roleCounts,
      roleApprox,
      providerCounts,
      providerApprox,
      hist,
      step,
      unplaced,
      unplacedBy,
      unplacedHist,
      unplacedTimed,
    };
  }

  return { meta, places, bins, binById, first, last, binYears, hasRoles, providerSlugs, maxBinN, load, loaded, recordsUnder, compute };
}
