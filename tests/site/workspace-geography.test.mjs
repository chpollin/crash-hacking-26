import { test } from "node:test";
import assert from "node:assert/strict";
import { cubeDecadeOverview, cubeYearFilter, geographyGroups, placeRoleSegments, sharedPlaceRecords } from "../../site/workspace/geography-model.js";
import { createSelectionIndex, defaultsToAllGeographicPlaces, evaluateSelection, geographyCoverage } from "../../site/workspace/selection.js";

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

test("cube overview combines same-decade groups, preserves evidence and retains cross-decade intervals", () => {
  const index = createSelectionIndex([
    photo("A1", [graz, graz], 1901), photo("B1", [graz], 1905, 1908),
    photo("A2", [{ ...graz, role: "unknown", status: "proposed" }], 1909),
    photo("A3", [graz], 1906, 1912), photo("A4", [graz], 1915),
  ]);
  const work = { collections: { A: null, B: null } };
  const cube = geographyGroups(index, work, evaluateSelection(index, work), true,
    { roles: ["depicted"], includeProposed: true, unknownPlaceProposals: true });
  const entries = cube.groups.map(group => ({ group, parts: [...group.parts.values()], slots: [...group.parts.keys()] }));
  const spatial = new Map([["Graz", { placeId: "Graz", lon: graz.lon, lat: graz.lat, entries }]]);
  const overview = cubeDecadeOverview(spatial, index);
  const [decade, interval, single] = overview.groups;
  assert.equal(overview.groups.length, 3);
  assert.deepEqual([decade.start, decade.end, decade.decade], [1900, 1909, true]);
  assert.deepEqual(decade.ids, new Set(["A1", "A2", "B1"]));
  assert.deepEqual(decade.explicitIds, new Set(["A1", "B1"]));
  assert.deepEqual(decade.parts.get("B").ids, new Set(["B1"]));
  assert.deepEqual(decade.parts.get("A").roleSegments.map(({ role, proposed, weight }) => [role, proposed, weight]),
    [["depicted", false, 1], ["unknown", true, 1]]);
  assert.deepEqual(overview.spatial.get("Graz").entries[0].slots, ["A", "B"]);
  assert.equal(interval, cube.groups.find(group => group.start === 1906));
  assert.equal(single, cube.groups.find(group => group.start === 1915));
  assert.equal(cube.groups.length, 5);
});

test("map distinguishes recorded and proposed places without roles and filters by catalogue intervals", () => {
  const recorded = { ...graz, role: "unknown" };
  const index = createSelectionIndex([photo("A1", [recorded], 1885, 1888),
    photo("A2", [{ ...recorded, status: "proposed" }], null)]);
  const work = { collections: { A: null } };
  const result = evaluateSelection(index, work);
  const options = { roles: [], unknownPlaceProposals: true };
  const map = geographyGroups(index, work, result, false, options);
  assert.deepEqual([...map.recordedUnknown], ["A1"]);
  assert.deepEqual([...map.proposedUnknown], ["A2"]);
  assert.equal(map.groups[0].explicitIds.size, 0);
  assert.deepEqual([...geographyGroups(index, work, result, false, { ...options, from: 1886, to: 1886 }).shown], ["A1"]);
  assert.equal(geographyGroups(index, work, result, false, { ...options, unknownPlaceProposals: false }).shown.size, 0);
});

test("role toggles group canonical places and count each object once across evidence", () => {
  const unknown = { ...graz, role: "unknown", status: "proposed" };
  const proposed = { ...graz, role: "production", identityStatus: "proposed" };
  const index = createSelectionIndex([
    photo("A1", [graz, graz, unknown], 1900),
    photo("A2", [unknown], 1900),
    photo("A3", [proposed], 1900),
  ]);
  const work = { collections: { A: null } };
  const result = evaluateSelection(index, work);
  const settings = { roles: ["depicted", "production"], includeProposed: true, unknownPlaceProposals: true };
  for (const cube of [false, true]) {
    const groups = geographyGroups(index, work, result, cube, settings);
    assert.equal(groups.shown.size, 3);
    assert.equal(groups.groups.length, 1);
    const [place] = groups.groups;
    assert.equal(place.ids.size, 3);
    assert.deepEqual(placeRoleSegments(place.parts.get("A"), index, cube), [
      { role: "depicted", proposed: false, weight: 0.5, ids: new Set(["A1"]) },
      { role: "production", proposed: true, weight: 1, ids: new Set(["A3"]) },
      { role: "unknown", proposed: true, weight: 1.5, ids: new Set(["A1", "A2"]) },
    ]);
    assert.deepEqual([...geographyGroups(index, work, result, cube,
      { ...settings, includeProposed: false, unknownPlaceProposals: false }).shown], ["A1"]);
  }
});

test("selected-place connections count distinct shared record IDs in the visible scope", () => {
  const place = (placeId, ids, unknownProposal = false) => ({ placeId, label: placeId, ids: new Set(ids), unknownProposal });
  const source = place("Vienna", ["A1", "A2", "B1"]);
  const places = [
    source,
    place("Prague", ["A1", "A1", "A2", "B1", "B2"]),
    place("Graz", ["A2"]),
    place("Rome", ["B1"]),
    place("Berlin", ["A1", "A2"], true),
  ];
  assert.deepEqual(sharedPlaceRecords(source, new Set(["A1", "A2"]), places)
    .map(({ place, ids }) => [place.placeId, ids]), [["Prague", ["A1", "A2"]], ["Graz", ["A2"]]]);
  assert.deepEqual(sharedPlaceRecords(places.at(-1), new Set(["A1"]), places), []);
});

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

test("the Cube uses the actual early span and inherits explicit search years", () => {
  const index = createSelectionIndex([photo("A1", [graz], 1490, 1494), photo("A2", [vienna], 1496)]);
  const work = { collections: { A: null }, placeRole: "depicted" };
  const result = evaluateSelection(index, work);
  const cube = options => geographyGroups(index, work, result, true, cubeYearFilter(options));
  assert.deepEqual(cube({}).domain, [1490, 1496]);
  const search = { searchFrom: 1492, searchTo: 1492 };
  const scoped = cube({ ...search, from: 1480, to: 1500 });
  assert.deepEqual(scoped.domain, [1492, 1492]);
  assert.deepEqual(scoped.groups.map(({ start, end }) => [start, end]), [[1490, 1494]]);
  const disjoint = cube({ ...search, from: 1494 });
  assert.deepEqual([...disjoint.shown], []);
  assert.equal(disjoint.domain, null);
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
  const undated = createSelectionIndex([photo("A1", [
    { ...graz, role: "unknown", status: "proposed" },
    { ...graz, role: "creation", identityStatus: "proposed" },
  ], null)]);
  const work = { collections: { A: null }, placeRole: "depicted", scope: "full" };
  const result = evaluateSelection(undated, work);
  const allPlaces = defaultsToAllGeographicPlaces(work);
  assert.equal(allPlaces, true);
  assert.deepEqual(geographyCoverage(undated, work, result, allPlaces), { explorer: 1, map: 1, cube: 0 });
  assert.deepEqual(geographyCoverage(undated, work, result), { explorer: 1, map: 0, cube: 0 });
});

test("unknown place proposals are opt-in, preserve evidence and stay outside place comparisons", () => {
  const unknown = { ...graz, role: "unknown", status: "proposed", identityStatus: "proposed", ref: "source" };
  const records = createSelectionIndex([
    photo("A1", [unknown, graz], 1900, 1912),
    photo("A2", [unknown], null),
    photo("B1", [graz], 1900),
    photo("B2", [{ ...unknown, lat: 91 }], 1912),
  ]);
  const result = evaluateSelection(records, full);
  assert.deepEqual([...geographyGroups(records, full, result, false).shown], ["A1", "B1"]);
  const options = { unknownPlaceProposals: true };
  const map = geographyGroups(records, full, result, false, options);
  assert.deepEqual([...map.proposals], ["A1", "A2"]);
  const proposed = map.groups.find(group => group.unknownProposal);
  assert.deepEqual([...proposed.ids], ["A1", "A2"]);
  assert.equal(proposed.parts.get("A").claims[0].ref, "source");
  assert.deepEqual([...geographyGroups(records, full, result, true, { ...options, from: 1912 }).shown], ["A1"]);
  const shared = { ...full, scope: "shared" };
  assert.equal(geographyGroups(records, shared, evaluateSelection(records, shared), false, options).proposals.size, 0);
});

test("hiding a cube collection refits the domain and preserves the available object counts", () => {
  const index = createSelectionIndex([
    photo("A1", [graz, vienna], 1850),
    photo("B1", [graz], 1900, 1920),
  ]);
  const work = { ...full, connection: null };
  const result = evaluateSelection(index, work);
  const cube = geographyGroups(index, work, result, true, { hiddenCollections: ["A"] });
  assert.deepEqual(cube.domain, [1900, 1920]);
  assert.deepEqual([...cube.shown], ["B1"]);
  assert.deepEqual([...cube.plottable], ["A1", "B1"]);
  assert.deepEqual([...cube.availableByCollection.get("A")], ["A1"]);
  assert.deepEqual(cube.groups.map(group => [...group.ids]), [["B1"]]);
});
