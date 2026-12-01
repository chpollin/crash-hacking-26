import assert from "node:assert/strict";
import test from "node:test";

import { canUseLegacyFallback, emptyWork, migrateTimeRoute, readRoute, routeQuery, usesLegacyRoute } from "../../site/workspace/routes.js";

test("the bare workspace starts at Collections with an empty working set", () => {
  const route = readRoute("");
  assert.equal(route.view, "collections");
  assert.deepEqual(route.work, emptyWork());
  assert.equal(routeQuery(route), "?view=collections");
});

test("committed parts, evidence options and the active view round-trip through the URL", () => {
  const work = {
    ...emptyWork(),
    collections: { "museum-a": ["photograph", "unknown"], "museum-b": null },
    connection: { kind: "place", role: "depicted" },
    scope: "shared",
    keys: ["https://example.test/places/ä"],
    includeProposed: true,
  };
  const expected = { ...readRoute(""), view: "explorer", mode: "basket", work };
  assert.deepEqual(readRoute(routeQuery(expected)), expected);
});

test("malformed working sets and mismatched explorer modes are discarded", () => {
  for (const work of ["{", "null", '{"collections":{"a":"photograph"}}', '{"collections":{}}']) {
    assert.deepEqual(readRoute("?view=map&mode=basket&work=" + encodeURIComponent(work)).work, emptyWork());
  }
  assert.equal(readRoute("?view=map&mode=basket").mode, "all");
});

test("old time links preserve the available bounds when migrating to the Cube", () => {
  assert.equal(usesLegacyRoute("?ansicht=zeit&von=1920&bis=1950"), true);
  assert.equal(usesLegacyRoute("?ansicht=zeit&von=1920&bis=1950&work=%7B%7D"), false);
  assert.equal(routeQuery(readRoute("?ansicht=zeit&von=1920&bis=1950")), "?view=cube&from=1920&to=1950");
  assert.equal(migrateTimeRoute("?ansicht=zeit&von=1920&bis=1950"), "?von=1920&bis=1950&view=cube");
  assert.equal(routeQuery(readRoute("?view=time&to=1700")), "?view=cube&to=1700");
});

test("legacy view links with their old parameters retain their original entry point", () => {
  for (const search of ["?view=map&open=wien", "?view=cube&role=d", "?view=explore&collection=a", "?ansicht=liste", "?view=cube&from=1920"]) {
    assert.equal(usesLegacyRoute(search), true, search);
  }
  for (const search of ["", "?view=map", "?view=cube&from=1920&work=%7B%7D", "?view=explorer&mode=basket"]) {
    assert.equal(usesLegacyRoute(search), false, search);
  }
});

test("a missing catalogue allows fallback only on plain legacy Map and Cube links", () => {
  for (const search of ["", "?view=collections", "?view=explorer", "?view=map&work=%7B%7D"]) {
    assert.equal(canUseLegacyFallback(search), false, search);
  }
  assert.equal(canUseLegacyFallback("?view=map"), true);
  assert.equal(canUseLegacyFallback("?view=cube"), true);
});

test("search query and facets survive links to each view and stay independent of collection dates", () => {
  const search = { query: "Karl der Große", collection: "museum-a", type: "print", date: "dated", from: 700, to: 900 };
  const base = { ...readRoute(""), search, from: 1900, to: 1910 };
  for (const view of ["search", "explorer", "map", "cube"]) {
    const expected = { ...base, view, searchScope: view !== "search" };
    const url = routeQuery(expected);
    assert.deepEqual(readRoute(url), expected);
    assert.equal(usesLegacyRoute(url), false);
    assert.equal(canUseLegacyFallback(url), false);
  }
});

test("search links restore a record or place role without widening the result set", () => {
  const base = readRoute("?view=map&q=Vienna&scope=search&searchPlaceRole=creation");
  assert.equal(base.searchPlaceRole, "creation");
  assert.deepEqual(readRoute(routeQuery(base)), base);
  const object = readRoute("?view=explorer&q=Vienna&scope=search&record=ab123");
  assert.equal(object.record, "ab123");
  assert.deepEqual(readRoute(routeQuery(object)), object);
  assert.equal(readRoute("?view=explorer&q=Vienna&record=ab123").record, null);
});
