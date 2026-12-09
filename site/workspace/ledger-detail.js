import { h, icon, num } from "../shared/dom.js";
import { stateSwatch } from "../shared/state-marks.js";
import { objectShare } from "./collection-type-figure.js";
import { REASONS, STATES } from "./ledger-model.js";

// What a producer did to the value depends on the state it produced.
const PRODUCER_VERBS = { supplied: "read by", unreadable: "read by", normalised: "normalised by", rule: "added by", llm: "added by" };

function counted(entries, render) {
  return Object.entries(entries ?? {})
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([key, n]) => h("span", { class: "ws-ledger-entry" }, render(key), " ", h("span", { class: "num", text: `(${num(n)})` })));
}

/**
 * The only place of the view where figures, producers and reasons stand: one collection (or all)
 * in one column. `close` is omitted where the detail closes with its table row.
 */
export function ledgerDetail(row, column, { columnLabel, aggregateUrl, openInExplore, close }) {
  const producers = row.producers?.[column] ?? {};
  const reasons = row.reasons?.[column] ?? {};
  const states = STATES.map(([state, word, wording], i) => {
    const n = row.cells[column][i];
    if (!n) return null;
    return h("li", {},
      stateSwatch(state, 14),
      h("span", { class: "ws-ledger-state", "data-tip": wording, text: word }),
      h("span", { class: "num", text: `${num(n)} ${n === 1 ? "object" : "objects"}` }),
      h("span", { class: "num ws-ledger-share", text: objectShare(n, row.count) }),
      ...counted(producers[state], key => [`${PRODUCER_VERBS[state] ?? "by"} `, h("code", { text: key })]),
      ...counted(reasons[state], key => REASONS[key] ?? key));
  });
  const explore = row.kind === "collection" && h("button", {
    type: "button", class: "text-btn", "data-key": "explore",
    text: row.count === 1 ? "Open the object in Explore" : `Open the ${num(row.count)} objects in Explore`,
    onclick: () => openInExplore(row.id),
  });
  return h("section", { class: "ws-ledger-detail", id: "ws-ledger-detail", "aria-label": `${row.name}, ${columnLabel}` },
    h("p", { class: "ws-ledger-detail-head" },
      h("strong", { text: row.name }), " ", h("span", { text: columnLabel }), " ",
      h("span", { class: "num", text: `${num(row.count)} ${row.count === 1 ? "object" : "objects"}` }),
      close ? h("button", { type: "button", class: "icon-btn", "aria-label": "Close", "data-tip": "Close (Escape)", onclick: close }, icon("close")) : null),
    h("ul", { role: "list" }, states),
    h("p", { class: "ws-ledger-actions" }, explore,
      h("a", { href: aggregateUrl, download: "provenance-counts.json", text: "Counts (JSON)" })));
}
