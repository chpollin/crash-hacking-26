/** Exact object-type memberships from the optional, local per-object index. */
const EMPTY = { bins: new Map(), unplaced: [], placeOnlyCells: [] };
const EMPTY_FACET = { edm: [], source: [], missing: 0 };

export function objectTypeIndexPath(meta) {
  return typeof meta.objectTypes === "string" && /^object-types\/[a-f0-9]{64}\.json$/.test(meta.objectTypes)
    ? meta.objectTypes : null;
}

export function createObjectTypes(meta, binById, places) {
  const path = objectTypeIndexPath(meta);
  let status = path ? "idle" : "unavailable";
  let pending = null;
  let index = new Map();
  let selectedKey = null;
  let selectedScope = EMPTY;
  let facetCache = null;

  function decode(data) {
    if (data?.version !== 1 || !Array.isArray(data.rows) || data.rows.length !== meta.records) {
      throw new Error("Invalid object type index");
    }
    const entries = new Map();
    for (const raw of data.rows) {
      if (!Array.isArray(raw)) throw new Error("Invalid object type row");
      const [id, provider, y, bin, place, o, r, v, edm, source, proposal = null] = raw;
      const s = meta.providerOrder?.[provider];
      const dated = Number.isInteger(y);
      const placed = typeof place === "string" && Object.hasOwn(places, place);
      const sourceBin = binById.get(bin);
      if (typeof id !== "string" || id.length === 0 || entries.has(id)
        || !Number.isInteger(provider) || typeof s !== "string" || !(dated || y === null)
        || (v !== 0 && v !== 1) || (place !== null && !placed)
        || (edm !== null && typeof edm !== "string") || !Array.isArray(source) || source.some(term => typeof term !== "string")
        || (placed ? (!Number.isInteger(o) || !meta.originOrder?.[o] || !Number.isInteger(r) || !meta.roleOrder?.[r])
          : o !== null || r !== null)
        || (placed && dated ? sourceBin?.place !== place || y < sourceBin.y0 || y > sourceBin.y1 : bin !== null)) {
        throw new Error("Invalid object type row");
      }
      entries.set(id, { y, s, o, r, v, edm, source: new Set(source), n: 1, bin, place,
        proposal: typeof proposal === "string" && Object.hasOwn(places, proposal) ? proposal : null });
    }
    return entries;
  }

  function ensure({ retry = false } = {}) {
    if (pending) return pending;
    if (!path || status === "ready" || (status === "error" && !retry)) return null;
    status = "loading";
    pending = fetch(`data/${path}`)
      .then(response => {
        if (!response.ok) throw new Error("Object type index unavailable");
        return response.json();
      })
      .then(data => {
        index = decode(data);
        facetCache = null;
        status = "ready";
      })
      .catch(() => { status = "error"; })
      .finally(() => { pending = null; });
    return pending;
  }

  function match(row, criterion) {
    if (!criterion) return true;
    if (!row) return false;
    switch (criterion.kind) {
      case "edm": return row.edm === criterion.value;
      case "source": return row.source.has(criterion.value);
      case "missing": return row.source.size === 0;
      default: return false;
    }
  }

  function scope(criterion) {
    if (!criterion) return null;
    if (status !== "ready") return EMPTY;
    const key = JSON.stringify([criterion.kind, criterion.value]);
    if (key === selectedKey) return selectedScope;
    const bins = new Map();
    const unplacedBy = new Map();
    const placeOnlyCells = [];
    for (const row of index.values()) {
      if (!match(row, criterion)) continue;
      const { bin, place, s: slug, y, o, r } = row;
      if (bin) {
        if (!bins.has(bin)) bins.set(bin, []);
        bins.get(bin).push(row);
      } else if (place) {
        placeOnlyCells.push({ slug, place, o, r, n: 1 });
      } else {
        if (!unplacedBy.has(slug)) unplacedBy.set(slug, { slug, years: new Map(), undated: 0 });
        const unplaced = unplacedBy.get(slug);
        if (y === null) unplaced.undated++;
        else unplaced.years.set(y, (unplaced.years.get(y) ?? 0) + 1);
      }
    }
    const unplaced = [...unplacedBy.values()].map(row => ({ ...row, years: [...row.years] }));
    selectedKey = key;
    selectedScope = { bins, unplaced, placeOnlyCells };
    return selectedScope;
  }

  function facet(passes, keyOf) {
    if (!passes || status !== "ready") return { status, ...EMPTY_FACET };
    const key = keyOf?.();
    if (facetCache && facetCache.key === key) return facetCache.value;
    const edm = new Map();
    const source = new Map();
    let missing = 0;
    const increment = (counts, value) => counts.set(value, (counts.get(value) ?? 0) + 1);
    for (const row of index.values()) {
      if (!passes(row)) continue;
      if (row.edm !== null) increment(edm, row.edm);
      for (const term of row.source) increment(source, term);
      if (!row.source.size) missing++;
    }
    const values = counts => [...counts].map(([value, n]) => ({ value, n }))
      .sort((a, b) => b.n - a.n || a.value.localeCompare(b.value, "en"));
    const value = { status, edm: values(edm), source: values(source), missing };
    if (key !== undefined) facetCache = { key, value };
    return value;
  }

  return { ensure, scope, facet, matches: (id, criterion) => match(index.get(id), criterion) };
}
