import { h, nRecords } from "../shared/dom.js";
import { EARLY, BREAK } from "../shared/timescale.js";

const UND = { key: "undated", label: "Undated" };
const BEFORE = { key: "before-1400", label: "Before 1400", from: -Infinity, to: EARLY - 1 };
const BANDS = [[0, "0"], [1, "1–9"], [10, "10–49"], [50, "50–99"], [100, "100–199"], [200, "200+"]];

export function timelinePeriod(key) {
  if (key === UND.key) return UND;
  if (key === BEFORE.key) return BEFORE;
  const [, start, end] = /^(\d{4,6})-(\d{4,6})$/.exec(key ?? "") ?? [];
  const from = Number(start), to = Number(end);
  return from >= EARLY && to >= from ? { key, label: `${from}–${to}`, from, to } : null;
}

export function inTimelinePeriod(decade, period) {
  return period.key === UND.key ? decade === "undated" : decade >= period.from && decade <= period.to;
}

export function collectionYears(model) {
  let { first, last } = model;
  for (const provider of Object.values(model.meta.unplacedBy ?? {})) {
    for (const value of Object.keys(provider.years ?? {})) {
      const year = Number(value);
      if (!Number.isFinite(year)) continue;
      first = Number.isFinite(first) ? Math.min(first, year) : year;
      last = Number.isFinite(last) ? Math.max(last, year) : year;
    }
  }
  return { first, last, binYears: model.binYears };
}

/** Partition the collection's actual decade groups into the same periods for every row. */
export function collectionTimeline(collections, { first, last, binYears }, compact = false) {
  const periods = [];
  const dated = collections.some(collection => collection.children.some(group => Number.isFinite(group.key)));
  if (dated && Number.isFinite(first) && first < EARLY) periods.push(BEFORE);
  if (dated && Number.isFinite(first) && Number.isFinite(last) && last >= EARLY) {
    const start = first < BREAK
      ? (compact ? EARLY : Math.max(EARLY, Math.floor(first / 100) * 100))
      : Math.floor(first / (compact ? 100 : 50)) * (compact ? 100 : 50);
    const end = Math.floor(last / binYears) * binYears + binYears - 1;
    for (let year = start; year <= end;) {
      const width = year < BREAK ? (compact ? BREAK - EARLY : 100) : (compact ? 100 : 50);
      periods.push(timelinePeriod(`${year}-${Math.min(year + width - 1, end)}`));
      year += width;
    }
  }
  periods.push(UND);
  const rows = collections.slice().sort((a, b) => a.label.localeCompare(b.label, "en")).map(collection => ({
    collection,
    cells: periods.map(period => {
      const groups = collection.children.filter(decade => inTimelinePeriod(decade.key, period));
      return { period, n: groups.reduce((sum, decade) => sum + decade.n, 0), approx: groups.some(decade => decade.approx) };
    }),
  }));
  return { periods, rows };
}

function band(n) {
  const count = n > 0 ? Math.max(1, Math.round(n)) : 0;
  return BANDS.findLastIndex(([minimum]) => count >= minimum);
}

export function createAtlas({ years, open }) {
  const legend = h("div", { class: "atlas-key", "aria-label": "Records per cell" },
    h("span", { text: "Records per cell" }),
    BANDS.map(([, label], index) => h("span", { class: "atlas-band" },
      h("i", { "data-heat": index, "aria-hidden": "true" }), label)));
  const details = h("p", { class: "atlas-detail", "aria-live": "polite", text: "Select a cell to see its decades." });
  const table = h("table", { class: "atlas-grid", "aria-label": "Records by collection and period", "aria-describedby": "atlas-keys" });
  const help = h("p", { id: "atlas-keys", class: "visually-hidden", text: "Use the arrow keys to move between collection names and periods. Press Enter to open a collection or a period with records." });
  const scroll = h("div", { class: "atlas-scroll", onkeydown: move }, table);
  const element = h("div", { class: "collection-atlas" }, legend, details, help, scroll);

  let buttons = [];
  let active = null;
  let signature = "";
  let last = { collection: null, period: null };
  let current = [];
  const compact = window.matchMedia("(max-width: 37.5rem)");
  compact.addEventListener("change", () => update(current));

  function activate(button) {
    if (active) active.tabIndex = -1;
    active = button;
    if (active) {
      active.tabIndex = 0;
      last = { collection: active.dataset.collection, period: active.dataset.interval ?? null };
    }
  }

  function move(event) {
    if (!(event.target instanceof HTMLButtonElement)) return;
    const row = Number(event.target.dataset.row);
    const column = Number(event.target.dataset.column);
    const delta = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[event.key];
    if (!delta) return;
    event.preventDefault();
    buttons[row + delta[0]]?.[column + delta[1]]?.focus();
  }

  function button(collection, row, column, cell) {
    const count = cell ? nRecords(cell.n, cell.approx) : nRecords(collection.n, collection.approx);
    const interval = cell?.period.key ?? null;
    const name = cell ? `${collection.label}, ${cell.period.label}, ${count}` : `${collection.label}, ${count}`;
    const number = cell == null ? null : band(cell.n);
    const choose = !cell || cell.n > 0;
    const control = h("button", {
      type: "button", tabindex: "-1", class: cell ? "atlas-cell" : "atlas-collection",
      "data-key": cell ? null : collection.key, "data-collection": collection.key,
      "data-row": row, "data-column": column, "data-interval": interval,
      "aria-label": name, "aria-disabled": choose ? null : "true",
      text: cell ? null : collection.label,
      onfocus: () => { activate(control); details.textContent = name; },
      onpointerenter: () => { details.textContent = name; },
      onclick: () => { activate(control); details.textContent = name; if (choose) open(collection.key, interval); },
    }, cell ? h("span", { "data-heat": number, "aria-hidden": "true" }) : null);
    return control;
  }

  function header(period) {
    if (!compact.matches) return period.label;
    if (period.key === UND.key) return ["No", h("br"), "date"];
    if (period.key === BEFORE.key) return ["Before", h("br"), String(EARLY)];
    return [`${period.from}–`, h("br"), String(period.to)];
  }

  function update(collections) {
    current = collections;
    const { periods, rows } = collectionTimeline(collections, years, compact.matches);
    const key = JSON.stringify([periods.map(period => period.key), rows.map(({ collection, cells }) => [
      collection.key, cells.map(({ n, approx }) => [n, approx]),
    ])]);
    if (key === signature) return;
    signature = key;
    const restore = table.contains(document.activeElement);
    buttons = rows.map(({ collection, cells }, row) => [
      button(collection, row, 0), ...cells.map((cell, index) => button(collection, row, index + 1, cell)),
    ]);
    table.replaceChildren(
      h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "Collection" }),
        periods.map(period => h("th", { scope: "col", class: period.key === UND.key ? "atlas-undated" : null,
          "aria-label": period.label }, header(period))))),
      h("tbody", {}, buttons.map(row => h("tr", {}, h("th", { scope: "row" }, row[0]), row.slice(1).map(control =>
        h("td", { class: control.dataset.interval === UND.key ? "atlas-undated" : null }, control))))));
    const row = buttons.find(items => items[0].dataset.collection === last.collection);
    activate(row?.find(item => (item.dataset.interval ?? null) === last.period) ?? row?.[0] ?? buttons[0]?.[0] ?? null);
    if (restore) active?.focus({ preventScroll: true });
  }

  return {
    element,
    update,
    focusLast(target) {
      const row = buttons.find(items => items[0].dataset.collection === target.collection);
      const control = row?.find(item => (item.dataset.interval ?? null) === target.period) ?? row?.[0] ?? active;
      if (!control) return false;
      control.focus();
      return true;
    },
    setVisible(visible) {
      element.hidden = !visible;
      scroll.classList.toggle("explore-groups", visible);
    },
  };
}
