import assert from "node:assert/strict";
import test from "node:test";

import { COLUMNS, STATES, checkAggregate, ledgerRows, parseCell } from "../../site/workspace/ledger-model.js";
import { readRoute, routeQuery } from "../../site/workspace/routes.js";

// Structural test values for the row logic, not counts of any build: collection i holds
// i + 1 objects, all in one state per column. The real counts are checked in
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

test("the five largest collections stand alone and the rest is pooled", () => {
  const { rows, total, collapsible, collections } = ledgerRows(catalog, aggregate);
  assert.deepEqual(rows.map(row => row.id), ["h", "g", "f", "e", "d", "rest"]);
  const rest = rows.at(-1);
  assert.equal(rest.name, "3 smaller collections");
  assert.equal(rest.count, 1 + 2 + 3);
  assert.deepEqual(rest.cells.date, [2, 0, 0, 0, 0, 0, 4]);
  assert.equal(rest.producers.date.supplied["rule:date-year"], 6);
  assert.equal(rest.reasons.place.unreadable["not-linked"], 2);
  assert.equal(total.count, 36);
  assert.ok(collapsible);
  assert.equal(collections, 8);
});

test("every row sums to its object count in every column", () => {
  const { rows, total } = ledgerRows(catalog, aggregate, { allRows: true });
  assert.equal(rows.length, 8);
  for (const row of [...rows, total]) {
    for (const column of COLUMNS) assert.equal(row.cells[column].reduce((a, b) => a + b, 0), row.count);
  }
});

test("a single remaining collection is shown instead of a rest row of one", () => {
  const six = { collections: catalog.collections.slice(0, 6) };
  const { rows, collapsible } = ledgerRows(six, { ...aggregate, rows: aggregate.rows.slice(0, 6) });
  assert.equal(rows.length, 6);
  assert.ok(!rows.some(row => row.kind === "rest"));
  assert.ok(!collapsible);
});

test("the aggregate is refused when it disagrees with the catalogue", () => {
  assert.equal(checkAggregate(aggregate, catalog), aggregate);
  const wrong = structuredClone(aggregate);
  wrong.rows[0].cells.date[0] += 1;
  assert.throws(() => checkAggregate(wrong, catalog), /disagree/);
  assert.throws(() => checkAggregate({ ...aggregate, schemaVersion: 2 }, catalog), /Unsupported/);
});

test("the cell parameter names a collection and a known column", () => {
  assert.deepEqual(parseCell("wien-museum.place"), { row: "wien-museum", column: "place" });
  assert.deepEqual(parseCell("rest.objectType"), { row: "rest", column: "objectType" });
  assert.equal(parseCell("wien-museum.colour"), null);
  assert.equal(parseCell(null), null);
});

test("the Provenance view keeps its rows, state and cell in the address", () => {
  const route = readRoute("?view=ledger&ledgerRows=all&ledgerState=llm&ledgerCell=albertina.place");
  assert.equal(route.view, "ledger");
  assert.deepEqual(route.ledger, { rows: "all", highlight: "llm", cell: "albertina.place" });
  assert.equal(routeQuery(route), "?view=ledger&ledgerRows=all&ledgerState=llm&ledgerCell=albertina.place");
  assert.equal(readRoute("?view=explore&ledgerState=llm").ledger, null);
  assert.equal(routeQuery(readRoute("?view=ledger")), "?view=ledger");
});
