import { h, num, replaceKeepingFocus, svg } from "../shared/dom.js";
import { objectShare } from "./collection-type-figure.js";
import { workspaceDataUrl } from "./data-url.js";
import { COLUMNS, REASONS, STATES, ledgerRows, parseCell, share } from "./ledger-model.js";

const EXPLANATION = "https://github.com/chpollin/crash-hacking-26/blob/main/knowledge/data.md#provenance-shares-in-the-workspace";
// A share is printed in its segment when the segment is at least 8 % of the bar and wide
// enough for its chip; narrower shares keep their number in the tooltip and the detail row.
const LABEL_SHARE = 0.08;
const CHIP_PX = 34;
const BAR_PX = 22;

/** Hatchings and the dot raster, defined once per view and shared by bars and legend marks. */
function patterns() {
  const hatch = (id, ground) => {
    const pattern = svg("pattern", { id, width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
    pattern.append(svg("rect", { width: 6, height: 6, class: `ws-ledger-p-${ground}` }),
      svg("rect", { width: 2, height: 6, class: "ws-ledger-p-rule" }));
    return pattern;
  };
  const dots = svg("pattern", { id: "ws-ledger-dots", width: 4, height: 4, patternUnits: "userSpaceOnUse" });
  dots.append(svg("rect", { width: 4, height: 4, class: "ws-ledger-p-ground" }),
    svg("circle", { cx: 2, cy: 2, r: 0.9, class: "ws-ledger-p-inst" }));
  const defs = svg("defs", {});
  defs.append(hatch("ws-ledger-hatch-inst", "inst"), hatch("ws-ledger-hatch-ground", "ground"), dots);
  const root = svg("svg", { class: "ws-ledger-defs", width: 0, height: 0, "aria-hidden": "true", focusable: "false" });
  root.append(defs);
  return root;
}

function swatch(state) {
  const mark = svg("svg", { class: "ws-ledger-mark", width: 12, height: 12, "aria-hidden": "true", focusable: "false" });
  mark.append(svg("rect", { x: 0.75, y: 0.75, width: 10.5, height: 10.5, class: "ws-ledger-shape", "data-state": state }));
  return mark;
}

function bar(row, column, highlight, barWidth) {
  const cells = row.cells[column];
  const root = svg("svg", { class: "ws-ledger-bar", width: "100%", height: BAR_PX, "aria-hidden": "true", focusable: "false" });
  let start = 0;
  STATES.forEach(([state, label], i) => {
    const n = cells[i];
    if (!n) return;
    const part = share(n, row.count);
    const segment = svg("rect", {
      x: `${(start * 100).toFixed(3)}%`, y: 0.75, width: `${(part * 100).toFixed(3)}%`, height: BAR_PX - 1.5,
      class: "ws-ledger-shape" + (highlight && highlight !== state ? " is-dim" : ""),
      "data-state": state, "data-tip": `${label}: ${num(n)} of ${num(row.count)} objects`,
    });
    root.append(segment);
    // A bar of one state needs no share; its whole length says it.
    if (part < 1 && part >= LABEL_SHARE && part * barWidth >= CHIP_PX) {
      const chip = svg("svg", { x: `${((start + part / 2) * 100).toFixed(3)}%`, y: 0, overflow: "visible",
        ...(highlight && highlight !== state && { class: "is-dim" }) });
      chip.append(svg("rect", { x: -14, y: 4, width: 28, height: 14, rx: 2, class: "ws-ledger-chip" }));
      const text = svg("text", { x: 0, y: 15, "text-anchor": "middle", class: "ws-ledger-share" });
      text.textContent = objectShare(n, row.count);
      chip.append(text);
      root.append(chip);
    }
    start += part;
  });
  return root;
}

function spoken(row, column, label) {
  const parts = STATES.map(([, name], i) => row.cells[column][i] ? `${name} ${num(row.cells[column][i])}` : null)
    .filter(Boolean);
  return `${label}, ${row.name}: ${parts.join("; ")}`;
}

function counted(entries, render) {
  return Object.entries(entries ?? {})
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([key, n]) => h("span", { class: "ws-ledger-entry" }, render(key), " ", h("span", { class: "num", text: num(n) })));
}

function detail(row, column, { columnLabel, aggregateUrl, openInExplore }) {
  const producers = row.producers?.[column] ?? {};
  const reasons = row.reasons?.[column] ?? {};
  const states = STATES.map(([state, label], i) => {
    const n = row.cells[column][i];
    if (!n) return null;
    return h("li", {},
      swatch(state),
      h("span", { class: "ws-ledger-state", text: label }),
      h("span", { class: "num", text: `${num(n)} of ${num(row.count)} ${row.count === 1 ? "object" : "objects"}` }),
      ...counted(producers[state], key => ["via ", h("code", { text: key })]),
      ...counted(reasons[state], key => REASONS[key] ?? key));
  });
  const explore = row.kind === "collection" && h("button", {
    type: "button", class: "text-btn", "data-key": "explore",
    text: row.count === 1 ? `Open the object of ${row.name} in Explore`
      : `Open the ${num(row.count)} objects of ${row.name} in Explore`,
    onclick: () => openInExplore(row.id),
  });
  return h("div", { class: "ws-ledger-detail", id: "ws-ledger-detail", "aria-label": `${columnLabel}, ${row.name}` },
    h("ul", { role: "list" }, states),
    h("p", { class: "ws-ledger-actions" }, explore,
      h("a", { href: aggregateUrl, download: "provenance-counts.json", text: "Counts (JSON)" })));
}

export function renderLedger({ container, catalog, aggregate, state, setState, openInExplore }) {
  const labels = new Map(catalog.fields.map(field => [field.id, field.label]));
  const aggregateUrl = workspaceDataUrl(catalog.ledger);
  const states = new Set(STATES.map(([id]) => id));
  const cell = parseCell(state.cell);
  // A shared link to a collection inside the pooled rest opens with all rows, so its detail shows.
  const pooled = cell && aggregate.rows.some(row => row.collectionId === cell.row)
    && !ledgerRows(catalog, aggregate).rows.some(row => row.id === cell.row);
  let current = {
    rows: state.rows === "all" || pooled ? "all" : null,
    highlight: states.has(state.highlight) ? state.highlight : null,
    cell,
  };

  const controls = h("div", { class: "ws-ledger-controls", role: "group", "aria-label": "Highlight a state" });
  const body = h("tbody");
  const foot = h("tfoot");
  const table = h("table", { class: "ws-ledger-table" },
    h("caption", { class: "visually-hidden", text: "Share of objects per state, by collection and field. Each object counts once per field." }),
    h("thead", {}, h("tr", {},
      h("th", { scope: "col", text: "Collection" }),
      h("th", { scope: "col", class: "num", text: "Objects" }),
      COLUMNS.map(column => h("th", { scope: "col", text: labels.get(column) ?? column })))),
    body, foot);
  const lead = h("p", { class: "ws-ledger-lead" },
    catalog.testData ? h("strong", { text: "Fixture build, not the Kulturpool holding. " }) : null,
    "Each bar divides a collection’s objects by where the value that places them in the workspace came from. Every object counts once per column. ",
    h("a", { href: EXPLANATION, text: "How these shares differ from the data profile" }));
  container.append(h("div", { class: "ws-ledger" }, patterns(),
    h("header", { class: "ws-ledger-head" }, h("h1", { text: "Provenance of values by collection" }), lead), controls,
    aggregate.rows.length
      ? h("div", { class: "ws-ledger-scroll" }, table)
      : h("p", { class: "workspace-notice", text: "No collections in this build." })));
  if (!aggregate.rows.length) return () => {};

  function update(next, { focusKey } = {}) {
    current = { ...current, ...next };
    setState({ rows: current.rows, highlight: current.highlight,
      cell: current.cell ? `${current.cell.row}.${current.cell.column}` : null });
    draw(focusKey);
  }

  function cellButton(row, column, focusable) {
    const open = current.cell?.row === row.id && current.cell?.column === column;
    const label = labels.get(column) ?? column;
    return h("td", {}, h("button", {
      type: "button", class: "ws-ledger-cell", "data-key": `cell-${row.id}.${column}`,
      "data-row": row.id, "data-column": column, tabindex: focusable ? "0" : "-1",
      "aria-expanded": open ? "true" : "false", "aria-controls": open ? "ws-ledger-detail" : null,
      onclick: () => update({ cell: open ? null : { row: row.id, column } }, { focusKey: `cell-${row.id}.${column}` }),
    }, bar(row, column, current.highlight, barWidth), h("span", { class: "visually-hidden", text: spoken(row, column, label) })));
  }

  function tableRow(row, focusRow) {
    const head = row.kind === "collection" ? h("th", { scope: "row", text: row.name })
      : h("th", { scope: "row", class: "ws-ledger-pooled" }, row.name, row.kind === "rest" ? rowsToggle : null);
    const tr = h("tr", { "data-kind": row.kind }, head, h("td", { class: "num", text: num(row.count) }),
      COLUMNS.map((column, i) => cellButton(row, column, focusRow && i === 0)));
    if (current.cell?.row !== row.id) return [tr];
    const column = current.cell.column;
    return [tr, h("tr", { class: "ws-ledger-detail-row" }, h("td", { colspan: COLUMNS.length + 2 },
      detail(row, column, { columnLabel: labels.get(column) ?? column, aggregateUrl, openInExplore })))];
  }

  let rowsToggle = null;
  // Bar columns share one width (fixed table layout); chips are decided against it.
  let barWidth = 0;
  const measure = () => {
    const head = table.querySelector("thead th:nth-child(3)");
    const style = head && getComputedStyle(head);
    return head ? head.clientWidth - parseFloat(style.paddingInlineStart) - parseFloat(style.paddingInlineEnd) : 0;
  };

  function draw(focusKey) {
    barWidth = measure();
    const { rows, total, collapsible, collections } = ledgerRows(catalog, aggregate, { allRows: current.rows === "all" });
    if (current.cell && ![...rows, total].some(row => row.id === current.cell.row)) current.cell = null;
    replaceKeepingFocus(controls, [
      ...STATES.map(([id, label]) => h("button", {
        type: "button", class: "ws-ledger-toggle", "data-key": `state-${id}`,
        "aria-pressed": current.highlight === id ? "true" : "false",
        onclick: () => update({ highlight: current.highlight === id ? null : id }),
      }, swatch(id), label)),
    ]);
    rowsToggle = collapsible ? h("button", {
      type: "button", class: "text-btn ws-ledger-rows", "data-key": "rows",
      text: current.rows === "all" ? "Show the five largest collections" : `Show all ${num(collections)} collections`,
      onclick: () => update({ rows: current.rows === "all" ? null : "all" }, { focusKey: "rows" }),
    }) : null;
    const bodyRows = rows.flatMap((row, i) => tableRow(row, i === 0));
    // With all rows shown there is no rest row, so the way back follows the last collection.
    if (current.rows === "all" && rowsToggle) {
      bodyRows.push(h("tr", { class: "ws-ledger-more" }, h("td", { colspan: COLUMNS.length + 2 }, rowsToggle)));
    }
    replaceKeepingFocus(body, bodyRows);
    replaceKeepingFocus(foot, tableRow(total, false));
    if (focusKey) container.querySelector(`[data-key="${CSS.escape(focusKey)}"]`)?.focus({ preventScroll: true });
    // Roving tab stop: one cell of the grid is reachable by Tab, arrows move within it.
    const cells = [...table.querySelectorAll(".ws-ledger-cell")];
    const stop = cells.find(button => button.dataset.key === focusKey) ?? cells[0];
    for (const button of cells) button.tabIndex = button === stop ? 0 : -1;
  }

  function onKey(event) {
    const button = event.target.closest?.(".ws-ledger-cell");
    if (event.key === "Escape" && current.cell) {
      const key = `cell-${current.cell.row}.${current.cell.column}`;
      event.preventDefault();
      update({ cell: null }, { focusKey: key });
      return;
    }
    if (!button) return;
    const grid = [...table.querySelectorAll("tr")]
      .map(tr => [...tr.querySelectorAll(".ws-ledger-cell")]).filter(cells => cells.length);
    const y = grid.findIndex(cells => cells.includes(button));
    const x = grid[y].indexOf(button);
    const moves = { ArrowLeft: [x - 1, y], ArrowRight: [x + 1, y], ArrowUp: [x, y - 1], ArrowDown: [x, y + 1],
      Home: [0, y], End: [grid[y].length - 1, y] };
    const target = moves[event.key];
    if (!target) return;
    event.preventDefault();
    const next = grid[Math.max(0, Math.min(grid.length - 1, target[1]))]?.[Math.max(0, Math.min(COLUMNS.length - 1, target[0]))];
    if (!next) return;
    button.tabIndex = -1;
    next.tabIndex = 0;
    next.focus();
  }

  table.addEventListener("keydown", onKey);
  draw(current.cell ? `cell-${current.cell.row}.${current.cell.column}` : null);
  const resize = new ResizeObserver(() => {
    if (Math.abs(measure() - barWidth) >= 8) draw(table.contains(document.activeElement) ? document.activeElement.dataset.key : null);
  });
  resize.observe(table);
  return () => {
    resize.disconnect();
    table.removeEventListener("keydown", onKey);
  };
}
