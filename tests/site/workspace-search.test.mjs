import assert from "node:assert/strict";
import test from "node:test";
import {
  filterProposalSearchRecords, loadSuggestionLabels, normalizeSearch, searchBucket, searchExcerpt, searchRecords, searchSuggestions, umlautSpelling,
} from "../../site/workspace/search-data.js";

const uuid = "ab100000-1234-4321-8314-123400000001";

function fixture(mock) {
  const rows = [
    [uuid, "a", "Two doors", ["photo"], 1901, 1902, [], [], [], ["A-12"], true, true, []],
    ["b", "b", "A-12", [], null, null, [], ["Two"], ["Über die doors"], [], false, false, []],
    ["c", "a", "Glass negative", ["photo"], 1900, 1900, ["Carl der Grosse"], [], [], [], false, false, ["Historic door"]],
    ["d", "b", "Kaiserbild", ["drawing"], 1599, 1605, [], [], ["Ein Bild Karls des Großen (768–814)."], [], true, false, []],
    ["e", "b", null, [], null, null, ["Magnus"], ["Carolus"], [], [], false, false, []],
    ["f", "b", "Carolus Magnus und seine Zeit", [], null, null, [], [], [], [], true, false, []],
  ];
  const variants = ["karl der grosse", "carl der grosse", "carolus magnus", "karls des grossen"];
  const catalog = { buildVersion: "v1", search: {
    schemaVersion: 1, encoding: "tuple-v1", count: rows.length, pageSize: 2,
    terms: {}, pages: ["page-0.json", "page-1.json", "page-2.json"], suggestions: "suggestions.json",
    aliases: Object.fromEntries(variants.map(variant => [variant, variants.filter(label => label !== variant)])),
    aliasLabels: ["Karl der Große", "Carl der Grosse", "Carolus Magnus"],
  } };
  const bodies = { "suggestions.json": { labels: ["Carl Spitzweg", "Carolus Magnus", "Glass negative", "Gláss negative"] } };
  catalog.search.prefixes = { [searchBucket("do")]: "prefix-do.json" };
  bodies["prefix-do.json"] = { words: ["door", "doors"] };
  for (const [term, docs] of Object.entries({
    [uuid]: [0], a: [0, 1], 12: [0, 1], two: [0, 1], doors: [0, 1],
    historic: [2], door: [2],
    "carl der grosse": [2], "carolus magnus": [5], "karls des grossen": [3],
  })) {
    const bucket = searchBucket(term);
    const path = (catalog.search.terms[bucket] ??= `terms-${bucket}.json`);
    bodies[path] ??= { terms: {} };
    bodies[path].terms[term] = docs;
  }
  for (const [i, path] of catalog.search.pages.entries()) {
    bodies[path] = { start: i * 2, objects: rows.slice(i * 2, i * 2 + 2) };
  }
  const fetch = mock.method(globalThis, "fetch", async url => {
    const body = bodies[url.slice(5)];
    return body ? Response.json({ buildVersion: "v1", ...body }) : new Response("", { status: 404 });
  });
  return { catalog, bodies, fetch };
}

test("suffix star expands words and intersects other terms and the working set", async ({ mock }) => {
  const { catalog } = fixture(mock);
  const result = await searchRecords(catalog, { query: "doo*" });
  assert.deepEqual(result.records.map(record => record.id).sort(), [uuid, "b", "c"]);
  const refined = await searchRecords(catalog, { query: "two doo*" }, { allowedIds: new Set(["b", "c"]) });
  assert.deepEqual(refined.records.map(record => record.id), ["b"]);
  assert.equal(searchExcerpt(refined.records[0].match).highlight, "Two");
  assert.equal((await searchRecords(catalog, { query: "zzzzz*" })).records.length, 0);
  for (const query of ["do*", "*door", "doo*rs", "door**"]) {
    await assert.rejects(searchRecords(catalog, { query }), /Put \*/);
  }
  delete catalog.search.prefixes;
  await assert.rejects(searchRecords(catalog, { query: "door*" }), /has no prefix index/);
});

test("proposal searches agree across global, full-text and collection selection, including older exports", async ({ mock }) => {
  const { catalog, bodies } = fixture(mock);
  const row = { id: uuid, collectionId: "a", title: "Two doors", types: ["photo"], time: null, detail: 0 };
  const separate = { ...row, id: "c" };
  const rule = { status: "proposed", origin: "rule" };
  const model = { status: "proposed", origin: "llm" };
  bodies["detail-a.json"] = { objects: {
    [uuid]: { ...row, places: [{ ...model, identity: rule }] },
    c: { ...separate, places: [model, rule] },
  } };
  bodies["proposals-a.json"] = { collectionId: "a", schemaVersion: 1, records: {
    [uuid]: [7, row.title, row.types, null, null, 0],
    c: [3, separate.title, separate.types, null, null, 0],
  } };
  catalog.collections = [{ id: "a", details: ["detail-a.json"], proposalIndex: "proposals-a.json" }];
  const state = { query: "", proposalField: "place", proposalMethod: "both" };
  assert.deepEqual((await searchRecords(catalog, { ...state, query: uuid })).records.map(row => row.id), [uuid]);
  const scope = [separate, row];
  for (const useOlderExport of [false, true]) {
    if (useOlderExport) delete catalog.collections[0].proposalIndex;
    for (const { records, facets } of [await searchRecords(catalog, state),
      await filterProposalSearchRecords(catalog, scope.values(), state)]) {
      assert.deepEqual(records.map(row => row.id), [uuid]);
      assert.equal(facets.collection.get("a"), 1);
    }
    assert.deepEqual((await filterProposalSearchRecords(catalog, scope, { ...state, proposalMethod: "rule" }))
      .records.map(row => row.id), ["c", uuid]);
  }
});

test("exact UUID and source identifiers outrank title and metadata matches", async ({ mock }) => {
  const { catalog, fetch } = fixture(mock);
  const exact = await searchRecords(catalog, { query: uuid.toUpperCase() });
  assert.deepEqual(exact.records.map(record => record.id), [uuid]);
  assert.deepEqual(exact.counts, { explorer: 1, map: 1, cube: 1 });
  assert.equal(fetch.mock.callCount(), 2);
  assert.equal(searchExcerpt(exact.records[0].match).highlight, uuid);
  const source = await searchRecords(catalog, { query: "A-12" });
  assert.deepEqual(source.records.map(record => record.id), [uuid, "b"]);
  assert.equal(searchExcerpt(source.records[0].match).label, "Identifier");
});

test("single-letter searches preserve word boundaries, original spelling and field ranking", async ({ mock }) => {
  const { catalog, bodies } = fixture(mock);
  const [first, second] = bodies["page-0.json"].objects;
  first[2] = "«Ä»";
  second[2] = "Atlas";
  second[8] = ["Bei A–Z"];
  const { records } = await searchRecords(catalog, { query: "a" });
  assert.deepEqual(records.map(row => [row.id, row.match.field, row.match.rank]), [
    [uuid, 1, 1], ["b", 4, 2],
  ]);
  assert.equal(searchExcerpt(records[0].match).highlight, "Ä");
});

test("direct term pages preserve original matching and fall back to postings for compounds", async ({ mock }) => {
  const { catalog, bodies, fetch } = fixture(mock);
  const baseline = await searchRecords(catalog, { query: "Two" });
  const accelerated = { ...catalog, search: { ...catalog.search, direct: {
    two: { count: 2, pageSize: 1, pages: ["direct-0.json", "direct-1.json"] },
  } } };
  for (const [start, row] of bodies["page-0.json"].objects.entries()) {
    bodies[`direct-${start}.json`] = { term: "two", start, objects: [row] };
  }
  const before = fetch.mock.callCount();
  assert.deepEqual(await searchRecords(accelerated, { query: "Two" }), baseline);
  assert.deepEqual(fetch.mock.calls.slice(before).map(call => call.arguments[0]), [
    "data/direct-0.json", "data/direct-1.json",
  ]);
  const cached = fetch.mock.callCount();
  assert.deepEqual((await searchRecords(accelerated, { query: "Two", collection: "a" })).records,
    [baseline.records[0]]);
  assert.equal(fetch.mock.callCount(), cached);
  assert.deepEqual(await searchRecords(accelerated, { query: "Two Doors" }),
    await searchRecords(catalog, { query: "Two Doors" }));
  const beforeReturn = fetch.mock.callCount();
  assert.deepEqual(await searchRecords(accelerated, { query: "Two" }), baseline);
  assert.equal(fetch.mock.callCount() - beforeReturn, 2, "large pages are left to the HTTP cache");

  const unavailable = { ...accelerated };
  bodies["direct-1.json"].start = 0;
  await assert.rejects(searchRecords(unavailable, { query: "Two" }), /Invalid search shard/);
  bodies["direct-1.json"].start = 1;
  assert.deepEqual(await searchRecords(unavailable, { query: "Two" }), baseline);
});

test("aliases retrieve attested phrases and report the original matched field", async ({ mock }) => {
  const { catalog } = fixture(mock);
  for (const query of ["Karl der Große", "Carl der Grosse", "Carolus Magnus"]) {
    const { records } = await searchRecords(catalog, { query });
    assert.deepEqual(new Set(records.map(record => record.id)), new Set(["c", "d", "f"]));
    const mentioned = records.find(record => record.id === "d");
    const excerpt = searchExcerpt(mentioned.match);
    assert.equal(excerpt.label, "Description");
    assert.equal(excerpt.highlight, "Karls des Großen");
    assert.equal(excerpt.before + excerpt.highlight + excerpt.after, "Ein Bild Karls des Großen (768–814).");
    assert.equal(searchExcerpt(records.find(record => record.id === "c").match).label, "Supplied name");
  }
  const fullText = await searchRecords(catalog, { query: "Carolus Magnus", mode: "text" });
  assert.ok(fullText.records.every(({ id }) => id !== "c" && id !== "d"));
});

test("a narrow query preserves the last broad result across scope changes", async ({ mock }) => {
  const { catalog, fetch } = fixture(mock);
  const broad = await searchRecords(catalog, { query: "Karl der Große" });
  assert.ok(broad.records.length > catalog.search.pageSize);
  await searchRecords(catalog, { query: "Two" });
  const before = fetch.mock.callCount();
  // Cached metadata must support a different subset, keeping scores and source excerpts.
  const selected = await searchRecords(catalog, { query: "Karl der Große" }, { allowedIds: new Set(["d"]) });
  assert.equal(selected.records.length, 1);
  assert.equal(selected.records[0], broad.records.find(record => record.id === "d"));
  assert.equal(fetch.mock.callCount(), before);
});

test("the excerpt marks each occurrence in the original spelling", () => {
  const text = "ÖK/Steinfeld/8 und ÖK/Steinfeld/9";
  const excerpt = searchExcerpt({ text, field: 0, phrase: true, pattern: { phrase: "ok" } }, true);
  assert.deepEqual(excerpt.parts.filter(part => part.hit).map(part => part.text), ["ÖK", "ÖK"]);
  assert.equal(excerpt.parts.map(part => part.text).join(""), text);
});

test("compound terms can span metadata fields with an exact title ranked first", async ({ mock }) => {
  const { catalog } = fixture(mock);
  const { records } = await searchRecords(catalog, { query: "Two Doors" });
  assert.deepEqual(records.map(record => record.id), [uuid, "b"]);
  assert.ok(records[0].match.score < records[1].match.score);
  const alt = await searchRecords(catalog, { query: "Historic door" });
  assert.deepEqual(alt.records.map(record => record.id), ["c"]);
  assert.equal(searchExcerpt(alt.records[0].match).highlight, "Historic door");
});

test("working-set IDs restrict hits, facet counts and geography without narrowing the catalogue cache", async ({ mock }) => {
  const { catalog } = fixture(mock);
  const query = { query: "Karl der Große" };
  const selected = await searchRecords(catalog, query, { allowedIds: new Set(["d"]) });
  assert.deepEqual(selected.records.map(row => row.id), ["d"]);
  assert.deepEqual([...selected.facets.collection], [["b", 1]]);
  assert.deepEqual([...selected.facets.type], [["drawing", 1]]);
  assert.deepEqual(selected.counts, { explorer: 1, map: 1, cube: 0 });
  assert.equal((await searchRecords(catalog, query)).records.length, 3);
  assert.equal((await searchRecords(catalog, query, { allowedIds: new Set() })).records.length, 0);
});

test("collection, type and inclusive dates filter the same records before projection", async ({ mock }) => {
  const { catalog, fetch } = fixture(mock);
  const query = "Carolus Magnus";
  const filtered = await searchRecords(catalog, { query, collection: "b", type: "drawing", from: 1605, to: 1605 });
  assert.deepEqual(filtered.records.map(record => record.id), ["d"]);
  assert.deepEqual(filtered.counts, { explorer: 1, map: 1, cube: 0 });
  assert.deepEqual(Object.fromEntries(filtered.facets.collection), { b: 1 });
  assert.deepEqual(Object.fromEntries(filtered.facets.type), { drawing: 1 });
  const calls = fetch.mock.callCount();
  const undated = await searchRecords(catalog, { query, type: "undetermined", date: "undated" });
  assert.deepEqual(undated.records.map(record => record.id), ["f"]);
  assert.deepEqual(Object.fromEntries(undated.facets.type), { undetermined: 1 });
  assert.deepEqual(Object.fromEntries(undated.facets.date), { undated: 1 });
  assert.equal(fetch.mock.callCount(), calls, "refining the same query needs no shard requests");
});

test("a missing or stale search shard fails as unavailable and can be retried", async ({ mock }) => {
  const { catalog, bodies } = fixture(mock);
  const zero = await searchRecords(catalog, { query: "not-in-the-index" });
  assert.deepEqual(zero.records, []);
  const page = catalog.search.pages[0];
  const original = bodies[page];
  delete bodies[page];
  await assert.rejects(searchRecords(catalog, { query: uuid }), /Search request failed/);
  bodies[page] = { ...original, buildVersion: "stale" };
  await assert.rejects(searchRecords(catalog, { query: uuid }), /Invalid search shard/);
  bodies[page] = original;
  assert.equal((await searchRecords(catalog, { query: uuid })).records[0].id, uuid);
});

test("corpus suggestions preserve source spelling and avoid duplicate normalization", async ({ mock }) => {
  const { catalog, fetch } = fixture(mock);
  assert.deepEqual(searchSuggestions(catalog, "Car"), ["Carl der Grosse"]);
  const labels = await loadSuggestionLabels(catalog);
  assert.deepEqual(searchSuggestions(catalog, "Car", labels), ["Carl der Grosse", "Carl Spitzweg"]);
  assert.deepEqual(searchSuggestions(catalog, "Gl", labels), ["Glass negative"]);
  assert.equal(normalizeSearch("𝑲arl der GROSSE"), "karl der grosse");
  assert.equal(fetch.mock.callCount(), 1);
});

test("A query without results can be spelled with umlauts", () => {
  assert.equal(umlautSpelling("Muerzzuschlag"), "Mürzzuschlag");
  assert.equal(umlautSpelling("Oesterreich"), "Österreich");
  assert.equal(umlautSpelling("Graz"), null);
});
