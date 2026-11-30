/**
 * The geographic view: registers Karte, Würfel and Liste with the shared shell
 * (../shared/views.js). Karte and Würfel are two camera positions of one canvas figure, so a
 * switch between them turns the camera instead of rebuilding it; Liste is its text equivalent.
 * The figure aggregates the shared model's bins into display units under semantic zoom
 * (units.js, zoom.js).
 */
import { h, icon, num } from "../shared/dom.js";
import { HOME_WINDOW, resetFilters } from "../shared/state.js";
import { registerView } from "../shared/views.js";
import { createCube } from "./cube.js";
import { createList } from "./listview.js";
import { windowAround } from "./projection.js";
import { binsOfUnit, geoMarks } from "./units.js";
import { levelOf, unitMapper, unitPlace } from "./zoom.js";

let fig = null;
/** The zoom level as a breadcrumb, coarse to fine: what one mark counts. */
const CRUMBS = ["Land", "Stadt", "Stadtteil", "Straße"];

function createGeoFigure(ctx) {
  const { model, store } = ctx;
  const state = store.state;
  let mode = "karte";
  let marks = null;
  const pending = new Set();

  const cube = createCube({
    model,
    onOpen: (g, el) => openMark(g, el),
    onWindow: (win) => setWindow(win),
    onHome: () => home(),
  });
  // An empty map says whether the selection has records elsewhere (without place) and leads there.
  const noteText = h("p");
  const toList = h("button", { type: "button", class: "text-btn", text: "nach Bestand und Zeit zeigen", onclick: () => ctx.show("ohne-ort") });
  const reset = h("button", { type: "button", class: "text-btn", text: "Filter zurücksetzen", onclick: () => (resetFilters(state), ctx.refresh()) });
  const note = h("div", { class: "stage-note", hidden: true }, h("div", { class: "note-line" }, noteText, toList, reset));
  const stage = h("div", { class: "stage" }, cube.element, note);
  const list = createList({ model, onOpen: (g, el) => openMark(g, el) });
  const listWrap = h("div", { class: "list-wrap", hidden: true }, list.element);
  const level = h("p", { class: "level-path", "aria-live": "polite" });
  const tool = (name, label, onclick, cls = null) => h("button", { type: "button", class: `icon-btn ${cls ?? ""}`, "aria-label": label, "data-tip": label, onclick }, icon(name));
  const tools = h(
    "div",
    { class: "map-tools" },
    tool("plus", "Hineinzoomen", () => cube.zoomBy(0.7), "zoom-btn"),
    tool("minus", "Herauszoomen", () => cube.zoomBy(1 / 0.7), "zoom-btn"),
    tool("home", "Zurück zu Mitteleuropa", () => home()),
  );
  const element = h("div", { class: "geo" }, stage, listWrap, level, tools);
  cube.setWindow(state.window);

  function setWindow(win) {
    state.window = win;
    cube.setWindow(win);
    // The level and the record level follow the window.
    ctx.refresh();
  }
  function home() {
    setWindow([...HOME_WINDOW]);
    if (mode !== "liste") cube.snapTo(mode);
  }

  function openMark(g, el) {
    if (g.ring) {
      // A proposal ring opens its records' own unit and selects the first record, so the line shows.
      if (!g.recs?.length) return;
      const unitOf = unitMapper(model.places, levelOf(state.window));
      const first = g.recs[0];
      const b = model.binById.get(first.bin);
      if (b) ctx.open({ offen: unitOf(b.place).key, rec: first.id, opener: el });
      return;
    }
    ctx.open({ offen: g.unitKey, rec: g.kind === "record" ? g.rec.id : null, opener: el });
  }

  /** The selected record's proposal, as a line from its mark to the proposal ring. */
  function linkOf() {
    if (!state.rec || !marks) return null;
    const ids = state.openPlace ? binsOfUnit(model, state.openPlace, state).map((b) => b.id) : state.bin ? [state.bin] : [];
    for (const id of ids) {
      const rec = model.recordsOf(id)?.find((r) => r.id === state.rec);
      if (!rec) continue;
      const pr = rec.proposal;
      if (!pr) return null;
      const unitOf = unitMapper(model.places, marks.level);
      const b = model.binById.get(id);
      const u = unitOf(b.place).key;
      const fromKey = marks.records.some((r) => r.key === `rec:${rec.id}`) ? `rec:${rec.id}` : mode === "karte" ? u : `${u}@${b.y0}`;
      return { fromKey, toKey: `ring:${unitOf(pr.place).key}` };
    }
    return null;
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
      if (!isList) cube.snapTo(view);
    },
    unmount() {
      element.remove();
    },
    update(st, v) {
      marks = geoMarks(model, st, v);
      const missing = marks.need.filter((id) => !pending.has(id));
      if (missing.length) {
        for (const id of missing) pending.add(id);
        Promise.all(missing.map((id) => model.load(id))).then(() => {
          for (const id of missing) pending.delete(id);
          ctx.refresh();
        });
      }
      const path = CRUMBS.slice(0, marks.level + 1).concat(marks.recordLevel ? ["Datensätze"] : []);
      level.replaceChildren(
        h("span", { class: "visually-hidden", text: "Zoomstufe, was eine Marke zählt: " }),
        ...path.map((t, i) => h("span", { class: i === path.length - 1 ? "is-current" : null, text: t })),
      );
      const empty = !marks.units.length && !marks.records.length && !marks.rings.length;
      note.hidden = !empty || mode === "liste";
      if (empty) {
        const elsewhere = v.composition.dateOnly + v.composition.neither;
        noteText.textContent = elsewhere > 0 ? `${num(elsewhere)} Treffer ohne Ort ·` : "Keine Datensätze für diese Auswahl.";
        toList.hidden = !(elsewhere > 0);
        reset.hidden = elsewhere > 0;
      }
      if (mode === "liste") list.update([...marks.records, ...marks.units, ...marks.rings], st);
      else
        cube.setData({
          units: marks.units,
          cells: marks.cells,
          records: marks.records,
          rings: marks.rings,
          level: marks.level,
          recordLevel: marks.recordLevel,
          dim: v.dim,
          openBin: st.bin,
          openYear: st.year,
          openUnit: st.openPlace,
          openRec: st.rec,
          from: st.from,
          to: st.to,
          link: linkOf(),
        });
    },
    resolveOpen(key, st) {
      return { placeId: unitPlace(key), binIds: binsOfUnit(model, key, st).map((b) => b.id), somewhere: String(key).startsWith("in:") };
    },
    zoomToPlace(id) {
      const p = model.places[id];
      if (p) setWindow(windowAround(p));
    },
    focusTarget: () => (mode === "liste" ? null : cube.host),
  };
}

for (const [id, label] of [
  ["karte", "Karte"],
  ["wuerfel", "Würfel"],
  ["liste", "Liste"],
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
    resolveOpen: (key, state) => fig?.resolveOpen(key, state),
    zoomToPlace: (placeId) => fig?.zoomToPlace(placeId),
    focusTarget: () => fig?.focusTarget(),
  });
}
