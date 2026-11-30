import assert from "node:assert/strict";
import { test } from "node:test";
import { comparisonOf, coverageRoute } from "../../site/explore/comparison.js";
import { configureOrigins, readState, rolesOf, writeState } from "../../site/shared/state.js";

const group = (key, n, children = [], approx = false) => ({ key, label: String(key), n, children, approx });

test("comparison aligns periods and counts missing date and place without adding overlapping totals", () => {
  const groups = [
    group("a", 11, [group(1840, 6, [group("unplaced", 2), group("graz", 4)]), group("undated", 5, [group("unplaced", 3), group("graz", 2)])]),
    group("b", 15, [group(1850, 15, [group("graz", 15)], true)], true),
  ];
  const { columns, timeline, countMax } = comparisonOf(groups, ["b", "a"]);
  assert.deepEqual(timeline.map(row => [row.key, ...row.cells.map(cell => cell?.n ?? 0)]), [[1840, 0, 6], [1850, 15, 0]]);
  assert.equal(countMax, 15);
  assert.deepEqual(columns.map(column => column.total), [15, 11]);
  assert.deepEqual(columns.map(({ coverage }) => [coverage.undated.n, coverage.unplaced.n, coverage.neither.n]), [[0, 0, 0], [5, 5, 3]]);
  assert.deepEqual(columns.map(column => column.approx), [true, false]);
  assert.equal(comparisonOf(groups, ["a", "filtered-out"]).columns[1].total, 0);
});

test("coverage links keep a narrower existing scope", () => {
  assert.deepEqual(coverageRoute("unplaced", null), { teil: "unplaced", compareReturnPart: "all" });
  assert.deepEqual(coverageRoute("unplaced", "datum"), {});
  assert.deepEqual(coverageRoute("unplaced", "undatiert"), { exploreDecade: "undated", explorePlace: "unplaced" });
  assert.deepEqual(coverageRoute("neither", null), { exploreDecade: "undated", explorePlace: "unplaced" });
  assert.deepEqual(coverageRoute("undated", null), { exploreDecade: "undated" });
});

const data = {
  meta: { providers: { a: {}, b: {}, c: {} }, modelRecords: "model-records.json" },
  places: { graz: {} },
  bins: [],
};
configureOrigins(data.meta);
const context = { roles: rolesOf(data.meta), years: [1800, 1900], views: ["karte", "wuerfel", "explore"] };
function read(search) {
  globalThis.location = { pathname: "/site/", search, hash: "" };
  return readState(data, context);
}
function write(state) {
  return new Promise(resolve => {
    globalThis.history = { replaceState: (_state, _title, url) => resolve(new URL(url, "https://example.test").search) };
    writeState(state);
  });
}

test("comparison and drill return links preserve selection, scale and filters", async () => {
  const filters = "provider=a&from=1840&to=1850&specimens=1&place=graz&origin=a,l&role=d";
  const query = `?view=explore&explore=compare&compare=b,a&units=percent&${filters}`;
  const compare = read(query);
  assert.equal(compare.compareMode, true);
  assert.deepEqual(compare.comparePair, ["b", "a"]);
  assert.equal(compare.compareUnits, "percent");
  assert.deepEqual(compare.providers, new Set(["a"]));
  assert.deepEqual(read(await write(compare)), compare);

  const drill = read("?view=explore&collection=a&period=undated&cluster=unplaced&compare=b,a&units=percent&part=without-place&compare-part=all");
  assert.equal(drill.compareMode, false);
  assert.equal(drill.compareReturnPart, "all");
  assert.equal(drill.explorePlace, "unplaced");
  assert.deepEqual(read(await write(drill)), drill);
});

test("stale, duplicate and out-of-mode collection links have safe defaults", () => {
  assert.deepEqual(read("?view=explore&explore=compare&compare=a,a").comparePair, ["a", "b"]);
  assert.deepEqual(read("?view=explore&explore=compare&compare=unknown,b").comparePair, ["a", "b"]);
  assert.equal(read("?view=map&explore=compare&compare=a,b").comparePair, null);
  assert.equal(read("?view=explore&explore=compare&compare=a,b&evidence=model&origin=l").compareMode, false);
  const mixed = read("?view=explore&explore=compare&collection=a&period=1850&open=graz&year=1850&record=old");
  assert.equal(mixed.exploreCollection, null);
  assert.equal(mixed.openPlace, null);
  assert.equal(mixed.year, null);
  assert.equal(mixed.rec, null);
});
