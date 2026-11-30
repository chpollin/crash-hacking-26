/**
 * The drawer of an opened mark: its records in three levels per entry, title with years; the
 * placement line (origin glyph and word, source field, verbatim, characters for LLM placements,
 * the institution's own place, and the producer and run as quiet evidence) with an LLM
 * proposal line where one exists; links to Kulturpool and the institution. A preview image
 * only where the export filled it (the object rights allow it), with its attribution.
 */
import { glyph, h, icon, num, safeUrl, years } from "./dom.js";
import { OI, ORIGINS, hiddenSlugs, originIndex, placementIndex } from "./state.js";

const GRANULARITY = { country: "Staat", region: "Region", settlement: "Stadt", district: "Stadtteil", street: "Straße", building: "Gebäude", address: "Adresse" };
const FIELD = { spatial: "Feld Ort", subject: "Schlagwort", description: "Beschreibung", title: "Titel", creator: "Urheber" };
export const fieldWord = (f) => FIELD[String(f ?? "").replace(/^.*[:/]/, "")] ?? f;
// Rights names as the graph gives them, spelled out where they are abbreviations.
const RIGHTS = { PDM: "Public Domain", CC0: "CC0" };
export const rightsWord = (r) => RIGHTS[r] ?? r;
const local = (s) => String(s ?? "").replace(/^kp:/, "").replace(/^.*\//, "");

export function originWord(pl) {
  const k = placementIndex(pl);
  const checked = pl.humanVerified ? "geprüft" : "ungeprüft";
  if (k === OI.agent || k === OI.ruleLink || k === OI.ruleText) return `${ORIGINS[k].label}, ${checked}`;
  return k >= 0 ? ORIGINS[k].label : "Herkunft unbekannt";
}
export const glyphOf = (pl) => {
  const k = placementIndex(pl);
  if (k === OI.agent) return pl.humanVerified ? "llmOk" : "llm";
  return k >= 0 ? ORIGINS[k].glyph : null;
};

/** The place the institution itself names, when the drawn placement is someone else's. */
function sourcePlace(also) {
  const own = (also ?? []).filter((a) => a.origin === "institution" && a.name);
  return own.length ? `Institution nennt: ${[...new Set(own.map((a) => a.name))].join(", ")}` : null;
}

/**
 * How the place was made, in words (walk-through on S1: the authority supplies coordinates, not
 * the attribution, so "Normdatei" alone misled): a rule is named ("per Regel gazetteer-text"),
 * an LLM run by its id ("LLM-Lauf stub-string-match"), an institution's own statement adds
 * nothing. Producer and run ids stay as evidence in the title.
 */
function evidence(pl) {
  const producer = String(pl.producer ?? "");
  let text = null;
  // An institution's own statement adds nothing, even where a mapping rule (rule:kp-spatial-…)
  // turned its field into the statement; field and verbatim already say where it stands.
  const own = pl.statementOrigin === "institution";
  if (producer.startsWith("rule:") && !own) text = `per Regel ${producer.slice(5)}`;
  else if (originIndex(pl.origin) === OI.agent && (pl.run || producer.includes("run/"))) text = `LLM-Lauf ${local(pl.run || producer)}`;
  const title = [producer ? `Erzeugt von ${producer}` : null, pl.run ? `Lauf ${pl.run}` : null].filter(Boolean).join(" · ") || null;
  return { text, title };
}

/** A date string without spaces and dash variants, so "1889 - 1913" equals "1889–1913". */
const squash = (t) => String(t).replace(/[\s\-–]/g, "");

function entry(rec, places, target, onRec, showProvider) {
  const pl = rec.placement ?? {};
  const k = placementIndex(pl);
  const ev = evidence(pl);
  const parts = [originWord(pl), ev.text, fieldWord(pl.sourceField), pl.verbatim ? `„${pl.verbatim}“` : null];
  if (Array.isArray(pl.span)) parts.push(`Zeichen ${pl.span[0]}–${pl.span[1]}`);
  // The origin shown is the weakest link (data-model.md); where the source's own place label was
  // only linked to the authority by a rule or a model, say which link is unchecked.
  // "Link durch Regel" already names the unchecked link; it only adds whose label was linked.
  if (pl.statementOrigin === "institution" && k === OI.ruleLink) parts.push("Ortsangabe der Institution");
  else if (pl.statementOrigin === "institution" && (pl.linkOrigin === "rule" || pl.linkOrigin === "llm-agent"))
    parts.push(`Ortsangabe der Institution, Verknüpfung mit der Normdatei ${pl.linkOrigin === "rule" ? "per Regel" : "durch ein LLM"}, ungeprüft`);
  // A place found in text (LLM or rule) must not hide the place the source itself names
  // (independent check, 2026-11-30): the institution's own place follows in the same line.
  if (k >= 0 && k !== OI.institution) parts.push(sourcePlace(rec.also));
  const g = glyphOf(pl);
  const place = h(
    "p",
    { class: "rec-place" },
    g ? glyph(g, 12) : null,
    h("span", { title: ev.title, text: parts.filter(Boolean).join(" · ") }),
  );
  const pr = rec.proposal;
  const proposal =
    pr && pr.verbatim
      ? h(
          "p",
          { class: "rec-place" },
          glyph(pr.humanVerified ? "llmOk" : "llm", 12),
          h("span", {
            text: `${pr.humanVerified ? "LLM-Vorschlag, geprüft" : "LLM-Vorschlag, ungeprüft"}: „${pr.verbatim}“ ${fieldWord(pr.sourceField) ?? ""}${Array.isArray(pr.span) ? `, Zeichen ${pr.span[0]}–${pr.span[1]}` : ""}${places[pr.place] ? ` → ${places[pr.place].name}` : ""}`,
          }),
        )
      : null;
  const kp = safeUrl(rec.kp);
  const url = safeUrl(rec.url);
  const metaRights = safeUrl(rec.metadataRights);
  const rightsUri = safeUrl(rec.rightsUri);
  // Source and licence of every point (plan.md › Material): the Kulturpool record (its id in
  // the link and the title), the object at the institution, the metadata licence and the
  // rights of the object, each linked.
  const links = h(
    "p",
    { class: "rec-links" },
    kp ? h("a", { href: kp, title: `Kulturpool-ID ${rec.id}`, text: "Kulturpool" }) : null,
    url ? h("a", { href: url, text: "Institution" }) : null,
    showProvider ? h("span", { text: rec.providerName ?? rec.provider ?? "" }) : null,
    metaRights ? h("a", { href: metaRights, title: "Lizenz der Metadaten", text: "Metadaten CC0" }) : null,
    rec.rights ? (rightsUri ? h("a", { href: rightsUri, title: "Rechte am Objekt", text: `Rechte: ${rightsWord(rec.rights)}` }) : h("span", { text: `Rechte: ${rightsWord(rec.rights)}` })) : null,
  );
  const title = rec.title || "ohne Titel";
  const li = h(
    "li",
    { id: `rec-${rec.id}`, class: target ? "is-target" : null },
    h(
      "p",
      { class: "rec-title" },
      h("button", { type: "button", "aria-pressed": target ? "true" : "false", title: "Datensatz auswählen", onclick: () => onRec(target ? null : rec.id) }, title),
      " ",
      // The date as the source writes it, where it says more than the normalised years (FR-05).
      h("span", { class: "rec-years", text: rec.timeOriginal && squash(rec.timeOriginal) !== squash(years(rec.begin, rec.end)) ? `${years(rec.begin, rec.end)} („${rec.timeOriginal}“)` : years(rec.begin, rec.end) }),
    ),
    place,
    proposal,
    links,
  );
  const src = safeUrl(rec.preview);
  if (src) {
    // Shown whole and as delivered, never cropped or overlaid (required for no-derivatives
    // licences, kept for every image).
    const img = h("img", { class: "rec-thumb", src, alt: title, loading: "lazy", decoding: "async" });
    // Records sharing one image each count once; the caption says the image is shared.
    const shared = rec.sharedImage > 1 ? `Dasselbe Bild gehört zu ${num(rec.sharedImage)} Datensätzen.` : null;
    const caption = [rec.attribution ? String(rec.attribution) : null, shared].filter(Boolean).join(" ");
    const fig = h("figure", { class: "rec-fig" }, img, caption ? h("figcaption", { text: caption }) : null);
    img.addEventListener("error", () => img.remove());
    li.append(fig);
  }
  return li;
}

/**
 * @param {{container: HTMLElement, model: any, onClose: () => void, onRec: (id: string|null) => void,
 *   onZoomPlace: (id: string) => void, canZoom: () => boolean}} options
 */
export function createPanel({ container, model, onClose, onRec, onZoomPlace, canZoom }) {
  let token = 0;

  function head(placeId, when, count, provider = null, somewhere = false) {
    const p = model.places[placeId] ?? { name: placeId };
    const authority = safeUrl(p.sameAs);
    // A link to the authority made by a rule (exact label) is a proposal and says so.
    const linkNote = p.sameAsStatus === "proposal" ? "Normdatei-Zuordnung über gleichen Namen, ungeprüft" : "Normdatei-Eintrag";
    const name = authority ? h("a", { href: authority, title: linkNote, text: p.name }) : p.name;
    const parts = [GRANULARITY[p.granularity] ?? p.granularity, when, count === null ? null : `${num(count)} ${count === 1 ? "Datensatz" : "Datensätze"}`, provider].filter(Boolean);
    return h(
      "header",
      { class: "rec-head" },
      // "Irgendwo in": the unit holds only records placed at this coarse place, no finer one.
      h("h2", { id: "records-title" }, somewhere ? "irgendwo in " : null, name),
      h("button", { type: "button", class: "icon-btn close", "aria-label": "Datensätze schließen", "data-tip": "Schließen (Esc)", onclick: onClose }, icon("close")),
      h(
        "p",
        { class: "rec-meta" },
        parts.join(" · "),
        canZoom() ? [" · ", h("button", { type: "button", class: "text-btn", text: "Hierher zoomen", onclick: () => onZoomPlace(placeId) })] : null,
      ),
    );
  }

  /** Fill the drawer with records once their bin files are loaded. */
  async function fill(placeId, binIds, state, whenOf, filterYear, somewhere = false) {
    const mine = ++token;
    container.hidden = false;
    const missing = binIds.filter((id) => !model.loaded(id));
    if (missing.length) container.replaceChildren(head(placeId, whenOf([]), null, null, somewhere), h("p", { class: "more", text: "Datensätze werden geladen …" }));
    await Promise.all(binIds.map((id) => model.load(id)));
    if (mine !== token) return;
    const f = { ...state, hidden: hiddenSlugs(state, model.meta) };
    const recs = binIds.flatMap((id) => model.recordsUnder(model.binById.get(id), f, filterYear)).sort((x, y) => (x.y ?? 0) - (y.y ?? 0));
    const keepScroll = container.scrollTop;
    const hadFocus = container.contains(document.activeElement) ? document.activeElement : null;
    const focusKey = hadFocus?.closest("li")?.id ?? null;
    // A provider shared by every listed record stands once in the head.
    const provs = new Set(recs.map((r) => r.providerName ?? r.provider));
    const shared = provs.size === 1 ? [...provs][0] : null;
    container.replaceChildren(
      head(placeId, whenOf(recs), recs.length, shared, somewhere),
      recs.length ? h("ul", { class: "rec-list" }, recs.map((r) => entry(r, model.places, r.id === state.rec, onRec, !shared))) : h("p", { class: "more", text: "Keine Datensätze für diese Auswahl." }),
    );
    container.scrollTop = keepScroll;
    if (focusKey) document.getElementById(focusKey)?.querySelector("button")?.focus({ preventScroll: true });
    else if (hadFocus?.classList.contains("close")) container.querySelector(".close")?.focus();
    if (state.rec) document.getElementById(`rec-${state.rec}`)?.scrollIntoView({ block: "nearest" });
  }

  return {
    /** Show the records of a bin, or of one year of it, under the filters (Würfel and Liste). */
    show(binId, year, state) {
      const b = model.binById.get(binId);
      if (!b) return Promise.resolve();
      return fill(b.place, [binId], state, () => (year !== null ? String(year) : years(b.y0, b.y1)), year);
    },
    /** Show the records of a set of bins as one unit (a view's opened mark), e.g. a city with its districts. */
    showSet({ placeId, binIds, somewhere = false }, state) {
      return fill(
        placeId,
        binIds,
        state,
        (recs) => {
          const ys = recs.map((r) => r.y).filter(Number.isFinite);
          return ys.length ? years(Math.min(...ys), Math.max(...ys)) : null;
        },
        null,
        somewhere,
      );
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
