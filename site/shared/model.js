/**
 * Counting under the filters, from bins.json, its record files under data/bins/, and the
 * counts of the records without place (meta.unplacedBy). One selection model for every count
 * of the page: the total, the composition, every facet count, the band, the matrix and the
 * marks all pass through filterOf and the same tests.
 *
 * A bin carries its count `n`, the counts by placement origin `o` (institution, authority,
 * agent, rule link, rule text), by place role `r` (in the order of meta.roleOrder) and by
 * provider `prov`, and its joint cells `cells` of [origin, role, provider index in
 * meta.providerOrder, year, human-verified, count]. Every count is taken from the cells, so it
 * is exact and does not change when a bin file arrives. An export without cells falls back to
 * the loaded records, else to the marginals: exact while at most one dimension cuts a bin
 * partly, an estimate (the product of the passing shares) when two meet or a time range covers
 * the bin's decade only in part; the page then says „ca.“.
 *
 * Selection rules (walks of 2026-11-30):
 * - The place filter takes a place and every place within it (`within`), so Graz holds its
 *   districts.
 * - Origin, role and place exist only for placed records. A filter that narrows one of them
 *   below its default (a place chosen, a default origin or role switched off) leaves the
 *   records without place out of every count; widening (an origin or role that is off by
 *   default switched on) keeps them. A time range keeps the dated records without place and
 *   drops the undated ones.
 * - Every facet count is the count under all other filters (standard faceting).
 * - Hidden providers (the natural history specimens unless their chip is pressed) are left out
 *   of every count except their own chip's.
 *
 * The model knows nothing of maps: it returns one entry per shown bin (`binVecs`), and each view
 * aggregates those into its own units. When the bins of the time axis hold at most POINT_MAX
 * records, their files are loaded so band and counts are exact.
 */
import { NB, NCOL, UNDATED_COL, bucketOf, colOfBucket } from "./timescale.js";
import { NATURKUNDE_SLUG, OI, ORIGINS, hiddenSlugs, originDefault, placementIndex, roleIndexIn, slugOf } from "./state.js";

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
  const roleIndex = (pred) => roleIndexIn(roles, pred);
  /** Places within each place (itself included), for the place filter. */
  const inside = new Map();
  for (const [key, p] of Object.entries(places))
    for (const anc of [key, ...(Array.isArray(p.within) ? p.within : [])]) {
      if (!inside.has(anc)) inside.set(anc, new Set());
      inside.get(anc).add(key);
    }

  const failed = new Set();
  async function fetchBin(id) {
    const response = await fetch(`data/bins/${encodeURIComponent(id)}.json`);
    if (!response.ok) throw new Error(`${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data?.records)) throw new Error(`Invalid record file: ${id}`);
    return data.records;
  }
  function load(id, retry = false) {
    if (cache.has(id)) return Promise.resolve(cache.get(id));
    if (failed.has(id) && !retry) return Promise.resolve(null);
    failed.delete(id);
    const p = fetchBin(id)
      // One retry: a busy server may refuse a burst of requests.
      .catch(() => new Promise((ok) => setTimeout(ok, 500)).then(() => fetchBin(id)))
      .then((recs) => {
        cache.set(id, recs);
        return recs;
      })
      .catch(() => {
        // A bin file that does not load leaves the bin counted and drawn from bins.json; it is
        // skipped by automatic loading until the reader asks to retry.
        cache.delete(id);
        failed.add(id);
        return null;
      });
    cache.set(id, p);
    return p;
  }
  const loaded = (id) => Array.isArray(cache.get(id));
  /** Loaded, or given up on: nothing more will come for this bin. */
  const settled = (id) => loaded(id) || failed.has(id);
  const recordsOf = (id) => (loaded(id) ? cache.get(id) : null);
  const pending = new Set();
  /**
   * Load the bin files of these ids that are neither settled nor already on their way; a
   * promise when something new started (the caller then redraws), else null.
   */
  function ensure(ids) {
    const fresh = [...new Set(ids)].filter((id) => !settled(id) && !pending.has(id));
    if (!fresh.length) return null;
    for (const id of fresh) pending.add(id);
    return Promise.all(fresh.map((id) => load(id))).then(() => {
      for (const id of fresh) pending.delete(id);
    });
  }

  const sum = (a) => a.reduce((x, y) => x + y, 0);
  const provOrder = meta.providerOrder ?? [];
  const hasCells = bins.length > 0 && bins.every((b) => Array.isArray(b.cells));
  /** A record as a counting row: year, provider slug, origin and role index, verified, weight. */
  const rowOfRec = (rec) => ({ y: rec.y, s: slugOf(rec.provider), o: placementIndex(rec.placement), r: roleIndex(rec.placement?.predicate), v: rec.placement?.humanVerified ? 1 : 0, n: 1 });
  const cellRows = new Map();
  /** The counting rows of a bin: its exported cells, else its loaded records, else null. */
  function rowsOf(b) {
    if (Array.isArray(b.cells)) {
      let rows = cellRows.get(b.id);
      if (!rows) {
        rows = b.cells.map(([o, r, p, y, v, n]) => ({ y, s: provOrder[p], o, r, v, n }));
        cellRows.set(b.id, rows);
      }
      return rows;
    }
    const recs = recordsOf(b.id);
    return recs ? recs.map(rowOfRec) : null;
  }
  const massOf = (v) => (Array.isArray(v) ? sum(v) : v);
  /** A count per origin, in the order of meta.originOrder. */
  const zeros = () => ORIGINS.map(() => 0);
  // One set per ignore list: the row tests run per cell and per compute, so no set is rebuilt.
  const ignoreSets = new Map();
  const asSet = (ignore) => {
    if (ignore instanceof Set) return ignore;
    const key = [].concat(ignore ?? []).join(",");
    let s = ignoreSets.get(key);
    if (!s) ignoreSets.set(key, (s = new Set(key ? key.split(",") : [])));
    return s;
  };
  /** Provider test; `ignoreChoice` leaves out the reader's choice, never the hidden slugs. */
  const provTest = (f, ignoreChoice) => (s) => !f.hidden.has(s) && (ignoreChoice || !f.providers || f.providers.has(s));
  const timeOk = (y, f) => (f.from === null || y >= f.from) && (f.to === null || y <= f.to);
  const roleMass = (b) => b.r ?? roles.map((r) => (r.key === "unassigned" ? b.n : 0));
  const placeOk = (key, f) => !f.inPlace || f.inPlace.has(key);

  /**
   * The filter of a state: the state plus the hidden slugs, the set of places the place filter
   * takes, whether a time range is set and whether a filter narrows a placed-only dimension.
   */
  function filterOf(state) {
    const odef = originDefault();
    const narrows = ORIGINS.some((o, i) => odef[i] && o.chip !== false && !state.origins[i]) || (hasRoles && roles.some((_, i) => state.roleDefault[i] && !state.roles[i]));
    return {
      ...state,
      hidden: hiddenSlugs(state, meta),
      inPlace: state.place ? (inside.get(state.place) ?? new Set([state.place])) : null,
      timeSet: state.from !== null || state.to !== null,
      placedOnly: !!state.place || narrows,
    };
  }

  /**
   * The passing shares of a bin per filter dimension, leaving out the dimensions in `ig`
   * ("time", "provider" = the reader's choice, "providers" = the whole provider dimension,
   * "role", "origin"). Null when the bin is out (place, or a share of zero).
   */
  function cut(b, f, ig) {
    if (!placeOk(b.place, f)) return null;
    let share = 1;
    let partial = 0;
    let timePartial = false;
    const take = (s) => {
      share *= s;
      if (s < 1) partial += 1;
      return s > 0;
    };
    if (!ig.has("time") && f.timeSet) {
      const ov = Math.min(f.to ?? Infinity, b.y1) - Math.max(f.from ?? -Infinity, b.y0) + 1;
      const s = Math.max(0, Math.min(1, ov / (b.y1 - b.y0 + 1)));
      if (!take(s)) return null;
      timePartial = s < 1;
    }
    if (!ig.has("providers")) {
      const test = provTest(f, ig.has("provider"));
      let all = 0;
      let pass = 0;
      for (const [s, v] of Object.entries(b.prov ?? {})) {
        const m = massOf(v);
        all += m;
        if (test(s)) pass += m;
      }
      if (all > 0 && !take(pass / all)) return null;
    }
    if (!ig.has("role") && hasRoles) {
      const r = roleMass(b);
      const all = sum(r);
      if (all > 0 && !take(sum(r.filter((_, i) => f.roles[i])) / all)) return null;
    }
    if (!ig.has("origin")) {
      const all = sum(b.o);
      if (all > 0 && !take(sum(b.o.filter((_, k) => f.origins[k])) / all)) return null;
    }
    return { share, partial, timePartial };
  }

  /**
   * The origin vector of a bin under the filters, leaving out some dimensions: the origin
   * selection applied, every other dimension as its passing share.
   * @returns {{o: number[], n: number, approx: boolean}}
   */
  function vector(b, f, ignore = null) {
    const ig = asSet(ignore);
    const zero = { o: zeros(), n: 0, approx: false };
    const rows = rowsOf(b);
    if (rows) {
      const o = zeros();
      for (const row of rows) if (row.o >= 0 && rowOk(row, b, f, ig)) o[row.o] += row.n;
      const n = sum(o);
      return n > 0 ? { o, n, approx: false } : zero;
    }
    const c = cut(b, f, new Set([...ig, "origin"]));
    if (!c) return zero;
    const on = (k) => ig.has("origin") || !!f.origins[k];
    const o = ORIGINS.map((_, k) => (on(k) ? (b.o[k] ?? 0) * c.share : 0));
    const n = sum(o);
    // The origin selection is one more partial cut when it keeps some of the bin's origins only.
    const partial = c.partial + (b.o.some((x, k) => x > 0 && on(k)) && b.o.some((x, k) => x > 0 && !on(k)) ? 1 : 0);
    return n > 0 ? { o, n, approx: c.timePartial || partial > 1 } : zero;
  }

  /**
   * Counts of one dimension's values in a bin under every other filter (a facet): the value's
   * marginal times the other dimensions' passing share. Exact while no other dimension cuts the
   * bin, or one does and the bin holds a single value of this dimension.
   * @param {"origin"|"role"|"providers"} dim
   * @param {number[]} values  the bin's marginal of that dimension
   * @returns {{v: number[], approx: boolean}|null}
   */
  function facet(b, f, dim, values) {
    const c = cut(b, f, asSet(dim));
    if (!c) return null;
    const several = values.filter((x) => x > 0).length > 1;
    return { v: values.map((x) => x * c.share), approx: c.timePartial || c.partial > 1 || (c.partial === 1 && several) };
  }

  /** Whether a counting row passes the filters, leaving out some dimensions. */
  function rowOk(row, b, f, ignore = null) {
    const ig = asSet(ignore);
    if (!placeOk(b.place, f)) return false;
    if (!ig.has("time") && !timeOk(row.y, f)) return false;
    if (!ig.has("providers") && !provTest(f, ig.has("provider"))(row.s)) return false;
    if (!ig.has("role") && hasRoles && !f.roles[row.r]) return false;
    if (!ig.has("origin") && !f.origins[row.o]) return false;
    return true;
  }
  /** Whether a record passes the filters, leaving out some dimensions. */
  const passes = (rec, b, f, ignore = null) => rowOk(rowOfRec(rec), b, f, ignore);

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
  /** The "Place only" part (placed, undated) as cells {place, slug, o, r, n} (meta.placeOnlyPlaces). */
  const placeOnlyCells = (meta.placeOnlyPlaces ?? []).flatMap((p) => (p.cells ?? []).map(([slug, o, r, n]) => ({ place: p.place, slug, o, r, n })));
  /** Whether a "Place only" cell passes the filters, leaving out some dimensions (it has no year). */
  function placeOnlyOk(c, f, ignore = null) {
    const ig = asSet(ignore);
    if (f.timeSet && !ig.has("time")) return false;
    if (!placeOk(c.place, f)) return false;
    if (!ig.has("providers") && !provTest(f, ig.has("provider"))(c.slug)) return false;
    if (!ig.has("origin") && !f.origins[c.o]) return false;
    return ig.has("role") || !hasRoles || !!f.roles[c.r];
  }

  /**
   * Everything the page shows for a filter state.
   * @param {any} state  from state.js
   */
  function compute(state) {
    const f = filterOf(state);
    const S = [];
    const C = [];
    let totalC = 0;
    for (const b of bins) {
      const v = vector(b, f);
      if (v.n > 0) S.push([b, v]);
      const w = vector(b, f, ["time", "provider"]);
      if (w.n > 0) {
        C.push(b);
        totalC += w.n;
      }
    }
    // Load what lets the page count exactly: the bins of the whole time axis when they are few
    // (band and composition); a view may ask for more through its own loading (the geographic
    // view's record level).
    // With cells every count is exact already; nothing is loaded for counting.
    const need = !hasCells && totalC <= POINT_MAX ? C.map((b) => b.id).filter((id) => !settled(id)) : [];
    const exactC = hasCells || (totalC <= POINT_MAX && C.every((b) => loaded(b.id)));

    // One entry per shown bin: counts by origin under the filters, exact where the bin file is
    // loaded, and its records then. Views aggregate these into their own units.
    const binVecs = [];
    let shown = 0;
    let approx = false;
    for (const [b, v] of S) {
      const recs = loaded(b.id) ? recordsUnder(b, f) : null;
      const rows = rowsOf(b);
      let o = v.o;
      let n = v.n;
      let ok = 0;
      let approxB = v.approx;
      if (rows) {
        o = zeros();
        n = 0;
        for (const row of rows) {
          if (row.o < 0 || !rowOk(row, b, f)) continue;
          o[row.o] += row.n;
          n += row.n;
          if (row.o === OI.agent && row.v) ok += row.n;
        }
        approxB = false;
      }
      if (n <= 0) continue;
      binVecs.push({ b, o, n, ok, approx: approxB, recs });
      shown += n;
      approx ||= approxB;
    }
    const shownIds = new Set(S.map(([b]) => b.id));
    const dim = bins.filter((b) => !shownIds.has(b.id));

    // Facet counts, each under every other filter; from records where loaded, else from the
    // marginals, with a flag per value where that is an estimate.
    const originCounts = zeros();
    const originApprox = ORIGINS.map(() => false);
    const roleCounts = roles.map(() => 0);
    const roleApprox = roles.map(() => false);
    const providerCounts = {};
    const providerApprox = {};
    const addP = (s, n, est = false) => {
      if (n <= 0) return;
      providerCounts[s] = (providerCounts[s] ?? 0) + n;
      if (est) providerApprox[s] = true;
    };
    for (const b of bins) {
      const rows = rowsOf(b);
      if (rows) {
        for (const row of rows) {
          if (row.o >= 0 && rowOk(row, b, f, "origin")) originCounts[row.o] += row.n;
          if (hasRoles && rowOk(row, b, f, "role")) roleCounts[row.r] += row.n;
          if (rowOk(row, b, f, "providers")) addP(row.s, row.n);
        }
        continue;
      }
      const fo = facet(b, f, "origin", ORIGINS.map((_, k) => b.o[k] ?? 0));
      fo?.v.forEach((x, k) => {
        originCounts[k] += x;
        if (x > 0 && fo.approx) originApprox[k] = true;
      });
      if (hasRoles) {
        const fr = facet(b, f, "role", roleMass(b));
        fr?.v.forEach((x, i) => {
          roleCounts[i] += x;
          if (x > 0 && fr.approx) roleApprox[i] = true;
        });
      }
      const ps = Object.entries(b.prov ?? {});
      const fp = facet(b, f, "providers", ps.map(([, x]) => massOf(x)));
      fp?.v.forEach((x, i) => addP(ps[i][0], x, fp.approx));
    }
    // Placed records without a year (Place only): exact cells, absent once a time range is set.
    for (const c of placeOnlyCells) {
      if (placeOnlyOk(c, f, "origin")) originCounts[c.o] += c.n;
      if (hasRoles && placeOnlyOk(c, f, "role")) roleCounts[c.r] += c.n;
      if (placeOnlyOk(c, f, "providers")) addP(c.slug, c.n);
    }

    // Records without place: they pass provider and time, and only while no filter narrows a
    // placed-only dimension.
    const provOn = provTest(f, false);
    const unplacedHist = new Array(NB).fill(0);
    let unplacedUndated = 0;
    let dateOnly = 0;
    let neither = 0;
    // What a placed-only filter hides of them: the count that comes back once it is lifted.
    let unplacedHidden = 0;
    if (f.placedOnly)
      for (const u of unplaced) {
        if (!provOn(u.slug)) continue;
        for (const [y, c] of u.years) if (timeOk(y, f)) unplacedHidden += c;
        if (!f.timeSet) unplacedHidden += u.undated;
      }
    else
      for (const u of unplaced) {
        for (const [y, c] of u.years) if (timeOk(y, f)) addP(u.slug, c);
        if (!f.timeSet) addP(u.slug, u.undated);
        if (!provOn(u.slug)) continue;
        for (const [y, c] of u.years) {
          unplacedHist[bucketOf(y)] += c;
          if (timeOk(y, f)) dateOnly += c;
        }
        unplacedUndated += u.undated;
        // Undated records fall out as soon as a time range is set.
        if (!f.timeSet) neither += u.undated;
      }

    // Time band: records on the map per bucket by origin, under every filter but time.
    const placedHist = Array.from({ length: NB }, zeros);
    let bandApprox = false;
    for (const b of C) {
      const rows = exactC ? rowsOf(b) : null;
      if (rows) {
        for (const row of rows) {
          if (row.o < 0 || !rowOk(row, b, f, "time") || !Number.isFinite(row.y)) continue;
          placedHist[bucketOf(row.y)][row.o] += row.n;
        }
      } else {
        const v = vector(b, f, "time");
        v.o.forEach((x, k) => (placedHist[bucketOf(b.y0)][k] += x));
        bandApprox ||= v.approx;
      }
    }
    let placeOnlyAll = 0;
    for (const c of placeOnlyCells) if (placeOnlyOk(c, f, "time")) placeOnlyAll += c.n;
    const placeOnly = f.timeSet ? 0 : placeOnlyAll;

    const specimenCount = providerCounts[NATURKUNDE_SLUG] ?? 0;
    for (const s of f.hidden) {
      delete providerCounts[s];
      delete providerApprox[s];
    }
    const total = shown + dateOnly + placeOnly + neither;
    const composition = { placeDate: shown, dateOnly, placeOnly, neither, total, approx };

    return {
      filter: f,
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
      specimenCount,
      unplacedHidden,
      band: { placed: placedHist, unplaced: unplacedHist, placedUndated: placeOnlyAll, unplacedUndated, approx: bandApprox },
      composition,
      matrix: matrixFor(f, C, exactC),
    };
  }

  /**
   * Provider × column counts of the chosen part, under every filter but provider and time
   * (the matrix marks those two). The combined undated scope applies all filters.
   * Default: the records without place, dated and undated.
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
        const rows = exactC ? rowsOf(b) : null;
        if (rows) {
          for (const row of rows) if (row.o >= 0 && rowOk(row, b, f, ["time", "provider"]) && Number.isFinite(row.y)) add(row.s, colOfBucket(bucketOf(row.y)), row.n);
        } else {
          const v = vector(b, f, ["time", "provider"]);
          const entries = Object.entries(b.prov ?? {}).filter(([s]) => !f.hidden.has(s));
          const tot = sum(entries.map(([, x]) => massOf(x))) || 1;
          for (const [s, x] of entries) add(s, colOfBucket(bucketOf(b.y0)), (massOf(x) / tot) * v.n);
        }
      }
    } else if (teil === "undatiert") {
      for (const c of placeOnlyCells) if (placeOnlyOk(c, f)) add(c.slug, UNDATED_COL, c.n);
      if (!f.timeSet && !f.placedOnly) {
        const providerOk = provTest(f);
        for (const u of unplaced) if (providerOk(u.slug)) add(u.slug, UNDATED_COL, u.undated);
      }
    } else if (teil === "ort") {
      // Placed but undated: only the undated column, by provider, and the list of their places,
      // under the same filters as the composition count.
      const byPlace = new Map();
      for (const c of placeOnlyCells) {
        if (!placeOnlyOk(c, f, ["time", "provider"])) continue;
        add(c.slug, UNDATED_COL, c.n);
        byPlace.set(c.place, (byPlace.get(c.place) ?? 0) + c.n);
      }
      const placeList = [...byPlace]
        .map(([place, n]) => ({ place, name: places[place]?.name ?? place, n }))
        .sort((a, b) => b.n - a.n || a.name.localeCompare(b.name, "en"));
      const listRows = [...rows.values()].filter((r) => r.total > 0).sort((a, b) => b.total - a.total);
      return { rows: listRows, max: Math.max(0, ...listRows.flatMap((r) => r.cells)), places: placeList };
    } else if (!f.placedOnly) {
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

  /** Records per place over all bins, unfiltered (search ranking, start sketches). */
  function placeTotals() {
    const t = new Map();
    for (const b of bins) t.set(b.place, (t.get(b.place) ?? 0) + b.n);
    return t;
  }

  /** Place, first and last year of a bin, or null. */
  function binSpan(id) {
    const b = binById.get(id);
    return b ? { place: b.place, y0: b.y0, y1: b.y1 } : null;
  }

  /** Whether the record files of these bins are all settled (nothing to wait for). */
  const ready = (ids) => ids.every(settled);

  /** Load and filter the requested detail files, returning any unavailable bin ids alongside the records. */
  async function records(ids, state, year = null, retry = false) {
    const requested = [...new Set(ids)].filter((id) => binById.has(id));
    const results = await Promise.all(requested.map((id) => load(id, retry)));
    const f = filterOf(state);
    return {
      records: requested.flatMap((id) => recordsUnder(binById.get(id), f, year)).sort((x, y) => (x.y ?? 0) - (y.y ?? 0)),
      failedIds: requested.filter((_, i) => results[i] === null),
      allFailed: requested.length > 0 && results.every((result) => result === null),
    };
  }

  /** A loaded record among these bins: {rec, place, y0} of its bin, or null. */
  function findRecord(ids, recId) {
    for (const id of ids) {
      const rec = recordsOf(id)?.find((r) => r.id === recId);
      if (rec) return { rec, place: binById.get(id).place, y0: binById.get(id).y0 };
    }
    return null;
  }

  return {
    meta,
    places,
    proposals,
    first,
    last,
    binYears,
    hasRoles,
    roles,
    compute,
    settled,
    ensure,
    ready,
    records,
    findRecord,
    binSpan,
    placeTotals,
    /** (place, decade start, count) of every bin, for the start page's cube sketch. */
    placeDecades: () => bins.map((b) => ({ place: b.place, y0: b.y0, n: b.n })),
    yearDomain,
  };
}
