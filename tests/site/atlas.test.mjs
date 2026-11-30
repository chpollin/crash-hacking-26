import assert from "node:assert/strict";
import { test } from "node:test";
import { collectionTimeline, collectionYears, inTimelinePeriod, timelinePeriod } from "../../site/explore/atlas.js";

const model = {
  first: 1800, last: 1950, binYears: 10,
  meta: { unplacedBy: { source: { years: { 1202: 1, 2024: 2 } } } },
};
const source = {
  label: "Museum", key: "source", n: 15,
  children: [
    { key: 1200, n: 1 }, { key: 1850, n: 3 }, { key: 1900, n: 5 },
    { key: 2020, n: 2 }, { key: "undated", n: 4 },
  ],
};

test("collection chronologies include real gaps, earlier dates, date-only records and undated records", () => {
  const years = collectionYears(model);
  assert.deepEqual(years, { first: 1202, last: 2024, binYears: 10 });
  for (const mobile of [false, true]) {
    const { periods, rows } = collectionTimeline([source], years, mobile);
    assert.equal(periods[0].key, "before-1400");
    assert.equal(periods.at(-1).key, "undated");
    assert.equal(rows[0].cells.reduce((sum, cell) => sum + cell.n, 0), source.n);
    for (const group of source.children) {
      assert.equal(periods.filter(period => inTimelinePeriod(group.key, period)).length, 1, String(group.key));
    }
    assert.ok(rows[0].cells.some(cell => cell.n === 0 && cell.period.from >= 1400 && cell.period.to < 1800));
    assert.equal(rows[0].cells.find(cell => inTimelinePeriod(2020, cell.period)).n, 2);
  }
});

test("a selection without any dates falls back to only the undated column", () => {
  const undated = { ...source, n: 4, children: source.children.slice(-1) };
  for (const years of [collectionYears(model), { first: null, last: null, binYears: 10 }]) {
    const { periods, rows } = collectionTimeline([undated], years);
    assert.deepEqual(periods.map(period => period.key), ["undated"]);
    assert.equal(rows[0].cells[0].n, 4);
  }
  assert.equal(timelinePeriod("1900-1800"), null);
});
