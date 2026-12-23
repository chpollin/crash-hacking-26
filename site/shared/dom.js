/**
 * Small DOM helpers. Every string from the data reaches the page through textContent or an
 * attribute, never through innerHTML.
 */

/**
 * Create an element. `text` sets textContent, `class` the class name, a value of null, false or
 * undefined leaves the attribute out, a function under an on* key becomes a listener.
 * @param {string} tag
 * @param {Record<string, any>} [attrs]
 * @param {...any} children
 */
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") el.textContent = String(v);
    else if (k === "class") el.className = v;
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) el.append(c);
  return el;
}

/** Folded form for search: lower case, umlauts spelled out, other diacritics stripped. */
export function fold(s) {
  return String(s ?? "")
    .toLowerCase()
    .replace(/ä/g, "ae")
    .replace(/ö/g, "oe")
    .replace(/ü/g, "ue")
    .replace(/ß/g, "ss")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "");
}

/**
 * A URL from the data only if it is http or https; anything else (javascript:, data:) is
 * dropped at this trust boundary.
 */
export function safeUrl(value) {
  if (typeof value !== "string" || !value) return null;
  try {
    const u = new URL(value, location.href);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch {
    return null;
  }
}

/**
 * Replace the children of a list and give focus back to the element with the same data-key,
 * so a re-render under the reader's hands keeps where they were.
 */
export function replaceKeepingFocus(container, nodes) {
  const active = document.activeElement;
  const key = active && container.contains(active) ? active.dataset.key : null;
  container.replaceChildren(...nodes);
  if (key) {
    const again = [...container.querySelectorAll("[data-key]")].find((el) => el.dataset.key === key);
    if (again) again.focus({ preventScroll: true });
  }
}

/** Numbers with English grouping (585,462). */
export const num = (n) => Math.round(n).toLocaleString("en");

/** A count of records in words: "1 record", "about 12 records". */
export const nRecords = (n, approx = false) => `${approx ? "about " : ""}${num(n)} ${Math.round(n) === 1 ? "record" : "records"}`;

/**
 * A custom property of shared/tokens.css, read once and kept: the page has one theme, so the
 * canvases need not query the style on every frame. A theme switch would clear this cache.
 */
const tokens = new Map();
export function token(name) {
  let v = tokens.get(name);
  if (v === undefined) {
    v = getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#000";
    tokens.set(name, v);
  }
  return v;
}

/**
 * Size a canvas for the device pixel ratio, only when its size changed (a resize clears the
 * bitmap), and return its cleared 2D context in CSS pixels. Without a size the canvas keeps its
 * CSS size; with one its style is set to it.
 * @param {HTMLCanvasElement} canvas
 * @param {{w: number, ht: number}|null} [size]
 */
export function fitCanvas(canvas, size = null) {
  const dpr = window.devicePixelRatio || 1;
  const w = size?.w ?? (canvas.clientWidth || 1);
  const ht = size?.ht ?? (canvas.clientHeight || 1);
  const pw = Math.round(w * dpr);
  const ph = Math.round(ht * dpr);
  if (canvas.width !== pw || canvas.height !== ph) {
    canvas.width = pw;
    canvas.height = ph;
    if (size) Object.assign(canvas.style, { width: `${w}px`, height: `${ht}px` });
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, ht);
  return { ctx, w, ht };
}

/** Years of a span: "1883–1930", "1883", or "Undated". */
export function years(a, b) {
  if (a === null || a === undefined) return b === null || b === undefined ? "Undated" : String(b);
  return b === null || b === undefined || b === a ? String(a) : `${a}–${b}`;
}

/** Summarize the dates of records whose intervals start in the same year. */
export function startYearLabel(start, records) {
  const end = records[0]?.end ?? start;
  return records.length && records.every(record => (record.end ?? start) === end)
    ? years(start, end)
    : `start year ${start}`;
}

const SVG = "http://www.w3.org/2000/svg";
export function svg(tag, attrs) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  return el;
}

/**
 * The glyph of a placement origin, the key of the marks: inst = filled ink disc, auth = filled
 * blue disc with an outer ring, llm = hollow dashed ring in the LLM colour (a proposal), rule =
 * hollow dotted ring in the rule colour (a place a text rule found, unchecked), ruleLink = hollow
 * solid ring in the rule colour (a rule linked the source's label to the authority), llmOk =
 * filled LLM disc (a confirmed LLM placement). Colours come from shared/tokens.css.
 */
export function glyph(kind, size = 14) {
  const c = size / 2;
  const el = svg("svg", { class: `glyph glyph-${kind}`, width: size, height: size, viewBox: `0 0 ${size} ${size}`, "aria-hidden": "true", focusable: "false" });
  if (kind === "inst") el.append(svg("circle", { cx: c, cy: c, r: c - 1.5, fill: "var(--ink)" }));
  else if (kind === "auth") el.append(svg("circle", { cx: c, cy: c, r: c - 3.6, fill: "var(--auth)" }), svg("circle", { cx: c, cy: c, r: c - 0.8, fill: "none", stroke: "var(--auth)", "stroke-width": 1.2 }));
  else if (kind === "rule") el.append(svg("circle", { cx: c, cy: c, r: c - 1.4, fill: "none", stroke: "var(--rule)", "stroke-width": 1.8, "stroke-dasharray": "0.1 2.6", "stroke-linecap": "round" }));
  else if (kind === "ruleLink") el.append(svg("circle", { cx: c, cy: c, r: c - 1.4, fill: "none", stroke: "var(--rule)", "stroke-width": 1.6 }));
  else if (kind === "llmOk") el.append(svg("circle", { cx: c, cy: c, r: c - 1.5, fill: "var(--llm)" }));
  else el.append(svg("circle", { cx: c, cy: c, r: c - 1.4, fill: "none", stroke: "var(--llm)", "stroke-width": 1.6, "stroke-dasharray": "2.4 1.8" }));
  return el;
}

/** Line icons of the interface (24-unit grid, stroked in the text colour), one meaning each. */
const ICONS = {
  image: "M3 4h18v16H3z M4 17l5-5 4 4 3-4 5 6 M8 8h.1",
  bookmark: "M6 4h12v17l-6-4-6 4z",
  external: "M14 4h6v6 M20 4l-9 9 M10 5H5v14h14v-5",
  rights: "M12 3v17 M8 21h8 M4 7l16-2 M5 7l-3 7h6L5 7z M19 5l-3 7h6l-3-7z",
  karte: "M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2z M9 4v14 M15 6v14",
  wuerfel: "M12 3 4 7.5v9L12 21l8-4.5v-9L12 3z M4 7.5 12 12l8-4.5 M12 12v9",
  explore: "M3 3h7v8H3z M14 3h7v5h-7z M14 12h7v9h-7z M3 15h7v6H3z",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20 20l-4-4",
  sidebar: "M3 4h18v16H3z M9 4v16",
  funnel: "M3 5h18l-7 8v6l-4 2v-8L3 5z",
  info: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 11v6 M12 7.5h.01",
  plus: "M12 5v14 M5 12h14",
  minus: "M5 12h14",
  home: "M4 11 12 4l8 7 M6 10v10h12V10",
  target: "M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z M12 2v3 M12 19v3 M2 12h3 M19 12h3",
  close: "M6 6l12 12 M18 6 6 18",
  menu: "M4 6h16 M4 12h16 M4 18h16",
  chevron: "M9 6l6 6-6 6",
  herkunft: "M12 3 3 8l9 5 9-5-9-5z M3 12l9 5 9-5 M3 16l9 5 9-5",
  bestand: "M4 21h16 M6 21V8l6-4 6 4v13 M10 21v-5h4v5",
  "object-type": "M4 4h7l9 9-7 7-9-9V4z M8 8h.01",
  zeit: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v5l3 2",
  rolle: "M12 21s-6-6.3-6-11a6 6 0 0 1 12 0c0 4.7-6 11-6 11z M12 8a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
  calendar: "M4 5h16v15H4z M4 9h16 M8 3v4 M16 3v4 M8 13h2 M14 13h2 M8 16h2",
  "depicted-place": "M3 4h18v16H3z M12 17s-3.5-3.6-3.5-6a3.5 3.5 0 0 1 7 0c0 2.4-3.5 6-3.5 6z M12 11h.01",
  person: "M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M5 20v-1a7 5 0 0 1 14 0v1z",
  naturkunde: "M5 19c0-8 5-14 15-14 0 10-6 15-14 15 M5 19l7-7",
};

/** An interface icon by name; decorative, the control around it carries the accessible name. */
export function icon(name, size = 16) {
  const el = svg("svg", { class: `icon icon-${name}`, width: size, height: size, viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false" });
  if (ICONS[name]) el.append(svg("path", { d: ICONS[name], fill: "none", stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round" }));
  return el;
}

/**
 * Tooltips for every element with data-tip: shown on pointer hover, on keyboard focus and on a
 * tap (touch fires pointerover), hidden on leave, blur and Escape. A title attribute would reach
 * neither keyboard nor touch, so the interface uses this one instead. A tooltip waits TIP_DELAY
 * before it shows, so passing over or tabbing through a row of controls does not cover the next
 * row (walk of 2026-11-30); it stands below its element, or above where there is no room, and
 * `data-tip-align="end"` aligns it to the element's right edge (icon buttons at a right margin).
 */
const TIP_DELAY = 450;
let tipEl = null;
let tipFor = null;
let tipWait = 0;
function placeTip() {
  const r = tipFor.getBoundingClientRect();
  const w = tipEl.offsetWidth;
  const hh = tipEl.offsetHeight;
  const below = r.bottom + 6 + hh < innerHeight;
  const x = tipFor.dataset.tipAlign === "end" ? r.right - w : r.left + r.width / 2 - w / 2;
  tipEl.style.left = `${Math.max(4, Math.min(x, innerWidth - w - 4))}px`;
  tipEl.style.top = `${below ? r.bottom + 6 : Math.max(4, r.top - hh - 6)}px`;
}
function showSoon(el) {
  clearTimeout(tipWait);
  if (tipFor === el) return;
  hideTip();
  tipWait = setTimeout(() => el.isConnected && showTip(el), TIP_DELAY);
}
function showTip(el) {
  clearTimeout(tipWait);
  if (!el.dataset.tip) return hideTip();
  tipFor = el;
  tipEl.textContent = el.dataset.tip;
  tipEl.hidden = false;
  el.setAttribute("aria-describedby", "ui-tip");
  placeTip();
}
function hideTip() {
  clearTimeout(tipWait);
  if (!tipEl || tipEl.hidden) return;
  tipEl.hidden = true;
  tipFor?.removeAttribute("aria-describedby");
  tipFor = null;
}
/** Refresh an open tooltip after its element's data-tip changed (a dragged handle). */
export function updateTip(el) {
  if (tipFor === el) showTip(el);
}
export function installTips() {
  if (tipEl) return;
  tipEl = h("div", { class: "tip ui-tip", role: "tooltip", id: "ui-tip", hidden: true });
  document.body.append(tipEl);
  const near = (e) => (e.target instanceof Element ? e.target.closest("[data-tip]") : null);
  document.addEventListener("pointerover", (e) => {
    const el = near(e);
    if (el) showSoon(el);
    else if (tipFor !== document.activeElement) hideTip();
  });
  document.addEventListener("focusin", (e) => {
    const el = near(e);
    if (el) showSoon(el);
    else hideTip();
  });
  document.addEventListener("focusout", hideTip);
  document.addEventListener("keydown", (e) => e.key === "Escape" && hideTip());
  // Only a scroll that moves the element away hides its tooltip.
  addEventListener("scroll", (e) => tipFor && (e.target === document || e.target.contains?.(tipFor)) && hideTip(), true);
}
