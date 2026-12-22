/** What a catalogue says of one object, and in how many houses it is the same. */
import { h, replaceKeepingFocus } from "../shared/dom.js";
import { card, cubeLink, sentence } from "./card.js";
import { details } from "./details.js";
import { createFigure } from "./figure.js";
import { ASKS, CHECKS, QUESTIONS, columnsOf, joint, ordered, share, sumOf } from "./model.js";
import { STRINGS } from "./strings.js";

/** The first picture: an object with an image, a maker and a year, and without a place. */
const FIRST = { house: "albertina", asked: "where" };

let loaded = null;

/** The counts of all houses, loaded once per visit. A failed load is tried again on the next call. */
export async function loadHouses() {
  if (loaded) return loaded;
  const response = await fetch(new URL("data.json", import.meta.url));
  if (!response.ok) throw new Error(String(response.status));
  const page = await response.json();
  verify(page.houses);
  loaded = page;
  return page;
}

function skeleton(t) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [name, value] of Object.entries({ id: "figure", role: "application", tabindex: "0", "aria-describedby": "hint" })) svg.setAttribute(name, value);
  return [
    h("h1", { class: "visually-hidden", id: "title" }),
    h(
      "section",
      { class: "object", "aria-labelledby": "house-label" },
      h("label", { for: "house", id: "house-label", text: t.house }),
      h("select", { id: "house" }),
      h("div", { id: "card" }),
      h("div", { class: "said", "aria-live": "polite" }, h("p", { id: "sentence" }), h("div", { id: "way" })),
    ),
    h(
      "section",
      { class: "overview", "aria-labelledby": "question" },
      h("h2", { id: "question", "aria-live": "polite" }),
      h("p", { class: "hint", id: "hint" }),
      svg,
      h("ol", { class: "columns", id: "columns" }),
      h("p", { class: "hint", id: "counted" }),
      h("label", { id: "check-label" }, t.compare, h("select", { id: "check" })),
      h("div", { id: "details", "aria-live": "polite" }),
    ),
    h("footer", {}, h("p", { id: "source" }), h("a", { id: "lang", lang: t.other[1], hreflang: t.other[1], text: t.other[0] })),
    h("div", { class: "house-tip", id: "tip", role: "status", hidden: true }),
  ];
}

/**
 * Mount the view. `address` holds the raw values of the URL, `setAddress` receives them after
 * each change and `languageLink` gives the way to the same picture in the other language. `cube`
 * holds the houses with openly licensed objects and how many of these the space-time cube draws,
 * `openCube` shows them.
 */
export async function renderHouses({ container, page, address, setAddress, languageLink, cube, openCube, signal }) {
  const { houses } = page;
  const lang = address.lang === "de" ? "de" : "en";
  const t = STRINGS[lang];
  const root = h("div", { class: "houses", lang }, skeleton(t));
  const $ = (id) => root.querySelector(`#${id}`);
  const num = (n) => n.toLocaleString(t.locale);
  const percent = (part) => {
    if (part > 0 && part < 0.01) return "<\u202f1\u202f%";
    return part < 1 && part > 0.99 ? ">\u202f99\u202f%" : `${Math.round(part * 100)}\u202f%`;
  };
  const forms = Object.fromEntries(QUESTIONS.map((key) => [key, page.forms[key].map((form) => form[lang])]));
  const figure = createFigure($("figure"), houses);
  let state = readState();

  const houseNow = () => houses.find((house) => house.id === state.house);
  /** The checks of a question. No rule decides what a type word means, so What has no check of meaning. */
  const checksOf = (asked) => (ASKS[asked].length > 1 ? ["there"] : CHECKS.filter((check) => check !== "meaning" || page.houses[0].answers[asked].meanings));
  const view = () => ({ asked: ASKS[state.asked], check: checksOf(state.asked).includes(state.check) ? state.check : "there" });

  /** An older address can ask for any mix of questions. Place with time stays, others give their first. */
  function askedIn(value) {
    const keys = (value ?? "").split("-").filter((key) => QUESTIONS.includes(key));
    return keys.includes("where") && keys.includes("when") ? "where-when" : (keys[0] ?? FIRST.asked);
  }

  function readState() {
    return {
      asked: askedIn(address.ask),
      check: CHECKS.includes(address.check) ? address.check : "there",
      house: houses.some((house) => house.id === address.house) ? address.house : FIRST.house,
    };
  }

  /** Only what differs from the first picture stands in the address. */
  function writeState() {
    const values = (language) => ({
      lang: language === "de" ? "de" : null,
      ask: state.asked === FIRST.asked ? null : state.asked,
      check: view().check === "there" ? null : view().check,
      house: state.house === FIRST.house ? null : state.house,
    });
    setAddress(values(lang));
    const { href, open } = languageLink(values(t.other[1]));
    $("lang").href = href;
    $("lang").onclick = open;
  }

  /** The heading says where most houses stand, the line below how to read the figure. */
  function wording(columns, members) {
    const { check } = view();
    const most = members.reduce((best, list, c) => (list.length > members[best].length ? c : best), 0);
    const part = t.part(num(members[most].length), num(houses.length));
    if (check === "there") return [t.question.there(part, most, t.phrase[state.asked]), t.hint.there(houseNow().name)];
    const hint = check === "meaning" ? t.hint.meaning[state.asked] : t.hint[check];
    if (!most) return [t.question.none(part, t.nouns[state.asked]), hint];
    if (check === "form") return [t.question.form(part, columnName(columns.keys[most])), hint];
    return [t.question[check](part, most - 1, t.nouns[state.asked]), hint];
  }

  /** Name of a column by its key, such as "steps.3", "form.0" or "none". */
  function columnName(key) {
    const [group, at] = key.split(".");
    if (group === "none") return t.columns.none;
    return group === "form" ? forms[state.asked][at] : t.columns[group][at];
  }

  /** What stands behind a column of meaning. The words alone were not understood. */
  function explained(key) {
    const [group, at] = key.split(".");
    return group === "meaning" && h("span", { class: "why", text: t.explain[state.asked][at] });
  }

  function renderFigure() {
    const columns = columnsOf(view(), page.forms[state.asked]?.length);
    const { members, between } = figure.draw(ordered(houses, view()), columns, state.house, view().check !== "form");
    const [question, hint] = wording(columns, members);
    $("question").textContent = question;
    $("hint").textContent = hint;
    $("counted").textContent = t.counted(num(houses.length), state.asked.startsWith("where"));
    root.style.setProperty("--asked", state.asked === "where-when" ? "color-mix(in oklab, var(--ask-where), var(--ask-when))" : `var(--ask-${state.asked})`);
    const list = $("columns");
    list.style.gridTemplateColumns = `repeat(${columns.keys.length}, minmax(0, 1fr))`;
    list.style.columnGap = `${between}px`;
    list.replaceChildren(...columns.keys.map((key, c) => h("li", {}, h("span", { class: "count n", text: num(members[c].length) }), h("span", { class: "unit", text: ` ${t.unit(members[c].length)}` }), h("span", { class: "label", text: columnName(key) }), explained(key))));
  }

  function renderHouse() {
    const house = houseNow();
    $("house").value = house.id;
    $("figure").setAttribute("aria-label", house.name);
    replaceKeepingFocus($("card"), card(t, house, state.asked, (asked) => change({ asked })));
    $("sentence").textContent = sentence(t, percent, house, state.asked);
    $("way").replaceChildren(...[cubeLink(t, num, house, state.asked, cube.get(house.id), openCube)].filter(Boolean));
    const { check } = view();
    $("check-label").hidden = checksOf(state.asked).length < 2;
    $("check").replaceChildren(...checksOf(state.asked).map((key) => h("option", { value: key, text: t.checks[key], selected: key === check })));
    const parts = details(t, { num, percent }, house, view(), forms).filter(Boolean);
    $("details").replaceChildren(...(parts.length ? [h("h3", { text: house.name }), ...parts, house.companions > 0 && h("p", { class: "hint", text: t.companions(house.companions) })].filter(Boolean) : []));
  }

  function change(next) {
    const other = Object.keys(next).some((key) => key !== "house");
    state = { ...state, ...next };
    $("tip").hidden = true;
    writeState();
    renderHouse();
    if (other) renderFigure();
    else {
      figure.select(state.house);
      if (view().check === "there") $("hint").textContent = t.hint.there(houseNow().name);
    }
  }

  function showTip(event) {
    const svg = $("figure");
    const box = svg.getBoundingClientRect();
    const house = figure.at(event.clientX - box.left, event.clientY - box.top, event.pointerType === "touch" ? 12 : 3);
    const tip = $("tip");
    svg.style.cursor = house ? "pointer" : "default";
    tip.hidden = !house;
    if (!house) return null;
    tip.textContent = `${house.name}, ${percent(share(house, view().asked))}`;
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
    addEventListener("keydown", (event) => event.key === "Escape" && ($("tip").hidden = true), { signal });
    // The page scrolls inside the workspace pane, whose scroll event does not bubble.
    addEventListener("scroll", () => ($("tip").hidden = true), { passive: true, capture: true, signal });
    for (const id of ["house", "check"]) $(id).addEventListener("change", (event) => change({ [id]: event.target.value }));
    let width = innerWidth;
    addEventListener("resize", () => {
      if (innerWidth === width) return;
      width = innerWidth;
      renderFigure();
    }, { signal });
  }

  container.replaceChildren(root);
  $("title").textContent = t.title(num(houses.length));
  const byName = houses.toSorted((a, b) => a.name.localeCompare(b.name, "de"));
  $("house").replaceChildren(...byName.map((house) => h("option", { value: house.id, text: house.name })));
  $("source").replaceChildren(t.source, " ", h("a", { href: new URL("houses.csv", import.meta.url).href, download: "", text: t.table }));
  await document.fonts.ready;
  if (signal.aborted) return;
  writeState();
  wire();
  renderHouse();
  renderFigure();
  // The squares move only from the second picture on.
  requestAnimationFrame(() => (root.dataset.ready = ""));
}

/** Every object counts once per question. Stop when the parts do not add up. */
function verify(houses) {
  for (const house of houses) {
    const sums = [sumOf(house.combos), ...QUESTIONS.map((key) => sumOf(house.answers[key].states))];
    const parts = QUESTIONS.map((key, i) => [sumOf(house.answers[key].forms), joint(house, [i])]);
    if (sums.some((sum) => sum !== house.n) || parts.some(([a, b]) => a !== b)) throw new Error(`The counts of ${house.full} do not add up`);
  }
}
