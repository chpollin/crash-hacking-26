/**
 * The shared shell of the page: loads data/bins.json, keeps the state, and ties sidebar, the
 * chip line (active filters, the count), time band and drawer to the registered views (views.js), of
 * which one draws the figure at a time. The bare address shows the start page (start.js). The
 * page reads only data/bins.json and data/bins/<id>.json relative to itself, plus its own assets.
 */
import { createBand } from "./band.js";
import { h, icon, installTips, num } from "./dom.js";
import { createFilterBar } from "./filterbar.js";
import { createModel } from "./model.js";
import { createPanel } from "./panel.js";
import { FLOOR_ATTRIBUTION, FLOOR_FILE } from "./showcube.js";
import { renderStart } from "./start.js";
import { configureOrigins, readState, rolesOf, writeState } from "./state.js";
import { listViews, viewById } from "./views.js";

const app = document.getElementById("main");
const head = document.querySelector(".site-head");
const chipsEl = document.getElementById("chips");
const stageWrap = document.getElementById("stage-wrap");
const viewEl = document.getElementById("view");
const drawerEl = document.getElementById("drawer");
const bandEl = document.getElementById("band");
const switchEl = document.getElementById("views");
const phone = window.matchMedia("(max-width: 45rem)");
/** The views the start page enters; the Ohne Ort view is reached from the main view. */
const ENTRIES = ["karte", "wuerfel", "liste"];

function fail() {
  chipsEl.replaceWith(h("div", { class: "chip-line" }, h("span", { class: "count-line", text: "Daten nicht geladen" })));
  viewEl.replaceChildren(h("div", { class: "stage-note" }, h("p", { text: "Die Datei data/bins.json konnte nicht geladen werden." })));
}

/** The minimal shape the page relies on; anything else counts as not loaded. */
function valid(d) {
  return d && d.meta && Array.isArray(d.meta.years) && d.meta.years.length === 2 && Array.isArray(d.bins) && d.places && typeof d.places === "object";
}

export async function start() {
  installTips();
  const views = listViews();
  // The bare address is the start page; the undocumented colour flag (showcube.js) keeps it.
  const isStart = [...new URLSearchParams(location.search).keys()].every((k) => k === "farbe");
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
    .sort((a, b) => a.localeCompare(b, "de"));
  for (const el of document.querySelectorAll(".js-providers")) el.textContent = provNames.join(", ") || "keine Angabe";

  if (isStart) {
    const skip = document.querySelector(".skip");
    skip.href = "#start";
    skip.textContent = "Zum Inhalt";
    renderStart(model, views.filter((v) => ENTRIES.includes(v.id)));
    return;
  }

  const domain = model.yearDomain();
  const state = readState(data, { roles, years: domain, views: views.map((v) => v.id) });
  let opener = null;
  let current = null;

  document.getElementById("stub-tag").hidden = !data.meta.stub;
  // The credit of the start page's floor map, only when that file is vendored.
  fetch(FLOOR_FILE, { method: "HEAD" })
    .then((r) => {
      if (!r.ok) return;
      for (const el of document.querySelectorAll(".js-floor-credit")) {
        el.textContent = FLOOR_ATTRIBUTION;
        el.hidden = false;
      }
    })
    .catch(() => {});
  const info = document.getElementById("info");
  const infoBtn = document.getElementById("info-btn");
  infoBtn.append(icon("info"));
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
    show: (id) => setView(id),
  };
  const zoomToPlace = (id) => current?.zoomToPlace?.(id);

  // A part without a map place (the band's lower half, the undated block) opens the Ohne Ort view.
  const choosePart = (code) => {
    state.teil = state.teil === code ? null : code;
    if (state.teil && state.teil !== "karte" && viewById("ohne-ort")) setView("ohne-ort");
    else refresh();
  };
  // The count of shown records, right-aligned in the chip line.
  const countLine = h("span", { class: "count-line", "aria-live": "polite" });
  const countText = (c) => {
    const total = data.meta.records;
    const shown = c.placeDate + c.dateOnly + c.placeOnly + c.neither;
    return shown === total ? `${num(total)} Datensätze` : `${c.approx ? "ungefähr " : ""}${num(shown)} von ${num(total)} Datensätzen`;
  };

  const bar = createFilterBar({
    model,
    state,
    domain,
    phone,
    onChange: () => refresh(),
    onPickPlace: (id) => {
      state.place = id;
      if (id) zoomToPlace(id);
      refresh();
    },
    // A removed chip leaves no focus behind: it goes to the next chip, else to the figure.
    onRemoved: () => requestAnimationFrame(() => (bar.chips.querySelector("button") ?? current?.focusTarget?.())?.focus()),
  });
  app.prepend(bar.sidebar);
  chipsEl.replaceWith(h("div", { class: "chip-line" }, bar.chips, countLine));
  head.querySelector(".brand").after(bar.headToggle);
  switchEl.after(bar.searchElement);

  const band = createBand({ domain, onChange: (from, to) => store.set({ from, to }), onPart: choosePart });
  bandEl.replaceWith(band.element);

  const panel = createPanel({
    container: drawerEl,
    model,
    onClose: () => close(),
    onRec: (id) => store.set({ rec: id }),
    onZoomPlace: zoomToPlace,
    canZoom: () => !!current?.zoomToPlace,
  });

  // The view switch lists the registered views, each with its icon and short label.
  const viewButtons = views.map((v) => h("button", { type: "button", "data-view": v.id, "aria-pressed": "false", onclick: () => setView(v.id) }, icon(v.id), h("span", { text: v.label })));
  switchEl.replaceChildren(...viewButtons);

  function setView(id) {
    const next = viewById(id) ?? views[0];
    state.view = next.id;
    for (const b of viewButtons) b.setAttribute("aria-pressed", String(b.dataset.view === next.id));
    stageWrap.setAttribute("aria-label", next.label);
    if (current !== next) {
      // A view without marks to open (Ohne Ort) closes the drawer.
      if (!next.resolveOpen) Object.assign(state, { openPlace: null, bin: null, year: null, rec: null });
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
    countLine.textContent = countText(v.composition);
    bar.update(v);
    band.update(v.band, state, state.bin ? (state.year ?? model.binById.get(state.bin)?.y0 ?? null) : null);
    current?.update(state, v);
    for (const fn of subscribers) fn(state, v);
    app.classList.toggle("is-open", !!(state.bin || state.openPlace));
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
    if (e.key === "Escape" && (state.bin || state.openPlace) && !info.open) {
      e.preventDefault();
      close();
    }
  });

  setView(state.view);
}
