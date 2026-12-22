/** One house in detail. Its large square is the same figure as the small one, with words. */
import { h } from "../shared/dom.js";
import { fill, square } from "./figure.js";
import { FILLED, QUESTIONS, pale, ramp, share, solid } from "./model.js";

const NS = "http://www.w3.org/2000/svg";
const LONG = 60;
const EMPTY = "color-mix(in oklab, var(--ink) 8%, var(--ground))";
const cut = (text) => (text.length > LONG ? `${text.slice(0, LONG - 1)}…` : text);

function large(house, view, width, height) {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("width", width);
  svg.setAttribute("height", height);
  svg.setAttribute("aria-hidden", "true");
  const one = square();
  svg.append(one.el);
  fill(one, house, view, width, height);
  return svg;
}

/** A value as it stands in the catalogue, linked to its record in Kulturpool. */
function quote(t, example) {
  const [, value, title, id] = example;
  const href = `https://kulturpool.at/objekte/${encodeURIComponent(id)}`;
  return h("a", { class: "quote", href, target: "_blank", rel: "noopener", title, text: t.quote[0] + cut(value) + t.quote[1] });
}

function swatch(color) {
  const dot = h("span", { class: `swatch ${color.startsWith("url") ? color.slice(5, -1) : ""}` });
  if (!color.startsWith("url")) dot.style.background = color;
  return dot;
}

/** The parts of the square from top to bottom, each with its word, share and an example. */
function legend(t, percent, house, rows) {
  return h(
    "ul",
    { class: "legend" },
    rows.map(([color, label, n, example]) =>
      h(
        "li",
        { class: n ? null : "zero" },
        swatch(color),
        h("span", { class: "label", text: label }),
        h("span", { class: "n", text: percent(n / house.n) }),
        // An explanation stands beside every part, an example only where the house has one.
        typeof example === "string" ? h("span", { class: "why", text: example }) : example && n ? quote(t, example) : null,
      ),
    ),
  );
}

function rowsOf(t, house, { asked, check }, forms) {
  const i = asked[0];
  const key = QUESTIONS[i];
  const answer = house.answers[key];
  const [filled, unknown, aside, empty] = answer.states;
  const rest = [
    [EMPTY, t.states[3], empty],
    ...(aside ? [["url(#aside)", t.aside[key], aside]] : []),
    ...(unknown ? [["url(#unknown)", t.states[1], unknown]] : []),
  ];
  const without = [[EMPTY, t.columns.none, house.n - filled]];
  if (check === "form") return [...without, ...forms[key].map((form, k) => [ramp(i, 5)[k], form, answer.forms[k], answer.examples[k]]).reverse()];
  if (check === "meaning") return [...without, ...(answer.meanings ?? []).map((n, k) => [ramp(i, 3)[k], t.meanings[k], n, t.explain[key][k]]).reverse()];
  if (check === "link") return [...without, [pale(i), t.link[1], filled - answer.linked], [ramp(i, 3)[0], t.link[0], answer.linked]];
  return [...rest, [solid(i), t.states[0], filled, answer.examples[largest(answer.forms)]]];
}

const largest = (counts) => counts.indexOf(Math.max(...counts));

/** Ranges as strokes from the first to the last year on one time axis. */
function strokes(t, num, ranges) {
  const first = Math.floor(Math.min(...ranges.map((range) => range[0])) / 50) * 50;
  const last = Math.ceil(Math.max(...ranges.map((range) => range[1])) / 50) * 50;
  const at = (year) => `${((year - first) / (last - first)) * 100}%`;
  return h(
    "div",
    { class: "strokes" },
    h("p", { class: "sub", text: t.ranges }),
    h("p", { class: "axis", "aria-hidden": "true" }, h("span", { text: String(first) }), h("span", { text: String(last) })),
    h(
      "ul",
      {},
      ranges.map(([begin, end, n]) => {
        const line = h("span", { class: "line" });
        line.style.insetInlineStart = at(begin);
        line.style.inlineSize = `calc(${at(end)} - ${at(begin)})`;
        return h("li", {}, h("span", { text: `${begin}–${end}` }), h("span", { class: "track" }, line), h("span", { class: "n", text: num(n) }));
      }),
    ),
  );
}

function frequent(t, num, house, top) {
  return h(
    "div",
    { class: "strokes" },
    h("p", { class: "sub", text: t.top }),
    h(
      "ul",
      { class: "bars" },
      top.map(([value, n]) => {
        const line = h("span", { class: "line" });
        line.style.inlineSize = `${(n / house.n) * 100}%`;
        return h("li", {}, h("span", { class: "value", text: cut(value), title: value }), h("span", { class: "n", text: num(n) }), h("span", { class: "track" }, line));
      }),
    ),
  );
}

/**
 * The way into the space-time cube. It holds only the openly licensed objects of a house and
 * draws those with coordinates and a year. An empty cube is said here and not found by a click.
 */
function cubeLink(t, num, house, inCube, openCube) {
  if (!house.id) return null;
  if (!inCube) return h("p", { class: "hint", text: t.noCube });
  if (inCube.drawn === 0) return h("p", { class: "hint", text: t.emptyCube });
  const { href, open } = openCube(house.id);
  return h("a", { class: "to-cube", href, onclick: open, text: inCube.drawn ? t.cube(num(inCube.drawn)) : t.cubeOpen });
}

export function renderPanel(container, { t, num, percent, house, view, forms, inCube, openCube }) {
  const { asked, check } = view;
  const width = Math.min(container.clientWidth, 320);
  const count = h("p", { class: "hint", text: t.objects(num(house.n)) + (house.companions ? t.companions(house.companions) : "") });
  const way = cubeLink(t, num, house, inCube, openCube);
  if (asked.length !== 1) {
    const shown = asked.length ? asked : [0, 1, 2, 3];
    const both = asked.length > 1 ? h("p", { class: "both" }, h("span", { class: "n", text: percent(share(house, asked)) }), ` ${t.jointly[asked.length === 2 ? 0 : 1]}`) : null;
    const columns = shown.map((i) => {
      const answer = house.answers[QUESTIONS[i]];
      const example = answer.examples[largest(answer.forms)];
      return h("li", {}, h("span", { class: "label", text: t.names[i] }), h("span", { class: "n", text: percent(share(house, [i])) }), example ? quote(t, example) : null);
    });
    const list = h("ul", { class: "under" }, columns);
    list.style.gridTemplateColumns = `repeat(${shown.length}, minmax(0, 1fr))`;
    const box = h("div", { class: "wide" }, large(house, view, width, 150), list);
    box.style.inlineSize = `${width}px`;
    container.replaceChildren(...[count, both, box, way].filter(Boolean));
    return;
  }
  const key = QUESTIONS[asked[0]];
  const answer = house.answers[key];
  const parts = [count];
  parts.push(h("div", { class: "beside" }, large(house, view, 96, 190), legend(t, percent, house, rowsOf(t, house, view, forms))));
  if (answer.fields.length) parts.push(h("p", { class: "hint", text: t.field(answer.fields.map(([name, n]) => `${name} (${percent(n / house.n)})`).join(", ")) }));
  if (check === "form" && answer.ranges?.length) parts.push(strokes(t, num, answer.ranges));
  else if (answer.states[FILLED] && answer.top.length) parts.push(frequent(t, num, house, answer.top));
  if (way) parts.push(way);
  container.replaceChildren(...parts);
}
