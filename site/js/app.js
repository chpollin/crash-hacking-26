/**
 * Entry of the page (design CUBE-02, variant B with C's composition bar and proposal
 * encoding): loads data/bins.json, keeps the state, and ties composition bar, filter row, the
 * one figure (Karte | Würfel | Liste), matrix, time band and drawer together. The page reads
 * only data/bins.json and data/bins/<id>.json relative to itself, plus its own assets.
 */
import { createBand } from "./band.js";
import { createComposition } from "./composition.js";
import { createCube } from "./cube.js";
import { h } from "./dom.js";
import { createFilterBar } from "./filterbar.js";
import { createList } from "./listview.js";
import { createMatrix } from "./matrix.js";
import { createModel } from "./model.js";
import { createPanel } from "./panel.js";
import { windowAround } from "./projection.js";
import { HOME_WINDOW, NATURKUNDE_SLUG, configureOrigins, readState, resetFilters, rolesOf, writeState } from "./state.js";
import { UNDATED_COL, colYears } from "./timescale.js";

const app = document.getElementById("main");
const compEl = document.getElementById("comp");
const stageWrap = document.getElementById("stage-wrap");
const stage = document.getElementById("stage");
const listEl = document.getElementById("list");
const tools = document.getElementById("map-tools");
const matrixEl = document.getElementById("matrix");
const drawerEl = document.getElementById("drawer");
const bandEl = document.getElementById("band");
const filtersEl = document.getElementById("filters");
const viewButtons = [...document.querySelectorAll("#views button")];
const phone = window.matchMedia("(max-width: 45rem)");

function fail() {
  compEl.replaceChildren(h("p", { class: "comp-head" }, h("span", { class: "count-line", text: "Daten nicht geladen" })));
  stage.replaceChildren(h("div", { class: "stage-note" }, h("p", { text: "Die Datei data/bins.json konnte nicht geladen werden." })));
}

/** The minimal shape the page relies on; anything else counts as not loaded. */
function valid(d) {
  return d && d.meta && Array.isArray(d.meta.years) && d.meta.years.length === 2 && Array.isArray(d.bins) && d.places && typeof d.places === "object";
}

async function main() {
  let data;
  try {
    const r = await fetch("data/bins.json");
    if (!r.ok) throw new Error(String(r.status));
    data = await r.json();
    if (!valid(data)) throw new Error("shape");
  } catch {
    fail();
    return;
  }
  // A bin whose place is missing from places cannot be drawn; it is left out, not guessed.
  data.bins = data.bins.filter((b) => Object.hasOwn(data.places, b.place) && Array.isArray(b.o));
  configureOrigins(data.meta);
  const roles = rolesOf(data.meta);
  const model = createModel(data, roles);
  const domain = model.yearDomain();
  const state = readState(data, { roles, years: domain });
  let opener = null;

  document.getElementById("stub-tag").hidden = !data.meta.stub;
  const provNames = Object.values(data.meta.providers ?? {})
    .map((p) => p.name)
    .filter(Boolean)
    .sort((a, b) => a.localeCompare(b, "de"));
  document.getElementById("foot-providers").textContent = provNames.join(", ") || "keine Angabe";

  const cube = createCube({
    model,
    onOpen: (g, el) => open(g, el),
    onWindow: (win) => setWindow(win),
    onHome: () => home(),
  });
  stage.replaceChildren(cube.element);
  const note = h(
    "div",
    { class: "stage-note", hidden: true },
    h("p", { text: "Keine Datensätze für diese Auswahl." }),
    h("button", { type: "button", class: "text-btn", text: "Filter zurücksetzen", onclick: () => (resetFilters(state), refresh()) }),
  );
  stage.append(note);
  const list = createList({ model, onOpen: (g, el) => open(g, el) });
  listEl.replaceChildren(list.element);

  const comp = createComposition({
    total: data.meta.records,
    state,
    onPart: (code) => {
      state.teil = code;
      refresh();
    },
    onReset: () => {
      resetFilters(state);
      refresh();
    },
  });
  compEl.replaceWith(comp.element);
  comp.element.id = "comp";

  const bar = createFilterBar({
    model,
    state,
    onChange: () => refresh(),
    onPickPlace: (id) => {
      state.place = id;
      if (id) setWindow(windowAround(model.places[id]));
      refresh();
    },
  });
  filtersEl.replaceWith(bar.element);
  // The place search belongs to the map: in the filter row on wide screens, under the map on a phone.
  const placeSearch = () => {
    if (phone.matches) stageWrap.after(bar.searchElement);
    else bar.element.append(bar.searchElement);
  };
  phone.addEventListener("change", placeSearch);
  placeSearch();

  const matrix = createMatrix({
    onCell: (slugs, col) => {
      const all = Object.keys(data.meta.providers ?? {}).filter((s) => state.naturkunde || s !== NATURKUNDE_SLUG);
      state.providers = slugs.length >= all.length ? null : new Set(slugs);
      if (col === UNDATED_COL) {
        state.from = null;
        state.to = null;
        state.teil = "weder";
      } else {
        const [a, b] = colYears(col);
        state.from = a;
        state.to = b;
        if (state.teil === "weder" || state.teil === "ort") state.teil = null;
      }
      refresh();
    },
  });
  matrixEl.replaceChildren(matrix.element);

  const band = createBand({
    domain,
    onChange: (from, to) => {
      state.from = from;
      state.to = to;
      refresh();
    },
  });
  bandEl.replaceWith(band.element);

  const panel = createPanel({
    container: drawerEl,
    model,
    onClose: () => close(),
    onRec: (id) => {
      state.rec = id;
      refresh();
    },
    onZoomPlace: (id) => setWindow(windowAround(model.places[id])),
  });

  function setView(v) {
    state.view = v;
    for (const b of viewButtons) b.setAttribute("aria-pressed", String(b.dataset.view === v));
    const isList = v === "liste";
    stage.hidden = isList;
    tools.hidden = isList;
    listEl.hidden = !isList;
    stageWrap.setAttribute("aria-label", { karte: "Karte", wuerfel: "Raum-Zeit-Würfel", liste: "Liste der Marken" }[v]);
    if (!isList) cube.snapTo(v);
    refresh();
  }
  function setWindow(win) {
    state.window = win;
    cube.setWindow(win);
    writeState(state);
  }
  function home() {
    setWindow([...HOME_WINDOW]);
    if (state.view !== "liste") cube.snapTo(state.view);
  }
  for (const b of viewButtons) b.addEventListener("click", () => setView(b.dataset.view));
  document.getElementById("zoom-in").addEventListener("click", () => cube.zoomBy(0.7));
  document.getElementById("zoom-out").addEventListener("click", () => cube.zoomBy(1 / 0.7));
  document.getElementById("zoom-home").addEventListener("click", () => home());

  /** The selected record's proposal, as a line from its mark to the proposal ring. */
  function linkOf(v) {
    if (!state.rec || !(state.bin || state.openPlace)) return null;
    const binIds = state.openPlace ? model.shownBinsOf(state.openPlace, state).map((b) => b.id) : [state.bin];
    let rec = null;
    let b = null;
    for (const id of binIds) {
      rec = model.recordsOf(id)?.find((r) => r.id === state.rec) ?? null;
      if (rec) {
        b = model.binById.get(id);
        break;
      }
    }
    const pr = rec?.proposal;
    if (!pr) return null;
    // Karte draws one mark per place, Würfel one per place and year (or bin).
    if (state.view === "karte") return { fromKey: `place:${b.place}`, toKey: `ringplace:${pr.place}` };
    if (v.mode === "points") return { fromKey: `${b.id}@${rec.y}`, toKey: `ring:${pr.place}@${rec.y}` };
    return { fromKey: b.id, toKey: `ring:${pr.place}@${b.y0}` };
  }

  const pending = new Set();
  /** Recompute and redraw everything from the state; returns when the drawer is filled. */
  function refresh() {
    const v = model.compute(state);
    const missing = v.need.filter((id) => !model.loaded(id) && !pending.has(id));
    if (missing.length) {
      for (const id of missing) pending.add(id);
      Promise.all(missing.map((id) => model.load(id))).then(() => {
        for (const id of missing) pending.delete(id);
        refresh();
      });
    }
    comp.update(v.composition);
    bar.update(v);
    band.update(v.band, state, state.bin ? (state.year ?? model.binById.get(state.bin)?.y0 ?? null) : null);
    matrix.update(v.matrix, state);
    if (state.view === "liste") list.update(v, state);
    else cube.setData({ groups: v.groups, rings: v.rings, dim: v.dim, mode: v.mode, openBin: state.bin, openYear: state.year, openPlace: state.openPlace, from: state.from, to: state.to, link: linkOf(v) });
    note.hidden = v.shown > 0 || v.rings.length > 0 || state.view === "liste";
    const opened = !!(state.bin || state.openPlace);
    app.classList.toggle("is-open", opened);
    matrixEl.hidden = opened;
    writeState(state);
    if (state.openPlace) return panel.showPlace(state.openPlace, state);
    if (state.bin) return panel.show(state.bin, state.year, state);
    panel.hide();
    return Promise.resolve();
  }

  async function open(g, el) {
    opener = el ?? null;
    if (g.ring) {
      // A proposal ring opens its records' own mark and selects the first record, so the line shows.
      if (!g.recs.length) return;
      const keyOf = (r) => (g.kind === "place" ? model.binById.get(r.bin)?.place : `${r.bin}|${r.year}`);
      const by = new Map();
      for (const r of g.recs) by.set(keyOf(r), [...(by.get(keyOf(r)) ?? []), r]);
      const best = [...by.values()].sort((a, b) => b.length - a.length)[0];
      if (g.kind === "place") {
        state.openPlace = model.binById.get(best[0].bin)?.place ?? null;
        state.bin = null;
        state.year = null;
      } else {
        state.openPlace = null;
        state.bin = best[0].bin;
        state.year = best[0].year;
      }
      state.rec = best[0].id;
    } else if (g.kind === "place") {
      state.openPlace = g.place;
      state.bin = null;
      state.year = null;
      state.rec = null;
    } else {
      state.openPlace = null;
      state.bin = g.bin;
      state.year = g.year;
      state.rec = null;
    }
    if (phone.matches) window.scrollTo(0, 0);
    await refresh();
    panel.focusClose();
  }
  function close() {
    state.openPlace = null;
    state.bin = null;
    state.year = null;
    state.rec = null;
    refresh();
    // The opener may have been re-rendered; find it again by its key.
    const key = opener?.dataset?.key;
    const again = key ? document.querySelector(`[data-key="${CSS.escape(key)}"]`) : opener;
    const target = again && again.isConnected ? again : cube.host;
    if (phone.matches) stageWrap.scrollIntoView({ block: "start" });
    target.focus({ preventScroll: phone.matches });
    opener = null;
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && (state.bin || state.openPlace)) {
      e.preventDefault();
      close();
    }
  });

  cube.setWindow(state.window);
  setView(state.view);
}

main();
