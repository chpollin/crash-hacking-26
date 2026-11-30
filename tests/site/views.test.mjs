import assert from "node:assert/strict";
import { test } from "node:test";
import { geoMarks } from "../../site/geo/units.js";
import { createModel } from "../../site/shared/model.js";
import { configureOrigins, readState, rolesOf } from "../../site/shared/state.js";
import { colYears } from "../../site/shared/timescale.js";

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
    return readState(data, { roles, years: model.yearDomain(), views: ["karte", "wuerfel", "ohne-ort"] });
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

test("Without place separates providers and their dated and undated cells", () => {
  const model = createModel(data, roles);
  const state = stateOf("?view=without-place", model);
  const rows = model.compute(state).matrix.rows.map(({ slug, total, cells }) => [
    slug, total, cells.flatMap((count, column) => count ? [[colYears(column), count]] : []),
  ]);
  assert.deepEqual(rows, [
    ["museum", 5, [[[1850, 1859], 2], [null, 3]]],
    ["archive", 1, [[[1860, 1869], 1]]],
  ]);
});
