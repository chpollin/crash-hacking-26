/**
 * View registry: the page has one figure area, and a view is a module that draws its figure
 * there and calls back into the shared selection. Shared parts (sidebar, filter chips,
 * composition bar, time band, drawer, URL state) stay the same whichever view is shown.
 *
 *   registerView({
 *     id,                          // URL value of `ansicht` (the first registered view is the default)
 *     label,                       // word on the view switch (beside the icon named like the id in dom.js)
 *     mount(container, ctx),       // draw into container; ctx is below
 *     unmount(),                   // leave the container to the next view
 *     update(state, v),            // redraw for the state and model.compute(state)
 *     resolveOpen?(key, state, v), // `offen=<key>` → {placeId, binIds, somewhere?} for the drawer
 *     zoomToPlace?(placeId),       // "Hierher zoomen" and the place search, where the view has space
 *     centerOn?(placeId),          // a record selected in the drawer: its place to the centre
 *     focusTarget?(),              // where focus returns when the drawer closes
 *   })
 *
 *   ctx = {
 *     model,                       // shared model (shared/model.js): counts, bins, record files
 *     store: {state, set(patch)},  // the only write: merges, then redraws once per frame (a promise)
 *     open({offen?, bin?, year?, rec?, opener?}), // open records in the drawer
 *     refresh(),                   // redraw without a state change (data arrived), coalesced per frame
 *     show(id),                    // switch to another registered view (e.g. from the empty-map note)
 *   }
 *
 * Views register on import, before the page starts (site/main.js imports them).
 */
const views = [];

export function registerView(view) {
  if (!view || !view.id || views.some((v) => v.id === view.id)) throw new Error(`view ${view?.id} invalid or registered twice`);
  views.push(view);
}

export const listViews = () => views.slice();
export const viewById = (id) => views.find((v) => v.id === id) ?? null;
