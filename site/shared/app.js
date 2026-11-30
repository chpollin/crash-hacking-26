/**
 * The shared shell of the page: loads data/bins.json, keeps the state, and ties sidebar, the
 * chip line (active filters, the count), time band and drawer to the registered views (views.js), of
 * which one draws the figure at a time. The bare address shows the start page (start.js). The
 * page reads only data/bins.json and data/bins/<id>.json relative to itself, plus its own assets.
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
const chipsEl = document.getElementById("chips");
const stageWrap = document.getElementById("stage-wrap");
const viewEl = document.getElementById("view");
const drawerEl = document.getElementById("drawer");
const switchEl = document.getElementById("views");
const skip = document.querySelector(".skip");
const phone = window.matchMedia("(max-width: 45rem)");
/** The views the start page enters; the Without place view is reached from the main view. */
const ENTRIES = ["karte", "wuerfel", "liste"];
/** The view whose figure the parts without map place (`part`) choose; other views clear it. */
const PART_VIEW = "ohne-ort";

function fail() {
  chipsEl.replaceWith(h("div", { class: "chip-line" }, h("span", { class: "count-line", text: "Data unavailable" })));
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

  if (isStart) {
    skip.href = "#start";
    skip.textContent = "Skip to content";
    renderStart(model, views.filter((v) => ENTRIES.includes(v.id)));
    return;
  }

  const domain = model.yearDomain();
  const state = readState(data, { roles, years: domain, views: views.map((v) => v.id) });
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
  const ctx = {
    model,
    store,
    open: (o) => open(o),
    retryModelRecords: loadModelRecords,
    refresh: schedule,
    show: (id) => setView(id),
    setOutsideSummary(summary) {
      outsideCount.hidden = !summary;
      outsideCount.textContent = summary ? `Records outside this map: ${summary}` : "";
    },
  };
  const zoomToPlace = (id) => current?.zoomToPlace?.(id);

  // A part without a map place (the band's lower half, the undated block) opens Without place.
  const choosePart = (code) => {
    const teil = state.teil === code ? null : code;
    if (teil && teil !== "karte" && viewById(PART_VIEW)) {
      bar.closeOnPhone();
      setView(PART_VIEW, { teil }, true);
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
    onModelRecords: () => {
      bar.closeOnPhone();
      setView("liste", { modelList: true, openPlace: null, openDecade: null, bin: null, year: null, rec: null }, true);
    },
    set: (patch) => store.set(patch),
    onPickPlace: (id) => {
      zoomToPlace(id);
      return store.set({ place: id, openPlace: null, openDecade: null, bin: null, year: null, rec: null });
    },
    // A removed chip leaves no focus behind: it goes to the next chip, else to the figure.
    onRemoved: (done) => done.then(() => focusFigure(bar.chips.querySelector("button"))),
  });
  app.prepend(bar.sidebar);
  chipsEl.replaceWith(bar.chips);
  head.querySelector(".brand").after(bar.headToggle);
  switchEl.after(bar.searchElement);

  const panel = createPanel({
    container: drawerEl,
    model,
    onClose: () => close(),
    // Selecting a record centres its place on the map, where the view has one.
    onRec: (id, place) => {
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
    // The part belongs to the band and the Without place view; another view clears it.
    const p = { view: next.id, ...(next.id === PART_VIEW ? {} : { teil: null }), ...patch };
    if (state.modelList && (next.id !== "liste" || focus && !patch.modelList)) Object.assign(p, { modelList: false, rec: null });
    if (current !== next) {
      // A view without marks to open (Without place) closes the drawer.
      if (!next.resolveOpen) Object.assign(p, { openPlace: null, openDecade: null, bin: null, year: null, rec: null });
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
    const v = model.compute(state);
    if (state.modelList) {
      if (!modelRecords && !modelLoad && !modelError) loadModelRecords();
      v.modelRows = modelRecords ? filterModelRecords(modelRecords, v.filter) : null;
      v.modelError = modelError;
      if (v.modelRows && state.rec && !v.modelRows.some((row) => row.id === state.rec)) state.rec = null;
    }
    model.ensure(v.need)?.then(schedule);
    showCount(v);
    bar.update(v);
    band.update(v.band, state, state.openDecade ?? (state.bin ? (state.year ?? model.binSpan(state.bin)?.y0 ?? null) : null), v.composition);
    current?.update(state, v);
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
    const sig = JSON.stringify([target, state.rec, f.origins, f.roles, f.from, f.to, f.providers && [...f.providers], f.naturkunde, f.place]);
    if (sig === shownSig) return Promise.resolve();
    shownSig = sig;
    if (modelRecord) return panel.showModelRecord(modelRecord, state);
    return set ? panel.showSet(set, state) : panel.show(state.bin, state.year, state);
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
