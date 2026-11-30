/**
 * List, the text equivalent of the map's marks at the current zoom level: one table row per
 * display unit (or single record at the record level) with place, years, count and the counts
 * by placement origin. A row's button opens the unit exactly like a click on its mark; proposal
 * rings are listed with their count and no button (their records stand at their own place).
 * The first column is headed "Place", or "Record" at the record level. The table scrolls in a
 * focusable region, so a narrow screen reaches its right columns by keyboard.
 */
import { h, nRecords, num, replaceKeepingFocus, years } from "../shared/dom.js";
import { OI, ORIGINS, roleIndexIn } from "../shared/state.js";

const SHOWN = 200;

/** Model evidence may concern people or places without coordinates. Keep those in this table. */
export function createModelList({ open, retry, back }) {
  const table = h("table", { class: "marks" });
  const status = h("p", { role: "status" });
  const retryButton = h("button", { type: "button", class: "text-btn", text: "Retry loading model records", onclick: retry });
  const element = h("section", { tabindex: "0", "aria-label": "Records with model suggestions" },
    h("button", { type: "button", class: "text-btn", text: "Back to map markers", onclick: back }), status, retryButton, table);
  const body = h("tbody");
  table.append(h("thead", {}, h("tr", {}, ["Record", "Catalogue date", "Suggested places"].map((text) => h("th", { scope: "col", text })))), body);
  return {
    element,
    update(rows, state, error) {
      table.hidden = !rows?.length;
      retryButton.hidden = !error;
      const message = error ? "Could not load model records." : rows ? `${nRecords(rows.length)} with model suggestions` : "Loading model records…";
      if (status.textContent !== message) status.textContent = message;
      if (!rows) return;
      replaceKeepingFocus(body, rows.map((record) => {
        const places = record.modelEvidence.filter((item) => item.kind === "place").map((item) => {
          const role = item.concerns === "person" ? "Person mentioned" : state.roleList[roleIndexIn(state.roleList, item.role)]?.label;
          const qualifiers = [role, item.disposition === "withheld" ? "Withheld" : null].filter(Boolean).join(", ");
          return `${item.name ?? item.verbatim}${qualifiers ? ` (${qualifiers})` : ""}`;
        });
        return h("tr", {},
          h("td", {}, h("button", { type: "button", class: "list-btn", "data-key": `model-${record.id}`, "aria-current": state.rec === record.id ? "true" : null, onclick: (event) => open({ rec: record.id, opener: event.currentTarget }) }, record.title || "Untitled")),
          h("td", { text: years(record.begin, record.end) }),
          h("td", {}, places.length ? [...new Set(places)].map((place) => h("div", { text: place })) : "No place suggested"));
      }));
    },
  };
}

/** @param {{model: any, onOpen: (g: any, opener: Element) => void}} options */
export function createList({ model, onOpen }) {
  const tbody = h("tbody");
  const more = h("p", { class: "more" });
  // Origin columns: every origin with a chip (institution is decided away, plan.md).
  const cols = ORIGINS.map((o, k) => k).filter((k) => ORIGINS[k].chip !== false);
  const firstHead = h("th", { scope: "col", text: "Place" });
  const table = h(
    "table",
    { class: "marks" },
    h("caption", { class: "visually-hidden", text: "Markers on the map" }),
    h("thead", {}, h("tr", {}, firstHead, ["Years", "Records", ...cols.map((k) => ORIGINS[k].label)].map((t, i) => h("th", { scope: "col", class: i > 0 ? "num" : null, text: t })))),
    tbody,
  );
  const element = h("div", { class: "list-view", role: "region", "aria-label": "List of markers", tabindex: "0" }, table, more);

  return {
    element,
    /**
     * @param {any[]} list  units, records and rings of the geographic marks
     * @param {boolean} recordLevel  whether the rows are single records
     */
    update(list, state, recordLevel = false) {
      firstHead.textContent = recordLevel ? "Record" : "Place";
      const items = [...list].sort((a, b) => b.n - a.n || a.y - b.y);
      const rows = items.slice(0, SHOWN).map((g) => {
        const place = model.places[g.place]?.name ?? g.place;
        const name = g.kind === "record" ? `${g.rec?.title || "Untitled"} (${model.places[g.own]?.name ?? g.own})` : g.somewhere ? `somewhere in ${place}` : place;
        const when = g.year !== null ? String(g.year) : years(g.y0, g.y1);
        const current = !g.ring && state.openPlace === g.unitKey && (g.kind !== "record" || state.rec === g.rec?.id);
        const first = g.ring
          ? h("td", { text: `${name} (LLM suggestion, unverified)` })
          : h("td", {}, h("button", { type: "button", class: "list-btn", "data-key": g.key, "aria-current": current ? "true" : null, onclick: (e) => onOpen(g, e.currentTarget) }, name));
        const o = g.ring ? ORIGINS.map((_, k) => (k === OI.agent ? g.n : 0)) : g.o;
        return h(
          "tr",
          {},
          first,
          h("td", { class: "num", text: when }),
          h("td", { class: "num", text: `${g.approx ? "approx. " : ""}${num(g.n)}` }),
          cols.map((k) => h("td", { class: "num", text: num(o[k] ?? 0) })),
        );
      });
      replaceKeepingFocus(tbody, rows.length ? rows : [h("tr", {}, h("td", { colspan: String(3 + cols.length), class: "more", text: "No records match this selection." }))]);
      more.textContent = items.length > SHOWN ? `and ${num(items.length - SHOWN)} more` : "";
    },
  };
}
