import { test } from "node:test";
import assert from "node:assert/strict";
import { categoryCube } from "../../site/workspace/category-cube-model.js";
import { cubeYearFilter } from "../../site/workspace/geography-model.js";
import { createSelectionIndex, evaluateSelection } from "../../site/workspace/selection.js";

test("category floor retains undated and unclassified objects and keeps its area across date windows", () => {
  const index = createSelectionIndex([
    { id: "drawing", collectionId: "A", types: ["drawing", "photo", "drawing"], time: { start: 1870, end: 1910, status: "asserted" } },
    { id: "print", collectionId: "A", types: ["print"], time: { start: 1960, end: 1960, status: "asserted" } },
    { id: "undated", collectionId: "A", types: [], time: null },
  ]);
  const work = { collections: { A: null }, scope: "full" };
  const selection = evaluateSelection(index, work);
  const model = categoryCube(index, work, selection, { from: 1900, to: 1920 });
  assert.deepEqual([...model.shown], ["drawing"]);
  assert.deepEqual([...model.undated], ["undated"]);
  assert.deepEqual(model.cells.filter(cell => cell.visible.has("drawing")).map(cell => cell.type), ["drawing", "photo"]);
  assert.ok(model.cells.some(cell => cell.type === "undetermined"));
  const period = model.cells.find(cell => cell.type === "drawing").groups.values().next().value;
  assert.deepEqual([period.start, period.end, [...period.ids]], [1870, 1910, ["drawing"]]);
  const shifted = categoryCube(index, work, selection, { from: 1950, to: 2000, withoutPlace: true });
  assert.deepEqual(shifted.cells.map(cell => cell.bounds), model.cells.map(cell => cell.bounds));
  assert.deepEqual([...shifted.shown], ["print"]);
  const search = { searchFrom: 1905, searchTo: 1905 };
  assert.deepEqual(categoryCube(index, work, selection, cubeYearFilter(search)).domain, [1905, 1905]);
  const disjoint = categoryCube(index, work, selection, cubeYearFilter({ ...search, from: 1906 }));
  assert.equal(disjoint.domain, null);
  assert.equal(disjoint.shown.size, 0);
});
