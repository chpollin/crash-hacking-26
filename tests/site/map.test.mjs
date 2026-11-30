import assert from "node:assert/strict";
import { test } from "node:test";
import { outsideDirection } from "../../site/geo/projection.js";
import { geoMarks } from "../../site/geo/units.js";
import { configureOrigins } from "../../site/shared/state.js";

test("outside counts have one compass sector, including diagonal locations", () => {
  const win = [10, 45, 12, 47];
  const sectors = [48, 46, 44].flatMap((lat) => [9, 11, 13].map((lon) => outsideDirection(win, lon, lat)));
  assert.deepEqual(sectors, ["NW", "N", "NE", "W", "", "E", "SW", "S", "SE"]);
  assert.equal(outsideDirection(win, 12, 45), "");
});

test("five colocated records keep one flat map group when their files load", () => {
  configureOrigins({ originOrder: ["institution"] });
  const state = { window: [12.7, 48, 12.9, 48.3], origins: [true] };
  const model = {
    places: { burghausen: { lon: 12.83, lat: 48.16, granularity: "settlement" } },
    proposals: [], binYears: 10, settled: () => true,
  };
  const binVecs = [1850, 1860].map((y0, i) => {
    const n = i ? 3 : 2;
    return {
      b: { id: `b${i}`, place: "burghausen", y0, y1: y0 + 9 },
      n, ok: 0, o: [n], approx: false,
      recs: Array.from({ length: n }, (_, j) => ({ id: `r${i}${j}`, y: y0 })),
    };
  });
  for (const loaded of [false, true]) {
    const v = { binVecs: binVecs.map((e) => ({ ...e, recs: loaded ? e.recs : null })) };
    const marks = geoMarks(model, state, v);
    assert.deepEqual(marks.mapUnits.map(({ place, n, bins }) => [place, n, bins]), [["burghausen", 5, ["b0", "b1"]]]);
    assert.equal(marks.records.length, loaded ? 5 : 0);
    if (!loaded) assert.equal(marks.cells.length, 2);
  }
});
