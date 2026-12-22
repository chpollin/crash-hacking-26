/** Date shapes: one large plot of the chosen collection, small ones to compare and choose. */
import { fitCanvas, h, token } from "../shared/dom.js";
import { FIRST, LAST, NONE, ROW_OF, arrange, color, decades, drawGrid, drawRanges, drawRow, keyOf, lengthOf, layout } from "./marks.js";
import { STRINGS } from "./strings.js";

const $ = (id) => document.getElementById(id);
const FIRST_PANELS = 12;
const LISTED = 8;
// The radius of a circle holding this share of the objects is the largest in every small plot.
const PANEL_SHARE = 0.29;
const PANEL_RADIUS = 19;
// One bar scale for all small plots; the few decades above it are cut and carry their share.
const PANEL_DECADE_SHARE = 0.25;
const PANEL = { left: 0, right: 0, top: 20, field: 84, gap: 17 };
const PANEL_ROWS = [32, 16];
const PANEL_HEIGHT = PANEL.top + PANEL.field + PANEL.gap + PANEL_ROWS[0] + PANEL_ROWS[1] + 3;
const FADE = 380;
// The first example for all collections: many of them write it, and in several wordings.
const EXAMPLE = "2|1701|1800";

const query = new URLSearchParams(location.search);
const lang = query.get("lang") === "de" ? "de" : "en";
const t = STRINGS[lang];
const num = (n) => n.toLocaleString(t.locale);
const percent = (share) =>
  share > 0 && share < 0.01 ? `<\u20091\u2009%` : `${Math.round(share * 100)}\u2009%`;
const span = (date) => `${date[1]}–${date[2]}`;
const about = (date) => (date[0] === 3 ? (lang === "de" ? "um " : "about ") : "") + span(date);

let houses = [];
let state = { house: "all", form: null, range: null, open: false };
let view = null;
let drawn = new Map();
let frame = 0;

const rowOf = (form) => ROW_OF[form] ?? -1;
const nameOf = (house) => house.name || t.all;
const current = () => houses.find((house) => house.id === state.house);

function readState() {
  const form = Number(query.get("form") ?? NaN);
  state = {
    house: houses.some((house) => house.id === query.get("house")) ? query.get("house") : "all",
    form: Number.isInteger(form) && form >= 0 && form <= NONE ? form : null,
    range: query.get("range"),
    open: query.get("all") === "1",
  };
}

function writeState() {
  const next = new URLSearchParams();
  if (lang === "de") next.set("lang", "de");
  if (state.house !== "all") next.set("house", state.house);
  if (state.form !== null) next.set("form", state.form);
  if (state.range) next.set("range", state.range);
  if (state.open) next.set("all", "1");
  history.replaceState(null, "", next.size ? `?${next}` : location.pathname);
  const other = new URLSearchParams(next);
  if (t.other[1] === "de") other.set("lang", "de");
  else other.delete("lang");
  $("lang").href = other.size ? `?${other}` : location.pathname;
}

const shown = (house) =>
  house.plot.ranges.filter((range) => state.form === null || range[0] === state.form);

function selected(house) {
  const ranges = shown(house);
  const wanted = state.range ?? (house.id === "all" ? EXAMPLE : null);
  return ranges.find((range) => keyOf(range) === wanted) ?? ranges[0] ?? null;
}

function niceSizes(top) {
  const nice = (n) => {
    const step = 10 ** Math.floor(Math.log10(n));
    return Math.max(1, [5, 2, 1].map((k) => k * step).find((v) => v <= n));
  };
  return [...new Set([top / 60, top / 8, top].map((n) => nice(Math.max(1, n))))];
}

function sizeKey(entries, label) {
  const circles = entries.flatMap(([r, text]) => {
    const dot = h("span", { class: "dot" });
    if (state.form !== null) dot.style.setProperty("--dot", color(state.form));
    dot.style.inlineSize = dot.style.blockSize = `${2 * r}px`;
    return [h("span", { class: "size-item" }, dot, text)];
  });
  return [h("span", { text: label }), ...circles];
}

function drawMain(progress = 1) {
  const house = current();
  const canvas = $("field");
  const width = canvas.parentElement.clientWidth;
  const narrow = width < 560;
  const ranges = shown(house);
  const rows = house.plot.rows.map((row, i) => (state.form === null || rowOf(state.form) === i ? row : new Map()));
  const box = { left: narrow ? 34 : 80, right: 10, top: narrow ? 38 : 46, field: narrow ? 210 : 330, gap: 26 };
  const at = layout(width, box);
  const amount = (bar) => (state.form === null ? bar.total : bar.parts[state.form]);
  const tallest = rows.map((row) => Math.max(0, ...[...row.values()].map(amount)));
  const sum = tallest.reduce((a, b) => a + b, 0) || 1;
  const space = narrow ? 90 : 118;
  const heights = tallest.map((n) => (n ? Math.max(3, (n / sum) * space) : 0));
  const label = 17;
  const height = at.rowsTop + heights.reduce((a, b) => a + b + label, 0) + 2;
  const { ctx } = fitCanvas(canvas, { w: width, ht: height });

  // Rare ranges stay small: the largest circle holds at least 0.8 percent of the objects.
  const top = Math.max(ranges[0]?.[3] ?? 0, house.records * 0.008);
  const largest = narrow ? 17 : 27;
  const target = new Map(ranges.map((r) => [keyOf(r), Math.max(0.8, Math.sqrt(r[3] / top) * largest)]));
  const radius = (range) => {
    const key = keyOf(range);
    const from = drawn.get(key) ?? 0;
    return from + (target.get(key) - from) * progress;
  };

  drawGrid(ctx, at, [25, 50, 75, 100]);
  ctx.font = `500 12px ${token("--font-ui")}`;
  ctx.fillStyle = token("--muted");
  ctx.textBaseline = "middle";
  ctx.textAlign = "right";
  for (const length of [25, 50, 75]) ctx.fillText(length, at.left - 7, at.y(length));
  ctx.fillText(100, at.left - 7, at.y(100));
  ctx.textAlign = "left";
  ctx.fillText(t.length, 0, 8);

  drawRanges(ctx, at, ranges, radius, state.form);
  if (!ranges.length) {
    ctx.textAlign = "center";
    ctx.fillText(state.form === null ? t.none : t.noneOfForm, at.left + at.inner / 2, at.y(37.5));
  }

  const pick = selected(house);
  const axisY = at.base + 14;
  const feet = pick ? [at.x(pick[1]), at.x(pick[2])] : null;
  ctx.fillStyle = token("--muted");
  ctx.textAlign = "center";
  for (let year = FIRST; year <= 2000; year += narrow ? 200 : 100) {
    const x = at.x(year);
    if (feet && x > feet[0] - 56 && x < feet[1] + 56) continue;
    ctx.fillText(year, x, axisY);
  }

  let y = at.rowsTop;
  const bars = [];
  rows.forEach((row, i) => {
    if (!tallest[i]) return;
    ctx.fillStyle = token("--hairline");
    ctx.fillRect(at.left, y - 1, at.inner, 1);
    drawRow(ctx, at, row, y, heights[i], tallest[i], state.form);
    bars.push({ row, top: y, bottom: y + heights[i] });
    ctx.textAlign = "left";
    ctx.fillStyle = token("--muted");
    const [year, bar] = [...row].reduce((a, b) => (amount(b[1]) > amount(a[1]) ? b : a));
    ctx.fillText(t.rows[i], 0, y + 9);
    const text = `${year}: ${num(amount(bar))}`;
    const half = ctx.measureText(text).width / 2;
    ctx.textAlign = "center";
    ctx.fillStyle = token("--ink");
    ctx.fillText(text, Math.min(at.x(year), at.left + at.inner - half), y + heights[i] + 9);
    y += heights[i] + label;
  });

  if (pick) drawPick(ctx, at, pick, target.get(keyOf(pick)), axisY);
  if (progress === 1) drawn = target;
  view = { at, bars, target };
  $("size").replaceChildren(
    ...(ranges.length ? sizeKey(niceSizes(top).map((n) => [Math.sqrt(n / top) * largest, num(n)]), t.size) : []),
  );
}

/** The chosen range with its two legs down to the years it writes. */
function drawPick(ctx, at, pick, r, axisY) {
  const [, begin, end] = pick;
  const x = at.x((begin + end) / 2);
  const y = at.y(lengthOf(pick));
  ctx.strokeStyle = token("--accent");
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(at.x(begin), at.base);
  ctx.lineTo(x, y);
  ctx.lineTo(at.x(end), at.base);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = token("--accent-text");
  ctx.font = `650 13px ${token("--font-ui")}`;
  ctx.textAlign = "right";
  ctx.fillText(begin, at.x(begin) + (at.x(end) - at.x(begin) < 24 ? -2 : 6), axisY);
  ctx.textAlign = "left";
  ctx.fillText(end, at.x(end) + (at.x(end) - at.x(begin) < 24 ? 2 : -6), axisY);
  const text = `${about(pick)}, ${t.years(lengthOf(pick))}`;
  const half = ctx.measureText(text).width / 2;
  const cx = Math.max(at.left + half, Math.min(x, at.left + at.inner - half));
  ctx.textAlign = "center";
  ctx.lineWidth = 4;
  ctx.lineJoin = "round";
  ctx.strokeStyle = token("--ground");
  const ty = Math.max(24, y - r - 11);
  ctx.strokeText(text, cx, ty);
  ctx.fillText(text, cx, ty);
}

function animate() {
  cancelAnimationFrame(frame);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return drawMain();
  const start = performance.now();
  const step = (now) => {
    const p = Math.min(1, (now - start) / FADE);
    drawMain(1 - (1 - p) ** 3);
    if (p < 1) frame = requestAnimationFrame(step);
  };
  frame = requestAnimationFrame(step);
}

function drawPanel(canvas, house) {
  const { ctx, w } = fitCanvas(canvas, { w: canvas.parentElement.clientWidth, ht: PANEL_HEIGHT });
  const at = layout(w, PANEL);
  drawGrid(ctx, at, [50, 100]);
  const radius = (range) =>
    Math.max(0.6, Math.sqrt(range[3] / house.records / PANEL_SHARE) * PANEL_RADIUS);
  drawRanges(ctx, at, house.plot.ranges, radius, state.form);
  ctx.font = `500 11px ${token("--font-ui")}`;
  ctx.fillStyle = token("--faint");
  ctx.textBaseline = "middle";
  ctx.textAlign = "center";
  for (const year of [1500, 1600, 1700, 1800, 1900, 2000]) ctx.fillText(year, at.x(year) - (year === 2000 ? 4 : 0), at.base + 9);
  if (!shown(house).length && (state.form ?? 2) >= 2) ctx.fillText(state.form === null ? t.none : t.noneOfForm, w / 2, at.y(25));
  ctx.textAlign = "left";
  ctx.fillText(t.century, 0, at.y(100) - 7);
  ctx.fillText(50, 0, at.y(50) - 7);
  const limit = house.records * PANEL_DECADE_SHARE;
  let y = at.rowsTop;
  PANEL_ROWS.forEach((height, i) => {
    if (state.form !== null && rowOf(state.form) !== i) return;
    const row = decades(house.plot.rows[i]);
    const most = (limit * height) / PANEL_ROWS[0];
    drawRow(ctx, at, row, y, height, most, state.form, 10);
    if (state.form === null) {
      const cut = [...row].filter(([, bar]) => bar.total > most).sort((a, b) => a[0] - b[0]);
      for (const [decade, bar] of cut) {
        const last = cut.length > 1 && decade === cut.at(-1)[0];
        ctx.fillStyle = token("--ink");
        ctx.textAlign = last ? "left" : "right";
        ctx.fillText(percent(bar.total / house.records), last ? at.x(decade + 10) + 3 : at.x(decade) - 3, y + height - 6);
      }
    }
    y += height + 3;
  });
}

function shareBar(house) {
  return house.plot.forms.map((n, form) => {
    const part = h("span", { class: form === NONE ? "part none" : "part" });
    part.style.flexGrow = String(n / house.records);
    part.style.background = color(form);
    if (state.form !== null && state.form !== form) part.style.opacity = "0.25";
    if (!n) part.hidden = true;
    return part;
  });
}

function renderForms(house) {
  $("share").replaceChildren(...shareBar(house));
  $("key").replaceChildren(
    ...house.plot.forms.map((n, form) => {
      const dot = h("span", { class: "swatch" });
      dot.style.background = color(form);
      const share = h("span", { class: "n", text: percent(n / house.records) });
      const button = h(
        "button",
        {
          type: "button",
          "aria-pressed": String(state.form === form),
          disabled: !n || form === NONE,
          onclick: () => change({ form: state.form === form ? null : form, range: null }, "key", form),
        },
        dot,
        h("span", { text: t.forms[form] }),
        share,
      );
      return h("li", {}, button);
    }),
  );
}

function detail(house, range) {
  const lines = [];
  const words = house.words[keyOf(range)];
  if (words) {
    const quoted = words.map(([text]) => t.quote[0] + (text.length > 40 ? `${text.slice(0, 39)}…` : text) + t.quote[1]);
    lines.push(h("p", {}, h("span", { text: `${t.written}: ` }), quoted.join(", ")));
  }
  if (house.id === "all") {
    const key = keyOf(range);
    const parts = houses
      .slice(1)
      .map((other) => [other, other.dates.find((date) => keyOf(date) === key)?.[3] ?? 0])
      .filter(([, n]) => n)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3);
    lines.push(h("p", { text: parts.map(([other, n]) => `${other.name} ${num(n)}`).join(", ") }));
  }
  return h("div", { class: "detail" }, ...lines);
}

function renderFrequent(house) {
  const pick = selected(house);
  $("intro").textContent = pick ? t.intro(pick[1], pick[2]) : t.introYears;
  const listed = shown(house).slice(0, LISTED);
  if (pick && !listed.includes(pick)) listed.push(pick);
  $("frequent").replaceChildren(
    ...listed.map((range) =>
      h(
        "li",
        {},
        h(
          "button",
          {
            type: "button",
            "aria-pressed": String(range === pick),
            onclick: () => change({ range: keyOf(range) }, "frequent", listed.indexOf(range)),
          },
          h("span", { text: about(range) }),
          h("span", { class: "n", text: num(range[3]) }),
        ),
        range === pick ? detail(house, range) : null,
      ),
    ),
  );
  if (!listed.length) $("frequent").replaceChildren(h("li", { class: "note", text: t.noRanges }));
  const outside = house.plot.outside.reduce((a, n, form) => a + (state.form === null || state.form === form ? n : 0), 0);
  $("outside").textContent = outside ? t.outside(t.objects(outside, num(outside))) : "";
}

function renderPanels() {
  const list = houses.slice(1, state.open ? undefined : FIRST_PANELS + 1);
  $("houses-title").textContent = state.open ? t.housesAll : t.houses;
  $("panel-size").replaceChildren(
    ...sizeKey([0.01, 0.05, 0.25].map((s) => [Math.sqrt(s / PANEL_SHARE) * PANEL_RADIUS, percent(s)]), t.panelSize),
  );
  $("more").textContent = state.open ? t.fewer : t.more(houses.length - 1);
  $("panels").replaceChildren(
    ...list.map((house) => {
      const canvas = h("canvas", { "aria-hidden": "true" });
      const share = h("span", { class: "share", "aria-hidden": "true" }, ...shareBar(house));
      const button = h(
        "button",
        {
          type: "button",
          "aria-pressed": String(house.id === state.house),
          onclick: () => {
            change({ house: house.id, range: null }, "panels", list.indexOf(house));
            const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
            $("title").scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
          },
        },
        h(
          "span",
          { class: "panel-head" },
          h("span", { class: "name", text: house.name }),
          h("span", { class: "n", text: num(house.records) }),
        ),
        share,
        canvas,
      );
      return h("li", {}, button);
    }),
  );
  for (const [i, canvas] of $("panels").querySelectorAll("canvas").entries()) drawPanel(canvas, list[i]);
}

function render(moving) {
  const house = current();
  $("house").value = house.id;
  $("field").setAttribute("aria-label", t.figure(nameOf(house)));
  renderForms(house);
  renderFrequent(house);
  if (moving) animate();
  else drawMain();
}

/** Apply a change and give focus back to the control that made it. */
function change(next, list, index) {
  const before = state;
  state = { ...state, ...next };
  $("tip").hidden = true;
  writeState();
  render(before.house !== state.house);
  if (before.house !== state.house || before.form !== state.form || before.open !== state.open) renderPanels();
  if (list) $(list).children[index]?.querySelector("button")?.focus({ preventScroll: true });
}

/** The mark under the pointer: a circle or the nearest dot above the axis, else a year. */
function hit(event) {
  const box = $("field").getBoundingClientRect();
  const x = event.clientX - box.left;
  const y = event.clientY - box.top;
  const { at, bars, target } = view;
  if (y <= at.base + 4) {
    let best = null;
    let least = Infinity;
    for (const range of shown(current())) {
      const r = target.get(keyOf(range));
      const d = Math.hypot(at.x((range[1] + range[2]) / 2) - x, at.y(lengthOf(range)) - y);
      // A circle that holds the pointer wins over a dot nearby, and the smallest one that does.
      const cost = d <= r && r > 2 ? r : 1000 + d;
      if (d <= Math.max(r, 7) && cost < least) [best, least] = [range, cost];
    }
    return best && { range: best };
  }
  const bar = bars.find(({ top, bottom }) => y >= top - 2 && y <= bottom + 12);
  if (!bar) return null;
  const reach = Math.ceil((4 / at.inner) * (LAST - FIRST));
  let found = null;
  for (let year = at.year(x) - reach; year <= at.year(x) + reach; year += 1) {
    const value = bar.row.get(year);
    if (value && (!found || value.total > found.value.total)) found = { year, value };
  }
  return found;
}

function showTip(event) {
  const mark = hit(event);
  const tip = $("tip");
  $("field").style.cursor = mark?.range ? "pointer" : "default";
  tip.hidden = !mark;
  if (!mark) return;
  if (mark.range) {
    const n = mark.range[3];
    tip.textContent = `${about(mark.range)}: ${t.objects(n, num(n))}`;
  } else {
    const parts = mark.value.parts
      .map((n, form) => (n ? `${t.forms[form]} ${num(n)}` : ""))
      .filter(Boolean);
    tip.textContent = `${mark.year}: ${parts.join(", ")}`;
  }
  const width = tip.offsetWidth;
  tip.style.left = `${Math.max(4, Math.min(event.clientX + 12, innerWidth - width - 4))}px`;
  tip.style.top = `${Math.max(4, event.clientY - tip.offsetHeight - 12)}px`;
}

function wire() {
  const field = $("field");
  field.addEventListener("pointermove", showTip);
  field.addEventListener("pointerleave", () => ($("tip").hidden = true));
  field.addEventListener("click", (event) => {
    const mark = hit(event);
    if (mark?.range) change({ range: keyOf(mark.range) });
    showTip(event);
  });
  field.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    const ranges = shown(current());
    if (!step || !ranges.length) return;
    event.preventDefault();
    const next = ranges.indexOf(selected(current())) + step;
    change({ range: keyOf(ranges[Math.max(0, Math.min(next, ranges.length - 1))]) });
  });
  addEventListener("keydown", (event) => event.key === "Escape" && ($("tip").hidden = true));
  $("house").addEventListener("change", (event) => change({ house: event.target.value, range: null }));
  $("more").addEventListener("click", () => change({ open: !state.open }));
  let width = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === width) return;
    width = innerWidth;
    cancelAnimationFrame(frame);
    drawMain();
    renderPanels();
  });
}

function label() {
  document.documentElement.lang = lang;
  document.title = t.title;
  $("title").textContent = t.title;
  $("house-label").textContent = t.house;
  $("frequent-title").append(h("span", { text: t.frequent[0] }), h("span", { class: "unit", text: t.frequent[1] }));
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
    $("intro").textContent = t.failed;
    return;
  }
  for (const house of houses) {
    const { forms } = house.plot;
    const sum = forms.reduce((a, b) => a + b, 0);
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
  renderPanels();
}

start();
