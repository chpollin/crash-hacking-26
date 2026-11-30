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

/** Numbers in German grouping with a dot (585.462); de-AT would group with a narrow space. */
export const num = (n) => Math.round(n).toLocaleString("de-DE");

/** Years of a span: "1883–1930", "1883", or "ohne Jahr". */
export function years(a, b) {
  if (a === null || a === undefined) return b === null || b === undefined ? "ohne Jahr" : String(b);
  return b === null || b === undefined || b === a ? String(a) : `${a}–${b}`;
}

const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attrs) {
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
