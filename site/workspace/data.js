import { createSelectionIndex } from "./selection.js";
import { workspaceDataUrl } from "./data-url.js";
import { withArchivedPlace } from "./rome-evidence.js";

async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const error = new Error(`Could not load ${url} (HTTP ${response.status})`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

export async function loadCatalog() {
  const catalog = await fetchJSON(workspaceDataUrl("workspace.json"), { cache: "no-cache" });
  if (catalog?.schemaVersion !== 1 || !catalog.buildVersion || !Array.isArray(catalog.collections)
      || !Array.isArray(catalog.fields) || !Array.isArray(catalog.types) || !catalog.ids) {
    throw new Error("Unsupported collection catalogue");
  }
  return catalog;
}

async function mapLimited(items, task) {
  const results = new Array(items.length);
  let next = 0;
  async function worker() {
    while (next < items.length) {
      const i = next++;
      results[i] = await task(items[i]);
    }
  }
  await Promise.all(Array.from({ length: Math.min(items.length, 5) }, worker));
  return results;
}

/** Reuse in-flight reads. Keep only a bounded number of decoded shards after use. */
export function createRepository(catalog) {
  const collections = new Map(catalog.collections.map(row => [row.id, row]));
  const pending = new Map();
  const cache = new Map();
  const revalidate = new Set();
  let latestIndex;

  function read(path) {
    if (typeof path !== "string" || !/^[a-zA-Z0-9._/-]+\.json$/.test(path)
        || path.startsWith("/") || path.split("/").includes("..")) {
      throw new Error("Invalid collection data path");
    }
    if (cache.has(path)) {
      const result = cache.get(path);
      cache.delete(path);
      cache.set(path, result);
      return result;
    }
    if (!pending.has(path)) {
      const options = revalidate.has(path) ? { cache: "no-cache" } : undefined;
      pending.set(path, fetchJSON(workspaceDataUrl(path), options).then(body => {
        if (body?.buildVersion !== catalog.buildVersion) throw new Error("Collection data version mismatch");
        revalidate.delete(path);
        cache.set(path, body);
        if (cache.size > 48) cache.delete(cache.keys().next().value);
        return body;
      }).finally(() => pending.delete(path)));
    }
    return pending.get(path);
  }

  function collection(id) {
    const row = collections.get(id);
    if (!row) throw new Error("Unknown collection");
    return row;
  }
  function decodeIndex(shard, collectionId) {
    let objects = shard.objects;
    if (shard.encoding === "tuple-v1") {
      if (shard.collectionId !== collectionId || !Array.isArray(objects)) throw new Error("Invalid collection shard");
      objects = objects.map(row => {
        if (!Array.isArray(row) || row.length !== 10) throw new Error("Invalid object tuple");
        const [id, title, sortTitle, types, fields, resolvedFields, time, places, people, detail] = row;
        return { id, collectionId, title, sortTitle, types, fields, resolvedFields, time, places, people, detail };
      });
      shard.objects = objects;
      delete shard.encoding;
    } else if (shard.encoding) {
      throw new Error("Unsupported collection encoding");
    }
    if (!Array.isArray(objects) || objects.some(row => !row.id || row.collectionId !== collectionId)) {
      throw new Error("Invalid collection index");
    }
    // Keep the shard's array identity so an incomplete index can be revalidated.
    for (let i = 0; i < objects.length; i++) objects[i] = withArchivedPlace(objects[i]);
    return objects;
  }
  async function indexRows({ collectionId, path }) {
    const shard = await read(path);
    try {
      return decodeIndex(shard, collectionId);
    } catch (error) {
      cache.delete(path);
      throw error;
    }
  }
  async function assembleIndex(selected) {
    const chunks = selected.flatMap(row => row.index.map(path => ({ collectionId: row.id, path })));
    const rows = await mapLimited(chunks, indexRows);
    const index = createSelectionIndex(rows.flat());
    const incomplete = new Set(selected
      .filter(row => (index.collections.get(row.id)?.size ?? 0) !== row.count)
      .map(row => row.id));
    if (incomplete.size) {
      // The catalogue has collection totals, so the exact incomplete shard is unknown.
      chunks.forEach(({ collectionId, path }, i) => {
        if (!incomplete.has(collectionId)) return;
        const cached = cache.get(path);
        if (cached && cached.objects !== rows[i]) return;
        cache.delete(path);
        revalidate.add(path);
      });
      throw new Error("Incomplete collection index");
    }
    return index;
  }
  function loadIndex(ids) {
    const selected = [...new Set(ids)].sort();
    const key = JSON.stringify(selected);
    if (latestIndex?.key !== key) {
      const promise = assembleIndex(selected.map(collection)).catch(error => {
        if (latestIndex?.promise === promise) latestIndex = undefined;
        throw error;
      });
      latestIndex = { key, promise };
    }
    return latestIndex.promise;
  }
  async function loadDetail(object) {
    const part = collection(object.collectionId).details[object.detail];
    const record = (await read(part)).objects?.[object.id];
    if (!record || record.id !== object.id) {
      cache.delete(part);
      throw new Error("Object details unavailable");
    }
    return withArchivedPlace(record);
  }
  async function lookup(ids) {
    const wanted = [...new Set(ids)];
    const buckets = new Map();
    for (const id of wanted) {
      const prefix = /^[0-9a-f]{2}/i.test(id) ? id.slice(0, 2).toLowerCase() : "_";
      const path = catalog.ids[prefix];
      if (!path) continue;
      if (!buckets.has(path)) buckets.set(path, []);
      buckets.get(path).push(id);
    }
    const chunks = new Map();
    await mapLimited([...buckets], async ([path, group]) => {
      const directory = (await read(path)).objects;
      if (!directory || Array.isArray(directory)) throw new Error("Invalid object directory");
      for (const id of group) {
        if (!Object.hasOwn(directory, id)) continue;
        const [collectionId, offset] = directory[id];
        const part = collection(collectionId).index[offset];
        if (!part) throw new Error("Invalid object directory entry");
        if (!chunks.has(part)) chunks.set(part, { path: part, collectionId, ids: new Set() });
        chunks.get(part).ids.add(id);
      }
    });
    const records = new Map();
    await mapLimited([...chunks.values()], async chunk => {
      let found = 0;
      for (const object of await indexRows(chunk)) {
        if (chunk.ids.has(object.id)) {
          found++;
          records.set(object.id, object);
        }
      }
      if (found !== chunk.ids.size) throw new Error("Object index and directory disagree");
    });
    return wanted.filter(id => records.has(id)).map(id => records.get(id));
  }
  return {
    loadIndex, loadDetail, lookup, loadCandidates: id => read(collection(id).candidates),
    loadLedger: () => read(catalog.ledger),
  };
}
