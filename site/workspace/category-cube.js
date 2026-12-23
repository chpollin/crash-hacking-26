import { fitCanvas, h, icon, num, token, years } from "../shared/dom.js";
import { categoryCube } from "./category-cube-model.js";
import { cubeYearFilter } from "./geography-model.js";
import { bookmarkButton } from "./bookmark.js";
import { clamp, CUBE_CAMERA, DEG, paintCategoryFrame, pickGeographyMark } from "./geography-canvas.js";
import { unclassifiedType } from "./labels.js";

const button = (text, onclick) => h("button", { type: "button", text, onclick });
const tool = (label, glyph, onclick) => h("button", { type: "button", "data-tip": label, "aria-label": label, onclick }, glyph);
const total = ids => `${num(ids.size)} ${ids.size === 1 ? "object" : "objects"}`;

export function cubeFloorControl(ctx, floor) {
  const select = h("select", { id: "wg-floor", onchange: e => ctx.changeGeographyOptions({ cubeFloor: e.currentTarget.value }) },
    [["places", "Places"], ["types", "Object types"]].map(([value, name]) =>
      h("option", { value, text: name, selected: value === floor })));
  return h("div", { class: "wg-role" }, h("label", { for: "wg-floor", text: "Group by" }), select);
}

export function renderCategoryCube(ctx) {
  const { catalog, index, work, result } = ctx;
  const requested = ctx.geographyOptions;
  const { from, to } = cubeYearFilter(requested);
  const model = categoryCube(index, work, result, { ...requested, from, to });
  const types = new Map([...catalog.types, unclassifiedType].map(type => [type.id, type.label]));
  const collections = new Map(catalog.collections.map(collection => [collection.id, collection.name]));
  const scope = ctx.selectionLabel;
  const label = id => types.get(id) ?? id;
  const color = id => token(`--collection-type-${id}`) === "#000" ? token("--faint") : token(`--collection-type-${id}`);
  const camera = { ...CUBE_CAMERA };
  let marks = [], frameId, pointer = null, active = null;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const tooltip = h("p", { class: "wg-tooltip", role: "tooltip", hidden: true });
  const chart = h("div", { class: "wg-scene", role: "group", "aria-label": "Object types plotted by catalogue year" }, canvas, tooltip);
  const panel = h("section", { id: "wg-category-detail", class: "wg-focus", "aria-label": "Selected object type and period", hidden: true });
  const count = h("p", { class: "wg-coverage", text: model.shown.size === model.population.size
    ? total(model.shown) : `${num(model.shown.size)} of ${total(model.population)} shown` });
  const undated = model.undated.size > 0 && h("button", {type: "button", class: "wg-undated",
    text: `${num(model.undated.size)} undated`,
    onclick: () => ctx.openFocus({ ids: [...model.undated], label: "Undated", view: "cube" })});
  const coverage = h("div", { class: "wg-scope metadata-row" }, h("strong", { text: scope }), count, undated,
    ctx.example && h("button", { type: "button", class: "text-btn", text: "Choose collections", onclick: () => ctx.showCollections() }));

  const selectType = h("select", { id: "wg-category-type", "aria-labelledby": "wg-category-type-label", onchange: () => { updatePeriods(); if (active) inspectGroup(); } },
    model.cells.map(cell => h("option", { value: cell.type, text: `${label(cell.type)} (${num(cell.visible.size)})` })));
  const selectPeriod = h("select", { id: "wg-category-period", "aria-labelledby": "wg-category-period-label", onchange: () => { if (active) inspectGroup(); } });
  const inspect = h("button", { type: "button", text: "Inspect selection", onclick: inspectGroup,
    "aria-controls": panel.id, "aria-expanded": "false" });
  function inspectGroup() {
    const cell = model.cells.find(cell => cell.type === selectType.value);
    if (!cell) return;
    const group = cell.groups.get(selectPeriod.value);
    if (!cell.visible.size) {
      active = null;
      panel.hidden = true;
      inspect.setAttribute("aria-expanded", "false");
      ctx.setFocus(null);
      redraw();
      return;
    }
    openGroup(group ?? { key: cell.type, type: cell.type, ids: cell.visible }, false,
      document.activeElement !== selectType && document.activeElement !== selectPeriod);
  }
  function updatePeriods() {
    const cell = model.cells.find(cell => cell.type === selectType.value);
    // Surface the requested catalogue period before longer intervals that merely overlap it.
    const exact = group => group.start === from && group.end === to;
    const groups = [...(cell?.groups.values() ?? [])].sort((a, b) =>
      Number(exact(b)) - Number(exact(a)) || a.start - b.start || a.end - b.end);
    selectPeriod.replaceChildren(h("option", { value: "", text: "All shown years" }),
      ...groups.map(group => h("option", { value: group.key,
        text: `${years(group.start, group.end)}, ${total(group.ids)}${group.proposed ? ", proposed date" : ""}` })));
    inspect.disabled = !cell?.visible.size;
  }
  updatePeriods();

  function selection(group) {
    const name = `${label(group.type)}${group.start == null ? "" : ` (${years(group.start, group.end)})`}`;
    return { ids: [...group.ids], label: name, groupKey: group.key, view: "cube" };
  }

  function openGroup(group, restore = false, focusPanel = true) {
    if (!group?.ids.size) return;
    active = group;
    if (selectType.value !== group.type) {
      selectType.value = group.type;
      updatePeriods();
    }
    selectPeriod.value = group.start == null ? "" : group.key;
    const focus = selection(group);
    if (!restore) ctx.setFocus(focus);
    const close = tool("Close selection", icon("close"), () => {
      active = null;
      panel.hidden = true;
      inspect.setAttribute("aria-expanded", "false");
      ctx.setFocus(null);
      inspect.focus();
      redraw();
    });
    const row = group.ids.size === 1 ? index.objects.get(focus.ids[0]) : null;
    const record = row && h("div", { class: "wg-category-record" });
    panel.replaceChildren(...[h("div", { class: "wg-focus-head" }, h("h2", { text: row?.title || focus.label }), close),
      (row || group.proposed) && h("p", { class: "wg-source-summary metadata-row" },
        row ? [collections.get(row.collectionId), focus.label].filter(Boolean).map(text => h("span", { text })) : null,
        group.proposed ? h("span", { text: "Proposed catalogue date" }) : null),
      h("div", { class: "wg-actions" }, button(row ? "Open in Explore" : `View ${total(group.ids)}`,
        () => ctx.openFocus({ ...focus, recordId: group.ids.size === 1 ? focus.ids[0] : null })),
        bookmarkButton({ ...ctx, ids: focus.ids, title: row?.title || focus.label })), record].filter(Boolean));
    panel.hidden = false;
    inspect.setAttribute("aria-expanded", "true");
    if (!restore && focusPanel) close.focus();
    redraw();
    if (row) loadRecord();
    async function loadRecord() {
      record.replaceChildren(h("p", {role: "status", text: "Loading record…"}));
      try {
        const [detail, {detailNodes}] = await Promise.all([ctx.loadDetail(row), import("./record-detail.js")]);
        if (!detail) throw new Error("Missing record");
        if (ctx.signal?.aborted || active !== group || !record.isConnected) return;
        record.replaceChildren(...detailNodes(detail, { ...row, collectionName: collections.get(row.collectionId) }, label));
      } catch {
        if (!ctx.signal?.aborted && active === group && record.isConnected) {
          record.replaceChildren(h("p", {role: "status", text: "The record could not be loaded."}), button("Retry", loadRecord));
        }
      }
    }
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
  const rangeLabel = from == null && to == null ? "Years" : from == null ? `Through ${to}` : to == null
    ? `From ${from}` : from > to ? "No overlapping years" : years(from, to);
  const summary = h("div", { class: "wg-summary" }, coverage, cubeFloorControl(ctx, "types"),
    h("details", { class: "wg-years" }, h("summary", { text: rangeLabel, "aria-label": `Year filter, ${rangeLabel}` }),
      h("div", { class: "wg-legend-content" }, yearForm)),
    h("label", { class: "wg-proposals-toggle" }, h("input", { type: "checkbox", checked: requested.withoutPlace,
      onchange: event => ctx.changeGeographyOptions({ cubeUnplaced: event.currentTarget.checked }) }), "Without an eligible place"),
    ctx.searchBackLink);
  const stage = h("section", { class: "wg-stage wg-category", "aria-label": "Object type cube" }, summary,
    h("div", { class: "wg-plot" }, chart), panel,
    h("div", { class: "wg-category-controls" },
      h("label", {}, h("span", { id: "wg-category-type-label", text: "Object type" }), selectType),
      h("label", {}, h("span", { id: "wg-category-period-label", text: "Catalogue period" }), selectPeriod), inspect,
      h("div", { class: "wg-actions wg-camera", role: "group", "aria-label": "Camera controls" },
        tool("Rotate left", "↶", () => changeCamera(-15 * DEG, 0, 1)),
        tool("Rotate right", "↷", () => changeCamera(15 * DEG, 0, 1)),
        tool("Zoom in", icon("plus"), () => changeCamera(0, 0, 1.25)), tool("Zoom out", icon("minus"), () => changeCamera(0, 0, 0.8)))),
    h("p", { class: "wg-category-note", text: model.cells.length
      ? "Floor area counts objects per type across all years. An object can have several types."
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
