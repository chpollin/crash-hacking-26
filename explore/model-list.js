import { h, nRecords, replaceKeepingFocus, years } from "../shared/dom.js";
import { roleIndexIn } from "../shared/state.js";
import { createPager } from "./pager.js";

/** Model evidence may concern people or places without coordinates. Keep those in this table. */
export function createModelList({ open, retry, back }) {
  const table = h("table", { class: "marks" });
  const status = h("p", { role: "status" });
  let rows;
  let state;
  let rowKeys;
  const pager = createPager(25, render);
  const retryButton = h("button", { type: "button", class: "text-btn", text: "Retry loading model records", onclick: retry });
  const element = h("section", { tabindex: "0", "aria-label": "Records with model suggestions" },
    h("button", { type: "button", class: "text-btn", text: "Back to collections", onclick: back }), status, retryButton, table, pager.element);
  const body = h("tbody");
  table.append(h("thead", {}, h("tr", {}, ["Record", "Catalogue date", "Suggested places"].map((text) => h("th", { scope: "col", text })))), body);
  function render() {
    replaceKeepingFocus(body, pager.slice(rows ?? []).map((record) => {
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
  }
  return {
    element,
    update(nextRows, nextState, error) {
      state = nextState;
      rows = nextRows;
      const keys = rows?.map(row => row.id).join("|");
      if (keys !== rowKeys) {
        pager.reset();
        pager.showIndex(rows?.findIndex(row => row.id === state.rec) ?? -1);
      }
      rowKeys = keys;
      table.hidden = !rows?.length;
      retryButton.hidden = !error;
      const message = error ? "Could not load model records." : rows ? `${nRecords(rows.length)} with model suggestions` : "Loading model records…";
      if (status.textContent !== message) status.textContent = message;
      render();
    },
  };
}

