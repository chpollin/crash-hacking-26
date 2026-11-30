import assert from "node:assert/strict";
import { test } from "node:test";
import { createModel } from "../../site/shared/model.js";
import { configureOrigins, readState, rolesOf } from "../../site/shared/state.js";

const key = "a".repeat(24);
const indexName = `index-${"f".repeat(24)}.json`;
const manifest = `data/detail-packs/${indexName}`;
const pack = `data/detail-packs/${key}.json`;
const shard = id => `data/bins/${id}.json`;
const ids = Array.from({ length: 8 }, (_, i) => `city-${i}`);
const rows = new Map(ids.map((id, i) => [id, {
  bin: id,
  records: [{
    id: `record-${i}`, y: 1900 + i, title: `Source title ${i}`, provider: "archive",
    placement: { originKey: "authority", predicate: "place", place: "city" },
  }],
}]));
const response = value => ({ ok: true, json: async () => value });

function setup(detailPacks = indexName, extra = []) {
  const data = {
    meta: {
      detailPacks, years: [1900, 1909], originOrder: ["authority"],
      roleOrder: ["unassigned"], providerOrder: ["archive"], providers: { archive: {} },
    },
    places: { city: { granularity: "settlement" } },
    bins: [...ids, ...extra].map((id, i) => ({ id, n: 1, place: "city", y0: 1900, y1: 1909, cells: [[0, 0, 0, 1900 + i, 0, 1]] })),
  };
  configureOrigins(data.meta);
  const roles = rolesOf(data.meta);
  const model = createModel(data, roles);
  globalThis.location = { search: "?view=map" };
  try {
    return { model, state: readState(data, { roles, years: model.yearDomain(), views: ["karte"] }) };
  } finally {
    delete globalThis.location;
  }
}

test("a full detail pack shares its requests across simultaneous group and single-bin navigation", async ({ mock }) => {
  const { model, state } = setup();
  const requests = [];
  let releasePack;
  const reply = new Promise(resolve => { releasePack = resolve; });
  let signalPack;
  const started = new Promise(resolve => { signalPack = resolve; });
  mock.method(globalThis, "fetch", async url => {
    requests.push(url);
    if (url === manifest) return response([[key, ids]]);
    assert.equal(url, pack);
    signalPack();
    return reply;
  });
  const one = model.records(ids, state);
  await started;
  const two = model.records([ids[0]], state);
  const three = model.records(ids.slice().reverse(), state);
  releasePack(response({ bins: ids.map(id => rows.get(id)) }));
  const [first, single, last] = await Promise.all([one, two, three]);
  assert.deepEqual(first, { records: [...rows.values()].flatMap(row => row.records), failedIds: [], allFailed: false });
  assert.deepEqual(single.records, rows.get(ids[0]).records);
  assert.deepEqual(last, first);
  assert.deepEqual(requests, [manifest, pack]);
});

test("a malformed pack falls back to individual shards and retry only loads the missing shard", async ({ mock }) => {
  const { model, state } = setup();
  const requests = [];
  let recovered = false;
  mock.method(globalThis, "fetch", async url => {
    requests.push(url);
    if (url === manifest) return response([[key, ids]]);
    if (url === pack) {
      const bins = ids.map(id => rows.get(id));
      const record = bins[0].records[0];
      bins[0] = { ...bins[0], records: [{ ...record, placement: { ...record.placement, place: "other" } }] };
      return response({ bins });
    }
    const id = ids.find(id => shard(id) === url);
    if (id === ids[0] && !recovered) return { ok: false, status: 503 };
    return response(rows.get(id));
  });
  const partial = await model.records(ids, state);
  assert.deepEqual(partial.failedIds, [ids[0]]);
  assert.equal(partial.records.length, ids.length - 1);
  assert.equal(partial.allFailed, false);
  recovered = true;
  const offset = requests.length;
  assert.equal((await model.records(ids, state, null, true)).records.length, ids.length);
  assert.deepEqual(requests.slice(offset), [shard(ids[0])]);
});

test("small and legacy selections load directly without the optional manifest", async ({ mock }) => {
  const current = setup();
  const legacy = setup(0);
  const requests = [];
  mock.method(globalThis, "fetch", async url => {
    requests.push(url);
    const id = ids.find(id => shard(id) === url);
    assert.ok(id);
    return response(rows.get(id));
  });
  assert.equal((await current.model.records([ids[0]], current.state)).records.length, 1);
  assert.equal((await legacy.model.records(ids, legacy.state)).records.length, ids.length);
  assert.deepEqual(requests, [shard(ids[0]), ...ids.map(shard)]);
});

test("a stale index URL or a pack with a nonselected bin leaves all requested shards on the loose path", async ({ mock }) => {
  const staleName = `index-${"e".repeat(24)}.json`;
  const stale = setup(staleName);
  const partial = setup(indexName, ["extra"]);
  const requests = [];
  mock.method(globalThis, "fetch", async url => {
    requests.push(url);
    if (url.endsWith(staleName)) return { ok: false, status: 404 };
    if (url === manifest) return response([[key, [...ids, "extra"]]]);
    const id = ids.find(id => shard(id) === url);
    assert.ok(id);
    return response(rows.get(id));
  });
  assert.equal((await stale.model.records(ids, stale.state)).records.length, ids.length);
  assert.equal((await partial.model.records(ids, partial.state)).records.length, ids.length);
  assert.deepEqual(requests, [`data/detail-packs/${staleName}`, ...ids.map(shard), manifest, ...ids.map(shard)]);
});
