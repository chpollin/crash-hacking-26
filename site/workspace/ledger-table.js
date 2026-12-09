// The Provenance table: the same counts as the mosaic, one row per collection, for lookup and
// for screen readers. Each cell is a bar of the shared state marks and opens the detail row.
import { h, num, svg } from "../shared/dom.js";
import { COLUMNS, STATES, share } from "./ledger-model.js";

const BAR_PX = 16;

function bar(row, column, highlight) {
  const root = svg("svg", { class: "ws-ledger-bar", width: "100%", height: BAR_PX, "aria-hidden": "true", focusable: "false" });
  const fills = svg("g", { "shape-rendering": "crispEdges" });
  let start = 0;
  STATES.forEach(([state], i) => {
    const n = row.cells[column][i];
    if (!n) return;
    const part = share(n, row.count);
    fills.append(svg("rect", {
      x: `${(start * 100).toFixed(3)}%`, y: 0, width: `${(part * 100).toFixed(3)}%`, height: BAR_PX,
      class: "state-shape" + (!highlight ? "" : highlight === state ? " is-lit" : " is-dim"), "data-state": state,
    }));
    start += part;
  });
  // The frame straddles the bar's edge; the bar lets it overflow by half a pixel.
  root.append(fills, svg("rect", { x: 0, y: 0, width: "100%", height: BAR_PX, class: "state-frame", fill: "none" }));
  return root;
}

function spoken(row, column, label) {
  const parts = STATES.map(([, , wording], i) => row.cells[column][i] ? `${wording} ${num(row.cells[column][i])}` : null)
    .filter(Boolean);
  return `${label}, ${row.name}: ${parts.join("; ")}`;
}

export function createTable({ rows, total, labels, onOpen, detail }) {
  const body = h("tbody");
  const foot = h("tfoot");
  const table = h("table", { class: "ws-ledger-table", role: "grid" },
    h("caption", { class: "visually-hidden", text: "Objects per provenance state, by collection and field. Each object counts once per field." }),
    h("thead", {}, h("tr", {},
      h("th", { scope: "col", text: "Collection" }),
      h("th", { scope: "col", class: "num", text: "Objects" }),
      COLUMNS.map(column => h("th", { scope: "col", text: labels(column) })))),
    body, foot);
  const element = h("div", { class: "ws-ledger-scroll" }, table);
  let view = { highlight: null, cell: null };

  // Cells are grid cells with a roving tab stop rather than buttons: one tab stop for the grid.
  function gridCell(row, column) {
    const open = view.cell?.row === row.id && view.cell?.column === column;
    return h("td", {
      class: "ws-ledger-cell", "data-key": `cell-${row.id}.${column}`, tabindex: "-1",
      "aria-selected": open ? "true" : "false",
      onclick: () => onOpen(row.id, column),
    }, bar(row, column, view.highlight), h("span", { class: "visually-hidden", text: spoken(row, column, labels(column)) }));
  }

  function tableRow(row) {
    const tr = h("tr", {}, h("th", { scope: "row", text: row.name }), h("td", { class: "num", text: num(row.count) }),
      COLUMNS.map(column => gridCell(row, column)));
    if (view.cell?.row !== row.id) return [tr];
    return [tr, h("tr", { class: "ws-ledger-detail-row" }, h("td", { colspan: COLUMNS.length + 2 }, detail(row, view.cell.column)))];
  }

  function draw(next = {}) {
    view = { ...view, ...next };
    const active = table.contains(document.activeElement) ? document.activeElement.dataset.key : null;
    body.replaceChildren(...rows.flatMap(tableRow));
    foot.replaceChildren(...tableRow(total));
    // Roving tab stop: one cell of the grid is reachable by Tab, arrows move within it.
    const cells = [...table.querySelectorAll(".ws-ledger-cell")];
    const open = view.cell && `cell-${view.cell.row}.${view.cell.column}`;
    const stop = cells.find(cell => cell.dataset.key === active) ?? cells.find(cell => cell.dataset.key === open) ?? cells[0];
    if (stop) stop.tabIndex = 0;
    if (active) focus(active);
  }

  function focus(key) {
    const target = table.querySelector(`[data-key="${CSS.escape(key)}"]`);
    if (!target) return false;
    for (const cell of table.querySelectorAll(".ws-ledger-cell")) cell.tabIndex = cell === target ? 0 : -1;
    target.focus({ preventScroll: true });
    return true;
  }

  function onKey(event) {
    const cell = event.target.closest?.(".ws-ledger-cell");
    if (!cell) return;
    const grid = [...table.querySelectorAll("tr")]
      .map(tr => [...tr.querySelectorAll(".ws-ledger-cell")]).filter(cells => cells.length);
    const y = grid.findIndex(cells => cells.includes(cell));
    const x = grid[y].indexOf(cell);
    const moves = { ArrowLeft: [x - 1, y], ArrowRight: [x + 1, y], ArrowUp: [x, y - 1], ArrowDown: [x, y + 1],
      Home: [0, y], End: [grid[y].length - 1, y] };
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      cell.click();
      return;
    }
    const target = moves[event.key];
    if (!target) return;
    event.preventDefault();
    const next = grid[Math.max(0, Math.min(grid.length - 1, target[1]))]?.[Math.max(0, Math.min(COLUMNS.length - 1, target[0]))];
    if (next) focus(next.dataset.key);
  }

  table.addEventListener("keydown", onKey);
  return {
    element,
    draw,
    focus,
    destroy: () => table.removeEventListener("keydown", onKey),
  };
}
