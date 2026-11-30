import { resolveGeoOpen } from "../shared/place-selection.js";
import { h, nRecords, replaceKeepingFocus, safeUrl, years } from "../shared/dom.js";
import { objectTypeEvidence, placementEvidence } from "../shared/panel.js";
import { collectionYears, createAtlas, inTimelinePeriod, timelinePeriod } from "./atlas.js";
import { createComparison } from "./comparison.js";
import { createModelList } from "./model-list.js";
import { createPager } from "./pager.js";

const COLLECTIONS = { exploreCollection: null, exploreInterval: null, exploreDecade: null, explorePlace: null };
const CLEAR_RECORD = { bin: null, year: null, rec: null, openPlace: null, openDecade: null };
let figure;
let exploreModel;

function createExplore(ctx) {
  const { model, store } = ctx;
  const providers = model.meta.providers ?? {};
  let groups = [];
  let collections = [];
  let selectedCluster = null;
  let loaded = null;
  let detailKey = null;
  let pathKey = null;
  let request = 0;
  let browseDepth = 0;
  const title = h("h2", { id: "explore-title", tabindex: "-1" });
  const path = h("nav", { class: "explore-path", "aria-label": "Explore groups" });
  const status = h("p", { class: "explore-status", role: "status", hidden: true });
  const retry = h("button", { class: "text-btn", type: "button", text: "Retry", onclick: () => load(true) });
  const list = h("ul", { class: "explore-groups", role: "list" });
  const recordList = h("ul", { class: "explore-records", role: "list" });
  const intervalCount = h("p", { class: "explore-status", hidden: true });
  const atlas = createAtlas({ years: collectionYears(model), open: (collection, interval) => navigate({
    ...COLLECTIONS,
    exploreCollection: collection,
    exploreInterval: interval === "undated" ? null : interval,
    exploreDecade: interval === "undated" ? interval : null,
  }) });
  const pager = createPager(8, renderGroups);
  const recordPager = createPager(25, renderRecords);
  const compareButton = h("button", { class: "text-btn", type: "button", onclick: () => navigate({
    ...COLLECTIONS,
    compareMode: true,
    comparePair: store.state.comparePair ?? [...new Set([...collections.map(group => group.key), ...Object.keys(providers)])].slice(0, 2),
    ...(store.state.compareReturnPart ? { teil: store.state.compareReturnPart === "all" ? null : store.state.compareReturnPart } : {}),
    compareReturnPart: null,
  }) });
  const compareEntry = h("div", { class: "explore-path", hidden: Object.keys(providers).length < 2 }, compareButton);
  const browse = h("section", { "aria-labelledby": "explore-title" }, path, compareEntry, title, intervalCount, status, atlas.element, list, pager.element, recordList, recordPager.element);
  const evidence = createModelList({
    open: ctx.open,
    retry: ctx.retryModelRecords,
    back: () => store.set({ modelList: false, rec: null }).then(() => title.focus()),
  });
  const comparison = createComparison({
    providers,
    set: patch => store.set(patch),
    open: (collection, patch) => navigate({ ...COLLECTIONS, exploreCollection: collection, compareMode: false, ...patch }),
    back: () => navigate({ ...COLLECTIONS, compareMode: false }),
  });
  const element = h("div", { class: "explore" }, browse, comparison.element, evidence.element);
  const focusTarget = () => store.state.modelList ? evidence.element : store.state.compareMode ? comparison.title : title;

  function navigate(patch, restoreAtlas = null) {
    return store.set({ ...CLEAR_RECORD, ...patch }).then(() => {
      element.scrollTop = 0;
      if (!restoreAtlas || !atlas.focusLast(restoreAtlas)) focusTarget().focus({ preventScroll: true });
    });
  }

  function step(label, patch, restoreAtlas = null) {
    return h("button", { class: "text-btn", type: "button", text: label, onclick: () => navigate(patch, restoreAtlas) });
  }

  function choose(key) {
    if (browseDepth === 1) return navigate({ exploreDecade: key, explorePlace: null });
    return navigate({ explorePlace: key });
  }

  function renderGroups() {
    const rows = pager.slice(groups).map(({ key, label, n, approx }) =>
      h("li", {}, h("button", { class: "explore-group", type: "button", "data-key": String(key), onclick: () => choose(key) },
        h("span", { text: label }), h("span", { class: "explore-count", text: nRecords(n, approx) }))));
    replaceKeepingFocus(list, rows);
  }

  function announce(message = "", tryAgain = false) {
    status.hidden = !message;
    if (status.firstChild?.textContent !== message || status.contains(retry) !== tryAgain) {
      status.replaceChildren(...(tryAgain ? [message, retry] : [message]));
    }
  }

  function renderRecords() {
    const records = loaded?.records ?? [];
    const rows = recordPager.slice(records).map(record => {
      if (!selectedCluster.binIds.length) return indexedRecord(record);
      const bin = selectedCluster.binIds.find(id => model.findRecord([id], record.id));
      const date = h("span", { class: "explore-date", text: years(record.begin, record.end) });
      const button = h("button", {
        type: "button", class: "text-btn", "data-key": record.id, "aria-current": store.state.rec === record.id ? "true" : null,
        onclick: event => ctx.open({ bin, rec: record.id, opener: event.currentTarget }),
        text: record.title || "Untitled",
      });
      return h("li", {}, date, button);
    });
    replaceKeepingFocus(recordList, rows);
  }

  function indexedRecord(record) {
    const text = record.title || "Untitled";
    const date = h("span", { class: "explore-date", text: Number.isFinite(record.y) ? String(record.y) : "" });
    const summary = h("summary", { "data-key": record.id, text });
    const kulturpool = safeUrl(record.kp);
    const institution = safeUrl(record.url);
    const details = h("details", {
      open: store.state.rec === record.id,
      ontoggle: event => {
        const entry = event.currentTarget;
        if (!entry.isConnected) return;
        if (entry.open && store.state.rec !== record.id) store.set({ rec: record.id });
        if (!entry.open && store.state.rec === record.id) store.set({ rec: null });
      },
    }, summary,
      objectTypeEvidence(record),
      record.placement?.link ? placementEvidence(record, model.places) : null,
      record.timeOriginal && record.timeOriginal !== date.textContent ? h("p", { class: "explore-date", text: `Catalogue date: ${record.timeOriginal}` }) : null,
      kulturpool || institution ? h("p", { class: "explore-source" },
        kulturpool ? h("a", { href: kulturpool, text: "Kulturpool", "aria-label": `Kulturpool: ${text}` }) : null,
        institution ? h("a", { href: institution, text: "Institution", "aria-label": `Institution: ${text}` }) : null) : null);
    return h("li", {}, date, details);
  }

  async function load(retryRequested = false) {
    const id = ++request;
    loaded = null;
    renderRecords();
    announce("Loading record details…");
    const state = { ...store.state, providers: new Set([store.state.exploreCollection]) };
    const cluster = selectedCluster;
    const result = cluster.binIds.length ? await model.records(cluster.binIds, state, null, retryRequested) : await model.exploreRecords(state, retryRequested);
    if (id !== request) return;
    if (!result) {
      announce(`${nRecords(cluster.n, cluster.approx)}. This export provides a count for this group.`);
      return;
    }
    loaded = result;
    recordPager.showIndex(result.records.findIndex(record => record.id === store.state.rec));
    renderRecords();
    if (result.failedIds.length) {
      announce(result.allFailed ? "Record details could not be loaded. " : "Some record details could not be loaded. ", true);
      if (retryRequested) (recordList.querySelector("button") ?? retry).focus();
    } else {
      announce(result.records.length ? "" : "No record details match the current filters.");
      if (retryRequested) (recordList.querySelector("button") ?? title).focus();
    }
  }

  return {
    element,
    focusTarget,
    update(state, v) {
      browse.hidden = state.modelList || state.compareMode;
      comparison.element.hidden = state.modelList || !state.compareMode;
      evidence.element.hidden = !state.modelList;
      if (state.modelList) {
        evidence.update(v.modelRows, state, v.modelError);
        return;
      }
      collections = model.explore(v);
      if (state.compareMode) {
        request++;
        detailKey = null;
        loaded = null;
        comparison.update(state, collections);
        return;
      }
      compareButton.textContent = state.comparePair && state.exploreCollection ? "Back to comparison" : "Compare collections";
      const collection = collections.find(group => group.key === state.exploreCollection);
      const overview = state.exploreCollection == null;
      const interval = timelinePeriod(state.exploreInterval);
      const decades = collection?.children.filter(group => !interval || inTimelinePeriod(group.key, interval)) ?? [];
      const decade = decades.find(group => group.key === state.exploreDecade);
      browseDepth = decade ? 2 : collection ? 1 : 0;
      selectedCluster = decade?.children.find(group => group.key === state.explorePlace) ?? null;
      const current = selectedCluster ?? decade ?? collection;
      const nextPath = JSON.stringify([state.exploreCollection, state.exploreInterval, state.exploreDecade, state.explorePlace]);
      if (nextPath !== pathKey) {
        pathKey = nextPath;
        pager.reset();
        recordPager.reset();
      }
      title.textContent = interval && collection && !decade ? `${collection.label}, ${interval.label}` : current?.label ?? "Collections";
      intervalCount.hidden = !collection || !!selectedCluster || (!interval && !decade);
      intervalCount.textContent = intervalCount.hidden ? "" : decade
        ? nRecords(decade.n, decade.approx)
        : nRecords(decades.reduce((sum, group) => sum + group.n, 0), decades.some(group => group.approx));
      path.hidden = overview;
      replaceKeepingFocus(path, path.hidden ? [] : [
        step("Collections", COLLECTIONS, { collection: state.exploreCollection,
          period: interval?.key ?? (state.exploreDecade === "undated" ? "undated" : null) }),
        ...(decade || (interval && collection) ? [step(collection.label, { exploreInterval: null, exploreDecade: null, explorePlace: null })] : []),
        ...(interval && decade ? [step(interval.label, { exploreDecade: null, explorePlace: null })] : []),
        ...(selectedCluster ? [step(decade.label, { explorePlace: null })] : []),
      ]);
      groups = decade?.children ?? decades;
      browse.classList.toggle("is-overview", overview);
      atlas.setVisible(overview && collections.length > 0);
      list.hidden = overview || !!selectedCluster;
      list.classList.toggle("explore-groups", !overview);
      recordList.hidden = !selectedCluster;
      if (!selectedCluster) {
        request++;
        detailKey = null;
        loaded = null;
        recordPager.element.hidden = true;
        if (overview) {
          pager.element.hidden = true;
          list.replaceChildren();
          atlas.update(collections);
        } else renderGroups();
        announce((overview ? collections.length : groups.length) ? "" : "No records match the current filters.");
        return;
      }
      pager.element.hidden = true;
      const key = JSON.stringify([nextPath, selectedCluster.binIds, state.from, state.to, state.origins, state.roles, state.place, state.naturkunde, state.objectType]);
      if (key !== detailKey) {
        detailKey = key;
        recordPager.reset();
        load();
      } else if (loaded) renderRecords();
    },
  };
}

export const exploreView = {
  id: "explore",
  mount(container, ctx) {
    figure ??= createExplore(ctx);
    exploreModel = ctx.model;
    container.replaceChildren(figure.element);
  },
  unmount: () => figure?.element.remove(),
  update: (state, v) => figure?.update(state, v),
  focusTarget: () => figure?.focusTarget(),
  resolveOpen: (key, state, v) => resolveGeoOpen(exploreModel, key, state, v),
};
