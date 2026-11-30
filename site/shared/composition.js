/**
 * The composition bar (from design variant C): all records in four disjoint parts, Auf der
 * Karte, Nur Datum, Nur Ort, Weder Ort noch Datum, with widths by their counts under the
 * filters. The count line above it states the total once. A part's word under the bar is a
 * button that makes the part the primary population (teil=), which band and matrix follow.
 */
import { h, num } from "./dom.js";
import { PARTS, anyFilter } from "./state.js";

/**
 * @param {{total: number, state: any, onPart: (code: string|null) => void, onReset: () => void}} o
 */
export function createComposition({ total, state, onPart, onReset }) {
  const countLine = h("span", { class: "count-line", "aria-live": "polite" });
  const reset = h("button", { type: "button", class: "text-btn", text: "Filter zurücksetzen", hidden: true, onclick: onReset });
  const head = h("p", { class: "comp-head" }, countLine, reset);
  const segs = PARTS.map((p) =>
    h("div", { class: `comp-seg seg-${p.code}`, title: p.label, onclick: () => onPart(state.teil === p.code ? null : p.code) }),
  );
  const bar = h("div", { class: "comp-bar", "aria-hidden": "true" }, segs);
  const counts = PARTS.map(() => h("span", { class: "num" }));
  const labels = PARTS.map((p, i) =>
    h(
      "button",
      { type: "button", class: "comp-label", "aria-pressed": "false", onclick: () => onPart(state.teil === p.code ? null : p.code) },
      h("span", { class: `comp-sw seg-${p.code}`, "aria-hidden": "true" }),
      h("span", { text: p.label }),
      counts[i],
    ),
  );
  const labelRow = h("div", { class: "comp-labels" }, labels);
  const element = h("section", { class: "comp", "aria-label": "Zusammensetzung aller Datensätze" }, head, bar, labelRow);
  let values = PARTS.map(() => 0);

  /** Labels stand under their part, pushed right where they would collide (wide screens only). */
  function placeLabels() {
    const W = labelRow.clientWidth;
    const absolute = getComputedStyle(labels[0]).position === "absolute";
    if (!absolute || !W) {
      for (const el of labels) el.style.left = "";
      return;
    }
    const sum = values.reduce((a, b) => a + b, 0) || 1;
    let acc = 0;
    let prevRight = -Infinity;
    const lefts = labels.map((el, i) => {
      const left = (W * acc) / sum;
      acc += values[i];
      const pos = Math.max(left, prevRight + 20);
      prevRight = pos + el.offsetWidth;
      return pos;
    });
    // Pushed past the right edge: shift the tail back left, keeping the order.
    let right = W;
    for (let i = labels.length - 1; i >= 0; i--) {
      lefts[i] = Math.min(lefts[i], right - labels[i].offsetWidth);
      right = lefts[i] - 20;
    }
    labels.forEach((el, i) => (el.style.left = `${Math.max(0, lefts[i])}px`));
  }
  new ResizeObserver(placeLabels).observe(labelRow);

  return {
    element,
    /** @param {{placeDate:number, dateOnly:number, placeOnly:number, neither:number, approx:boolean}} c */
    update(c) {
      values = PARTS.map((p) => c[p.key] ?? 0);
      const shown = values.reduce((a, b) => a + b, 0);
      const pre = c.approx ? "ungefähr " : "";
      countLine.textContent = shown === total ? `${num(total)} Datensätze` : `${pre}${num(shown)} von ${num(total)} Datensätzen`;
      reset.hidden = !anyFilter(state);
      segs.forEach((s, i) => {
        s.style.flexGrow = String(values[i]);
        s.classList.toggle("is-on", state.teil === PARTS[i].code);
        s.classList.toggle("is-off", !!state.teil && state.teil !== PARTS[i].code);
      });
      labels.forEach((b, i) => b.setAttribute("aria-pressed", String(state.teil === PARTS[i].code)));
      counts.forEach((el, i) => (el.textContent = `${i === 0 && c.approx && values[0] ? "~" : ""}${num(values[i])}`));
      placeLabels();
    },
    error() {
      countLine.textContent = "Daten nicht geladen";
    },
  };
}
