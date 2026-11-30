import assert from "node:assert/strict";
import { test } from "node:test";
import { configureOrigins, countInPart, readState, rolesOf, viewQuery, writeState } from "../../site/shared/state.js";

test("the result count follows the selected date and place scope", () => {
  const c = { placeDate: 10, dateOnly: 3, placeOnly: 5, neither: 2, total: 20 };
  assert.equal(countInPart(c, null), 20);
  assert.equal(countInPart(c, "undatiert"), 7);
  assert.equal(countInPart(c, "unplaced"), 5);
  assert.equal(countInPart(c, "weder"), 2);
  assert.equal(countInPart(c, "karte"), 10);
});

const data = {
  meta: {
    originOrder: ["institution", "authority", "llm-agent", "rule-link", "rule-text"],
    roleOrder: ["depicted", "creation", "current", "unassigned", "publication"],
    providers: { albertina: {}, "ooe-landes-kultur-gmbh": {}, "another-provider": {} },
    modelRecords: "model-records.json",
  },
  places: { graz: {}, styria: {} },
  bins: [{ id: "graz-1850", y0: 1850 }],
};
const views = { karte: "map", wuerfel: "cube", explore: "explore" };
configureOrigins(data.meta);
const ctx = { roles: rolesOf(data.meta), years: [1800, 1900], views: Object.keys(views) };

function read(search) {
  globalThis.location = { pathname: "/site/", search, hash: "#detail" };
  return readState(data, ctx);
}

function write(state) {
  return new Promise((resolve) => {
    globalThis.history = { replaceState: (_state, _title, address) => resolve(address) };
    writeState(state);
  });
}

test("canonical entry links open the same views as legacy links", () => {
  for (const [id, slug] of Object.entries(views)) {
    assert.equal(viewQuery(id), `?view=${slug}`);
    assert.equal(read(viewQuery(id)).view, id);
    assert.equal(read(`?ansicht=${id}`).view, id);
  }
  assert.equal(read("?view=list&ansicht=wuerfel").view, "explore");
  assert.equal(read("?view=unknown").view, "karte");
  for (const [id, slug] of Object.entries({ karte: "map", datum: "date-only", ort: "place-only", weder: "neither" })) {
    assert.equal(read(`?part=${slug}`).teil, id);
    assert.equal(read(`?teil=${id}`).teil, id);
  }
});

test("old without-place and model list bookmarks preserve their original scope", async () => {
  const unplaced = new URL(await write(read("?view=without-place")), "https://example.test");
  assert.equal(unplaced.searchParams.get("view"), "explore");
  assert.equal(unplaced.searchParams.get("part"), "without-place");
  const evidence = new URL(await write(read("?view=list&list=model&origin=l&record=pilot")), "https://example.test");
  assert.equal(evidence.searchParams.get("view"), "explore");
  assert.equal(evidence.searchParams.get("evidence"), "model");
  assert.equal(evidence.searchParams.get("record"), "pilot");
  assert.ok(!evidence.searchParams.has("list"));
});

test("retired English and German views rewrite to Explore without losing explicit filters", async () => {
  for (const alias of ["view=list", "ansicht=liste", "view=without-place", "ansicht=ohne-ort"]) {
    const state = read(`?${alias}&part=date-only&provider=albertina&from=1850&to=1859`);
    assert.equal(state.view, "explore");
    assert.equal(state.teil, "datum");
    const address = new URL(await write(state), "https://example.test");
    assert.equal(address.searchParams.get("view"), "explore");
    assert.equal(address.searchParams.get("part"), "date-only");
    assert.deepEqual(read(address.search), state);
  }
});

test("an opened unit and decade survive reload independently of single-year bin links", async () => {
  const state = read("?view=cube&open=graz&decade=1850");
  assert.equal(state.openDecade, 1850);
  assert.equal(state.year, null);
  const address = await write(state);
  assert.deepEqual(read(new URL(address, "https://example.test").search), state);
  assert.equal(read("?ansicht=wuerfel&offen=graz").openDecade, null);
  assert.equal(read("?view=cube&open=graz&decade=oops").openDecade, null);
});

test("shared addresses preserve filters and opened details when rewritten in English", async () => {
  const legacyFilters = "teil=karte&herkunft=a,t,x&rolle=d,p&von=1850&bis=1899&bestand=albertina,ooe-landes-kultur-gmbh&naturkunde=1&ort=graz";
  const filters = "part=map&origin=a,t,x&role=d,p&from=1850&to=1899&provider=albertina,ooe-landes-kultur-gmbh&specimens=1&place=graz";
  const oldMap = `?ansicht=karte&${legacyFilters}&offen=in%3Astyria&rec=record%2F%C3%A4&fenster=15,46,18,49`;
  const newMap = `?view=map&${filters}&open=in%3Astyria&record=record%2F%C3%A4&window=15,46,18,49`;
  const oldCube = `?ansicht=wuerfel&${legacyFilters}&bin=graz-1850&jahr=1850&rec=record%2F%C3%A4`;
  const newCube = `?view=cube&${filters}&bin=graz-1850&year=1850&record=record%2F%C3%A4`;

  for (const [legacy, canonical] of [[oldMap, newMap], [oldCube, newCube]]) {
    const state = read(legacy);
    assert.deepEqual(read(canonical), state);
    const address = await write(state);
    assert.equal(address, `/site/${canonical}#detail`);
    assert.deepEqual(read(new URL(address, "https://example.test").search), state);
  }
});
