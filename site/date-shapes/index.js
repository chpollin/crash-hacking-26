/** Date shapes: one way of writing a date at a time, for all collections or one of them. */
import { h, replaceKeepingFocus } from "../shared/dom.js";
import {
  DAY, NONE, VIEWS, YEAR,
  arrange, centuryOf, centuryShare, color, keyOf, lengthOf, roundYears, sumOf,
} from "./marks.js";
import { decadeScale, drawCircles, drawPanel, drawYears, radii } from "./plots.js";
import { STRINGS } from "./strings.js";

const $ = (id) => document.getElementById(id);
const FIRST_HOUSES = 8;
const LABELS = 9;
// Only dates with at least this share of the most frequent one get a label.
const LABEL_FROM = 0.1;
const MOVE = 380;
// Below this number of objects a share of round years says little.
const ENOUGH = 100;
// Many collections write this range, and in several wordings.
const EXAMPLE = "2|1701|1800";

const query = new URLSearchParams(location.search);
const lang = query.get("lang") === "de" ? "de" : "en";
const t = STRINGS[lang];
const num = (n) => n.toLocaleString(t.locale);
const percent = (share) => (share > 0 && share < 0.01 ? "<\u20091\u2009%" : `${Math.round(share * 100)}\u2009%`);
const span = (range) => (range[0] === 3 ? t.um : "") + `${range[1]}–${range[2]}`;
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

let houses = [];
let state = { house: "all", view: "range", pick: null, open: false };
let plot = null;
let radiusNow = new Map();
let frame = 0;

const nameOf = (house) => house.name || t.all;
const current = () => houses.find((house) => house.id === state.house);
const data = () => current().plot.views[state.view];
const circles = () => state.view === "range" || state.view === "all";
/** The dates one can choose in this view, the most frequent first. */
const choices = () => (circles() ? data().ranges.map((r) => [keyOf(r), r[3], r]) : data().years.map(([year, n]) => [String(year), n, year]));

function picked() {
  const list = choices();
  const wanted = state.pick ?? (state.house === "all" ? EXAMPLE : null);
  return list.find(([key]) => key === wanted) ?? list[0] ?? null;
}

function readState() {
  state = {
    house: houses.some((house) => house.id === query.get("house")) ? query.get("house") : "all",
    view: Object.hasOwn(VIEWS, query.get("view") ?? "") ? query.get("view") : "range",
    pick: query.get("date"),
    open: query.get("all") === "1",
  };
}

function writeState() {
  const next = new URLSearchParams();
  if (lang === "de") next.set("lang", "de");
  if (state.house !== "all") next.set("house", state.house);
  if (state.view !== "range") next.set("view", state.view);
  if (state.pick) next.set("date", state.pick);
  if (state.open) next.set("all", "1");
  history.replaceState(null, "", next.size ? `?${next}` : location.pathname);
  if (t.other[1] === "de") next.set("lang", "de");
  else next.delete("lang");
  $("lang").href = next.size ? `?${next}` : location.pathname;
}

function shareBar(house, view) {
  return house.plot.forms.map((n, form) => {
    const part = h("span", { class: "part", hidden: !n });
    part.style.flexGrow = String(n / house.records);
    part.style.background = color(form);
    if (!VIEWS[view].includes(form) && form !== NONE) part.classList.add("pale");
    return part;
  });
}

/** The share bar with its key, which is also the choice of the picture. */
function renderViews(house) {
  $("share").replaceChildren(...shareBar(house, state.view));
  const entry = (view, forms) => {
    const n = sumOf(forms.map((form) => house.plot.forms[form]));
    const swatches = forms.map((form) => {
      const dot = h("span", { class: "swatch" });
      dot.style.background = color(form);
      return dot;
    });
    return [h("span", { class: "swatches" }, swatches), h("span", { text: t.views[view] }), h("span", { class: "n", text: percent(n / house.records) })];
  };
  const tab = (view, content) =>
    h("button", { type: "button", "data-key": view, "aria-pressed": String(state.view === view), onclick: () => change({ view, pick: null }) }, content);
  replaceKeepingFocus($("key"), [
    ...["year", "range", "um", "open"].map((view) => h("li", {}, tab(view, entry(view, VIEWS[view])))),
    h("li", { class: "plain" }, entry("none", [NONE])),
    h("li", { class: "last" }, tab("all", t.views.all)),
  ]);
}

/** One sentence that says what the picture shows, computed from the counts. */
function finding(house) {
  const { view } = state;
  const { total, years, ranges } = house.plot.views[view];
  if (!total) return t.empty[view];
  const top = years[0]?.[0];
  if (view === "range") {
    const centuries = centuryShare(house);
    return centuries >= 0.01 || !ranges.length ? t.finding.range(percent(centuries)) : t.finding.rangeTop(span(ranges[0]));
  }
  if (view === "um" && top) {
    const um = roundYears(house, VIEWS.um);
    const plain = roundYears(house, [DAY, YEAR]);
    return um.total >= ENOUGH && plain.total >= ENOUGH ? t.finding.um(percent(um.share), percent(plain.share)) : t.finding.umTop(top);
  }
  return view === "all" ? t.finding.all(percent(total / house.records)) : t.finding[view](top);
}

const meets = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

/** Label the most frequent dates in the picture. The labels are buttons, so the keyboard reaches them. */
function renderLabels(narrow) {
  const { at, heightOf } = plot;
  const chosen = picked();
  const boxes = [];
  const width = $("field").clientWidth;
  const list = choices();
  // A label may cover the pale dots, but neither a higher bar nor a circle of similar weight.
  const marks = list.slice(0, 80).map(([key, n, value]) => {
    if (!circles()) return Object.assign([at.x(value) - 1, at.base - heightOf(n), at.x(value) + 1, at.base], { key });
    const r = radiusNow.get(key) * 0.8;
    const [x, y] = [at.x((value[1] + value[2]) / 2), at.y(lengthOf(value))];
    return Object.assign([x - r, y - r, x + r, y + r], { key: r < 4 ? null : key, n });
  }).filter((mark) => mark.key);
  const buttons = [];
  for (const choice of [chosen, ...list.slice(0, 40)]) {
    if (!choice || buttons.length >= (narrow ? 5 : LABELS) || (choice === chosen && boxes.length)) continue;
    const [key, n, value] = choice;
    const range = circles() ? value : null;
    const r = range ? radiusNow.get(key) : 0;
    if (choice !== chosen && n < list[0][1] * LABEL_FROM) break;
    const words = range ? (centuryOf(range) ? t.century(centuryOf(range)) : span(range)) : String(value);
    const half = Math.max(words.length * 3.9, num(n).length * 3.6) + 4;
    const x = range ? at.x((range[1] + range[2]) / 2) : at.x(value);
    const y = range ? at.y(lengthOf(range)) - r - 3 : at.base - heightOf(n) - 3;
    const box = [x - half, y - 40, x + half, y];
    if (choice !== chosen && (boxes.some((b) => meets(box, b)) || marks.some((b) => b.key !== key && !(b.n < n / 4) && meets(box, b)))) continue;
    boxes.push(box);
    const button = h(
      "button",
      { type: "button", "data-key": key, "aria-pressed": String(choice === chosen), onclick: () => change({ pick: key }) },
      h("span", { class: "word", text: words }),
      h("span", { class: "n", text: num(n) }),
    );
    button.style.insetInlineStart = `${Math.max(half, Math.min(x, width - half))}px`;
    button.style.insetBlockStart = `${y}px`;
    buttons.push(button);
  }
  replaceKeepingFocus($("labels"), buttons);
}

function draw(progress = 1) {
  const house = current();
  const canvas = $("field");
  const narrow = canvas.parentElement.clientWidth < 560;
  const choice = picked();
  const options = { house, view: state.view, pick: choice?.[2], narrow, t, num };
  if (circles()) {
    const target = radii(house, data().ranges, narrow ? 17 : 28);
    const radius = (range) => {
      const from = radiusNow.get(keyOf(range)) ?? 0;
      return from + (target.get(keyOf(range)) - from) * progress;
    };
    plot = drawCircles(canvas, { ...options, radius });
    if (progress === 1) radiusNow = target;
  } else plot = drawYears(canvas, options);
  if (progress === 1) renderLabels(narrow);
}

function animate() {
  cancelAnimationFrame(frame);
  if (calm() || !circles()) return draw();
  $("labels").replaceChildren();
  const start = performance.now();
  const step = (now) => {
    // The first frame can carry a time before `start`.
    const p = Math.max(0, Math.min(1, (now - start) / MOVE));
    draw(1 - (1 - p) ** 3);
    if (p < 1) frame = requestAnimationFrame(step);
  };
  frame = requestAnimationFrame(step);
}

/** What stands behind the chosen date: how many objects, whose, and in which words. */
function renderDetail(house) {
  const choice = picked();
  const parts = [];
  if (choice) {
    const [, n, value] = choice;
    const members = circles() ? [value[0]] : VIEWS[state.view];
    const [begin, end] = circles() ? [value[1], value[2]] : [value, value];
    const title = circles() ? span(value) : (state.view === "um" ? t.um : "") + value;
    parts.push(h("p", {}, h("strong", { text: title }), h("span", { text: t.objects(n, num(n)) })));
    if (house.id === "all") {
      const from = houses
        .slice(1)
        .map((other) => [other.name, sumOf(other.dates.filter((d) => members.includes(d[0]) && d[1] === begin && d[2] === end).map((d) => d[3]))])
        .filter(([, count]) => count)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 3);
      parts.push(h("p", {}, h("span", { text: t.from }), h("span", { text: from.map(([name, count]) => `${name} ${num(count)}`).join(", ") })));
    }
    const words = members.length === 1 && house.words[`${members[0]}|${begin}|${end}`];
    if (words) {
      const quoted = words.map(([text]) => t.quote[0] + (text.length > 40 ? `${text.slice(0, 39)}…` : text) + t.quote[1]);
      parts.push(h("p", {}, h("span", { text: t.written }), h("span", { text: quoted.join(", ") })));
    }
  }
  const { left, total } = data();
  const note = (house.id === "all" && state.view === "range" ? t.left.rare : t.left[state.view]) ?? t.left.other;
  $("detail").replaceChildren(...parts, left ? h("p", { class: "note", text: note(t.objects(left, num(left)), percent(1 - left / total)) }) : "");
}

function renderHouses() {
  const { view, open } = state;
  const share = (house) => house.plot.views[view].total / house.records;
  const list = houses.slice(1, open ? undefined : FIRST_HOUSES + 1);
  if (view !== "all") list.sort((a, b) => share(b) - share(a));
  $("houses-title").textContent = t.houses[view];
  $("houses-hint").textContent = `${t.housesHint[open ? "every" : "some"]} ${t.housesHint[view] ?? t.housesHint.bars}`;
  $("more").textContent = open ? t.fewer : t.more(houses.length - 1);
  const none = view !== "all" && list.filter((house) => !house.plot.views[view].total);
  replaceKeepingFocus(
    $("panels"),
    list.map((house) => {
      const picture = view === "all" ? h("span", { class: "share" }, shareBar(house, view)) : h("canvas", { "aria-hidden": "true" });
      return h(
        "li",
        {},
        h(
          "button",
          {
            type: "button",
            "data-key": house.id,
            "aria-pressed": String(house.id === state.house),
            onclick: () => {
              change({ house: house.id, pick: null });
              $("title").scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "start" });
            },
          },
          h("span", { class: "panel-head" }, h("span", { class: "name", text: house.name }), h("span", { class: "n", text: view === "all" ? num(house.records) : percent(share(house)) })),
          none && none.includes(house) ? null : picture,
        ),
      );
    }),
  );
  if (view === "all") return;
  const drawn = list.filter((house) => !none.includes(house));
  const scale = decadeScale(drawn, view);
  for (const [i, canvas] of $("panels").querySelectorAll("canvas").entries()) {
    drawPanel(canvas, { house: drawn[i], view, scale, percent, t, labelled: i === 0 });
  }
}

function render(moving) {
  const house = current();
  $("house").value = house.id;
  $("field").setAttribute("aria-label", t.figure(nameOf(house), t.views[state.view]));
  renderViews(house);
  $("finding").textContent = finding(house);
  const some = choices().length > 0;
  $("field").parentElement.hidden = !some;
  $("hint").textContent = some ? t.hint[state.view] : "";
  renderDetail(house);
  if (!some) return;
  if (moving) animate();
  else draw();
}

function change(next) {
  const before = state;
  state = { ...state, ...next };
  $("tip").hidden = true;
  writeState();
  const other = before.house !== state.house || before.view !== state.view;
  if (before.view !== state.view) radiusNow = new Map();
  render(other);
  if (other || before.open !== state.open) renderHouses();
}

/** The date under the pointer: a circle or the nearest dot, else the tallest bar close by. */
function hit(event) {
  const box = $("field").getBoundingClientRect();
  const x = event.clientX - box.left;
  const y = event.clientY - box.top;
  const { at, strips } = plot;
  if (circles() && y <= at.base + 4) {
    let best = null;
    let least = Infinity;
    for (const range of data().ranges) {
      const r = radiusNow.get(keyOf(range));
      const d = Math.hypot(at.x((range[1] + range[2]) / 2) - x, at.y(lengthOf(range)) - y);
      // A circle that holds the pointer wins over a dot nearby, and the smallest one that does.
      const cost = d <= r && r > 2.5 ? r : 1000 + d;
      if (d <= Math.max(r, 7) && cost < least) [best, least] = [range, cost];
    }
    return best && { key: keyOf(best), text: `${span(best)}: ${t.objects(best[3], num(best[3]))}` };
  }
  const strip = strips.find(({ top, bottom }) => y >= top - 2 && y <= bottom);
  if (!strip) return null;
  const reach = Math.ceil(3 / (at.x(1501) - at.x(1500)));
  let found = null;
  for (let year = at.year(x) - reach; year <= at.year(x) + reach; year += 1) {
    const parts = data().bars.get(year);
    const n = parts ? sumOf(strip.members.map((form) => parts[form])) : 0;
    if (n && (!found || n > found.n)) found = { year, n, parts };
  }
  if (!found) return null;
  const forms = strip.members.filter((form) => found.parts[form]).map((form) => `${t.forms[form]} ${num(found.parts[form])}`);
  return { key: circles() ? null : String(found.year), text: `${found.year}: ${forms.join(", ")}` };
}

function showTip(event) {
  const mark = hit(event);
  const tip = $("tip");
  $("field").style.cursor = mark?.key ? "pointer" : "default";
  tip.hidden = !mark;
  if (!mark) return;
  tip.textContent = mark.text;
  tip.style.left = `${Math.max(4, Math.min(event.clientX + 12, innerWidth - tip.offsetWidth - 4))}px`;
  tip.style.top = `${Math.max(4, event.clientY - tip.offsetHeight - 12)}px`;
}

function wire() {
  const field = $("field");
  field.addEventListener("pointermove", showTip);
  field.addEventListener("pointerleave", () => ($("tip").hidden = true));
  field.addEventListener("click", (event) => {
    const mark = hit(event);
    if (mark?.key) change({ pick: mark.key });
    showTip(event);
  });
  field.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const list = choices();
    const next = list.findIndex(([key]) => key === picked()[0]) + step;
    change({ pick: list[Math.max(0, Math.min(next, list.length - 1))][0] });
  });
  addEventListener("keydown", (event) => event.key === "Escape" && ($("tip").hidden = true));
  $("house").addEventListener("change", (event) => change({ house: event.target.value, pick: null }));
  $("more").addEventListener("click", () => change({ open: !state.open }));
  let width = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === width) return;
    width = innerWidth;
    cancelAnimationFrame(frame);
    render(false);
    renderHouses();
  });
}

function label() {
  document.documentElement.lang = lang;
  document.title = t.title;
  $("title").textContent = t.title;
  $("house-label").textContent = t.house;
  $("lang").textContent = t.other[0];
  $("lang").lang = $("lang").hreflang = t.other[1];
}

async function start() {
  label();
  try {
    const response = await fetch("data.json");
    if (!response.ok) throw new Error(String(response.status));
    houses = (await response.json()).houses.map((house) => ({ ...house, plot: arrange(house) }));
  } catch {
    $("finding").textContent = t.failed;
    return;
  }
  for (const house of houses) {
    const sum = sumOf(house.plot.forms);
    if (sum !== house.records) throw new Error(`${house.id}: ${sum} dates, ${house.records} objects`);
  }
  $("house").replaceChildren(...houses.map((house) => h("option", { value: house.id, text: nameOf(house) })));
  $("source").textContent = t.source(num(houses[0].records));
  readState();
  await document.fonts.ready;
  document.body.dataset.ready = "";
  writeState();
  wire();
  render(false);
  renderHouses();
}

start();
