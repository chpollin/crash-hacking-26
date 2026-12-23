import { UNKNOWN_TYPE, validTime } from "./selection.js";

export const MISSING = "No information";
export const yearText = (time) => validTime(time)
  ? (time.start === time.end ? String(time.start) : `${time.start}–${time.end}`)
  : MISSING;

export const unclassifiedType = { id: UNKNOWN_TYPE, label: "Unclassified", icon: UNKNOWN_TYPE };

// The same catalogue code can describe a place or a date.
export const placeRoles = {
  depicted: "Depicted place", creation: "Place of creation", current: "Current location",
  publication: "Place of publication", find: "Findspot", production: "Place of production",
  institution: "Institution location",
};
/** Stands wherever a record names a place without saying what the object has to do with it. */
export const UNEXPLAINED_PLACE = "Place mentioned, reason not given";
/** Stands for a place match or a reading of a date that no person has confirmed. */
export const UNCHECKED = "Added by this tool, unchecked";
export const dateRoles = {
  creation: "Creation", publication: "Publication", collecting: "Collecting",
  acquisition: "Acquisition", depicted: "Depicted period", dating: "Dating",
};
export const personRoles = { creator: "Creator", contributor: "Contributor", subject: "Catalogue subject" };
const origins = { institution: "Institution", authority: "Authority record", rule: "Rule", llm: "Model", unknown: "Unknown" };

export const placeRoleName = role => role == null || role === "unknown" ? UNEXPLAINED_PLACE : roleLabel(placeRoles, role);

export function roleLabel(roles, value) {
  if (value === "unknown" || value == null) return "Unspecified role";
  if (value === "any") return "All roles";
  return Object.hasOwn(roles, value) ? roles[value] : value;
}

export function originName(value) {
  return Object.hasOwn(origins, value) ? origins[value] : value ?? "No information";
}
