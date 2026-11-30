/**
 * The composition summary under the active filters: all records in four disjoint parts, Auf der
 * Karte, Nur Datum, Nur Ort, Weder Ort noch Datum, as one slim bar in neutral greys (hue belongs
 * to the placement origin on the map) with widths by their counts under the filters. The count
 * line states the total once; each part's label stands inside its segment where it fits, and its
 * exact count is the segment's tooltip. A segment is a button: it makes the part the chosen
 * population (teil=), which band and the Ohne Ort view follow.
 */
import { h, num } from "./dom.js";
import { PARTS } from "./state.js";

/** @param {{total: number, state: any, onPart: (code: string) => void}} o */
export function createComposition({ total, state, onPart }) {
  const countLine = h("span", { class: "count-line", "aria-live": "polite" });
  const names = PARTS.map((p) => h("span", { class: "comp-name", text: p.label }));
  const segs = PARTS.map((p, i) => h("button", { type: "button", class: `comp-seg seg-${p.code}`, "aria-pressed": "false", onclick: () => onPart(p.code) }, names[i]));
  const bar = h("div", { class: "comp-bar", role: "group", "aria-label": "Zusammensetzung aller Datensätze" }, segs);
  const element = h("div", { class: "comp" }, countLine, bar);
  let values = PARTS.map(() => 0);

  /** A label shows only where its segment is wide enough to hold it. */
  function fit() {
    names.forEach((n, i) => (n.style.visibility = n.offsetWidth <= segs[i].clientWidth - 8 ? "" : "hidden"));
  }
  new ResizeObserver(fit).observe(bar);

  return {
    element,
    /** @param {{placeDate:number, dateOnly:number, placeOnly:number, neither:number, approx:boolean}} c */
    update(c) {
      values = PARTS.map((p) => c[p.key] ?? 0);
      const shown = values.reduce((a, b) => a + b, 0);
      countLine.textContent = shown === total ? `${num(total)} Datensätze` : `${c.approx ? "ungefähr " : ""}${num(shown)} von ${num(total)} Datensätzen`;
      segs.forEach((s, i) => {
        const v = `${i === 0 && c.approx && values[0] ? "ungefähr " : ""}${num(values[i])}`;
        s.style.flexGrow = String(values[i]);
        s.hidden = values[i] === 0;
        s.setAttribute("aria-pressed", String(state.teil === PARTS[i].code));
        s.classList.toggle("is-off", !!state.teil && state.teil !== PARTS[i].code);
        s.setAttribute("aria-label", `${PARTS[i].label}: ${v}`);
        s.dataset.tip = `${PARTS[i].label}: ${v} ${values[i] === 1 ? "Datensatz" : "Datensätze"}`;
      });
      fit();
    },
  };
}
