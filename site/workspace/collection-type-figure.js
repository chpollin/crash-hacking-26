import { h, num } from "../shared/dom.js";
import { UNKNOWN_TYPE } from "./selection.js";

const OBJECT_GLYPHS = {
  photo: "M2 3h12v10H2z M3 11l3-3 2 2 2-3 3 4 M5 6h.1",
  photograph: "M2 3h12v10H2z M3 11l3-3 2 2 2-3 3 4 M5 6h.1",
  image: "M2 3h12v10H2z M3 11l3-3 2 2 2-3 3 4 M5 6h.1",
  text: "M4 2h6l2 2v10H4z M6 7h4 M6 10h4",
  letter: "M2 4h12v8H2z M2 4l6 4 6-4",
  postcard: "M2 4h12v8H2z M8 5v6 M4 7h2 M4 9h2 M11 6h1",
  drawing: "M3 13l1-4 7-7 3 3-7 7-4 1z M4 9l3 3",
  print: "M3 2h10v12H3z M5 5h6 M5 8h6 M5 11h6",
  book: "M2 3h5l1 1 1-1h5v9H9l-1 1-1-1H2z M8 4v9",
  poster: "M1 3h14 M1 13h14 M3 3v10 M13 3v10 M5 6h6 M5 9h6",
  map: "M2 4l4-1 4 1 4-1v9l-4 1-4-1-4 1z M6 3v9 M10 4v9",
  painting: "M2 2h12v12H2z M4 4h8v8H4z M5 10l2-2 2 2 2-3",
  specimen: "M3 12c0-5 3-8 10-9 0 6-4 9-10 9z M3 13l6-6",
  sound: "M3 9h3l4 4V3L6 7H3z M12 6l1 2-1 2",
  video: "M2 4h8v8H2z M10 7l4-3v8l-4-3",
  object: "M8 2 2 5v6l6 3 6-3V5z M2 5l6 3 6-3 M8 8v6",
  undetermined: "M8 2a6 6 0 1 0 0 12 6 6 0 0 0 0-12z M5.5 8h5",
};

function svg(tag, attributes, children = []) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  element.append(...children);
  return element;
}

function typeGlyph(path) {
  const shape = svg("path", { d: path, fill: "none", stroke: "currentColor", "stroke-width": 1.65,
    "stroke-linecap": "round", "stroke-linejoin": "round" });
  return svg("svg", { viewBox: "0 0 16 16", width: 14, height: 14, "aria-hidden": "true" }, [shape]);
}

function glyphFor(type) {
  return typeGlyph(OBJECT_GLYPHS[type.icon] ?? OBJECT_GLYPHS[type.id] ?? OBJECT_GLYPHS.object);
}

function colorType(element, type) {
  element.style.setProperty("--collection-type-color", `var(--collection-type-${type.id}, var(--muted))`);
  return element;
}

export function pictogramUnit(collections) {
  const largest = collections.reduce((max, row) =>
    Math.max(max, Object.values(row.typeCounts).reduce((sum, count) => sum + count, 0)), 0);
  const target = largest / 120;
  if (target <= 1) return 1;
  const magnitude = 10 ** Math.floor(Math.log10(target));
  return [1, 2, 5, 10].map(step => step * magnitude).find(unit => unit >= target);
}

export function objectShare(count, total) {
  if (!total) return "—";
  const percent = Math.round(count / total * 100);
  if (percent === 0 && count > 0) return "<1%";
  if (percent === 100 && count < total) return ">99%";
  return `${percent}%`;
}

function pictogramMark(type, fraction = 1) {
  const mark = glyphFor(type);
  mark.classList.add("collection-pictogram-mark");
  if (fraction < 1) {
    mark.classList.add("collection-pictogram-fraction");
    const outline = mark.firstElementChild;
    const visible = outline.cloneNode(true);
    const clip = `inset(0 ${100 * (1 - fraction)}% 0 0)`;
    visible.style.clipPath = `${clip} stroke-box`;
    if (!visible.style.clipPath) visible.style.clipPath = clip;
    if (visible.style.clipPath) mark.append(visible);
  }
  return mark;
}

export function collectionPictogram(type, count, unit) {
  const remainder = count % unit;
  const marks = Array.from({ length: Math.floor(count / unit) }, () => pictogramMark(type));
  if (remainder) marks.push(pictogramMark(type, remainder / unit));
  const group = colorType(h("span", { class: count < unit
    ? "collection-pictogram-group collection-pictogram-subunit"
    : "collection-pictogram-group", "data-type": type.id, "data-count": count }, marks), type);
  return h("span", { class: "collection-pictogram", "aria-hidden": "true", "data-unit": unit }, group);
}

export function typeFigure({ row, collectionTypes, selected, pictograms, change }) {
  return h("ul", { class: "collection-types", role: "list" }, collectionTypes.map(type => {
    const count = row.typeCounts[type.id];
    return h("li", {}, colorType(h("label", { class: "collection-type-option", "data-type": type.id },
      h("input", { type: "checkbox", checked: selected?.includes(type.id), "data-key": `type-${row.id}-${type.id}`,
        onchange: event => change(type.id, event.target.checked) }),
      glyphFor(type),
      h("span", { class: "collection-type-label", text: type.label }),
      h("span", { class: "num", text: num(count) }),
      type.id === UNKNOWN_TYPE && row.count > 0 && h("span", { class: "collection-type-share",
        text: `${objectShare(count, row.count)} of objects` })), type),
      pictograms?.get(type.id));
  }));
}
