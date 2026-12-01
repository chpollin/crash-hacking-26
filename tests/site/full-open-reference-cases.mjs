// Usage: node tests/site/full-open-reference-cases.mjs http://127.0.0.1:8849/
import assert from "node:assert/strict";
import { createRepository, loadCatalog } from "../../site/workspace/data.js";
import { createSelectionIndex, evaluateSelection } from "../../site/workspace/selection.js";
import { geographyGroups } from "../../site/workspace/geography-model.js";

const origin = new URL(process.argv[2]);
const request = globalThis.fetch;
globalThis.fetch = (url, options) => request(new URL(url, origin), options);

const catalogue = await loadCatalog();
assert.equal(catalogue.coverageScope, "full-open");
assert.equal(catalogue.collections.length, 35);
assert.equal(catalogue.fullOpenRecords, 770175);
const repository = createRepository(catalogue);
const book = "0334af44-d3ed-4e4c-90c3-720d0a46abda";
const photograph = "ffc73f94-a7e9-44c3-b65d-47535826b10d";
const ids = [
  "127023c9-4579-4255-85e8-5b27357eebce",
  "d1e03c0b-2a77-43f6-b255-dcf2e36a90e2",
  "ffb41a94-1835-4a51-8edf-339372ad09a3",
  book, photograph,
];
const records = await repository.lookup(ids);
assert.deepEqual(records.map(record => record.id), ids);
const [print, typescript] = await Promise.all(records.slice(0, 2).map(row => repository.loadDetail(row)));
assert.equal(print.image?.rights, "PDM");
assert.ok(print.image.url && print.image.rightsUrl);
assert.deepEqual([print.time.start, print.time.end], [1751, 1800]);
assert.equal(typescript.image, null);
assert.equal(typescript.rights, "InC 1.0");
assert.ok(typescript.sourceUrl);
const index = createSelectionIndex(records);
const collections = Object.fromEntries([...index.collections.keys()].map(id => [id, null]));
for (const [placeRole, unknownPlaceProposals, expected] of [
  ["depicted", false, []],
  ["all", false, [book]],
  ["depicted", true, [photograph]],
]) {
  const work = { collections, placeRole, scope: "full", includeProposed: false };
  const selection = evaluateSelection(index, work);
  assert.equal(selection.ids.size, ids.length);
  for (const cube of [false, true]) {
    const options = cube ? { unknownPlaceProposals, from: 1500, to: 2026 } : { unknownPlaceProposals };
    const view = geographyGroups(index, work, selection, cube, options);
    assert.deepEqual([...view.shown], expected);
    assert.deepEqual([...new Set(view.groups.flatMap(group => [...group.ids]))], expected);
  }
}
const [ambiguous] = await repository.lookup(["d44d0c81-fb29-4d6b-81b9-dca1d916dfd1"]);
const detail = await repository.loadDetail(ambiguous);
assert.deepEqual(detail.originalFields.created, ["1912, 2"]);
assert.equal(detail.time, null, "Ambiguous date unexpectedly contributes to the cube");
assert.equal(detail.dateGap, "unreadable");
console.log(`PASS ${catalogue.buildVersion}: 35 collections, five reference IDs, three place filters and the corrected Albertina date.`);
