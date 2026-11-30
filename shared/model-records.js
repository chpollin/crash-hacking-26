import { matchesPart, roleIndexIn, slugOf } from "./state.js";

/** Filter records with model evidence by their catalogue year, collection and place evidence. */
export function filterModelRecords(records, f) {
  return records.filter((record) => {
    if (!matchesPart(f.teil, !!record.placement, Number.isFinite(record.y))) return false;
    const slug = slugOf(record.provider);
    if (f.hidden.has(slug) || (f.providers && !f.providers.has(slug))) return false;
    if (f.timeSet && (!Number.isFinite(record.y) || record.y < (f.from ?? -Infinity) || record.y > (f.to ?? Infinity))) return false;
    const places = record.modelEvidence.filter((item) => item.kind === "place" && item.disposition !== "withheld");
    if (record.placement) places.push({ place: record.placement.place, role: record.placement.predicate });
    if (!places.length) return !f.inPlace && f.roles[roleIndexIn(f.roleList, "place")];
    return places.some((item) => (!f.inPlace || f.inPlace.has(item.place)) && f.roles[roleIndexIn(f.roleList, item.role)]);
  });
}
