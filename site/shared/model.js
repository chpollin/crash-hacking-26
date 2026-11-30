/**
 * Counting under the filters, from bins.json, its record files under data/bins/, and the
 * counts of the records without place (meta.unplacedBy).
 *
 * A bin carries its count `n`, the counts by placement origin `o` (institution, authority,
 * agent), by place role `r` (in the order of meta.roleOrder) and by provider `prov`. These are
 * marginals: the cross of origin with role, or of origin with provider, is not in the bin. So a
 * bin's count is exact under one partial facet and an approximation (count times the share of
 * the selected values) when several partial facets or a partially covered time range meet; the
 * page then says „ungefähr“. Where the bin file is loaded, the count comes from its records and
 * is exact.
 *
 * This model is shared by every view and knows nothing of maps: it returns one entry per shown
 * bin (`binVecs`), and each view aggregates those into its own units. When the bins of the time
 * axis hold at most POINT_MAX records, their files are loaded so band and counts are exact.
 *
 * Origin, role and place are properties of a placement, so those filters narrow the records on
 * the map only; records without a place are narrowed by provider and time. Hidden providers
 * (the natural history specimens unless their chip is pressed) are left out of every count.
 */
import { NB, NCOL, UNDATED_COL, bucketOf, colOfBucket } from "./timescale.js";
import { OI, ORIGINS, hiddenSlugs, placementIndex, roleIndexIn, slugOf } from "./state.js";

export const POINT_MAX = 2000;

/**
 * @param {any} data  bins.json
 * @param {any[]} roles  from rolesOf(meta)
 */
export function createModel(data, roles) {
  const { meta, places, bins } = data;
  const [first, last] = meta.years;
  const binYears = meta.binYears || 10;
  const binById = new Map(bins.map((b) => [b.id, b]));
  const hasRoles = bins.some((b) => Array.isArray(b.r));
  const proposals = Array.isArray(data.proposals) ? data.proposals.filter((p) => Object.hasOwn(places, p.place) && Number.isFinite(p.y0) && p.n > 0) : [];
  /** Bin id to its records once loaded; a pending fetch is a Promise. */
  const cache = new Map();
  const maxBinN = Math.max(1, ...bins.map((b) => b.n), ...proposals.map((p) => p.n));
  const roleIndex = (pred) => roleIndexIn(roles, pred);

  const failed = new Set();
  const fetchBin = (id) =>
    fetch(`data/bins/${encodeURIComponent(id)}.json`).then((r) => {
      if (!r.ok) throw new Error(`${r.status}`);
      return r.json();
    });
  function load(id) {
    if (cache.has(id)) return Promise.resolve(cache.get(id));
    if (failed.has(id)) return Promise.resolve([]);
    const p = fetchBin(id)
      // One retry: a busy server may refuse a burst of requests.
      .catch(() => new Promise((ok) => setTimeout(ok, 500)).then(() => fetchBin(id)))
      .then((d) => {
        const recs = Array.isArray(d.records) ? d.records : [];
        cache.set(id, recs);
        return recs;
      })
      .catch(() => {
        // A bin file that does not load leaves the bin counted and drawn from bins.json; it is
        // neither retried again nor taken as empty.
        cache.delete(id);
        failed.add(id);
        return [];
      });
    cache.set(id, p);
    return p;
  }
  const loaded = (id) => Array.isArray(cache.get(id));
  /** Loaded, or given up on: nothing more will come for this bin. */
  const settled = (id) => loaded(id) || failed.has(id);
  const recordsOf = (id) => (loaded(id) ? cache.get(id) : null);

  const sum = (a) => a.reduce((x, y) => x + y, 0);
  /** A count per origin, in the order of meta.originOrder. */
  const zeros = () => ORIGINS.map(() => 0);
  const asSet = (ignore) => new Set([].concat(ignore ?? []));
  /** Provider test under the filters; `ignoreChoice` leaves out the reader's choice, never the hidden slugs. */
  const provTest = (f, ignoreChoice) => (s) => !f.hidden.has(s) && (ignoreChoice || !f.providers || f.providers.has(s));
  const timeOk = (y, f) => (f.from === null || y >= f.from) && (f.to === null || y <= f.to);

  /**
   * The origin vector of a bin under the filters, leaving out some facets, from the bin's
   * marginal counts.
   * @returns {{o: number[], n: number, approx: boolean}}
   */
  function vector(b, f, ignore = null) {
    const ig = asSet(ignore);
    const zero = { o: zeros(), n: 0, approx: false };
    if (f.place && b.place !== f.place) return zero;
    let approx = false;
    if (!ig.has("time") && (f.from !== null || f.to !== null)) {
      const lo = f.from ?? -Infinity;
      const hi = f.to ?? Infinity;
      if (b.y1 < lo || b.y0 > hi) return zero;
      if (b.y0 < lo || b.y1 > hi) approx = true;
    }
    let o = ORIGINS.map((_, k) => b.o[k] ?? 0);
    const test = provTest(f, ig.has("provider"));
    const entries = Object.entries(b.prov ?? {});
    if (entries.some(([s]) => !test(s))) {
      const share = sum(entries.filter(([s]) => test(s)).map(([, v]) => (Array.isArray(v) ? sum(v) : v))) / (b.n || 1);
      if (share <= 0) return zero;
      if (share < 1) approx = true;
      o = o.map((x) => x * share);
    }
    if (!ig.has("role") && hasRoles) {
      const r = b.r ?? roles.map((_, i) => (roles[i].key === "unassigned" ? b.n : 0));
      const total = sum(r) || 1;
      const share = sum(r.filter((_, i) => f.roles[i])) / total;
      if (share <= 0) return zero;
      if (share < 1) approx = true;
      o = o.map((x) => x * share);
    }
    if (!ig.has("origin")) o = o.map((x, k) => (f.origins[k] ? x : 0));
    const n = sum(o);
    return n > 0 ? { o, n, approx } : zero;
  }

  /** Whether a record passes the filters, leaving out some facets. */
  function passes(rec, b, f, ignore = null) {
    const ig = asSet(ignore);
    if (f.place && b.place !== f.place) return false;
    const y = rec.y;
    if (!ig.has("time") && !timeOk(y, f)) return false;
    if (!provTest(f, ig.has("provider"))(slugOf(rec.provider))) return false;
    const pl = rec.placement ?? {};
    if (!ig.has("role") && hasRoles && !f.roles[roleIndex(pl.predicate)]) return false;
    if (!ig.has("origin") && !f.origins[placementIndex(pl)]) return false;
    return true;
  }

  /** Records of a bin under the filters, optionally of one year only. */
  function recordsUnder(b, f, year = null) {
    const recs = recordsOf(b.id) ?? [];
    return recs.filter((r) => passes(r, b, f) && (year === null || r.y === year));
  }

  /** Records without place per provider: {slug, years: [[year, n]], undated}. */
  const unplaced = Object.entries(meta.unplacedBy ?? {}).map(([slug, v]) => {
    const years = Object.entries(v.years ?? {})
      .map(([y, c]) => [Number(y), c])
      .filter(([y, c]) => Number.isFinite(y) && c > 0);
    // placeOnly (placed but undated) is its own composition part; it is not "neither".
    const placeOnly = v.placeOnly ?? 0;
    return { slug, years, placeOnly, undated: Math.max(0, (v.n ?? 0) - sum(years.map(([, c]) => c)) - placeOnly) };
  });
  const providerName = (s) => meta.providers?.[s]?.name ?? s;
  /** The "Nur Ort" part (placed, undated) as cells {place, slug, o, r, n} (meta.placeOnlyPlaces). */
  const placeOnlyCells = (meta.placeOnlyPlaces ?? []).flatMap((p) => (p.cells ?? []).map(([slug, o, r, n]) => ({ place: p.place, slug, o, r, n })));
  /** Whether a "Nur Ort" cell passes the filters the records on the map pass (except time). */
  const placeOnlyOk = (c, f, provOn) => provOn(c.slug) && !!f.origins[c.o] && (!hasRoles || !!f.roles[c.r]) && (!f.place || c.place === f.place);

  /**
   * Everything the page shows for a filter state.
   * @param {any} state  from state.js
   */
  function compute(state) {
    const f = { ...state, hidden: hiddenSlugs(state, meta) };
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
      const w = vector(b, f, ["time", "provider"]);
      if (w.n > 0) {
        C.push(b);
        totalC += w.n;
      }
    }
    // Load what lets the page count exactly: the bins of the whole time axis when they are few
    // (band and composition); a view may ask for more through its own loading (the geographic
    // view's record level).
    const need = totalC <= POINT_MAX ? C.map((b) => b.id).filter((id) => !settled(id)) : [];
    const exactC = totalC <= POINT_MAX && C.every((b) => loaded(b.id));

    // One entry per shown bin: counts by origin under the filters, exact where the bin file is
    // loaded, and its records then. Views aggregate these into their own units.
    const binVecs = [];
    let shown = 0;
    let approx = false;
    for (const [b, v] of S) {
      const recs = loaded(b.id) ? recordsUnder(b, f) : null;
      let o = v.o;
      let n = v.n;
      let ok = 0;
      let approxB = v.approx;
      if (recs) {
        o = zeros();
        for (const rec of recs) {
          const pl = rec.placement ?? {};
          const k = placementIndex(pl);
          if (k >= 0) o[k] += 1;
          if (k === OI.agent && pl.humanVerified) ok += 1;
        }
        n = recs.length;
        approxB = false;
      }
      if (n <= 0) continue;
      binVecs.push({ b, o, n, ok, approx: approxB, recs });
      shown += n;
      approx ||= approxB;
    }
    const shownIds = new Set(S.map(([b]) => b.id));
    const dim = bins.filter((b) => !shownIds.has(b.id));

    // Facet counts under the other filters; from records where loaded, else from the vectors.
    const originCounts = zeros();
    const roleCounts = roles.map(() => 0);
    let originApprox = false;
    let roleApprox = false;
    for (const b of bins) {
      const recs = recordsOf(b.id);
      if (recs) {
        for (const rec of recs) {
          const pl = rec.placement ?? {};
          if (passes(rec, b, f, "origin")) {
            const k = placementIndex(pl);
            if (k >= 0) originCounts[k] += 1;
          }
          if (hasRoles && passes(rec, b, f, "role")) roleCounts[roleIndex(pl.predicate)] += 1;
        }
        continue;
      }
      const vo = vector(b, f, "origin");
      vo.o.forEach((x, k) => (originCounts[k] += x));
      originApprox ||= vo.approx;
      if (hasRoles) {
        const vr = vector(b, f, "role");
        if (vr.n > 0) {
          const r = b.r ?? [];
          const total = sum(r) || 1;
          r.forEach((x, i) => (roleCounts[i] += (x / total) * vr.n));
          roleApprox ||= vr.approx || r.filter((x) => x > 0).length > 1;
        }
      }
    }

    // Time band: records on the map per bucket by origin, under every filter but time.
    const placedHist = Array.from({ length: NB }, zeros);
    let bandApprox = false;
    for (const b of C) {
      const recs = exactC ? recordsOf(b.id) : null;
      if (recs) {
        for (const rec of recs) {
          if (!passes(rec, b, f, "time") || !Number.isFinite(rec.y)) continue;
          const k = placementIndex(rec.placement);
          if (k >= 0) placedHist[bucketOf(rec.y)][k] += 1;
        }
      } else {
        const v = vector(b, f, "time");
        v.o.forEach((x, k) => (placedHist[bucketOf(b.y0)][k] += x));
        bandApprox ||= v.approx;
      }
    }
    // Records without place: per bucket under provider filter; per provider and column for the matrix.
    const provOn = provTest(f, false);
    const unplacedHist = new Array(NB).fill(0);
    let unplacedUndated = 0;
    let dateOnly = 0;
    let neither = 0;
    let placeOnlyAll = 0;
    const timeSet = f.from !== null || f.to !== null;
    for (const u of unplaced) {
      if (!provOn(u.slug)) continue;
      for (const [y, c] of u.years) {
        unplacedHist[bucketOf(y)] += c;
        if (timeOk(y, f)) dateOnly += c;
      }
      unplacedUndated += u.undated;
      // Undated records fall out as soon as a time range is set.
      if (!timeSet) neither += u.undated;
    }
    // Placed records without a year follow the provider, origin, role and place filters like
    // the records on the map (cells of meta.placeOnlyPlaces): what is hidden is absent.
    for (const c of placeOnlyCells) if (placeOnlyOk(c, f, provOn)) placeOnlyAll += c.n;
    const placeOnly = timeSet ? 0 : placeOnlyAll;

    // Records per provider under every filter but the provider choice (the Bestand facet): on the
    // map from records where loaded, else the bin's provider shares; then the records without
    // place and the placed undated ones, as in the composition.
    const providerCounts = {};
    let providerApprox = false;
    const addP = (s, n) => {
      if (n > 0 && !f.hidden.has(s)) providerCounts[s] = (providerCounts[s] ?? 0) + n;
    };
    for (const b of bins) {
      const recs = recordsOf(b.id);
      if (recs) {
        for (const rec of recs) if (passes(rec, b, f, "provider")) addP(slugOf(rec.provider), 1);
        continue;
      }
      const v = vector(b, f, "provider");
      if (!v.n) continue;
      const entries = Object.entries(b.prov ?? {}).map(([s, x]) => [s, Array.isArray(x) ? sum(x) : x]);
      const tot = sum(entries.filter(([s]) => !f.hidden.has(s)).map(([, x]) => x)) || 1;
      for (const [s, x] of entries) addP(s, (x / tot) * v.n);
      providerApprox ||= v.approx || entries.length > 1;
    }
    for (const u of unplaced) {
      for (const [y, c] of u.years) if (timeOk(y, f)) addP(u.slug, c);
      if (!timeSet) addP(u.slug, u.undated);
    }
    if (!timeSet) for (const c of placeOnlyCells) if (placeOnlyOk(c, f, () => true)) addP(c.slug, c.n);

    const composition = { placeDate: shown, dateOnly, placeOnly, neither, approx };
    const matrix = matrixFor(f, C, exactC);

    return {
      binVecs,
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
      band: { placed: placedHist, unplaced: unplacedHist, placedUndated: placeOnlyAll, unplacedUndated, approx: bandApprox },
      composition,
      matrix,
    };
  }

  /**
   * Provider × column counts of the chosen part, under every filter but provider and time
   * (the matrix sets those two). Default: the records without place, dated and undated.
   */
  function matrixFor(f, C, exactC) {
    const rows = new Map();
    const row = (s) => {
      let r = rows.get(s);
      if (!r) {
        r = { slug: s, name: providerName(s), cells: new Array(NCOL).fill(0), total: 0 };
        rows.set(s, r);
      }
      return r;
    };
    const add = (s, c, n) => {
      if (n <= 0 || f.hidden.has(s)) return;
      const r = row(s);
      r.cells[c] += n;
      r.total += n;
    };
    const teil = f.teil;
    if (teil === "karte") {
      for (const b of C) {
        const recs = exactC ? recordsOf(b.id) : null;
        if (recs) {
          for (const rec of recs) if (passes(rec, b, f, ["time", "provider"]) && Number.isFinite(rec.y)) add(slugOf(rec.provider), colOfBucket(bucketOf(rec.y)), 1);
        } else {
          const v = vector(b, f, ["time", "provider"]);
          const entries = Object.entries(b.prov ?? {}).filter(([s]) => !f.hidden.has(s));
          const tot = sum(entries.map(([, x]) => (Array.isArray(x) ? sum(x) : x))) || 1;
          for (const [s, x] of entries) add(s, colOfBucket(bucketOf(b.y0)), ((Array.isArray(x) ? sum(x) : x) / tot) * v.n);
        }
      }
    } else if (teil === "ort") {
      // Placed but undated: only the undated column, by provider, and the list of their places,
      // under the same filters as the composition count.
      const provOn = provTest(f, false);
      const byPlace = new Map();
      for (const c of placeOnlyCells) {
        if (!placeOnlyOk(c, f, provOn)) continue;
        add(c.slug, UNDATED_COL, c.n);
        byPlace.set(c.place, (byPlace.get(c.place) ?? 0) + c.n);
      }
      const placeList = [...byPlace]
        .map(([place, n]) => ({ place, name: places[place]?.name ?? place, n }))
        .sort((a, b) => b.n - a.n || a.name.localeCompare(b.name, "de"));
      const listRows = [...rows.values()].filter((r) => r.total > 0).sort((a, b) => b.total - a.total);
      return { rows: listRows, max: Math.max(0, ...listRows.flatMap((r) => r.cells)), places: placeList };
    } else {
      for (const u of unplaced) {
        if (teil !== "weder") for (const [y, c] of u.years) add(u.slug, colOfBucket(bucketOf(y)), c);
        if (teil !== "datum") add(u.slug, UNDATED_COL, u.undated);
      }
    }
    const list = [...rows.values()].filter((r) => r.total > 0).sort((a, b) => b.total - a.total);
    return { rows: list, max: Math.max(0, ...list.flatMap((r) => r.cells)) };
  }

  /** Years of all records, placed and without place: the domain of the time filter. */
  function yearDomain() {
    let lo = first;
    let hi = last;
    for (const u of unplaced)
      for (const [y] of u.years) {
        if (y < lo) lo = y;
        if (y > hi) hi = y;
      }
    return [lo, hi];
  }

  /** Bins of one place with shown records under the filters (the drawer of an opened place). */
  function shownBinsOf(place, state) {
    const f = { ...state, hidden: hiddenSlugs(state, meta) };
    return bins.filter((b) => b.place === place && vector(b, f).n > 0);
  }

  /** Shown bins under the filters (vector > 0), for views that resolve their own units. */
  function shownBins(state) {
    const f = { ...state, hidden: hiddenSlugs(state, meta) };
    return bins.filter((b) => vector(b, f).n > 0);
  }

  return { settled, shownBins, proposals, shownBinsOf, meta, places, bins, binById, first, last, binYears, hasRoles, roles, maxBinN, load, loaded, recordsOf, recordsUnder, compute, yearDomain, providerName };
}
