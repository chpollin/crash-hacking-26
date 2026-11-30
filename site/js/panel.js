/**
 * The records of an opened mark, in three levels per entry: title with years; placement
 * (origin in a swatch and a word, source field, verbatim, characters for agent placements);
 * links to Kulturpool and the institution with the provider. A preview image only where the
 * export filled it (the object rights allow it).
 */
import { h, num, safeUrl, years } from "./dom.js";
import { ORIGINS, originIndex } from "./state.js";

const GRANULARITY = { country: "Staat", region: "Region", settlement: "Stadt", district: "Stadtteil", street: "Straße", building: "Gebäude", address: "Adresse" };
const FIELD = { spatial: "Feld Ort", subject: "Schlagwort", description: "Beschreibung", title: "Titel", creator: "Urheber" };

function originWord(pl) {
  const k = originIndex(pl.origin);
  if (k === 2 && pl.status === "proposal" && !pl.humanVerified) return "LLM-Vorschlag, ungeprüft";
  if (k === 2 && pl.humanVerified) return "LLM-Vorschlag, geprüft";
  return k >= 0 ? ORIGINS[k].label : "Herkunft unbekannt";
}

/** The place the institution itself names, when the drawn placement is someone else's. */
function sourcePlace(also) {
  const own = (also ?? []).filter((a) => a.origin === "institution" && a.name);
  if (!own.length) return null;
  return h("span", { class: "rec-also", text: `Institution nennt: ${[...new Set(own.map((a) => a.name))].join(", ")}` });
}

function entry(rec, target, onRec, showProvider) {
  const pl = rec.placement ?? {};
  const k = originIndex(pl.origin);
  const field = FIELD[String(pl.sourceField ?? "").replace(/^.*[:/]/, "")] ?? pl.sourceField;
  const place = h(
    "p",
    { class: "rec-place" },
    h("span", {}, k >= 0 ? h("span", { class: `swatch ${ORIGINS[k].cls}` }) : null, " ", originWord(pl)),
    field ? h("span", { text: field }) : null,
    pl.verbatim ? h("span", { text: `„${pl.verbatim}“` }) : null,
    k === 2 && Array.isArray(pl.span) ? h("span", { class: "num", title: "Zeichenposition im Quellfeld", text: `Zeichen ${pl.span[0]}–${pl.span[1]}` }) : null,
    // A finer LLM proposal must not hide the place the source itself names (independent check,
    // 2026-11-30): the institution's own place follows in the same line.
    k === 2 ? sourcePlace(rec.also) : null,
  );
  const kp = safeUrl(rec.kp);
  const url = safeUrl(rec.url);
  const links = h(
    "p",
    { class: "rec-links" },
    kp ? h("a", { href: kp, text: "Kulturpool" }) : null,
    url ? h("a", { href: url, text: "Institution" }) : null,
    showProvider ? h("span", { text: rec.providerName ?? rec.provider ?? "" }) : null,
  );
  const title = rec.title || "ohne Titel";
  const li = h(
    "li",
    { id: `rec-${rec.id}`, class: target ? "is-target" : null },
    h(
      "p",
      { class: "rec-title" },
      h("button", { type: "button", "aria-pressed": target ? "true" : "false", title: "Datensatz in der Adresse festhalten", onclick: () => onRec(target ? null : rec.id) }, title),
      " ",
      h("span", { class: "rec-years", text: years(rec.begin, rec.end) }),
    ),
    place,
    links,
  );
  const src = safeUrl(rec.preview);
  if (src) {
    const img = h("img", { class: "rec-thumb", src, alt: title, loading: "lazy", decoding: "async" });
    img.addEventListener("error", () => img.remove());
    li.append(img);
  }
  return li;
}

/**
 * @param {{container: HTMLElement, model: any, onClose: () => void, onRec: (id: string|null) => void,
 *   onZoomPlace: (id: string) => void}} options
 */
export function createPanel({ container, model, onClose, onRec, onZoomPlace }) {
  let token = 0;

  function head(b, year, count, provider = null) {
    const p = model.places[b.place] ?? { name: b.place };
    const authority = safeUrl(p.sameAs);
    // A link to the authority made by a rule (exact label) is a proposal and says so.
    const linkNote = p.sameAsStatus === "proposal" ? "Normdatei-Zuordnung über gleichen Namen, ungeprüft" : "Normdatei-Eintrag";
    const name = authority ? h("a", { href: authority, title: linkNote, text: p.name }) : p.name;
    const parts = [GRANULARITY[p.granularity] ?? p.granularity, year !== null ? String(year) : years(b.y0, b.y1), count === null ? null : `${num(count)} ${count === 1 ? "Datensatz" : "Datensätze"}`, provider].filter(Boolean);
    return h(
      "header",
      { class: "rec-head" },
      h("h2", { id: "records-title" }, name),
      h("button", { type: "button", class: "close", "aria-label": "Datensätze schließen", title: "Schließen (Esc)", text: "×", onclick: onClose }),
      h("p", { class: "rec-meta" }, parts.join(" · "), " · ", h("button", { type: "button", class: "text-btn", text: "Hierher zoomen", onclick: () => onZoomPlace(b.place) })),
    );
  }

  return {
    /** Show the records of a bin, or of one year of it, under the filters. */
    async show(binId, year, state) {
      const b = model.binById.get(binId);
      if (!b) return;
      const mine = ++token;
      container.hidden = false;
      if (!model.loaded(binId)) container.replaceChildren(head(b, year, null), h("p", { class: "more", text: "Datensätze werden geladen …" }));
      await model.load(binId);
      if (mine !== token) return;
      const recs = model.recordsUnder(b, state, year);
      const keepScroll = container.scrollTop;
      const hadFocus = container.contains(document.activeElement) ? document.activeElement : null;
      const focusKey = hadFocus?.closest("li")?.id ?? null;
      // A provider shared by every listed record stands once in the head (yardstick rule 7).
      const provs = new Set(recs.map((r) => r.providerName ?? r.provider));
      const shared = provs.size === 1 ? [...provs][0] : null;
      container.replaceChildren(
        head(b, year, recs.length, shared),
        recs.length ? h("ul", { class: "rec-list" }, recs.map((r) => entry(r, r.id === state.rec, onRec, !shared))) : h("p", { class: "more", text: "Keine Datensätze für diese Auswahl." }),
      );
      container.scrollTop = keepScroll;
      if (focusKey) document.getElementById(focusKey)?.querySelector("button")?.focus({ preventScroll: true });
      else if (hadFocus?.classList.contains("close")) container.querySelector(".close")?.focus();
      if (state.rec) document.getElementById(`rec-${state.rec}`)?.scrollIntoView({ block: "nearest" });
    },
    hide() {
      token++;
      container.hidden = true;
      container.replaceChildren();
    },
    focusClose() {
      container.querySelector(".close")?.focus();
    },
  };
}
