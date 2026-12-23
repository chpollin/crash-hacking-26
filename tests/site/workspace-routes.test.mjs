import assert from "node:assert/strict";
import test from "node:test";
import { placeRoles } from "../../site/workspace/labels.js";

import { canUseLegacyFallback, emptyWork, migrateTimeRoute, readRoute, routeQuery, usesLegacyRoute, views } from "../../site/workspace/routes.js";

test("the bare workspace starts at Home with an empty working set", () => {
  const route = readRoute("");
  assert.equal(route.view, "home");
  assert.deepEqual(route.work, emptyWork());
  assert.equal(routeQuery(route), "?view=home");
});

test("Cube year links accept reversed and open bounds like Explore", () => {
  const reversed = readRoute("?view=cube&cubeFrom=1850&cubeTo=1848");
  assert.deepEqual([reversed.cubeFrom, reversed.cubeTo], [1848, 1850]);
  const open = readRoute("?view=cube&cubeFrom=1848");
  assert.deepEqual([open.cubeFrom, open.cubeTo], [1848, null]);
});

test("the former About route opens and serializes as Home", () => {
  const query = "?view=about&q=Karl+der+Gro%C3%9Fe";
  assert.equal(usesLegacyRoute(query), false);
  assert.equal(routeQuery(readRoute(query)), "?view=home&q=Karl+der+Gro%C3%9Fe");
  assert.equal(readRoute("", { previousView: "about" }).previousView, "home");
});

test("the Charlemagne itinerary keeps its station, working set and filters between Map and Cube", () => {
  const work = { ...emptyWork(), collections: { albertina: ["print"] } };
  const query = "?view=map&case=charlemagne&station=ravenna&from=1750&work=" + encodeURIComponent(JSON.stringify(work));
  assert.equal(usesLegacyRoute(query), false);
  assert.equal(usesLegacyRoute("?view=map&case=charlemagne&from=1750"), false);
  const map = readRoute(query);
  assert.equal(map.caseStudy, "charlemagne");
  assert.equal(map.station, "ravenna");
  assert.deepEqual(map.work, work);
  assert.equal(map.from, 1750);
  const cube = { ...map, view: "cube" };
  assert.deepEqual(readRoute(routeQuery(cube)), cube);
  const exit = { ...cube, caseStudy: null, station: null };
  assert.deepEqual(readRoute(routeQuery(exit)), exit);
  assert.equal(routeQuery(readRoute("?view=cube&case=charlemagne&station=unknown")), "?view=cube&case=charlemagne");
  assert.equal(readRoute("?view=cube&case=charlemagne").station, "coronation");
  assert.equal(routeQuery(readRoute("?view=explore&scope=collections&case=charlemagne&station=mainz")), "?view=explore&scope=collections");
  assert.equal(usesLegacyRoute("?view=map&case=unknown"), false);
  assert.equal(routeQuery(readRoute("?view=map&case=unknown")), "?view=map");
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
  const expected = { ...readRoute(""), view: "explore", mode: "basket", work };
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
  for (const search of ["?view=map&open=wien", "?view=cube&role=d", "?view=explore&from=1920", "?view=explore&collection=a", "?ansicht=liste", "?view=cube&from=1920"]) {
    assert.equal(usesLegacyRoute(search), true, search);
  }
  assert.equal(readRoute("?view=explore").searchScope, true);
  for (const search of ["", "?view=explore", "?view=explore&q=Graz", "?view=map", "?view=cube&from=1920&work=%7B%7D", "?view=explorer&mode=basket",
    "?view=explore&scope=collections", "?view=explore&scope=search", "?view=explore&scope=work-search"]) {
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
  for (const view of ["explore", "map", "cube"]) {
    const expected = { ...base, view, searchScope: true };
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
  assert.equal(readRoute("?view=explorer&mode=basket&record=ab123").record, null);
});

test("the navigation exposes one Explore view and earlier links keep their distinct contexts", () => {
  assert.deepEqual(views.map(([view]) => view), ["collections", "explore", "map", "cube", "institutions"]);
  const global = readRoute("?view=search&q=Vienna");
  assert.equal(routeQuery(global), "?view=explore&q=Vienna&scope=search");
  const working = readRoute("?view=explorer&q=Vienna&record=ab123", { previousView: "explorer" });
  assert.equal(working.previousView, "explore");
  assert.equal(routeQuery(working), "?view=explore&q=Vienna&scope=collections&record=ab123");
  assert.deepEqual(readRoute(routeQuery(working), { previousView: "explore" }), working);
  const focus = { ids: ["a", "b"], title: "Vienna" };
  const focused = readRoute("?view=explorer&mode=focus", { focus });
  assert.equal(routeQuery(focused), "?view=explore&mode=focus&scope=collections");
  assert.deepEqual(readRoute(routeQuery(focused), { focus }), focused);
});

test("addresses of the removed Provenance view lead to Institutions without their own parameters", () => {
  for (const query of ["?view=ledger", "?view=ledger&ledgerForm=table&ledgerState=llm&ledgerCell=albertina.place", "?view=ledger&ledgerRows=all"]) {
    assert.equal(usesLegacyRoute(query), false);
    const route = readRoute(query);
    assert.equal(route.view, "institutions");
    assert.equal(routeQuery(route), "?view=institutions");
  }
});

test("work searches preserve every selected collection and facet through Explore, Map and Cube", () => {
  const work = { ...emptyWork(), collections: { a: ["painting"], b: null } };
  const source = readRoute("?view=explore&scope=work-search&q=Vienna&searchType=painting&work=" + encodeURIComponent(JSON.stringify(work)));
  assert.equal(source.searchScope, true);
  assert.equal(source.searchWithinWork, true);
  for (const view of ["explore", "map", "cube"]) {
    const expected = { ...source, view };
    const query = routeQuery(expected);
    assert.equal(new URLSearchParams(query).get("scope"), "work-search");
    assert.equal(usesLegacyRoute(query), false);
    assert.deepEqual(readRoute(query), expected);
  }
});

test("every place role offered by the map survives navigation and reload in the cube", () => {
  for (const role of [...Object.keys(placeRoles), "all"]) {
    const map = readRoute("?view=map&scope=search&q=Revolution&searchPlaceRole=" + role);
    assert.equal(map.searchPlaceRole, role);
    assert.equal(readRoute(routeQuery({ ...map, view: "cube" })).searchPlaceRole, role);
  }
  assert.equal(readRoute("?view=cube&scope=search&searchPlaceRole=invalid").searchPlaceRole, "depicted");
});

test("proposal facets round-trip across result views and clear together", () => {
  for (const view of ["explore", "map", "cube"]) {
    for (const field of ["any", "place", "date"]) {
      for (const method of ["", "rule", "llm", "both"]) {
        const query = new URLSearchParams({ view, scope: "work-search", proposalField: field, proposalMethod: method });
        const route = readRoute(query);
        assert.equal(usesLegacyRoute(query), false);
        assert.equal(route.search.proposalField, field);
        assert.equal(route.search.proposalMethod || "", method);
        assert.deepEqual(readRoute(routeQuery(route)), route);
      }
    }
  }
  for (const invalid of ["proposalMethod=both", "proposalField=role&proposalMethod=rule"]) {
    assert.doesNotMatch(routeQuery(readRoute("?view=explore&scope=collections&" + invalid)), /proposal/);
  }
});

test("geographic layer URLs preserve explicit legacy roles, multiple roles and an empty selection", () => {
  const compact = readRoute("?view=map&work=" + encodeURIComponent(JSON.stringify({ collections: { albertina: null } })));
  assert.equal(compact.geographyUsesLegacyRole, false);
  assert.deepEqual(readRoute(routeQuery({ ...compact, view: "cube" })), { ...compact, view: "cube" });
  const work = { ...emptyWork(), collections: { albertina: null } };
  const url = "?view=cube&work=" + encodeURIComponent(JSON.stringify(work));
  assert.equal(readRoute(url).geographyUsesLegacyRole, true);
  const seeded = readRoute(url + "&geoProposals=1&unknownPlaceProposals=1");
  assert.equal(seeded.geographyUsesLegacyRole, false);
  assert.equal(seeded.unknownPlaceProposals, true);
  assert.equal(seeded.geographyRoles, null);
  for (const roles of [[], ["publication", "creation"]]) {
    const route = { ...seeded, geographyRoles: roles, unknownPlaceProposals: false, geographyProposals: false };
    assert.deepEqual(readRoute(routeQuery(route)), route);
  }
});

test("retired correspondence links restore the collection in the standard cube", () => {
  const work = { collections: { "wienbibliothek-im-rathaus": null } };
  const query = new URLSearchParams({ view: "cube", work: JSON.stringify(work),
    cubeFloor: "correspondence", cubeWriter: "dd456ab9-da68-488c-bb7f-fa0336c07d5b" });
  assert.equal(usesLegacyRoute(query), false);
  const route = readRoute(query);
  assert.equal(route.cubeFloor, "auto");
  assert.deepEqual(route.work.collections, work.collections);
  assert.doesNotMatch(routeQuery(route), /cubeWriter|correspondence/);
});
