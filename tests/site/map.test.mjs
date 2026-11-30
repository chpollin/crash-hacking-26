import assert from "node:assert/strict";
import { test } from "node:test";
import { outsideDirection } from "../../site/geo/projection.js";
import { cubeRecords, geoMarks } from "../../site/geo/units.js";
import { startYearLabel } from "../../site/shared/dom.js";
import { configureOrigins } from "../../site/shared/state.js";

test("outside counts have one compass sector, including diagonal locations", () => {
  const win = [10, 45, 12, 47];
  const sectors = [48, 46, 44].flatMap((lat) => [9, 11, 13].map((lon) => outsideDirection(win, lon, lat)));
  assert.deepEqual(sectors, ["NW", "N", "NE", "W", "", "E", "SW", "S", "SE"]);
  assert.equal(outsideDirection(win, 12, 45), "");
});

test("cube combines records at one exact place and year and keeps their source counts", () => {
  configureOrigins({ originOrder: ["institution", "authority", "llm-agent", "rule-link"] });
  function record(id, year, own, o, ok = 0) {
    const bin = `${own}-1900`;
    return { kind: "record", key: `rec:${id}`, rec: { id, end: 2000 }, bin, bins: [bin], unitKey: "melk", place: "melk", own, year, o, ok, n: 1, spans: [] };
  }
  const a = record("a", 1901, "klein", [0, 1, 0, 0]);
  const b = record("b", 1901, "klein", [0, 0, 0, 1]);
  const c = record("c", 1901, "klein", [0, 0, 1, 0], 1);
  const otherYear = record("d", 1902, "klein", [1, 0, 0, 0]);
  const otherPlace = record("e", 1901, "gross", [1, 0, 0, 0]);
  const [group, ...singles] = cubeRecords([a, b, c, otherYear, otherPlace]);
  assert.deepEqual(singles, [{ ...otherYear, place: "klein" }, { ...otherPlace, place: "gross" }]);
  assert.equal(group.kind, "year");
  assert.equal(group.place, "klein");
  assert.equal(group.year, 1901);
  assert.equal(group.dateLabel, "1901–2000");
  assert.equal(group.n, 3);
  assert.deepEqual(group.o, [0, 1, 1, 1]);
  assert.equal(group.ok, 1);
  assert.deepEqual(group.recordIds, new Set(["a", "b", "c"]));
  assert.deepEqual(cubeRecords([a]), [{ ...a, place: "klein" }]);
  assert.equal(cubeRecords([a, { ...b, rec: { ...b.rec, end: 1950 } }])[0].dateLabel, "start year 1901");
  assert.equal(startYearLabel(1901, [{}, { end: 1901 }]), "1901");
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
