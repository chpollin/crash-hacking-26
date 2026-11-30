/**
 * The geographic view: registers Map, Cube and List with the shared shell
 * (../shared/views.js). Map and Cube are two camera positions of one canvas figure, so a
 * switch between them turns the camera instead of rebuilding it; List is its text equivalent.
 * The figure aggregates the shared model's bins into display units under semantic zoom
 * (units.js, zoom.js).
 */
import { h, icon, num } from "../shared/dom.js";
import { HOME_WINDOW, filterDefaults } from "../shared/state.js";
import { registerView } from "../shared/views.js";
import { createCube } from "./cube.js";
import { createList, createModelList } from "./listview.js";
import { windowAround } from "./projection.js";
import { binsOfUnit, cubeRecords, geoMarks } from "./units.js";
import { levelOf, unitMapper, unitPlace } from "./zoom.js";

let fig = null;
/** The zoom level as a breadcrumb, coarse to fine: what one mark counts. */
const CRUMBS = ["Country", "City", "District", "Street"];

/** Resolve a unit or one cube cell against the same filtered bins that draw the marks. */
export function selectedBins(model, key, state, v) {
  const bins = binsOfUnit(model, key, state, v);
  return state.openDecade == null ? bins : bins.filter((id) => model.binSpan(id)?.y0 === state.openDecade);
}

function createGeoFigure(ctx) {
  const { model, store } = ctx;
  const state = store.state;
  let mode = "karte";
  let marks = null;
  let recordMarks = [];
  let lastV = null;
  let outsideSummary = "";

  const cube = createCube({
    model,
    onOpen: (g, el) => openMark(g, el),
    onWindow: (win) => setWindow(win),
    onHome: () => home(),
    onOutsideChange(summary) {
      outsideSummary = summary;
      if (mode === "karte" && cube.element.isConnected) ctx.setOutsideSummary?.(summary);
    },
  });
  // An empty map says whether the selection has records elsewhere (without place) and leads there.
  const noteText = h("p");
  const toList = h("button", { type: "button", class: "text-btn", text: "View by collection and time", onclick: () => ctx.show("ohne-ort") });
  const reset = h("button", { type: "button", class: "text-btn", text: "Reset filters", onclick: () => store.set(filterDefaults(state)).then(() => cube.host.focus()) });
  const note = h("div", { class: "stage-note", hidden: true }, h("div", { class: "note-line" }, noteText, toList, reset));
  const stage = h("div", { class: "stage" }, cube.element, note);
  const list = createList({ model, onOpen: (g, el) => openMark(g, el) });
  const modelList = createModelList({ open: ctx.open, retry: ctx.retryModelRecords, back: () => store.set({ modelList: false, rec: null }).then(() => list.element.focus()) });
  const listWrap = h("div", { class: "list-wrap", hidden: true }, list.element, modelList.element);
  const level = h("p", { class: "level-path", "aria-live": "polite" });
  let levelText = "";
  const tool = (name, label, onclick, cls = null) => h("button", { type: "button", class: `icon-btn ${cls ?? ""}`, "aria-label": label, "data-tip": label, onclick }, icon(name));
  const tools = h(
    "div",
    { class: "map-tools" },
    tool("plus", "Zoom in", () => cube.zoomBy(0.7), "zoom-btn"),
    tool("minus", "Zoom out", () => cube.zoomBy(1 / 0.7), "zoom-btn"),
    tool("home", "Return to Central Europe", () => home()),
  );
  const element = h("div", { class: "geo" }, stage, listWrap, level, tools);
  cube.setWindow(state.window);

  function setWindow(win) {
    cube.setWindow(win);
    // The level and the record level follow the window.
    store.set({ window: win });
  }
  function home() {
    setWindow([...HOME_WINDOW]);
    if (mode !== "liste") cube.snapTo(mode);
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
    const hit = model.findRecord(ids, state.rec);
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
      const isList = view === "liste";
      stage.hidden = isList;
      tools.hidden = isList;
      level.hidden = isList;
      listWrap.hidden = !isList;
      ctx.setOutsideSummary?.(view === "karte" ? outsideSummary : "");
      if (!isList) cube.snapTo(view);
    },
    unmount() {
      ctx.setOutsideSummary?.("");
      element.remove();
    },
    update(st, v) {
      lastV = v;
      modelList.element.hidden = !st.modelList;
      list.element.hidden = st.modelList;
      if (mode === "liste" && st.modelList) {
        modelList.update(v.modelRows, st, v.modelError);
        return;
      }
      marks = geoMarks(model, st, v);
      recordMarks = mode === "wuerfel" ? cubeRecords(marks.records) : [];
      model.ensure(marks.need)?.then(ctx.refresh);
      const detail = recordMarks.some(g => g.kind === "year") ? "Place and year" : "Records";
      const path = CRUMBS.slice(0, marks.level + 1).concat(mode === "wuerfel" && marks.recordLevel ? [detail] : []);
      // The live region speaks only when the level changes, not on every pan frame.
      if (path.join("|") !== levelText) {
        levelText = path.join("|");
        level.replaceChildren(
          h("span", { class: "visually-hidden", text: "Zoom level, what each marker represents: " }),
          ...path.map((t, i) => h("span", { class: i === path.length - 1 ? "is-current" : null, text: t })),
        );
      }
      const empty = !marks.units.length && !marks.records.length && !marks.rings.length;
      note.hidden = !empty || mode === "liste";
      if (empty) {
        const elsewhere = v.composition.dateOnly + v.composition.neither;
        noteText.textContent = elsewhere > 0 ? `${num(elsewhere)} ${elsewhere === 1 ? "record" : "records"} without a place.` : "No records match this selection.";
        toList.hidden = !(elsewhere > 0);
        reset.hidden = elsewhere > 0;
      }
      if (mode === "liste") list.update([...marks.records, ...marks.units, ...marks.rings], st, marks.recordLevel);
      else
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
          link: linkOf(v),
        });
    },
    resolveOpen(key, st, v = lastV) {
      return { placeId: unitPlace(key), binIds: v ? selectedBins(model, key, st, v) : [], decade: st.openDecade, somewhere: String(key).startsWith("in:") };
    },
    zoomToPlace(id) {
      const p = model.places[id];
      if (p) setWindow(windowAround(p));
    },
    /** Move the window so the place is its centre, keeping its size (and so the zoom level). */
    centerOn(id) {
      const p = model.places[id];
      if (!p || mode === "liste") return;
      const [lon0, lat0, lon1, lat1] = state.window;
      const [hw, hh] = [(lon1 - lon0) / 2, (lat1 - lat0) / 2];
      const next = [p.lon - hw, p.lat - hh, p.lon + hw, p.lat + hh];
      if (next[0] >= -180 && next[2] <= 180 && next[1] >= -85 && next[3] <= 85) setWindow(next);
    },
    focusTarget: () => (mode === "liste" ? (state.modelList ? modelList.element : list.element) : cube.host),
  };
}

for (const [id, label] of [
  ["karte", "Map"],
  ["wuerfel", "Space-time cube"],
  ["liste", "List"],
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
