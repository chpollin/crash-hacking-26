/** The second level: how one house writes its answers, what they mean and whether they are linked. */
import { h } from "../shared/dom.js";
import { cut, recordUrl } from "./card.js";
import { statesOf } from "./becomes.js";
import { FILLED, NO_FIELD, QUESTIONS } from "./model.js";

/** A value as it stands in the catalogue, linked to its record in Kulturpool. */
function quote(t, [, value, title, id]) {
  return h("a", { class: "quote", href: recordUrl(id), target: "_blank", rel: "noopener", title, text: t.quote[0] + cut(value) + t.quote[1] });
}

function bar(begin, size) {
  const line = h("span", { class: "line" });
  line.style.insetInlineStart = begin;
  line.style.inlineSize = size;
  return h("span", { class: "track", "aria-hidden": "true" }, line);
}

/** One row per answer with its share of the objects and, where there is one, an example. */
function shares(t, percent, house, rows) {
  return h(
    "ul",
    { class: "rows" },
    rows.map(([label, n, example, hollow]) =>
      h(
        "li",
        { class: hollow ? "hollow" : "" },
        h("span", { class: "label", text: label }),
        h("span", { class: "n", text: percent(n / house.n) }),
        n > 0 && bar("0%", `${(n / house.n) * 100}%`),
        example && n > 0 && quote(t, example),
      ),
    ),
  );
}

/** Ranges as strokes from the first to the last year on one time axis. */
function strokes(t, num, ranges) {
  const first = Math.floor(Math.min(...ranges.map((range) => range[0])) / 50) * 50;
  const last = Math.ceil(Math.max(...ranges.map((range) => range[1])) / 50) * 50;
  const at = (year) => ((year - first) / (last - first)) * 100;
  return h(
    "section",
    {},
    h("h4", { text: t.ranges }),
    h("p", { class: "axis", "aria-hidden": "true" }, h("span", { text: String(first) }), h("span", { text: String(last) })),
    h("ul", { class: "rows" }, ranges.map(([begin, end, n]) => h("li", {}, h("span", { text: `${begin}–${end}` }), h("span", { class: "n", text: num(n) }), bar(`${at(begin)}%`, `${at(end) - at(begin)}%`)))),
  );
}

export function details(t, { num, percent }, house, { asked, check }, forms, row) {
  if (check === "there") return [];
  const key = QUESTIONS[asked[0]];
  if (check === "becomes") return [row && shares(t, percent, { n: row.count }, statesOf(t, row, key).map(({ label, n, made }) => [label, n, null, !made]))];
  const answer = house.answers[key];
  // Hollow like the square of a house without an answer.
  const without = [t.none[key], house.n - answer.states[FILLED], null, true];
  if (check === "link") return [shares(t, percent, house, [[t.link[0], answer.linked], [t.link[1], answer.states[FILLED] - answer.linked], without].filter(([, n]) => n))];
  if (check === "meaning") {
    const fields = answer.fields.map(([name, n]) => `${name} (${percent(n / house.n)})`).join(", ");
    return [shares(t, percent, house, [...answer.meanings.map((n, k) => [t.columns.meaning[k], n]).slice(NO_FIELD.has(key) ? 1 : 0), without].filter(([, n]) => n)), fields && h("p", { class: "hint", text: t.field(fields) })];
  }
  return [
    shares(t, percent, house, [...forms[key].map((form, k) => [form, answer.forms[k], answer.examples[k]]), without].filter(([, n]) => n)),
    answer.ranges?.length ? strokes(t, num, answer.ranges) : answer.top.length > 0 && h("section", {}, h("h4", { text: t.top }), shares(t, percent, house, answer.top)),
  ];
}
