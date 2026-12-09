import assert from "node:assert/strict";
import test from "node:test";

import { COLUMNS, STATES, TOTAL_ID, checkAggregate, ledgerRows, mosaicTiles, neighbour, parseCell, squarify, strips }
  from "../../site/workspace/ledger-model.js";
import { readRoute, routeQuery } from "../../site/workspace/routes.js";

// Structural test values for the row and layout logic, not counts of any build: collection i
// holds i + 1 objects, all in one state per column. The real counts are checked in
// tests/site/test_workspace_ledger.py against the fixture build and the recount.
const ids = ["a", "b", "c", "d", "e", "f", "g", "h"];
const catalog = { collections: ids.map((id, i) => ({ id, name: `Collection ${id.toUpperCase()}`, count: i + 1 })) };
const cells = (count, state) => Object.fromEntries(COLUMNS.map(column =>
  [column, STATES.map(([id]) => (id === state ? count : 0))]));
const aggregate = {
  schemaVersion: 1, unit: "object", columns: COLUMNS, states: STATES.map(([id]) => id),
  rows: ids.map((id, i) => ({
    collectionId: id, count: i + 1, cells: cells(i + 1, i % 2 ? "supplied" : "none"),
    producers: { date: { supplied: { "rule:date-year": i + 1 } } },
    reasons: i % 2 ? {} : { place: { unreadable: { "not-linked": 1 } } },
  })),
};

const overlap = (a, b) => a.x < b.x + b.w - 1e-6 && b.x < a.x + a.w - 1e-6 && a.y < b.y + b.h - 1e-6 && b.y < a.y + a.h - 1e-6;

test("every collection is a row, largest first, and the total pools them all", () => {
  const { rows, total } = ledgerRows(catalog, aggregate);
  assert.deepEqual(rows.map(row => row.id), ["h", "g", "f", "e", "d", "c", "b", "a"]);
  assert.equal(total.id, TOTAL_ID);
  assert.equal(total.count, 36);
  assert.deepEqual(total.cells.date, [20, 0, 0, 0, 0, 0, 16]);
  assert.equal(total.producers.date.supplied["rule:date-year"], 36);
  assert.equal(total.reasons.place.unreadable["not-linked"], 4);
  for (const row of [...rows, total]) {
    for (const column of COLUMNS) assert.equal(row.cells[column].reduce((a, b) => a + b, 0), row.count);
  }
});

test("the aggregate is refused when it disagrees with the catalogue", () => {
  assert.equal(checkAggregate(aggregate, catalog), aggregate);
  const wrong = structuredClone(aggregate);
  wrong.rows[0].cells.date[0] += 1;
  assert.throws(() => checkAggregate(wrong, catalog), /disagree/);
  assert.throws(() => checkAggregate({ ...aggregate, schemaVersion: 2 }, catalog), /Unsupported/);
});

test("the squarified layout fills the panel without overlap and keeps areas proportional", () => {
  // Very unequal sizes, as in the holding: the largest collection holds thousands of times the smallest.
  const values = [184713, 166012, 40000, 12000, 3000, 800, 120, 30, 5];
  const rects = squarify(values, 0, 0, 300, 420);
  const sum = values.reduce((a, b) => a + b, 0);
  rects.forEach((rect, i) => {
    assert.ok(Math.abs(rect.w * rect.h - values[i] / sum * 300 * 420) < 1e-6, `area of ${i}`);
    assert.ok(rect.x >= -1e-9 && rect.y >= -1e-9 && rect.x + rect.w <= 300 + 1e-6 && rect.y + rect.h <= 420 + 1e-6, `inside ${i}`);
  });
  for (let i = 0; i < rects.length; i += 1) {
    for (let j = i + 1; j < rects.length; j += 1) assert.ok(!overlap(rects[i], rects[j]), `${i} and ${j} overlap`);
  }
  // A wrong layout that stacks every value in one column would give the largest tile a ratio far beyond this.
  const ratio = rect => Math.max(rect.w / rect.h, rect.h / rect.w);
  assert.ok(ratio(rects[0]) < 3, `largest tile ratio ${ratio(rects[0])}`);
});

test("a collection too small to see is raised to the minimum area, the others keep their order", () => {
  const rows = [{ id: "big", count: 1e6 }, { id: "tiny", count: 1 }];
  const [big, tiny] = mosaicTiles(rows, 200, 200, { minArea: 36 });
  assert.ok(tiny.w * tiny.h >= 36 - 0.01, `tiny area ${tiny.w * tiny.h}`);
  assert.ok(big.w * big.h > tiny.w * tiny.h);
  assert.ok(Math.abs(big.w * big.h + tiny.w * tiny.h - 200 * 200) < 1e-6);
});

test("the states of a tile are bands from top to bottom in the state order", () => {
  const bands = strips([2, 0, 1, 0, 0, 0, 1], { x: 10, y: 0, w: 40, h: 20 });
  assert.deepEqual(bands.map(band => band.state), ["supplied", "unreadable", "none"]);
  assert.deepEqual(bands.map(band => [band.x, band.y, band.w, band.h]), [[10, 0, 40, 10], [10, 10, 40, 5], [10, 15, 40, 5]]);
});

test("arrow keys move to the nearest tile in their direction and stop at the edge", () => {
  // Two columns: a tall tile on the left, two stacked on the right.
  const tiles = [{ x: 0, y: 0, w: 10, h: 20 }, { x: 10, y: 0, w: 10, h: 10 }, { x: 10, y: 10, w: 10, h: 10 }];
  assert.equal(neighbour(tiles, 0, "ArrowRight"), 1);
  assert.equal(neighbour(tiles, 1, "ArrowDown"), 2);
  assert.equal(neighbour(tiles, 2, "ArrowLeft"), 0);
  assert.equal(neighbour(tiles, 0, "ArrowLeft"), null);
  assert.equal(neighbour(tiles, 1, "Enter"), null);
});

test("the cell parameter names a collection or all collections and a known column", () => {
  assert.deepEqual(parseCell("wien-museum.place"), { row: "wien-museum", column: "place" });
  assert.deepEqual(parseCell("all.objectType"), { row: TOTAL_ID, column: "objectType" });
  assert.equal(parseCell("wien-museum.colour"), null);
  assert.equal(parseCell(null), null);
});

test("the Provenance view keeps its form, state and cell in the address", () => {
  const route = readRoute("?view=ledger&ledgerForm=table&ledgerState=llm&ledgerCell=albertina.place");
  assert.equal(route.view, "ledger");
  assert.deepEqual(route.ledger, { form: "table", highlight: "llm", cell: "albertina.place" });
  assert.equal(routeQuery(route), "?view=ledger&ledgerForm=table&ledgerState=llm&ledgerCell=albertina.place");
  // Links written before the mosaic asked for all table rows; they open the table.
  const earlier = readRoute("?view=ledger&ledgerRows=all&ledgerCell=albertina.place");
  assert.equal(earlier.ledger.form, "table");
  assert.equal(routeQuery(earlier), "?view=ledger&ledgerForm=table&ledgerCell=albertina.place");
  assert.equal(readRoute("?view=explore&ledgerState=llm").ledger, null);
  assert.equal(routeQuery(readRoute("?view=ledger")), "?view=ledger");
});
