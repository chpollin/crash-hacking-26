import { DEFAULT_PLACE_ROLE } from "./selection.js";

export const views = [
  ["collections", "Collections"],
  ["map", "Map"],
  ["cube", "Space-time cube"],
  ["explorer", "Explorer"],
];

const timeAliases = new Set(["time", "timeline", "time-view", "zeit", "zeitansicht", "zeitleiste"]);
const workspaceKeys = new Set(["view", "work", "mode", "from", "to", "von", "bis"]);

export function migrateTimeRoute(search) {
  const params = new URLSearchParams(search);
  if (!timeAliases.has(params.get("view") ?? params.get("ansicht"))) return null;
  params.delete("ansicht");
  params.set("view", "cube");
  return "?" + params;
}

export function usesLegacyRoute(search) {
  const params = new URLSearchParams(search);
  const oldView = params.get("ansicht");
  const view = params.get("view") ?? oldView;
  if (timeAliases.has(view)) return !params.has("work");
  if (oldView || ["karte", "wuerfel", "explore", "list", "liste", "without-place", "ohne-ort"].includes(view)) return true;
  if (!["map", "cube"].includes(view)) return false;
  const keys = [...params.keys()];
  return keys.some(key => !workspaceKeys.has(key))
    || (!params.has("work") && keys.some(key => ["from", "to", "von", "bis"].includes(key)));
}

export function canUseLegacyFallback(search) {
  const params = new URLSearchParams(search);
  return ["map", "cube"].includes(params.get("view")) && [...params.keys()].every(key => key === "view");
}

export function emptyWork() {
  return {
    collections: {}, connection: null, scope: "full", keys: null,
    includeProposed: false, placeRole: DEFAULT_PLACE_ROLE,
  };
}

function stringArray(values) {
  return Array.isArray(values) && values.every(value => typeof value === "string");
}

function readWork(value) {
  if (!value) return emptyWork();
  try {
    const work = JSON.parse(value);
    const collections = work.collections;
    if (!collections || Array.isArray(collections) || typeof collections !== "object"
        || !Object.values(collections).every(types => types === null || stringArray(types))
        || (work.keys != null && !stringArray(work.keys))
        || (work.connection != null && !["type", "place", "person", "period"].includes(work.connection.kind))) {
      return emptyWork();
    }
    return {
      collections,
      connection: work.connection ?? null,
      scope: work.scope === "shared" ? "shared" : "full",
      keys: work.keys ?? null,
      includeProposed: work.includeProposed === true,
      placeRole: typeof work.placeRole === "string" ? work.placeRole : DEFAULT_PLACE_ROLE,
    };
  } catch {
    return emptyWork();
  }
}

function year(value) {
  return /^-?\d+$/.test(value ?? "") && Number.isSafeInteger(Number(value)) ? Number(value) : null;
}

export function readRoute(search, state = {}) {
  const params = new URLSearchParams(search);
  const id = params.get("view") ?? params.get("ansicht");
  const view = timeAliases.has(id) ? "cube" : views.some(([key]) => key === id) ? id : "collections";
  const explicitMode = params.get("mode");
  let from = year(params.get("from") ?? params.get("von"));
  let to = year(params.get("to") ?? params.get("bis"));
  if (from != null && to != null && from > to) [from, to] = [to, from];
  return {
    view,
    work: readWork(params.get("work")),
    previousView: views.some(([key]) => key === state?.previousView) ? state.previousView : null,
    focus: stringArray(state?.focus?.ids) ? state.focus : null,
    mode: view === "explorer" && ["basket", "focus"].includes(explicitMode) ? explicitMode : "all",
    from,
    to,
  };
}

export function routeQuery(route) {
  const params = new URLSearchParams();
  params.set("view", route.view);
  if (Object.keys(route.work.collections).length) params.set("work", JSON.stringify(route.work));
  if (route.view === "explorer" && route.mode !== "all") params.set("mode", route.mode);
  for (const key of ["from", "to"]) {
    if (route[key] !== null) params.set(key, route[key]);
  }
  return "?" + params;
}
