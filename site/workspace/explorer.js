import { fold, h, replaceKeepingFocus, safeUrl } from "../shared/dom.js";
import { intersectsTime, UNKNOWN_TYPE, validTime } from "./selection.js";

const MISSING = "No information";
const PAGE_SIZE = 30;
const collator = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
const roleNames = { depicted: "Depicted place", production: "Place of production", institution: "Institution location", creator: "Creator", unknown: "Undetermined", undetermined: "Undetermined" };
const word = (value) => roleNames[value] ?? value ?? MISSING;
const originNames = { institution: "Institution", authority: "Authority record", rule: "Rule", llm: "Model", unknown: "Undetermined" };
const originName = (value) => originNames[value] ?? value ?? MISSING;
const placeRoles = { creation: "Place of creation", publication: "Place of publication", current: "Current location" };
const dateRoles = { creation: "Creation", publication: "Publication", depicted: "Depicted period", collecting: "Collecting", acquisition: "Acquisition" };
const reviewName = (value) => value === true ? "Yes" : value === false ? "No" : MISSING;
const yearText = (time) => validTime(time)
  ? (time.start === time.end ? String(time.start) : `${time.start}–${time.end}`)
  : MISSING;
const button = (text, onclick, attrs = {}) => h("button", { type: "button", text, onclick, ...attrs });

function datum(label, value) {
  return [h("dt", { text: label }), h("dd", {}, value ?? MISSING)];
}

function sourceLink(url, label) {
  const href = safeUrl(url);
  return href && h("a", { href, text: label });
}

function sourceValue(value) {
  if (value == null || value === "") return MISSING;
  if (Array.isArray(value)) return value.length ? value.map(sourceValue).join("; ") : MISSING;
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

function assertions(entries, roleName = word) {
  if (!entries?.length) return h("p", { text: MISSING });
  return h("ul", { class: "ws-evidence" }, entries.map((entry) => h("li", {},
    h("strong", { text: entry.label ?? entry.id ?? MISSING }),
    h("dl", {},
      datum("Role", roleName(entry.role)),
      datum("Source field", entry.sourceField),
      datum("Source wording", entry.value),
      datum("Assertion origin", originName(entry.origin)),
      datum("Assertion status", word(entry.status)),
      datum("Assertion reviewed by a person", reviewName(entry.review)),
      entry.producer ? datum("Assertion producer", sourceValue(entry.producer)) : null,
      entry.run ? datum("Extraction run", sourceValue(entry.run)) : null,
      datum("Identity match status", word(entry.identity?.status ?? entry.identityStatus)),
      entry.identity?.uri ? datum("Identity match source", sourceLink(entry.identity.uri, entry.identity.uri) || entry.identity.uri) : null,
      entry.identity?.origin ? datum("Identity match origin", originName(entry.identity.origin)) : null,
      entry.identity?.producer ? datum("Identity match producer", sourceValue(entry.identity.producer)) : null,
      entry.identity?.uri ? datum("Identity match reviewed by a person", reviewName(entry.identity.review)) : null,
      entry.coordinateSource ? datum("Coordinate source", sourceLink(entry.coordinateSource, entry.coordinateSource) || entry.coordinateSource) : null,
      entry.ref ? datum("Evidence reference", sourceValue(entry.ref)) : null))));
}

function typeEvidence(detail, typeName) {
  const raw = detail.rawTypes ?? [];
  const mapped = detail.typeEvidence ?? [];
  if (!raw.length) return h("p", { text: MISSING });
  return h("ul", { class: "ws-evidence" }, raw.map(({ sourceField, value }) => {
    const rule = mapped.find((entry) => entry.sourceField === sourceField && entry.value === value);
    return h("li", {}, h("strong", { text: value }), h("dl", {},
      datum("Source field", sourceField),
      datum("Object type", rule ? typeName(rule.id) : "Undetermined type"),
      rule ? datum("Mapping rule", rule.ruleId) : null,
      rule?.provider ? datum("Rule scope", rule.provider === "*" ? "All collections" : rule.provider) : null));
  }));
}

function previewRights(url, credit) {
  if (!url) return false;
  const { hostname, pathname } = new URL(url);
  if (hostname === "creativecommons.org" || hostname === "www.creativecommons.org") {
    if (/^\/publicdomain\/(zero|mark)\//.test(pathname)) return true;
    return /^\/licenses\/by(?:-nc)?(?:-sa|-nd)?\//.test(pathname) && Boolean(credit);
  }
  return hostname === "rightsstatements.org" && pathname.startsWith("/vocab/NoC-NC/");
}

function detailNodes(detail, row, typeName) {
  const credit = String(detail.attribution ?? "").trim();
  const image = detail.image;
  const source = safeUrl(detail.sourceUrl);
  const rights = safeUrl(image?.rightsUrl ?? detail.rightsUrl);
  const url = source && previewRights(rights, credit) && safeUrl(image?.url);
  const preview = url && h("figure", {}, h("img", { src: url, alt: "", decoding: "async",
    onerror: (event) => event.target.closest("figure").remove() }), h("figcaption", {},
    credit ? h("span", { text: credit + " " }) : null, h("a", { href: source, text: "Image source" }), " ",
    h("a", { href: rights, text: image.rights || "Image rights" })));
  const rawPersonFields = ["creator", "contributor", "subject"].some((key) =>
    detail.originalFields?.[key]?.some((value) => String(value ?? "").trim()));
  return [
    preview,
    h("dl", {},
      datum("Identifier", row.id),
      datum("Kulturpool", sourceLink(detail.kulturpoolUrl, row.id)),
      datum("Original record", sourceLink(detail.sourceUrl, "Open original record") || MISSING),
      datum("Object rights", sourceLink(detail.rightsUrl, detail.rights || detail.rightsUrl) || detail.rights),
      datum("Metadata rights", sourceLink(detail.metadataRights, detail.metadataRights) || detail.metadataRights || MISSING),
      datum("Dating", yearText(detail.time)),
      datum("Dating role", dateRoles[detail.time?.role] ?? word(detail.time?.role)),
      datum("Dating origin", originName(detail.time?.origin)),
      datum("Dating status", word(detail.time?.status)),
      datum("Dating reviewed by a person", reviewName(detail.time?.review)),
      datum("Original dating", sourceValue(detail.rawDate))),
    h("h3", { text: "Object type evidence" }), typeEvidence(detail, typeName),
    h("h3", { text: "Place assertions" }), assertions(detail.places, (role) => placeRoles[role] ?? word(role)),
    h("h3", { text: "Person assertions" }),
    !detail.people?.length && rawPersonFields
      ? h("p", { text: "No identified person. See original fields." })
      : assertions(detail.people),
    h("h3", { text: "Original fields" }),
    h("dl", {}, Object.entries(detail.originalFields ?? {}).flatMap(([key, value]) => datum(key, sourceValue(value)))),
    ["statements", "timeSpans"].some((key) => detail[key]?.length)
      ? h("details", {}, h("summary", { text: "Full statement evidence" }),
        h("ol", {}, ["statements", "timeSpans"].flatMap((key) =>
          (detail[key] ?? []).map((statement) => h("li", {}, h("pre", { text: JSON.stringify(statement, null, 2) })))))) : null
  ].filter(Boolean);
}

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
  const typeIds = (row) => row.types?.length ? row.types : [UNKNOWN_TYPE];
  const typeName = (id) => typeNames.get(id) ?? (id === UNKNOWN_TYPE ? "Undetermined type" : id);
  const active = new Set(objects.map(({ id }) => id));
  const focused = new Set(focus?.ids ?? []);
  const known = new Map(basketObjects.map((row) => [row.id, row]));
  const base = mode === "basket" ? [...basket].map((id) => known.get(id) ?? { id, unavailable: true })
    : mode === "focus" ? objects.filter(({ id }) => focused.has(id)) : objects;
  const roles = (row) => [row.time?.role, ...[...(row.places ?? []), ...(row.people ?? [])].map((entry) => entry.role)].filter(Boolean);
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
    ["Role", (id) => id === "depicted" ? word(id) : dateRoles[id] ?? word(id)],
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
      const detail = await loadDetail(row);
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
    const places = [...new Set((row.places ?? []).map(({ label, role }) => `${label ?? MISSING} (${placeRoles[role] ?? word(role)})`))];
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
    const label = mode === "basket" ? "Basket" : mode === "focus" ? focus?.label ? "Focus on " + focus.label : "Focus" : "Working set";
    status.textContent = `${label} (${matches.length.toLocaleString("en")} ${matches.length === 1 ? "object" : "objects"})`;
    const before = document.activeElement;
    const offset = page * PAGE_SIZE;
    replaceKeepingFocus(body, matches.length
      ? matches.slice(offset, offset + PAGE_SIZE).map(tableRow)
      : [h("tr", {}, h("td", { class: "ws-explorer-empty", colspan: 6, text: invalidDates ? "Check the date range." : "No objects match." }))]);
    const move = (delta) => { page += delta; draw(false); };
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
  if (mode !== "basket") controls.append(button("Basket", () => ctx.showExplorer("basket")));
  if (mode !== "all") controls.append(button("Show entire working set", () => ctx.showExplorer("all")));
  const reset = () => { page = 0; draw(); };
  query.addEventListener("input", reset);
  sort.addEventListener("change", reset);
  filters.addEventListener("input", reset);
  container.replaceChildren(h("section", { class: "ws-explorer", "aria-label": "Explorer" },
    controls, filters, status,
    h("table", {}, h("thead", {}, h("tr", {}, columns.map((name) => h("th", { scope: "col", text: name })))), body),
    paging, dialog));
  draw();
  return () => { if (dialog.open) dialog.close(); };
}
