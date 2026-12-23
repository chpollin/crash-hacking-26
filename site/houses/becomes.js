/**
 * What this tool made of the values of a typical object, read from its processed record.
 *
 * One result per question, in the order of QUESTIONS, and one for the cube, or null where the
 * record holds no value.
 * `made` says whether the tool can use the value. Every result is a proposal of the tool.
 */
import { QUESTIONS } from "./model.js";

/** The columns of the published counts (site/workspace_ledger.py), by question. */
const COLUMN = { what: "objectType", who: "person", where: "place", when: "date" };
/** The states a value can be in, in the order of these counts. The first two can be used. */
const USABLE = 2;

export const cellOf = (row, asked) => row.cells[COLUMN[asked]];

/** The states of a value with their number of objects, without the empty ones. */
export const statesOf = (t, row, asked) => cellOf(row, asked).map((n, k) => ({ label: (k === 0 && t.given[asked]) || (t.states[k] ?? t.unused[asked]), n, made: k < USABLE })).filter(({ n }) => n);

/** The share of the objects of a collection whose value the tool can use. */
export const usable = (row, asked) => cellOf(row, asked).slice(0, USABLE).reduce((sum, n) => sum + n, 0) / row.count;

function years({ start, end }) {
  return start === end ? String(start) : `${start}–${end}`;
}

const READ = {
  what: (t, record) => [...new Set((record.typeEvidence ?? []).map(({ id }) => t.types[id]))].filter(Boolean).join(", "),
  who(t, record, value) {
    const person = (record.people ?? []).find(({ label, identity }) => label === value && identity?.uri);
    return person && (person.identity.uri.includes("/gnd/") ? t.linkedTo.gnd : t.linkedTo.other);
  },
  // Where an object is kept today is no answer to Where, so it is none here either.
  where: (t, record) => (record.places ?? []).some(({ role, lat }) => role !== "current" && Number.isFinite(lat)) && t.onMap,
  when: (t, { time }) => Number.isFinite(time?.start) && [years(time), t.roles[time.role]].filter(Boolean).join(", "),
};

export function resultsOf(t, record, values) {
  const results = QUESTIONS.map((key, i) => {
    if (values[i] === null) return null;
    const text = READ[key](t, record, values[i]);
    return text ? { made: true, text } : { made: false, text: t.unused[key] };
  });
  // The cube needs both, so a given place without coordinates is not enough.
  const [, , where, when] = results;
  const made = Boolean(where?.made && when?.made);
  return [...results, where && when && { made, text: made ? t.inCube : t.unused.cube }];
}
