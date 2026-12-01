import assert from "node:assert/strict";
import test from "node:test";
import {
  loadSuggestionLabels, normalizeSearch, searchBucket, searchExcerpt, searchRecords, searchSuggestions,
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
