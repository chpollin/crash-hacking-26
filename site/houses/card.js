/** One typical object of a house. Its four lines are what the figure can be asked about. */
import { h, icon, safeUrl } from "../shared/dom.js";
import { ASKS, QUESTIONS, share } from "./model.js";

const LONG = 70;
export const cut = (text) => (text.length > LONG ? `${text.slice(0, LONG - 1)}…` : text);
export const recordUrl = (id) => `https://kulturpool.at/objekte/${encodeURIComponent(id)}`;

/** The name of a licence is read from its address, as in the workspace. */
function licence(url) {
  if (url.includes("/zero/")) return "CC0";
  if (url.includes("/mark/")) return "Public Domain Mark";
  return `CC ${url.split("/licenses/")[1].split("/")[0].toUpperCase()}`;
}

function picture(t, name, { title, image }) {
  const url = image && safeUrl(image.url);
  const none = (text) => h("div", { class: "no-image" }, icon("image", 24), h("span", { text }));
  if (!url) return h("figure", {}, none(t.noImage));
  // An image that does not come takes its credit with it.
  // Only CC BY asks for the credit in its wording. A place in it would read as the place of the object.
  const credit = image.rights.includes("/by") ? image.credit : name;
  const img = h("img", { src: url, alt: title, decoding: "async", onerror: (event) => event.currentTarget.closest("figure").replaceChildren(none(t.brokenImage)) });
  return h("figure", {}, img, h("figcaption", {}, `${t.image}${credit}, `, h("a", { href: safeUrl(image.rights), target: "_blank", rel: "noopener", text: licence(image.rights) })));
}

function line(t, key, value, asked, choose) {
  return h(
    "li",
    {},
    h(
      "button",
      { type: "button", "data-key": key, "aria-pressed": String(key === asked), onclick: () => choose(key) },
      h("span", { class: "label", text: t.names[key] }),
      h("span", { class: value === null ? "value missing" : "value", text: value ?? t.missing }),
    ),
  );
}

/** The card: picture, title and one line per question. The last line asks for place and time at once. */
export function card(t, house, asked, choose) {
  const object = house.typical;
  const [, , where, when] = object.values;
  // Quotation marks say that a value is the wording of the catalogue.
  const quoted = (value) => value && t.quote[0] + cut(value) + t.quote[1];
  return [
    picture(t, house.name, object),
    h("h3", {}, h("a", { href: recordUrl(object.id), target: "_blank", rel: "noopener", text: cut(object.title) })),
    h("p", { class: "hint", text: t.lines }),
    h("ul", { class: "lines" }, [...QUESTIONS.map((key, i) => line(t, key, quoted(object.values[i]), asked, choose)), line(t, "where-when", where && when && t.bothThere, asked, choose)]),
  ];
}

/** How many objects of the house have what the chosen line asks for. */
export function sentence(t, percent, house, asked) {
  const part = share(house, ASKS[asked]);
  return t.here(part ? percent(part) : null, t.phrase[asked]);
}

/**
 * The way into the space-time cube, offered where the reader asks for place and time together.
 * The cube holds only openly licensed objects and draws those with coordinates and a year, so an
 * empty cube is explained here and not found by a click.
 */
export function cubeLink(t, num, house, asked, inCube, openCube) {
  if (asked !== "where-when") return null;
  const why = !share(house, ASKS[asked]) ? t.needsBoth : !inCube ? t.noCube : !inCube.drawn ? t.emptyCube : null;
  if (why) return h("p", { class: "hint", text: why });
  const { href, open } = openCube(house.id);
  return h("a", { class: "to-cube", href, onclick: open, text: t.cube(num(inCube.drawn), inCube.drawn === 1) });
}
