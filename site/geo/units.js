/**
 * The marks of the geographic view under semantic zoom (site/DESIGN.md "Semantic zoom"): the
 * shared model's shown bins aggregated into display units of the window's level (Map), into
 * units and decades (Cube), or, once the window holds at most RECORD_MAX records, into single
 * records. Counts and origin vectors come from the bins on the fly; there are no extra files.
 */
import { startYearLabel } from "../shared/dom.js";
import { OI, ORIGINS, placementIndex } from "../shared/state.js";
import { RECORD_MAX, levelOf, unitMapper, unitPlace } from "./zoom.js";

const zeros = () => ORIGINS.map(() => 0);

/** Coincident records share one cube mark at their exact placement and start year. */
export function cubeRecords(records) {
  const byBinYear = new Map();
  for (const record of records) {
    const key = `${record.bin}@${record.year}`;
    const group = byBinYear.get(key);
    if (group) group.push(record);
    else byBinYear.set(key, [record]);
  }
  return [...byBinYear.entries()].map(([key, group]) => {
    const [first] = group;
    if (group.length === 1) return { ...first, place: first.own };
    const o = zeros();
    const spans = new Map();
    let ok = 0;
    for (const g of group) {
      g.o.forEach((count, index) => (o[index] += count));
      ok += g.ok;
      for (const span of g.spans) spans.set(span.join(","), span);
    }
    return {
      ...first, key: `year:${key}`, kind: "year", place: first.own,
      rec: null, recordIds: new Set(group.map(g => g.rec.id)),
      n: group.length, o, ok, spans: [...spans.values()], dateLabel: startYearLabel(first.year, group.map(g => g.rec)),
    };
  });
}

/**
 * @param {any} model  the shared model
 * @param {any} state  the page state
 * @param {any} v      model.compute(state)
 * @returns {{level: number, recordLevel: boolean, need: string[], mapUnits: any[], units: any[], cells: any[], records: any[], rings: any[]}}
 */
export function geoMarks(model, state, v) {
  const { places, proposals, binYears } = model;
  const level = levelOf(state.window);
  const unitOf = unitMapper(places, level);
  const [wl0, wb0, wl1, wb1] = state.window;
  const inWin = (key) => {
    const p = places[key];
    return !!p && p.lon >= wl0 && p.lon <= wl1 && p.lat >= wb0 && p.lat <= wb1;
  };
  let inWindowN = 0;
  const winBins = [];
  for (const e of v.binVecs)
    if (inWin(e.b.place)) {
      inWindowN += e.n;
      winBins.push(e.b);
    }
  // Record level: the window holds few records; their bin files are loaded and each is drawn.
  const wantRecords = inWindowN > 0 && inWindowN <= RECORD_MAX;
  const need = wantRecords ? winBins.filter((b) => !model.settled(b.id)).map((b) => b.id) : [];
  // A bin whose file did not load stays an aggregate mark next to the single records.
  const recordLevel = wantRecords && need.length === 0;

  const units = new Map();
  const mapUnits = new Map();
  const cells = new Map();
  const records = [];
  const ringBy = new Map();
  const llmOn = OI.agent >= 0 && state.origins[OI.agent];
  const acc = (map, key, init, b, e, y) => {
    let g = map.get(key);
    if (!g) {
      g = { ...init, key, o: zeros(), ok: 0, n: 0, approx: false, bins: [], y: 0, y0: b.y0, y1: b.y1, year: null, spans: [] };
      map.set(key, g);
    }
    e.o.forEach((x, k) => (g.o[k] += x));
    g.ok += e.ok;
    g.n += e.n;
    g.approx ||= e.approx;
    g.y += y * e.n;
    g.y0 = Math.min(g.y0, b.y0);
    g.y1 = Math.max(g.y1, b.y1);
    if (!g.bins.includes(b.id)) g.bins.push(b.id);
  };
  const ringAt = (prPlace, y, n, ok, rec) => {
    const u = unitOf(prPlace);
    const key = `ring:${u.key}`;
    let r = ringBy.get(key);
    if (!r) {
      r = { key, kind: "unit", ring: true, unitKey: u.key, place: u.place, somewhere: u.somewhere, n: 0, ok: 0, o: zeros(), y: 0, y0: y, y1: y, year: null, recs: [], bins: [], spans: [] };
      ringBy.set(key, r);
    }
    r.n += n;
    r.ok += ok;
    r.y += y * n;
    r.y0 = Math.min(r.y0, y);
    r.y1 = Math.max(r.y1, y);
    if (rec) {
      r.recs.push(rec);
      if (!r.bins.includes(rec.bin)) r.bins.push(rec.bin);
    }
  };

  for (const e of v.binVecs) {
    const { b, recs } = e;
    const u = unitOf(b.place);
    const mid = (b.y0 + b.y1 + 1) / 2;
    const unit = { kind: "unit", unitKey: u.key, place: u.place, somewhere: u.somewhere };
    acc(mapUnits, u.key, unit, b, e, mid);
    if (recs && llmOn)
      for (const rec of recs) {
        // A finer LLM proposal that does not position the record: a hollow ring at its unit.
        const pr = rec.proposal;
        if (pr && Object.hasOwn(places, pr.place) && pr.status !== "rejected") ringAt(pr.place, Number.isFinite(rec.y) ? rec.y : b.y0, 1, pr.humanVerified ? 1 : 0, { bin: b.id, id: rec.id, year: rec.y });
      }
    if (recordLevel && recs && inWin(b.place)) {
      for (const rec of recs) {
        const pl = rec.placement ?? {};
        const k = placementIndex(pl);
        const one = zeros();
        if (k >= 0) one[k] = 1;
        const y = Number.isFinite(rec.y) ? rec.y : b.y0;
        const spans = Number.isFinite(rec.begin) && Number.isFinite(rec.end) && rec.end > rec.begin ? [[rec.begin, rec.end, k]] : [];
        records.push({ key: `rec:${rec.id}`, kind: "record", rec, unitKey: u.key, place: u.place, own: b.place, somewhere: u.somewhere, bin: b.id, bins: [b.id], n: 1, o: one, ok: k === OI.agent && pl.humanVerified ? 1 : 0, approx: false, y, y0: y, y1: y, year: y, spans });
      }
      continue;
    }
    acc(units, u.key, unit, b, e, mid);
    acc(cells, `${u.key}@${b.y0}`, { kind: "cell", unitKey: u.key, place: u.place, somewhere: u.somewhere }, b, e, mid);
  }
  // Without loaded records, the export's proposal list stands in (filled under the trusted rule).
  if (llmOn && v.typeProposals)
    for (const proposal of v.typeProposals) ringAt(proposal.place, proposal.y, proposal.n, 0, null);
  else if (llmOn && !v.binVecs.some((e) => e.recs))
    for (const p of proposals)
      if ((!v.filter.inPlace || v.filter.inPlace.has(p.place)) && (v.filter.to === null || p.y0 <= v.filter.to) && (v.filter.from === null || p.y0 + binYears - 1 >= v.filter.from)) ringAt(p.place, p.y0 + binYears / 2, p.n, 0, null);

  const mean = (g) => ({ ...g, y: g.y / (g.n || 1) });
  return { level, recordLevel, need, mapUnits: [...mapUnits.values()].map(mean), units: [...units.values()].map(mean), cells: [...cells.values()].map(mean), records, rings: [...ringBy.values()].map(mean) };
}

/**
 * Shown bins whose place maps to a unit at the window's level (the drawer of an opened unit);
 * an "somewhere in" unit holds only the records placed exactly at its coarse place. A unit key
 * from another level falls back to the place and everything within it.
 * @param {any} v  model.compute(state)
 * @returns {string[]} bin ids
 */
export function binsOfUnit(model, unitKey, state, v) {
  const { places } = model;
  const unitOf = unitMapper(places, levelOf(state.window));
  const shown = v.binVecs.map((e) => e.b);
  const hit = shown.filter((b) => unitOf(b.place).key === unitKey);
  if (hit.length) return hit.map((b) => b.id);
  const place = unitPlace(unitKey);
  if (String(unitKey).startsWith("in:")) return shown.filter((b) => b.place === place).map((b) => b.id);
  return shown.filter((b) => b.place === place || (places[b.place]?.within ?? []).includes(place)).map((b) => b.id);
}


