/**
 * Entry of the cube page: loads data/bins.json, keeps the state, and ties figure, filter bar
 * and records panel together. The page reads only data/bins.json and data/bins/<id>.json
 * relative to itself, plus its own assets.
 */
import { createCube } from "./cube.js";
import { h } from "./dom.js";
import { createFilterBar } from "./filterbar.js";
import { createModel } from "./model.js";
import { createPanel } from "./panel.js";
import { windowAround } from "./projection.js";
import { HOME_WINDOW, readState, resetFilters, writeState } from "./state.js";

const stage = document.getElementById("stage");
const filtersEl = document.getElementById("filters");
const recordsEl = document.getElementById("records");
const layout = document.getElementById("layout");
const viewButtons = [...document.querySelectorAll("#views button")];

function fail() {
  filtersEl.replaceChildren(h("p", { class: "count-line", text: "Daten nicht geladen" }));
  stage.replaceChildren(h("div", { class: "stage-note" }, h("p", { text: "Die Datei data/bins.json konnte nicht geladen werden." })));
  document.getElementById("foot-providers").textContent = "nicht geladen";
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
  const model = createModel(data);
  const state = readState(data);
  let opener = null;

  document.getElementById("stub-tag").hidden = !data.meta.stub;
  document.getElementById("foot-providers").textContent =
    Object.values(data.meta.providers ?? {})
      .map((p) => p.name)
      .filter(Boolean)
      .join(", ") || "keine Angabe";

  const cube = createCube({
    model,
    onOpen: (g, el) => open(g, el),
    onWindow: (win) => setWindow(win),
    onView: (v) => markView(v),
    onHome: () => home(),
  });
  stage.replaceChildren(cube.element);
  const note = h("div", { class: "stage-note", hidden: true }, h("p", { text: "Keine Datensätze für diese Auswahl." }), h("button", { type: "button", class: "text-btn", text: "Filter zurücksetzen", onclick: () => (resetFilters(state), refresh()) }));
  stage.append(note);

  const panel = createPanel({
    container: recordsEl,
    model,
    onClose: () => close(),
    onRec: (id) => {
      state.rec = id;
      refresh();
    },
    onZoomPlace: (id) => setWindow(windowAround(model.places[id])),
  });
  const bar = createFilterBar({
    model,
    state,
    onChange: () => refresh(),
    onOpen: (g, el) => open(g, el),
    onZoomPlace: (id) => setWindow(windowAround(model.places[id])),
  });
  filtersEl.replaceChildren(bar.element);

  function markView(v) {
    if (v) state.view = v;
    for (const b of viewButtons) b.setAttribute("aria-pressed", String(b.dataset.view === v));
    writeState(state);
  }
  function setWindow(win) {
    state.window = win;
    cube.setWindow(win);
    writeState(state);
  }
  function home() {
    setWindow([...HOME_WINDOW]);
    cube.snapTo("wuerfel");
    markView("wuerfel");
  }
  for (const b of viewButtons)
    b.addEventListener("click", () => {
      cube.snapTo(b.dataset.view);
      markView(b.dataset.view);
    });
  document.getElementById("zoom-in").addEventListener("click", () => cube.zoomBy(0.7));
  document.getElementById("zoom-out").addEventListener("click", () => cube.zoomBy(1 / 0.7));
  document.getElementById("zoom-home").addEventListener("click", () => home());

  const pending = new Set();
  /** Recompute and redraw everything from the state; returns when the panel is filled. */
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
    bar.update(v);
    cube.setData({ groups: v.groups, dim: v.dim, mode: v.mode, openBin: state.bin, openYear: state.year, from: state.from, to: state.to });
    note.hidden = v.shown > 0;
    layout.classList.toggle("is-open", !!state.bin);
    writeState(state);
    if (state.bin) return panel.show(state.bin, state.year, state);
    panel.hide();
    return Promise.resolve();
  }

  async function open(g, el) {
    opener = el ?? null;
    state.bin = g.bin;
    state.year = g.year;
    state.rec = null;
    await refresh();
    panel.focusClose();
  }
  function close() {
    state.bin = null;
    state.year = null;
    state.rec = null;
    refresh();
    // The opener may have been re-rendered; find it again by its key.
    const key = opener?.dataset?.key;
    const again = key ? document.querySelector(`[data-key="${CSS.escape(key)}"]`) : opener;
    (again && again.isConnected ? again : cube.host).focus();
    opener = null;
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && state.bin) {
      e.preventDefault();
      close();
    }
  });

  cube.setWindow(state.window);
  cube.snapTo(state.view);
  markView(state.view);
  refresh();
}

main();
