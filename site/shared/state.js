/**
 * The facets of the page and their place in the address. Every change replaces the history
 * entry (history.replaceState), so a link reproduces the view, including an opened mark and
 * record, and the back button leaves the page instead of stepping through its settings.
 *
 * Address: ansicht (a registered view id, absent = the first one), teil (karte|datum|ort|weder: the
 * chosen part of the composition bar, absent = all), herkunft (i,a,l,t,x; absent = the default:
 * Normdatei and Link durch Regel), rolle
 * (role codes; absent = every role but the publication place), von, bis (years), bestand
 * (provider slugs, absent = all), naturkunde=1 (show the natural history specimens, hidden by
 * default), ort (place filter, a place key), offen (place opened in the Karte view; `ort` is
 * the filter, so the opened place has its own key), bin (opened bin id, Würfel and Liste), jahr
 * (year of an opened place-year mark),
 * rec (record id), fenster (lon0,lat0,lon1,lat1 of the map window, absent = Central Europe).
 */

/**
 * Origins of a placement by their key in meta.originOrder; the glyph is the key of the marks:
 * filled (institution), blue with a ring (authority), hollow dashed in the LLM colour (LLM
 * proposal), a solid aqua ring (a rule linked the source's place label to the authority), a
 * dotted aqua ring (a rule found the place in text).
 * - Institution has no chip: the coordinate counts in the weakest-origin chain, so no placement
 *   is institution (plan.md › Placement origin); the drawer still names what the institution
 *   delivered.
 * - LLM proposals and places from text are off by default (PRINCIPLES-01); their chips bring
 *   them in.
 */
const ORIGIN_INFO = {
  institution: { code: "i", label: "Institution", glyph: "inst", chip: false },
  authority: { code: "a", label: "Normdatei", glyph: "auth", title: "Ort aus einem Normdatei-Eintrag (GND, GeoNames, Wikidata)" },
  agent: { code: "l", label: "LLM-Vorschlag", glyph: "llm", off: true, title: "Ein Sprachmodell hat den Ort im Text gefunden, ungeprüft" },
  ruleLink: { code: "t", label: "Link durch Regel", glyph: "ruleLink", title: "Ortsangabe der Institution, per Regel mit der Normdatei verknüpft, ungeprüft" },
  ruleText: { code: "x", label: "Ort aus Text", glyph: "rule", off: true, title: "Eine Regel hat den Ortsnamen in Titel oder Beschreibung gefunden, ungeprüft" },
};
const DEFAULT_ORIGIN_ORDER = ["institution", "authority", "agent"];
// Export keys to interface keys; `rule` of an export before the split counts as text.
const ORIGIN_KEY = { "llm-agent": "agent", "rule-link": "ruleLink", "rule-text": "ruleText", rule: "ruleText" };
/**
 * The origins in the order of a bin's `o` counts. Filled once from the data by
 * configureOrigins before anything else reads it; every module indexes origins through it.
 */
export const ORIGINS = [];
/** Index of each origin key in ORIGINS, -1 when the export has no such origin. */
export const OI = { institution: -1, authority: -1, agent: -1, ruleLink: -1, ruleText: -1 };

/** The origins shown without any filter: all except those marked off (the text rule). */
export const originDefault = () => ORIGINS.map((o) => !o.off);

export function configureOrigins(meta) {
  const order = (Array.isArray(meta.originOrder) && meta.originOrder.length ? meta.originOrder : DEFAULT_ORIGIN_ORDER).map((k) => ORIGIN_KEY[k] ?? k);
  ORIGINS.splice(0, ORIGINS.length, ...order.map((key, i) => ({ key, ...(ORIGIN_INFO[key] ?? { code: `o${i}`, label: key, glyph: "inst" }) })));
  for (const k of Object.keys(OI)) OI[k] = order.indexOf(k);
}

/** Place roles by their key in meta.roleOrder; the order itself always comes from the data. */
const ROLE_INFO = {
  depicted: { code: "d", label: "dargestellt", pred: "depictedPlace" },
  creation: { code: "e", label: "entstanden", pred: "creationPlace" },
  current: { code: "a", label: "aufbewahrt", pred: "currentPlace" },
  unassigned: { code: "o", label: "ohne Rolle", pred: "place" },
  // Publication places (Wienbibliothek) are their own layer, off until the reader turns it on.
  publication: { code: "p", label: "Erscheinungsort", pred: "publicationPlace", off: true },
};
const DEFAULT_ROLE_ORDER = ["depicted", "creation", "current", "unassigned"];

/** Roles in the order of a bin's `r` counts, from meta.roleOrder. */
export function rolesOf(meta) {
  const order = Array.isArray(meta.roleOrder) && meta.roleOrder.length ? meta.roleOrder : DEFAULT_ROLE_ORDER;
  return order.map((key, i) => ({ key, ...(ROLE_INFO[key] ?? { code: `r${i}`, label: key, pred: key }) }));
}

/** Parts of the composition bar: four disjoint parts of all records (meta.composition). */
export const PARTS = [
  { code: "karte", key: "placeDate", label: "Auf der Karte" },
  { code: "datum", key: "dateOnly", label: "Nur Datum" },
  { code: "ort", key: "placeOnly", label: "Nur Ort" },
  { code: "weder", key: "neither", label: "Weder Ort noch Datum" },
];
/** Natural history specimens (decision DECISIONS-02): hidden by default, shown with a chip. */
export const NATURKUNDE_SLUG = "ooe-landes-kultur-gmbh";

/** Default map window, Central Europe (operator's decision): lon 5 to 20, lat 45 to 55.5. */
export const HOME_WINDOW = Object.freeze([5, 45, 20, 55.5]);

/** Index of an origin key (export or interface spelling) in ORIGINS. */
export function originIndex(o) {
  const s = String(o ?? "").replace(/^kp:/, "");
  return ORIGINS.findIndex((x) => x.key === (ORIGIN_KEY[s] ?? s));
}

/** Index of a record's placement in ORIGINS: its `o` slot (originKey), else its origin. */
export const placementIndex = (pl) => originIndex(pl?.originKey ?? pl?.origin);

/** Index of a place role from a predicate; an unknown predicate counts as unassigned. */
export function roleIndexIn(roles, predicate) {
  const s = String(predicate ?? "").replace(/^.*[:/#]/, "");
  const i = roles.findIndex((r) => r.pred === s);
  if (i >= 0) return i;
  const u = roles.findIndex((r) => r.key === "unassigned");
  return u >= 0 ? u : roles.length - 1;
}

/** Provider slug from a record's provider field, which may be a full collection id. */
export const slugOf = (p) => String(p ?? "").replace(/^.*[/:]/, "");

const defaultRoles = (roles) => roles.map((r) => !r.off);

function flags(value, list, fallback) {
  if (value === null) return fallback.slice();
  const set = new Set(value.split(","));
  const on = list.map((x) => set.has(x.code));
  return on.some(Boolean) ? on : fallback.slice();
}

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
 * @param {{roles: any[], years: [number, number], views: string[]}} ctx  roles from rolesOf, year
 *   domain of all records, ids of the registered views (the first is the default)
 */
export function readState(data, ctx) {
  const q = new URLSearchParams(location.search);
  const [first, last] = ctx.years;
  const year = (k) => {
    const n = Number(q.get(k));
    return q.get(k) !== null && q.get(k) !== "" && Number.isInteger(n) ? Math.min(last, Math.max(first, n)) : null;
  };
  let from = year("von");
  let to = year("bis");
  if (from !== null && to !== null && from > to) [from, to] = [to, from];
  const known = Object.keys(data.meta.providers ?? {});
  const listed = (q.get("bestand") ?? "").split(",").filter((s) => known.includes(s));
  const binIds = new Set(data.bins.map((b) => b.id));
  const view = q.get("ansicht");
  const jahr = Number(q.get("jahr"));
  const teil = q.get("teil");
  return {
    view: ctx.views.includes(view) ? view : ctx.views[0],
    teil: PARTS.some((p) => p.code === teil) ? teil : null,
    origins: flags(q.get("herkunft"), ORIGINS, originDefault()),
    roles: flags(q.get("rolle"), ctx.roles, defaultRoles(ctx.roles)),
    roleDefault: defaultRoles(ctx.roles),
    roleList: ctx.roles,
    from,
    to,
    providers: listed.length && listed.length < known.length ? new Set(listed) : null,
    naturkunde: q.get("naturkunde") === "1",
    place: Object.hasOwn(data.places, q.get("ort") ?? "") ? q.get("ort") : null,
    // The opened unit of a view: a place key, or `in:<place>` for "irgendwo in" (geographic view).
    openPlace: Object.hasOwn(data.places, (q.get("offen") ?? "").replace(/^in:/, "")) ? q.get("offen") : null,
    bin: binIds.has(q.get("bin") ?? "") && !q.get("offen") ? q.get("bin") : null,
    year: q.get("jahr") !== null && Number.isInteger(jahr) ? jahr : null,
    rec: q.get("rec") || null,
    window: readWindow(q.get("fenster")),
    defaultView: ctx.views[0],
  };
}

// An origin without a chip (institution) never enters the address.
const codes = (on, list, fallback) => (on.every((v, i) => v === fallback[i]) ? null : list.filter((x, i) => on[i] && x.chip !== false).map((x) => x.code).join(","));
const round3 = (v) => String(Math.round(v * 1000) / 1000);

let pendingWrite = 0;
/** Write the state into the address; bursts (dragging the map or the band) write once at the end. */
export function writeState(state) {
  clearTimeout(pendingWrite);
  pendingWrite = setTimeout(() => {
    const p = {
      ansicht: state.view === state.defaultView ? null : state.view,
      teil: state.teil,
      herkunft: codes(state.origins, ORIGINS, originDefault()),
      rolle: codes(state.roles, state.roleList, state.roleDefault),
      von: state.from,
      bis: state.to,
      bestand: state.providers ? [...state.providers].join(",") : null,
      naturkunde: state.naturkunde ? 1 : null,
      ort: state.place,
      offen: state.openPlace,
      bin: state.bin,
      jahr: state.bin ? state.year : null,
      rec: state.bin || state.openPlace ? state.rec : null,
      fenster: state.window.every((v, i) => v === HOME_WINDOW[i]) ? null : state.window.map(round3).join(","),
    };
    // Commas stay literal, so lists and the window read as written (fenster=5,45,20,55.5).
    const query = Object.entries(p)
      .filter(([, v]) => v !== null && v !== undefined && v !== "")
      .map(([k, v]) => `${k}=${encodeURIComponent(String(v)).replace(/%2C/gi, ",")}`)
      .join("&");
    history.replaceState(null, "", `${location.pathname}${query ? `?${query}` : ""}${location.hash}`);
  }, 120);
}

/** Whether any filter narrows the result (view, window, part and opened mark are not filters). */
export function anyFilter(s) {
  return (
    !s.origins.every((v, i) => v === originDefault()[i]) ||
    !s.roles.every((v, i) => v === s.roleDefault[i]) ||
    s.from !== null ||
    s.to !== null ||
    !!s.providers ||
    !!s.place
  );
}

/** Reset the filters, keeping view, window, part, the specimen chip and nothing opened. */
export function resetFilters(s) {
  s.origins = originDefault();
  s.roles = s.roleDefault.slice();
  s.from = null;
  s.to = null;
  s.providers = null;
  s.place = null;
}

/**
 * Slugs hidden under the current state: the specimens unless their chip is pressed. Every count
 * of the page leaves these out.
 */
export function hiddenSlugs(s, meta) {
  return !s.naturkunde && Object.hasOwn(meta.providers ?? {}, NATURKUNDE_SLUG) ? new Set([NATURKUNDE_SLUG]) : new Set();
}
