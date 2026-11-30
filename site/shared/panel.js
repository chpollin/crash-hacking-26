/**
 * The drawer of an opened mark (operator's review of 2026-11-30, "mach das deutlich besser").
 *
 * Head, three levels at most: the unit's name (linked to its authority record) with its
 * granularity as a tag and the actions zoom-to and close as icon buttons; then the count and the
 * years, where the records sit when the mark bundles finer places ("aus München (5)", "aus 3
 * Orten"), and the provider in full when every record shares it.
 *
 * Each record is a card: a thumbnail column (the whole image, never cropped, or a neutral block
 * so titles align; the attribution under it) and the content: the title (three lines, the full
 * title as tooltip) with its years, the place line (origin glyph, the record's own place, the
 * origin word and its status tag), a closed disclosure with the chain of the place (source
 * field and value, the authority link with its status, the coordinate, what the institution
 * names, an LLM proposal), and one quiet link row (Kulturpool, Institution, the licence pill).
 * A preview image only where the export filled it (the object rights allow it).
 */
import { glyph, h, icon, nRecords, safeUrl, years } from "./dom.js";
import { OI, ORIGINS, originIndex, placementIndex } from "./state.js";

const GRANULARITY = { country: "Staat", region: "Region", settlement: "Stadt", district: "Stadtteil", street: "Straße", building: "Gebäude", address: "Adresse" };
const FIELD = { spatial: "Feld Ort", coverage: "Feld Abdeckung", subject: "Schlagwort", description: "Beschreibung", title: "Titel", creator: "Urheber", currentLocation: "Feld Standort" };
const fieldWord = (f) => FIELD[String(f ?? "").replace(/^.*[:/]/, "")] ?? f;
// Rights names as the graph gives them, spelled out where they are abbreviations.
const RIGHTS = { PDM: "Public Domain", CC0: "CC0" };
const rightsWord = (r) => RIGHTS[r] ?? r;
const local = (s) => String(s ?? "").replace(/^kp:/, "").replace(/^.*\//, "");
/** The authority file of a sameAs URL, by its host. */
const AUTHORITY = [
  [/geonames\.org/, "GeoNames"],
  [/d-nb\.info/, "GND"],
  [/wikidata\.org/, "Wikidata"],
];
const authorityOf = (url) => AUTHORITY.find(([re]) => re.test(url))?.[1] ?? "Normdatei";
/** Who made a placement link, by the producer id's suffix (ids may carry a prefix such as rule:). */
const PRODUCER = {
  edm: "Link der Institution",
  "gnd-exact-unique-label": "Regel: einziger GND-Eintrag mit genau diesem Namen",
  "gnd-unqualified-name": "Regel: GND-Eintrag dieses Namens ohne Zusatz",
  "gnd-provider-region": "Regel: GND-Eintrag dieses Namens in der Region der Institution",
  "vienna-district-gnd": "Regel: Bezirksnummer → GND-Eintrag des Wiener Bezirks",
  "gnd-sameas-wikidata": "über Wikidata, das auf diesen Eintrag verweist",
  "geonames-wikidata-p1566": "über Wikidata, das auf diesen Eintrag verweist",
  "authority-within": "aus der Ortshierarchie der Normdatei",
};
const producerWord = (id) => (id ? (PRODUCER[String(id).replace(/^.*:/, "")] ?? String(id)) : null);
/** The link behind a placement: the record's own (placement.link), else the place's. */
const linkOf = (pl, p) => pl?.link ?? (p?.sameAs ? { uri: p.sameAs, origin: p.sameAsOrigin, status: p.sameAsStatus, producer: p.sameAsProducer } : null);
/** "GND, Regel: …, ungeprüft": the authority, who linked it, and whether that is unchecked. */
const linkNote = (link) => [authorityOf(link.uri ?? ""), producerWord(link.producer), link.status === "proposal" ? "ungeprüft" : null].filter(Boolean).join(", ");

const glyphOf = (pl) => {
  const k = placementIndex(pl);
  if (k === OI.agent) return pl.humanVerified ? "llmOk" : "llm";
  return k >= 0 ? ORIGINS[k].glyph : null;
};

/**
 * The original date string only where it says more than the normalised years: "1900/1900",
 * "1900-1900" and "1900" equal 1900, "1889/1913" equals 1889–1913.
 */
function dateLine(rec) {
  const norm = years(rec.begin, rec.end);
  const t = String(rec.timeOriginal ?? "").trim();
  if (!t) return norm;
  const ys = (t.match(/\d{1,4}/g) ?? []).map(Number);
  const bare = t.replace(/\d{1,4}/g, "").replace(/[\s/\-–]/g, "") === "";
  if (bare && ys.length && Math.min(...ys) === rec.begin && Math.max(...ys) === (rec.end ?? rec.begin)) return norm;
  return `${norm} („${t}“)`;
}

/** How the place came about, as an ordered chain of short steps (the disclosure of a card). */
function chain(rec, places) {
  const pl = rec.placement ?? {};
  const k = placementIndex(pl);
  const steps = [];
  // 1. Where the place stands in the source, and who read it there.
  const producer = String(pl.producer ?? "");
  const by = pl.statementOrigin !== "institution" && producer.startsWith("rule:") ? `, gefunden per Regel ${producer.slice(5)}` : originIndex(pl.origin) === OI.agent && (pl.run || producer.includes("run/")) ? `, gefunden im LLM-Lauf ${local(pl.run || producer)}` : "";
  const where = [fieldWord(pl.sourceField), Array.isArray(pl.span) ? `Zeichen ${pl.span[0]}–${pl.span[1]}` : null].filter(Boolean).join(", ");
  steps.push(h("li", { title: [producer ? `Erzeugt von ${producer}` : null, pl.run ? `Lauf ${pl.run}` : null].filter(Boolean).join(" · ") || null }, `${where || "Quelle"}: ${pl.verbatim ? `„${pl.verbatim}“` : "ohne Wortlaut"}${by}`));
  // 2. The link to the place and its authority entry, with origin and status.
  const p = places[pl.place];
  if (p) {
    // The sameAs statement whose URI is the record's kp:placementLink, with its producer.
    const link = linkOf(pl, p);
    const url = safeUrl(link?.uri);
    const how = link ? [producerWord(link.producer) ?? (link.origin === "institution" ? "Link der Institution" : null), link.status === "proposal" ? "ungeprüft" : null].filter(Boolean).join(", ") : "";
    steps.push(h("li", {}, "verknüpft mit ", url ? h("a", { href: url, text: `${authorityOf(url)}: ${p.name}` }) : p.name, how ? ` · ${how}` : null));
    // 3. The coordinate, and where it comes from.
    if (Number.isFinite(p.lat) && Number.isFinite(p.lon)) {
      const geo = safeUrl(p.geoFrom);
      const coord = `${Math.abs(p.lat).toFixed(3).replace(".", ",")}° ${p.lat >= 0 ? "N" : "S"}, ${Math.abs(p.lon).toFixed(3).replace(".", ",")}° ${p.lon >= 0 ? "O" : "W"}`;
      steps.push(h("li", {}, `Koordinate ${coord}`, geo ? [" aus ", h("a", { href: geo, text: authorityOf(geo) })] : null));
    }
  }
  const own = (rec.also ?? []).filter((a) => a.origin === "institution" && a.name);
  const extra = [];
  if (own.length && k !== OI.institution) extra.push(h("p", {}, `Institution nennt: ${[...new Set(own.map((a) => a.name))].join(", ")}`));
  const pr = rec.proposal;
  if (pr && pr.verbatim)
    extra.push(
      h(
        "p",
        {},
        glyph(pr.humanVerified ? "llmOk" : "llm", 12),
        ` LLM-Vorschlag, ${pr.humanVerified ? "geprüft" : "ungeprüft"}: „${pr.verbatim}“ ${fieldWord(pr.sourceField) ?? ""}${Array.isArray(pr.span) ? `, Zeichen ${pr.span[0]}–${pr.span[1]}` : ""}${places[pr.place] ? ` → ${places[pr.place].name}` : ""}`,
      ),
    );
  return h("details", { class: "rec-chain" }, h("summary", { text: "Wie kam der Ort zustande?" }), h("ol", {}, steps), extra);
}

function card(rec, places, selected, onSelect, showProvider) {
  const pl = rec.placement ?? {};
  const k = placementIndex(pl);
  const title = rec.title || "ohne Titel";
  const g = glyphOf(pl);
  const ownPlace = places[pl.place]?.name ?? null;

  const src = safeUrl(rec.preview);
  const media = h("div", { class: "rec-media" });
  if (src) {
    // Shown whole and as delivered, never cropped or overlaid (required for no-derivatives
    // licences, kept for every image).
    const img = h("img", { class: "rec-thumb", src, alt: "", loading: "lazy", decoding: "async" });
    img.addEventListener("error", () => img.replaceWith(h("span", { class: "rec-thumb is-empty", "aria-hidden": "true" })));
    media.append(img);
    if (rec.attribution) media.append(h("p", { class: "rec-attr", text: String(rec.attribution) }));
  } else media.append(h("span", { class: "rec-thumb is-empty", "aria-hidden": "true" }));

  const kp = safeUrl(rec.kp);
  const url = safeUrl(rec.url);
  const rightsUri = safeUrl(rec.rightsUri);
  const pill = rec.rights ? h(rightsUri ? "a" : "span", { class: "rec-licence", href: rightsUri, "data-tip": "Rechte am Objekt; Metadaten CC0", "aria-label": `Rechte am Objekt: ${rightsWord(rec.rights)}; Metadaten CC0`, text: rightsWord(rec.rights) }) : null;
  const links = h(
    "p",
    { class: "rec-links" },
    kp ? h("a", { href: kp, class: "rec-primary", "aria-label": `Kulturpool: ${title}`, "data-tip": `Kulturpool-ID ${rec.id}`, text: "Kulturpool" }) : null,
    url ? h("a", { href: url, "aria-label": `Institution: ${title}`, text: "Institution" }) : null,
    pill,
    showProvider ? h("span", { class: "rec-provider", text: rec.providerName ?? rec.provider ?? "" }) : null,
  );
  const shared = src && rec.sharedImage > 1 ? h("p", { class: "rec-note", text: `Dasselbe Bild gehört zu ${rec.sharedImage} Datensätzen.` }) : null;

  return h(
    "li",
    { id: `rec-${rec.id}`, class: selected ? "rec-card is-target" : "rec-card" },
    media,
    h(
      "div",
      { class: "rec-body" },
      h(
        "p",
        { class: "rec-title" },
        // Selecting centres the record's place; a second press keeps it selected (no toggle-off surprise).
        h("button", { type: "button", "aria-pressed": selected ? "true" : "false", "data-tip": title, onclick: () => onSelect(rec.id, pl.place) }, title),
      ),
      h("p", { class: "rec-years", text: dateLine(rec) }),
      h(
        "p",
        { class: "rec-place" },
        g ? glyph(g, 12) : null,
        // One text: the record's own place, then the origin word (the density budget of the drawer).
        h("span", { text: [ownPlace, k >= 0 ? ORIGINS[k].label : "Herkunft unbekannt"].filter(Boolean).join(" · ") }),
        h("span", { class: "tag", text: pl.humanVerified ? "geprüft" : "Vorschlag, ungeprüft" }),
      ),
      chain(rec, places),
      links,
      shared,
    ),
  );
}

/**
 * @param {{container: HTMLElement, model: any, onClose: () => void, onRec: (id: string, place: string) => void,
 *   onZoomPlace: (id: string) => void, canZoom: () => boolean}} options
 */
export function createPanel({ container, model, onClose, onRec, onZoomPlace, canZoom }) {
  let token = 0;

  /** The head; `recs` null while loading. */
  function head(placeId, when, recs, somewhere = false) {
    const p = model.places[placeId] ?? { name: placeId };
    // The link the records at this place were placed by (the export picks the most used one).
    const link = linkOf(null, p);
    const authority = safeUrl(link?.uri);
    const name = authority ? h("a", { href: authority, "data-tip": linkNote(link), text: p.name }) : p.name;
    const gran = GRANULARITY[p.granularity] ?? p.granularity;
    const tools = h(
      "div",
      { class: "rec-tools" },
      canZoom() ? h("button", { type: "button", class: "icon-btn", "aria-label": "Hierher zoomen", "data-tip": "Hierher zoomen", "data-tip-align": "end", onclick: () => onZoomPlace(placeId) }, icon("target")) : null,
      h("button", { type: "button", class: "icon-btn close", "aria-label": "Datensätze schließen", "data-tip": "Schließen (Esc)", "data-tip-align": "end", onclick: onClose }, icon("close")),
    );
    const meta = [];
    if (recs) {
      meta.push(nRecords(recs.length));
      if (when) meta.push(when);
      // Where the records sit, when the mark bundles finer places at this zoom level.
      const at = new Map();
      for (const r of recs) {
        const k = r.placement?.place;
        if (k) at.set(k, (at.get(k) ?? 0) + 1);
      }
      if (at.size === 1 && !at.has(placeId)) {
        const [[k, n]] = at;
        meta.push(`aus ${model.places[k]?.name ?? k} (${n})`);
      } else if (at.size > 1) meta.push(`aus ${at.size} Orten`);
      const provs = new Set(recs.map((r) => r.providerName ?? r.provider));
      if (provs.size === 1) meta.push([...provs][0]);
    }
    return h(
      "header",
      { class: "rec-head" },
      // "Irgendwo in": the unit holds only records placed at this coarse place, no finer one.
      h("h2", { id: "records-title" }, somewhere ? "irgendwo in " : null, name, gran ? h("span", { class: "tag", text: gran }) : null),
      tools,
      h("p", { class: "rec-meta", text: recs ? meta.join(" · ") : "Datensätze werden geladen …" }),
    );
  }

  /** Fill the drawer with records once their bin files are loaded. */
  async function fill(placeId, binIds, state, whenOf, filterYear, somewhere = false) {
    const mine = ++token;
    container.hidden = false;
    if (!model.ready(binIds)) container.replaceChildren(head(placeId, null, null, somewhere));
    const recs = await model.records(binIds, state, filterYear);
    if (mine !== token) return;
    const keepScroll = container.scrollTop;
    const hadFocus = container.contains(document.activeElement) ? document.activeElement : null;
    const focusKey = hadFocus?.closest("li")?.id ?? null;
    const shared = new Set(recs.map((r) => r.providerName ?? r.provider)).size === 1;
    container.replaceChildren(
      head(placeId, whenOf(recs), recs, somewhere),
      recs.length ? h("ul", { class: "rec-list", "aria-labelledby": "records-title" }, recs.map((r) => card(r, model.places, r.id === state.rec, onRec, !shared))) : h("p", { class: "more", text: "Keine Datensätze für diese Auswahl." }),
    );
    container.scrollTop = keepScroll;
    if (focusKey) document.getElementById(focusKey)?.querySelector(".rec-title button")?.focus({ preventScroll: true });
    else if (hadFocus?.classList.contains("close")) container.querySelector(".close")?.focus();
    if (state.rec) document.getElementById(`rec-${state.rec}`)?.scrollIntoView({ block: "nearest" });
  }

  return {
    /** Show the records of a bin, or of one year of it, under the filters (Würfel and Liste). */
    show(binId, year, state) {
      const b = model.binSpan(binId);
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
