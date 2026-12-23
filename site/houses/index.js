/** What a catalogue says of one object, and in how many houses it is the same. */
import { h, icon, replaceKeepingFocus } from "../shared/dom.js";
import { resultsOf, usable } from "./becomes.js";
import { card, cubeLink, whyNoCube } from "./card.js";
import { details } from "./details.js";
import { createFigure } from "./figure.js";
import { ASKS, CHECKS, NO_FIELD, QUESTIONS, bySize, columnsOf, joint, share, sumOf, withoutEmpty } from "./model.js";
import { STRINGS } from "./strings.js";

/** The first picture: an object with an image that answers all four questions, from the house that Map and Cube show as example. */
const FIRST = { house: "volkskundemuseum-wien", asked: "where" };
const LANGUAGE = "institutions-language";

let loaded = null;

/** The language of the address, then the one chosen before, then that of the browser. */
function languageOf(asked) {
  if (asked === "de" || asked === "en") return asked;
  let chosen = null;
  try {
    chosen = localStorage.getItem(LANGUAGE);
  } catch {
    // A browser can refuse the storage. The language of the browser decides then.
  }
  return chosen === "de" || chosen === "en" ? chosen : navigator.language?.startsWith("de") ? "de" : "en";
}

function rememberLanguage(language) {
  try {
    localStorage.setItem(LANGUAGE, language);
  } catch {
    // Without storage the address keeps the language.
  }
}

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
  for (const [name, value] of Object.entries({ id: "figure", role: "application", tabindex: "0", "aria-describedby": "described" })) svg.setAttribute(name, value);
  return [
    h("h1", { class: "visually-hidden", id: "title" }),
    h(
      "section",
      { class: "object", "aria-label": t.house },
      h("select", { id: "house", "aria-label": t.house }),
      h("div", { id: "card" }),
      h("div", { class: "said", "aria-live": "polite" }, h("div", { id: "way" })),
    ),
    h(
      "section",
      { class: "overview", "aria-labelledby": "question" },
      h("h2", { class: "visually-hidden", id: "question", "aria-live": "polite" }),
      h("p", { class: "visually-hidden", id: "described" }),
      h(
        "div",
        { class: "head" },
        h("span", { class: "about", id: "about" }),
        h("button", { type: "button", class: "info", id: "info", "aria-label": t.about, "aria-describedby": "info-text" }, icon("info", 18)),
        h("span", { class: "visually-hidden", id: "info-text" }),
      ),
      h("div", { class: "checks", id: "checks", role: "group", "aria-label": t.compare }),
      h("p", { class: "hint", id: "counted" }),
      svg,
      h("ol", { class: "columns", id: "columns" }),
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
 * `openCube` shows them. `processing` gives the counts of the processing by house and the processed
 * record of an object, or is missing in a build without these counts.
 */
export async function renderHouses({ container, page, address, setAddress, languageLink, cube, openCube, processing, signal }) {
  const { houses } = page;
  const lang = languageOf(address.lang);
  rememberLanguage(lang);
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
  const largestFirst = bySize(houses);
  let state = readState();
  let columns = null;
  let rows = null;
  let results = [];
  let notice = null;
  let pending = null;
  /** Per house whether the cube shows its object, a key of `cubeLine`, learnt when the house is opened. */
  const inCube = new Map();

  const houseNow = () => houses.find((house) => house.id === state.house);
  /** The checks of a question. No rule decides what a type word means, so What has no check of meaning. */
  const checksOf = (asked) => (ASKS[asked].length > 1 ? ["there"] : CHECKS.filter((check) => (check !== "meaning" || page.houses[0].answers[asked].meanings) && (check !== "becomes" || canShow(asked))));
  /** In a build with hardly any coordinates every house would stay empty, which says something about the build and nothing about the houses. */
  const canShow = (asked) => processing && (asked !== "where" || [...cube.values()].some(({ drawn, count }) => drawn >= count / 2));
  const view = (of = state) => ({ asked: ASKS[of.asked], check: checksOf(of.asked).includes(of.check) ? of.check : "there" });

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

  /** The language and what differs from the first picture stand in the address. */
  function writeState() {
    const values = (language) => ({
      lang: language,
      ask: state.asked === FIRST.asked ? null : state.asked,
      check: view().check === "there" ? null : view().check,
      house: state.house === FIRST.house ? null : state.house,
    });
    setAddress(values(lang));
    const { href, open } = languageLink(values(t.other[1]));
    $("lang").href = href;
    $("lang").onclick = open;
  }

  /** What the figure shows, in one sentence for a screen reader. */
  function wording(members) {
    const { check } = view();
    const most = members.reduce((best, list, c) => (list.length > members[best].length ? c : best), 0);
    const part = t.part(num(members[most].length), num(sum(members)));
    if (check === "becomes") return t.question.becomes(part, t.columns.usable[most], t.noun[state.asked]);
    if (check === "there") return t.question.there(part, most, t.phrase[state.asked]);
    if (!most) return t.question.none(part, t.nouns[state.asked]);
    if (check === "form") return t.question.form(part, columnName(columns.keys[most]));
    return t.question[check](part, most - 1, t.nouns[state.asked]);
  }

  /** What a reader needs to judge the counts. It waits behind the icon beside the name of the question. */
  function infoText() {
    const { check } = view();
    const inCube = state.asked === "where-when" && [t.hint.cube, whyNoCube(t, houseNow(), state.asked, cube.get(state.house))];
    if (check === "becomes") return [t.hint.square, t.hint.becomes(num(rows?.size ?? 0)), t.hint.nearly, state.asked === "where" && t.hint.map].filter(Boolean).join(" ");
    const word = { there: t.hint.nearly, form: t.hint.form, meaning: t.hint.meaning[state.asked], link: t.hint.link }[check];
    return [t.hint.square, inCube, word, state.asked.startsWith("where") && t.place, t.portal].flat().filter(Boolean).join(" ");
  }

  const sum = (members) => members.reduce((n, list) => n + list.length, 0);
  /** The objects a house is counted with, all of them or the processed ones. */
  const sizeOf = (house) => (view().check === "becomes" ? rows.get(house.id).count : house.n);

  /** A house with its answer to what the figure asks. */
  function answerOf(house) {
    if (view().check === "becomes") {
      if (!rows.has(house.id)) return `${house.name}: ${t.noneOpen}`;
      const part = usable(rows.get(house.id), state.asked);
      return `${house.name}: ${t.usable(t.shareOf(t.noun[state.asked], part ? percent(part) : null, num(sizeOf(house)), sizeOf(house) === 1))}`;
    }
    if (view().check !== "there") return `${house.name}: ${columnName(columns.keys[columns.at(house)])}, ${t.objects(num(house.n), house.n === 1)}`;
    const part = share(house, view().asked);
    return `${house.name}: ${t.shareOf(t.noun[state.asked], part ? percent(part) : null, num(house.n), house.n === 1)}`;
  }

  /** Soft hyphens for the narrow columns of a phone, because browsers hyphenate German only in part. */
  const breakable = (text) => t.breaks.reduce((all, word) => all.replace(word.replaceAll("|", ""), word.replaceAll("|", "\u00ad")), text);

  /** Name of a column by its key, such as "steps.3", "form.0" or "none". */
  function columnName(key) {
    const [group, at] = key.split(".");
    if (group === "none") return t.none[state.asked];
    return group === "form" ? forms[state.asked][at] : t.columns[group][at];
  }

  function renderFigure() {
    columns = columnsOf(view(), page.forms[state.asked]?.length, (house) => usable(rows.get(house.id), state.asked));
    const shown = view().check === "becomes" ? largestFirst.filter((house) => rows.has(house.id)).toSorted((a, b) => sizeOf(b) - sizeOf(a)) : largestFirst;
    if (view().check === "form") columns = withoutEmpty(columns, shown);
    const { members, between } = figure.draw(shown, columns, state.house, view().check !== "form");
    $("question").textContent = wording(members);
    root.style.setProperty("--asked", state.asked === "where-when" ? "color-mix(in oklab, var(--ask-where), var(--ask-when))" : `var(--ask-${state.asked})`);
    const list = $("columns");
    list.style.gridTemplateColumns = `repeat(${columns.keys.length}, minmax(0, 1fr))`;
    list.style.columnGap = `${between}px`;
    // One number and one short line. The unit stands once and is repeated for a screen reader only.
    list.replaceChildren(...columns.keys.map((key, c) => h("li", {}, h("span", { class: "count n", text: num(members[c].length) }), h("span", { class: c ? "visually-hidden" : "unit", text: ` ${t.unit(members[c].length)}` }), h("span", { class: "label", text: breakable(key.startsWith("meaning.") ? t.said[state.asked][key.split(".")[1]] : columnName(key)) }))));
    $("described").textContent = answerOf(houseNow());
  }

  function renderHouse() {
    const house = houseNow();
    $("house").value = house.id;
    learnCube(house);
    $("figure").setAttribute("aria-label", house.name);
    replaceKeepingFocus($("card"), card(t, house, { asked: state.asked, check: view().check }, (asked) => change({ asked }), results, inCube.get(house.id)));
    $("way").replaceChildren(...[cubeLink(t, num, house, state.asked, cube.get(house.id), openCube)].filter(Boolean));
    const { check } = view();
    $("checks").hidden = checksOf(state.asked).length < 2;
    replaceKeepingFocus($("checks"), checksOf(state.asked).map((key) => h("button", { type: "button", "data-key": key, "aria-pressed": String(key === check), onclick: () => change({ check: key }), text: t.checks[key][state.asked] ?? t.checks[key] })));
    $("about").textContent = t.asks[state.asked][check];
    // Processing leaves most houses out, and the place has no field that says what it means. Both
    // explain the columns, so they stand where the squares are.
    $("counted").textContent = check === "becomes" ? t.counted(num(rows.size)) : check === "meaning" && NO_FIELD.has(state.asked) ? t.noField : "";
    $("info-text").textContent = infoText();
    const parts = details(t, { num, percent }, house, view(), forms, rows?.get(house.id)).filter(Boolean);
    if (notice) parts.push(h("p", { class: "hint", text: notice }));
    $("details").replaceChildren(...(parts.length ? [h("h3", { text: house.name }), ...parts, house.companions > 0 && h("p", { class: "hint", text: t.companions(house.companions) })].filter(Boolean) : []));
  }

  /** A given place and time do not suffice. The processed record says whether both can be drawn. */
  async function learnCube(house) {
    const { id, values } = house.typical;
    if (inCube.has(house.id) || values[2] === null || values[3] === null) return;
    const found = async () => {
      if (!cube.has(house.id)) return "closed";
      if (!processing) return "unknown";
      const record = await processing.record(id);
      if (!record) return "closed";
      const [, , where, when] = resultsOf(t, record, values);
      return where.made && when.made ? "shown" : "data";
    };
    inCube.set(house.id, await found().catch((error) => {
      console.error(error);
      return "unknown";
    }));
    if (signal.aborted || houseNow() !== house) return;
    // Only this value changes. A new card would swallow a click that is just being made.
    const value = $("card").querySelector('[data-key="where-when"] .value');
    value.textContent = t.cubeLine[inCube.get(house.id)];
    value.classList.toggle("missing", inCube.get(house.id) !== "shown");
  }

  /** The results a state needs before it is shown. Only the question after them has to load any. */
  async function prepare(wanted) {
    const object = houses.find((house) => house.id === wanted.house).typical;
    try {
      rows ??= await processing.rows();
      if (!rows.has(wanted.house)) return { notice: t.noneOpen };
      const record = await processing.record(object.id);
      return record ? { results: resultsOf(t, record, object.values) } : { notice: t.notOpen };
    } catch (error) {
      console.error(error);
      // Without the counts there is no figure for this question.
      return { notice: t.failed, check: rows ? wanted.check : "there" };
    }
  }

  /** Load first and switch then, so nobody meets a half changed view. A later click replaces an earlier one. */
  async function change(next) {
    const wanted = { ...(pending ?? state), ...next };
    pending = wanted;
    hideTip();
    const loaded = view(wanted).check === "becomes" ? await prepare(wanted) : {};
    if (signal.aborted || pending !== wanted) return;
    pending = null;
    const before = view();
    state = { ...wanted, check: loaded.check ?? wanted.check };
    results = loaded.results ?? [];
    notice = loaded.notice ?? null;
    const other = before.asked !== view().asked || before.check !== view().check;
    writeState();
    renderHouse();
    if (other) renderFigure();
    else {
      figure.select(state.house);
      $("described").textContent = answerOf(houseNow());
    }
  }

  /** The one tooltip of the view, above a box of the page and inside the window. */
  function tipAt(text, x, y, below) {
    const tip = $("tip");
    tip.hidden = false;
    tip.textContent = text;
    tip.style.left = `${Math.max(4, Math.min(x - tip.offsetWidth / 2, innerWidth - tip.offsetWidth - 4))}px`;
    const above = y - tip.offsetHeight - 6;
    tip.style.top = `${below || above < 4 ? y + 30 : above}px`;
  }

  function tipOfHouse(house) {
    const box = $("figure").getBoundingClientRect();
    const place = figure.place(house.id);
    if (place.x === undefined) return;
    tipAt(answerOf(house), box.left + place.x + place.size / 2, box.top + place.y);
  }

  function tipOfInfo() {
    const box = $("info").getBoundingClientRect();
    tipAt($("info-text").textContent, box.left + box.width / 2, box.top, true);
  }

  const hideTip = () => ($("tip").hidden = true);

  function showTip(event) {
    const svg = $("figure");
    const box = svg.getBoundingClientRect();
    const house = figure.at(event.clientX - box.left, event.clientY - box.top, event.pointerType === "touch" ? 12 : 3);
    svg.style.cursor = house ? "pointer" : "default";
    figure.point(house?.id);
    if (house) tipOfHouse(house);
    else hideTip();
    return house;
  }

  function wire() {
    const svg = $("figure");
    svg.addEventListener("pointermove", showTip);
    svg.addEventListener("pointerleave", (event) => {
      figure.point(null);
      if (event.pointerType !== "touch") hideTip();
    });
    svg.addEventListener("focus", () => svg.matches(":focus-visible") && tipOfHouse(houseNow()));
    svg.addEventListener("blur", hideTip);
    const info = $("info");
    for (const name of ["pointerenter", "focus", "click"]) info.addEventListener(name, tipOfInfo);
    for (const name of ["pointerleave", "blur"]) info.addEventListener(name, (event) => event.pointerType !== "touch" && hideTip());
    addEventListener("pointerdown", (event) => !event.target.closest("#info, #figure") && hideTip(), { signal });
    svg.addEventListener("click", (event) => {
      const house = showTip(event);
      if (!house) return;
      change({ house: house.id }).then(() => tipOfHouse(house));
    });
    svg.addEventListener("keydown", (event) => {
      const step = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
      if (!step) return;
      event.preventDefault();
      const house = figure.next(state.house, ...step);
      if (house) change({ house: house.id }).then(() => tipOfHouse(house));
    });
    addEventListener("keydown", (event) => event.key === "Escape" && hideTip(), { signal });
    // The page scrolls inside the workspace pane, whose scroll event does not bubble.
    addEventListener("scroll", hideTip, { passive: true, capture: true, signal });
    $("house").addEventListener("change", (event) => change({ house: event.target.value }));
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
  const total = houses.reduce((n, house) => n + house.n, 0);
  $("source").replaceChildren(t.source(num(total), num(houses.length), num(cube.size)), " ", h("a", { href: new URL("houses.csv", import.meta.url).href, download: "", text: t.table }));
  await document.fonts.ready;
  if (signal.aborted) return;
  if (view().check === "becomes") {
    const loaded = await prepare(state);
    if (signal.aborted) return;
    state = { ...state, check: loaded.check ?? state.check };
    results = loaded.results ?? [];
    notice = loaded.notice ?? null;
  }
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
