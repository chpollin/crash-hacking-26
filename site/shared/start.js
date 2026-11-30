/**
 * The start page: purpose, three figures from the export's meta (records, records on the map,
 * share per placement origin), the trust promise, the entry links into the main view, and one
 * example record walked from its point to its source. The example is chosen at runtime, the
 * first record of the largest bin; nothing on this page is a hand-written fact about the data.
 */
import { glyph, h, icon, num, safeUrl, years } from "./dom.js";
import { glyphOf, fieldWord, originWord, rightsWord } from "./panel.js";
import { ORIGINS } from "./state.js";

const pct = (n, total) => `${Math.round((100 * n) / (total || 1))} %`;

/**
 * @param {any} model  shared model (meta, places, bins, load)
 * @param {{id: string, label: string}[]} entries  the views to enter
 */
export async function renderStart(model, entries) {
  const { meta, places, bins } = model;
  const root = document.getElementById("start");
  root.hidden = false;
  document.body.classList.add("is-start");

  // Placed records per origin slot; meta.origins is keyed like meta.originOrder.
  const order = Array.isArray(meta.originOrder) ? meta.originOrder : [];
  const shares = ORIGINS.map((o, i) => ({ o, n: meta.origins?.[order[i]] ?? 0 })).filter((s) => s.n > 0);
  const placed = shares.reduce((a, s) => a + s.n, 0);
  const fig = (n, label) => h("p", { class: "fig" }, h("span", { class: "fig-n", text: num(n) }), h("span", { class: "fig-l", text: label }));
  const legend = h("p", { class: "fig-l" }, "Herkunft der Orte: ", shares.flatMap((s, i) => [i ? " · " : null, glyph(s.o.glyph, 12), ` ${s.o.label} ${pct(s.n, placed)}`]));
  document.getElementById("start-figures").replaceChildren(
    fig(meta.records ?? 0, "Datensätze"),
    fig(meta.placed ?? 0, "mit Ort und Jahr"),
    h(
      "div",
      { class: "fig fig-share" },
      h("div", { class: "share-bar", "aria-hidden": "true" }, shares.map((s) => h("span", { class: `sh sh-${s.o.key}`, style: `flex-grow:${s.n}` }))),
      legend,
    ),
  );
  document.getElementById("start-entry").replaceChildren(...entries.map((v) => h("a", { class: "entry-link", href: `?ansicht=${encodeURIComponent(v.id)}` }, icon(v.id), h("span", { text: v.label }))));

  // The example: first record of the largest bin, as the walk point → place line → Kulturpool →
  // institution → licence, and a link that opens it in the main view.
  const big = bins.reduce((a, b) => (!a || b.n > a.n ? b : a), null);
  if (!big) return;
  const rec = (await model.load(big.id))[0];
  if (!rec) return;
  const pl = rec.placement ?? {};
  const kp = safeUrl(rec.kp);
  const url = safeUrl(rec.url);
  const rights = safeUrl(rec.rightsUri);
  const g = glyphOf(pl);
  const how = [originWord(pl), fieldWord(pl.sourceField), pl.verbatim ? `„${pl.verbatim}“` : null].filter(Boolean).join(" · ");
  const link = (href, text) => (href ? h("a", { href, text }) : h("span", { text }));
  const ex = document.getElementById("start-example");
  // The point is the first step and opens the record on the map.
  const open = `?ansicht=karte&bin=${encodeURIComponent(big.id)}&rec=${encodeURIComponent(rec.id)}`;
  ex.replaceChildren(
    h(
      "ol",
      { class: "walk" },
      h("li", {}, "Beispiel: ", g ? glyph(g, 12) : null, " ", h("a", { href: open, "data-tip": "Auf der Karte öffnen" }, places[big.place]?.name ?? big.place), `, ${years(rec.begin, rec.end)}`),
      h("li", { text: how }),
      h("li", {}, link(kp, `Kulturpool: ${rec.title || "ohne Titel"}`)),
      h("li", {}, link(url, rec.providerName ?? rec.provider ?? "Institution")),
      h("li", {}, link(rights, `Rechte: ${rightsWord(rec.rights)}`)),
    ),
  );
  ex.hidden = false;
}
