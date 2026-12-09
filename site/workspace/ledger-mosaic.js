// The Provenance mosaic: one area per collection, sized by its objects and placed alike in the
// four columns, filled with the states of its values (site/DESIGN.md#provenance-view). The
// drawing is SVG. The whole mosaic is one listbox with a single tab stop: the column words and
// the tiles are its options, arrow keys move the active option and Enter opens it.
import { h, num, svg, updateTip } from "../shared/dom.js";
import { COLUMNS, STATES, TOTAL_ID, mosaicTiles, neighbour, strips } from "./ledger-model.js";

// A tile carries its collection name when the name fits at least this long.
const LABEL_MIN_CHARS = 10;
const LABEL_HEIGHT = 18;
const GAP = 1;

let measureContext = null;
function textWidth(text, font) {
  measureContext ??= document.createElement("canvas").getContext("2d");
  measureContext.font = font;
  return measureContext.measureText(text).width;
}

/** The longest prefix of `name` (with an ellipsis when cut) that fits `room` pixels, or null. */
function fitted(name, room, font) {
  if (textWidth(name, font) <= room) return name;
  for (let end = name.length - 1; end >= LABEL_MIN_CHARS; end -= 1) {
    const cut = name.slice(0, end).trimEnd() + "…";
    if (textWidth(cut, font) <= room) return cut;
  }
  return null;
}

function spoken(row, column, label) {
  const parts = STATES.map(([, word], i) => row.cells[column][i] ? `${word} ${num(row.cells[column][i])}` : null).filter(Boolean);
  return `${row.name}, ${num(row.count)} objects, ${label}: ${parts.join(", ")}`;
}

export function createMosaic({ rows, labels, onOpen }) {
  const panels = COLUMNS.map(column => {
    const plot = h("div", { class: "ws-mosaic-plot" });
    const hits = h("div", { class: "ws-mosaic-hits" });
    plot.append(hits);
    const head = h("div", {
      class: "ws-mosaic-column", role: "option", id: `ws-mosaic-${column}-all`, "data-key": `column-${column}`,
      "aria-label": `All collections, ${labels(column)}`, "data-tip": `All collections, ${labels(column)}`, text: labels(column),
      onclick: () => activate(`column-${column}`, true),
    });
    return { column, head, plot, hits, drawing: null, element: h("div", { class: "ws-mosaic-panel", role: "presentation" }, head, plot) };
  });
  const element = h("div", { class: "ws-mosaic", role: "listbox", tabindex: "0", "aria-label": "Collections by provenance of their values" },
    ...panels.map(panel => panel.element));
  let tiles = [];
  let size = { w: 0, h: 0 };
  let view = { highlight: null, cell: null };
  let active = null;

  const option = key => element.querySelector(`[role="option"][data-key="${CSS.escape(key)}"]`);
  const target = key => {
    if (key.startsWith("column-")) return { row: TOTAL_ID, column: key.slice(7) };
    const match = /^tile-(.+)\.([A-Za-z]+)$/.exec(key);
    return match && { row: match[1], column: match[2] };
  };

  /** Make `key` the active option; with `open`, open its detail as a click or Enter does. */
  function activate(key, open = false) {
    const next = option(key);
    if (!next) return false;
    element.querySelector(".is-active")?.classList.remove("is-active");
    next.classList.add("is-active");
    if (active) hover(target(active)?.row, false);
    active = key;
    // The active collection is outlined in all columns while the mosaic has focus.
    if (document.activeElement === element) hover(target(key)?.row, true);
    element.setAttribute("aria-activedescendant", next.id);
    element.dataset.tip = next.dataset.tip;
    updateTip(element);
    if (open) {
      const { row, column } = target(key);
      onOpen(row, column);
    }
    return true;
  }

  function frames(id) {
    return element.querySelectorAll(`.ws-mosaic-frame[data-id="${CSS.escape(id)}"]`);
  }

  function hover(id, on) {
    if (!id || id === TOTAL_ID) return;
    for (const frame of frames(id)) frame.classList.toggle("is-hover", on);
  }

  function drawPanel(panel, first) {
    const { w, h: height } = size;
    const root = svg("svg", { class: "ws-mosaic-svg", width: w, height, viewBox: `0 0 ${w} ${height}`, "aria-hidden": "true", focusable: "false" });
    const fills = svg("g", { "shape-rendering": "crispEdges" });
    const outlines = svg("g", {});
    const names = svg("g", { class: "ws-mosaic-names" });
    const font = `600 ${parseFloat(getComputedStyle(element).fontSize) * 0.75}px ${getComputedStyle(element).fontFamily}`;
    for (const tile of tiles) {
      const inner = { x: tile.x + GAP, y: tile.y + GAP, w: Math.max(0, tile.w - 2 * GAP), h: Math.max(0, tile.h - 2 * GAP) };
      for (const strip of strips(tile.row.cells[panel.column], inner)) {
        fills.append(svg("rect", {
          x: strip.x, y: strip.y, width: strip.w, height: strip.h, "data-state": strip.state,
          class: "state-shape" + (!view.highlight ? "" : view.highlight === strip.state ? " is-lit" : " is-dim"),
        }));
      }
      const selected = view.cell?.row === tile.row.id;
      outlines.append(svg("rect", {
        x: inner.x, y: inner.y, width: inner.w, height: inner.h, "data-id": tile.row.id,
        class: "ws-mosaic-frame state-frame" + (selected ? (view.cell.column === panel.column ? " is-open" : " is-selected") : ""),
      }));
      // Names stand in the first column only; the same position finds the collection in the others.
      if (first && inner.w >= 80 && inner.h >= LABEL_HEIGHT + 6) {
        const label = fitted(tile.row.name, inner.w - 10, font);
        if (label) {
          const chip = textWidth(label, font) + 8;
          names.append(svg("rect", { x: inner.x + 2, y: inner.y + 2, width: chip, height: LABEL_HEIGHT, rx: 2, class: "ws-mosaic-chip" }));
          const text = svg("text", { x: inner.x + 6, y: inner.y + 2 + LABEL_HEIGHT * 0.7, class: "ws-mosaic-name" });
          text.textContent = label;
          names.append(text);
        }
      }
    }
    root.append(fills, outlines, names);
    panel.drawing?.remove();
    panel.drawing = root;
    panel.plot.prepend(root);
  }

  function drawHits(panel, p) {
    panel.head.setAttribute("aria-selected", String(view.cell?.row === TOTAL_ID && view.cell?.column === panel.column));
    panel.hits.replaceChildren(...tiles.map((tile, index) => {
      const key = `tile-${tile.row.id}.${panel.column}`;
      const open = view.cell?.row === tile.row.id && view.cell?.column === panel.column;
      return h("div", {
        class: "ws-mosaic-hit", role: "option", id: `ws-mosaic-${p}-${index}`, "data-key": key,
        "data-index": index, "data-column": panel.column, "aria-selected": open ? "true" : "false",
        "aria-label": spoken(tile.row, panel.column, labels(panel.column)),
        "data-tip": `${tile.row.name}, ${num(tile.row.count)} ${tile.row.count === 1 ? "object" : "objects"}`,
        style: `left:${tile.x}px;top:${tile.y}px;width:${tile.w}px;height:${tile.h}px`,
        onclick: () => activate(key, true),
        onpointerenter: () => hover(tile.row.id, true),
        onpointerleave: () => {
          hover(tile.row.id, false);
          if (document.activeElement === element) hover(target(active)?.row, true);
        },
      });
    }));
  }

  function draw(next = {}) {
    view = { ...view, ...next };
    const plot = panels[0].plot;
    size = { w: Math.floor(plot.clientWidth), h: Math.floor(plot.clientHeight) };
    tiles = size.w && size.h ? mosaicTiles(rows, size.w, size.h) : [];
    panels.forEach((panel, p) => {
      drawPanel(panel, p === 0);
      drawHits(panel, p);
    });
    const opened = view.cell && (view.cell.row === TOTAL_ID ? `column-${view.cell.column}` : `tile-${view.cell.row}.${view.cell.column}`);
    if (!(active && activate(active)) && !(opened && activate(opened)) && tiles.length) activate(`tile-${tiles[0].row.id}.${COLUMNS[0]}`);
  }

  function focus(key) {
    if (!activate(key)) return false;
    element.focus({ preventScroll: true });
    return true;
  }

  function onKey(event) {
    if (!active) return;
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      activate(active, true);
      return;
    }
    const current = option(active);
    const p = COLUMNS.indexOf(current.dataset.column ?? active.slice(7));
    const onHead = active.startsWith("column-");
    const index = onHead ? null : Number(current.dataset.index);
    const tileKey = (i, q) => `tile-${tiles[i].row.id}.${COLUMNS[q]}`;
    let key = null;
    if (event.key === "Home") key = tileKey(0, p);
    else if (event.key === "End") key = tileKey(tiles.length - 1, p);
    else if (onHead) {
      // From a column word, down enters its first tile and left and right move between the words.
      if (event.key === "ArrowDown") key = tileKey(0, p);
      else if (event.key === "ArrowRight" && p < COLUMNS.length - 1) key = `column-${COLUMNS[p + 1]}`;
      else if (event.key === "ArrowLeft" && p > 0) key = `column-${COLUMNS[p - 1]}`;
      else if (["ArrowUp", "ArrowLeft", "ArrowRight"].includes(event.key)) key = active;
    } else if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(event.key)) {
      const next = neighbour(tiles, index, event.key);
      if (next !== null) key = tileKey(next, p);
      // At a panel's edge, left and right continue with the same collection in the next column,
      // and up reaches the column word.
      else if (event.key === "ArrowRight" && p < COLUMNS.length - 1) key = tileKey(index, p + 1);
      else if (event.key === "ArrowLeft" && p > 0) key = tileKey(index, p - 1);
      else if (event.key === "ArrowUp") key = `column-${COLUMNS[p]}`;
      else key = active;
    }
    if (!key) return;
    event.preventDefault();
    activate(key);
  }

  element.addEventListener("keydown", onKey);
  element.addEventListener("focus", () => active && hover(target(active)?.row, true));
  element.addEventListener("blur", () => active && hover(target(active)?.row, false));
  const resize = new ResizeObserver(() => {
    const { clientWidth, clientHeight } = panels[0].plot;
    if (Math.abs(clientWidth - size.w) >= 2 || Math.abs(clientHeight - size.h) >= 2) draw();
  });
  resize.observe(panels[0].plot);
  return {
    element,
    draw,
    focus,
    destroy() {
      resize.disconnect();
      element.removeEventListener("keydown", onKey);
    },
  };
}
