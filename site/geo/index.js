/**
 * The geographic view: registers Map and Cube with the shared shell
 * (../shared/views.js). Map and Cube are two camera positions of one canvas figure, so a
 * switch between them turns the camera instead of rebuilding it.
 * The figure aggregates the shared model's bins into display units under semantic zoom
 * (units.js, zoom.js).
 */
import { h, icon, num } from "../shared/dom.js";
import { HOME_WINDOW, filterDefaults } from "../shared/state.js";
import { registerView } from "../shared/views.js";
import { createCube } from "./cube.js";
import { windowAround } from "./projection.js";
import { binsOfUnit, cubeRecords, geoMarks } from "./units.js";
import { LEVELS, levelOf, unitMapper, unitPlace } from "./zoom.js";

let fig = null;
const EXTENT_HISTORY_LIMIT = 20;
const sameExtent = (a, b) => a.every((value, i) => Math.abs(value - b[i]) < 1e-9);

/** Resolve a unit or one cube cell against the same filtered bins that draw the marks. */
export function selectedBins(model, key, state, v) {
  const bins = binsOfUnit(model, key, state, v);
  return state.openDecade == null ? bins : bins.filter((id) => model.binSpan(id)?.y0 === state.openDecade);
}

export function resolveGeoOpen(model, key, state, v) {
  return { placeId: unitPlace(key), binIds: v ? selectedBins(model, key, state, v) : [], decade: state.openDecade, somewhere: String(key).startsWith("in:") };
}

function createGeoFigure(ctx) {
  const { model, store } = ctx;
  const state = store.state;
  let mode = "karte";
  let marks = null;
  let recordMarks = [];
  let lastV = null;
  let outsideSummary = "";
  const previousExtents = [];
  let lastGesture = null;

  const cube = createCube({
    model,
    onOpen: (g, el) => openMark(g, el),
    onWindow: setWindow,
    onHome: () => home(),
    onOutsideChange(summary) {
      outsideSummary = summary;
      if (mode === "karte" && cube.element.isConnected) ctx.setOutsideSummary?.(summary);
    },
  });
  // An empty map says whether the selection has records elsewhere (without place) and leads there.
  const noteText = h("p");
  const toExplore = h("button", { type: "button", class: "text-btn", text: "Explore by collection and time",
    onclick: () => ctx.show("explore", { teil: "unplaced" }),
  });
  const reset = h("button", { type: "button", class: "text-btn", text: "Reset filters", onclick: () => store.set(filterDefaults(state)).then(() => cube.host.focus()) });
  const note = h("div", { class: "stage-note", hidden: true }, h("div", { class: "note-line" }, noteText, toExplore, reset));
  const stage = h("div", { class: "stage" }, cube.element, note);
  const level = h("p", { class: "map-grouping", "aria-live": "polite" });
  const tool = (name, label, onclick, cls = null) => h("button", { type: "button", class: `icon-btn ${cls ?? ""}`, "aria-label": label, "data-tip": label, onclick }, icon(name));
  const backButton = h("button", {
    type: "button", class: "icon-btn extent-back", text: "Back",
    "aria-label": "Back to previous extent", "data-tip": "Back to previous extent",
    "aria-disabled": "true", onclick: previousExtent,
  });
  const tools = h(
    "div",
    { class: "map-tools" },
    backButton,
    tool("plus", "Zoom in", () => cube.zoomBy(0.7), "zoom-btn"),
    tool("minus", "Zoom out", () => cube.zoomBy(1 / 0.7), "zoom-btn"),
    tool("home", "Return to Europe", () => home()),
  );
  const element = h("div", { class: "geo" }, stage, h("div", { class: "map-overlay" }, level, tools));
  cube.setWindow(state.window);

  function applyWindow(win) {
    cube.setWindow(win);
    store.set({ window: win });
  }
  function setWindow(win, gesture = null) {
    if (sameExtent(state.window, win)) return;
    if (gesture === null || gesture !== lastGesture) {
      previousExtents.push(state.window);
      if (previousExtents.length > EXTENT_HISTORY_LIMIT) previousExtents.shift();
      backButton.setAttribute("aria-disabled", "false");
    }
    lastGesture = gesture;
    applyWindow(win);
  }
  function previousExtent() {
    const win = previousExtents.pop();
    if (!win) return;
    lastGesture = null;
    backButton.setAttribute("aria-disabled", String(previousExtents.length === 0));
    applyWindow(win);
  }
  function home() {
    setWindow([...HOME_WINDOW]);
    cube.snapTo(mode);
  }

  function openMark(g, el) {
    if (g.kind === "year") {
      ctx.open({ bin: g.bin, year: g.year, opener: el });
      return;
    }
    if (g.ring) {
      // A proposal ring opens its records' own unit and selects the first record, so the line shows.
      if (!g.recs?.length) return;
      const unitOf = unitMapper(model.places, levelOf(state.window));
      const first = g.recs[0];
      const span = model.binSpan(first.bin);
      if (span) ctx.open({ offen: unitOf(span.place).key, rec: first.id, opener: el });
      return;
    }
    const decade = g.kind === "cell" ? g.y0 : mode === "wuerfel" && g.bin ? model.binSpan(g.bin)?.y0 : null;
    ctx.open({ offen: g.unitKey, decade, rec: g.kind === "record" ? g.rec.id : null, opener: el });
  }

  /** The selected record's proposal, as a line from its mark to the proposal ring. */
  function linkOf(v) {
    if (!state.rec || !marks) return null;
    const ids = state.openPlace ? selectedBins(model, state.openPlace, state, v) : state.bin ? [state.bin] : [];
    const hit = model.findRecord(ids, state.rec, state.objectType);
    const pr = hit?.rec.proposal;
    if (!pr) return null;
    const unitOf = unitMapper(model.places, marks.level);
    const u = unitOf(hit.place).key;
    const own = `rec:${hit.rec.id}`;
    const record = recordMarks.find(r => r.key === own || r.recordIds?.has(hit.rec.id));
    const fromKey = mode === "karte" ? u : record?.key ?? `${u}@${hit.y0}`;
    return { fromKey, toKey: `ring:${unitOf(pr.place).key}` };
  }

  return {
    mount(container, view) {
      mode = view;
      container.replaceChildren(element);
      ctx.setOutsideSummary?.(view === "karte" ? outsideSummary : "");
      cube.snapTo(view);
    },
    unmount() {
      ctx.setOutsideSummary?.("");
      element.remove();
    },
    update(st, v) {
      lastV = v;
      marks = geoMarks(model, st, v);
      recordMarks = mode === "wuerfel" ? cubeRecords(marks.records) : [];
      model.ensure(marks.need)?.then(ctx.refresh);
      const grouping = LEVELS[marks.level].label.toLowerCase();
      const label = mode === "wuerfel" && recordMarks.length
        ? "Markers by place and year"
        : `Markers by ${grouping}`;
      if (level.textContent !== label) level.textContent = label;
      const empty = !marks.units.length && !marks.records.length && !marks.rings.length;
      note.hidden = !empty;
      if (empty) {
        const elsewhere = v.composition.dateOnly + v.composition.neither;
        noteText.textContent = elsewhere > 0 ? `${num(elsewhere)} ${elsewhere === 1 ? "record" : "records"} without a place.` : "No records match this selection.";
        toExplore.hidden = !(elsewhere > 0);
        reset.hidden = elsewhere > 0;
      }
      cube.setData({
        units: marks.units,
        mapUnits: marks.mapUnits,
        cells: marks.cells,
        records: recordMarks,
        rings: marks.rings,
        level: marks.level,
        recordLevel: marks.recordLevel,
        dim: v.dim,
        openBin: st.bin,
        openYear: st.year,
        openUnit: st.openPlace,
        openDecade: st.openDecade,
        openBins: st.openPlace ? new Set(selectedBins(model, st.openPlace, st, v)) : null,
        openRec: st.rec,
        from: st.from,
        to: st.to,
        timeStart: v.filter.axisFrom,
        link: linkOf(v),
      });
    },
    resolveOpen(key, st, v = lastV) {
      return resolveGeoOpen(model, key, st, v);
    },
    zoomToPlace(id) {
      const p = model.places[id];
      if (p) setWindow(windowAround(p));
    },
    /** Move the window so the place is its centre, keeping its size (and so the zoom level). */
    centerOn(id) {
      const p = model.places[id];
      if (!p) return;
      const [lon0, lat0, lon1, lat1] = state.window;
      const [hw, hh] = [(lon1 - lon0) / 2, (lat1 - lat0) / 2];
      const next = [p.lon - hw, p.lat - hh, p.lon + hw, p.lat + hh];
      if (next[0] >= -180 && next[2] <= 180 && next[1] >= -85 && next[3] <= 85) setWindow(next);
    },
    focusTarget: () => cube.host,
  };
}

for (const [id, label] of [
  ["karte", "Map"],
  ["wuerfel", "Space-time cube"],
]) {
  registerView({
    id,
    label,
    mount(container, ctx) {
      fig ??= createGeoFigure(ctx);
      fig.mount(container, id);
    },
    // The next view may be geographic too: the figure stays alive, only its element leaves.
    unmount: () => fig?.unmount(),
    update: (state, v) => fig?.update(state, v),
    resolveOpen: (key, state, v) => fig?.resolveOpen(key, state, v),
    zoomToPlace: (placeId) => fig?.zoomToPlace(placeId),
    centerOn: (placeId) => fig?.centerOn(placeId),
    focusTarget: () => fig?.focusTarget(),
  });
}
