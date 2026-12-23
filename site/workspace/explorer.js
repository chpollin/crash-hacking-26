import { fold, h, icon, replaceKeepingFocus } from "../shared/dom.js";
import { bookmarkButton } from "./bookmark.js";
import { glyphFor } from "./collection-type-figure.js";
import { intersectsTime, UNKNOWN_TYPE, validTime } from "./selection.js";
import { dateRoles, MISSING, originName, personRoles, placeRoles, roleLabel, unclassifiedType, yearText } from "./labels.js";

const PAGE_SIZE = 30;
const collator = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
const button = (text, onclick, attrs = {}) => h("button", { type: "button", text, onclick, ...attrs });
const typeIds = row => row.types?.length ? row.types : [UNKNOWN_TYPE];

function downloadBasket(rows, typeName) {
  const fields = [["Kulturpool ID", "Title", "Collection", "Object type", "Dating", "Object link"],
    ...rows.map(row => [
      row.id,
      row.title ?? "",
      row.collectionName ?? "",
      row.unavailable ? "" : typeIds(row).map(typeName).join(", "),
      validTime(row.time) ? yearText(row.time) : "",
      `https://kulturpool.at/objekte/${encodeURIComponent(row.id)}`,
    ])];
  const csv = fields.map(row => row.map((field, index) => {
    // Keep catalogue text from becoming a formula in a spreadsheet.
    const text = index !== 4 && /^(?:\s*[=+\-@]|[\t\r\n])/.test(field) ? `'${field}` : field;
    return `"${text.replaceAll('"', '""')}"`;
  }).join(",")).join("\r\n") + "\r\n";
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = h("a", { href: url, download: "kulturpool-saved.csv" });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function facet(label, values, names, display = names) {
  const inputs = new Map([...values].sort((a, b) => collator.compare(names(a), names(b)))
    .map((value) => [value, h("input", { type: "checkbox" })]));
  return {
    node: h("fieldset", {}, h("legend", { text: label }),
      [...inputs].map(([value, input]) => h("label", {}, input, display(value)))),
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
  const inBasket = mode === "basket";
  const collections = new Map(catalog.collections.map(({ id, name }) => [id, name]));
  const types = new Map([...catalog.types, unclassifiedType].map(type => [type.id, type]));
  const typeName = (id) => types.get(id)?.label ?? id;
  const typeLabel = id => h("span", { class: "ws-type-label" }, glyphFor(types.get(id) ?? { id }), typeName(id));
  const active = new Set(objects.map(({ id }) => id));
  const focused = new Set(focus?.ids ?? []);
  const known = new Map(basketObjects.map((row) => [row.id, row]));
  const base = inBasket ? [...basket].map((id) => known.get(id) ?? { id, unavailable: true })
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
    ["Object type", typeName, typeLabel],
    ["Role", label => label],
    ["Origin", originName]
  ].map(([label, names, display], i) => {
    const values = new Set(rows.flatMap((row) => row.facetValues[i]).filter(Boolean));
    return values.size ? { ...facet(label, values, names, display), index: i } : null;
  }).filter(Boolean);
  const query = h("input", { type: "search", placeholder: "Title or place", "aria-label": "Search title or place" });
  const from = h("input", { type: "number", step: 1 });
  const to = h("input", { type: "number", step: 1 });
  const dateError = h("p", { role: "status", hidden: true, text: "Enter a start year no later than the end year." });
  const controls = h("div", { class: "ws-explorer-tools" });
  const status = h("p", { class: "ws-explorer-status", role: "status" });
  const download = button("", () => downloadBasket(sortedRows.filter(row => basket.has(row.id)), typeName));
  const explore = button("Open Explore", ctx.showAllCollectionsExplore ?? (() => ctx.showExplorer("all")));
  const emptyBasket = h("div", { class: "ws-basket-empty", hidden: true },
    h("p", { text: "Save objects in Explore, Map or the space-time cube to collect them here." }), explore);
  const body = h("tbody");
  const sort = h("select", { "aria-label": "Sort objects" },
    [["title", "Title"], ["collection", "Collection"], ["year", "Start year"]].flatMap(([field, label]) => [
      h("option", { value: `${field}:1`, text: `${label} ↑` }),
      h("option", { value: `${field}:-1`, text: `${label} ↓` })
    ]));
  const paging = h("nav", { class: "ws-explorer-pages", "aria-label": "Result pages" });
  const detailBody = h("div", { class: "ws-explorer-detail-body" });

  const card = h("section", { id: "ws-record-card", class: "ws-explorer-detail",
    onkeydown: event => {
      if (event.key === "Escape") { event.preventDefault(); close(true); }
    } }, detailBody);
  const expandedRow = h("tr", { class: "ws-detail-row" }, h("td", { colspan: 6 }, card));
  let expanded;
  let page = 0;
  let request = 0;
  let matches = [];
  let invalidDates = false;
  let sortedBy = "";
  let sortedRows = rows;

  function opener() {
    return body.querySelector('[aria-expanded="true"]');
  }

  function close(restoreFocus = false, clearRoute = true) {
    if (!expanded) return;
    const trigger = opener();
    trigger?.setAttribute("aria-expanded", "false");
    trigger?.removeAttribute("aria-controls");
    if (clearRoute) ctx.clearRecord?.();
    expanded = null;
    request++;
    expandedRow.remove();
    if (restoreFocus) trigger?.focus();
  }

  async function open(row, trigger) {
    if (expanded && expanded.id !== row.id) close(false, false);
    expanded = row;
    const current = ++request;
    trigger.setAttribute("aria-expanded", "true");
    trigger.setAttribute("aria-controls", card.id);
    card.setAttribute("aria-label", row.title || row.id);
    detailBody.replaceChildren(h("p", { role: "status", text: "Loading record…" }));
    trigger.closest("tr").after(expandedRow);
    trigger.focus({ preventScroll: true });
    try {
      const [detail, { detailNodes }] = await Promise.all([loadDetail(row), import("./record-detail.js")]);
      if (current !== request || signal?.aborted) return;
      if (!detail) throw new Error("Missing record");
      detailBody.replaceChildren(...detailNodes(detail, row, typeName));
    } catch {
      if (current !== request || signal?.aborted) return;
      const retry = button("Retry", () => open(row, opener()));
      detailBody.replaceChildren(h("p", { role: "alert", text: "The record could not be loaded." }), retry);
    }
  }

  function tableRow(row) {
    const title = row.title || (row.unavailable ? row.id : MISSING);
    const titleContent = row.unavailable ? title : h("button", { type: "button", onclick: event => {
      if (expanded === row) close(true);
      else {
        ctx.openRecord?.(row.id);
        open(row, event.currentTarget);
      }
    }, onkeydown: event => { if (event.key === "Escape" && expanded === row) close(true); },
      "aria-expanded": String(expanded === row), "aria-controls": expanded === row ? card.id : null,
      class: "ws-explorer-title", "data-key": `record-${row.id}` }, icon("chevron"), h("span", { text: title }));
    const badge = row.unavailable ? "Unavailable in this data release"
      : !inBasket && !active.has(row.id) ? "Outside the working set" : null;
    const places = [...new Set((row.places ?? []).map(({ label, role }) => `${label ?? MISSING} (${roleLabel(placeRoles, role)})`))];
    const cells = [
      [titleContent, badge && h("small", { class: "ws-explorer-badge", text: badge })],
      row.collectionName || MISSING,
      row.unavailable ? MISSING : typeIds(row).flatMap((id, i) => i ? [", ", typeLabel(id)] : [typeLabel(id)]),
      places.join("; ") || MISSING,
      yearText(row.time),
      bookmarkButton({ ids: [row.id], basket, mark: ctx.mark, unmark: ctx.unmark, title,
        attributes: { "data-key": `basket-${row.id}` },
        onChange: () => { if (container.contains(body)) draw(inBasket); },
      })
    ];
    return h("tr", { "data-record-id": row.id }, cells.map((cell, i) =>
      h("td", { "data-label": columns[i] }, cell === MISSING
        ? [h("span", { "aria-hidden": "true", class: "ws-missing", text: "—" }),
          h("span", { class: "visually-hidden", text: MISSING })]
        : cell)));
  }

  function draw(refresh = true) {
    if (refresh) updateMatches();
    const pages = Math.ceil(matches.length / PAGE_SIZE);
    page = Math.max(0, Math.min(page, pages - 1));
    const before = document.activeElement;
    const rowIndex = inBasket ? [...body.rows].filter(row => row.dataset.recordId).indexOf(before?.closest("tr")) : -1;
    const label = mode === "focus" ? focus?.label ? "Focus on " + focus.label : "Focus"
      : ctx.searchScope ? "Search results" : "Working set";
    if (inBasket) {
      const saved = rows.filter(row => basket.has(row.id));
      const count = new Set(saved.map(row => row.collectionId).filter(Boolean)).size;
      const total = basket.size;
      status.hidden = !total;
      download.textContent = `Download saved objects (${total.toLocaleString("en")}) as CSV`;
      status.textContent = `${total.toLocaleString("en")} saved ${total === 1 ? "object" : "objects"}, ${count.toLocaleString("en")} ${count === 1 ? "collection" : "collections"}`
        + (matches.length === total ? "" : ` (${matches.length.toLocaleString("en")} shown)`);
      download.hidden = controls.hidden = filters.hidden = table.hidden = total === 0;
      emptyBasket.hidden = total !== 0;
    } else {
      status.textContent = `${label} (${matches.length.toLocaleString("en")} ${matches.length === 1 ? "object" : "objects"})`;
    }
    const offset = page * PAGE_SIZE;
    const visible = matches.slice(offset, offset + PAGE_SIZE);
    if (expanded && !visible.includes(expanded)) close();
    replaceKeepingFocus(body, matches.length
      ? visible.flatMap(row => row === expanded ? [tableRow(row), expandedRow] : [tableRow(row)])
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
      const next = inBasket && rowIndex >= 0 && (basket.size
        ? body.querySelectorAll("tr[data-record-id]")[Math.min(rowIndex, visible.length - 1)]
          ?.querySelector('[data-key^="basket-"]') ?? download
        : explore);
      (next || paging.querySelector("button:not(:disabled)") || (ctx.hideQuery ? sort : query)).focus({ preventScroll: true });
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

  const columns = ["Title", "Collection", "Object type", "Place and role", "Dating", "Saved"];
  const filters = h("details", { class: "ws-explorer-filters" }, h("summary", { text: "Filters" }),
    h("div", { class: "ws-explorer-facets" }, facets.map((filter) => filter.node),
      h("fieldset", {}, h("legend", { text: "Dating" }), h("label", {}, "From year", from),
        h("label", {}, "To year", to), dateError)));
  if (!ctx.hideQuery) controls.append(query);
  controls.append(sort);
  if (ctx.searchBackLink) controls.append(ctx.searchBackLink);
  if (!inBasket) controls.append(button("Saved", () => ctx.showExplorer("basket")));
  if (mode === "focus") controls.append(button(ctx.searchScope ? "Show all search results" : "Show entire working set",
    () => ctx.showExplorer("all")));
  const reset = () => { page = 0; draw(); };
  if (ctx.hooks) ctx.hooks.refresh = () => draw();
  query.addEventListener("input", reset);
  sort.addEventListener("change", reset);
  filters.addEventListener("input", reset);
  const table = h("table", {}, h("thead", {}, h("tr", {}, columns.map((name) => h("th", { scope: "col", text: name })))), body);
  const heading = inBasket && h("header", { class: "ws-basket-header" },
    h("h1", { class: "visually-hidden", id: "ws-basket-heading", text: "Saved" }), status, download);
  container.replaceChildren(h("section", { class: "ws-explorer",
    "aria-label": inBasket ? null : "Object table", "aria-labelledby": inBasket ? "ws-basket-heading" : null },
    heading, inBasket && emptyBasket, controls, filters, !inBasket && status, table, paging));
  updateMatches();
  const position = ctx.record ? matches.findIndex(row => row.id === ctx.record && !row.unavailable) : -1;
  if (position >= 0) page = Math.floor(position / PAGE_SIZE);
  draw(false);
  if (position >= 0) {
    const row = matches[position];
    const trigger = body.querySelector(`[data-key="record-${CSS.escape(row.id)}"]`);
    open(row, trigger);
    trigger.scrollIntoView({ block: "start" });
  }
  return () => { request++; };
}
