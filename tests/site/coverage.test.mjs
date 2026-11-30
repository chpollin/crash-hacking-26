import assert from "node:assert/strict";
import { test } from "node:test";
import { collectionCoverage, coverageLabels } from "../../site/explore/coverage.js";

test("coverage includes every sample collection and counts date-only and place-only records", () => {
  const rows = collectionCoverage({
    providers: {
      c: { name: "Charlie", records: 2, placed: 2 },
      a: { name: "Alpha", records: 7, placed: 2, fullOpenRecords: 32 },
      b: { name: "Bravo", records: 3, placed: 0 },
    },
    unplacedBy: {
      a: { n: 5, years: { 1901: 1, 1903: 1 }, placeOnly: 1 },
      b: { n: 3, years: {} },
    },
  });
  assert.deepEqual(rows, [
    { name: "Alpha", records: 7, dated: 4, placed: 3, fullOpen: 32 },
    { name: "Bravo", records: 3, dated: 0, placed: 0, fullOpen: null },
    { name: "Charlie", records: 2, dated: 2, placed: 2, fullOpen: null },
  ]);
});

test("full OPEN labels show the exported count once and avoid sample language", () => {
  const rows = [{ records: 32, fullOpen: 32 }];
  const full = coverageLabels({ coverageScope: "full-open" }, rows);
  assert.equal(full.records, "Records");
  assert.equal(full.hasFullOpen, false);
  assert.match(full.note, /full OPEN holding/);
  const sample = coverageLabels({}, rows);
  assert.equal(sample.records, "Sample records");
  assert.equal(sample.hasFullOpen, true);
});
