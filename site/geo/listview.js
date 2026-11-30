/**
 * Liste, the text equivalent of the map's marks at the current zoom level: one table row per
 * display unit (or single record at the record level) with place, years, count and the counts
 * by placement origin. A row's button opens the unit exactly like a click on its mark; proposal
 * rings are listed with their count and no button (their records stand at their own place).
 * The first column is headed "Ort", or "Datensatz" at the record level. The table scrolls in a
 * focusable region, so a narrow screen reaches its right columns by keyboard.
 */
import { h, num, replaceKeepingFocus, years } from "../shared/dom.js";
import { OI, ORIGINS } from "../shared/state.js";

const SHOWN = 200;

/** @param {{model: any, onOpen: (g: any, opener: Element) => void}} options */
export function createList({ model, onOpen }) {
  const tbody = h("tbody");
  const more = h("p", { class: "more" });
  // Origin columns: every origin with a chip (institution is decided away, plan.md).
  const cols = ORIGINS.map((o, k) => k).filter((k) => ORIGINS[k].chip !== false);
  const firstHead = h("th", { scope: "col", text: "Ort" });
  const table = h(
    "table",
    { class: "marks" },
    h("caption", { class: "visually-hidden", text: "Marken auf der Karte" }),
    h("thead", {}, h("tr", {}, firstHead, ["Jahre", "Datensätze", ...cols.map((k) => ORIGINS[k].label)].map((t, i) => h("th", { scope: "col", class: i > 0 ? "num" : null, text: t })))),
    tbody,
  );
  const element = h("div", { class: "list-view", role: "region", "aria-label": "Liste der Marken", tabindex: "0" }, table, more);

  return {
    element,
    /**
     * @param {any[]} list  units, records and rings of the geographic marks
     * @param {boolean} recordLevel  whether the rows are single records
     */
    update(list, state, recordLevel = false) {
      firstHead.textContent = recordLevel ? "Datensatz" : "Ort";
      const items = [...list].sort((a, b) => b.n - a.n || a.y - b.y);
      const rows = items.slice(0, SHOWN).map((g) => {
        const place = model.places[g.place]?.name ?? g.place;
        const name = g.kind === "record" ? `${g.rec?.title || "ohne Titel"} (${model.places[g.own]?.name ?? g.own})` : g.somewhere ? `irgendwo in ${place}` : place;
        const when = g.year !== null ? String(g.year) : years(g.y0, g.y1);
        const current = !g.ring && state.openPlace === g.unitKey && (g.kind !== "record" || state.rec === g.rec?.id);
        const first = g.ring
          ? h("td", { text: `${name} (LLM-Vorschlag, ungeprüft)` })
          : h("td", {}, h("button", { type: "button", class: "list-btn", "data-key": g.key, "aria-current": current ? "true" : null, onclick: (e) => onOpen(g, e.currentTarget) }, name));
        const o = g.ring ? ORIGINS.map((_, k) => (k === OI.agent ? g.n : 0)) : g.o;
        return h(
          "tr",
          {},
          first,
          h("td", { class: "num", text: when }),
          h("td", { class: "num", text: `${g.approx ? "ca. " : ""}${num(g.n)}` }),
          cols.map((k) => h("td", { class: "num", text: num(o[k] ?? 0) })),
        );
      });
      replaceKeepingFocus(tbody, rows.length ? rows : [h("tr", {}, h("td", { colspan: String(3 + cols.length), class: "more", text: "Keine Datensätze für diese Auswahl." }))]);
      more.textContent = items.length > SHOWN ? `und ${num(items.length - SHOWN)} weitere` : "";
    },
  };
}
