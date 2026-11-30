/** Results for the selected mark. The URL record selection opens its evidence. */
import { glyph, h, icon, nRecords, safeUrl, startYearLabel, years } from "./dom.js";
import { OI, ORIGINS, originIndex, placementIndex } from "./state.js";

const FIELD = { spatial: "Place field", coverage: "Coverage field", subject: "Subject", description: "Description", title: "Title", creator: "Creator", currentLocation: "Location field", created: "Creation date field", date: "Date field", "dateMin/dateMax": "Date range fields" };
const fieldWord = (f) => FIELD[f] ?? FIELD[String(f ?? "").replace(/^.*[:/]/, "")] ?? f;
// Rights names as the graph gives them, spelled out where they are abbreviations.
const RIGHTS = { PDM: "Public Domain", CC0: "CC0" };
const rightsWord = (r) => RIGHTS[r] ?? r;
const local = (s) => String(s ?? "").replace(/^kp:/, "").replace(/^.*\//, "");
const MODEL = { "deepseek-v4.1-flash": "DeepSeek V4.1 Flash" };
const modelWord = (model) => Object.hasOwn(MODEL, model) ? MODEL[model] : model;
const reviewStatus = (evidence) => evidence.humanVerified ? "Human-verified" : "Unverified";
const sourceLocation = (evidence) => [
  fieldWord(evidence.sourceField),
  Array.isArray(evidence.span) ? `Characters ${evidence.span[0]}–${evidence.span[1]}` : null,
].filter(Boolean).join(", ") || "Source";
const modelCredit = (evidence) => {
  if (evidence.model) return `, found by ${modelWord(evidence.model)}`;
  const run = evidence.run ?? (evidence.producer?.includes("run/") ? evidence.producer : null);
  return run ? `, found in model run ${local(run)}` : "";
};
/** The authority file of a sameAs URL, by its host. */
const AUTHORITY = [
  [/geonames\.org/, "GeoNames"],
  [/d-nb\.info/, "GND"],
  [/wikidata\.org/, "Wikidata"],
];
const authorityOf = (url) => AUTHORITY.find(([re]) => re.test(url))?.[1] ?? "Authority record";
function coordinates(place) {
  if (!(Number.isFinite(place.lat) && Number.isFinite(place.lon))) return [];
  const geo = safeUrl(place.geoFrom);
  const lat = `${Math.abs(place.lat).toFixed(3)}° ${place.lat >= 0 ? "N" : "S"}`;
  const lon = `${Math.abs(place.lon).toFixed(3)}° ${place.lon >= 0 ? "E" : "W"}`;
  return [`Coordinates ${lat}, ${lon}`, ...(geo ? [" from ", h("a", { href: geo, text: authorityOf(geo) })] : [])];
}
/** Who made a placement link, by the producer id's suffix (ids may carry a prefix such as rule:). */
const PRODUCER = {
  edm: "Institution link",
  "gnd-exact-unique-label": "Rule: the only GND entry with this exact name",
  "gnd-unqualified-name": "Rule: GND entry with this name and no qualifier",
  "gnd-provider-region": "Rule: GND entry with this name in the institution’s region",
  "qualified-place-label": "Rule: the institution’s qualified place name matches the authority entry",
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
  return t;
}

/** How the place came about, as an ordered chain of short steps (the disclosure of a card). */
export function placementEvidence(rec, places) {
  const pl = rec.placement ?? {};
  const k = placementIndex(pl);
  const steps = [];
  // 1. Where the place stands in the source, and who read it there.
  const producer = String(pl.producer ?? "");
  const by = pl.statementOrigin !== "institution" && producer.startsWith("rule:") ? `, found by rule ${producer.slice(5)}` : originIndex(pl.origin) === OI.agent ? modelCredit(pl) : "";
  steps.push(h("li", { title: [producer ? `Produced by ${producer}` : null, pl.run ? `Run ${pl.run}` : null].filter(Boolean).join(", ") || null }, `${sourceLocation(pl)}: ${pl.verbatim ? `“${pl.verbatim}”` : "No source excerpt"}${by}`));
  // 2. The link to the place and its authority entry, with origin and status.
  const p = places[pl.place];
  if (p) {
    // The sameAs statement whose URI is the record's kp:placementLink, with its producer.
    const link = linkOf(pl, p);
    const url = safeUrl(link?.uri);
    const sharedLink = link && k === OI.agent && pl.linkScope !== "record";
    const linkProducer = link && !sharedLink ? producerWord(link.producer) ?? (link.origin === "institution" ? "Institution link" : null) : null;
    const how = [linkProducer, link?.status === "proposal" ? "unverified" : null].filter(Boolean).join(", ");
    steps.push(h("li", {}, sharedLink ? "Place authority entry " : "linked to ", url ? h("a", { href: url, text: `${authorityOf(url)}: ${p.name}` }) : p.name, how ? ` (${how})` : null));
    // 3. The coordinate, and where it comes from.
    const coord = coordinates(p);
    if (coord.length) {
      const bridged = pl.coordinateBridge === "rule:municipal-unit-settlement";
      steps.push(h(
        "li",
        { title: bridged ? pl.coordinateBridge : null },
        coord,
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
        ` Model suggestion, ${reviewStatus(pr).toLowerCase()}: “${pr.verbatim}” (${sourceLocation(pr)}${modelCredit(pr)})${places[pr.place] ? ` → ${places[pr.place].name}` : ""}`,
      ),
    );
  return h("div", { class: "rec-chain" }, h("ol", { "aria-label": "How the place was determined" }, steps), extra);
}

function placementStatus(pl) {
  if (placementIndex(pl) === OI.agent && OI.agent >= 0) return reviewStatus(pl);
  if (pl.humanVerified) return "Human-verified";
  if (pl.status === "proposal") return "Proposed place";
  if (pl.link?.status === "proposal") return "Proposed link";
  return pl.status === "stated-by-source" ? "Source-stated" : null;
}

function dateEvidence(rec, original, modelPlacement) {
  const proposals = (rec.timeEvidence ?? []).filter((item) => item.verbatim);
  const primary = proposals.some((item) => item.primary);
  return [
    !primary && original ? h("p", { text: "Source date: " + original }) : null,
    !primary && modelPlacement && rec.timeField && !original ? h("p", { text: "Date source: " + fieldWord(rec.timeField) }) : null,
    ...proposals.map((item) => h("p", {
      title: item.run ? `Run ${item.run}` : null,
      text: `${item.primary ? "Date used on the timeline" : "Date suggestion"}, ${reviewStatus(item).toLowerCase()}: “${item.verbatim}” (${sourceLocation(item)}${modelCredit(item)})`,
    })),
  ];
}

const PLACE_ROLE = {
  depictedPlace: "Place depicted",
  creationPlace: "Place of creation",
  currentPlace: "Current location",
  publicationPlace: "Place of publication",
};
const TIME_ROLE = {
  creation: "Creation date",
  publication: "Publication date",
  depicted: "Date of depicted event",
  collecting: "Collecting date",
  lifetime: "Lifetime",
  acquisition: "Acquisition date",
  birth: "Birth date",
  death: "Death date",
};
const CONCERNS = {
  depicted_object: "Depicted object",
  person: "Person mentioned",
  provenance: "Object provenance",
};
const PLACE_USE = { primary: "Selected place", withheld: "Withheld from placement" };
const TIME_USE = { primary: "Used on the timeline", withheld: "Withheld from the timeline" };

function modelEvidence(items, places) {
  if (!items.length) return h("p", { text: "No model suggestions for this record." });
  const model = items[0].model;
  const sharedModel = model && items.every((item) => item.model === model);
  const rows = items.map((item) => {
    const isPlace = item.kind === "place";
    const role = isPlace ? PLACE_ROLE[String(item.role).replace(/^kp:/, "")] ?? "Place" : TIME_ROLE[item.role] ?? "Date";
    const target = isPlace ? item.name ?? places[item.place]?.name : null;
    const link = safeUrl(item.authorityUrl);
    const coord = isPlace ? coordinates(item) : [];
    const use = item.disposition === "contextual" ? "Context only" : (isPlace ? PLACE_USE : TIME_USE)[item.disposition];
    return h(
      "li",
      { title: item.run ? `Run ${item.run}` : null },
      h("p", { class: "rec-place" },
        glyph(item.humanVerified ? "llmOk" : "llm", 12),
        [role, target, CONCERNS[item.concerns], use].filter(Boolean).join(", "),
        h("span", { class: "tag", text: reviewStatus(item) }),
      ),
      h("p", {}, `${sourceLocation(item)}: ${item.verbatim ? `“${item.verbatim}”` : "No source excerpt"}${sharedModel ? "" : modelCredit(item)}`),
      item.reviewReason ? h("p", { text: item.reviewReason }) : null,
      link ? h("p", {}, h("a", { href: link, text: authorityOf(link) })) : null,
      coord.length ? h("p", {}, coord) : null,
    );
  });
  return h("div", { class: "rec-chain" }, sharedModel ? h("p", { text: modelWord(model) }) : null, h("ol", { "aria-label": "Model suggestions" }, rows));
}

function row(rec, places, selected, onSelect, observePreview) {
  const pl = rec.placement ?? {};
  const title = rec.title || "Untitled";
  const id = "rec-detail-" + rec.id;
  const normalized = years(rec.begin, rec.end);
  const date = dateLine(rec);
  const toggle = h(
    "button",
    {
      type: "button",
      class: "rec-toggle",
      "aria-expanded": String(selected),
      "aria-controls": id,
      "data-rec-focus": "row-" + rec.id,
      onclick: () => selected ? onSelect(null, null) : onSelect(rec.id, pl.place ?? null),
    },
    h("span", { class: "rec-years", text: normalized }),
    h("span", { class: "rec-title", text: title }),
    icon("chevron"),
  );
  const item = h("li", { id: "rec-" + rec.id, class: selected ? "rec-card is-target" : "rec-card" }, toggle);
  const body = selected ? evidence(rec, places, title, date !== normalized ? date : null) : h("div", { hidden: true });
  body.id = id;
  item.append(body);

  // A broken or unavailable image contributes no element or reserved space to the row.
  const src = safeUrl(rec.preview);
  const credit = String(rec.attribution ?? "").trim();
  const shared = rec.sharedImage > 1 ? "This image is shared by " + rec.sharedImage + " records." : null;
  const showFigure = selected;
  if (src && (selected || !credit)) observePreview(item, () => {
    const img = h("img", { class: showFigure ? "rec-image" : "rec-thumb", alt: "", decoding: "async" });
    img.addEventListener("load", () => {
      if (!item.isConnected || !img.naturalWidth) return;
      if (showFigure) {
        body.prepend(h("figure", { class: "rec-figure" }, img, credit || shared ? h("figcaption", {},
          credit ? h("p", { text: credit }) : null,
          shared ? h("p", { text: shared }) : null,
        ) : null));
      } else {
        toggle.classList.add("has-thumb");
        toggle.append(img);
      }
    }, { once: true });
    img.src = src;
  });
  return item;
}

/** Source descriptions and the separate EDM media category, when supplied. */
export function objectTypeEvidence(rec) {
  const terms = Array.isArray(rec.dcTypes) ? rec.dcTypes.filter(term => typeof term === "string" && term.trim()) : [];
  const edm = typeof rec.edmType === "string" && rec.edmType.trim() ? rec.edmType : null;
  if (!terms.length && !edm) return null;
  return h("p", { class: "rec-object-type" },
    terms.length ? [h("strong", { text: terms.length === 1 ? "Object type" : "Object types" }), ` ${terms.map(term => `“${term}”`).join(", ")}`] : null,
    terms.length && edm ? ". " : null,
    edm ? [h("strong", { text: "EDM type" }), ` ${edm}`] : null,
  );
}

function evidence(rec, places, title, date) {
  const pl = rec.placement ?? {};
  const k = placementIndex(pl);
  const modelRecord = Array.isArray(rec.modelEvidence);
  const g = glyphOf(pl);
  const ownPlace = places[pl.place]?.name;
  const status = placementStatus(pl);
  const provider = rec.providerName ?? rec.provider;
  const kp = safeUrl(rec.kp);
  const url = safeUrl(rec.url);
  const rightsUri = safeUrl(rec.rightsUri);
  const rights = rec.rights ? h(rightsUri ? "a" : "span", { href: rightsUri, text: rightsWord(rec.rights) }) : null;
  const dates = modelRecord ? (date ? h("p", { text: "Source date: " + date }) : null) : dateEvidence(rec, date, OI.agent >= 0 && k === OI.agent);
  const location = modelRecord ? modelEvidence(rec.modelEvidence, places) : [
    h(
      "p",
      { class: "rec-place" },
      g ? glyph(g, 12) : null,
      h("span", { text: [ownPlace, k >= 0 ? ORIGINS[k].label : "Unknown place source"].filter(Boolean).join(", ") }),
      status ? h("span", { class: "tag", text: status }) : null,
    ),
    placementEvidence(rec, places),
  ];
  return h(
    "div",
    { class: "rec-body" },
    dates,
    objectTypeEvidence(rec),
    location,
    provider ? h("p", { text: provider }) : null,
    h(
      "p",
      { class: "rec-links" },
      kp ? h("a", { href: kp, class: "rec-primary", "aria-label": "Kulturpool: " + title, "data-tip": "Kulturpool ID " + rec.id, text: "Kulturpool" }) : null,
      url ? h("a", { href: url, "aria-label": "Institution: " + title, text: "Institution" }) : null,
      rights ? h("span", {}, "Object rights: ", rights) : null,
      h("span", { text: "Metadata CC0" }),
    ),
  );
}

/** Results include only the records under the current filters. */
export function createPanel({ container, model, onClose, onRec, onZoomPlace, canZoom }) {
  let token = 0;
  let lastPlace = null;
  let lastRecord = null;
  const sizeHeader = (header) => container.style.setProperty("--rec-head-height", header.offsetHeight + "px");
  const headerObserver = new ResizeObserver(([entry]) => sizeHeader(entry.target));
  const previews = new WeakMap();
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      observer.unobserve(entry.target);
      previews.get(entry.target)?.();
      previews.delete(entry.target);
    }
  }, { root: container, rootMargin: "72px 0px" });

  function observePreview(item, load) {
    previews.set(item, load);
    observer.observe(item);
  }

  function head(placeId, count, when, somewhere, incomplete) {
    const p = model.places[placeId] ?? { name: placeId ?? "Model evidence" };
    const link = linkOf(null, p);
    const authority = safeUrl(link?.uri);
    const caveat = somewhere ? "This is the place given for these records. A more precise location is unavailable." : null;
    const name = authority ? h("a", {
      href: authority,
      "data-tip": [linkNote(link), caveat].filter(Boolean).join(". "),
      "data-rec-focus": "authority",
      text: p.name,
    }) : p.name;
    const summary = count === null ? "" : [nRecords(count) + (incomplete ? " loaded" : ""), when].filter(Boolean).join(", ");
    return h(
      "header",
      { class: "rec-head" },
      h("div", { class: "rec-heading" },
        h("h2", { id: "records-title", "data-tip": authority ? null : caveat, tabindex: !authority && caveat ? 0 : null }, name),
        summary ? h("p", { class: "rec-meta", text: summary }) : null,
      ),
      h(
        "div",
        { class: "rec-tools" },
        placeId && canZoom() ? h("button", { type: "button", class: "icon-btn", "aria-label": "Zoom to this place", "data-rec-focus": "zoom", "data-tip": "Zoom to this place", "data-tip-align": "end", onclick: () => onZoomPlace(placeId) }, icon("target")) : null,
        h("button", { type: "button", class: "icon-btn close", "aria-label": "Close records", "data-rec-focus": "close", "data-tip": "Close (Esc)", "data-tip-align": "end", onclick: onClose }, icon("close")),
      ),
    );
  }

  function focusAfterRender(key, retry) {
    if (!key) return;
    const node = Array.from(container.querySelectorAll("[data-rec-focus]")).find((el) => el.dataset.recFocus === key);
    (node ?? (retry ? container.querySelector(".rec-retry") : null) ?? container.querySelector(".close"))?.focus({ preventScroll: true });
  }

  function render(content) {
    const header = content[0];
    headerObserver.disconnect();
    container.replaceChildren(...content);
    sizeHeader(header);
    headerObserver.observe(header);
  }

  async function fill(placeId, binIds, state, whenOf, filterYear, somewhere = false, retry = false, onlyRecord = null) {
    const mine = ++token;
    const keepScroll = lastPlace === placeId ? container.scrollTop : 0;
    const active = document.activeElement;
    const lastFocus = container.contains(active) ? active : null;
    const focusKey = lastFocus?.dataset.recFocus ?? lastFocus?.closest(".rec-card")?.querySelector(".rec-toggle").dataset.recFocus;

    container.hidden = false;
    if (retry || !model.ready(binIds)) {
      observer.disconnect();
      render([head(placeId, null, null, somewhere, false), h("p", { class: "rec-message", role: "status", text: "Loading records…" })]);
      focusAfterRender(focusKey, false);
    }

    const { records, failedIds, allFailed } = await model.records(binIds, state, filterYear, retry);
    const recs = onlyRecord ? records.filter(rec => rec.id === onlyRecord) : records;
    if (mine !== token) return;

    const incomplete = failedIds.length > 0;
    const content = [head(placeId, allFailed ? null : recs.length, incomplete && !recs.length ? null : whenOf(recs), somewhere, incomplete)];
    if (incomplete) content.push(h(
      "p",
      { class: "rec-message", role: "status" },
      allFailed ? "The records could not be loaded. " : "Some record files could not be loaded. ",
      h("button", { type: "button", class: "rec-retry", "data-rec-focus": "retry", onclick: () => fill(placeId, binIds, state, whenOf, filterYear, somewhere, true, onlyRecord), text: "Retry" }),
    ));
    observer.disconnect();
    if (recs.length) content.push(h("ul", { class: "rec-list", role: "list", "aria-labelledby": "records-title" }, recs.map((rec) => row(rec, model.places, rec.id === state.rec, onRec, observePreview))));
    else if (!incomplete) content.push(h("p", { class: "rec-message", text: "No records match this selection." }));
    const focusStayed = document.activeElement === active || container.contains(document.activeElement) || document.activeElement === document.body;
    render(content);
    container.scrollTop = keepScroll;
    if (focusStayed) focusAfterRender(focusKey, incomplete);
    if (state.rec && (lastRecord !== state.rec || lastPlace !== placeId)) {
      container.querySelector(".is-target .rec-toggle")?.scrollIntoView({ block: "start", inline: "nearest" });
    } else if (focusKey?.startsWith("row-")) {
      document.getElementById("rec-" + focusKey.slice(4))?.querySelector(".rec-toggle")?.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
    lastPlace = placeId;
    lastRecord = state.rec;
  }

  return {
    show(binId, year, state, onlyRecord = null) {
      const b = model.binSpan(binId);
      if (!b) return Promise.resolve();
      return fill(b.place, [binId], state, recs => year !== null ? startYearLabel(year, recs) : years(b.y0, b.y1), year, false, false, onlyRecord);
    },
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
    showModelRecord(record) {
      ++token;
      observer.disconnect();
      container.hidden = false;
      render([
        head(null, null, null, false, false),
        h("ul", { class: "rec-list", role: "list", "aria-labelledby": "records-title" }, row(record, model.places, true, onRec, observePreview)),
      ]);
      container.scrollTop = 0;
      lastPlace = null;
      lastRecord = record.id;
      return Promise.resolve();
    },
    hide() {
      token++;
      observer.disconnect();
      headerObserver.disconnect();
      lastPlace = null;
      lastRecord = null;
      container.hidden = true;
      container.replaceChildren();
    },
    focusClose() {
      container.querySelector(".close")?.focus();
    },
  };
}
