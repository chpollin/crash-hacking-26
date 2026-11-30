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

/** Numbers in German grouping. */
export const num = (n) => Math.round(n).toLocaleString("de-AT");

/** Years of a span: "1883–1930", "1883", or "ohne Jahr". */
export function years(a, b) {
  if (a === null || a === undefined) return b === null || b === undefined ? "ohne Jahr" : String(b);
  return b === null || b === undefined || b === a ? String(a) : `${a}–${b}`;
}
