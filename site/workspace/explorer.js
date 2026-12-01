import { fold, h, replaceKeepingFocus } from "../shared/dom.js";
import { intersectsTime, UNKNOWN_TYPE, validTime } from "./selection.js";
import { dateRoles, MISSING, originName, personRoles, placeRoles, roleLabel, unclassifiedType, yearText } from "./labels.js";

const PAGE_SIZE = 30;
const collator = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
const button = (text, onclick, attrs = {}) => h("button", { type: "button", text, onclick, ...attrs });

function facet(label, values, names) {
  const inputs = new Map([...values].sort((a, b) => collator.compare(names(a), names(b)))
    .map((value) => [value, h("input", { type: "checkbox" })]));
  return {
    node: h("fieldset", {}, h("legend", { text: label }),
      [...inputs].map(([value, input]) => h("label", {}, input, names(value)))),
    selected: () => new Set([...inputs].filter(([, input]) => input.checked).map(([value]) => value))
  };
}

export function compareExplorerRows(a, b, field, direction) {
  const value = (row) => {
    if (field === "year") return validTime(row.time) ? row.time.start : null;
    return field === "title" ? row.sortTitle || row.title : row.collectionName;
  };
  const left = value(a);
  const right = value(b);
  const missing = (value) => value == null || value === "";
  if (missing(left) !== missing(right)) return missing(left) ? 1 : -1;
  const order = field === "year" ? (left ?? 0) - (right ?? 0) : collator.compare(left ?? "", right ?? "");
  return order * direction || (a.id < b.id ? -1 : Number(a.id > b.id));
}

export function renderExplorer(ctx) {
  const { container, catalog, objects, focus, mode, basket, basketObjects, loadDetail, signal } = ctx;
  const collections = new Map(catalog.collections.map(({ id, name }) => [id, name]));
  const typeNames = new Map(catalog.types.map(({ id, label }) => [id, label]));
  typeNames.set(unclassifiedType.id, unclassifiedType.label);
  const typeIds = (row) => row.types?.length ? row.types : [UNKNOWN_TYPE];
  const typeName = (id) => typeNames.get(id) ?? id;
  const active = new Set(objects.map(({ id }) => id));
  const focused = new Set(focus?.ids ?? []);
  const known = new Map(basketObjects.map((row) => [row.id, row]));
  const base = mode === "basket" ? [...basket].map((id) => known.get(id) ?? { id, unavailable: true })
    : mode === "focus" ? objects.filter(({ id }) => focused.has(id)) : objects;
  const roles = row => [
    ...(row.time?.role ? [roleLabel(dateRoles, row.time.role)] : []),
    ...(row.places ?? []).filter(entry => entry.role).map(entry => roleLabel(placeRoles, entry.role)),
    ...(row.people ?? []).filter(entry => entry.role).map(entry => roleLabel(personRoles, entry.role)),
  ];
  const origins = (row) => [row.time?.origin, ...[...(row.places ?? []), ...(row.people ?? [])].map((entry) => entry.origin)].filter(Boolean);
  const rows = base.map((row) => ({
    ...row,
    collectionName: collections.get(row.collectionId),
    titleSearch: fold(row.title),
    placeSearch: (row.places ?? []).map(({ label }) => fold(label)),
    facetValues: [[row.collectionId], row.unavailable ? [] : typeIds(row), roles(row), origins(row)]
  }));
  const facets = [
    ["Collection", (id) => collections.get(id) ?? id],
    ["Object type", typeName],
    ["Role", label => label],
    ["Origin", originName]
  ].map(([label, names], i) => {
    const values = new Set(rows.flatMap((row) => row.facetValues[i]).filter(Boolean));
    return values.size ? { ...facet(label, values, names), index: i } : null;
  }).filter(Boolean);
  const query = h("input", { type: "search", placeholder: "Title or place", "aria-label": "Search title or place" });
  const from = h("input", { type: "number", step: 1 });
  const to = h("input", { type: "number", step: 1 });
  const dateError = h("p", { role: "status", hidden: true, text: "Enter a start year no later than the end year." });
  const controls = h("div", { class: "ws-explorer-tools" });
  const status = h("p", { class: "ws-explorer-status", role: "status" });
  const body = h("tbody");
  const sort = h("select", { "aria-label": "Sort objects" },
    [["title", "Title"], ["collection", "Collection"], ["year", "Start year"]].flatMap(([field, label]) => [
      h("option", { value: `${field}:1`, text: `${label} ↑` }),
      h("option", { value: `${field}:-1`, text: `${label} ↓` })
    ]));
  const paging = h("nav", { class: "ws-explorer-pages", "aria-label": "Result pages" });
  const dialogTitle = h("h2", { id: "ws-explorer-detail-title" });
  const dialogBody = h("div", { class: "ws-explorer-detail-body" });
  const closeDetail = button("Close", () => dialog.close(), { autofocus: true });
  const dialog = h("dialog", { class: "ws-explorer-detail", "aria-labelledby": dialogTitle.id },
    h("header", {}, dialogTitle, closeDetail), dialogBody);
  let page = 0;
  let request = 0;
  let matches = [];
  let invalidDates = false;
  let sortedBy = "";
  let sortedRows = rows;

  async function open(row) {
    const current = ++request;
    dialogTitle.textContent = row.title || MISSING;
    dialogBody.replaceChildren(h("p", { role: "status", text: "Loading record…" }));
    if (!dialog.open) dialog.showModal();
    try {
      const [detail, { detailNodes }] = await Promise.all([loadDetail(row), import("./record-detail.js")]);
      if (current !== request || signal?.aborted || !dialog.open) return;
      if (!detail) throw new Error("Missing record");
      dialogBody.replaceChildren(...detailNodes(detail, row, typeName));
    } catch {
      if (current !== request || signal?.aborted || !dialog.open) return;
      const retry = button("Retry", () => open(row));
      dialogBody.replaceChildren(h("p", { role: "alert", text: "The record could not be loaded." }), retry);
      retry.focus();
    }
  }

  function tableRow(row) {
    const remembered = basket.has(row.id);
    const title = row.title || (row.unavailable ? row.id : MISSING);
    const titleContent = row.unavailable ? title : button(title, () => open(row), { class: "ws-explorer-title", "data-key": `record-${row.id}` });
    const badge = row.unavailable ? "Unavailable in this data release"
      : !active.has(row.id) ? "Outside the working set" : null;
    const places = [...new Set((row.places ?? []).map(({ label, role }) => `${label ?? MISSING} (${roleLabel(placeRoles, role)})`))];
    function toggle() {
      if (remembered) ctx.unmark([row.id]);
      else ctx.mark([row.id]);
      if (container.contains(body)) draw(mode === "basket");
    }
    const cells = [
      [titleContent, badge && h("small", { class: "ws-explorer-badge", text: badge })],
      row.collectionName || MISSING,
      row.unavailable ? MISSING : typeIds(row).map(typeName).join(", "),
      places.join("; ") || MISSING,
      yearText(row.time),
      button(remembered ? "Remove" : "Save", toggle, {
        "aria-label": `${remembered ? "Remove from basket" : "Save to basket"}: ${title}`,
        "data-key": `basket-${row.id}`
      })
    ];
    return h("tr", { "data-record-id": row.id }, cells.map((cell, i) => h("td", { "data-label": columns[i] }, cell)));
  }

  function draw(refresh = true) {
    if (refresh) updateMatches();
    const pages = Math.ceil(matches.length / PAGE_SIZE);
    page = Math.max(0, Math.min(page, pages - 1));
    const label = mode === "basket" ? "Basket" : mode === "focus" ? focus?.label ? "Focus on " + focus.label : "Focus"
      : ctx.searchScope ? "Search results" : "Working set";
    status.textContent = `${label} (${matches.length.toLocaleString("en")} ${matches.length === 1 ? "object" : "objects"})`;
    const before = document.activeElement;
    const offset = page * PAGE_SIZE;
    replaceKeepingFocus(body, matches.length
      ? matches.slice(offset, offset + PAGE_SIZE).map(tableRow)
      : [h("tr", {}, h("td", { class: "ws-explorer-empty", colspan: 6, text: invalidDates ? "Check the date range." : "No objects match." }))]);
    const move = (delta) => {
      page += delta;
      draw(false);
      const first = body.rows[0];
      first?.scrollIntoView({ block: "start", inline: "nearest" });
      (first?.querySelector(".ws-explorer-title") ?? first?.querySelector("button"))?.focus({ preventScroll: true });
    };
    replaceKeepingFocus(paging, pages > 1 ? [
      button("Previous", () => move(-1), { disabled: page === 0, "data-key": "prev" }),
      h("span", { text: `Page ${page + 1} of ${pages}` }),
      button("Next", () => move(1), { disabled: page === pages - 1, "data-key": "next" })
    ] : []);
    if (before && !before.isConnected && document.activeElement === document.body) {
      (paging.querySelector("button:not(:disabled)") ?? query).focus({ preventScroll: true });
    }
  }

  function updateMatches() {
    const search = fold(query.value.trim());
    const lower = from.value === "" ? null : from.valueAsNumber;
    const upper = to.value === "" ? null : to.valueAsNumber;
    invalidDates = from.validity.badInput || to.validity.badInput
      || from.validity.stepMismatch || to.validity.stepMismatch
      || (lower !== null && upper !== null && lower > upper);
    dateError.hidden = !invalidDates;
    if (invalidDates) {
      matches = [];
      return;
    }
    if (sortedBy !== sort.value) {
      const [field, direction] = sort.value.split(":");
      const sign = Number(direction);
      sortedRows = [...rows].sort((a, b) => compareExplorerRows(a, b, field, sign));
      sortedBy = sort.value;
    }
    const filters = facets.map(({ index, selected }) => [index, selected()]).filter(([, values]) => values.size);
    const dated = lower !== null || upper !== null;
    const inBasket = mode === "basket";
    if (!search && !dated && !filters.length && !inBasket) {
      matches = sortedRows;
      return;
    }
    matches = sortedRows.filter((row) => {
      if (inBasket && !basket.has(row.id)) return false;
      if (search && !row.titleSearch.includes(search) && !row.placeSearch.some((place) => place.includes(search))) return false;
      for (const [i, selected] of filters) {
        if (!row.facetValues[i].some((value) => selected.has(value))) return false;
      }
      return !dated || intersectsTime(row.time, lower, upper);
    });
  }

  const columns = ["Title", "Collection", "Object type", "Place and role", "Dating", "Basket"];
  const filters = h("details", { class: "ws-explorer-filters" }, h("summary", { text: "Filters" }),
    h("div", { class: "ws-explorer-facets" }, facets.map((filter) => filter.node),
      h("fieldset", {}, h("legend", { text: "Dating" }), h("label", {}, "From year", from),
        h("label", {}, "To year", to), dateError)));
  controls.append(query, sort);
  if (ctx.searchBackLink) controls.append(ctx.searchBackLink);
  if (mode !== "basket") controls.append(button("Basket", () => ctx.showExplorer("basket")));
  if (mode !== "all") controls.append(button(ctx.searchScope ? "Show all search results" : "Show entire working set",
    () => ctx.showExplorer("all")));
  const reset = () => { page = 0; draw(); };
  query.addEventListener("input", reset);
  sort.addEventListener("change", reset);
  filters.addEventListener("input", reset);
  container.replaceChildren(h("section", { class: "ws-explorer", "aria-label": "Explorer" },
    controls, filters, status,
    h("table", {}, h("thead", {}, h("tr", {}, columns.map((name) => h("th", { scope: "col", text: name })))), body),
    paging, dialog));
  draw();
  const record = rows.find(row => row.id === ctx.record && !row.unavailable);
  if (record) {
    dialog.addEventListener("close", ctx.clearRecord, { once: true });
    open(record);
  }
  return () => { if (dialog.open) dialog.close(); };
}
