import assert from "node:assert/strict";
import { test } from "node:test";
import { geoMarks } from "../../site/geo/units.js";
import { selectedBins } from "../../site/shared/place-selection.js";
import { createModel } from "../../site/shared/model.js";
import { configureOrigins, readState, rolesOf } from "../../site/shared/state.js";

const data = {
  meta: {
    years: [1852, 1863],
    originOrder: ["institution", "authority", "llm-agent", "rule-link", "rule-text"],
    roleOrder: ["depicted", "creation", "current", "unassigned", "publication"],
    providerOrder: ["museum", "archive"],
    providers: { museum: { name: "Museum" }, archive: { name: "Archive" } },
    unplacedBy: {
      museum: { n: 5, years: { 1852: 2 } },
      archive: { n: 1, years: { 1863: 1 } },
    },
  },
  places: {
    austria: { lon: 14.2, lat: 47.5, granularity: "country" },
    graz: { lon: 15.44, lat: 47.07, granularity: "settlement", within: ["austria"] },
    geidorf: { lon: 15.43, lat: 47.08, granularity: "district", within: ["graz", "austria"] },
  },
  bins: [
    { id: "geidorf-1850", place: "geidorf", y0: 1850, y1: 1859, n: 1, cells: [[1, 0, 0, 1852, 0, 1]] },
    { id: "graz-1860", place: "graz", y0: 1860, y1: 1869, n: 1, cells: [[3, 0, 1, 1863, 0, 1]] },
  ],
};

configureOrigins(data.meta);
const roles = rolesOf(data.meta);

function stateOf(search, model) {
  globalThis.location = { search };
  try {
    return readState(data, { roles, years: model.yearDomain(), views: ["karte", "wuerfel", "explore"] });
  } finally {
    delete globalThis.location;
  }
}

test("geographic marks aggregate by place and decade, then expose the filtered record", async ({ mock }) => {
  const model = createModel(data, roles);
  const home = stateOf("?view=map", model);
  const marks = geoMarks(model, home, model.compute(home));
  assert.deepEqual(marks.units.map(({ key, n, o }) => [key, n, o]), [["austria", 2, [0, 1, 0, 1, 0]]]);
  assert.deepEqual(marks.cells.map(({ key, n }) => [key, n]), [["austria@1850", 1], ["austria@1860", 1]]);
  for (const cell of marks.cells) {
    const state = stateOf(`?view=cube&open=${cell.unitKey}&decade=${cell.y0}`, model);
    assert.deepEqual(selectedBins(model, state.openPlace, state, model.compute(state)), cell.bins);
  }

  const selected = stateOf("?view=map&place=graz&provider=museum&window=15.35,47,15.55,47.12", model);
  const cold = geoMarks(model, selected, model.compute(selected));
  assert.deepEqual(cold.need, ["geidorf-1850"]);
  mock.method(globalThis, "fetch", async (url) => {
    assert.equal(url, "data/bins/geidorf-1850.json");
    return { ok: true, json: async () => ({ records: [{
      id: "drawing", y: 1852, provider: "museum", placement: { originKey: "authority", predicate: "depictedPlace" },
    }] }) };
  });
  await model.ensure(cold.need);
  const warm = geoMarks(model, selected, model.compute(selected));
  assert.equal(warm.recordLevel, true);
  assert.deepEqual(warm.records.map(({ key, own, year }) => [key, own, year]), [["rec:drawing", "geidorf", 1852]]);
});

test("Explore groups disjoint scoped records by collection, decade and place before fetching detail", ({ mock }) => {
  const source = structuredClone(data);
  source.meta.unplacedBy.museum = { n: 9, years: { 1852: 2 }, placeOnly: 4 };
  source.meta.placeOnlyPlaces = [{ place: "graz", cells: [["museum", 1, 0, 4]] }];
  const model = createModel(source, roles);
  const fetch = mock.method(globalThis, "fetch", () => assert.fail("Building groups must not request record shards"));
  function groups(query = "") {
    const state = stateOf(`?view=explore${query}`, model);
    const groups = model.explore(model.compute(state));
    return groups.map((collection) => {
      assert.equal(collection.n, collection.children.reduce((total, period) => total + period.n, 0));
      const periods = collection.children.map((period) => {
        assert.equal(period.n, period.children.reduce((total, place) => total + place.n, 0));
        return [period.key, period.children.map((place) => [place.key, place.n])];
      });
      return [collection.key, periods];
    });
  }
  assert.deepEqual(groups("&part=without-place"), [
    ["museum", [[1850, [["unplaced", 2]]], ["undated", [["unplaced", 3]]]]],
    ["archive", [[1860, [["unplaced", 1]]]]],
  ]);
  assert.deepEqual(groups("&part=undated"), [["museum", [["undated", [["graz", 4], ["unplaced", 3]]]]]]);
  assert.deepEqual(groups("&part=undated&place=graz"), [["museum", [["undated", [["graz", 4]]]]]]);
  for (const filter of ["provider=archive", "from=1852", "origin=t"]) assert.deepEqual(groups(`&part=undated&${filter}`), []);
  assert.deepEqual(groups("&part=place-only"), [["museum", [["undated", [["graz", 4]]]]]]);
  assert.deepEqual(groups("&part=neither"), [["museum", [["undated", [["unplaced", 3]]]]]]);
  assert.deepEqual(groups("&part=date-only"), [
    ["museum", [[1850, [["unplaced", 2]]]]], ["archive", [[1860, [["unplaced", 1]]]]],
  ]);
  assert.deepEqual(groups("&part=map&provider=museum"), [["museum", [[1850, [["geidorf", 1]]]]]]);
  assert.equal(fetch.mock.callCount(), 0);
});

test("record detail distinguishes missing shards from empty results and retries only failures", async ({ mock }) => {
  const model = createModel(data, roles);
  const state = stateOf("?view=map", model);
  const graz = "graz-1860";
  const geidorf = "geidorf-1850";
  const archiveRecord = { id: "letter", y: 1863, provider: "archive", placement: { originKey: "rule-link", predicate: "depictedPlace" } };
  const museumRecord = { id: "drawing", y: 1852, provider: "museum", placement: { originKey: "authority", predicate: "depictedPlace" } };
  const requests = [];
  let recovered = false;
  mock.method(globalThis, "fetch", async (url) => {
    requests.push(url);
    if (url.endsWith(`${graz}.json`)) return { ok: true, json: async () => ({ records: [archiveRecord] }) };
    if (!recovered) {
      if (requests.length === 1) return { ok: false, status: 404 };
      return { ok: true, json: async () => ({ error: "Invalid record payload" }) };
    }
    return { ok: true, json: async () => ({ records: [museumRecord] }) };
  });

  assert.deepEqual(await model.records([geidorf], state), { records: [], failedIds: [geidorf], allFailed: true });
  assert.equal(model.compute(state).shown, 2);
  assert.deepEqual(await model.records([graz, geidorf], state), { records: [archiveRecord], failedIds: [geidorf], allFailed: false });
  assert.deepEqual(await model.records([graz, geidorf], state, 1852), { records: [], failedIds: [geidorf], allFailed: false });
  assert.deepEqual(await model.records([graz], state, 1852), { records: [], failedIds: [], allFailed: false });
  assert.equal(requests.length, 3);

  recovered = true;
  const retries = await Promise.all([model.records([graz, geidorf], state, null, true), model.records([graz, geidorf], state, null, true)]);
  for (const result of retries) assert.deepEqual(result, { records: [museumRecord, archiveRecord], failedIds: [], allFailed: false });
  assert.equal(requests.length, 4);
});
