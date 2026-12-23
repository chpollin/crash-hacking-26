/** Draws each house as one square. A square keeps its element, so it can be followed as it moves. */
import { layout } from "./model.js";

/** Room below the squares for the name of the chosen house. */
const FOOT = 26;
const NS = "http://www.w3.org/2000/svg";
function make(tag, attrs = {}, ...children) {
  const el = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  el.append(...children);
  return el;
}

export function createFigure(svg, houses) {
  const squares = new Map(houses.map((house) => [house.id, make("rect", { class: "square" })]));
  const ring = make("rect", { class: "ring" });
  // The name stands below the squares and a line leads to it, so it covers no other house.
  const leader = make("rect", { class: "leader", width: 2 });
  const label = make("text", { class: "chosen", "aria-hidden": "true" });
  const names = new Map(houses.map((house) => [house.id, house.name]));
  svg.replaceChildren(...squares.values(), leader, ring, label);
  let plan = null;
  let ground = 0;
  let visible = [];

  /**
   * The first column holds the houses that have nothing to show, so their squares stay hollow.
   * `graded` darkens the others from column to column, where the columns are steps and not kinds.
   */
  function draw(shown, columns, selected, graded) {
    const width = svg.getBoundingClientRect().width;
    const narrow = width < 560;
    const height = narrow ? 260 : Math.max(240, Math.min(innerHeight - 400, 520));
    svg.setAttribute("width", width);
    visible = shown;
    plan = layout(shown, columns, width, height - 3, narrow ? 22 : 30);
    // The figure begins with its tallest column. Room above it would only push the figure down.
    const spare = Math.min(...[...plan.places.values()].map((place) => place.y)) - 3;
    for (const place of plan.places.values()) place.y -= spare;
    ground = height - spare - 3;
    svg.setAttribute("height", ground + FOOT);
    for (const house of houses) {
      const square = squares.get(house.id);
      const place = plan.places.get(house.id);
      square.classList.toggle("away", !place);
      if (!place) continue;
      square.classList.toggle("hollow", columns.at(house) === 0);
      square.dataset.step = graded ? columns.at(house) : "";
      square.style.transform = `translate(${place.x}px, ${place.y}px)`;
      square.style.width = square.style.height = `${plan.size}px`;
    }
    select(selected);
    return plan;
  }

  function select(id) {
    const place = plan.places.get(id);
    for (const mark of [ring, leader, label]) mark.classList.toggle("away", !place);
    if (!place) return;
    ring.style.transform = `translate(${place.x - 2}px, ${place.y - 2}px)`;
    ring.style.width = ring.style.height = `${plan.size + 4}px`;
    const below = place.y + plan.size + 2;
    leader.style.transform = `translate(${place.x + plan.size / 2 - 1}px, ${below}px)`;
    leader.style.height = `${ground + 8 - below}px`;
    const width = Number(svg.getAttribute("width"));
    const name = names.get(id);
    label.textContent = name;
    for (let end = name.length; label.getComputedTextLength() > width && end > 1; ) label.textContent = `${name.slice(0, (end -= 1)).trimEnd()}…`;
    label.style.transform = `translate(${Math.max(0, Math.min(place.x, width - label.getComputedTextLength()))}px, ${ground + 22}px)`;
  }

  /** Mark the square under the pointer, so it answers before it is clicked. */
  function point(id) {
    for (const [name, square] of squares) square.classList.toggle("pointed", name === id);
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

  return { draw, select, point, at, next, place: (id) => ({ ...plan.places.get(id), size: plan.size }) };
}
