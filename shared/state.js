/**
 * The facets of the page and their place in the address. Every change replaces the history
 * entry (history.replaceState), so a link reproduces the view, including an opened mark and
 * record, and the back button leaves the page instead of stepping through its settings.
 *
 * Address: view (always written because the bare address is the start page), part (composition
 * part, absent = all), origin and role (comma-separated codes), from and to (years), provider
 * (provider slugs, absent = all), specimens=1 (show natural history specimens), place (filter),
 * open (opened unit), decade (first year of its cube cell), bin (opened place-year bin),
 * year (single year of that bin), record (record id), collection (Explore collection),
 * interval (Explore overview bin), period (exact Explore decade), explore=compare (comparison mode),
 * compare (two provider slugs), units=percent (count by default), compare-part (return scope),
 * edm-type, object-type or missing-type=1 (one object type criterion),
 * window (lon0,lat0,lon1,lat1, absent = Europe). Read older German query keys as aliases.
 */
import { objectTypeIndexPath } from "./object-types.js";

const LEGACY_PARAM = {
  view: "ansicht", part: "teil", origin: "herkunft", role: "rolle",
  from: "von", to: "bis", provider: "bestand", specimens: "naturkunde",
  place: "ort", open: "offen", year: "jahr", record: "rec", window: "fenster",
};
const VIEW_SLUGS = { karte: "map", wuerfel: "cube", explore: "explore" };
const PART_SLUGS = { karte: "map", datum: "date-only", ort: "place-only", weder: "neither", undatiert: "undated", unplaced: "without-place" };

const toSlug = (slugs, id) => (Object.hasOwn(slugs, id) ? slugs[id] : id);
const fromSlug = (slugs, slug) => Object.keys(slugs).find((id) => slugs[id] === slug) ?? slug;

/** Address of a view's entry point, given its registered ID. */
export const viewQuery = (view) => `?view=${encodeURIComponent(toSlug(VIEW_SLUGS, view))}`;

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
  authority: { code: "a", label: "Authority link", glyph: "auth", title: "The record links to a place in GND, GeoNames or Wikidata." },
  agent: { code: "l", label: "Model suggestion", glyph: "llm", off: true, title: "A language model suggested this place." },
  ruleLink: { code: "t", label: "Matched by name", glyph: "ruleLink", title: "A rule matched the recorded place name to an authority entry." },
  ruleText: { code: "x", label: "Found in text", glyph: "rule", off: true, title: "A rule found the name in the title or description." },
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
  depicted: { code: "d", label: "Place depicted", pred: "depictedPlace" },
  creation: { code: "e", label: "Place of creation", pred: "creationPlace" },
  current: { code: "a", label: "Current location", pred: "currentPlace" },
  unassigned: { code: "o", label: "Unspecified role", pred: "place" },
  // Publication places (Wienbibliothek) are their own layer, off until the reader turns it on.
  publication: { code: "p", label: "Place of publication", pred: "publicationPlace", off: true },
};
const DEFAULT_ROLE_ORDER = ["depicted", "creation", "current", "unassigned"];

/** Roles in the order of a bin's `r` counts, from meta.roleOrder. */
export function rolesOf(meta) {
  const order = Array.isArray(meta.roleOrder) && meta.roleOrder.length ? meta.roleOrder : DEFAULT_ROLE_ORDER;
  return order.map((key, i) => ({ key, ...(ROLE_INFO[key] ?? { code: `r${i}`, label: key, pred: key }) }));
}

/** The four composition parts and the combined undated scope. */
export const PARTS = [
  { code: "karte", key: "placeDate", label: "On the map" },
  { code: "datum", key: "dateOnly", label: "Date only" },
  { code: "ort", key: "placeOnly", label: "Place only" },
  { code: "weder", key: "neither", label: "Neither place nor date" },
  { code: "undatiert", label: "Undated" },
  { code: "unplaced", label: "Without a place" },
];
/** Test an object's place and date against the selected Explore scope. */
export function matchesPart(part, placed, dated) {
  switch (part) {
    case "karte": return placed && dated;
    case "datum": return !placed && dated;
    case "ort": return placed && !dated;
    case "weder": return !placed && !dated;
    case "undatiert": return !dated;
    case "unplaced": return !placed;
    default: return true;
  }
}

/** Count the disjoint composition groups included in an active Explore scope. */
export function countInPart(composition, part) {
  if (part === "undatiert") return composition.placeOnly + composition.neither;
  if (part === "unplaced") return composition.dateOnly + composition.neither;
  const key = PARTS.find(entry => entry.code === part)?.key;
  return key ? composition[key] : composition.total;
}

/** Natural history specimens (decision DECISIONS-02): hidden by default, shown with a chip. */
export const NATURKUNDE_SLUG = "ooe-landes-kultur-gmbh";

/** Extent of the bundled European basemap. */
export const HOME_WINDOW = Object.freeze([-25, 34, 60, 72]);

/** Count of an origin key in an origin vector; 0 when the export has no such origin. */
export const countOf = (o, key) => (OI[key] >= 0 ? (o[OI[key]] ?? 0) : 0);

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

function readObjectType(q, meta) {
  if (!objectTypeIndexPath(meta)) return null;
  const edm = q.get("edm-type");
  const source = q.get("object-type");
  if (edm?.trim()) return { kind: "edm", value: edm };
  if (source?.trim()) return { kind: "source", value: source };
  return q.get("missing-type") === "1" ? { kind: "missing", value: null } : null;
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
  const get = (key) => q.get(key) ?? (Object.hasOwn(LEGACY_PARAM, key) ? q.get(LEGACY_PARAM[key]) : null);
  const [first, last] = ctx.years;
  const year = (k) => {
    const value = get(k);
    const n = Number(value);
    return value !== null && value !== "" && Number.isInteger(n) ? Math.min(last, Math.max(first, n)) : null;
  };
  let from = year("from");
  let to = year("to");
  if (from !== null && to !== null && from > to) [from, to] = [to, from];
  const known = Object.keys(data.meta.providers ?? {});
  const listed = (get("provider") ?? "").split(",").filter((s) => known.includes(s));
  const binIds = new Set(data.bins.map((b) => b.id));
  const oldView = get("view");
  const oldWithoutPlace = ["without-place", "ohne-ort"].includes(oldView);
  const view = oldWithoutPlace || ["list", "liste"].includes(oldView) ? "explore" : fromSlug(VIEW_SLUGS, oldView);
  const openedYear = get("year");
  const teil = fromSlug(PART_SLUGS, get("part")) ?? (oldWithoutPlace ? "unplaced" : null);
  const place = get("place");
  const open = get("open");
  const bin = get("bin");
  const openPlace = Object.hasOwn(data.places, (open ?? "").replace(/^in:/, "")) ? open : null;
  const decade = get("decade");
  const origins = flags(get("origin"), ORIGINS, originDefault());
  const modelList = !!(data.meta.modelRecords && view === "explore" && (get("evidence") === "model" || get("list") === "model") && origins[OI.agent]);
  const explore = view === "explore" && !modelList;
  const compareMode = explore && known.length >= 2 && get("explore") === "compare";
  const pair = explore ? (get("compare") ?? "").split(",") : [];
  const comparePair = pair.length === 2 && pair[0] !== pair[1] && pair.every((slug) => known.includes(slug))
    ? pair : compareMode ? known.slice(0, 2) : null;
  const comparePart = fromSlug(PART_SLUGS, get("compare-part"));
  const exploreCollection = explore && !compareMode && known.includes(get("collection")) ? get("collection") : null;
  const interval = exploreCollection ? get("interval") : null;
  const intervalBounds = /^(\d{4,6})-(\d{4,6})$/.exec(interval ?? "");
  const exploreInterval = interval === "before-1400" || (intervalBounds && Number(intervalBounds[2]) >= Number(intervalBounds[1]))
    ? interval : null;
  const period = exploreCollection ? get("period") : null;
  const exploreDecade = period === "undated" ? period : /^-?\d+$/.test(period ?? "") && Number(period) % 10 === 0 ? Number(period) : null;
  const cluster = get("cluster");
  return {
    view: ctx.views.includes(view) ? view : ctx.views[0],
    modelList,
    compareMode,
    comparePair,
    compareUnits: explore && get("units") === "percent" ? "percent" : "count",
    compareReturnPart: comparePair && !compareMode && (comparePart === "all" || PARTS.some(p => p.code === comparePart)) ? comparePart : null,
    cubeAllYears: get("early") === "1",
    exploreCollection, exploreInterval, exploreDecade,
    explorePlace: exploreDecade !== null && (cluster === "unplaced" || Object.hasOwn(data.places, cluster ?? "")) ? cluster : null,
    teil: PARTS.some((p) => p.code === teil) ? teil : null,
    origins,
    roles: flags(get("role"), ctx.roles, defaultRoles(ctx.roles)),
    roleDefault: defaultRoles(ctx.roles),
    roleList: ctx.roles,
    from,
    to,
    providers: listed.length && listed.length < known.length ? new Set(listed) : null,
    objectType: readObjectType(q, data.meta),
    naturkunde: get("specimens") === "1",
    place: Object.hasOwn(data.places, place ?? "") ? place : null,
    // The opened unit of a view: a place key, or `in:<place>` for "somewhere in" (geographic view).
    openPlace: modelList || compareMode ? null : openPlace,
    openDecade: !modelList && !compareMode && openPlace && /^-?\d+$/.test(decade) && data.bins.some((b) => b.y0 === Number(decade)) ? Number(decade) : null,
    bin: !modelList && !compareMode && binIds.has(bin ?? "") && !open ? bin : null,
    year: !compareMode && openedYear !== null && Number.isInteger(Number(openedYear)) ? Number(openedYear) : null,
    rec: compareMode ? null : get("record") || null,
    window: readWindow(get("window")),
  };
}

// An origin without a chip (institution) never enters the address.
const codes = (on, list, fallback) => (on.every((v, i) => v === fallback[i]) ? null : list.filter((x, i) => on[i] && x.chip !== false).map((x) => x.code).join(","));
const round3 = (v) => String(Math.round(v * 1000) / 1000);

let pendingWrite = 0;
/** Write the state into the address; bursts (dragging the map or the band) write once at the end. */
export function writeState(state, { immediate = false } = {}) {
  clearTimeout(pendingWrite);
  const write = () => {
    const explore = state.view === "explore" && !state.modelList;
    const comparing = explore && state.compareMode;
    const p = {
      view: toSlug(VIEW_SLUGS, state.view),
      evidence: state.modelList ? "model" : null,
      early: state.cubeAllYears ? 1 : null,
      collection: explore && !comparing ? state.exploreCollection : null,
      interval: explore && !comparing && state.exploreCollection ? state.exploreInterval : null,
      period: explore && !comparing && state.exploreCollection ? state.exploreDecade : null,
      cluster: explore && !comparing && state.exploreDecade != null ? state.explorePlace : null,
      explore: comparing ? "compare" : null,
      compare: explore && state.comparePair ? state.comparePair.join(",") : null,
      units: explore && state.compareUnits === "percent" ? "percent" : null,
      "compare-part": explore && !comparing && state.comparePair ? toSlug(PART_SLUGS, state.compareReturnPart) : null,
      part: toSlug(PART_SLUGS, state.teil),
      origin: codes(state.origins, ORIGINS, originDefault()),
      role: codes(state.roles, state.roleList, state.roleDefault),
      from: state.from,
      to: state.to,
      provider: state.providers ? [...state.providers].join(",") : null,
      "edm-type": state.objectType?.kind === "edm" ? state.objectType.value : null,
      "object-type": state.objectType?.kind === "source" ? state.objectType.value : null,
      "missing-type": state.objectType?.kind === "missing" ? 1 : null,
      specimens: state.naturkunde ? 1 : null,
      place: state.place,
      open: state.openPlace,
      decade: state.openPlace ? state.openDecade : null,
      bin: state.bin,
      year: state.bin ? state.year : null,
      record: state.bin || state.openPlace || state.modelList || (state.view === "explore" && state.explorePlace) ? state.rec : null,
      window: state.window.every((v, i) => v === HOME_WINDOW[i]) ? null : state.window.map(round3).join(","),
    };
    // Commas stay literal, so lists and the window read as written (window=5,45,20,55.5).
    const query = Object.entries(p)
      .filter(([, v]) => v !== null && v !== undefined && v !== "")
      .map(([k, v]) => `${k}=${encodeURIComponent(String(v)).replace(/%2C/gi, ",")}`)
      .join("&");
    history.replaceState(null, "", `${location.pathname}${query ? `?${query}` : ""}${location.hash}`);
  };
  if (immediate) write();
  else pendingWrite = setTimeout(write, 120);
}

/** The patch that resets every removable filter (the chips above the map), keeping view, window and what is opened. */
export const filterDefaults = (s) => ({ teil: null, naturkunde: false, cubeAllYears: false, origins: originDefault(), roles: s.roleDefault.slice(), from: null, to: null, providers: null, objectType: null, place: null });

/**
 * Slugs hidden under the current state: the specimens unless their chip is pressed. Every count
 * of the page leaves these out.
 */
export function hiddenSlugs(s, meta) {
  return !s.naturkunde && Object.hasOwn(meta.providers ?? {}, NATURKUNDE_SLUG) ? new Set([NATURKUNDE_SLUG]) : new Set();
}
