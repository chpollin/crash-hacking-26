/** Draws the houses as squares. A square keeps its element, so it can be followed as it moves. */
import { layout, partsOf } from "./model.js";

const NS = "http://www.w3.org/2000/svg";
const PARTS = ["c0", "c1", "c2", "c3", "p0", "p1", "p2", "p3", "s0", "s1", "s2", "s3", "s4"];

function make(tag, attrs = {}, ...children) {
  const el = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  el.append(...children);
  return el;
}

/** Hatching for a stated absence, dots for a value that answers another question. */
function patterns() {
  const box = { width: 4, height: 4, patternUnits: "userSpaceOnUse" };
  return make(
    "defs",
    {},
    make("pattern", { id: "unknown", ...box, patternTransform: "rotate(45)" }, make("rect", { width: 1.4, height: 4, class: "mark" })),
    make("pattern", { id: "aside", ...box }, make("circle", { cx: 2, cy: 2, r: 0.9, class: "mark" })),
  );
}

export function square() {
  const parts = Object.fromEntries(PARTS.map((key) => [key, make("rect", { class: "part" })]));
  const frame = make("rect", { class: "frame" });
  const el = make("g", { class: "square" }, frame, ...Object.values(parts));
  return { el, frame, parts };
}

/** Set the parts of a square of the given width and height in pixels. */
export function fill({ frame, parts }, house, view, width, height) {
  frame.style.width = `${width}px`;
  frame.style.height = `${height}px`;
  const shown = new Map(partsOf(house, view).map((part) => [part.key, part]));
  const gap = view.asked.length === 1 ? 0 : Math.max(0.5, width * 0.03);
  for (const [key, rect] of Object.entries(parts)) {
    const part = shown.get(key);
    const top = part ? part.from + part.height : 0;
    if (part) {
      rect.style.fill = part.fill;
      rect.style.x = `${part.x * width + gap / 2}px`;
      rect.style.width = `${part.w * width - gap}px`;
    }
    rect.style.y = `${height - top * height}px`;
    // A share too small to see still leaves a line, because it is not nothing.
    rect.style.height = `${part && part.height ? Math.max(part.height * height, 1) : 0}px`;
  }
}

export function createFigure(svg, houses) {
  const squares = new Map(houses.map((house) => [house.id, square()]));
  const ring = make("rect", { class: "ring" });
  svg.replaceChildren(patterns(), ...[...squares.values()].map(({ el }) => el), ring);
  let plan = null;
  let visible = [];

  function draw(shown, columns, view, selected) {
    const width = svg.parentElement.clientWidth;
    const narrow = width < 560;
    const height = narrow ? 330 : Math.max(380, Math.min(innerHeight - 384, 620));
    svg.setAttribute("width", width);
    visible = shown;
    plan = layout(shown, columns, width, height - 3, narrow ? 34 : 56);
    // The figure begins with its tallest column. Room above it would only push the figure down.
    const spare = Math.min(...[...plan.places.values()].map((place) => place.y)) - 3;
    for (const place of plan.places.values()) place.y -= spare;
    svg.setAttribute("height", height - spare);
    for (const house of houses) {
      const part = squares.get(house.id);
      const place = plan.places.get(house.id);
      part.el.classList.toggle("away", !place);
      if (!place) continue;
      part.el.style.transform = `translate(${place.x}px, ${place.y}px)`;
      fill(part, house, view, plan.size, plan.size);
    }
    select(selected);
    return plan;
  }

  function select(id) {
    const place = plan.places.get(id);
    ring.classList.toggle("away", !place);
    if (!place) return;
    ring.style.transform = `translate(${place.x - 2}px, ${place.y - 2}px)`;
    ring.style.width = ring.style.height = `${plan.size + 4}px`;
  }

  /** The house under a point, or the nearest within a few pixels, for a finger. */
  function at(x, y, reach) {
    let best = null;
    let least = reach;
    for (const house of visible) {
      const place = plan.places.get(house.id);
      const dx = Math.max(place.x - x, 0, x - place.x - plan.size);
      const dy = Math.max(place.y - y, 0, y - place.y - plan.size);
      const distance = Math.hypot(dx, dy);
      if (distance <= least) [best, least] = [house, distance - 0.001];
    }
    return best;
  }

  /** The next house in the direction of an arrow key. */
  function next(id, dx, dy) {
    const from = plan.places.get(id);
    if (!from) return visible[0];
    let best = null;
    let least = Infinity;
    for (const house of visible) {
      const place = plan.places.get(house.id);
      const along = (place.x - from.x) * dx + (place.y - from.y) * dy;
      const across = Math.abs((place.x - from.x) * dy) + Math.abs((place.y - from.y) * dx);
      if (along > 1 && along + 3 * across < least) [best, least] = [house, along + 3 * across];
    }
    return best;
  }

  return { draw, select, at, next, place: (id) => ({ ...plan.places.get(id), size: plan.size }) };
}
