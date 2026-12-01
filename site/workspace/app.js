import { h, icon, installTips } from "../shared/dom.js";
import { createRepository } from "./data.js";
import { createSelectionIndex, evaluateSelection, intersectsTime } from "./selection.js";
import { readRoute, routeQuery, views } from "./routes.js";

const BASKET_KEY = "crash-hacking-26:basket";
const FOCUS_PREFIX = "crash-hacking-26:focus:";
const viewLabels = new Map(views);

const loadViews = {
  collections: () => import("./collections.js").then(module => module.renderCollections),
  map: () => import("./geography.js").then(module => module.renderGeography),
  cube: () => import("./geography.js").then(module => module.renderGeography),
  explorer: () => import("./explorer.js").then(module => module.renderExplorer),
};

const element = id => document.getElementById("workspace-" + id);
const formatCount = new Intl.NumberFormat("en").format;

function failure(container, message, retry) {
  container.replaceChildren(h("div", { class: "workspace-notice" },
    h("p", { role: "alert", text: message }),
    h("button", { type: "button", class: "text-btn", text: "Retry", onclick: retry })));
}

export function showStartupError(retry) {
  failure(element("main"), "The collection catalogue could not be loaded.", retry);
}

function clampFocus(focus, ids) {
  if (!focus) return null;
  const matching = focus.ids.filter(id => ids.has(id));
  if (!matching.length) return null;
  return matching.length === focus.ids.length ? focus : { ...focus, ids: matching };
}

function readBasket(report) {
  try {
    const saved = JSON.parse(localStorage.getItem(BASKET_KEY) ?? "[]");
    if (!Array.isArray(saved) || !saved.every(id => typeof id === "string")) {
      throw new Error("Invalid basket");
    }
    return new Set(saved);
  } catch {
    report("The saved basket could not be read.");
    return new Set();
  }
}

function handleLink(event, action) {
  if (event.button || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
  event.preventDefault();
  action();
}

function selectedIds(work) {
  return Object.keys(work.collections).sort();
}

export function startWorkspace(catalog) {
  installTips();
  const repository = createRepository(catalog);
  const main = element("main");
  const home = element("home");
  const nav = element("nav");
  const basketLink = element("basket");
  const message = element("message");
  const basket = readBasket(report);
  const info = element("info");
  const infoButton = element("info-btn");
  infoButton.append(icon("info", 18));
  infoButton.addEventListener("click", () => info.showModal());
  const institutions = [...new Set(catalog.collections.map(row => row.institution).filter(Boolean))];
  const release = catalog.testData ? "Test data" : catalog.coverageScope === "full-open" ? "Full OPEN export"
    : catalog.coverageScope === "open-sample" ? "Sample of OPEN records" : catalog.sample ? "Sample export" : "";
  const date = catalog.dataStand?.split("T")[0];
  const releaseNote = element("release");
  releaseNote.textContent = [release, date && `Data as of ${date}`].filter(Boolean).join(" / ");
  releaseNote.hidden = !releaseNote.textContent;
  element("institutions").textContent = institutions.sort((a, b) => a.localeCompare(b, "en")).join(", ");

  const navigation = new Map(views.map(([view, label]) => [view,
    h("a", { text: label, onclick: event => handleLink(event, () => go(view)) })]));
  nav.replaceChildren(...navigation.values());
  basketLink.addEventListener("click", event => handleLink(event, () => go("explorer", "basket")));
  home.addEventListener("click", event => handleLink(event, () => go("collections")));

  const focuses = new Map();
  const focusKeys = new WeakMap();
  const focusSession = Date.now().toString(36) + Math.random().toString(36).slice(2);
  let focusKey = 0;
  let route = resolveRoute(history.state);
  let controller;
  let cleanup;
  let activeIndex = { key: "[]", value: createSelectionIndex() };
  let commitVersion = 0;

  function report(text, retry) {
    message.replaceChildren(text, ...(retry ? [" ", h("button", {
      type: "button", class: "text-btn", text: "Retry", onclick: retry,
    })] : []));
    message.hidden = !text;
  }

  function resolveRoute(state) {
    const key = state?.focusKey;
    let focus = state?.focus ?? focuses.get(key);
    if (!focus && key) {
      try {
        focus = JSON.parse(sessionStorage.getItem(FOCUS_PREFIX + key) ?? "null");
        if (focus) focusKeys.set(focus, key);
      } catch {
        // The working set and basket can still be opened when session storage is disabled.
      }
    }
    if (!focus && key) report("The earlier focus is no longer available. Showing the working set.");
    return readRoute(location.search, { ...state, focus });
  }

  function rememberRoute(replace) {
    const { focus, previousView } = route;
    const state = { previousView };
    if (focus?.ids.length > 200) {
      let key = focusKeys.get(focus);
      if (!key) {
        key = focusSession + "-" + (++focusKey);
        focusKeys.set(focus, key);
        try {
          sessionStorage.setItem(FOCUS_PREFIX + key, JSON.stringify(focus));
        } catch {
          focuses.set(key, focus);
          if (focuses.size > 12) focuses.delete(focuses.keys().next().value);
          report("This focus is available for this visit. Browser storage could not save it for reload.");
        }
      }
      state.focusKey = key;
    } else if (focus) {
      state.focus = focus;
    }
    history[replace ? "replaceState" : "pushState"](state, "", routeQuery(route) + location.hash);
  }

  function updateNavigation() {
    const viewingBasket = route.view === "explorer" && route.mode === "basket";
    for (const [view, link] of navigation) {
      link.href = routeQuery({ ...route, view, mode: "all" });
      if (view === route.view && !viewingBasket) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    home.href = navigation.get("collections").href;
    basketLink.href = routeQuery({ ...route, view: "explorer", mode: "basket" });
    if (viewingBasket) basketLink.setAttribute("aria-current", "page");
    else basketLink.removeAttribute("aria-current");
    basketLink.textContent = basket.size ? "Basket (" + formatCount(basket.size) + ")" : "Basket";
    basketLink.hidden = false;
  }

  function go(view, mode = "all", patch = {}) {
    if (view === route.view && mode === route.mode && !Object.keys(patch).length) return;
    const previousView = view === "collections" && route.view !== "collections" ? route.view : route.previousView;
    route = { ...route, view, mode, previousView, ...patch };
    rememberRoute(false);
    render(true);
  }

  function updateBasket(ids, mark) {
    let changed = false;
    for (const id of typeof ids === "string" ? [ids] : ids) {
      if (mark && !basket.has(id)) {
        basket.add(id);
        changed = true;
      } else if (!mark && basket.delete(id)) {
        changed = true;
      }
    }
    if (!changed) return;
    updateNavigation();
    try {
      localStorage.setItem(BASKET_KEY, JSON.stringify([...basket]));
      report("");
    } catch {
      report("The basket changed for this session. Browser storage could not save it for your next visit.");
    }
  }

  async function getIndex(work) {
    const ids = selectedIds(work);
    const key = JSON.stringify(ids);
    if (!ids.length) return createSelectionIndex();
    if (activeIndex.key === key) return activeIndex.value;
    return repository.loadIndex(ids);
  }

  async function commit(work, view = "explorer") {
    const version = ++commitVersion;
    const signal = controller.signal;
    try {
      const index = await getIndex(work);
      if (signal.aborted || version !== commitVersion) return;
      const result = evaluateSelection(index, work);
      if (!result.valid) {
        report("This selection has no eligible objects. Review your collections or connection.");
        return;
      }
      activeIndex = { key: JSON.stringify(selectedIds(work)), value: index };
      report("");
      go(viewLabels.has(view) ? view : "explorer", "all", { work });
    } catch {
      if (!signal.aborted && version === commitVersion) {
        report("The selected collections could not be loaded.", () => commit(work, view));
      }
    }
  }

  function cancel() {
    report("");
    if (route.previousView && route.previousView !== "collections") go(route.previousView);
    else render(true);
  }

  async function render(moveFocus = false) {
    controller?.abort();
    cleanup?.();
    cleanup = null;
    controller = new AbortController();
    const { signal } = controller;
    updateNavigation();
    const snapshot = route;
    const { work, view, mode, from, to } = snapshot;
    const label = viewLabels.get(view);
    const container = h("div", { class: "workspace-page", "data-view": view });
    main.replaceChildren(h("p", { class: "workspace-notice", role: "status", text: "Loading " + label + "…" }));
    main.scrollTop = 0;
    if (moveFocus) main.focus({ preventScroll: true });

    try {
      const [mount, index] = await Promise.all([loadViews[view](), getIndex(work)]);
      if (signal.aborted) return;
      if (view !== "collections") activeIndex = { key: JSON.stringify(selectedIds(work)), value: index };
      const result = evaluateSelection(index, work);
      if (from != null || to != null) {
        for (const id of result.ids) {
          if (!intersectsTime(index.objects.get(id)?.time, from, to)) result.ids.delete(id);
        }
      }
      const objects = [...result.ids].map(id => index.objects.get(id));
      let basketObjects = [];
      if (mode === "basket") {
        const ids = [...basket];
        const unresolved = ids.filter(id => !index.objects.has(id));
        basketObjects = ids.filter(id => index.objects.has(id)).map(id => index.objects.get(id));
        for (const object of await repository.lookup(unresolved)) basketObjects.push(object);
      }
      if (signal.aborted) return;
      const focus = clampFocus(snapshot.focus, result.ids);
      if (focus !== snapshot.focus || (!focus && mode === "focus")) {
        if (!focus && mode === "focus") report("This focus is unavailable here. Showing the working set.");
        route = { ...route, focus, mode: !focus && mode === "focus" ? "all" : mode };
        rememberRoute(true);
      }
      const setFocus = next => {
        if (signal.aborted) return;
        route = { ...route, focus: clampFocus(next, result.ids) };
        rememberRoute(true);
      };
      main.replaceChildren(container);
      cleanup = mount({
        ...repository,
        container, catalog, work, previousView: snapshot.previousView, view,
        from, to, mode: mode === "focus" && !focus ? "all" : mode, signal,
        index, result, objects, focus, basket, basketObjects, commit, cancel, setFocus,
        mark: ids => updateBasket(ids, true),
        unmark: ids => updateBasket(ids, false),
        showCollections: () => go("collections"),
        openFocus: next => {
          const matching = clampFocus(next, result.ids);
          if (!signal.aborted && matching) go("explorer", "focus", { focus: matching });
        },
        showExplorer: (mode = "all") => go("explorer", mode),
      });
    } catch {
      if (!signal.aborted) failure(main, label + " could not be loaded.", () => render(true));
    }
  }

  window.addEventListener("popstate", event => {
    route = resolveRoute(event.state);
    render(true);
  });

  if (location.search && routeQuery(route) !== location.search) rememberRoute(true);
  render();
}
