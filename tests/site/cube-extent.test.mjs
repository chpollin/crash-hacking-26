import assert from "node:assert/strict";
import { test } from "node:test";
import { fitMapWindow, zoomWindow } from "../../site/geo/projection.js";
import { createModel } from "../../site/shared/model.js";
import { configureOrigins, HOME_WINDOW } from "../../site/shared/state.js";

const data = {
  places: { city: { lon: 16, lat: 48, name: "City", granularity: "settlement" } },
  meta: {
    years: [1200, 1500],
    originOrder: ["authority"],
    providerOrder: ["museum"],
    providers: { museum: {} },
    unplacedBy: { museum: { n: 4, years: { 1200: 1, 1400: 1 }, placeOnly: 1 } },
    placeOnlyPlaces: [{ place: "city", cells: [["museum", 0, 0, 1]] }],
  },
  bins: [1200, 1400, 1500].map(year => ({
    id: `city-${year}`, place: "city", y0: year, y1: year + 9, n: 1,
    o: [1], prov: { museum: 1 }, cells: [[0, 0, 0, year, 0, 1]],
  })),
};
configureOrigins(data.meta);
const model = createModel(data, []);
const defaults = {
  view: "wuerfel", cubeAllYears: false, from: null, to: null,
  origins: [true], roles: [], roleDefault: [], place: null,
};

test("cube by default keeps the 1400 boundary, later dates and undated records", () => {
  const view = model.compute(defaults);
  assert.equal(view.filter.axisFrom, 1400);
  assert.equal(view.filter.timeSet, false);
  assert.deepEqual(view.binVecs.map(e => e.b.y0), [1400, 1500]);
  assert.deepEqual(view.dim, []);
  assert.deepEqual(view.composition, {
    placeDate: 2, dateOnly: 1, placeOnly: 1, neither: 1, total: 5, approx: false,
  });
  assert.equal(view.band.placed[0][0], 1);
  assert.equal(view.band.unplaced[0], 1);
  assert.deepEqual(model.compute({ ...defaults, view: "karte" }).binVecs.map(e => e.b.y0), [1200, 1400, 1500]);
});

test("the earlier switch and bookmarked early years restore the original cube timeline", () => {
  for (const patch of [
    { cubeAllYears: true }, { from: 1200 }, { to: 1399 },
    { year: 1200 }, { bin: "city-1200" }, { openDecade: 1200 },
  ]) {
    const view = model.compute({ ...defaults, ...patch });
    assert.equal(view.filter.axisFrom, 1200);
    assert.equal(view.binVecs[0].b.y0, 1200);
  }
  const early = model.compute({ ...defaults, to: 1399 });
  assert.deepEqual(early.binVecs.map(e => e.b.y0), [1200]);
  assert.deepEqual(early.composition, {
    placeDate: 1, dateOnly: 1, placeOnly: 0, neither: 0, total: 2, approx: false,
  });
});

test("fitting Europe preserves its extent without expanding past valid coordinates", () => {
  for (const aspect of [0.1, 0.55, 1.5, 4, 30]) {
    const [west, south, east, north] = fitMapWindow(HOME_WINDOW, aspect);
    assert.ok(west <= HOME_WINDOW[0] && south <= HOME_WINDOW[1]);
    assert.ok(east >= HOME_WINDOW[2] && north >= HOME_WINDOW[3]);
    assert.ok(west >= -180 && east <= 180);
    assert.ok(south >= -90 && north <= 90);
  }
  assert.ok(zoomWindow(HOME_WINDOW, 1.2)[2] - zoomWindow(HOME_WINDOW, 1.2)[0] > HOME_WINDOW[2] - HOME_WINDOW[0]);
});
