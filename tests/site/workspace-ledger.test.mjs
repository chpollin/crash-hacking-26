import assert from "node:assert/strict";
import test from "node:test";

import { checkAggregate } from "../../site/workspace/ledger-model.js";

// Structural test values, not counts of any build: collection i holds i + 1 objects, all in one
// state per column. The real counts are checked in tests/site/test_workspace_ledger.py against the
// fixture build and the recount.
const columns = ["date", "place", "person", "objectType"];
const states = ["supplied", "normalised", "unreadable", "rule", "llm", "absent", "none"];
const ids = ["a", "b", "c"];
const catalog = { collections: ids.map((id, i) => ({ id, count: i + 1 })) };
const aggregate = {
  schemaVersion: 1, unit: "object", columns, states,
  rows: ids.map((id, i) => ({
    collectionId: id, count: i + 1,
    cells: Object.fromEntries(columns.map(column => [column, states.map((_, k) => (k === i ? i + 1 : 0))])),
  })),
};

test("the aggregate is refused when it disagrees with the catalogue", () => {
  assert.equal(checkAggregate(aggregate, catalog), aggregate);
  const wrong = structuredClone(aggregate);
  wrong.rows[0].cells.date[0] += 1;
  assert.throws(() => checkAggregate(wrong, catalog), /disagree/);
  assert.throws(() => checkAggregate({ ...aggregate, schemaVersion: 2 }, catalog), /Unsupported/);
  assert.throws(() => checkAggregate({ ...aggregate, states: states.toReversed() }, catalog), /Unsupported/);
});
