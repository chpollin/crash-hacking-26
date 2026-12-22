import { h, icon, installTips, updateTip } from "../shared/dom.js";
import { createRepository } from "./data.js";
import { unclassifiedType } from "./labels.js";
import { createSelectionIndex, defaultsToAllGeographicPlaces, evaluateSelection, intersectsTime } from "./selection.js";
import { emptyWork, geographyRouteOptions, readRoute, routeQuery, usesItinerary, usesSearchScope, views } from "./routes.js";

const BASKET_KEY = "crash-hacking-26:basket";
const FOCUS_PREFIX = "crash-hacking-26:focus:";
const viewLabels = new Map(views);
const germanLabels = new Map(views.map(([view, , german]) => [view, german]));
const COLLECTION_ANCHOR = "#collection-selection";

const loadViews = {
  collections: () => import("./collections.js").then(module => module.renderCollections),
  search: () => Promise.all([import("./search.js"), import("./search-data.js")]),
  map: () => import("./geography.js").then(module => module.renderGeography),
  cube: () => import("./geography.js").then(module => module.renderGeography),
  explore: () => import("./explorer.js").then(module => module.renderExplorer),
  ledger: () => Promise.all([import("./ledger.js"), import("./ledger-model.js")]),
  institutions: () => import("../houses/index.js"),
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

function selectionLabel(route, catalog, searchScope) {
  const { query, collection, type, date, proposalField, proposalMethod } = route.search;
  const collectionName = id => catalog.collections.find(row => row.id === id)?.name || id;
  const typeName = id => [...catalog.types, unclassifiedType].find(row => row.id === id)?.label || id;
  const fields = [];
  if (searchScope && query) fields.push(`“${query}”`);
  if (!searchScope || route.searchWithinWork) {
    const subsets = Object.entries(route.work.collections);
    for (const [id, types] of subsets.slice(0, 2)) {
      fields.push(types?.length ? `${collectionName(id)} (${types.map(typeName).join(", ")})` : collectionName(id));
    }
    if (subsets.length > 2) fields.push(`+${subsets.length - 2} more`);
    if (route.work.scope === "shared") fields.push("Shared records");
  }
  if (searchScope) {
    if (collection && !fields.includes(collectionName(collection))) fields.push(collectionName(collection));
    if (type) fields.push(typeName(type));
    if (date === "dated" || date === "undated") fields.push(date === "dated" ? "Dated" : "Undated");
    if (proposalField) {
      const field = { place: "Place proposals", date: "Date proposals", any: "Place or date proposals" }[proposalField];
      const method = { rule: "rule-based", llm: "LLM", both: "rule and LLM on the same value" }[proposalMethod];
      fields.push(method ? `${field} (${method})` : field);
    }
  }
  const { from, to } = searchScope ? route.search : route;
  if (from != null && to != null) fields.push(from === to ? String(from) : `${from}–${to}`);
  else if (from != null) fields.push(`From ${from}`);
  else if (to != null) fields.push(`Through ${to}`);
  return fields.join(", ") || (searchScope ? "All collections" : "No collections selected");
}

function showsQuery(route) {
  return route.view === "explore" && route.mode === "all";
}

function usesCollectionSearch(route) {
  return route.searchWithinWork || !route.searchScope;
}

function hasSearchSelection(search) {
  return Boolean(search.query.trim() || search.collection || search.type || search.date || search.proposalField
    || search.from != null || search.to != null);
}

function searchKey(route) {
  return JSON.stringify(route.searchScope && !route.searchWithinWork
    ? [route.search] : [route.search, route.work, route.from, route.to]);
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

  // Capability check: a build without source joins publishes no provenance counts, so the
  // view leaves the navigation instead of offering a dead page.
  const navigation = new Map(views.filter(([view]) => view !== "ledger" || catalog.ledger).map(([view, label]) => [view,
    h("a", { text: label, onclick: event => handleLink(event, () => {
      const { work } = navigationRoute(view);
      if (work !== route.work && selectedIds(work).length) commit(work, view);
      else go(view);
    }) })]));
  nav.replaceChildren(...navigation.values());
  basketLink.addEventListener("click", event => handleLink(event, () => go("explore", "basket")));
  home.addEventListener("click", event => handleLink(event, () => go("home")));

  const focuses = new Map();
  const focusKeys = new WeakMap();
  const searchPositions = new Map();
  const focusSession = Date.now().toString(36) + Math.random().toString(36).slice(2);
  let focusKey = 0;
  let route = resolveRoute(history.state);
  let controller;
  let cleanup;
  let activeIndex = { key: "[]", value: createSelectionIndex() };
  let activeSearch;
  let collectionDraft;
  let commitVersion = 0;
  let lastSearchControl;
  let currentSearch = location.search;
  let currentHash = location.hash;

  main.addEventListener("focusin", ({ target }) => {
    if (target instanceof HTMLElement && target.closest(".ws-search") && searchControlKey(target)) {
      lastSearchControl = target;
    }
  });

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
    const restored = readRoute(location.search, { ...state, focus });
    if (restored.view === "home" && location.hash === COLLECTION_ANCHOR) restored.view = "collections";
    return {
      ...restored,
      searchPosition: showsQuery(restored) ? state?.searchPosition : null,
      searchReturnPosition: restored.searchScope ? state?.searchReturnPosition : null,
    };
  }

  function rememberRoute(replace, entry = route) {
    const { focus, previousView, previousSearchScope, searchPosition, searchReturnPosition, geographyCamera } = entry;
    const state = { previousView, previousSearchScope, searchPosition, searchReturnPosition, geographyCamera };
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
    currentSearch = routeQuery(entry);
    currentHash = entry.view !== "collections" && location.hash === COLLECTION_ANCHOR ? "" : location.hash;
    history[replace ? "replaceState" : "pushState"](state, "", currentSearch + currentHash);
  }

  function updateNavigation() {
    const viewingBasket = route.view === "explore" && route.mode === "basket";
    const german = route.view === "institutions" && route.institutions?.lang === "de";
    nav.lang = german ? "de" : "en";
    for (const [view, link] of navigation) {
      link.textContent = (german ? germanLabels : viewLabels).get(view);
      link.href = routeQuery(navigationRoute(view));
      if (view === route.view && !viewingBasket) {
        link.setAttribute("aria-current", "page");
        // On a phone the row of views scrolls and the open view may lie outside.
        link.scrollIntoView({ block: "nearest", inline: "nearest" });
      }
      else link.removeAttribute("aria-current");
    }
    home.href = routeQuery(navigationRoute("home"));
    if (route.view === "home") home.setAttribute("aria-current", "page");
    else home.removeAttribute("aria-current");
    basketLink.href = routeQuery(navigationRoute("explore", "basket"));
    if (viewingBasket) basketLink.setAttribute("aria-current", "page");
    else basketLink.removeAttribute("aria-current");
    const basketLabel = basket.size ? `Basket (${formatCount(basket.size)})` : "Basket";
    basketLink.replaceChildren(icon("bookmark", 20));
    if (basket.size) basketLink.append(h("span", { text: formatCount(basket.size), "aria-hidden": "true" }));
    basketLink.setAttribute("aria-label", basketLabel);
    basketLink.dataset.tip = basketLabel;
    updateTip(basketLink);
    basketLink.hidden = false;
  }

  function navigationRoute(view, mode = "all") {
    const openingCollections = view === "collections" && route.view !== "collections";
    if (route.view === "collections" && mode === "all" && view !== "collections") {
      const work = collectionDraft ?? route.work;
      const allPlaces = defaultsToAllGeographicPlaces(work);
      return {
        ...readRoute(""), view, mode, work,
        searchScope: view === "explore" && !selectedIds(work).length,
        cubeFloor: "auto", searchPosition: null, searchReturnPosition: null,
        ...(allPlaces && selectedIds(work).length && { geographyProposals: true, unknownPlaceProposals: true }),
      };
    }
    const keepItinerary = usesItinerary(view, route.caseStudy);
    const filteredWork = showsQuery(route) && usesCollectionSearch(route) && hasSearchSelection(route.search);
    const searchScope = usesSearchScope(view, (route.searchScope && (view === "explore" || hasSearchSelection(route.search)))
      || filteredWork
      || (route.view !== "explore" && view === "explore" && mode === "all" && !selectedIds(route.work).length));
    return {
      ...route, view, mode, searchScope,
      caseStudy: keepItinerary ? route.caseStudy : null,
      station: keepItinerary ? route.station : null,
      previousView: openingCollections ? route.view : route.previousView,
      previousSearchScope: openingCollections ? route.searchScope : route.previousSearchScope,
      searchWithinWork: searchScope && (route.searchWithinWork || filteredWork),
      searchPosition: view === "explore" && mode === "all"
        ? route.searchReturnPosition ?? searchPositions.get(searchKey(route)) : null,
      focus: route.searchScope && !searchScope ? null : route.focus,
      record: null,
    };
  }

  function go(view, mode = "all", patch = {}) {
    if (view === route.view && mode === route.mode && !route.record && !Object.keys(patch).length) return;
    saveSearchPosition();
    if (route.geographyCamera?.[route.view]) rememberRoute(true);
    const next = { ...navigationRoute(view, mode), ...patch };
    if (route.view === "collections" && collectionDraft && view !== "collections") {
      rememberRoute(true, { ...route, work: collectionDraft });
    }
    const inspectorButton = document.activeElement?.closest(".wg-focus button");
    if (mode === "focus" && view === "explore" && inspectorButton) {
      history.replaceState({ ...history.state, inspectorAction: inspectorButton.textContent }, "");
    }
    const returnPosition = searchKey(route) === searchKey(next)
      ? showsQuery(route) ? route.searchPosition : route.searchReturnPosition : null;
    route = { ...next, searchReturnPosition: next.searchScope ? returnPosition : null };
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

  async function commit(work, view = "explore") {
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
      go(viewLabels.has(view) ? view : "explore", "all", {
        work, searchScope: false, searchWithinWork: false, searchPosition: null, focus: null,
        ...(view === "cube" && route.view === "collections" && { cubeFloor: "auto" }),
      });
    } catch {
      if (!signal.aborted && version === commitVersion) {
        report("The selected collections could not be loaded.", () => commit(work, view));
      }
    }
  }

  /** The objects of one house in the cube, with every place role as when it opens from Collections. */
  function houseCube(id) {
    return {
      ...readRoute(""), view: "cube", work: { ...emptyWork(), collections: { [id]: null } },
      geographyProposals: true, unknownPlaceProposals: true,
    };
  }

  function searchTarget(view, record) {
    const depictedResults = view === "map" || view === "cube";
    return {
      ...navigationRoute(view),
      searchScope: record ? route.searchScope : true,
      searchWithinWork: route.searchWithinWork,
      ...(depictedResults && {
        searchPlaceRole: "depicted", geographyUsesLegacyRole: true,
        geographyRoles: ["depicted"], geographyProposals: false, unknownPlaceProposals: false,
      }),
      focus: null, record: record?.id ?? null,
    };
  }

  function setSearch(search, { replace = false } = {}) {
    const searchWithinWork = usesCollectionSearch(route) && hasSearchSelection(search);
    const searchScope = !usesCollectionSearch(route) || searchWithinWork;
    if (JSON.stringify(search) === JSON.stringify(route.search) && searchScope === route.searchScope) {
      clearRecord();
      return;
    }
    saveSearchPosition();
    route = { ...route, search, searchScope, searchWithinWork, searchPosition: null, focus: null, record: null };
    rememberRoute(replace);
    updateNavigation();
  }

  function searchControlKey(control) {
    return control.dataset.searchKey ?? control.getAttribute("name");
  }

  function saveSearchPosition() {
    if (!showsQuery(route)) return;
    const active = document.activeElement;
    const focusKey = (active && main.contains(active) && searchControlKey(active))
      || (lastSearchControl && main.contains(lastSearchControl) && searchControlKey(lastSearchControl)) || null;
    const searchPosition = {
      scrollTop: main.scrollTop,
      visible: main.querySelectorAll(".ws-search-result").length,
      focusKey,
    };
    const key = searchKey(route);
    searchPositions.delete(key);
    searchPositions.set(key, searchPosition);
    if (searchPositions.size > 12) searchPositions.delete(searchPositions.keys().next().value);
    route = { ...route, searchPosition };
    rememberRoute(true);
  }

  function workSelection(index, snapshot) {
    const result = evaluateSelection(index, snapshot.work);
    if (snapshot.from != null || snapshot.to != null) {
      for (const id of result.ids) {
        if (!intersectsTime(index.objects.get(id)?.time, snapshot.from, snapshot.to)) result.ids.delete(id);
      }
    }
    return result;
  }

  async function getSearchIndex(snapshot, signal) {
    const key = searchKey(snapshot);
    const cached = activeSearch?.key === key ? activeSearch : null;
    if (cached?.index) return cached.index;
    let matches = cached?.ids;
    if (!matches) {
      const { searchRecords, filterProposalSearchRecords } = await import("./search-data.js");
      const workIndex = snapshot.searchWithinWork ? await getIndex(snapshot.work) : null;
      const allowedIds = workIndex ? workSelection(workIndex, snapshot).ids : undefined;
      if (workIndex && !snapshot.search.query.trim()) {
        signal.throwIfAborted();
        const { records } = await filterProposalSearchRecords(catalog, workIndex.objects.values(), snapshot.search, { signal, allowedIds });
        signal.throwIfAborted();
        const index = createSelectionIndex(records);
        activeSearch = { key, index };
        return index;
      }
      const { records } = await searchRecords(catalog, snapshot.search, { signal, allowedIds });
      matches = records.map(({ id }) => id);
    }
    signal.throwIfAborted();
    const ids = [...new Set(matches)];
    const objects = await repository.lookup(ids);
    signal.throwIfAborted();
    if (objects.length !== ids.length) throw new Error("Search and object index disagree");
    const index = createSelectionIndex(objects);
    activeSearch = { key, index };
    return index;
  }

  function restoreSearchPosition(container, position) {
    if (!position) return;
    if (position.focusKey) {
      const control = [...container.querySelectorAll("[data-search-key], [name]")]
        .find(candidate => searchControlKey(candidate) === position.focusKey);
      control?.focus({ preventScroll: true });
    }
    main.scrollTop = position.scrollTop;
  }

  function openRecord(id) {
    if (route.record === id) return;
    saveSearchPosition();
    route = { ...route, record: id, searchPosition: null };
    rememberRoute(false);
  }

  function clearRecord() {
    if (!route.record) return;
    route = { ...route, record: null };
    rememberRoute(true);
  }

  async function render(moveFocus = false) {
    controller?.abort();
    cleanup?.();
    cleanup = null;
    lastSearchControl = null;
    collectionDraft = null;
    controller = new AbortController();
    const { signal } = controller;
    updateNavigation();
    const snapshot = route;
    const { view, mode, from, to, searchScope, searchPlaceRole, record } = snapshot;
    const queryPanel = showsQuery(snapshot);
    const collectionSearch = usesCollectionSearch(snapshot);
    const collectionTable = queryPanel && collectionSearch;
    const label = view === "home" ? "home" : viewLabels.get(view);
    const pageName = mode === "basket" ? "Basket" : label;
    document.title = view === "home" ? "Space Time (Kulturpool) Cube" : `${pageName} — Space Time (Kulturpool) Cube`;
    const container = h("div", { class: "workspace-page", "data-view": view });
    main.setAttribute("aria-label", pageName);
    main.replaceChildren(h("p", { class: "workspace-notice", role: "status", text: "Loading " + label + "…" }));
    main.scrollTop = 0;
    if (moveFocus) main.focus({ preventScroll: true });

    try {
      if (view === "home") {
        const { renderHome } = await import("./about.js");
        if (signal.aborted) return;
        main.replaceChildren(container);
        const browse = h("a", { href: navigation.get("collections").href,
          text: "Browse collections", onclick: event => handleLink(event, () => go("collections")) });
        const compare = h("a", { href: navigation.get("institutions").href,
          text: "Compare institutions", onclick: event => handleLink(event, () => go("institutions")) });
        renderHome(container, catalog, browse, compare);
        const examples = container.querySelector(".ws-home-examples");
        if (!examples) return;
        const lastExample = history.state?.homeExample;
        if (lastExample) {
          const previous = [...examples.querySelectorAll("a[href]")].find(link => link.href === lastExample.href);
          if (previous) {
            previous.focus({ preventScroll: true });
            main.scrollTop = lastExample.scrollTop;
          }
        }
        examples.addEventListener("click", event => {
          const link = event.target.closest("a[href]");
          if (!link) return;
          handleLink(event, () => {
            history.replaceState({ ...history.state, homeExample: { href: link.href, scrollTop: main.scrollTop } }, "");
            const target = readRoute(new URL(link.href).search);
            go(target.view, target.mode, target);
          });
        });
        return;
      }
      if (view === "ledger") {
        if (!catalog.ledger) {
          main.replaceChildren(h("p", { class: "workspace-notice", text: "Provenance counts are not part of this build." }));
          return;
        }
        const [[{ renderLedger }, { checkAggregate }], aggregate] = await Promise.all([loadViews.ledger(), repository.loadLedger()]);
        if (signal.aborted) return;
        main.replaceChildren(container);
        cleanup = renderLedger({
          container, catalog, aggregate: checkAggregate(aggregate, catalog), state: snapshot.ledger ?? {},
          setState: ledger => {
            route = { ...route, ledger };
            rememberRoute(true);
          },
          openInExplore: id => commit({ ...emptyWork(), collections: { [id]: null } }, "explore"),
        });
        return;
      }
      if (view === "institutions") {
        const { loadHouses, renderHouses } = await loadViews.institutions();
        const page = await loadHouses();
        if (signal.aborted) return;
        main.replaceChildren(container);
        await renderHouses({
          container, page, address: snapshot.institutions ?? {}, signal,
          setAddress: institutions => {
            route = { ...route, institutions };
            rememberRoute(true);
            updateNavigation();
          },
          languageLink: institutions => ({
            href: routeQuery({ ...route, institutions }),
            open: event => handleLink(event, () => {
              route = { ...route, institutions };
              rememberRoute(true);
              render(true);
            }),
          }),
          cube: new Map(catalog.collections.map(({ id, cube }) => [id, { drawn: cube }])),
          processing: catalog.ledger && {
            rows: async () => {
              const [[, { checkAggregate }], aggregate] = await Promise.all([loadViews.ledger(), repository.loadLedger()]);
              return new Map(checkAggregate(aggregate, catalog).rows.map(row => [row.collectionId, row]));
            },
            record: async id => {
              const [object] = await repository.lookup([id]);
              return object ? repository.loadDetail(object) : null;
            },
          },
          openCube: id => {
            const target = houseCube(id);
            return { href: routeQuery(target), open: event => handleLink(event, () => go("cube", "all", target)) };
          },
        });
        return;
      }
      if (view === "explore" && mode === "pictures") {
        const { pictureCollection } = await import("./picture-collection.js");
        const gallery = await pictureCollection({ repository, basket, signal, updateBasket });
        if (signal.aborted) return;
        container.append(gallery);
        main.replaceChildren(container);
        return;
      }
      if (snapshot.caseStudy) {
        const [mount, { charlemagneEventLayer }] = await Promise.all([
          loadViews[view](), import("../itinerary/event-layer.js"),
        ]);
        if (signal.aborted) return;
        const exit = { caseStudy: null, station: null };
        const exitView = selectedIds(snapshot.work).length || snapshot.searchScope ? view : "collections";
        main.replaceChildren(container);
        const index = createSelectionIndex();
        const work = emptyWork();
        cleanup = mount({
          container, view, catalog, work, index, result: evaluateSelection(index, work),
          eventLayer: charlemagneEventLayer, station: snapshot.station, signal,
          geographyOptions: { camera: snapshot.geographyCamera?.[view] },
          saveGeographyCamera: camera => {
            if (!signal.aborted) route = { ...route, geographyCamera: { ...route.geographyCamera, [view]: camera } };
          },
          exitLabel: exitView === "collections" ? "Choose collections" : "Exit itinerary",
          exitHref: routeQuery({ ...navigationRoute(exitView), ...exit }),
          onExit: () => { if (!signal.aborted) go(exitView, "all", exit); },
          onStation: station => {
            if (signal.aborted || station === route.station) return;
            route = { ...route, station };
            rememberRoute(false);
            updateNavigation();
          },
        });
        return;
      }
      const [mount, index, searchModules] = await Promise.all([
        queryPanel && !collectionTable ? null : loadViews[view](),
        mode === "basket" || (queryPanel && !collectionTable) ? createSelectionIndex()
          : searchScope && !queryPanel ? getSearchIndex(snapshot, signal) : getIndex(snapshot.work),
        queryPanel ? loadViews.search() : null,
      ]);
      if (signal.aborted) return;
      const mountSearch = searchModules && (!collectionTable || searchModules[1].searchAvailable(catalog))
        ? searchModules[0].renderSearch : null;
      const resultsScope = searchScope && !queryPanel && mode !== "basket";
      const work = resultsScope ? {
        ...emptyWork(), placeRole: searchPlaceRole,
        collections: Object.fromEntries([...index.collections.keys()].map(id => [id, null])),
      } : snapshot.work;
      if (!resultsScope && view !== "collections" && mode !== "basket" && (!queryPanel || collectionTable)) {
        activeIndex = { key: JSON.stringify(selectedIds(work)), value: index };
      }
      const result = resultsScope ? evaluateSelection(index, work) : workSelection(index, snapshot);
      const objects = [...result.ids].map(id => index.objects.get(id));
      const basketObjects = mode === "basket" ? await repository.lookup([...basket]) : [];
      if (signal.aborted) return;
      const focus = mode === "basket" || (queryPanel && searchScope) ? snapshot.focus : clampFocus(snapshot.focus, result.ids);
      if (focus !== snapshot.focus || (!focus && mode === "focus")) {
        if (!focus && mode === "focus") report("This focus is unavailable here. Showing the working set.");
        route = { ...route, focus, mode: !focus && mode === "focus" ? "all" : mode };
        rememberRoute(true);
        if (mode === "focus" && !focus) return render(moveFocus);
      }
      const setFocus = next => {
        if (signal.aborted) return;
        route = { ...route, focus: clampFocus(next, result.ids) };
        rememberRoute(true);
      };
      const searchBackLink = resultsScope && view !== "explore" && h("a", {
        class: "text-btn", text: "Back to Explore", href: routeQuery(navigationRoute("explore")),
        onclick: event => handleLink(event, () => go("explore")),
      });
      const searchRegion = mountSearch ? h("div") : null;
      main.replaceChildren(container);
      if (view === "collections") {
        container.id = "collection-selection";
        container.tabIndex = -1;
      }
      if (mountSearch) container.append(searchRegion);
      const mountList = mountSearch ? null : mount;
      const stopTable = mountList?.({
        ...repository,
        container, catalog, work, previousView: snapshot.previousView, view,
        from: resultsScope ? null : from, to: resultsScope ? null : to,
        mode: mode === "focus" && !focus ? "all" : mode, signal,
        searchScope: resultsScope, selectionLabel: selectionLabel(snapshot, catalog, resultsScope), searchBackLink, record,
        index, result, objects, focus, basket, basketObjects, commit, setFocus,
        onDraftChange: draft => {
          if (signal.aborted) return;
          commitVersion++;
          collectionDraft = structuredClone(draft);
          updateNavigation();
        },
        onSelectionCleared: draft => {
          if (signal.aborted) return;
          route = { ...route, work: structuredClone(draft), focus: null, hiddenCubeCollections: [] };
          rememberRoute(true);
          updateNavigation();
        },
        mark: ids => updateBasket(ids, true),
        unmark: ids => updateBasket(ids, false),
        showCollections: () => go("collections"),
        showCube: () => {
          if (!signal.aborted) go("cube", "all", { cubeFloor: "auto", focus: null });
        },
        openRecord: mode === "basket" ? undefined : id => { if (!signal.aborted) openRecord(id); },
        clearRecord: () => { if (!signal.aborted) clearRecord(); },
        changePlaceRole: next => {
          if (searchScope) go(view, "all", { searchPlaceRole: next.placeRole, focus: null });
          else commit(next, view);
        },
        geographyOptions: geographyRouteOptions(snapshot, resultsScope),
        saveGeographyCamera: camera => {
          if (!signal.aborted) route = { ...route, geographyCamera: { ...route.geographyCamera, [view]: camera } };
        },
        changeGeographyOptions: options => {
          if (!signal.aborted) go(view, "all", { ...options, focus: null });
        },
        openFocus: next => {
          const matching = clampFocus(next, result.ids);
          if (!signal.aborted && matching) {
            const record = matching.ids.length === 1 && matching.ids[0] === next.recordId ? next.recordId : null;
            go("explore", "focus", { focus: matching, record });
          }
        },
        showExplorer: (mode = "all") => go("explore", mode),
        showAllCollectionsExplore: () => go("explore", "all", {
          searchScope: true, searchWithinWork: false, search: readRoute("").search, searchPosition: null, focus: null,
        }),
      });
      const stopSearch = mountSearch && mountExploreSearch(mountSearch, snapshot, searchRegion, result, objects, signal);
      cleanup = () => { stopSearch?.(); stopTable?.(); };
      const inspectorAction = history.state?.inspectorAction;
      if (inspectorAction && (view === "map" || view === "cube")) {
        const button = [...container.querySelectorAll(".wg-focus button")].find(node => node.textContent === inspectorAction);
        if (button) {
          const disclosure = button.closest("details");
          if (disclosure) disclosure.open = true;
          button.focus();
        }
      }
      if (view === "collections" && location.hash === COLLECTION_ANCHOR) container.focus({ preventScroll: true });
    } catch {
      const failed = view === "ledger" ? "The provenance counts could not be loaded." : label + " could not be loaded.";
      if (!signal.aborted) failure(main, failed, () => render(true));
    }
  }

  function mountExploreSearch(mountSearch, state, region, result, objects, signal) {
    const collectionSearch = usesCollectionSearch(state);
    const collectionIds = selectedIds(state.work);
    const collectionName = collectionIds.length === 1 && catalog.collections.find(row => row.id === collectionIds[0])?.name;
    const scopeLink = h("a", {
      class: "text-btn",
      text: collectionSearch ? "Search all collections" : "Search selected collections",
    });
    const scopeTarget = () => {
      const query = route.searchScope ? route.search.query : "";
      const search = { ...route.search, query };
      const filtered = hasSearchSelection(search);
      return {
        searchPosition: null, focus: null, record: null,
        searchScope: collectionSearch || filtered,
        searchWithinWork: !collectionSearch && filtered,
        search,
      };
    };
    const updateScopeLink = () => {
      scopeLink.href = routeQuery({ ...route, ...scopeTarget() });
    };
    updateScopeLink();
    scopeLink.addEventListener("click", event => handleLink(event, () => go("explore", "all", scopeTarget())));
    return mountSearch({
      ...repository,
      container: region, catalog, signal,
      search: state.searchScope ? state.search : { ...state.search, query: "" },
      record: state.record,
      searchPosition: state.searchPosition,
      allowedIds: collectionSearch ? result.ids : undefined,
      searchScopeLabel: collectionSearch ? "Search these objects" : undefined,
      scopeSummary: collectionSearch && collectionIds.length
        ? `Within ${collectionName || "selected collections"}` : !collectionSearch ? "All collections" : null,
      scopeLink: collectionSearch || collectionIds.length ? scopeLink : null,
      workingObjects: collectionSearch ? objects : undefined,
      restoreSearchPosition: position => {
        if (!signal.aborted) restoreSearchPosition(region, position);
      },
      setSearch: (next, options) => {
        if (signal.aborted) return;
        setSearch(next, options);
        updateScopeLink();
      },
      basket, mark: ids => updateBasket(ids, true), unmark: ids => updateBasket(ids, false),
      openRecord: id => { if (!signal.aborted) openRecord(id); },
      clearRecord: () => { if (!signal.aborted) clearRecord(); },
      searchResultUrl: (next, entry) => routeQuery(searchTarget(next, entry)),
      openSearchResults: (next, ids, entry) => {
        if (signal.aborted) return;
        const key = searchKey(route);
        if (activeSearch?.key !== key) activeSearch = { key, ids };
        go(next, "all", searchTarget(next, entry));
      },
    });
  }

  window.addEventListener("popstate", event => {
    const hashOnly = location.search === currentSearch && location.hash !== currentHash;
    currentSearch = location.search;
    currentHash = location.hash;
    if (hashOnly) return;
    route = resolveRoute(event.state);
    if (location.search && routeQuery(route) !== location.search) rememberRoute(true);
    render(true);
  });

  if (location.search && routeQuery(route) !== location.search) rememberRoute(true);
  render();
}
