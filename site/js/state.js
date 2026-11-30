/**
 * The facets of the page and their place in the address. Every change replaces the history
 * entry (history.replaceState), so a link reproduces the view, including an opened mark and
 * record, and the back button leaves the page instead of stepping through its settings.
 *
 * Address: ansicht (wuerfel|karte|zeit), herkunft (i,a,l; absent = all), rolle (d,e,a,o;
 * absent = all), von, bis (years), bestand (provider slugs, absent = all), ort (place key),
 * bin (opened bin id), jahr (year of an opened place-year mark in point mode), rec (record id),
 * fenster (lon0,lat0,lon1,lat1 of the floor window, absent = Central Europe).
 */

export const ORIGINS = [
  { code: "i", label: "Institution", token: "--origin-inst", cls: "sw-inst" },
  { code: "a", label: "Normdatei", token: "--origin-auth", cls: "sw-auth" },
  { code: "l", label: "LLM-Vorschlag", token: "--origin-agent", cls: "sw-agent" },
];
/** Place roles in the order of a bin's `r` counts. */
export const ROLES = [
  { code: "d", label: "dargestellt", pred: "depictedPlace" },
  { code: "e", label: "entstanden", pred: "creationPlace" },
  { code: "a", label: "aufbewahrt", pred: "currentPlace" },
  { code: "o", label: "ohne Rolle", pred: "place" },
];
export const VIEWS = ["wuerfel", "karte", "zeit"];
/** Default floor window, Central Europe (operator's decision): lon 5 to 20, lat 45 to 55.5. */
export const HOME_WINDOW = Object.freeze([5, 45, 20, 55.5]);

/** Index of a placement origin; `llm-agent` counts as agent. */
export function originIndex(o) {
  const s = String(o ?? "").replace(/^kp:/, "");
  if (s === "institution") return 0;
  if (s === "authority") return 1;
  if (s === "agent" || s === "llm-agent") return 2;
  return -1;
}

/** Index of a place role from a predicate; an unknown predicate counts as „ohne Rolle“. */
export function roleIndex(predicate) {
  const s = String(predicate ?? "").replace(/^.*[:/#]/, "");
  const i = ROLES.findIndex((r) => r.pred === s);
  return i < 0 ? 3 : i;
}

/** Provider slug from a record's provider field, which may be a full collection id. */
export const slugOf = (p) => String(p ?? "").replace(/^.*[/:]/, "");

const flags = (value, list) => {
  if (value === null) return list.map(() => true);
  const set = new Set(value.split(","));
  const on = list.map((x) => set.has(x.code));
  return on.some(Boolean) ? on : list.map(() => true);
};

function readWindow(value) {
  const v = (value ?? "").split(",").map(Number);
  if (v.length !== 4 || !v.every(Number.isFinite)) return [...HOME_WINDOW];
  const [lon0, lat0, lon1, lat1] = v;
  if (!(lon1 > lon0 && lat1 > lat0) || lon0 < -180 || lon1 > 180 || lat0 < -90 || lat1 > 90) return [...HOME_WINDOW];
  return v;
}

/**
 * State from the address, checked against the data so a stale link cannot select what does
 * not exist.
 * @param {any} data  bins.json
 */
export function readState(data) {
  const q = new URLSearchParams(location.search);
  const [first, last] = data.meta.years;
  const year = (k) => {
    const n = Number(q.get(k));
    return q.get(k) !== null && Number.isInteger(n) ? Math.min(last, Math.max(first, n)) : null;
  };
  let from = year("von");
  let to = year("bis");
  if (from !== null && to !== null && from > to) [from, to] = [to, from];
  const known = Object.keys(data.meta.providers ?? {});
  const listed = (q.get("bestand") ?? "").split(",").filter((s) => known.includes(s));
  const binIds = new Set(data.bins.map((b) => b.id));
  const view = q.get("ansicht");
  const jahr = Number(q.get("jahr"));
  return {
    view: VIEWS.includes(view) ? view : "wuerfel",
    origins: flags(q.get("herkunft"), ORIGINS),
    roles: flags(q.get("rolle"), ROLES),
    from,
    to,
    providers: listed.length && listed.length < known.length ? new Set(listed) : null,
    place: Object.hasOwn(data.places, q.get("ort") ?? "") ? q.get("ort") : null,
    bin: binIds.has(q.get("bin") ?? "") ? q.get("bin") : null,
    year: q.get("jahr") !== null && Number.isInteger(jahr) ? jahr : null,
    rec: q.get("rec") || null,
    window: readWindow(q.get("fenster")),
  };
}

const codes = (on, list) => (on.every(Boolean) ? null : list.filter((_, i) => on[i]).map((x) => x.code).join(","));
const round3 = (v) => String(Math.round(v * 1000) / 1000);

/** Write the state into the address. */
export function writeState(state) {
  const p = {
    ansicht: state.view === "wuerfel" ? null : state.view,
    herkunft: codes(state.origins, ORIGINS),
    rolle: codes(state.roles, ROLES),
    von: state.from,
    bis: state.to,
    bestand: state.providers ? [...state.providers].join(",") : null,
    ort: state.place,
    bin: state.bin,
    jahr: state.bin ? state.year : null,
    rec: state.bin ? state.rec : null,
    fenster: state.window.every((v, i) => v === HOME_WINDOW[i]) ? null : state.window.map(round3).join(","),
  };
  // Commas stay literal, so lists and the window read as written in the plan (fenster=5,45,20,55.5).
  const query = Object.entries(p)
    .filter(([, v]) => v !== null && v !== undefined && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(String(v)).replace(/%2C/gi, ",")}`)
    .join("&");
  history.replaceState(null, "", `${location.pathname}${query ? `?${query}` : ""}${location.hash}`);
}

/** Whether any filter narrows the result (the view, window and opened mark are not filters). */
export function anyFilter(s) {
  return !s.origins.every(Boolean) || !s.roles.every(Boolean) || s.from !== null || s.to !== null || !!s.providers || !!s.place;
}

/** Reset the filters, keeping view, window and nothing opened. */
export function resetFilters(s) {
  s.origins = ORIGINS.map(() => true);
  s.roles = ROLES.map(() => true);
  s.from = null;
  s.to = null;
  s.providers = null;
  s.place = null;
}
