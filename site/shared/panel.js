/**
 * The drawer of an opened mark (operator's review of 2026-11-30, "mach das deutlich besser").
 *
 * Head, three levels at most: the unit's name (linked to its authority record) with its
 * granularity as a tag and the actions zoom-to and close as icon buttons; then the count and the
 * years, where the records sit when the mark bundles finer places ("from München (5)", "from 3
 * places"), and the provider in full when every record shares it.
 *
 * Each record is a card: a thumbnail column (the whole image, never cropped, or a neutral block
 * so titles align; the attribution under it) and the content: the title (three lines, the full
 * title as tooltip) with its years, the place line (origin glyph, the record's own place, the
 * origin word and its status tag), a closed disclosure with the chain of the place (source
 * field and value, the authority link with its status, the coordinate, what the institution
 * names, an LLM suggestion), and one quiet link row (Kulturpool, Institution, the licence pill).
 * A preview image only where the export filled it (the object rights allow it).
 */
import { glyph, h, icon, nRecords, safeUrl, years } from "./dom.js";
import { OI, ORIGINS, originIndex, placementIndex } from "./state.js";

const GRANULARITY = { country: "Country", region: "Region", settlement: "City", district: "District", street: "Street", building: "Building", address: "Address" };
const FIELD = { spatial: "Place field", coverage: "Coverage field", subject: "Subject", description: "Description", title: "Title", creator: "Creator", currentLocation: "Location field" };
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
const authorityOf = (url) => AUTHORITY.find(([re]) => re.test(url))?.[1] ?? "Authority record";
/** Who made a placement link, by the producer id's suffix (ids may carry a prefix such as rule:). */
const PRODUCER = {
  edm: "Institution link",
  "gnd-exact-unique-label": "Rule: the only GND entry with this exact name",
  "gnd-unqualified-name": "Rule: GND entry with this name and no qualifier",
  "gnd-provider-region": "Rule: GND entry with this name in the institution’s region",
  "vienna-district-gnd": "Rule: district number → GND entry for the Vienna district",
  "gnd-sameas-wikidata": "via Wikidata, which links to this entry",
  "geonames-wikidata-p1566": "via Wikidata, which links to this entry",
  "authority-within": "from the authority file’s place hierarchy",
};
const producerWord = (id) => (id ? (PRODUCER[String(id).replace(/^.*:/, "")] ?? String(id)) : null);
/** The link behind a placement: the record's own (placement.link), else the place's. */
const linkOf = (pl, p) => pl?.link ?? (p?.sameAs ? { uri: p.sameAs, origin: p.sameAsOrigin, status: p.sameAsStatus, producer: p.sameAsProducer } : null);
/** "GND, Rule: …, unverified": the authority, who linked it, and whether that is unverified. */
const linkNote = (link) => [authorityOf(link.uri ?? ""), producerWord(link.producer), link.status === "proposal" ? "unverified" : null].filter(Boolean).join(", ");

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
  return `${norm} (“${t}”)`;
}

/** How the place came about, as an ordered chain of short steps (the disclosure of a card). */
function chain(rec, places) {
  const pl = rec.placement ?? {};
  const k = placementIndex(pl);
  const steps = [];
  // 1. Where the place stands in the source, and who read it there.
  const producer = String(pl.producer ?? "");
  const by = pl.statementOrigin !== "institution" && producer.startsWith("rule:") ? `, found by rule ${producer.slice(5)}` : originIndex(pl.origin) === OI.agent && (pl.run || producer.includes("run/")) ? `, found in LLM run ${local(pl.run || producer)}` : "";
  const where = [fieldWord(pl.sourceField), Array.isArray(pl.span) ? `Characters ${pl.span[0]}–${pl.span[1]}` : null].filter(Boolean).join(", ");
  steps.push(h("li", { title: [producer ? `Produced by ${producer}` : null, pl.run ? `Run ${pl.run}` : null].filter(Boolean).join(", ") || null }, `${where || "Source"}: ${pl.verbatim ? `“${pl.verbatim}”` : "No source excerpt"}${by}`));
  // 2. The link to the place and its authority entry, with origin and status.
  const p = places[pl.place];
  if (p) {
    // The sameAs statement whose URI is the record's kp:placementLink, with its producer.
    const link = linkOf(pl, p);
    const url = safeUrl(link?.uri);
    const how = link ? [producerWord(link.producer) ?? (link.origin === "institution" ? "Institution link" : null), link.status === "proposal" ? "unverified" : null].filter(Boolean).join(", ") : "";
    steps.push(h("li", {}, "linked to ", url ? h("a", { href: url, text: `${authorityOf(url)}: ${p.name}` }) : p.name, how ? ` (${how})` : null));
    // 3. The coordinate, and where it comes from.
    if (Number.isFinite(p.lat) && Number.isFinite(p.lon)) {
      const geo = safeUrl(p.geoFrom);
      const coord = `${Math.abs(p.lat).toFixed(3)}° ${p.lat >= 0 ? "N" : "S"}, ${Math.abs(p.lon).toFixed(3)}° ${p.lon >= 0 ? "E" : "W"}`;
      const bridged = pl.coordinateBridge === "rule:municipal-unit-settlement";
      steps.push(h(
        "li",
        { title: bridged ? pl.coordinateBridge : null },
        `Coordinates ${coord}`,
        geo ? [" from ", h("a", { href: geo, text: authorityOf(geo) })] : null,
        bridged ? ". A rule matched the municipality to the city of the same name." : null,
      ));
    }
  }
  const own = (rec.also ?? []).filter((a) => a.origin === "institution" && a.name);
  const extra = [];
  if (own.length && k !== OI.institution) extra.push(h("p", {}, `Institution names: ${[...new Set(own.map((a) => a.name))].join(", ")}`));
  const pr = rec.proposal;
  if (pr && pr.verbatim)
    extra.push(
      h(
        "p",
        {},
        glyph(pr.humanVerified ? "llmOk" : "llm", 12),
        ` LLM suggestion, ${pr.humanVerified ? "verified" : "unverified"}: “${pr.verbatim}” ${fieldWord(pr.sourceField) ?? ""}${Array.isArray(pr.span) ? `, Characters ${pr.span[0]}–${pr.span[1]}` : ""}${places[pr.place] ? ` → ${places[pr.place].name}` : ""}`,
      ),
    );
  return h("details", { class: "rec-chain" }, h("summary", { text: "How was this place determined?" }), h("ol", {}, steps), extra);
}

function placementStatus(pl) {
  if (pl.humanVerified) return "Human-verified";
  if (pl.status === "proposal") return "Proposed place";
  if (pl.link?.status === "proposal") return "Proposed link";
  return pl.status === "stated-by-source" ? "Source-stated" : null;
}

function card(rec, places, selected, onSelect, showProvider) {
  const pl = rec.placement ?? {};
  const k = placementIndex(pl);
  const title = rec.title || "Untitled";
  const g = glyphOf(pl);
  const ownPlace = places[pl.place]?.name ?? null;
  const status = placementStatus(pl);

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
  const pill = rec.rights ? h(rightsUri ? "a" : "span", { class: "rec-licence", href: rightsUri, "data-tip": "Object rights. Metadata are CC0.", "aria-label": `Object rights: ${rightsWord(rec.rights)}. Metadata are CC0.`, text: rightsWord(rec.rights) }) : null;
  const links = h(
    "p",
    { class: "rec-links" },
    kp ? h("a", { href: kp, class: "rec-primary", "aria-label": `Kulturpool: ${title}`, "data-tip": `Kulturpool ID ${rec.id}`, text: "Kulturpool" }) : null,
    url ? h("a", { href: url, "aria-label": `Institution: ${title}`, text: "Institution" }) : null,
    pill,
    showProvider ? h("span", { class: "rec-provider", text: rec.providerName ?? rec.provider ?? "" }) : null,
  );
  const shared = src && rec.sharedImage > 1 ? h("p", { class: "rec-note", text: `This image is shared by ${rec.sharedImage} records.` }) : null;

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
        h("span", { text: [ownPlace, k >= 0 ? ORIGINS[k].label : "Unknown place source"].filter(Boolean).join(", ") }),
        status ? h("span", { class: "tag", text: status }) : null,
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
  function head(placeId, when, recs, somewhere = false, incomplete = false) {
    const p = model.places[placeId] ?? { name: placeId };
    // The link the records at this place were placed by (the export picks the most used one).
    const link = linkOf(null, p);
    const authority = safeUrl(link?.uri);
    const name = authority ? h("a", { href: authority, "data-tip": linkNote(link), text: p.name }) : p.name;
    const gran = GRANULARITY[p.granularity] ?? p.granularity;
    const tools = h(
      "div",
      { class: "rec-tools" },
      canZoom() ? h("button", { type: "button", class: "icon-btn", "aria-label": "Zoom to this place", "data-tip": "Zoom to this place", "data-tip-align": "end", onclick: () => onZoomPlace(placeId) }, icon("target")) : null,
      h("button", { type: "button", class: "icon-btn close", "aria-label": "Close records", "data-tip": "Close (Esc)", "data-tip-align": "end", onclick: onClose }, icon("close")),
    );
    const meta = [];
    if (recs) {
      if (recs.length || !incomplete) meta.push(`${nRecords(recs.length)}${incomplete ? " loaded" : ""}`);
      if (when) meta.push(when);
      // Where the records sit, when the mark bundles finer places at this zoom level.
      const at = new Map();
      for (const r of recs) {
        const k = r.placement?.place;
        if (k) at.set(k, (at.get(k) ?? 0) + 1);
      }
      if (at.size === 1 && !at.has(placeId)) {
        const [[k, n]] = at;
        meta.push(`from ${model.places[k]?.name ?? k} (${n})`);
      } else if (at.size > 1) meta.push(`from ${at.size} places`);
      const provs = new Set(recs.map((r) => r.providerName ?? r.provider));
      if (provs.size === 1) meta.push([...provs][0]);
    }
    return h(
      "header",
      { class: "rec-head" },
      // "Somewhere in": the unit holds only records placed at this coarse place, no finer one.
      h("h2", { id: "records-title" }, somewhere ? "somewhere in " : null, name, gran ? h("span", { class: "tag", text: gran }) : null),
      tools,
      recs === null || meta.length ? h("p", { class: "rec-meta", text: recs ? meta.join(", ") : "Loading records…" }) : null,
    );
  }

  /** Fill the drawer with records once their bin files are loaded. */
  async function fill(placeId, binIds, state, whenOf, filterYear, somewhere = false, retry = false) {
    const mine = ++token;
    container.hidden = false;
    const retryHasFocus = retry && document.activeElement === container.querySelector(".rec-retry");
    if (retry || !model.ready(binIds)) {
      container.replaceChildren(head(placeId, null, null, somewhere));
      if (retryHasFocus) container.querySelector(".close")?.focus({ preventScroll: true });
    }
    const { records: recs, failedIds, allFailed } = await model.records(binIds, state, filterYear, retry);
    if (mine !== token) return;
    const keepScroll = container.scrollTop;
    const hadFocus = container.contains(document.activeElement) ? document.activeElement : null;
    const focusKey = hadFocus?.closest("li")?.id ?? null;
    const shared = new Set(recs.map((r) => r.providerName ?? r.provider)).size === 1;
    const incomplete = failedIds.length > 0;
    const retryButton = incomplete ? h("button", {
      type: "button",
      class: "rec-retry",
      onclick: () => fill(placeId, binIds, state, whenOf, filterYear, somewhere, true),
      text: "Retry",
    }) : null;
    const content = [head(placeId, incomplete && !recs.length ? null : whenOf(recs), recs, somewhere, incomplete)];
    if (incomplete) content.push(h("p", { class: "more", role: "status" }, allFailed ? "The records could not be loaded. " : "Some record files could not be loaded. ", retryButton));
    if (recs.length) content.push(h("ul", { class: "rec-list", "aria-labelledby": "records-title" }, recs.map((r) => card(r, model.places, r.id === state.rec, onRec, !shared))));
    else if (!incomplete) content.push(h("p", { class: "more", text: "No records match this selection." }));
    container.replaceChildren(...content);
    container.scrollTop = keepScroll;
    if (focusKey) document.getElementById(focusKey)?.querySelector(".rec-title button")?.focus({ preventScroll: true });
    else if (retryButton && (hadFocus?.classList.contains("rec-retry") || (retryHasFocus && hadFocus?.classList.contains("close")))) retryButton.focus({ preventScroll: true });
    else if (hadFocus?.classList.contains("close")) container.querySelector(".close")?.focus();
    if (state.rec) document.getElementById(`rec-${state.rec}`)?.scrollIntoView({ block: "nearest" });
  }

  return {
    /** Show the records of a bin, or of one year of it, under the filters (Cube and List). */
    show(binId, year, state) {
      const b = model.binSpan(binId);
      if (!b) return Promise.resolve();
      return fill(b.place, [binId], state, () => (year !== null ? String(year) : years(b.y0, b.y1)), year);
    },
    /** Show the records of a set of bins as one unit (a view's opened mark), e.g. a city with its districts. */
    showSet({ placeId, binIds, somewhere = false, decade = null }, state) {
      return fill(
        placeId,
        binIds,
        state,
        (recs) => {
          if (decade !== null) return years(decade, decade + model.binYears - 1);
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
