/** Four questions to every house, one at a time or together. */
import { h, replaceKeepingFocus } from "../shared/dom.js";
import { createFigure } from "./figure.js";
import { CHECKS, QUESTIONS, columnsOf, joint, objectShares, ordered, share, solid, sumOf, together } from "./model.js";
import { renderPanel } from "./panel.js";
import { STRINGS } from "./strings.js";

const $ = (id) => document.getElementById(id);
/** A house whose four columns differ, so its large square explains the small ones. */
const FIRST = "wien-museum";

const query = new URLSearchParams(location.search);
const lang = query.get("lang") === "de" ? "de" : "en";
const t = STRINGS[lang];
const num = (n) => n.toLocaleString(t.locale);
const percent = (part) => {
  if (part > 0 && part < 0.01) return "<\u202f1\u202f%";
  return part < 1 && part > 0.99 ? ">\u202f99\u202f%" : `${Math.round(part * 100)}\u202f%`;
};

let page = null;
let forms = {};
let figure = null;
let all = null;
let state = { asked: [], check: "there", kind: "", house: FIRST };

const view = () => {
  const { asked, check } = state;
  if (asked.length !== 1) return { asked, check: null };
  return { asked, check: checksOf(asked[0]).includes(check) ? check : "there" };
};
const shown = () => page.houses.filter((house) => !state.kind || house.kind === state.kind);
/** The checks of a question. No rule decides what a type word means, so What has no check of meaning. */
const checksOf = (i) => CHECKS.filter((check) => check !== "meaning" || all.answers[QUESTIONS[i]].meanings);
const houseNow = () => page.houses.find((house) => house.id === state.house) ?? all;

function readState() {
  const asked = (query.get("ask") ?? "").split(",").map((key) => QUESTIONS.indexOf(key)).filter((i) => i >= 0);
  const wanted = query.get("house");
  state = {
    asked: [...new Set(asked)].sort(),
    check: CHECKS.includes(query.get("check")) ? query.get("check") : "there",
    kind: page.kinds.some((kind) => kind.key === query.get("show")) ? query.get("show") : "",
    house: wanted === "all" || page.houses.some((house) => house.id === wanted) ? wanted : FIRST,
  };
}

function writeState() {
  const next = new URLSearchParams();
  if (lang === "de") next.set("lang", "de");
  if (state.asked.length) next.set("ask", state.asked.map((i) => QUESTIONS[i]).join(","));
  if (state.asked.length === 1 && view().check !== "there") next.set("check", view().check);
  if (state.kind) next.set("show", state.kind);
  if (state.house !== FIRST) next.set("house", state.house);
  const address = () => (next.size ? `?${next}`.replaceAll("%2C", ",") : location.pathname);
  history.replaceState(null, "", address());
  if (t.other[1] === "de") next.set("lang", "de");
  else next.delete("lang");
  $("lang").href = address();
}

function toggle(i) {
  const asked = state.asked.includes(i) ? state.asked.filter((other) => other !== i) : [...state.asked, i].sort();
  change({ asked });
}

function renderControls(houses) {
  const total = sumOf(houses.map((house) => house.n));
  replaceKeepingFocus(
    $("key"),
    QUESTIONS.map((key, i) => {
      const dot = h("span", { class: "swatch" });
      dot.style.background = solid(i);
      const part = sumOf(houses.map((house) => joint(house, [i]))) / total;
      return h(
        "li",
        {},
        h("button", { type: "button", "data-key": key, "aria-pressed": String(state.asked.includes(i)), onclick: () => toggle(i) }, dot, h("span", { text: t.names[i] }), h("span", { class: "n", text: percent(part) })),
      );
    }),
  );
  const one = state.asked.length === 1;
  $("checks").hidden = !one;
  replaceKeepingFocus(
    $("checks"),
    one ? checksOf(state.asked[0]).map((key) => h("li", {}, h("button", { type: "button", "data-key": key, "aria-pressed": String(view().check === key), onclick: () => change({ check: key }), text: t.checks[key] }))) : [],
  );
}

/** The heading says the result of the view, the line below how to read the figure. */
function wording(columns, members, sum) {
  const { asked, check } = view();
  const most = members.reduce((best, list, c) => (list.length > members[best].length ? c : best), 0);
  const part = t.part(num(members[most].length), num(sumOf(members.map((list) => list.length))));
  if (!asked.length) return [t.question.open(part, most), t.hint.open];
  if (!check) {
    const names = asked.map((i) => t.names[i]);
    const list = names.slice(0, -1).join(", ") + t.and + names.at(-1);
    return [t.question.joint(list, percent(share(sum, asked))), t.hint[asked.length === 2 ? "joint" : "joints"]];
  }
  const key = QUESTIONS[asked[0]];
  const name = t.names[asked[0]];
  const answer = sum.answers[key];
  const of = (n) => percent(n / answer.states[0]);
  if (check === "there") return [t.question.there(name, percent(share(sum, asked))), t.hint.there];
  if (check === "form") return [t.question.form(name, part, most ? columnName(columns.keys[most]) : null), t.hint.form];
  if (check === "link") return [t.question.link(name, of(answer.linked)), t.hint.link];
  const open = answer.meanings[2] / answer.states[0];
  return [t.question.meaning(name, open > 0.99 && open < 1 ? null : percent(open)), t.hint.meaning[key]];
}

/** Name of a column by its key, such as "steps.3", "form.0" or "none". */
function columnName(key) {
  const [group, at] = key.split(".");
  if (group === "none") return t.columns.none;
  return group === "form" ? forms[QUESTIONS[state.asked[0]]][at] : t.columns[group][at];
}

function renderFigure() {
  const houses = shown();
  const sum = together(houses);
  const count = forms[QUESTIONS[state.asked[0] ?? 0]].length;
  const columns = columnsOf(view(), count);
  const { members, widths, between } = figure.draw(ordered(houses, view()), columns, view(), state.house);
  const [question, hint] = wording(columns, members, sum);
  $("question").textContent = question;
  $("hint").textContent = hint;
  const shares = objectShares(sum, view(), count);
  const narrow = innerWidth < 640;
  const list = $("columns");
  list.style.gridTemplateColumns = widths.map((width) => `${width}px`).join(" ");
  list.style.columnGap = `${between}px`;
  list.replaceChildren(
    ...columns.keys.map((key, c) => {
      // Only the steps of a share need the word alone. The columns of linking say it all.
      const part = shares ? `${percent(shares[c])} ${narrow ? t.objectsShort : t.ofAll}` : key.startsWith("steps") && (narrow ? t.objectsShort : t.ofObjects);
      return h("li", {}, h("span", { class: "label", text: columnName(key) }), h("span", { class: "count n", "data-unit": narrow ? null : t.unit(members[c].length), text: num(members[c].length) }), part ? h("span", { class: "n of", text: part }) : null);
    }),
  );
}

function renderHouse() {
  const house = houseNow();
  $("house").value = house.id || "all";
  $("figure").setAttribute("aria-label", house.name ?? t.together);
  renderPanel($("panel"), { t, num, percent, house, view: view(), forms });
}

function change(next) {
  const other = Object.keys(next).some((key) => key !== "house");
  state = { ...state, ...next };
  $("tip").hidden = true;
  writeState();
  if (other) {
    renderControls(shown());
    renderFigure();
  } else figure.select(state.house);
  renderHouse();
}

function tipFor(house) {
  const { asked, check } = view();
  if (!asked.length) return house.name;
  const answer = house.answers[QUESTIONS[asked[0]]];
  if (check === "link") return `${house.name}, ${percent(answer.linked / house.n)}`;
  return `${house.name}, ${percent(share(house, asked))}`;
}

function showTip(event) {
  const svg = $("figure");
  const box = svg.getBoundingClientRect();
  const house = figure.at(event.clientX - box.left, event.clientY - box.top, event.pointerType === "touch" ? 12 : 3);
  const tip = $("tip");
  svg.style.cursor = house ? "pointer" : "default";
  tip.hidden = !house;
  if (!house) return null;
  tip.textContent = tipFor(house);
  const place = figure.place(house.id);
  const left = box.left + place.x + place.size / 2 - tip.offsetWidth / 2;
  tip.style.left = `${Math.max(4, Math.min(left, innerWidth - tip.offsetWidth - 4))}px`;
  tip.style.top = `${Math.max(4, box.top + place.y - tip.offsetHeight - 6)}px`;
  return house;
}

function wire() {
  const svg = $("figure");
  svg.addEventListener("pointermove", showTip);
  svg.addEventListener("pointerleave", (event) => event.pointerType !== "touch" && ($("tip").hidden = true));
  svg.addEventListener("click", (event) => {
    const house = showTip(event);
    if (!house) return;
    change({ house: house.id });
    showTip(event);
  });
  svg.addEventListener("keydown", (event) => {
    const step = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    if (!step) return;
    event.preventDefault();
    const house = figure.next(state.house, ...step);
    if (house) change({ house: house.id });
  });
  addEventListener("keydown", (event) => event.key === "Escape" && ($("tip").hidden = true));
  addEventListener("scroll", () => ($("tip").hidden = true), { passive: true });
  $("house").addEventListener("change", (event) => change({ house: event.target.value }));
  $("kind").addEventListener("change", (event) => change({ kind: event.target.value }));
  let width = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === width) return;
    width = innerWidth;
    renderFigure();
    renderHouse();
  });
}

function label() {
  document.documentElement.lang = lang;
  $("kind-label").textContent = t.kind;
  $("house-label").textContent = t.house;
  $("lang").textContent = t.other[0];
  $("lang").lang = $("lang").hreflang = t.other[1];
}

/** Every object counts once per question. Stop when the parts do not add up. */
function verify(houses) {
  for (const house of houses) {
    const sums = [sumOf(house.combos), ...QUESTIONS.map((key) => sumOf(house.answers[key].states))];
    const parts = QUESTIONS.map((key, i) => [sumOf(house.answers[key].forms), joint(house, [i])]);
    if (sums.some((sum) => sum !== house.n) || parts.some(([a, b]) => a !== b)) throw new Error(`The counts of ${house.full} do not add up`);
  }
}

async function start() {
  label();
  try {
    const response = await fetch("data.json");
    if (!response.ok) throw new Error(String(response.status));
    page = await response.json();
  } catch {
    $("question").textContent = t.failed;
    return;
  }
  verify(page.houses);
  forms = Object.fromEntries(QUESTIONS.map((key) => [key, page.forms[key].map((form) => form[lang])]));
  all = together(page.houses, page.ranges);
  document.title = $("title").textContent = t.title(num(page.houses.length));
  $("kind").replaceChildren(h("option", { value: "", text: t.everyKind }), ...page.kinds.map((kind) => h("option", { value: kind.key, text: kind[lang] })));
  const byName = page.houses.toSorted((a, b) => a.name.localeCompare(b.name, "de"));
  $("house").replaceChildren(h("option", { value: "all", text: t.together }), ...byName.map((house) => h("option", { value: house.id, text: house.name })));
  $("source").replaceChildren(t.source, " ", h("a", { href: "houses.csv", download: "", text: t.table }));
  readState();
  $("kind").value = state.kind;
  figure = createFigure($("figure"), page.houses);
  await document.fonts.ready;
  writeState();
  wire();
  renderControls(shown());
  renderFigure();
  renderHouse();
  // The squares move only from the second picture on.
  requestAnimationFrame(() => (document.body.dataset.ready = ""));
}

start();
