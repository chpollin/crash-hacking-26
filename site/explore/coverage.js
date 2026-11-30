import { h, num } from "../shared/dom.js";

export function collectionCoverage({ providers = {}, unplacedBy = {} }) {
  return Object.entries(providers).map(([key, provider]) => {
    const { years = {}, placeOnly = 0 } = unplacedBy[key] ?? {};
    const dateOnly = Object.values(years).reduce((sum, count) => sum + count, 0);
    const fullOpen = provider.fullOpenRecords;
    return {
      name: provider.name ?? key,
      records: provider.records,
      dated: provider.placed + dateOnly,
      placed: provider.placed + placeOnly,
      fullOpen: Number.isSafeInteger(fullOpen) && fullOpen >= 0 ? fullOpen : null,
    };
  }).sort((a, b) => a.name.localeCompare(b.name, "en"));
}

export function coverageLabels(meta, rows) {
  if (meta.coverageScope === "full-open") return {
    hasFullOpen: false, records: "Records",
    note: "Counts cover the full OPEN holding before filters, including Public Domain Mark and CC0 records.",
  };
  const hasFullOpen = rows.some(row => row.fullOpen !== null);
  return {
    hasFullOpen,
    records: hasFullOpen ? "Sample records" : "Records",
    note: hasFullOpen
      ? "Dated and placed counts refer to the unfiltered sample. Full OPEN counts cover all Public Domain Mark and CC0 records in the source snapshot."
      : "Counts cover all records available in Explore before filters.",
  };
}

export function createCoverage(meta) {
  const rows = collectionCoverage(meta);
  const labels = coverageLabels(meta, rows);
  const title = h("h2", { id: "collection-coverage-title", text: "Collection coverage" });
  const note = h("p", { id: "collection-coverage-note", class: "coverage-note", text: labels.note });
  const close = h("button", { class: "text-btn", type: "button", text: "Close", autofocus: true, onclick: () => dialog.close() });
  const dialog = h("dialog", { id: "collection-coverage", class: "coverage-dialog", "aria-labelledby": title.id,
    "aria-describedby": note.id, onclose: () => open.focus() }, h("header", {}, title, close), note);
  const open = h("button", { class: "text-btn", type: "button", text: "Collection coverage", hidden: !rows.length,
    "aria-haspopup": "dialog", "aria-controls": dialog.id, onclick: () => dialog.showModal() });

  const columns = ["Collection", labels.records, "Dated", "Placed"];
  if (labels.hasFullOpen) columns.push("Full OPEN records");
  const header = h("thead", {}, h("tr", {}, columns.map(text => h("th", { scope: "col", text }))));
  const body = h("tbody", {}, rows.map(row => {
    const counts = [row.records, row.dated, row.placed];
    if (labels.hasFullOpen) counts.push(row.fullOpen);
    return h("tr", {}, h("th", { scope: "row", text: row.name }),
      counts.map(count => h("td", { text: count === null ? "Unavailable" : num(count) })));
  }));
  dialog.append(h("div", { class: "coverage-scroll", tabindex: "0" },
    h("table", { class: "coverage-table", "aria-labelledby": title.id }, header, body)));
  return { open, dialog };
}
