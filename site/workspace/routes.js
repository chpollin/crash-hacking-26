import { DEFAULT_PLACE_ROLE } from "./selection.js";
import { placeRoles } from "./labels.js";
import { itinerary } from "../itinerary/charlemagne.js";

/** Key, label and the German label, which stands only while the Institutions view is read in German. */
export const views = [
  ["collections", "Collections", "Sammlungen"],
  ["explore", "Explore", "Erkunden"],
  ["map", "Map", "Karte"],
  ["cube", "Space-time cube", "Space Time Cube"],
  ["ledger", "Provenance", "Herkunft"],
  ["institutions", "Institutions", "Häuser"],
];

const timeAliases = new Set(["time", "timeline", "time-view", "zeit", "zeitansicht", "zeitleiste"]);
const searchKeys = ["q", "searchMode", "searchCollection", "searchType", "searchDate", "searchFrom", "searchTo", "searchSort", "scope", "record", "searchPlaceRole", "proposalField", "proposalMethod"];
const workspaceKeys = new Set(["view", "work", "mode", "case", "station", "from", "to", "von", "bis", "unknownPlaceProposals", "geoRole", "geoProposals", "cubeFrom", "cubeTo", "hideCubeCollection", "cubeFloor", "cubeUnplaced", "cubeWriter", "ledgerForm", "ledgerRows", "ledgerState", "ledgerCell", ...searchKeys]);
// The Institutions view checks these values against its own data (site/houses/index.js).
const institutionKeys = ["lang", "ask", "check", "house"];
const searchTargets = ["explore", "map", "cube"];
const itineraryStations = new Set(itinerary.stations.map(({ id }) => id));

export function usesItinerary(view, caseStudy) {
  return caseStudy === "charlemagne" && (view === "map" || view === "cube");
}

export function usesSearchScope(view, requested) {
  return Boolean(requested && searchTargets.includes(view));
}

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
  if (usesItinerary(view, params.get("case"))) return false;
  if (timeAliases.has(view)) return !params.has("work");
  if (oldView || ["karte", "wuerfel", "list", "liste", "without-place", "ohne-ort"].includes(view)) return true;
  if (view === "explore") {
    // A short address opens the current view. Only parameters of the old one lead back to it.
    const old = params.has("scope") ? [] : ["from", "to", "von", "bis", "record"];
    return [...params.keys()].some(key => !workspaceKeys.has(key) || old.includes(key));
  }
  if (!["map", "cube"].includes(view)) return false;
  const keys = [...params.keys()];
  return keys.some(key => !workspaceKeys.has(key))
    || (!params.has("work") && !keys.some(key => searchKeys.includes(key))
      && keys.some(key => ["from", "to", "von", "bis"].includes(key)));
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
  if (!value) return { work: emptyWork(), explicitPlaceRole: false };
  try {
    const work = JSON.parse(value);
    const collections = work.collections;
    if (!collections || Array.isArray(collections) || typeof collections !== "object"
        || !Object.values(collections).every(types => types === null || stringArray(types))
        || (work.keys != null && !stringArray(work.keys))
        || (work.connection != null && !["type", "place", "person", "period"].includes(work.connection.kind))) {
      return { work: emptyWork(), explicitPlaceRole: false };
    }
    return {
      explicitPlaceRole: work.placeRole === "all" || Object.hasOwn(placeRoles, work.placeRole),
      work: {
        collections,
        connection: work.connection ?? null,
        scope: work.scope === "shared" ? "shared" : "full",
        keys: work.keys ?? null,
        includeProposed: work.includeProposed === true,
        placeRole: typeof work.placeRole === "string" ? work.placeRole : DEFAULT_PLACE_ROLE,
      },
    };
  } catch {
    return { work: emptyWork(), explicitPlaceRole: false };
  }
}

function year(value) {
  return /^-?\d+$/.test(value ?? "") && Number.isSafeInteger(Number(value)) ? Number(value) : null;
}

function yearRange(first, last) {
  const from = year(first), to = year(last);
  return from != null && to != null && from > to ? [to, from] : [from, to];
}

function canonicalView(view) {
  if (view === "home" || view === "about") return "home";
  if (view === "search" || view === "explorer") return "explore";
  if (timeAliases.has(view)) return "cube";
  return views.some(([key]) => key === view) ? view : null;
}

export function readRoute(query, state = {}) {
  const params = new URLSearchParams(query);
  const id = params.get("view") ?? params.get("ansicht");
  const view = canonicalView(id) ?? (id || params.has("work") ? "collections" : "home");
  const explicitMode = params.get("mode");
  const [from, to] = yearRange(params.get("from") ?? params.get("von"), params.get("to") ?? params.get("bis"));
  const [searchFrom, searchTo] = yearRange(params.get("searchFrom"), params.get("searchTo"));
  const [cubeFrom, cubeTo] = yearRange(params.get("cubeFrom"), params.get("cubeTo"));
  const proposalField = params.get("proposalField");
  const proposalMethod = params.get("proposalMethod");
  const usesProposals = ["any", "place", "date"].includes(proposalField);
  const search = {
    query: params.get("q") ?? "",
    ...(params.get("searchMode") === "text" && { mode: "text" }),
    ...(["title", "oldest", "newest"].includes(params.get("searchSort")) && { sort: params.get("searchSort") }),
    collection: params.get("searchCollection") ?? "",
    type: params.get("searchType") ?? "",
    date: ["dated", "undated"].includes(params.get("searchDate")) ? params.get("searchDate") : "",
    ...(usesProposals && { proposalField }),
    ...(usesProposals && ["rule", "llm", "both"].includes(proposalMethod) && { proposalMethod }),
    from: searchFrom,
    to: searchTo,
  };
  const searchWithinWork = params.get("scope") === "work-search" && searchTargets.includes(view);
  const shortExplore = id === "explore" && !params.has("scope") && !params.has("work") && !explicitMode;
  const searchScope = usesSearchScope(view, id === "search" || shortExplore || params.get("scope") === "search" || searchWithinWork);
  const searchPlaceRole = params.get("searchPlaceRole");
  const validSearchPlaceRole = searchPlaceRole === "all" || Object.hasOwn(placeRoles, searchPlaceRole);
  const { work, explicitPlaceRole } = readWork(params.get("work"));
  const geographicalView = view === "map" || view === "cube";
  const geographyUsesLegacyRole = searchScope ? validSearchPlaceRole
    : geographicalView && explicitPlaceRole && !params.has("geoProposals");
  const geographyRoles = params.getAll("geoRole").filter(role => Object.hasOwn(placeRoles, role));
  const caseStudy = usesItinerary(view, params.get("case")) ? "charlemagne" : null;
  const requestedStation = params.get("station");
  return {
    view,
    caseStudy,
    station: caseStudy && requestedStation !== "none"
      ? (itineraryStations.has(requestedStation) ? requestedStation : itinerary.defaultStation) : null,
    work,
    previousView: canonicalView(state?.previousView),
    previousSearchScope: state?.previousSearchScope === true,
    focus: stringArray(state?.focus?.ids) ? state.focus : null,
    mode: view === "explore" && ["basket", "focus", "pictures"].includes(explicitMode) ? explicitMode : "all",
    from,
    to,
    unknownPlaceProposals: params.has("unknownPlaceProposals") ? params.get("unknownPlaceProposals") === "1" : null,
    geographyRoles: geographyRoles.length || params.getAll("geoRole").includes("") ? [...new Set(geographyRoles)] : null,
    geographyProposals: params.has("geoProposals") ? params.get("geoProposals") === "1" : null,
    geographyUsesLegacyRole,
    cubeFrom,
    cubeTo,
    cubeFloor: params.get("cubeFloor") === "correspondence" ? "auto"
      : ["auto", "types"].includes(params.get("cubeFloor")) ? params.get("cubeFloor") : "places",
    cubeUnplaced: params.get("cubeUnplaced") === "1",
    hiddenCubeCollections: [...new Set(params.getAll("hideCubeCollection").filter(Boolean))],
    geographyCamera: state?.geographyCamera ?? {},
    search,
    searchScope,
    searchWithinWork,
    searchPlaceRole: searchScope && validSearchPlaceRole
      ? searchPlaceRole : DEFAULT_PLACE_ROLE,
    record: view === "explore" && explicitMode !== "basket" ? params.get("record") : null,
    // The Provenance view validates the state and cell against the aggregate it loads. An
    // earlier `ledgerRows=all` still opens the table, which now lists every collection.
    ledger: view === "ledger" ? {
      form: params.get("ledgerForm") === "table" || params.get("ledgerRows") === "all" ? "table" : null,
      highlight: params.get("ledgerState") || null,
      cell: params.get("ledgerCell") || null,
    } : null,
    institutions: view === "institutions" ? Object.fromEntries(institutionKeys.map(key => [key, params.get(key) || null])) : null,
  };
}

export function routeQuery(route) {
  const params = new URLSearchParams();
  params.set("view", route.view);
  if (usesItinerary(route.view, route.caseStudy)) {
    params.set("case", route.caseStudy);
    if (route.station === null) params.set("station", "none");
    if (itineraryStations.has(route.station) && route.station !== itinerary.defaultStation) params.set("station", route.station);
  }
  if (Object.keys(route.work.collections).length) {
    const work = { ...route.work };
    // Older geographic links used the presence of placeRole as an explicit filter.
    // Keep an implicit default implicit when sharing a newly opened geographic view.
    if (["map", "cube"].includes(route.view) && !route.searchScope
        && !route.geographyUsesLegacyRole && route.geographyProposals == null
        && work.placeRole === DEFAULT_PLACE_ROLE) delete work.placeRole;
    params.set("work", JSON.stringify(work));
  }
  if (route.view === "explore" && route.mode !== "all") params.set("mode", route.mode);
  for (const key of ["from", "to"]) {
    if (route[key] !== null) params.set(key, route[key]);
  }
  if (route.unknownPlaceProposals != null) params.set("unknownPlaceProposals", route.unknownPlaceProposals ? "1" : "0");
  if (route.geographyRoles) {
    for (const role of route.geographyRoles.length ? route.geographyRoles : [""]) params.append("geoRole", role);
  }
  if (route.geographyProposals != null) params.set("geoProposals", route.geographyProposals ? "1" : "0");
  for (const key of ["cubeFrom", "cubeTo"]) {
    if (route[key] != null) params.set(key, route[key]);
  }
  for (const id of route.hiddenCubeCollections ?? []) params.append("hideCubeCollection", id);
  if (["auto", "types"].includes(route.cubeFloor)) params.set("cubeFloor", route.cubeFloor);
  if (route.cubeUnplaced) params.set("cubeUnplaced", "1");
  const search = route.search;
  for (const [key, value] of [
    ["q", search?.query], ["searchMode", search?.mode], ["searchSort", search?.sort],
    ["searchCollection", search?.collection], ["searchType", search?.type],
    ["searchDate", search?.date], ["searchFrom", search?.from], ["searchTo", search?.to],
    ["proposalField", search?.proposalField], ["proposalMethod", search?.proposalField && search.proposalMethod],
  ]) {
    if (value != null && value !== "") params.set(key, value);
  }
  if (usesSearchScope(route.view, route.searchScope)) {
    params.set("scope", route.searchWithinWork ? "work-search" : "search");
    if (route.searchPlaceRole && (route.searchPlaceRole !== DEFAULT_PLACE_ROLE || route.geographyUsesLegacyRole)) {
      params.set("searchPlaceRole", route.searchPlaceRole);
    }
  } else if (route.view === "explore") {
    params.set("scope", "collections");
  }
  if (route.view === "explore" && route.mode !== "basket" && route.record) params.set("record", route.record);
  if (route.view === "ledger" && route.ledger) {
    for (const [key, value] of [["ledgerForm", route.ledger.form], ["ledgerState", route.ledger.highlight], ["ledgerCell", route.ledger.cell]]) {
      if (value) params.set(key, value);
    }
  }
  if (route.view === "institutions") {
    for (const key of institutionKeys) {
      if (route.institutions?.[key]) params.set(key, route.institutions[key]);
    }
  }
  return "?" + params;
}

export function geographyRouteOptions(route, resultsScope) {
  return {
    roles: route.geographyRoles,
    useLegacyRole: route.geographyUsesLegacyRole,
    includeProposed: route.geographyProposals,
    unknownPlaceProposals: route.unknownPlaceProposals,
    from: route.cubeFrom, to: route.cubeTo,
    searchFrom: resultsScope ? route.search.from : null,
    searchTo: resultsScope ? route.search.to : null,
    floor: route.cubeFloor,
    withoutPlace: route.cubeUnplaced,
    hiddenCollections: route.view === "cube" ? route.hiddenCubeCollections : [],
    camera: route.geographyCamera?.[route.view],
    control: route.geographyControl,
  };
}
