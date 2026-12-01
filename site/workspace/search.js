import { h, nRecords, num } from "../shared/dom.js";
import { unclassifiedType, yearText } from "./labels.js";
import {
  loadSuggestionLabels, normalizeSearch, searchAvailable, searchExcerpt, searchRecords, searchSuggestions,
} from "./search-data.js";

const pageSize = 25;
const defaults = { query: "", collection: "", type: "", date: "", from: null, to: null };

function selectField(name, title, entries, value, change) {
  const control = h("select", { name, onchange: () => change(name, control.value) },
    entries.map(([id, label]) => h("option", { value: id, text: label, "data-label": label })));
  if ([...control.options].some(option => option.value === value)) control.value = value;
  return h("label", {}, h("span", { text: title }), control);
}

function navigate(event, action) {
  if (event.button || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
  event.preventDefault();
  action();
}

function highlighted({ before, highlight, after }) {
  return [before, highlight && h("mark", { text: highlight }), after];
}

export function renderSearch({
  container, catalog, signal, search, setSearch, openSearchResults, searchResultUrl,
  searchPosition, restoreSearchPosition,
}) {
  let state = { ...defaults, ...search };
  let request;
  let suggestions = [];
  let suggestionRequest;
  let suggestionLabels = [];
  let suggestionGeneration = 0;
  let activeOption = -1;
  let resultIds = [];
  const institutions = new Map(catalog.collections.map(row => [row.id, row.institution || row.id]));
  const types = [...catalog.types];
  if (!types.some(type => type.id === unclassifiedType.id)) types.push(unclassifiedType);
  const input = h("input", {
    id: "ws-search-query", name: "query", type: "search", role: "combobox", autocomplete: "off",
    "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": "ws-search-suggestions",
    oninput: () => showSuggestions(), onfocus: () => showSuggestions(), onblur: () => closeSuggestions(),
    onkeydown: handleSuggestions,
  });
  input.value = state.query;
  const listbox = h("ul", { id: "ws-search-suggestions", class: "ws-search-suggestions", role: "listbox",
    "aria-label": "Search suggestions", hidden: true });
  const from = yearField("from", "From year");
  const to = yearField("to", "To year");
  const refinement = h("div", { class: "ws-search-refine", hidden: true },
    selectField("collection", "Collection", [["", "All collections"], ...institutions], state.collection, refine),
    selectField("type", "Type", [["", "All object types"], ...types.map(row => [row.id, row.label])], state.type, refine),
    selectField("date", "Date", [["", "All dates"], ["dated", "Dated"], ["undated", "Undated"]], state.date, refine),
    from.label, to.label);
  const status = h("p", { class: "ws-search-status", role: "status" });
  const actions = h("div", { class: "ws-search-actions" });
  const results = h("ol", { class: "ws-search-results", role: "list", "aria-label": "Search results" });
  const more = h("div", { class: "ws-search-more" });
  const form = h("form", { class: "ws-search-form", role: "search", onsubmit: event => {
    event.preventDefault();
    submit();
  } },
    h("label", { for: input.id, text: "Name, subject, phrase or identifier" }),
    h("div", { class: "ws-search-query" }, h("div", { class: "ws-search-combobox" }, input, listbox),
      h("button", { class: "ws-search-submit", type: "submit", text: "Find", "data-search-key": "submit" })),
    refinement);
  container.append(h("section", { class: "ws-search", "aria-labelledby": "ws-search-title" },
    h("h1", { id: "ws-search-title", text: "Search objects" }), form,
    h("div", { class: "ws-search-summary" }, status, actions), results, more));

  function yearField(name, title) {
    const control = h("input", {
      name, type: "number", step: 1, onchange: () => {
        if (!control.reportValidity()) return;
        const value = control.value === "" ? null : control.valueAsNumber;
        if (value == null || Number.isSafeInteger(value)) refine(name, value);
      },
    });
    control.value = state[name] ?? "";
    control.disabled = state.date === "undated";
    return { label: h("label", {}, h("span", { text: title }), control), control };
  }

  function closeSuggestions() {
    suggestionGeneration++;
    suggestions = [];
    activeOption = -1;
    listbox.hidden = true;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  function showSuggestions() {
    closeSuggestions();
    const generation = suggestionGeneration;
    const value = input.value;
    const show = () => {
      suggestions = searchSuggestions(catalog, value, suggestionLabels);
      if (!suggestions.length) return;
      listbox.replaceChildren(...suggestions.map((label, index) => h("li", {
        id: `ws-search-option-${index}`, role: "option", "aria-selected": "false", text: label,
        onpointerdown: event => event.preventDefault(),
        onclick: () => choose(label),
      })));
      listbox.hidden = false;
      input.setAttribute("aria-expanded", "true");
    };
    show();
    if (suggestionLabels.length || !searchAvailable(catalog)) return;
    suggestionRequest ??= loadSuggestionLabels(catalog).then(labels => {
      suggestionLabels = labels;
    }).catch(() => { suggestionRequest = undefined; });
    suggestionRequest.then(() => {
      if (suggestionLabels.length && generation === suggestionGeneration && activeOption < 0 && !signal?.aborted) show();
    });
  }

  function choose(label) {
    input.value = label;
    input.focus();
    submit();
  }

  function handleSuggestions(event) {
    if (event.isComposing) return;
    const { key } = event;
    if (key === "Escape" && !listbox.hidden) {
      event.preventDefault();
      closeSuggestions();
    } else if (key === "Enter" && activeOption >= 0) {
      event.preventDefault();
      choose(suggestions[activeOption]);
    } else if (key === "ArrowDown" || key === "ArrowUp") {
      if (listbox.hidden) showSuggestions();
      if (!suggestions.length) return;
      event.preventDefault();
      activeOption = key === "ArrowDown" ? (activeOption + 1) % suggestions.length
        : (activeOption < 0 ? suggestions.length - 1 : (activeOption + suggestions.length - 1) % suggestions.length);
      for (const [index, option] of [...listbox.children].entries()) {
        option.setAttribute("aria-selected", String(index === activeOption));
      }
      const option = listbox.children[activeOption];
      input.setAttribute("aria-activedescendant", option.id);
      option.scrollIntoView({ block: "nearest" });
    }
  }

  function refine(name, value) {
    state = { ...state, [name]: value };
    if (state.date === "undated") {
      state.from = null;
      state.to = null;
    }
    if (state.from != null && state.to != null && state.from > state.to) {
      [state.from, state.to] = [state.to, state.from];
    }
    from.control.value = state.from ?? "";
    to.control.value = state.to ?? "";
    from.control.disabled = to.control.disabled = state.date === "undated";
    setSearch({ ...state });
    run();
  }

  function submit() {
    closeSuggestions();
    state = { ...state, query: input.value.trim() };
    setSearch({ ...state });
    run();
  }

  function link(view, text, record, children = [text]) {
    const ids = resultIds;
    const attrs = {
      class: record ? "ws-search-record" : "ws-search-view",
      "data-search-key": record ? "record-" + record.id : "view-" + view,
      onclick: event => navigate(event, () => openSearchResults(view, ids, record)),
    };
    if (searchResultUrl) return h("a", { ...attrs, href: searchResultUrl(view, record) }, children);
    return h("button", { ...attrs, type: "button" }, children);
  }

  function resultRow(record) {
    const title = record.title || "Untitled object";
    const titleMatches = record.match.field === 1 && record.match.text === title;
    const excerpt = searchExcerpt(record.match, titleMatches);
    return h("li", { class: "ws-search-result" },
      h("div", { class: "ws-search-record-line" },
        link("explorer", title, record, titleMatches ? highlighted(excerpt) : [title]),
        h("span", { class: "ws-search-collection", text: institutions.get(record.collectionId) ?? record.collectionId }),
        record.time && h("span", { class: "ws-search-year", text: yearText(record.time) })),
      !titleMatches && h("p", { class: "ws-search-excerpt" },
        h("span", { class: "ws-search-excerpt-label", text: excerpt.label }), " ", highlighted(excerpt)));
  }

  function renderPage(records, start = 0, visible = pageSize) {
    const nodes = records.slice(start, start + visible).map(resultRow);
    results.append(...nodes);
    more.replaceChildren();
    if (start > 0) nodes[0]?.querySelector(".ws-search-record")?.focus();
    const next = start + nodes.length;
    if (next < records.length) {
      more.append(h("button", {
        type: "button", class: "text-btn", text: "Show more results",
        "data-search-key": "more",
        onclick: () => renderPage(records, next),
      }));
    }
  }

  function showError(retry) {
    status.replaceChildren("The search index is unavailable.", ...(retry ? [" ",
      h("button", { type: "button", class: "text-btn", text: "Retry", onclick: retry })] : []));
  }

  function showFacets(facets) {
    for (const select of refinement.querySelectorAll("select")) {
      for (const option of select.options) {
        const count = facets?.[select.name].get(option.value);
        option.textContent = count ? `${option.dataset.label} (${num(count)})` : option.dataset.label;
      }
    }
  }

  async function run(position) {
    request?.abort();
    request = new AbortController();
    const own = request.signal;
    resultIds = [];
    actions.replaceChildren();
    results.replaceChildren();
    more.replaceChildren();
    showFacets();
    const hasQuery = Boolean(normalizeSearch(state.query));
    refinement.hidden = !hasQuery;
    try {
      if (!searchAvailable(catalog)) {
        showError();
        return;
      }
      if (!hasQuery) {
        status.textContent = "";
        return;
      }
      status.textContent = "Searching…";
      const { records, counts, facets } = await searchRecords(catalog, state, { signal: own });
      if (own.aborted || signal?.aborted) return;
      showFacets(facets);
      if (!records.length) {
        status.textContent = "No matching records. Try another query or change the filters.";
        return;
      }
      resultIds = records.map(record => record.id);
      status.textContent = nRecords(records.length);
      actions.append(link("explorer", "Explorer"),
        h("div", { class: "ws-search-geography", role: "group", "aria-label": "Depicted place" },
          h("span", { text: "Depicted place", "aria-hidden": "true" }),
          link("map", `Map (${num(counts.map)})`),
          link("cube", `Space-time cube (${num(counts.cube)})`)));
      renderPage(records, 0, Math.max(pageSize, position?.visible ?? 0));
    } catch {
      if (!own.aborted && !signal?.aborted) showError(() => {
        input.focus();
        run();
      });
    } finally {
      if (position && !own.aborted && !signal?.aborted) restoreSearchPosition?.(position);
    }
  }

  run(searchPosition);
  return () => request?.abort();
}
