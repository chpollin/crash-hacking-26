/**
 * Liste, the text equivalent of the marks on map and cube: one table row per shown mark with
 * place, years, count and the counts by placement origin. A row's place button opens the mark
 * exactly like a click on it; proposal rings are listed with their count and no button (their
 * records stand at the institution's place).
 */
import { h, num, replaceKeepingFocus, years } from "./dom.js";
import { OI, ORIGINS } from "./state.js";

const SHOWN = 200;

/** @param {{model: any, onOpen: (g: any, opener: Element) => void}} options */
export function createList({ model, onOpen }) {
  const tbody = h("tbody");
  const more = h("p", { class: "more" });
  const table = h(
    "table",
    { class: "marks" },
    h("caption", { class: "visually-hidden", text: "Marken auf der Karte" }),
    h("thead", {}, h("tr", {}, ["Ort", "Jahre", "Datensätze", ...ORIGINS.map((o) => o.label)].map((t, i) => h("th", { scope: "col", class: i > 1 ? "num" : null, text: t })))),
    tbody,
  );
  const element = h("div", { class: "list-view" }, table, more);

  return {
    element,
    update(v, state) {
      const items = [...v.groups, ...v.rings].sort((a, b) => b.n - a.n || a.y - b.y);
      const rows = items.slice(0, SHOWN).map((g) => {
        const name = model.places[g.place]?.name ?? g.place;
        const when = g.year !== null ? String(g.year) : years(g.y0, g.y1);
        const current = !g.ring && state.bin === g.bin && (state.year === null || state.year === g.year);
        const first = g.ring
          ? h("td", { text: `${name} (LLM-Vorschlag, ungeprüft)` })
          : h("td", {}, h("button", { type: "button", class: "list-btn", "data-key": g.key, "aria-current": current ? "true" : null, onclick: (e) => onOpen(g, e.currentTarget) }, name));
        const o = g.ring ? ORIGINS.map((_, k) => (k === OI.agent ? g.n : 0)) : g.o;
        return h(
          "tr",
          {},
          first,
          h("td", { class: "num", text: when }),
          h("td", { class: "num", text: `${g.approx ? "~" : ""}${num(g.n)}` }),
          o.map((x) => h("td", { class: "num", text: num(x) })),
        );
      });
      replaceKeepingFocus(tbody, rows.length ? rows : [h("tr", {}, h("td", { colspan: String(3 + ORIGINS.length), class: "more", text: "Keine Datensätze für diese Auswahl." }))]);
      more.textContent = items.length > SHOWN ? `und ${num(items.length - SHOWN)} weitere` : "";
    },
  };
}
