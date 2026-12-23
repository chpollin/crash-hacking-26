import { h, icon, num } from "../shared/dom.js";
import { bookmarkButton } from "./bookmark.js";
import { glyphFor } from "./collection-type-figure.js";
import { unclassifiedType, yearText } from "./labels.js";
import {
  filterProposalSearchRecords, loadSuggestionLabels, normalizeSearch, searchAvailable, searchExcerpt, SearchQueryError,
  searchRecords, searchSuggestions, searchUsesVariants, umlautSpelling,
} from "./search-data.js";

const pageSize = 30;
const defaults = { query: "", collection: "", type: "", date: "", from: null, to: null };
// Each query shows another kind of entry: a place, a person, a theme and the start of a word.
const exampleQueries = ["Schönbrunn", "Egon Schiele", "Karl der Große", "radier*"];
const collectionOrder = new Intl.Collator("en", { sensitivity: "base" });

function selectField(name, title, entries, value, change) {
  const labelId = "ws-search-label-" + name;
  const control = h("select", { name, "aria-labelledby": labelId, onchange: () => change(name, control.value) },
    entries.map(([id, label]) => h("option", { value: id, text: label, "data-label": label })));
  if ([...control.options].some(option => option.value === value)) control.value = value;
  return h("label", {}, h("span", { id: labelId, text: title }), control);
}

function navigate(event, action) {
  if (event.button || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
  event.preventDefault();
  action();
}

function highlighted({ parts }) {
  return parts.map(({ text, hit }) => hit ? h("mark", { text }) : text);
}

const modeIcon = variants => variants
  ? h("span", { class: "ws-search-mode-icon", "aria-hidden": "true", text: "Aa" }) : icon("search");

export function renderSearch({
  container, catalog, signal, search, setSearch, openSearchResults, searchResultUrl,
  searchPosition, restoreSearchPosition, record: initialRecord,
  basket, mark, unmark, openRecord, clearRecord, lookup, loadDetail, allowedIds, allCollectionsLabel = "All", searchScopeLabel, scopeSummary, scopeLink,
  workingObjects,
}) {
  let state = { ...defaults, ...search };
  let request;
  let suggestions = [];
  let suggestionRequest;
  let suggestionLabels = [];
  let suggestionGeneration = 0;
  let countTimer;
  let countRequest;
  let activeOption = -1;
  let resultIds = [];
  let expanded;
  let detailRequest = 0;
  const groups = new Map();
  const visibleRows = new Map();
  const institutions = new Map(catalog.collections.map(row => [row.id, row.institution || row.id]));
  const types = [...catalog.types.filter(type => type.id !== unclassifiedType.id), unclassifiedType];
  const typeById = new Map(types.map(type => [type.id, type]));
  const input = h("input", {
    id: "ws-search-query", name: "query", type: "text", enterkeyhint: "search", role: "combobox", autocomplete: "off",
    placeholder: searchScopeLabel ?? "Name, subject, phrase or identifier",
    "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": "ws-search-suggestions",
    oninput: () => { updateReset(); showSuggestions(); },
    onfocus: () => showSuggestions(), onblur: () => closeSuggestions(),
    onkeydown: handleSuggestions,
  });
  input.value = state.query;
  const listbox = h("ul", { id: "ws-search-suggestions", class: "ws-search-suggestions", role: "listbox",
    "aria-label": "Search suggestions", hidden: true });
  const from = yearField("from", "From year");
  const to = yearField("to", "To year");
  const dateLabels = new Map([["", "Any date"], ["dated", "Dated"], ["undated", "Undated"], ["range", "Year range"]]);
  const dateSummary = h("summary", { "data-search-key": "date", "aria-label": "Dating" });
  const dateButtons = new Map([...dateLabels].map(([value, label]) => [value,
    h("button", { type: "button", text: label, onclick: () => {
      dating.open = false;
      dateSummary.focus();
      refine("date", value);
    } })]));
  const dating = h("details", { class: "ws-search-dating", onkeydown: event => {
    if (event.key !== "Escape" || !dating.open) return;
    event.preventDefault();
    dating.open = false;
    dateSummary.focus();
  } }, dateSummary, h("div", { class: "ws-search-date-options" }, [...dateButtons.values()]));
  function showDating(value) {
    const label = dateLabels.get(value);
    dateSummary.textContent = label;
    dateSummary.setAttribute("aria-label", `Dating, ${label}`);
    for (const [option, button] of dateButtons) button.setAttribute("aria-pressed", String(value === option));
  }
  showDating(state.from != null || state.to != null ? "range" : state.date);
  const refinement = h("div", { class: "ws-search-refine", hidden: true },
    selectField("collection", "Collection", [["", allCollectionsLabel], ...institutions], state.collection, refine),
    selectField("type", "Object type", [["", "All"], ...types.map(row => [row.id, row.label])], state.type, refine),
    h("div", { class: "ws-search-date-field" }, h("span", { text: "Dating" }), dating));
  const yearRange = h("div", { class: "ws-search-years", hidden: state.from == null && state.to == null }, from.label, to.label);
  const fieldChoices = [["", "All records"], ["any", "Place or dating"], ["place", "Place"], ["date", "Dating"]];
  const methodChoices = [["", "Either method"], ["rule", "Rule-based"], ["llm", "LLM"], ["both", "Both on the same value"]];
  const field = selectField("proposalField", "Proposal field", fieldChoices, state.proposalField, refine);
  const method = selectField("proposalMethod", "Proposal method", methodChoices, state.proposalMethod, refine);
  const proposalSummary = h("summary", { "data-search-key": "proposals" });
  const proposals = h("details", { class: "ws-search-proposals", open: Boolean(state.proposalField) }, proposalSummary,
    h("div", { class: "ws-proposal-controls" }, field, method));
  function showProposals() {
    const active = Boolean(state.proposalField);
    field.querySelector("select").value = state.proposalField || "";
    method.querySelector("select").value = state.proposalMethod || "";
    method.querySelector("select").disabled = !active;
    proposalSummary.textContent = active
      ? `Values added by a rule or a language model (LLM): ${new Map(fieldChoices).get(state.proposalField)}, ${new Map(methodChoices).get(state.proposalMethod || "")}`
      : "Values added by a rule or a language model (LLM)";
  }
  const status = h("p", { class: "ws-search-status", role: "status" });
  let matches = [];
  function changeSort(value, group, column) {
    if ((state.sort || "") === value) return;
    const visible = visibleRows.size;
    if (value) state.sort = value;
    else delete state.sort;
    updateReset();
    setSearch({ ...state });
    closeDetail();
    groups.clear();
    visibleRows.clear();
    results.replaceChildren();
    renderPage(groupResults(matches), 0, visible);
    groups.get(group.id)?.headers?.[column]?.focus();
  }

  function sortHeading(group, column, label, options) {
    if (matches.length < 2) return h("span", { class: `ws-column-${column}`, text: label });
    const active = options.find(([value]) => value && value === state.sort);
    const summary = h("summary", {
      "data-search-key": `sort-${group.id}-${column}`,
      "data-sort-active": active?.[0],
      "aria-label": active ? `${label}, ${active[1]}` : label,
    }, label, h("span", { "aria-hidden": "true", text: active?.[2] ?? "▾" }));
    const menu = h("details", { class: `ws-column-sort ws-column-${column}`, name: "explore-sort", onkeydown: event => {
      if (event.key === "Escape" && menu.open) {
        event.preventDefault();
        menu.open = false;
        summary.focus();
      }
    } }, summary, h("div", { class: "ws-search-date-options" },
      options.map(([value, name]) => h("button", { type: "button", text: name,
        "aria-pressed": String((state.sort || "") === value), onclick: () => {
          menu.open = false;
          summary.focus();
          changeSort(value, group, column);
        } }))));
    group.headers[column] = summary;
    return menu;
  }

  function groupHeadings(group) {
    group.headers = {};
    const defaultOrder = state.query ? "Relevance" : "Default title order";
    return h("div", { class: "ws-search-columns" },
      sortHeading(group, "title", "Title", [["title", "Title A–Z", "↑"], ["", defaultOrder]]),
      showsTypes(group) && h("span", { class: "ws-column-type", text: "Type" }),
      sortHeading(group, "date", "Dating", [["oldest", "Oldest first", "↑"], ["newest", "Newest first", "↓"], ["", defaultOrder]]),
      h("span", { class: "ws-column-basket", text: "Saved" }));
  }
  const actions = h("div", { class: "ws-search-actions" });
  const results = h("div", { class: "ws-search-results", "aria-label": "Search results" });
  const more = h("div", { class: "ws-search-more" });
  const reset = h("button", { class: "ws-search-reset", type: "button", text: "Reset", "aria-label": "Reset search",
    "data-search-key": "reset-search", hidden: true, onclick: () => resetSearch(true) });
  const searchMode = h("span", { class: "ws-search-mode", hidden: true });
  // Only a phone shows this button. A wide screen has all filters in sight.
  const filters = h("button", { class: "ws-search-filters", type: "button", "aria-expanded": "false", "data-search-key": "filters",
    onclick: () => filters.setAttribute("aria-expanded", String(filters.getAttribute("aria-expanded") !== "true")) });
  function showFilterCount() {
    const count = [state.collection, state.type, state.date || state.from != null || state.to != null, state.proposalField].filter(Boolean).length;
    filters.textContent = count ? `Filters (${count})` : "Filters";
    filters.setAttribute("aria-label", count ? `Filters, ${count} set` : "Filters");
  }
  const form = h("form", { class: "ws-search-form", role: "search", onsubmit: event => {
    event.preventDefault();
    submit();
  } },
    h("div", { class: "ws-search-query" },
      (scopeSummary || scopeLink) && h("div", { class: "ws-search-label" }, scopeSummary, searchMode, scopeLink),
      h("div", { class: "ws-search-combobox" },
      h("label", { class: "visually-hidden", for: input.id, text: searchScopeLabel ?? "Search objects" }), input, listbox),
      h("div", { class: "ws-search-buttons" },
        h("button", { class: "ws-search-submit", type: "submit", text: "Find", "data-search-key": "submit" }), reset)),
    filters, refinement, yearRange, h("div", { class: "ws-search-count" }, status), proposals);
  container.append(h("section", { class: "ws-search", "aria-label": "Search objects" },
    form, actions, results, more));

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
    clearTimeout(countTimer);
    countRequest?.abort();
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
    const value = input.value.trim();
    const show = () => {
      if (normalizeSearch(value).length < 2) return;
      const candidates = [value, ...searchSuggestions(catalog, value, suggestionLabels)];
      suggestions = [value];
      const counts = candidates.map(() => h("span", { class: "ws-suggestion-count" }));
      const relatedOptions = h("ul", { role: "presentation", class: "ws-related-options" });
      const related = h("li", { role: "group", "aria-label": "Related searches" },
        h("span", { class: "ws-related-heading", "aria-hidden": "true", text: "Related searches" }), relatedOptions);
      const entries = candidates.map((label, index) => {
        const variants = index > 0 && searchUsesVariants(catalog, label);
        const kind = variants ? "Name variants" : "Full text";
        return h("li", {
          id: `ws-search-option-${index}`, role: "option", "aria-selected": "false",
          "aria-label": index === 0 ? `Search for “${label}”` : label,
          "aria-description": kind,
          onpointerdown: event => event.preventDefault(),
          onclick: () => choose(suggestions.indexOf(label)),
        }, modeIcon(variants), h("span", {}, index === 0 ? `Search for “${label}”` : label,
          (index === 0 || variants) && h("small", { class: "ws-suggestion-kind", text: kind })), counts[index]);
      });
      listbox.replaceChildren(entries[0]);
      listbox.hidden = false;
      input.setAttribute("aria-expanded", "true");
      clearTimeout(countTimer);
      countRequest?.abort();
      if (!searchAvailable(catalog)) return;
      countTimer = setTimeout(async () => {
        const controller = new AbortController();
        countRequest = controller;
        const current = controller.signal;
        for (const [index, query] of candidates.entries()) {
          if (current.aborted || signal?.aborted || generation !== suggestionGeneration) break;
          if (query.includes("*")) continue;
          try {
            const mode = index === 0 ? "text" : undefined;
            const { records } = await searchRecords(catalog, { ...state, query, mode }, { signal: current, allowedIds });
            if (current.aborted || signal?.aborted || generation !== suggestionGeneration) break;
            if (index > 0 && !records.length) continue;
            const label = `${num(records.length)} ${records.length === 1 ? "result" : "results"}`;
            counts[index].textContent = label;
            entries[index].setAttribute("aria-description",
              (index > 0 && searchUsesVariants(catalog, query) ? "Name variants, " : "Full text, ") + label);
            if (index > 0) {
              suggestions.push(query);
              if (!related.parentNode) listbox.append(related);
              relatedOptions.append(entries[index]);
            }
          } catch {
            // Direct full-text submission remains available if counting fails.
          }
        }
      }, 300);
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

  function choose(index) {
    input.value = suggestions[index];
    input.focus();
    submit(index === 0 ? "text" : "variants");
  }

  function handleSuggestions(event) {
    if (event.isComposing) return;
    const { key } = event;
    if (key === "Escape" && !listbox.hidden) {
      event.preventDefault();
      closeSuggestions();
    } else if (key === "Enter" && activeOption >= 0) {
      event.preventDefault();
      choose(activeOption);
    } else if (key === "ArrowDown" || key === "ArrowUp") {
      if (listbox.hidden) showSuggestions();
      if (!suggestions.length) return;
      event.preventDefault();
      activeOption = key === "ArrowDown" ? (activeOption + 1) % suggestions.length
        : (activeOption < 0 ? suggestions.length - 1 : (activeOption + suggestions.length - 1) % suggestions.length);
      const options = listbox.querySelectorAll('[role="option"]');
      for (const [index, option] of options.entries()) {
        option.setAttribute("aria-selected", String(index === activeOption));
      }
      const option = options[activeOption];
      input.setAttribute("aria-activedescendant", option.id);
      option.scrollIntoView({ block: "nearest" });
    }
  }

  function refine(name, value) {
    closeSuggestions();
    state = { ...state, [name]: value === "range" && name === "date" ? "" : value };
    if (name === "proposalField" && !value) delete state.proposalMethod;
    if (name === "date") {
      showDating(value);
      yearRange.hidden = value !== "range";
    }
    if (name === "date" && value !== "range") {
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

  function submit(mode) {
    closeSuggestions();
    const query = input.value.trim();
    const selectedMode = mode ?? (query === state.query ? state.mode : undefined);
    state = { ...state, query };
    if (selectedMode === "text" && query) state.mode = "text";
    else delete state.mode;
    setSearch({ ...state });
    run();
  }

  function examples() {
    return h("p", { class: "ws-search-examples" }, "For example ", exampleQueries.flatMap((query, i) => [i ? ", " : "",
      h("button", { class: "text-btn", type: "button", text: query, onclick: () => {
        input.value = query;
        submit();
      } })]));
  }

  function hasFilters() {
    return state.proposalField || state.collection || state.type || state.date || state.from != null || state.to != null;
  }

  function updateReset() {
    reset.hidden = !input.value && !state.query && !state.sort && !hasFilters();
  }

  function resetSearch(all) {
    closeSuggestions();
    const { query, sort: order, mode } = state;
    state = all ? { ...defaults } : { ...defaults, query, ...(order ? { sort: order } : {}), ...(mode ? { mode } : {}) };
    input.value = state.query;
    for (const select of refinement.querySelectorAll("select")) select.value = "";
    from.control.value = to.control.value = "";
    from.control.disabled = to.control.disabled = false;
    yearRange.hidden = true;
    dating.open = false;
    showDating("");
    setSearch({ ...state });
    run();
    input.focus();
  }

  function link(view, text, record, children = [text]) {
    const ids = resultIds;
    const attrs = {
      class: record ? "ws-search-record" : "ws-search-view",
      "data-search-key": record ? "record-" + record.id : "view-" + view,
      "aria-expanded": record ? "false" : null,
      onclick: event => navigate(event, () => {
        if (!record) openSearchResults(view, ids);
        else if (expanded?.id === record.id) closeDetail(true);
        else {
          openRecord?.(record.id);
          showDetail(record, event.currentTarget, true);
        }
      }),
    };
    if (searchResultUrl) return h("a", { ...attrs, href: searchResultUrl(view, record), onkeydown: record && (event => {
      if (event.key !== " " || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      if (!event.repeat) event.currentTarget.click();
    }) }, children);
    return h("button", { ...attrs, type: "button" }, children);
  }

  /** A group in which this tool classified nothing needs no column of empty signs. */
  function showsTypes(group) {
    return group.records.some(({ types: ids }) => ids.some(id => id !== unclassifiedType.id));
  }

  function resultRow(record, typed) {
    const title = record.title || "Untitled object";
    const titleMatches = record.match?.field === 1 && record.match.text === title;
    const excerpt = record.match && searchExcerpt(record.match, titleMatches);
    const titleWording = ` ${normalizeSearch(title)} `;
    const repeatedName = record.match?.field >= 2 && record.match.field <= 3
      && titleWording.includes(` ${normalizeSearch(record.match.text)} `);
    const titleExcerpt = titleMatches ? excerpt : repeatedName ? searchExcerpt({ ...record.match, text: title }, true) : null;
    const showExcerpt = excerpt && !titleExcerpt;
    const typeIds = record.types.length ? record.types : [unclassifiedType.id];
    const typeLabels = typeIds.map(id => {
      const type = typeById.get(id) ?? { id, label: id };
      return h("span", { class: "ws-type-label", tabindex: "0", role: "img", "aria-label": type.label, "data-tip": type.label }, glyphFor(type));
    });
    const save = basket && bookmarkButton({ ids: [record.id], basket, mark, unmark, title,
      attributes: { class: "text-btn ws-search-save", "data-search-key": "basket-" + record.id } });
    return h("li", { class: "ws-search-result", "data-record-id": record.id, onkeydown: event => {
      if (event.key === "Escape" && expanded?.id === record.id) {
        event.preventDefault();
        closeDetail(true);
      }
    } },
      h("div", { class: "ws-search-record-line" },
        link("explore", title, record, [icon("chevron"),
          h("span", {}, titleExcerpt ? highlighted(titleExcerpt) : title)]),
        typed && h("span", { class: "ws-search-types" }, typeLabels),
        h("span", { class: "ws-search-year", text: record.time ? yearText(record.time) : "Undated" }),
        basket && save),
      showExcerpt && h("p", { class: "ws-search-excerpt" },
        h("span", { class: "ws-search-excerpt-label", text: excerpt.label }), " ", highlighted(excerpt)));
  }

  function closeDetail(updateRoute = false) {
    if (!expanded) return;
    const { card, trigger } = expanded;
    expanded = null;
    detailRequest++;
    trigger.setAttribute("aria-expanded", "false");
    trigger.removeAttribute("aria-controls");
    card.remove();
    if (updateRoute) {
      clearRecord?.();
      trigger.focus();
    }
  }

  async function showDetail(record, trigger, reveal) {
    closeDetail();
    const current = ++detailRequest;
    const content = h("div", {}, h("p", { role: "status", text: "Loading record…" }));
    const card = h("section", { id: "ws-search-record-card", class: "ws-explorer-detail ws-search-detail",
      "aria-label": record.title || record.id }, content);
    expanded = { id: record.id, card, trigger };
    trigger.setAttribute("aria-expanded", "true");
    trigger.setAttribute("aria-controls", card.id);
    trigger.closest(".ws-search-result").append(card);
    if (reveal) trigger.closest(".ws-search-result").scrollIntoView({ block: "nearest" });
    try {
      const [[object], { detailNodes }] = await Promise.all([
        record.match ? lookup([record.id]) : [record], import("./record-detail.js"),
      ]);
      if (current !== detailRequest || signal?.aborted) return;
      if (!object) throw new Error("Missing record");
      const detail = await loadDetail(object);
      if (current !== detailRequest || signal?.aborted) return;
      if (!detail) throw new Error("Missing record");
      const row = { ...object, collectionName: institutions.get(object.collectionId) };
      content.replaceChildren(...detailNodes(detail, row, id => typeById.get(id)?.label ?? id, state));
    } catch {
      if (current !== detailRequest || signal?.aborted) return;
      content.replaceChildren(h("p", { role: "alert", text: "The record could not be loaded." }),
        h("button", { class: "text-btn", type: "button", text: "Retry", onclick: () => {
          trigger.focus({ preventScroll: true });
          showDetail(record, trigger, true);
        } }));
    }
  }

  function renderPage(records, start = 0, visible = pageSize) {
    const nodes = records.slice(start, start + visible).map(record => {
      const group = groups.get(record.collectionId);
      if (!group.list) {
        group.list = h("ul", { role: "list", "aria-label": group.name });
        results.append(h("section", { class: showsTypes(group) ? "ws-search-group" : "ws-search-group ws-search-untyped", "data-collection": record.collectionId },
          state.collection !== group.id && h("h2", {}, group.name, groups.size > 1 &&
            h("span", { class: "num", "data-tip": "Results in this collection" }, num(group.records.length),
              h("span", { class: "visually-hidden", text: group.records.length === 1 ? " result" : " results" }))),
          groupHeadings(group), group.list));
      }
      const row = resultRow(record, showsTypes(group));
      visibleRows.set(record.id, row);
      group.list.append(row);
      return row;
    });
    more.replaceChildren();
    if (start > 0) nodes[0]?.querySelector(".ws-search-record")?.focus();
    const next = start + nodes.length;
    if (next < records.length) {
      more.append(h("span", { text: `Showing ${num(next)} of ${num(records.length)}` }), h("button", {
        type: "button", class: "text-btn", text: "Show more results",
        "data-search-key": "more",
        onclick: () => renderPage(records, next),
      }));
    }
  }

  function showError(retry) {
    status.dataset.message = "";
    status.replaceChildren("The search index is unavailable.", ...(retry ? [" ",
      h("button", { type: "button", class: "text-btn", text: "Retry", onclick: retry })] : []));
  }

  function showFacets(facets) {
    for (const [select, options] of facetOptions) {
      const selected = state[select.name];
      select.replaceChildren(...options.filter(option => {
        const count = facets?.[select.name].get(option.value);
        option.textContent = count && option.value !== selected
          ? `${option.dataset.label} (${num(count)})` : option.dataset.label;
        // A selection of one collection is already named by the first option.
        return !option.value || option.value === selected || (count > 0 && option.dataset.label !== options[0].dataset.label);
      }));
      select.value = selected || "";
    }
    for (const [value, button] of dateButtons) {
      const count = facets?.date.get(value);
      button.textContent = count ? `${dateLabels.get(value)} (${num(count)})` : dateLabels.get(value);
    }
  }

  function groupResults(records) {
    for (const record of records) {
      if (!groups.has(record.collectionId)) groups.set(record.collectionId, {
        id: record.collectionId, name: institutions.get(record.collectionId) ?? record.collectionId, records: [],
      });
      groups.get(record.collectionId).records.push(record);
    }
    for (const group of groups.values()) {
      if (state.sort === "title") group.records.sort((a, b) => collectionOrder.compare(a.title ?? "", b.title ?? ""));
      if (state.sort === "oldest" || state.sort === "newest") {
        const direction = state.sort === "oldest" ? 1 : -1;
        group.records.sort((a, b) => {
          if (!a.time || !b.time) return Number(!a.time) - Number(!b.time);
          return direction * (a.time.start - b.time.start);
        });
      }
    }
    return [...groups.values()].sort((a, b) => b.records.length - a.records.length
      || collectionOrder.compare(a.name, b.name) || a.id.localeCompare(b.id)).flatMap(group => group.records);
  }

  async function run(position, recordId) {
    updateReset();
    showFilterCount();
    request?.abort();
    request = new AbortController();
    const own = request.signal;
    delete status.dataset.message;
    resultIds = [];
    matches = [];
    closeDetail();
    actions.replaceChildren();
    results.replaceChildren();
    groups.clear();
    visibleRows.clear();
    more.replaceChildren();
    showFacets();
    const hasQuery = Boolean(normalizeSearch(state.query) || state.query.includes("*"));
    const variants = hasQuery && state.mode !== "text" && searchUsesVariants(catalog, state.query);
    searchMode.hidden = !hasQuery;
    if (hasQuery) searchMode.replaceChildren(modeIcon(variants),
      h("span", { text: variants ? "Name variants" : "Full text" }));
    const globalProposalSearch = Boolean(state.proposalField && !workingObjects);
    refinement.hidden = !hasQuery && !workingObjects?.length && !globalProposalSearch;
    proposals.hidden = workingObjects ? !workingObjects.length : !searchAvailable(catalog) || (!hasQuery && !globalProposalSearch);
    showProposals();
    try {
      if (!hasQuery && !workingObjects?.length && !globalProposalSearch) {
        status.textContent = "";
        if (!workingObjects && searchAvailable(catalog)) actions.append(examples());
        return;
      }
      if (hasQuery && !searchAvailable(catalog)) {
        showError();
        return;
      }
      status.textContent = "Searching…";
      const { records, counts, facets } = hasQuery || globalProposalSearch
        ? await searchRecords(catalog, state, { signal: own, allowedIds })
        : await filterProposalSearchRecords(catalog, [...workingObjects].sort((a, b) =>
          collectionOrder.compare(a.sortTitle || a.title || "", b.sortTitle || b.title || "") || a.id.localeCompare(b.id)), state, { signal: own });
      if (own.aborted || signal?.aborted) return;
      showFacets(facets);
      const respelled = !records.length && hasQuery && !hasFilters() && umlautSpelling(state.query);
      if (respelled) {
        const { records: found } = await searchRecords(catalog, { ...state, query: respelled }, { signal: own, allowedIds });
        if (own.aborted || signal?.aborted) return;
        if (found.length) {
          state = { ...state, query: respelled };
          input.value = respelled;
          setSearch({ ...state }, { replace: true });
          run(position, recordId);
          return;
        }
      }
      if (!records.length) {
        status.dataset.message = "";
        const collection = institutions.get(state.collection);
        const description = hasQuery ? `No results for “${state.query}”`
          : state.proposalField ? "No objects match these proposal filters" : "No results with these filters";
        status.textContent = collection ? `${description} in ${collection}.` : description + ".";
        if (hasFilters()) {
          actions.append(h("button", { class: "text-btn", type: "button", text: "Clear filters",
            onclick: () => resetSearch(false) }));
        }
        return;
      }
      resultIds = records.map(record => record.id);
      status.textContent = `${num(records.length)} ${records.length === 1 ? "result" : "results"}`;
      if (hasQuery && (counts.map || counts.cube)) {
        actions.append(h("div", { class: "ws-search-geography", role: "group", "aria-label": "Results with a depicted place" },
          h("span", { text: "Depicted places", "aria-hidden": "true" }),
          counts.map > 0 && link("map", `Map (${num(counts.map)})`),
          counts.cube > 0 && link("cube", `Space-time cube (${num(counts.cube)})`)));
      }
      matches = records;
      const ordered = groupResults(records);
      const recordIndex = ordered.findIndex(({ id }) => id === recordId);
      const recordPage = Math.ceil((recordIndex + 1) / pageSize) * pageSize;
      renderPage(ordered, 0, Math.max(pageSize, position?.visible ?? 0, recordPage));
      if (recordIndex >= 0) {
        const trigger = visibleRows.get(recordId).querySelector(".ws-search-record");
        showDetail(ordered[recordIndex], trigger, !position);
      }
    } catch (error) {
      if (own.aborted || signal?.aborted) return;
      if (error instanceof SearchQueryError) {
        status.dataset.message = "";
        status.textContent = error.message;
        return;
      }
      showError(() => {
        input.focus();
        run(position, recordId);
      });
    } finally {
      if (position && !own.aborted && !signal?.aborted) restoreSearchPosition?.(position);
    }
  }

  const facetOptions = [...refinement.querySelectorAll("select")].map(select => [select, [...select.options]]);
  run(searchPosition, initialRecord);
  return () => {
    closeSuggestions();
    request?.abort();
    detailRequest++;
  };
}
