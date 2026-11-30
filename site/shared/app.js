/**
 * The shared shell of the page: loads data/bins.json, keeps the state, and ties composition
 * bar, filter row, matrix, time band and drawer to the registered views (views.js), of
 * which one draws the figure at a time. The page reads only data/bins.json and
 * data/bins/<id>.json relative to itself, plus its own assets.
 */
import { createBand } from "./band.js";
import { createComposition } from "./composition.js";
import { h } from "./dom.js";
import { createFilterBar } from "./filterbar.js";
import { createMatrix } from "./matrix.js";
import { createModel } from "./model.js";
import { createPanel } from "./panel.js";
import { NATURKUNDE_SLUG, configureOrigins, readState, resetFilters, rolesOf, writeState } from "./state.js";
import { UNDATED_COL, colYears } from "./timescale.js";
import { listViews, viewById } from "./views.js";

const app = document.getElementById("main");
const compEl = document.getElementById("comp");
const stageWrap = document.getElementById("stage-wrap");
const viewEl = document.getElementById("view");
const matrixEl = document.getElementById("matrix");
const drawerEl = document.getElementById("drawer");
const bandEl = document.getElementById("band");
const filtersEl = document.getElementById("filters");
const switchEl = document.getElementById("views");
const phone = window.matchMedia("(max-width: 45rem)");

function fail() {
  compEl.replaceChildren(h("p", { class: "comp-head" }, h("span", { class: "count-line", text: "Daten nicht geladen" })));
  viewEl.replaceChildren(h("div", { class: "stage-note" }, h("p", { text: "Die Datei data/bins.json konnte nicht geladen werden." })));
}

/** The minimal shape the page relies on; anything else counts as not loaded. */
function valid(d) {
  return d && d.meta && Array.isArray(d.meta.years) && d.meta.years.length === 2 && Array.isArray(d.bins) && d.places && typeof d.places === "object";
}

export async function start() {
  const views = listViews();
  let data;
  try {
    if (!views.length) throw new Error("no view registered");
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
  const state = readState(data, { roles, years: domain, views: views.map((v) => v.id) });
  let opener = null;
  let current = null;

  document.getElementById("stub-tag").hidden = !data.meta.stub;
  const provNames = Object.values(data.meta.providers ?? {})
    .map((p) => p.name)
    .filter(Boolean)
    .sort((a, b) => a.localeCompare(b, "de"));
  document.getElementById("info-providers").textContent = provNames.join(", ") || "keine Angabe";
  const info = document.getElementById("info");
  const infoBtn = document.getElementById("info-btn");
  infoBtn.addEventListener("click", () => info.showModal());
  document.getElementById("info-close").addEventListener("click", () => info.close());
  // Native dialog: Escape closes it; focus returns to the button that opened it.
  info.addEventListener("close", () => infoBtn.focus());

  const subscribers = new Set();
  const store = {
    state,
    set(patch) {
      Object.assign(state, patch);
      refresh();
    },
    subscribe(fn) {
      subscribers.add(fn);
      return () => subscribers.delete(fn);
    },
  };
  let frame = 0;
  const ctx = {
    model,
    store,
    open: (o) => open(o),
    /** Coalesced: many calls in one frame (dragging, zooming) recompute once. */
    refresh() {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => refresh());
    },
  };
  const zoomToPlace = (id) => current?.zoomToPlace?.(id);

  const comp = createComposition({
    total: data.meta.records,
    state,
    onPart: (code) => store.set({ teil: code }),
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
      if (id) zoomToPlace(id);
      refresh();
    },
  });
  filtersEl.replaceWith(bar.element);
  // The place search belongs to the figure: in the filter row on wide screens, under the figure on a phone.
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

  const band = createBand({ domain, onChange: (from, to) => store.set({ from, to }) });
  bandEl.replaceWith(band.element);

  const panel = createPanel({
    container: drawerEl,
    model,
    onClose: () => close(),
    onRec: (id) => store.set({ rec: id }),
    onZoomPlace: zoomToPlace,
    canZoom: () => !!current?.zoomToPlace,
  });

  // The view switch lists the registered views.
  const viewButtons = views.map((v) => h("button", { type: "button", "data-view": v.id, "aria-pressed": "false", text: v.label, onclick: () => setView(v.id) }));
  switchEl.replaceChildren(...viewButtons);

  function setView(id) {
    const next = viewById(id) ?? views[0];
    state.view = next.id;
    for (const b of viewButtons) b.setAttribute("aria-pressed", String(b.dataset.view === next.id));
    stageWrap.setAttribute("aria-label", next.label);
    if (current !== next) {
      current?.unmount();
      current = next;
      current.mount(viewEl, ctx);
    }
    refresh();
  }

  const pending = new Set();
  /** Recompute and redraw everything from the state; returns when the drawer is filled. */
  function refresh() {
    const v = model.compute(state);
    const missing = v.need.filter((id) => !model.settled(id) && !pending.has(id));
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
    current?.update(state, v);
    for (const fn of subscribers) fn(state, v);
    const opened = !!(state.bin || state.openPlace);
    app.classList.toggle("is-open", opened);
    matrixEl.hidden = opened;
    writeState(state);
    if (state.openPlace) {
      const set = current?.resolveOpen?.(state.openPlace, state);
      if (set) return panel.showSet(set, state);
    }
    if (state.bin) return panel.show(state.bin, state.year, state);
    panel.hide();
    return Promise.resolve();
  }

  async function open({ offen = null, bin = null, year = null, rec = null, opener: el = null }) {
    opener = el;
    Object.assign(state, { openPlace: offen, bin: offen ? null : bin, year: offen ? null : year, rec });
    if (phone.matches) window.scrollTo(0, 0);
    await refresh();
    panel.focusClose();
  }
  function close() {
    Object.assign(state, { openPlace: null, bin: null, year: null, rec: null });
    refresh();
    // The opener may have been re-rendered; find it again by its key.
    const key = opener?.dataset?.key;
    const again = key ? document.querySelector(`[data-key="${CSS.escape(key)}"]`) : opener;
    const target = again && again.isConnected ? again : current?.focusTarget?.();
    if (phone.matches) stageWrap.scrollIntoView({ block: "start" });
    target?.focus({ preventScroll: phone.matches });
    opener = null;
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && (state.bin || state.openPlace)) {
      e.preventDefault();
      close();
    }
  });

  setView(state.view);
}
