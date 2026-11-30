/** Optional detail packs contain full copies of known standalone bin files. */

const MIN_SELECTION = 8;
const MAX_MEMBERS = 24;
const PACK_ID = /^[a-f0-9]{24}$/;
const MANIFEST = /^index-[a-f0-9]{24}\.json$/;
const ROOT = "data/detail-packs";

async function jsonAt(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Detail pack request failed: ${response.status}`);
  return response.json();
}

function manifestEntries(rows, bins) {
  if (!Array.isArray(rows)) return [];
  const usedIds = new Set();
  const usedBins = new Set();
  for (const row of rows) {
    if (!Array.isArray(row) || row.length !== 2) return [];
    const [key, members] = row;
    if (typeof key !== "string" || !PACK_ID.test(key) || usedIds.has(key)) return [];
    if (!Array.isArray(members) || members.length < 2 || members.length > MAX_MEMBERS) return [];
    for (const id of members) {
      if (!bins.has(id) || usedBins.has(id)) return [];
      usedBins.add(id);
    }
    usedIds.add(key);
  }
  return rows;
}

function unpack(body, members, bins) {
  const entries = body?.bins;
  if (!Array.isArray(entries) || entries.length !== members.length) return null;
  const records = new Map();
  const ids = new Set();
  for (const [index, id] of members.entries()) {
    const entry = entries[index];
    const bin = bins.get(id);
    if (entry?.bin !== id || !Array.isArray(entry.records) || entry.records.length !== bin.n) return null;
    for (const record of entry.records) {
      if (typeof record?.id !== "string" || !record.id || ids.has(record.id)) return null;
      if (!Number.isInteger(record.y) || record.y < bin.y0 || record.y > bin.y1) return null;
      if (record.placement?.place !== bin.place) return null;
      ids.add(record.id);
    }
    records.set(id, entry.records);
  }
  return records;
}

/**
 * @param {unknown} file Optional content-addressed manifest basename from bins.json.
 * @param {Map<string, {n: number, y0: number, y1: number, place: string}>} bins Current bin index.
 */
export function createDetailPacks(file, bins) {
  if (typeof file !== "string" || !MANIFEST.test(file)) return null;
  let manifest;
  return {
    async forSelection(ids) {
      if (ids.length < MIN_SELECTION) return [];
      const wanted = new Set(ids);
      manifest ??= jsonAt(`${ROOT}/${file}`).then(rows => manifestEntries(rows, bins)).catch(() => []);
      return (await manifest).filter(([, members]) => members.every(id => wanted.has(id)));
    },
    async load([key, members]) {
      try {
        return unpack(await jsonAt(`${ROOT}/${key}.json`), members, bins);
      } catch {
        return null;
      }
    },
  };
}
