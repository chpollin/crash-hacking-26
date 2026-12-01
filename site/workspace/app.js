import { h, icon, installTips, updateTip } from "../shared/dom.js";
import { createRepository } from "./data.js";
import { createSelectionIndex, DEFAULT_PLACE_ROLE, evaluateSelection, intersectsTime } from "./selection.js";
import { emptyWork, readRoute, routeQuery, usesItinerary, usesSearchScope, views } from "./routes.js";

const BASKET_KEY = "crash-hacking-26:basket";
const FOCUS_PREFIX = "crash-hacking-26:focus:";
const viewLabels = new Map(views);
const COLLECTION_ANCHOR = "#collection-selection";

const loadViews = {
  collections: () => import("./collections.js").then(module => module.renderCollections),
  search: () => Promise.all([import("./search.js"), import("./search-data.js")]),
  map: () => import("./geography.js").then(module => module.renderGeography),
  cube: () => import("./geography.js").then(module => module.renderGeography),
  explore: () => import("./explorer.js").then(module => module.renderExplorer),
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

function showsQuery(route) {
  return route.view === "explore" && route.mode === "all";
}

function usesCollectionSearch(route) {
  return route.searchWithinWork || !route.searchScope;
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

  const navigation = new Map(views.map(([view, label]) => [view,
    h("a", { text: label, onclick: event => handleLink(event, () => {
      const { work } = navigationRoute(view);
      if (work !== route.work && selectedIds(work).length) commit(work, view);
      else go(view);
    }) })]));
  nav.replaceChildren(...navigation.values());
  basketLink.addEventListener("click", event => handleLink(event, () => go("explore", "basket")));
  home.addEventListener("click", event => handleLink(event, () => go("collections")));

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
  let itineraryLink;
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
    return {
      ...restored,
      searchPosition: showsQuery(restored) ? state?.searchPosition : null,
      searchReturnPosition: restored.searchScope ? state?.searchReturnPosition : null,
    };
  }

  function rememberRoute(replace) {
    const { focus, previousView, previousSearchScope, searchPosition, searchReturnPosition, geographyCamera } = route;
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
    currentSearch = routeQuery(route);
    currentHash = route.view !== "collections" && location.hash === COLLECTION_ANCHOR ? "" : location.hash;
    history[replace ? "replaceState" : "pushState"](state, "", currentSearch + currentHash);
  }

  function updateNavigation() {
    const viewingBasket = route.view === "explore" && route.mode === "basket";
    for (const [view, link] of navigation) {
      link.href = routeQuery(navigationRoute(view));
      if (view === route.view && !viewingBasket) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    home.href = navigation.get("collections").href;
    if (itineraryLink) itineraryLink.href = routeQuery({ ...navigationRoute("map"), caseStudy: "charlemagne" });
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
    const keepItinerary = usesItinerary(view, route.caseStudy);
    const searchScope = usesSearchScope(view, (route.searchScope && (view === "explore" || route.search.query.trim()))
      || (route.view !== "explore" && view === "explore" && mode === "all" && !selectedIds(route.work).length));
    return {
      ...route, view, mode, searchScope,
      caseStudy: keepItinerary ? route.caseStudy : null,
      station: keepItinerary ? route.station : null,
      work: route.view === "collections" && (view === "map" || view === "cube")
        ? collectionDraft ?? route.work : route.work,
      previousView: openingCollections ? route.view : route.previousView,
      previousSearchScope: openingCollections ? route.searchScope : route.previousSearchScope,
      searchWithinWork: searchScope && route.searchWithinWork,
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

  function searchTarget(view, record) {
    return {
      ...navigationRoute(view),
      searchScope: record ? route.searchScope : true,
      searchWithinWork: route.searchWithinWork, searchPlaceRole: DEFAULT_PLACE_ROLE,
      focus: null, record: record?.id ?? null,
    };
  }

  function setSearch(search, { replace = false } = {}) {
    const searchWithinWork = usesCollectionSearch(route) && Boolean(search.query.trim());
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
      const { searchRecords } = await import("./search-data.js");
      const allowedIds = snapshot.searchWithinWork
        ? workSelection(await getIndex(snapshot.work), snapshot).ids : undefined;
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
    itineraryLink = null;
    controller = new AbortController();
    const { signal } = controller;
    updateNavigation();
    const snapshot = route;
    const { view, mode, from, to, searchScope, searchPlaceRole, record } = snapshot;
    const queryPanel = showsQuery(snapshot);
    const collectionSearch = usesCollectionSearch(snapshot);
    const collectionTable = queryPanel && collectionSearch;
    const label = viewLabels.get(view);
    const container = h("div", { class: "workspace-page", "data-view": view });
    main.replaceChildren(h("p", { class: "workspace-notice", role: "status", text: "Loading " + label + "…" }));
    main.scrollTop = 0;
    if (moveFocus) main.focus({ preventScroll: true });

    try {
      if (snapshot.caseStudy) {
        const { renderItinerary } = await import("../itinerary/itinerary.js");
        if (signal.aborted) return;
        const exit = { caseStudy: null, station: null };
        main.replaceChildren(container);
        cleanup = renderItinerary({
          container, view, station: snapshot.station, signal,
          exitHref: routeQuery({ ...snapshot, ...exit }),
          onExit: () => { if (!signal.aborted) go(view, "all", exit); },
          onStation: station => {
            if (signal.aborted || station === route.station) return;
            route = { ...route, station };
            rememberRoute(false);
            updateNavigation();
          },
        });
        return;
      }
      const [mount, index, searchModules, homeSections] = await Promise.all([
        queryPanel && !collectionTable ? null : loadViews[view](),
        mode === "basket" || (queryPanel && !collectionTable) ? createSelectionIndex()
          : searchScope && !queryPanel ? getSearchIndex(snapshot, signal) : getIndex(snapshot.work),
        queryPanel ? loadViews.search() : null,
        view === "collections" ? import("./about.js") : null,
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
      let viewRegion = container;
      let homeIntroReady;
      if (homeSections) {
        const intro = h("div");
        viewRegion = h("div", { id: "collection-selection", tabindex: "-1" });
        const footer = h("div");
        container.append(intro, viewRegion, footer);
        itineraryLink = h("a", {
          text: "Follow Charlemagne’s journey to Rome",
          onclick: event => handleLink(event, () => go("map", "all", { caseStudy: "charlemagne" })),
        });
        updateNavigation();
        const revolutionUrl = "?view=map&scope=search&q=Revolution&searchMode=text&searchCollection=wienbibliothek-im-rathaus&searchFrom=1848&searchTo=1848&searchPlaceRole=publication";
        const revolutionLink = catalog.coverageScope === "full-open" && h("a", {
          href: revolutionUrl, text: "Map the Wienbibliothek’s records on revolution, 1848",
          onclick: event => handleLink(event, () => go("map", "all", {
            ...readRoute(revolutionUrl), work: collectionDraft ?? route.work,
          })),
        });
        homeIntroReady = homeSections.renderHomeIntro({ container: intro, itineraryLink, revolutionLink });
        homeSections.renderHomeFooter({ container: footer, catalog });
      }
      if (mountSearch) container.append(searchRegion);
      const mountList = mountSearch ? null : mount;
      const stopTable = mountList?.({
        ...repository,
        container: viewRegion, catalog, work, previousView: snapshot.previousView, view,
        from: resultsScope ? null : from, to: resultsScope ? null : to,
        mode: mode === "focus" && !focus ? "all" : mode, signal,
        searchScope: resultsScope, searchBackLink, record,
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
        geographyOptions: {
          unknownPlaceProposals: snapshot.unknownPlaceProposals,
          from: snapshot.cubeFrom, to: snapshot.cubeTo,
          searchFrom: resultsScope ? snapshot.search.from : null,
          searchTo: resultsScope ? snapshot.search.to : null,
          floor: snapshot.cubeFloor,
          withoutPlace: snapshot.cubeUnplaced,
          writer: snapshot.cubeWriter,
          hiddenCollections: view === "cube" ? snapshot.hiddenCubeCollections : [],
          camera: snapshot.geographyCamera?.[view],
          control: snapshot.geographyControl,
        },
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
      if (homeSections && location.hash === COLLECTION_ANCHOR) {
        viewRegion.focus({ preventScroll: true });
        viewRegion.scrollIntoView();
        const scrollTop = main.scrollTop;
        homeIntroReady.then(() => {
          if (!signal.aborted && location.hash === COLLECTION_ANCHOR
              && document.activeElement === viewRegion && main.scrollTop === scrollTop) {
            viewRegion.scrollIntoView();
          }
        });
      }
    } catch {
      if (!signal.aborted) failure(main, label + " could not be loaded.", () => render(true));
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
      return {
        searchPosition: null, focus: null, record: null,
        searchScope: collectionSearch || Boolean(query.trim()),
        searchWithinWork: !collectionSearch && Boolean(query.trim()),
        search: { ...route.search, query },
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
