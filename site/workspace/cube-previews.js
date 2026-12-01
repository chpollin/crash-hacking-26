import { h, num } from "../shared/dom.js";
import { recordImage } from "./record-detail.js";

const TILE_WIDTH = 52;
const TILE_HEIGHT = 62;
const DETAIL_ZOOM = 2;

function visibleSamples(marks, width, height) {
  const columns = Math.max(1, Math.min(4, Math.floor(width / 170)));
  const rows = Math.max(1, Math.min(3, Math.floor(height / 150)));
  const cells = new Map();
  for (const mark of marks) {
    const { x, y } = mark.top;
    if (x < TILE_WIDTH / 2 + 5 || x > width - TILE_WIDTH / 2 - 5
      || y < TILE_HEIGHT / 2 + 5 || y > height - TILE_HEIGHT / 2 - 5) continue;
    const col = Math.floor(x * columns / width);
    const row = Math.floor(y * rows / height);
    const key = row * columns + col;
    const distance = Math.hypot(x - (col + .5) * width / columns, y - (row + .5) * height / rows);
    if (!cells.has(key) || distance < cells.get(key).distance) cells.set(key, { mark, distance });
  }
  const samples = [];
  for (const { mark } of [...cells.values()].sort((a, b) => a.distance - b.distance)) {
    const overlaps = samples.some(({ top }) =>
      Math.abs(top.x - mark.top.x) < TILE_WIDTH + 12 && Math.abs(top.y - mark.top.y) < TILE_HEIGHT + 12);
    if (!overlaps) samples.push(mark);
  }
  return samples;
}

export function createCubePreviews({ index, loadDetail, signal }) {
  const layer = h("div", { class: "wg-cube-thumbs", "aria-hidden": "true" });
  const cache = new Map();
  const failedImages = new Set();
  let visible = [];
  let plottedSamples = new WeakMap();
  let generation = 0;
  let settleTimer;
  let hoverTimer;

  function imageFor(row) {
    if (!cache.has(row.id)) {
      if (cache.size >= 128) cache.delete(cache.keys().next().value);
      cache.set(row.id, loadDetail(row).then(detail => detail && recordImage(detail)).catch(() => null));
    }
    return cache.get(row.id);
  }

  async function representative(ids, current, onPlot) {
    let tried = 0;
    for (const id of ids) {
      if (!current() || ++tried > 3) break;
      const row = index.objects.get(id);
      if (!row) continue;
      const image = await imageFor(row);
      if (!image || failedImages.has(image.url)) continue;
      // The compact plot has no attribution line. Credited licences use the hover/detail view.
      if (onPlot && new URL(image.rights).pathname.startsWith("/licenses/")) continue;
      return { row, image };
    }
    return null;
  }

  function update(marks, { w, ht, zoom, moving }) {
    const version = ++generation;
    clearTimeout(settleTimer);
    visible = [];
    plottedSamples = new WeakMap();
    layer.replaceChildren();
    if (moving || zoom < DETAIL_ZOOM || signal?.aborted || !marks.length) return;
    const current = () => version === generation && !signal?.aborted && layer.isConnected;
    settleTimer = setTimeout(() => {
      if (!current()) return;
      for (const mark of visibleSamples(marks, w, ht)) {
        const ids = mark.segment?.ids ?? mark.part?.ids ?? mark.group.ids;
        representative(ids, current, true).then(sample => {
          if (!current() || !sample) return;
          const { x, y } = mark.top;
          const tile = h("span", { class: "wg-cube-thumb", hidden: true });
          tile.style.left = `${x - TILE_WIDTH / 2}px`;
          tile.style.top = `${y - TILE_HEIGHT / 2}px`;
          tile.style.width = `${TILE_WIDTH}px`;
          tile.style.height = `${TILE_HEIGHT}px`;
          const img = h("img", { alt: "", decoding: "async",
            onload: () => {
              if (!current()) return;
              tile.hidden = false;
              visible.push(mark);
              plottedSamples.set(ids, sample);
            },
            onerror: () => { failedImages.add(sample.image.url); tile.remove(); },
          });
          tile.append(img);
          if (ids.size > 1) tile.append(h("small", { text: num(ids.size) }));
          layer.append(tile);
          img.src = sample.image.url;
        });
      }
    }, 180);
  }

  function hover(ids, reposition) {
    clearTimeout(hoverTimer);
    const slot = h("span", { class: "wg-cube-hover" });
    const plotted = plottedSamples.get(ids);
    const first = plotted?.row ?? index.objects.get(ids.values().next().value);
    if (!first) return slot;
    const title = h("span");
    const label = row => ids.size > 1 ? `Example: ${row.title || "Untitled object"}` : row.title || "Untitled object";
    title.textContent = label(first);
    slot.append(title);
    const current = () => !signal?.aborted && slot.isConnected && !slot.closest("[hidden]");
    hoverTimer = setTimeout(async () => {
      const sample = plotted ?? await representative(ids, current, false);
      if (!current() || !sample) return;
      const img = h("img", { alt: "", decoding: "async",
        onload: () => {
          if (!current()) return;
          title.textContent = label(sample.row);
          slot.prepend(img);
          const credit = [sample.image.credit, sample.image.imageRightsName || sample.image.rights].filter(Boolean).join(", ");
          if (credit) slot.append(h("small", { text: credit }));
          reposition?.();
        },
        onerror: () => failedImages.add(sample.image.url),
      });
      img.src = sample.image.url;
    }, 140);
    return slot;
  }

  signal?.addEventListener("abort", () => {
    clearTimeout(settleTimer);
    clearTimeout(hoverTimer);
    visible = [];
    layer.replaceChildren();
    cache.clear();
    failedImages.clear();
  }, { once: true });
  return { layer, update, hover, pick: (x, y) => visible.find(({ top }) =>
    Math.abs(top.x - x) <= TILE_WIDTH / 2 && Math.abs(top.y - y) <= TILE_HEIGHT / 2) };
}
