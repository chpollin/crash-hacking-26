/**
 * Labels and IDs are available to the start page, view switch and state parser before the
 * implementation loads. A view provides mount(container, ctx), unmount() and update(state, v).
 * It can also resolve an opened place, zoom or centre on a place, and return its focus target.
 */
const loadGeo = () => import("../geo/index.js");
const loadExplore = () => import("../explore/index.js");
const views = [
  { id: "karte", label: "Map", load: loadGeo, member: "mapView" },
  { id: "wuerfel", label: "Space-time cube", load: loadGeo, member: "cubeView" },
  { id: "explore", label: "Explore", load: loadExplore, member: "exploreView" },
];

const modules = new Map();
export const listViews = () => views.slice();
export const viewById = (id) => views.find(view => view.id === id) ?? null;

export function loadView(view) {
  if (!modules.has(view.load)) modules.set(view.load, view.load());
  return modules.get(view.load).then(module => {
    const implementation = module[view.member];
    if (implementation?.id !== view.id) throw new Error(`Missing implementation for ${view.id}`);
    return implementation;
  });
}
