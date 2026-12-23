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

function line(t, key, value, state, asked, choose, result, silent) {
  return h(
    "li",
    {},
    h(
      "button",
      { type: "button", "data-key": key, "aria-pressed": String(key === asked), onclick: () => choose(key) },
      h("span", { class: "label", text: t.names[key] }),
      h("span", { class: `value ${state}`, text: value }),
      result && h("span", { class: result.made ? "result made" : "result" }, h("span", { class: "visually-hidden", text: `${t.becomes} ` }), h("span", { text: result.text })),
      silent && h("span", { class: "silent", text: silent }),
    ),
  );
}

/**
 * The card: picture, title and one line per question. A last line says whether the space-time cube
 * shows the object. `inCube` is a key of `cubeLine` for an object with place and time, null while unknown.
 */
export function card(t, house, { asked, check }, choose, results, inCube) {
  const object = house.typical;
  const [, , where, when] = object.values;
  // Quotation marks say that a value is the wording of the catalogue.
  const quoted = (value, key) => (value === null ? t.missing[key] : t.quote[0] + cut(value) + t.quote[1]);
  const forCube = where && when ? inCube : where ? "time" : when ? "place" : "none";
  // A missing place or time is said above already. The line then stays only while its question is open.
  const cube = ((where && when) || asked === "where-when") && line(t, "where-when", t.cubeLine[forCube] ?? "…", forCube === "shown" ? "" : "missing", asked, choose);
  const silent = (key) => key === asked && check === "meaning" && object.open.includes(key) && t.silent[key];
  return [
    picture(t, house.name, object),
    h("h3", {}, h("a", { href: recordUrl(object.id), target: "_blank", rel: "noopener", text: cut(object.title) })),
    h("ul", { class: "lines" }, [...QUESTIONS.map((key, i) => line(t, key, quoted(object.values[i], key), object.values[i] === null ? "missing" : "", asked, choose, results[i], silent(key))), cube].filter(Boolean)),
  ];
}

/** Why the space-time cube shows nothing of a house, or null. It draws openly licensed objects with coordinates and a year. */
export function whyNoCube(t, house, asked, inCube) {
  if (!share(house, ASKS[asked])) return t.needsBoth;
  if (!inCube) return t.noCube;
  return inCube.drawn ? null : t.emptyCube;
}

/** The way into the cube, offered where the reader asks for place and time and the cube has something to show. */
export function cubeLink(t, num, house, asked, inCube, openCube) {
  if (asked !== "where-when" || whyNoCube(t, house, asked, inCube)) return null;
  const { href, open } = openCube(house.id);
  return h("a", { class: "to-cube", href, onclick: open, text: t.cube(num(inCube.drawn), inCube.drawn === 1) });
}
