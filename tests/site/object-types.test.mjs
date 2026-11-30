import assert from "node:assert/strict";
import { test } from "node:test";
import { createModel } from "../../site/shared/model.js";
import { createObjectTypes } from "../../site/shared/object-types.js";
import { configureOrigins, rolesOf } from "../../site/shared/state.js";
import { geoMarks } from "../../site/geo/units.js";

const path = `object-types/${"a".repeat(64)}.json`;
const auxiliary = `explore-records/${"b".repeat(64)}.json`;
const city = { name: "City", lon: 10, lat: 48, granularity: "settlement" };
const data = {
  meta: {
    records: 6, years: [1300, 1901], objectTypes: path, originOrder: ["authority"],
    providerOrder: ["museum", "library"], roleOrder: ["unassigned"], providers: { museum: {}, library: {} },
    exploreRecords: { museum: auxiliary },
    placeOnlyPlaces: [{ place: "city", cells: [["museum", 0, 0, 1]] }],
    unplacedBy: { museum: { n: 2, years: {}, placeOnly: 1 }, library: { n: 1, years: { 1901: 1 } } },
  },
  places: { city, proposal: { ...city, lon: 10.1 } },
  bins: [{
    id: "city-1900", place: "city", y0: 1900, y1: 1909, n: 2, o: [2], r: [2],
    cells: [[0, 0, 0, 1901, 0, 2]],
  }, {
    id: "city-1300", place: "city", y0: 1300, y1: 1309, n: 1, o: [1], r: [1],
    cells: [[0, 0, 0, 1300, 0, 1]],
  }],
};
const index = { version: 1, rows: [
  ["a", 0, 1901, "city-1900", "city", 0, 0, 0, "IMAGE", ["Photo", "Album", "Photo"], "proposal"],
  ["b", 0, 1901, "city-1900", "city", 0, 0, 0, "IMAGE", ["photo"], null],
  ["c", 0, null, null, "city", 0, 0, 0, "IMAGE", ["Photo"], null],
  ["d", 1, 1901, null, null, null, null, 0, "TEXT", ["Photo"], null],
  ["e", 0, null, null, null, null, null, 0, "TEXT", [], null],
  ["f", 0, 1300, "city-1300", "city", 0, 0, 0, "IMAGE", ["Photo"], null],
] };
const state = { origins: [true], roles: [true], roleDefault: [true], from: null, to: null,
  view: "karte", window: [9, 47, 11, 49], place: null, providers: null, naturkunde: true };
const photo = { kind: "source", value: "Photo" };
const placement = { origin: "authority", linkOrigin: "authority", predicate: "unassigned", place: "city" };

test("the same exact object ids drive type counts, component facets, geographic marks and detail requests", async t => {
  configureOrigins(data.meta);
  const models = createModel(data, rolesOf(data.meta));
  let requests = 0;
  t.mock.method(globalThis, "fetch", async url => {
    requests++;
    const files = {
      [`data/${path}`]: index,
      "data/bins/city-1900.json": { records: ["a", "b"].map(id => ({ id, y: 1901, provider: "museum", placement })) },
      [`data/${auxiliary}`]: { records: [{ id: "c", y: null, placement }, { id: "e", y: null }] },
    };
    return { ok: Object.hasOwn(files, url), json: async () => files[url] };
  });
  assert.equal(models.compute(state).composition.total, 6);
  assert.equal(requests, 0);
  const selected = { ...state, objectType: photo };
  assert.equal(models.compute(selected).composition.total, 0);
  const loading = models.ensureObjectTypes();
  assert.equal(models.ensureObjectTypes(), loading);
  await loading;
  assert.equal(requests, 1);

  const view = models.compute(selected);
  assert.deepEqual(view.composition, { placeDate: 2, dateOnly: 1, placeOnly: 1, neither: 0, total: 4, approx: false });
  assert.deepEqual(view.providerCounts, { museum: 3, library: 1 });
  assert.deepEqual(view.originCounts, [3]);
  assert.deepEqual(view.roleCounts, [3]);
  assert.equal(view.band.placed.flat().reduce((sum, n) => sum + n, 0), 2);
  assert.equal(view.band.unplaced.reduce((sum, n) => sum + n, 0), 1);
  assert.equal(view.objectTypes.source.find(({ value }) => value === "Photo").n, 4);
  assert.equal(view.objectTypes.missing, 1);
  assert.deepEqual(view.typeProposals, [{ place: "proposal", y: 1901, n: 1 }]);
  assert.equal(models.explore(view).reduce((sum, group) => sum + group.n, 0), 4);
  assert.equal(geoMarks(models, selected, view).mapUnits.reduce((sum, group) => sum + group.n, 0), 2);
  assert.equal(models.compute({ ...selected, view: "wuerfel" }).composition.total, 3);
  assert.deepEqual((await models.records(["city-1900"], selected)).records.map(row => row.id), ["a"]);
  assert.equal(models.findRecord(["city-1900"], "b", photo), null);
  assert.ok(models.findRecord(["city-1900"], "b"));
  const scope = { ...selected, exploreCollection: "museum", exploreDecade: "undated" };
  assert.deepEqual((await models.exploreRecords({ ...scope, explorePlace: "city" })).records.map(row => row.id), ["c"]);
  assert.equal((await models.exploreRecords({ ...scope, explorePlace: "unplaced" })).records.length, 0);
  assert.equal(models.compute({ ...state, objectType: { kind: "source", value: "photo" } }).composition.total, 1);
  assert.equal(models.compute({ ...state, objectType: { kind: "edm", value: "TEXT" } }).composition.total, 2);
  assert.equal(models.compute({ ...state, objectType: { kind: "missing", value: null } }).composition.total, 1);
  assert.equal(models.compute({ ...selected, from: 1800, to: 2000 }).composition.total, 2);
});

test("an invalid type index fails closed and can be explicitly retried", async t => {
  const objectTypes = createObjectTypes(data.meta, new Map(data.bins.map(bin => [bin.id, bin])), data.places);
  let malformed = true;
  t.mock.method(globalThis, "fetch", async () => ({ ok: true, json: async () =>
    malformed ? { version: 1, rows: [...index.rows.slice(1), index.rows[1]] } : index }));
  await objectTypes.ensure();
  assert.equal(objectTypes.facet().status, "error");
  assert.equal(objectTypes.matches("a", photo), false);
  assert.equal(objectTypes.ensure(), null);
  malformed = false;
  await objectTypes.ensure({ retry: true });
  assert.equal(objectTypes.facet().status, "ready");
  assert.equal(objectTypes.matches("a", photo), true);
});
test("the loaded facet reuses equivalent filters and recomputes when eligibility changes", async t => {
  configureOrigins(data.meta);
  const model = createModel(data, rolesOf(data.meta));
  t.mock.method(globalThis, "fetch", async () => ({ ok: true, json: async () => index }));
  const pending = model.compute(state).objectTypes;
  await model.ensureObjectTypes();
  const first = model.compute(state).objectTypes;
  assert.equal(pending.status, "idle");
  assert.equal(first.status, "ready");
  assert.equal(first.source.find(({ value }) => value === "Photo").n, 4);
  assert.equal(model.compute({ ...state, window: [1, 45, 9, 47], objectType: photo,
    view: "explore", exploreCollection: "library", openDecade: 1900 }).objectTypes, first);

  const providers = new Set(["museum", "library"]);
  const withProviders = model.compute({ ...state, providers }).objectTypes;
  assert.equal(model.compute({ ...state, providers: new Set([...providers].reverse()) }).objectTypes, withProviders);
  assert.notEqual(model.compute({ ...state, providers: new Set(["library"]) }).objectTypes, withProviders);
  assert.equal(model.compute({ ...state, providers: new Set(["library"]) }).objectTypes.source[0].value, "Photo");

  const cube = model.compute({ ...state, view: "wuerfel" }).objectTypes;
  assert.equal(cube.source.find(({ value }) => value === "Photo").n, 3);
  assert.equal(cube.missing, 1);
  assert.equal(model.compute({ ...state, view: "wuerfel", window: [2, 45, 10, 47] }).objectTypes, cube);
  const explicit = model.compute({ ...state, view: "wuerfel", from: 1400 }).objectTypes;
  assert.notEqual(explicit, cube);
  assert.equal(explicit.missing, 0);
  assert.equal(explicit.source.find(({ value }) => value === "Photo").n, 2);
  assert.deepEqual(model.compute({ ...state, view: "wuerfel", year: 1300 }).objectTypes, first);
  assert.deepEqual(model.compute({ ...state, view: "wuerfel", cubeAllYears: true }).objectTypes, first);
  assert.equal(model.compute({ ...state, place: "city" }).objectTypes.missing, 0);
  assert.equal(model.compute({ ...state, roles: [false] }).objectTypes.source.length, 0);
  assert.equal(model.compute({ ...state, origins: [false] }).objectTypes.source.length, 0);

  const undated = model.compute({ ...state, view: "explore", teil: "undatiert" }).objectTypes;
  assert.deepEqual(undated.source, [{ value: "Photo", n: 1 }]);
  assert.equal(undated.missing, 1);
  assert.equal(model.compute({ ...state, view: "explore", teil: "undatiert", objectType: photo }).objectTypes, undated);
  const unplaced = model.compute({ ...state, view: "explore", teil: "unplaced" }).objectTypes;
  assert.notEqual(unplaced, undated);
  assert.deepEqual(unplaced.edm, [{ value: "TEXT", n: 2 }]);
});
