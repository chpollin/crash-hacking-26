/**
 * Connect the current view with Filters, the time histogram, record details and URL state.
 * Read the static index on entry and load record and evidence files when needed.
 *
 * Every write of the state goes through store.set(patch), which redraws once per frame.
 */
import { createBand } from "./band.js";
import { h, icon, installTips, nRecords, num } from "./dom.js";
import { createFilterBar } from "./filterbar.js";
import { createModel } from "./model.js";
import { filterModelRecords } from "./model-records.js";
import { createPanel } from "./panel.js";
import { renderStart } from "./start.js";
import { OI, configureOrigins, readState, rolesOf, writeState } from "./state.js";
import { listViews, viewById } from "./views.js";

const app = document.getElementById("main");
const head = document.querySelector(".site-head");
const stageWrap = document.getElementById("stage-wrap");
const viewEl = document.getElementById("view");
const drawerEl = document.getElementById("drawer");
const switchEl = document.getElementById("views");
const skip = document.querySelector(".skip");
const phone = window.matchMedia("(max-width: 45rem)");
const PART_VIEW = "explore";

function collectionOverview() {
  return {
    compareMode: false, comparePair: null, compareReturnPart: null,
    exploreCollection: null, exploreInterval: null, exploreDecade: null, explorePlace: null,
    openPlace: null, openDecade: null, bin: null, year: null, rec: null,
  };
}

function fail() {
  viewEl.replaceChildren(h("div", { class: "stage-note" }, h("p", { text: "Could not load data/bins.json." })));
}

/** The minimal shape the page relies on; anything else counts as not loaded. */
function valid(d) {
  return d && d.meta && Array.isArray(d.meta.years) && d.meta.years.length === 2 && Array.isArray(d.bins) && d.places && typeof d.places === "object";
}

export async function start() {
  installTips();
  const views = listViews();
  const isStart = !location.search;
  head.hidden = isStart;
  app.hidden = isStart;
  let data;
  try {
    if (!views.length) throw new Error("no view registered");
    const r = await fetch("data/bins.json");
    if (!r.ok) throw new Error(String(r.status));
    data = await r.json();
    if (!valid(data)) throw new Error("shape");
  } catch {
    head.hidden = false;
    app.hidden = false;
    fail();
    return;
  }
  // A bin whose place is missing from places cannot be drawn; it is left out, not guessed.
  data.bins = data.bins.filter((b) => Object.hasOwn(data.places, b.place) && Array.isArray(b.o));
  configureOrigins(data.meta);
  const roles = rolesOf(data.meta);
  const model = createModel(data, roles);

  const provNames = Object.values(data.meta.providers ?? {})
    .map((p) => p.name)
    .filter(Boolean)
    .sort((a, b) => a.localeCompare(b, "en"));
  for (const el of document.querySelectorAll(".js-providers")) el.textContent = provNames.join(", ") || "None listed";

  const domain = model.yearDomain();
  const state = readState(data, { roles, years: domain, views: views.map((v) => v.id) });
  if (isStart) {
    skip.href = "#start";
    skip.textContent = "Skip to content";
    renderStart(model, views, state);
    return;
  }

  let modelRecords = null;
  let modelLoad = null;
  let modelError = false;
  function loadModelRecords() {
    modelError = false;
    modelLoad = fetch(`data/${data.meta.modelRecords}`).then(async (response) => {
      if (!response.ok) throw new Error(String(response.status));
      const body = await response.json();
      if (!Array.isArray(body.records)) throw new Error("Missing records");
      modelRecords = body.records;
    }).catch(() => { modelError = true; }).finally(() => {
      modelLoad = null;
      schedule();
    });
  }
  let opener = null;
  let current = null;

  document.getElementById("stub-tag").hidden = !data.meta.stub;
  const info = document.getElementById("info");
  const infoBtn = document.getElementById("info-btn");
  infoBtn.append(icon("info"));
  infoBtn.addEventListener("click", () => info.showModal());
  document.getElementById("info-close").addEventListener("click", () => info.close());
  // Native dialog: Escape closes it; focus returns to the button that opened it.
  info.addEventListener("close", () => infoBtn.focus());

  // Many writes in one frame (dragging, zooming, a burst of loads) redraw once; the promise
  // resolves when that redraw has filled the drawer.
  let flush = null;
  const schedule = () =>
    (flush ??= new Promise((ok) =>
      requestAnimationFrame(() => {
        flush = null;
        ok(refresh());
      }),
    ));
  const store = {
    state,
    set(patch) {
      Object.assign(state, patch);
      if (state.modelList && !state.origins[OI.agent]) Object.assign(state, { modelList: false, rec: null });
      return schedule();
    },
  };
  const typeMessage = h("p", { role: "status" });
  const retryType = h("button", { type: "button", class: "text-btn", text: "Retry", onclick: () => loadTypes(true) });
  const clearType = h("button", { type: "button", class: "text-btn", text: "Clear object type", onclick: () => store.set({ objectType: null }).then(() => focusFigure()) });
  const typeNotice = h("div", { class: "stage-note", hidden: true }, h("div", { class: "note-line" }, typeMessage, retryType, clearType));
  stageWrap.append(typeNotice);

  function loadTypes(retry = false) {
    const pending = model.ensureObjectTypes({ retry });
    if (pending) {
      schedule();
      pending.then(schedule);
    }
    return pending;
  }
  const ctx = {
    model,
    store,
    open: (o) => open(o),
    retryModelRecords: loadModelRecords,
    refresh: schedule,
    show: (id, patch = {}) => setView(id, id === PART_VIEW ? { ...collectionOverview(), ...patch } : patch, true),
    setOutsideSummary(summary) {
      outsideCount.hidden = !summary;
      outsideCount.textContent = summary ? `Records outside this map: ${summary}` : "";
    },
  };
  const zoomToPlace = (id) => current?.zoomToPlace?.(id);

  // The Undated action opens the relevant collection groups.
  const choosePart = (code) => {
    const teil = state.teil === code ? null : code;
    if (teil && teil !== "karte" && viewById(PART_VIEW)) {
      bar.closeOnPhone();
      setView(PART_VIEW, { teil, ...collectionOverview() }, true);
    } else store.set({ teil });
  };
  const countLine = h("span", { class: "count-line", "aria-live": "polite" });
  const filterCount = h("p");
  const outsideCount = h("p", { hidden: true });
  const filterSummary = h("details", { class: "filter-count" }, h("summary", {}, countLine, icon("chevron", 14)), filterCount, outsideCount);
  const showCount = (v) => {
    const c = v.composition;
    const total = data.meta.records;
    const text = c.total === total ? nRecords(total) : `${c.approx ? "About " : ""}${num(c.total)} of ${nRecords(total)}`;
    // aria-live: write only on change, so a pan or redraw frame does not re-announce it.
    if (countLine.textContent !== text) countLine.textContent = text;
    const hid = bar.hiddenBy(v);
    const hidden = hid.length ? `Hidden by filter: ${hid.map(([label, n, est]) => `${label} ${est ? "about " : ""}${num(n)}`).join(", ")}` : c.total === total ? "All records match the current filters." : `${nRecords(total - c.total, c.approx)} outside the selection.`;
    if (filterCount.textContent !== hidden) filterCount.textContent = hidden;
  };

  const band = createBand({ domain, getRange: () => state, onChange: (from, to) => store.set({ from, to }), onPart: choosePart });
  const bar = createFilterBar({
    model,
    state,
    domain,
    bandElement: band.element,
    bandNavigation: band.navigation,
    filterSummary,
    phone,
    onObjectTypes: loadTypes,
    onModelRecords: () => {
      bar.closeOnPhone();
      setView("explore", { modelList: true, ...collectionOverview() }, true);
    },
    set: (patch) => store.set(patch),
    onPickPlace: (id) => {
      zoomToPlace(id);
      return store.set({ place: id, openPlace: null, openDecade: null, bin: null, year: null, rec: null });
    },
    // Keep keyboard focus in Filters after removing a chip.
    onRemoved: (done) => done.then(() => (bar.chips.querySelector("button") ?? filterSummary.querySelector("summary")).focus()),
  });
  app.prepend(bar.sidebar);
  head.querySelector(".brand").after(bar.headToggle);
  switchEl.after(bar.searchElement);

  const panel = createPanel({
    container: drawerEl,
    model,
    onClose: () => close(),
    // Selecting a record centres its place on the map, where the view has one.
    onRec: (id, place) => {
      if (!id && state.view === PART_VIEW && state.explorePlace && state.bin) return close();
      if (place && id) current?.centerOn?.(place);
      store.set({ rec: id });
    },
    onZoomPlace: zoomToPlace,
    canZoom: () => !!current?.zoomToPlace,
  });

  // The view switch lists the registered views, each with its icon and short label.
  const viewButtons = views.map((v) => h("button", { type: "button", "data-view": v.id, "aria-pressed": "false", "aria-label": v.label, onclick: () => setView(v.id, {}, true) }, icon(v.id), h("span", { text: v.label, "aria-hidden": "true" })));
  switchEl.replaceChildren(...viewButtons);

  /** Focus `el`, else the figure of the current view, else the stage, never the body. */
  function focusFigure(el = null, opts = {}) {
    const target = el ?? current?.focusTarget?.() ?? stageWrap;
    target.focus(opts);
  }

  /** Show a view; `patch` goes with it, `focus` moves focus to its figure (a switch by the reader). */
  function setView(id, patch = {}, focus = false) {
    const next = viewById(id) ?? views[0];
    for (const b of viewButtons) b.setAttribute("aria-pressed", String(b.dataset.view === next.id));
    stageWrap.setAttribute("aria-label", next.label);
    skip.textContent = `Skip to ${next.label}`;
    // A collection drill-down and its scope belong to Explore.
    const p = { view: next.id, ...(next.id === PART_VIEW ? {} : { teil: null }), ...patch };
    if (state.modelList && (next.id !== PART_VIEW || focus && !patch.modelList)) Object.assign(p, { modelList: false, rec: null });
    if (current !== next) {
      current?.unmount();
      current = next;
      current.mount(viewEl, ctx);
    }
    const done = store.set(p);
    if (focus || document.activeElement === document.body) done.then(() => focusFigure());
    return done;
  }

  // The drawer is rebuilt only when what it shows changes, not on every pan frame.
  let shownSig = null;
  /** Recompute and redraw everything from the state; returns when the drawer is filled. */
  function refresh() {
    const typeStatus = state.objectType ? model.objectTypes().status : null;
    const waiting = !!state.objectType && typeStatus !== "ready";
    const restoreFocus = !waiting && typeNotice.contains(document.activeElement);
    typeNotice.hidden = !waiting;
    viewEl.hidden = waiting;
    filterSummary.hidden = waiting;
    if (waiting) {
      if (typeStatus === "idle") loadTypes();
      const failed = typeStatus === "error" || typeStatus === "unavailable";
      typeMessage.textContent = failed ? "Object types could not be loaded." : "Loading object types…";
      retryType.hidden = !failed;
      shownSig = null;
      panel.hide();
      writeState(state);
      return;
    }
    const v = model.compute(state);
    if (state.modelList) {
      if (!modelRecords && !modelLoad && !modelError) loadModelRecords();
      v.modelRows = modelRecords ? filterModelRecords(modelRecords, v.filter) : null;
      if (state.objectType && v.modelRows) {
        v.modelRows = v.modelRows.filter(record => model.objectTypeMatches(record.id, state.objectType));
      }
      v.modelError = modelError;
      if (v.modelRows && state.rec && !v.modelRows.some((row) => row.id === state.rec)) state.rec = null;
    }
    model.ensure(v.need)?.then(schedule);
    showCount(v);
    bar.update(v);
    band.update(v.band, state, state.openDecade ?? (state.bin ? (state.year ?? model.binSpan(state.bin)?.y0 ?? null) : null), v.composition);
    current?.update(state, v);
    if (restoreFocus) focusFigure();
    writeState(state);
    const set = state.openPlace ? current?.resolveOpen?.(state.openPlace, state, v) : null;
    const modelRecord = v.modelRows?.find((row) => row.id === state.rec);
    const target = modelRecord ? ["model", modelRecord.id] : set ? ["set", set.placeId, set.binIds, set.somewhere, set.decade] : state.bin ? ["bin", state.bin, state.year] : null;
    if (!target) {
      shownSig = null;
      panel.hide();
      return Promise.resolve();
    }
    const f = v.filter;
    const collection = state.view === PART_VIEW ? state.exploreCollection : null;
    const detailState = collection ? { ...state, providers: new Set(!state.providers || state.providers.has(collection) ? [collection] : []) } : state;
    const onlyRecord = collection && state.explorePlace && state.bin ? state.rec : null;
    const sig = JSON.stringify([target, state.rec, state.view, collection, onlyRecord, state.objectType, f.origins, f.roles, f.from, f.to, f.providers && [...f.providers], f.naturkunde, f.place]);
    if (sig === shownSig) return Promise.resolve();
    shownSig = sig;
    if (modelRecord) return panel.showModelRecord(modelRecord, state);
    return set ? panel.showSet(set, detailState) : panel.show(state.bin, state.year, detailState, onlyRecord);
  }

  async function open({ offen = null, decade = null, bin = null, year = null, rec = null, opener: el = null }) {
    opener = el;
    await store.set({ openPlace: offen, openDecade: offen ? decade : null, bin: offen ? null : bin, year: offen ? null : year, rec });
    panel.focusClose();
  }
  function close() {
    const el = opener;
    opener = null;
    // Restore focus after the results close and the figure regains its full height.
    store.set({ openPlace: null, openDecade: null, bin: null, year: null, rec: null }).then(() => {
      // The opener may have been re-rendered; find it again by its key.
      const key = el?.dataset?.key;
      const again = key ? document.querySelector(`[data-key="${CSS.escape(key)}"]`) : el;
      focusFigure(again && again.isConnected ? again : null, { preventScroll: phone.matches });
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && (state.bin || state.openPlace || state.modelList && state.rec) && !info.open) {
      e.preventDefault();
      close();
    }
  });

  setView(state.view);
}
