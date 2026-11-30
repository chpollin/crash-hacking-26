import { levelOf, unitMapper, unitPlace } from "../geo/zoom.js";

/**
 * Shown bins whose place maps to a unit at the window's level (the drawer of an opened unit);
 * an "somewhere in" unit holds only the records placed exactly at its coarse place. A unit key
 * from another level falls back to the place and everything within it.
 * @param {any} v  model.compute(state)
 * @returns {string[]} bin ids
 */
function binsOfUnit(model, unitKey, state, v) {
  const { places } = model;
  const unitOf = unitMapper(places, levelOf(state.window));
  const shown = v.binVecs.map((e) => e.b);
  const hit = shown.filter((b) => unitOf(b.place).key === unitKey);
  if (hit.length) return hit.map((b) => b.id);
  const place = unitPlace(unitKey);
  if (String(unitKey).startsWith("in:")) return shown.filter((b) => b.place === place).map((b) => b.id);
  return shown.filter((b) => b.place === place || (places[b.place]?.within ?? []).includes(place)).map((b) => b.id);
}

/** Resolve a unit or one cube cell against the same filtered bins that draw the marks. */
export function selectedBins(model, key, state, v) {
  const bins = binsOfUnit(model, key, state, v);
  return state.openDecade == null ? bins : bins.filter((id) => model.binSpan(id)?.y0 === state.openDecade);
}

export function resolveGeoOpen(model, key, state, v) {
  return { placeId: unitPlace(key), binIds: v ? selectedBins(model, key, state, v) : [], decade: state.openDecade, somewhere: String(key).startsWith("in:") };
}
