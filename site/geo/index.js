/**
 * The geographic view: registers Karte, Würfel and Liste with the shared shell
 * (../shared/views.js). Karte and Würfel are two camera positions of one canvas figure, so a
 * switch between them turns the camera instead of rebuilding it; Liste is its text equivalent.
 * The figure aggregates the shared model's bins into display units under semantic zoom
 * (units.js, zoom.js).
 */
import { h } from "../shared/dom.js";
import { HOME_WINDOW, resetFilters } from "../shared/state.js";
import { registerView } from "../shared/views.js";
import { createCube } from "./cube.js";
import { createList } from "./listview.js";
import { windowAround } from "./projection.js";
import { binsOfUnit, geoMarks } from "./units.js";
import { LEVELS, RECORD_LEVEL, levelOf, unitMapper, unitPlace } from "./zoom.js";

let fig = null;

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
  const note = h(
    "div",
    { class: "stage-note", hidden: true },
    h("p", { text: "Keine Datensätze für diese Auswahl." }),
    h("button", { type: "button", class: "text-btn", text: "Filter zurücksetzen", onclick: () => (resetFilters(state), ctx.refresh()) }),
  );
  const stage = h("div", { class: "stage" }, cube.element, note);
  const list = createList({ model, onOpen: (g, el) => openMark(g, el) });
  const listWrap = h("div", { class: "list-wrap", hidden: true }, list.element);
  const level = h("span", { class: "level-name", "aria-live": "polite", title: "Was eine Marke zählt" });
  const tools = h(
    "div",
    { class: "map-tools" },
    level,
    h("button", { type: "button", "aria-label": "Hineinzoomen", title: "Hineinzoomen", text: "+", onclick: () => cube.zoomBy(0.7) }),
    h("button", { type: "button", "aria-label": "Herauszoomen", title: "Herauszoomen", text: "−", onclick: () => cube.zoomBy(1 / 0.7) }),
    h("button", { type: "button", title: "Zurück zu Mitteleuropa", text: "Mitteleuropa", onclick: () => home() }),
  );
  const element = h("div", { class: "geo" }, stage, listWrap, tools);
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
      tools.classList.toggle("is-list", isList);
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
      level.textContent = marks.recordLevel ? RECORD_LEVEL.label : LEVELS[marks.level].label;
      const empty = !marks.units.length && !marks.records.length && !marks.rings.length;
      note.hidden = !empty || mode === "liste";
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
