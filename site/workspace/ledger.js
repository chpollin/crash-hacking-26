// The Provenance view (site/DESIGN.md#provenance-view): title, legend that is also the filter,
// the mosaic as the picture and the table as its fallback, and one detail for figures.
import { h, icon } from "../shared/dom.js";
import { statePatterns, stateSwatch } from "../shared/state-marks.js";
import { workspaceDataUrl } from "./data-url.js";
import { ledgerDetail } from "./ledger-detail.js";
import { createMosaic } from "./ledger-mosaic.js";
import { COLUMNS, STATES, TOTAL_ID, ledgerRows, parseCell } from "./ledger-model.js";
import { createTable } from "./ledger-table.js";

const EXPLANATION = "https://github.com/chpollin/crash-hacking-26/blob/main/knowledge/data.md#provenance-shares-in-the-workspace";

function about() {
  return h("div", { class: "ws-ledger-about", id: "ws-ledger-about", hidden: true },
    h("p", {},
      "Each area is a collection, sized by its objects and placed alike in all four columns. Its fill shows where the value that places an object in the workspace came from, and every object counts once per column. The smallest collections are drawn slightly larger than their share so they stay visible. ",
      h("a", { href: EXPLANATION, text: "How these shares differ from the data profile" })),
    h("ul", { role: "list" }, STATES.map(([state, word, wording]) =>
      h("li", {}, stateSwatch(state, 14), h("strong", { text: word }), " ", wording))));
}

export function renderLedger({ container, catalog, aggregate, state, setState, openInExplore }) {
  const fieldLabels = new Map(catalog.fields.map(field => [field.id, field.label]));
  const labels = column => fieldLabels.get(column) ?? column;
  const aggregateUrl = workspaceDataUrl(catalog.ledger);
  const { rows, total } = ledgerRows(catalog, aggregate);
  const known = new Set([TOTAL_ID, ...rows.map(row => row.id)]);
  const cell = parseCell(state.cell);
  let current = {
    form: state.form === "table" ? "table" : "mosaic",
    highlight: STATES.some(([id]) => id === state.highlight) ? state.highlight : null,
    cell: cell && known.has(cell.row) ? cell : null,
  };

  const legend = h("div", { class: "ws-ledger-legend", role: "group", "aria-label": "Highlight a state" });
  const formSwitch = h("div", { class: "ws-ledger-form", role: "group", "aria-label": "Form" });
  const aboutPanel = about();
  const aboutButton = h("button", {
    type: "button", class: "icon-btn", "aria-label": "What the picture shows", "data-tip": "What the picture shows",
    "aria-expanded": "false", "aria-controls": "ws-ledger-about",
    onclick: () => {
      aboutPanel.hidden = !aboutPanel.hidden;
      aboutButton.setAttribute("aria-expanded", String(!aboutPanel.hidden));
    },
  }, icon("info"));
  const figure = h("div", { class: "ws-ledger-figure" });
  const detailSlot = h("div", { class: "ws-ledger-detail-slot" });
  container.append(h("div", { class: "ws-ledger" }, statePatterns(),
    h("header", { class: "ws-ledger-head" },
      h("h1", { text: "Provenance of values by collection" }),
      catalog.testData ? h("strong", { class: "ws-ledger-fixture", text: "Fixture build, not the holding" }) : null,
      h("div", { class: "ws-ledger-tools" }, formSwitch, aboutButton)),
    aboutPanel,
    rows.length ? [legend, figure, detailSlot] : h("p", { class: "workspace-notice", text: "No collections in this build." })));
  if (!rows.length) return () => {};

  const byId = new Map([[TOTAL_ID, total], ...rows.map(row => [row.id, row])]);
  const detail = (row, column, close) => ledgerDetail(row, column, { columnLabel: labels(column), aggregateUrl, openInExplore, close });
  const open = (id, column) => {
    const same = current.cell?.row === id && current.cell?.column === column;
    update({ cell: same ? null : { row: id, column } }, { focusKey: keyFor(id, column), reveal: !same });
  };
  const forms = {
    mosaic: createMosaic({ rows, labels, onOpen: open }),
    table: createTable({ rows, total, labels, onOpen: open, detail: (row, column) => detail(row, column) }),
  };

  function keyFor(id, column, form = current.form) {
    if (form === "table") return `cell-${id}.${column}`;
    return id === TOTAL_ID ? `column-${column}` : `tile-${id}.${column}`;
  }

  function update(next, { focusKey, reveal = false } = {}) {
    current = { ...current, ...next };
    setState({ form: current.form === "table" ? "table" : null, highlight: current.highlight,
      cell: current.cell ? `${current.cell.row}.${current.cell.column}` : null });
    draw(focusKey);
    if (reveal) container.querySelector("#ws-ledger-detail")?.scrollIntoView({ block: "nearest" });
  }

  function closeDetail() {
    const key = keyFor(current.cell.row, current.cell.column);
    update({ cell: null }, { focusKey: key });
  }

  function draw(focusKey) {
    legend.replaceChildren(...STATES.map(([id, word, wording]) => h("button", {
      type: "button", class: "ws-ledger-toggle", "data-key": `state-${id}`, "data-tip": wording,
      "aria-pressed": current.highlight === id ? "true" : "false",
      onclick: () => update({ highlight: current.highlight === id ? null : id }, { focusKey: `state-${id}` }),
    }, stateSwatch(id), word)));
    formSwitch.replaceChildren(...[["mosaic", "Mosaic"], ["table", "Table"]].map(([form, word]) => h("button", {
      type: "button", class: "ws-ledger-form-btn", "data-key": `form-${form}`, "aria-pressed": current.form === form ? "true" : "false",
      text: word, onclick: () => current.form !== form && update({ form }, { focusKey: `form-${form}` }),
    })));
    const shown = forms[current.form];
    if (figure.firstChild !== shown.element) figure.replaceChildren(shown.element);
    container.querySelector(".ws-ledger").dataset.form = current.form;
    shown.draw({ highlight: current.highlight, cell: current.cell });
    const row = current.cell && byId.get(current.cell.row);
    // The table opens its detail under the row; the mosaic has one detail below the picture.
    detailSlot.replaceChildren(...(current.form === "mosaic" && row ? [detail(row, current.cell.column, closeDetail)] : []));
    if (focusKey && !shown.focus(focusKey)) container.querySelector(`[data-key="${CSS.escape(focusKey)}"]`)?.focus({ preventScroll: true });
  }

  function onKey(event) {
    if (event.key !== "Escape" || !current.cell) return;
    event.preventDefault();
    closeDetail();
  }

  container.addEventListener("keydown", onKey);
  // A shared link marks its cell without taking focus, so no tooltip covers the opened detail.
  draw(null);
  return () => {
    container.removeEventListener("keydown", onKey);
    forms.mosaic.destroy();
    forms.table.destroy();
  };
}
