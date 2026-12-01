import { fitCanvas, h, num, token, years } from "../shared/dom.js";
import { categoryCube } from "./category-cube-model.js";
import { cubeYearFilter } from "./geography-model.js";
import { bookmarkButton } from "./bookmark.js";
import { clamp, CUBE_CAMERA, DEG, paintCategoryFrame, pickGeographyMark } from "./geography-canvas.js";
import { unclassifiedType } from "./labels.js";

const button = (text, onclick) => h("button", { type: "button", text, onclick });
const total = ids => `${num(ids.size)} ${ids.size === 1 ? "object" : "objects"}`;

export function cubeFloorControl(ctx, floor) {
  const select = h("select", { id: "wg-floor", onchange: e => ctx.changeGeographyOptions({ cubeFloor: e.currentTarget.value }) },
    [["places", "Places"], ["types", "Object types"], ["correspondence", "Correspondence"]].map(([value, name]) =>
      h("option", { value, text: name, selected: value === floor })));
  return h("div", { class: "wg-role" }, h("label", { for: "wg-floor", text: "Cube floor" }), select);
}

export function renderCategoryCube(ctx) {
  const { catalog, index, work, result } = ctx;
  const requested = ctx.geographyOptions;
  const { from, to } = cubeYearFilter(requested);
  const model = categoryCube(index, work, result, { ...requested, from, to });
  const types = new Map([...catalog.types, unclassifiedType].map(type => [type.id, type.label]));
  const collections = new Map(catalog.collections.map(collection => [collection.id, collection.name]));
  const selected = [...result.parts.keys()].map(id => collections.get(id) ?? id);
  const scope = ctx.searchScope ? "Search results" : selected.length > 2 ? `${num(selected.length)} collections` : selected.join(" and ");
  const label = id => types.get(id) ?? id;
  const color = id => token(`--collection-type-${id}`) === "#000" ? token("--faint") : token(`--collection-type-${id}`);
  const camera = { ...CUBE_CAMERA };
  let marks = [], frameId, pointer = null, active = null;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const tooltip = h("p", { class: "wg-tooltip", role: "tooltip", hidden: true });
  const chart = h("div", { class: "wg-scene", role: "group", "aria-label": "Object types plotted by catalogue year" }, canvas, tooltip);
  const panel = h("section", { class: "wg-focus", "aria-label": "Selected object type and period", hidden: true });
  const count = h("p", { class: "wg-coverage", text: `${num(model.shown.size)} of ${total(model.population)} shown` });
  const coverage = h("div", { class: "wg-scope" }, h("strong", { text: scope }), count);

  const selectType = h("select", { id: "wg-category-type", onchange: updatePeriods },
    model.cells.map(cell => h("option", { value: cell.type, text: `${label(cell.type)} (${num(cell.visible.size)})` })));
  const selectPeriod = h("select", { id: "wg-category-period" });
  const inspect = button("Inspect selection", () => {
    const cell = model.cells.find(cell => cell.type === selectType.value);
    if (!cell) return;
    const group = cell.groups.get(selectPeriod.value);
    openGroup(group ?? { key: cell.type, type: cell.type, ids: cell.visible });
  });
  function updatePeriods() {
    const cell = model.cells.find(cell => cell.type === selectType.value);
    const groups = [...(cell?.groups.values() ?? [])].sort((a, b) => a.start - b.start || a.end - b.end);
    selectPeriod.replaceChildren(h("option", { value: "", text: "All shown years" }),
      ...groups.map(group => h("option", { value: group.key,
        text: `${years(group.start, group.end)} · ${total(group.ids)}${group.proposed ? " · proposed date" : ""}` })));
    inspect.disabled = !cell?.visible.size;
  }
  updatePeriods();

  function selection(group) {
    const name = `${label(group.type)}${group.start == null ? "" : ` (${years(group.start, group.end)})`}`;
    return { ids: [...group.ids], label: name, groupKey: group.key, view: "cube" };
  }

  function openGroup(group, restore = false) {
    if (!group?.ids.size) return;
    active = group;
    const focus = selection(group);
    if (!restore) ctx.setFocus(focus);
    const close = button("Close", () => {
      active = null;
      panel.hidden = true;
      ctx.setFocus(null);
      inspect.focus({ preventScroll: true });
      redraw();
    });
    panel.replaceChildren(...[h("div", { class: "wg-focus-head" }, h("h2", { text: focus.label }), close),
      h("p", { text: total(group.ids) }),
      group.proposed && h("p", { text: "Proposed catalogue date" }),
      button(group.ids.size === 1 ? "View object" : "View objects",
        () => ctx.openFocus({ ...focus, recordId: group.ids.size === 1 ? focus.ids[0] : null })),
      bookmarkButton({ ...ctx, ids: focus.ids, title: focus.label })].filter(Boolean));
    panel.hidden = false;
    if (!restore) close.focus({ preventScroll: true });
    redraw();
  }

  function redraw() {
    frameId ??= requestAnimationFrame(() => {
      frameId = null;
      const { ctx: paint, w, ht } = fitCanvas(canvas);
      if (paint && w && ht) marks = paintCategoryFrame(paint, {
        width: w, height: ht, camera, model, color, label, focused: active?.key,
      });
    });
  }

  function markAt(event) {
    return pickGeographyMark(marks, event.offsetX, event.offsetY);
  }

  canvas.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    pointer = { id: event.pointerId, x: event.clientX, y: event.clientY, dragged: false };
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", event => {
    if (pointer?.id === event.pointerId) {
      const dx = event.clientX - pointer.x, dy = event.clientY - pointer.y;
      if (pointer.dragged || Math.abs(dx) + Math.abs(dy) > 4) {
        pointer = { id: event.pointerId, x: event.clientX, y: event.clientY, dragged: true };
        changeCamera(dx * 0.006, dy * 0.006, 1);
      }
      return;
    }
    if (event.pointerType === "touch") return;
    const mark = markAt(event);
    tooltip.hidden = !mark;
    canvas.classList.toggle("wg-pointing", Boolean(mark));
    if (!mark) return;
    tooltip.textContent = `${selection(mark.group).label}, ${total(mark.group.ids)}`;
    tooltip.style.left = `${clamp(event.offsetX + 10, 4, chart.clientWidth - tooltip.offsetWidth - 4)}px`;
    tooltip.style.top = `${clamp(event.offsetY - tooltip.offsetHeight - 8, 4, chart.clientHeight - tooltip.offsetHeight - 4)}px`;
  });
  canvas.addEventListener("pointerup", event => {
    if (pointer?.id !== event.pointerId) return;
    const moved = pointer.dragged;
    pointer = null;
    if (!moved) openGroup(markAt(event)?.group);
  });
  canvas.addEventListener("pointercancel", () => { pointer = null; });
  canvas.addEventListener("pointerleave", () => { tooltip.hidden = true; });
  canvas.addEventListener("wheel", event => {
    if (event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    changeCamera(0, 0, Math.exp(clamp(-event.deltaY * 0.002, -0.5, 0.5)));
  }, { passive: false });

  function changeCamera(yaw, pitch, zoom) {
    camera.yaw += yaw;
    camera.pitch = clamp(camera.pitch + pitch, 0, 82 * DEG);
    camera.zoom = clamp(camera.zoom * zoom, 0.55, 5);
    tooltip.hidden = true;
    redraw();
  }

  const firstYear = h("input", { type: "number", value: requested.from ?? requested.searchFrom ?? "", "aria-label": "First year" });
  const lastYear = h("input", { type: "number", value: requested.to ?? requested.searchTo ?? "", "aria-label": "Last year" });
  const yearForm = h("form", { class: "wg-date-filter", onsubmit: event => {
    event.preventDefault();
    const read = field => Number.isSafeInteger(field.valueAsNumber) ? field.valueAsNumber : null;
    let cubeFrom = read(firstYear), cubeTo = read(lastYear);
    if (cubeFrom != null && cubeTo != null && cubeFrom > cubeTo) [cubeFrom, cubeTo] = [cubeTo, cubeFrom];
    ctx.changeGeographyOptions({ cubeFrom, cubeTo });
  } }, h("label", {}, "First year", firstYear), h("label", {}, "Last year", lastYear),
  h("button", { type: "submit", text: "Apply years" }),
  (requested.from != null || requested.to != null) &&
    button("Reset years", () => ctx.changeGeographyOptions({ cubeFrom: null, cubeTo: null })));
  const rangeLabel = from == null ? `Through ${to}` : to == null
    ? `From ${from}` : from > to ? "No overlapping years" : years(from, to);
  const summary = h("div", { class: "wg-summary" }, coverage, cubeFloorControl(ctx, "types"),
    h("details", { class: "wg-years" }, h("summary", { text: from == null && to == null ? "Years" : `Year filter: ${rangeLabel}` }),
      h("div", { class: "wg-legend-content" }, yearForm)),
    h("label", { class: "wg-proposals-toggle" }, h("input", { type: "checkbox", checked: requested.withoutPlace,
      onchange: event => ctx.changeGeographyOptions({ cubeUnplaced: event.currentTarget.checked }) }), "Without an eligible place"),
    model.undated.size > 0 && button(`Undated (${num(model.undated.size)})`,
      () => ctx.openFocus({ ids: [...model.undated], label: "Undated", view: "cube" })),
    ctx.searchBackLink);
  const stage = h("section", { class: "wg-stage wg-category", "aria-label": "Object type cube" }, summary,
    h("div", { class: "wg-plot" }, chart), panel,
    h("div", { class: "wg-category-controls" },
      h("label", {}, "Object type", selectType), h("label", {}, "Catalogue period", selectPeriod), inspect,
      h("div", { class: "wg-actions", role: "group", "aria-label": "Camera controls" },
        button("Rotate left", () => changeCamera(-15 * DEG, 0, 1)),
        button("Rotate right", () => changeCamera(15 * DEG, 0, 1)),
        button("Zoom in", () => changeCamera(0, 0, 1.25)), button("Zoom out", () => changeCamera(0, 0, 0.8)))),
    h("p", { class: "wg-category-note", text: model.cells.length
      ? "Floor areas show type counts across all years. Objects with several types belong to each type and count once in the total."
      : "Choose collections or a search to see object types." }));

  stage.addEventListener("keydown", event => {
    if (event.key === "Escape" && !panel.hidden) {
      panel.querySelector("button")?.click();
      event.preventDefault();
    }
  });
  ctx.container.replaceChildren(stage);
  if (ctx.focus?.groupKey) {
    for (const cell of model.cells) {
      const group = cell.groups.get(ctx.focus.groupKey) ??
        (cell.type === ctx.focus.groupKey ? { key: cell.type, type: cell.type, ids: cell.visible } : null);
      if (group) {
        selectType.value = cell.type;
        updatePeriods();
        if (group.start != null) selectPeriod.value = group.key;
        openGroup(group, true);
        break;
      }
    }
  }
  const resize = new ResizeObserver(redraw);
  resize.observe(chart);
  redraw();
  return () => { resize.disconnect(); cancelAnimationFrame(frameId); };
}
