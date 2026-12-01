import { fitCanvas, h, num, years } from "../shared/dom.js";
import { cubeFloorControl } from "./category-cube.js";
import { correspondenceExamples } from "./correspondence-cube-evidence.js";
import { bookmarkButton } from "./bookmark.js";
import { paintCorrespondenceFrame, pickCorrespondenceEdge } from "./geography-canvas.js";
import { eligibleTime, intersectsTime } from "./selection.js";

const button = (text, onclick) => h("button", { type: "button", text, onclick });

export function renderCorrespondenceCube(ctx) {
  const { index, result, work, geographyOptions: options } = ctx;
  const hidden = new Set(options.hiddenCollections ?? []);
  const available = correspondenceExamples.filter(({ id }) =>
    result.ids.has(id) && !hidden.has(index.objects.get(id)?.collectionId));
  const example = available.find(({ id }) => id === options.writer) ?? available[0];
  const row = example && index.objects.get(example.id);
  const from = options.from ?? (options.to == null ? 1500 : null);
  const to = options.to ?? (options.from == null ? 2026 : null);
  const domain = [from ?? Math.min(row?.time?.start ?? 1500, to), to ?? Math.max(row?.time?.end ?? 2026, from)];
  const time = eligibleTime(row?.time, work.includeProposed) && intersectsTime(row.time, from, to) ? row.time : null;
  const canvas = h("canvas", { "aria-hidden": "true" });
  const tooltip = h("p", { class: "wg-tooltip", role: "tooltip", hidden: true });
  const chart = h("div", { class: "wg-scene", role: "group", "aria-label": "Directed correspondence by catalogue year" }, canvas, tooltip);
  const panel = h("section", { class: "wg-focus", "aria-label": "Selected correspondence", hidden: true });
  let marks = [], frameId, selected;

  const firstYear = h("input", { type: "number", value: from ?? "", "aria-label": "First year" });
  const lastYear = h("input", { type: "number", value: to ?? "", "aria-label": "Last year" });
  const yearForm = h("form", { class: "wg-date-filter", onsubmit: event => {
    event.preventDefault();
    const read = field => Number.isSafeInteger(field.valueAsNumber) ? field.valueAsNumber : null;
    let cubeFrom = read(firstYear), cubeTo = read(lastYear);
    if (cubeFrom != null && cubeTo != null && cubeFrom > cubeTo) [cubeFrom, cubeTo] = [cubeTo, cubeFrom];
    ctx.changeGeographyOptions({ cubeFrom, cubeTo });
  } }, h("label", {}, "First year", firstYear), h("label", {}, "Last year", lastYear),
  h("button", { type: "submit", text: "Apply years" }));
  const writerControl = available.length > 0 && h("div", { class: "wg-role" },
    h("label", { for: "wg-writer", text: "Writer" }),
    h("select", { id: "wg-writer", onchange: e => ctx.changeGeographyOptions({ cubeWriter: e.currentTarget.value }) },
      available.map(item => h("option", { value: item.id, text: item.writer.name, selected: item === example }))));
  const summary = h("div", { class: "wg-summary" },
    h("div", { class: "wg-scope" }, h("strong", { text: "Wienbibliothek correspondence" }),
      h("p", { class: "wg-coverage", text: `${time ? "1" : "0"} of ${num(result.ids.size)} objects shown` })),
    cubeFloorControl(ctx, "correspondence"), writerControl,
    h("details", { class: "wg-years" }, h("summary", { text: `Year filter: ${from == null ? `Through ${to}` : to == null ? `From ${from}` : years(from, to)}` }),
      h("div", { class: "wg-legend-content" }, yearForm)),
    ctx.searchBackLink);

  function redraw() {
    frameId ??= requestAnimationFrame(() => {
      frameId = null;
      const { ctx: paint, w, ht } = fitCanvas(canvas);
      if (paint && w && ht) marks = paintCorrespondenceFrame(paint, { width: w, height: ht, domain, time, example, selected });
    });
  }

  function inspect(recipient, restore = false) {
    if (!time || !example.recipients[recipient]) return;
    selected = recipient;
    const person = example.recipients[recipient];
    const label = `${example.writer.name} → ${person.name}`;
    const focus = { ids: [row.id], label, groupKey: `correspondence:${recipient}`, view: "cube" };
    if (!restore) ctx.setFocus(focus);
    const close = button("Close", () => {
      selected = undefined;
      panel.hidden = true;
      ctx.setFocus(null);
      stage.querySelector("[data-correspondence-edge]")?.focus({ preventScroll: true });
      redraw();
    });
    const authority = person => person.gnd && h("a", { href: `https://d-nb.info/gnd/${person.gnd}`, text: "GND identity" });
    panel.replaceChildren(...[h("div", { class: "wg-focus-head" }, h("h2", { text: label }), close),
      h("p", { text: `1 catalogue object · ${time.raw || years(time.start, time.end)}` }),
      example.bundle && h("p", { text: "The catalogue groups multiple letters under this object." }),
      h("p", { text: person.uncertain ? "Recipient identity unresolved. The title supplies an incomplete name." : "Direction supported by the catalogue title, creator and subject fields." }),
      h("p", {}, h("span", { text: `Writer: ${example.writer.name} ` }), authority(example.writer)),
      h("p", {}, h("span", { text: `Recipient: ${person.name} ` }), authority(person)),
      h("a", { href: example.source, text: row.title || example.title }),
      h("div", { class: "wg-actions" }, button("View object", () => ctx.openFocus({ ...focus, recordId: row.id })),
        bookmarkButton({ ...ctx, ids: [row.id], title: row.title }))].filter(Boolean));
    panel.hidden = false;
    if (!restore) close.focus({ preventScroll: true });
    redraw();
  }

  canvas.addEventListener("pointermove", event => {
    if (event.pointerType === "touch") return;
    const edge = pickCorrespondenceEdge(marks, event.offsetX, event.offsetY);
    tooltip.hidden = edge == null;
    canvas.classList.toggle("wg-pointing", edge != null);
    if (edge == null) return;
    tooltip.textContent = `${example.writer.name} → ${example.recipients[edge].name}, ${years(time.start, time.end)}`;
    tooltip.style.left = `${Math.max(4, Math.min(event.offsetX + 10, chart.clientWidth - tooltip.offsetWidth - 4))}px`;
    tooltip.style.top = `${Math.max(4, event.offsetY - tooltip.offsetHeight - 8)}px`;
  });
  canvas.addEventListener("pointerleave", () => { tooltip.hidden = true; });
  canvas.addEventListener("click", event => inspect(pickCorrespondenceEdge(marks, event.offsetX, event.offsetY)));

  const p = example ? h("div", { class: "wg-plot" }, chart)
    : h("div", { class: "wg-empty" }, h("p", { text: "The locally checked correspondence examples are outside this selection." }),
      button("Open Wienbibliothek examples", () => ctx.commit({
        collections: { "wienbibliothek-im-rathaus": null }, scope: "full", includeProposed: false, placeRole: "all",
      }, "cube")));
  const controls = time && h("div", { class: "wg-category-controls" },
    example.recipients.map((person, i) => h("button", { type: "button", "data-correspondence-edge": i,
      text: `→ ${person.name}${person.uncertain ? " (identity unresolved)" : ""}`, onclick: () => inspect(i) })));
  const note = example && h("p", { class: "wg-category-note", text: time
    ? "Prototype with three locally checked catalogue examples. Each catalogue object counts once, including bundles and objects with several recipients."
    : "The selected example is outside the chosen years." });
  const stage = h("section", { class: "wg-stage wg-category", "aria-label": "Correspondence cube" }, summary, p, panel, controls, note);
  stage.addEventListener("keydown", event => {
    if (event.key === "Escape" && !panel.hidden) {
      panel.querySelector("button")?.click();
      event.preventDefault();
    }
  });
  ctx.container.replaceChildren(stage);
  if (!example) return;
  const saved = ctx.focus?.groupKey;
  if (saved?.startsWith("correspondence:") && ctx.focus.ids.includes(row.id)) inspect(Number(saved.split(":")[1]), true);
  const resize = new ResizeObserver(redraw);
  resize.observe(chart);
  redraw();
  return () => { resize.disconnect(); cancelAnimationFrame(frameId); };
}
