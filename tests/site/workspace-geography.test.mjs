import { test } from "node:test";
import assert from "node:assert/strict";
import { geographyGroups } from "../../site/workspace/geography.js";
import { createSelectionIndex, evaluateSelection, geographyCoverage } from "../../site/workspace/selection.js";

const graz = { id: "Graz", lat: 47.07, lon: 15.44, role: "depicted", status: "asserted", identityStatus: "confirmed" };
const vienna = { ...graz, id: "Vienna", lat: 48.21, lon: 16.37 };
const photo = (id, places, start, end = start, status = "asserted") => ({
  id, collectionId: id[0], types: ["photo"], places,
  time: start == null ? null : { start, end, status, role: "creation", raw: end === start ? String(start) : `${start}–${end}` },
});
const objects = [
  photo("A1", [graz, { ...graz, ref: "second assertion" }], 1900),
  photo("A2", [{ ...vienna, role: "creation" }], null),
  photo("B1", [graz], 1910, 1912),
  photo("B2", [vienna], 1920),
];
const index = createSelectionIndex(objects);
const full = { collections: { A: ["photo"], B: ["photo"] }, connection: { kind: "place", role: "depicted" }, scope: "full" };

test("map counts unique object IDs and honors the shared place and role", () => {
  const overview = geographyGroups(index, full, evaluateSelection(index, full), false);
  assert.deepEqual([...overview.shown].sort(), ["A1", "B1", "B2"]);
  const work = { ...full, scope: "shared" };
  const subset = geographyGroups(index, work, evaluateSelection(index, work), false);
  assert.equal(subset.groups.length, 1);
  const [place] = subset.groups;
  assert.equal(place.placeId, "Graz");
  assert.deepEqual([...place.ids].sort(), ["A1", "B1"]);
  assert.deepEqual([...place.parts.get("A").ids], ["A1"]);
  assert.deepEqual([...place.parts.get("B").ids], ["B1"]);
  assert.equal(place.parts.get("A").claims.length, 2);
});

test("cube domain uses plotted endpoints and excludes all ineligible dates", () => {
  const extra = [
    photo("A3", [], 1800),
    photo("A4", [graz], 1930, null),
    photo("A5", [graz], 1970, 1970, "disputed"),
    photo("A6", [graz], 1995, 1996, "proposed"),
  ];
  const expanded = createSelectionIndex([...objects, ...extra]);
  const shared = { ...full, scope: "shared" };
  const subset = geographyGroups(expanded, shared, evaluateSelection(expanded, shared), true);
  assert.deepEqual(subset.domain, [1900, 1912]);
  assert.deepEqual(subset.groups.map(({ start, end, ids }) => [start, end, [...ids]]),
    [[1900, 1900, ["A1"]], [1910, 1912, ["B1"]]]);
  const proposed = { ...shared, includeProposed: true };
  const extended = geographyGroups(expanded, proposed, evaluateSelection(expanded, proposed), true);
  assert.deepEqual(extended.domain, [1900, 1996]);
  assert.deepEqual([...extended.shown].sort(), ["A1", "A6", "B1"]);
  assert.equal(extended.groups.at(-1).parts.get("A").proposed, true);
});

test("one year remains a single year and each object counts once across places", () => {
  const singleton = createSelectionIndex([photo("A1", [graz, vienna], 1900)]);
  const work = { collections: { A: null }, placeRole: "depicted" };
  const cube = geographyGroups(singleton, work, evaluateSelection(singleton, work), true);
  assert.deepEqual(cube.domain, [1900, 1900]);
  assert.equal(cube.groups.length, 2);
  assert.deepEqual([...cube.shown], ["A1"]);
});

test("view counts use the same unique-object eligibility as Map and Cube", () => {
  const expanded = createSelectionIndex([...objects,
    photo("A3", [], 1800),
    photo("A4", [graz, vienna], null),
    photo("B3", [graz], 1995, 1996, "proposed"),
  ]);
  for (const work of [
    { ...full, connection: null },
    { ...full, scope: "shared", includeProposed: true },
    { ...full, connection: null, placeRole: "creation" },
  ]) {
    const result = evaluateSelection(expanded, work);
    assert.deepEqual(geographyCoverage(expanded, work, result), {
      explorer: result.ids.size,
      map: geographyGroups(expanded, work, result, false).shown.size,
      cube: geographyGroups(expanded, work, result, true).shown.size,
    });
  }
});
