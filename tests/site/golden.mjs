// Golden harness of the site's counting model: loads site/data/bins.json, computes a fixed set
// of address states with the shared model and the geographic marks, and prints one JSON
// snapshot (cold = from bins.json only, warm = after the bin files the page would load).
// Usage: node tests/site/golden.mjs [out.json]. Refactors compare snapshots before and after.
import { readFile, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const site = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "site");
const mod = (p) => import(pathToFileURL(join(site, p)).href);
const { createModel } = await mod("shared/model.js");
const { configureOrigins, readState, rolesOf } = await mod("shared/state.js");
const { geoMarks } = await mod("geo/units.js");

// The model fetches data/bins/<id>.json relative to the page; here from the file system.
globalThis.fetch = async (url) => {
  try {
    const text = await readFile(join(site, decodeURIComponent(String(url))), "utf8");
    return { ok: true, status: 200, json: async () => JSON.parse(text) };
  } catch {
    return { ok: false, status: 404, json: async () => ({}) };
  }
};

export const GRAZ = "gnd-4021912-4";
export const STATES = {
  default: "",
  onlyRuleLink: "herkunft=t",
  withRuleText: "herkunft=a,t,x",
  onlyDepicted: "rolle=d",
  albertina: "bestand=albertina",
  naturkunde: "naturkunde=1",
  y1850_1899: "von=1850&bis=1899",
  y1855: "von=1855&bis=1855",
  graz: `ort=${GRAZ}`,
  graz1880_1910: `ort=${GRAZ}&von=1880&bis=1910`,
  rabensburg: "ort=gnd-4048115-3",
  teilDatum: "teil=datum",
  teilOrt: "teil=ort",
};
const WINDOWS = { home: [5, 45, 20, 55.5], graz: [15.35, 47.0, 15.55, 47.12] };

const r3 = (x) => (typeof x === "number" ? Math.round(x * 1000) / 1000 : x);
const vec = (a) => a.map(r3);
const obj = (o) => Object.fromEntries(Object.entries(o).sort().map(([k, v]) => [k, r3(v)]));

const raw = JSON.parse(await readFile(join(site, "data", "bins.json"), "utf8"));

function fresh() {
  const data = structuredClone(raw);
  data.bins = data.bins.filter((b) => Object.hasOwn(data.places, b.place) && Array.isArray(b.o));
  configureOrigins(data.meta);
  const roles = rolesOf(data.meta);
  const model = createModel(data, roles);
  return { data, roles, model };
}

function stateOf(query, data, roles, model, win) {
  globalThis.location = { search: `?ansicht=karte${query ? `&${query}` : ""}` };
  const st = readState(data, { roles, years: model.yearDomain(), views: ["karte", "wuerfel", "liste", "ohne-ort"] });
  st.window = [...win];
  return st;
}

function marksOf(m) {
  return {
    level: m.level,
    recordLevel: m.recordLevel,
    units: m.units.map((g) => [g.key, r3(g.n), vec(g.o)]).sort((a, b) => (a[0] < b[0] ? -1 : 1)),
    records: m.records.map((g) => g.key).sort(),
    rings: m.rings.map((g) => [g.key, r3(g.n)]).sort(),
  };
}

function summary(v) {
  const c = v.composition;
  const sum = (a) => a.reduce((x, y) => x + y, 0);
  return {
    composition: obj({ placeDate: c.placeDate, dateOnly: c.dateOnly, placeOnly: c.placeOnly, neither: c.neither }),
    total: r3(c.total ?? c.placeDate + c.dateOnly + c.placeOnly + c.neither),
    approx: !!c.approx,
    originCounts: vec(v.originCounts),
    originApprox: Array.isArray(v.originApprox) ? v.originApprox : !!v.originApprox,
    roleCounts: vec(v.roleCounts),
    roleApprox: Array.isArray(v.roleApprox) ? v.roleApprox : !!v.roleApprox,
    providerCounts: obj(v.providerCounts),
    providerApprox: typeof v.providerApprox === "object" ? obj(v.providerApprox) : !!v.providerApprox,
    specimens: r3(v.specimenCount ?? null),
    band: { placed: r3(sum(v.band.placed.map(sum))), unplaced: r3(sum(v.band.unplaced)), placedUndated: r3(v.band.placedUndated), unplacedUndated: r3(v.band.unplacedUndated) },
    matrix: v.matrix.rows.map((r) => [r.slug, r3(r.total)]),
  };
}

async function run(name, query) {
  const out = {};
  // Cold: what the page shows before any bin file arrives.
  {
    const { data, roles, model } = fresh();
    const st = stateOf(query, data, roles, model, WINDOWS.home);
    out.cold = summary(model.compute(st));
  }
  // Warm: load what the page asks for (model and geographic marks) until nothing is missing.
  const { data, roles, model } = fresh();
  const settle = async (st) => {
    for (let i = 0; i < 10; i++) {
      const v = model.compute(st);
      const m = geoMarks(model, st, v);
      const ids = [...new Set([...v.need, ...m.need])].filter((id) => !model.settled(id));
      if (!ids.length) return { v, m };
      await model.ensure(ids);
    }
    throw new Error(`${name}: loading did not settle`);
  };
  const home = await settle(stateOf(query, data, roles, model, WINDOWS.home));
  out.warm = summary(home.v);
  out.marks = { home: marksOf(home.m) };
  const graz = await settle(stateOf(query, data, roles, model, WINDOWS.graz));
  out.marks.graz = marksOf(graz.m);
  return out;
}

const result = {};
for (const [name, query] of Object.entries(STATES)) result[name] = await run(name, query);
const text = `${JSON.stringify(result, null, 1)}\n`;
if (process.argv[2]) await writeFile(process.argv[2], text);
else process.stdout.write(text);
